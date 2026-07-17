"""
Schema linking service using ChromaDB with SentenceTransformer embeddings.
"""
import json
import logging
import re
from pathlib import Path
from typing import List, Dict, Any, Tuple

import chromadb
from tqdm import tqdm

from backend.services.metadata_service import MetadataService

logger = logging.getLogger("Text2SQL")


class SchemaLinker:
    def __init__(self, dev_tables_path: Path, metadata_service: MetadataService, cache_path: Path):
        self.dev_tables_path = dev_tables_path
        self.metadata_service = metadata_service
        with open(dev_tables_path, 'r', encoding='utf-8') as f:
            self.all_db_info = json.load(f)
        self.db_info_map = {db['db_id']: db for db in self.all_db_info}
        self.client = None
        self.collection = None
        try:
            from chromadb.utils.embedding_functions import SentenceTransformerEmbeddingFunction
            self.client = chromadb.PersistentClient(path=str(cache_path / "chroma_db_st"))
            st_ef = SentenceTransformerEmbeddingFunction()
            self.collection = self.client.get_or_create_collection(
                name="bird_fused_schema_st", embedding_function=st_ef,
            )
        except Exception as e:
            logger.warning(
                "SentenceTransformer-backed schema search unavailable; "
                "falling back to keyword schema linking. Install sentence_transformers "
                f"to enable vector search. Cause: {e}"
            )
        self._initialize_collection()

    def _initialize_collection(self):
        if self.collection is None:
            return
        if self.collection.count() > 0:
            logger.info(f"ChromaDB schema collection already populated ({self.collection.count()} items).")
            return
        logger.info("Populating ChromaDB schema collection with fused metadata...")
        all_documents, all_metadatas, all_ids = [], [], []
        for db_info in tqdm(self.all_db_info, desc="Preparing Schema Documents"):
            db_id = db_info['db_id']
            profile_data = self.metadata_service.get_profile(db_id)
            human_meta = self.metadata_service.get_descriptions(db_id)
            profile_map = {}
            for t in profile_data.get('tables', []):
                for c in t.get('columns', []):
                    profile_map[f"{t['table_name']}.{c['column_name']}"] = c
            for i, table_name_alias in enumerate(db_info['table_names']):
                original_table_name = db_info['table_names_original'][i]
                doc_id = f"{db_id}::{original_table_name}"
                all_documents.append(f"Table: {table_name_alias} (also known as {original_table_name})")
                all_metadatas.append({"db_id": db_id, "type": "table", "name": table_name_alias, "original_name": original_table_name})
                all_ids.append(doc_id)
            for i, (tbl_idx, col_name_alias) in enumerate(db_info['column_names']):
                if tbl_idx == -1:
                    continue
                table_name_alias = db_info['table_names'][tbl_idx]
                original_table_name = db_info['table_names_original'][tbl_idx]
                original_col_name = db_info['column_names_original'][i][1]
                human_desc_obj = human_meta.get(f"{original_table_name}.{original_col_name}", {})
                human_desc = human_desc_obj.get("description", "")
                value_desc = human_desc_obj.get("value_description", "")
                profile = profile_map.get(f"{original_table_name}.{original_col_name}", {})
                sample_values = profile.get("sample_values", [])
                doc_text = f"Column '{col_name_alias}' in table '{table_name_alias}'.\n"
                if human_desc:
                    doc_text += f"Description: {human_desc}\n"
                if value_desc:
                    doc_text += f"Value Meanings: {value_desc}\n"
                if sample_values:
                    doc_text += f"Sample values: {sample_values}\n"
                doc_id = f"{db_id}::{original_table_name}::{original_col_name}"
                all_documents.append(doc_text.strip())
                all_metadatas.append({
                    "db_id": db_id, "type": "column", "table": table_name_alias,
                    "name": col_name_alias, "original_table": original_table_name,
                    "original_name": original_col_name,
                })
                all_ids.append(doc_id)
        if len(all_ids) != len(set(all_ids)):
            raise ValueError("Duplicate IDs found before adding to ChromaDB.")
        batch_size = 512
        logger.info(f"Adding {len(all_ids)} documents to ChromaDB...")
        for i in tqdm(range(0, len(all_ids), batch_size), desc="Adding to ChromaDB"):
            self.collection.add(
                ids=all_ids[i:i + batch_size],
                documents=all_documents[i:i + batch_size],
                metadatas=all_metadatas[i:i + batch_size],
            )
        logger.info(f"ChromaDB populated with {self.collection.count()} items.")

    def get_relevant_schema_items(self, question: str, db_id: str, n_results: int = 30) -> List[Dict]:
        if self.collection is None:
            return self._keyword_relevant_schema_items(question, db_id, n_results)
        results = self.collection.query(query_texts=[question], n_results=n_results, where={"db_id": db_id})
        return results['metadatas'][0] if results['metadatas'] else []

    def _keyword_relevant_schema_items(self, question: str, db_id: str, n_results: int = 30) -> List[Dict]:
        db_schema = self.db_info_map.get(db_id)
        if not db_schema:
            return []

        query_terms = set(re.findall(r"[a-z0-9]+", question.lower()))
        scored = []

        for i, table_name_alias in enumerate(db_schema['table_names']):
            original_table_name = db_schema['table_names_original'][i]
            table_text = f"{table_name_alias} {original_table_name}".lower().replace("_", " ")
            table_terms = set(re.findall(r"[a-z0-9]+", table_text))
            table_score = len(query_terms & table_terms)
            scored.append((
                table_score,
                {"db_id": db_id, "type": "table", "name": table_name_alias, "original_name": original_table_name},
            ))

            for j, (tbl_idx, col_name_alias) in enumerate(db_schema['column_names']):
                if tbl_idx != i:
                    continue
                original_col_name = db_schema['column_names_original'][j][1]
                col_text = f"{table_name_alias} {original_table_name} {col_name_alias} {original_col_name}".lower().replace("_", " ")
                col_terms = set(re.findall(r"[a-z0-9]+", col_text))
                col_score = len(query_terms & col_terms)
                scored.append((
                    col_score,
                    {
                        "db_id": db_id,
                        "type": "column",
                        "table": table_name_alias,
                        "name": col_name_alias,
                        "original_table": original_table_name,
                        "original_name": original_col_name,
                    },
                ))

        scored.sort(key=lambda item: item[0], reverse=True)
        relevant = [item for score, item in scored if score > 0][:n_results]
        if relevant:
            return relevant

        fallback = []
        for i, table_name_alias in enumerate(db_schema['table_names'][:5]):
            fallback.append({
                "db_id": db_id,
                "type": "table",
                "name": table_name_alias,
                "original_name": db_schema['table_names_original'][i],
            })
        return fallback

    def get_focused_schema_and_map(self, db_id: str, relevant_items: List[Dict]) -> Tuple[str, str]:
        db_schema = self.db_info_map[db_id]
        human_meta = self.metadata_service.get_descriptions(db_id)
        relevant_tables = {item['table'] for item in relevant_items if item['type'] == 'column'}
        relevant_tables.update({item['name'] for item in relevant_items if item['type'] == 'table'})
        for _ in range(2):
            fk_tables_to_add = set()
            for i, table_name_alias in enumerate(db_schema['table_names']):
                if table_name_alias in relevant_tables:
                    for fk in db_schema.get('foreign_keys', []):
                        if not isinstance(fk, (list, tuple)) or len(fk) != 2:
                            continue
                        col_idx_from, col_idx_to = fk
                        if not all(isinstance(idx, int) and idx < len(db_schema['column_names']) for idx in [col_idx_from, col_idx_to]):
                            continue
                        tbl_idx_from = db_schema['column_names'][col_idx_from][0]
                        tbl_idx_to = db_schema['column_names'][col_idx_to][0]
                        if tbl_idx_from == i:
                            fk_tables_to_add.add(db_schema['table_names'][tbl_idx_to])
                        if tbl_idx_to == i:
                            fk_tables_to_add.add(db_schema['table_names'][tbl_idx_from])
            if not fk_tables_to_add.difference(relevant_tables):
                break
            relevant_tables.update(fk_tables_to_add)
        schema_str, schema_map_str = "", ""
        for i, table_name_alias in enumerate(db_schema['table_names']):
            if table_name_alias not in relevant_tables:
                continue
            original_table_name = db_schema['table_names_original'][i]
            schema_str += f"Table: {table_name_alias}\n"
            schema_map_str += f"Table '{table_name_alias}' -> `{original_table_name}`\n"
            for j, (tbl_idx, col_name_alias) in enumerate(db_schema['column_names']):
                if tbl_idx == i:
                    original_col_name = db_schema['column_names_original'][j][1]
                    col_type = db_schema['column_types'][j]
                    key = f"{original_table_name}.{original_col_name}"
                    desc_obj = human_meta.get(key, {})
                    desc = desc_obj.get("description")
                    val_desc = desc_obj.get("value_description")
                    schema_str += f"  - Column: {col_name_alias} (type: {col_type})\n"
                    if desc:
                        schema_str += f"    Description: {desc}\n"
                    if val_desc:
                        schema_str += f"    Value Meanings: {val_desc}\n"
                    schema_map_str += f"  Column '{col_name_alias}' -> `{original_col_name}`\n"
            schema_str += "\n"
        return schema_str.strip(), schema_map_str.strip()
