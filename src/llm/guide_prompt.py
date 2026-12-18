"""Portable GUIDE prompt-sensitivity worker: Qwen3 then Gemma3, new system prompt, separate caches."""
import json
import sys
from pathlib import Path

from src.llm import guide, guide_gemma
from src.llm.cache import JsonlCache
from src.llm.client import OllamaClient
from src.llm.parse import OUTPUT_SCHEMA
from src.llm.runner import run_items

ARMS = {"qwen": guide, "gemma": guide_gemma}  # model and options come from the original workers


def run(items, client, root, arm):
    m = ARMS[arm]
    return run_items(items, lambda row: row["messages"], client,
                     JsonlCache(root / f"guide_prompt_{arm}_cache.jsonl"), m.MODEL, m.OPTIONS, OUTPUT_SCHEMA,
                     lambda _: dict(is_true_positive=True, priority="medium", confidence=0.5),
                     root / f"guide_prompt_{arm}_predictions.jsonl")


def snapshot(client, arm, root):
    """Ollama version, full model digest and GPU/CPU split while the model is still loaded."""
    get = lambda path: client.session.get(f"{client.base_url}{path}", timeout=30).json()  # noqa: E731
    model = ARMS[arm].MODEL
    ps = [x for x in get("/api/ps").get("models", []) if x.get("name") == model]
    info = dict(arm=arm, model=model, ollama_version=get("/api/version").get("version"),
                digest=next((x.get("digest") for x in get("/api/tags").get("models", [])
                             if x.get("name") == model), None),
                size=sum(x.get("size", 0) for x in ps), size_vram=sum(x.get("size_vram", 0) for x in ps))
    info["gpu_fraction"] = info["size_vram"] / info["size"] if info["size"] else None
    (root / f"environment_{arm}.json").write_text(json.dumps(info, indent=2) + "\n")
    print(arm, info, flush=True)
    if not info["gpu_fraction"] or info["gpu_fraction"] < .99:
        print("CANH BAO: co CPU offload hoac khong doc duoc; do tre khong so sanh duoc, du doan van hop le.")


if __name__ == "__main__":
    rows = json.loads(Path("requests.json").read_text(encoding="utf-8"))
    if len(rows) != 1200 or len({r["alert_id"] for r in rows}) != 1200:
        raise ValueError("Invalid GUIDE input")
    check = sys.argv[1:] == ["--check"]
    arms = [a for a in ARMS if not sys.argv[1:] or check or a in sys.argv[1:]]
    if sys.argv[1:] and not check and not set(sys.argv[1:]) <= set(ARMS):
        raise SystemExit("Usage: python -m src.llm.guide_prompt [--check | qwen | gemma]")
    client, root = OllamaClient(), Path("check" if check else ".")
    root.mkdir(exist_ok=True)
    for arm in arms:  # sequential: the 6 GB GPU holds one model at a time
        out = run(rows[:3] if check else rows, client, root, arm)
        print(arm, "done", len(out), [r["source"] for r in out[:3]], flush=True)
        snapshot(client, arm, root)
