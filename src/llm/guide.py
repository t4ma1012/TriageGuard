"""Portable GUIDE inference worker for machine 2."""
import json
from pathlib import Path

from src.llm.cache import JsonlCache, cache_key
from src.llm.client import OllamaClient
from src.llm.parse import OUTPUT_SCHEMA
from src.llm.runner import run_items

MODEL = "qwen3:8b"
OPTIONS = dict(temperature=0.0, seed=0, num_ctx=8192, num_thread=8, num_predict=256, think=False)


def request_key(row):
    return cache_key(MODEL, row["messages"], OUTPUT_SCHEMA, OPTIONS)


def run(items, client, root):
    cache = JsonlCache(root / "guide_cache.jsonl")
    return run_items(items, lambda row: row["messages"], client, cache, MODEL, OPTIONS,
                     OUTPUT_SCHEMA, lambda _: dict(is_true_positive=True, priority="medium",
                                                  confidence=0.5), root / "guide_predictions.jsonl")


if __name__ == "__main__":
    rows = json.loads(Path("requests.json").read_text(encoding="utf-8"))
    if len(rows) != 1200 or len({r["alert_id"] for r in rows}) != 1200:
        raise ValueError("Invalid GUIDE input")
    print("Running 1200 GUIDE incidents. Resume with the same command.", flush=True)
    results = run(rows, OllamaClient(), Path("."))
    print("Completed", len(results), "incidents. Return guide_predictions.jsonl.")
