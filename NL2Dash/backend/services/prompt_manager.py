"""
Prompt manager: few-shot example retrieval using ChromaDB.
"""
import json
import logging
from pathlib import Path
from typing import List, Dict

import chromadb
import pandas as pd
from tqdm import tqdm

logger = logging.getLogger("Text2SQL")


class PromptManager:
    def __init__(self, training_data: List[Dict], cache_path: Path = None):
        for i, item in enumerate(training_data):
            item['global_id'] = i
        self.df = pd.DataFrame(training_data)
        persist_dir = str(cache_path / "chroma_fewshot") if cache_path else "./chroma_fewshot"
        self.client = chromadb.PersistentClient(path=persist_dir)
        self.collection = self.client.get_or_create_collection(name="bird_few_shot_examples_st")
        self._initialize_collection()

    def _initialize_collection(self):
        if self.collection.count() > 0:
            logger.info(f"Few-shot collection already populated ({self.collection.count()} items). Skipping.")
            return
        if len(self.df) == 0:
            logger.info("No training data provided. Few-shot disabled.")
            return
        logger.info(f"Populating few-shot example collection ({len(self.df)} examples)...")
        examples = self.df.to_dict('records')
        ids = [str(ex['global_id']) for ex in examples]
        documents = [ex['question'] for ex in examples]
        metadatas = [{"db_id": ex['db_id'], "global_id": ex['global_id'], "difficulty": ex.get('difficulty', 'moderate')} for ex in examples]
        batch_size = 2000
        for i in tqdm(range(0, len(ids), batch_size), desc="Embedding few-shot examples", unit="batch"):
            self.collection.add(ids=ids[i:i + batch_size], documents=documents[i:i + batch_size], metadatas=metadatas[i:i + batch_size])
        logger.info(f"Few-shot collection populated with {self.collection.count()} items.")

    def get_few_shot_examples(self, question: str, db_id: str, difficulty: str, num_examples: int = 3) -> str:
        difficulty = 'challenging' if difficulty == 'hard' else difficulty
        try:
            results = self.collection.query(query_texts=[question], n_results=num_examples, where={"$and": [{"db_id": db_id}, {"difficulty": difficulty}]})
        except Exception:
            results = {'ids': [[]], 'metadatas': [[]]}
        if len(results['ids'][0]) < num_examples:
            needed = num_examples - len(results['ids'][0])
            try:
                other_results = self.collection.query(query_texts=[question], n_results=needed, where={"db_id": db_id})
                existing_ids = set(results['ids'][0])
                for i, new_id in enumerate(other_results['ids'][0]):
                    if new_id not in existing_ids:
                        for key in results:
                            results[key][0].append(other_results[key][0][i])
            except Exception:
                pass
        if not results['metadatas'] or not results['metadatas'][0]:
            return "No relevant examples found for this database."
        example_global_ids = [meta['global_id'] for meta in results['metadatas'][0]]
        examples = self.df[self.df['global_id'].isin(example_global_ids)].to_dict('records')
        examples.sort(key=lambda x: example_global_ids.index(x['global_id']))
        formatted = []
        for i, ex in enumerate(examples, 1):
            formatted.append(
                f"--- Example {i} (Difficulty: {ex.get('difficulty', 'N/A')}) ---\n"
                f"Natural Language Question: \"{ex['question']}\"\n"
                f"Evidence/Hint: \"{ex.get('evidence', '')}\"\n"
                f"Correct SQL Query:\n```sql\n{ex['SQL']}\n```"
            )
        return "\n\n".join(formatted)

    @staticmethod
    def load_prompt_template(name: str) -> str:
        prompt_path = Path("backend/prompts") / f"{name}.txt"
        if not prompt_path.exists():
            raise FileNotFoundError(f"Prompt template not found: {prompt_path}")
        with open(prompt_path, 'r', encoding='utf-8') as f:
            return f.read()
