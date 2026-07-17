"""
Evaluation service implementing the three BIRD-Bench metrics:
 - Execution Accuracy (EX)
 - Soft-F1 Score
 - Robust Value-Execution Score (R-VES)
"""
import time
import sqlite3
import logging
import uuid
from datetime import datetime
from typing import List, Dict, Any, Tuple
from pathlib import Path

import numpy as np
from func_timeout import func_timeout, FunctionTimedOut

logger = logging.getLogger("Text2SQL")


def _execute_sql_worker(args: Tuple) -> Dict:
    """Worker function for parallel SQL evaluation."""
    predicted_sql, ground_truth, db_path, idx, timeout, execute_func = args
    try:
        res, output = func_timeout(timeout, execute_func, args=(predicted_sql, ground_truth, db_path))
    except (KeyboardInterrupt, FunctionTimedOut, Exception) as e:
        res = 0
        output = {"ground_truth_res": "", "predicted_res": str(e)}
    return {"sql_idx": idx, "res": res, "gt_output": output.get('ground_truth_res', ''), "pred_output": output.get('predicted_res', '')}


class EvaluationService:
    """Evaluates Text-to-SQL predictions against ground truth using BIRD metrics."""

    def __init__(self, meta_time_out: float = 30.0, iterate_num: int = 2):
        self.meta_time_out = meta_time_out
        self.iterate_num = iterate_num
        self.runs_file = Path("eval_history.json")
        self.runs: Dict[str, Dict] = self._load_runs()

    def _load_runs(self) -> Dict[str, Dict]:
        if self.runs_file.exists():
            try:
                import json
                with open(self.runs_file, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception as e:
                logger.error(f"Failed to load evaluation history: {e}")
        return {}

    def _save_runs(self):
        try:
            import json
            with open(self.runs_file, "w", encoding="utf-8") as f:
                json.dump(self.runs, f, indent=2)
        except Exception as e:
            logger.error(f"Failed to save evaluation history: {e}")

    def clear_history(self):
        """Clear all stored evaluation history."""
        self.runs = {}
        if self.runs_file.exists():
            try:
                self.runs_file.unlink()
            except Exception as e:
                logger.error(f"Failed to delete {self.runs_file}: {e}")

    def delete_run(self, run_id: str) -> bool:
        """Delete a single evaluation run from history."""
        if run_id not in self.runs:
            return False
        del self.runs[run_id]
        self._save_runs()
        return True

    def evaluate(
        self,
        all_results: List[Dict],
        gt_queries: List[str],
        db_paths: List[str],
        difficulties: List[str],
        questions: List[str] = None,
        evidences: List[str] = None,
        provider: str = "gemini",
        model_name: str = "gemini-2.5-flash",
        save: bool = True,
    ) -> Dict[str, Any]:
        """Run full evaluation and return results."""
        run_id = str(uuid.uuid4())[:8]
        start_time = time.time()

        pred_queries = [r.get('sql_query', '-- FAILED') for r in all_results]
        query_pairs = list(zip(pred_queries, gt_queries, db_paths))

        logger.info("Evaluating Execution Accuracy (EX)...")
        ex_results = self._run_sqls(query_pairs, self._execute_ex, self.meta_time_out)

        logger.info("Evaluating Soft-F1 Score...")
        f1_results = self._run_sqls(query_pairs, self._execute_f1, self.meta_time_out)

        logger.info("Evaluating R-VES Score...")
        ves_results = self._run_sqls(query_pairs, self._execute_ves, self.meta_time_out * self.iterate_num)

        detailed_results = []
        for i, sample in enumerate(all_results):
            detailed_results.append({
                "question_id": i,
                "db_id": db_paths[i].split('/')[-2] if '/' in db_paths[i] else "unknown",
                "question": questions[i] if questions else "",
                "evidence": evidences[i] if evidences else "",
                "difficulty": difficulties[i],
                "gold_sql": gt_queries[i],
                "predicted_sql": pred_queries[i],
                "ex_score": ex_results[i]['res'],
                "f1_score": f1_results[i]['res'],
                "ves_score": ves_results[i]['res'],
                "gold_output": str(ex_results[i].get('gt_output', '')),
                "predicted_output": str(ex_results[i].get('pred_output', '')),
                "context_passed": sample.get('context', {}),
                "trace": sample.get('trace', []),
                "error": str(sample.get('error', '')),
            })

        scores = {
            'EX': self._compute_scores_by_diff([r['res'] for r in ex_results], difficulties),
            'F1': self._compute_scores_by_diff([r['res'] for r in f1_results], difficulties),
            'VES': self._compute_scores_by_diff([r['res'] for r in ves_results], difficulties),
        }

        duration = time.time() - start_time
        result = {
            "run_id": run_id,
            "timestamp": datetime.now().isoformat(),
            "total_samples": len(all_results),
            "ex_scores": scores['EX'],
            "f1_scores": scores['F1'],
            "ves_scores": scores['VES'],
            "detailed_results": detailed_results,
            "duration_seconds": round(duration, 2),
            "provider": provider,
            "model_name": model_name,
        }

        if save:
            self.runs[run_id] = result
            self._save_runs()
        return result

    def _run_sqls(self, sqls: List[Tuple], execute_func, timeout: float) -> List[Dict]:
        tasks = [(pred, gt, db, i, timeout, execute_func) for i, (pred, gt, db) in enumerate(sqls)]
        return [_execute_sql_worker(task) for task in tasks]

    def _execute_raw_sql(self, sql: str, db_path: str, return_time: bool = False) -> Any:
        start_time = time.time()
        try:
            with sqlite3.connect(f"file:{db_path}?mode=ro", uri=True) as conn:
                cursor = conn.cursor()
                cursor.execute(sql)
                rows = cursor.fetchall()
        except Exception as e:
            rows = f"SQL Execution Error: {e}"
        return (time.time() - start_time) if return_time else rows

    def _execute_ex(self, pred_sql: str, gt_sql: str, db_path: str) -> Tuple[int, Dict]:
        pred_res = self._execute_raw_sql(pred_sql, db_path)
        gt_res = self._execute_raw_sql(gt_sql, db_path)
        if isinstance(pred_res, str) or isinstance(gt_res, str):
            res = 0
        else:
            res = 1 if set(map(tuple, pred_res)) == set(map(tuple, gt_res)) else 0
        return res, {"predicted_res": pred_res, "ground_truth_res": gt_res}

    def _execute_f1(self, pred_sql: str, gt_sql: str, db_path: str) -> Tuple[float, Dict]:
        pred_res = self._execute_raw_sql(pred_sql, db_path)
        gt_res = self._execute_raw_sql(gt_sql, db_path)
        if isinstance(pred_res, str) or isinstance(gt_res, str):
            score = 0.0
        else:
            score = self._calculate_f1_score(pred_res, gt_res)
        return score, {"predicted_res": pred_res, "ground_truth_res": gt_res}

    def _execute_ves(self, pred_sql: str, gt_sql: str, db_path: str) -> Tuple[float, Dict]:
        pred_res = self._execute_raw_sql(pred_sql, db_path)
        gt_res = self._execute_raw_sql(gt_sql, db_path)
        if isinstance(pred_res, str) or isinstance(gt_res, str):
            return 0.0, {"predicted_res": pred_res, "ground_truth_res": gt_res}
        if set(map(tuple, pred_res)) != set(map(tuple, gt_res)):
            return 0.0, {"predicted_res": pred_res, "ground_truth_res": gt_res}

        diff_list = []
        for _ in range(self.iterate_num):
            pred_time = self._execute_raw_sql(pred_sql, db_path, return_time=True)
            gt_time = self._execute_raw_sql(gt_sql, db_path, return_time=True)
            if pred_time > 1e-6:
                diff_list.append(gt_time / pred_time)

        if not diff_list:
            return 1.0, {"predicted_res": pred_res, "ground_truth_res": gt_res}
        processed = self._clean_abnormal(diff_list)
        if not processed:
            return 1.0, {"predicted_res": pred_res, "ground_truth_res": gt_res}

        time_ratio = sum(processed) / len(processed)
        if time_ratio >= 2:
            score = 1.25
        elif time_ratio >= 1:
            score = 1.0
        elif time_ratio >= 0.5:
            score = 0.75
        elif time_ratio >= 0.25:
            score = 0.5
        else:
            score = 0.25
        return score, {"predicted_res": pred_res, "ground_truth_res": gt_res}

    @staticmethod
    def _calculate_f1_score(pred_res: List, gt_res: List) -> float:
        pred_set = set(map(tuple, pred_res))
        gt_set = set(map(tuple, gt_res))
        if not pred_set and not gt_set:
            return 1.0
        intersection = len(pred_set.intersection(gt_set))
        precision = intersection / len(pred_set) if pred_set else 0
        recall = intersection / len(gt_set) if gt_set else 0
        return 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0

    @staticmethod
    def _clean_abnormal(input_list: List[float]) -> List[float]:
        arr = np.array(input_list)
        mean, std = np.mean(arr), np.std(arr)
        if std > 1e-6:
            return [x for x in arr if (mean - 3 * std) <= x <= (mean + 3 * std)]
        return arr.tolist()

    def _compute_scores_by_diff(self, results: List, difficulties: List[str]) -> Dict:
        scores = {'simple': [], 'moderate': [], 'challenging': []}
        for i, diff in enumerate(difficulties):
            mapped = diff if diff in scores else 'challenging'
            if mapped in scores:
                scores[mapped].append(results[i])
        final = {level: (sum(lst) * 100 / len(lst)) if lst else 0.0 for level, lst in scores.items()}
        final['all'] = (sum(results) * 100 / len(results)) if results else 0.0
        return final

    def get_run(self, run_id: str) -> Dict:
        return self.runs.get(run_id, {})

    def get_all_runs(self) -> List[Dict]:
        return [
            {
                "run_id": r["run_id"],
                "timestamp": r["timestamp"],
                "total_samples": r["total_samples"],
                "ex_all": r["ex_scores"]["all"],
                "f1_all": r["f1_scores"]["all"],
                "ves_all": r["ves_scores"]["all"],
                "provider": r.get("provider", ""),
                "model_name": r.get("model_name", ""),
                "duration_seconds": r.get("duration_seconds", 0),
            }
            for r in self.runs.values()
        ]
