"""Portable GUIDE worker, exploratory second model (gemma3:4b). Separate cache and output from Qwen3."""
import json
import sys
from pathlib import Path

from src.llm.cache import JsonlCache, cache_key
from src.llm.client import OllamaClient
from src.llm.parse import OUTPUT_SCHEMA
from src.llm.runner import run_items

MODEL = "gemma3:4b"
# Same as the Qwen3 worker except `think`: Gemma3 has no thinking mode and Ollama may reject the field.
OPTIONS = dict(temperature=0.0, seed=0, num_ctx=8192, num_thread=8, num_predict=256)


def request_key(row):
    return cache_key(MODEL, row["messages"], OUTPUT_SCHEMA, OPTIONS)


def run(items, client, root):
    cache = JsonlCache(root / "guide_gemma_cache.jsonl")
    return run_items(items, lambda row: row["messages"], client, cache, MODEL, OPTIONS,
                     OUTPUT_SCHEMA, lambda _: dict(is_true_positive=True, priority="medium",
                                                  confidence=0.5), root / "guide_gemma_predictions.jsonl")


if __name__ == "__main__":
    rows = json.loads(Path("requests.json").read_text(encoding="utf-8"))
    if len(rows) != 1200 or len({r["alert_id"] for r in rows}) != 1200:
        raise ValueError("Invalid GUIDE input")
    if sys.argv[1:] == ["--check"]:  # 3 incidents in a separate folder
        client = OllamaClient()
        out = run(rows[:3], client, Path("check"))
        print([(r["source"], r["is_true_positive"], round(r["wall_s"], 1)) for r in out])
        loaded = [m for m in client.session.get(f"{client.base_url}/api/ps", timeout=30).json().get("models", [])
                  if m.get("name", "").startswith(MODEL)]
        gpu = sum(m.get("size_vram", 0) for m in loaded) / max(sum(m.get("size", 0) for m in loaded), 1)
        print(f"GPU {gpu:.0%}, CPU offload {1 - gpu:.0%} (also check `ollama ps`).")
        if gpu < .99:
            print("WARNING: CPU offload. Latency is NOT comparable to a full-GPU run; report it. "
                  "Predictions remain valid, so you may continue for quality metrics.")
        raise SystemExit(0 if out and all(r["source"] == "llm" for r in out) else "Smoke failed: fallback used.")
    print("Running 1200 GUIDE incidents with", MODEL, "Resume with the same command.", flush=True)
    results = run(rows, OllamaClient(), Path("."))
    print("Completed", len(results), "incidents. Return guide_gemma_predictions.jsonl.")
