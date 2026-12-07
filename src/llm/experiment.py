"""Chạy một cấu hình LLM trên một tập alert, ghi dự đoán + số đo (dùng cho pilot T13 và T14).

Cấu hình (dict): name, model, k, show_level, defended, long, drop_groups, temperature, seed, order_seed, num_ctx.
Dự đoán: results/llm/<dataset>/<name>.jsonl ; cache: results/cache/<model>.jsonl (commit vào git).
"""
import json
import os

import pandas as pd

from src.data.schema import CFG
from src.llm.cache import JsonlCache
from src.llm.client import OllamaClient
from src.llm.parse import OUTPUT_SCHEMA
from src.llm.prompts import build_messages, select_examples
from src.llm.runner import run_items

LONG_SCHEMA = {
    "type": "object",
    "properties": {**OUTPUT_SCHEMA["properties"],
                   "evidence_fields": {"type": "array", "items": {"type": "string"}},
                   "next_steps": {"type": "array", "items": {"type": "string"}}},
    "required": OUTPUT_SCHEMA["required"] + ["evidence_fields", "next_steps"],
    "additionalProperties": False,
}

DEFAULTS = dict(k=4, show_level=True, defended=False, long=False, drop_groups=(), temperature=0.0, seed=0,
                order_seed=None, num_ctx=8192, num_thread=8, num_predict=256, split_col="main", ex_exclude=None,
                prio="triage_priority")


def load(dataset):
    return pd.read_parquet(CFG[dataset]["out"])


def examples_for(dataset, k, seed=CFG["seed"], split_col="main", exclude_scenario=None):
    """Ví dụ few-shot cố định: AIT lấy từ train (leave-scenario-out); Rieger lấy từ chính bộ 178 và các ví dụ này
    bị loại khỏi tập đánh giá (xem eval_items)."""
    if dataset == "ait":
        df = load("ait")
        sp = pd.read_parquet("data/processed/splits/ait_split.parquet")
        pool = df[sp[split_col].values == "train"]  # UC6: ví dụ lấy từ train của đúng giao thức
        if exclude_scenario:  # hc_pool: không lấy ví dụ từ kịch bản đang đánh giá
            pool = pool[pool.scenario != exclude_scenario]
    else:
        pool = load("rieger")
    return select_examples(pool, max(k, 8), seed).iloc[:k]  # k ví dụ đầu của bộ 8 -> các k lồng nhau


def rieger_excluded():
    return set(examples_for("rieger", 8).alert_id)


def conservative_fallback(item):
    """Khi LLM lỗi hết lượt: không bao giờ đề xuất đóng — coi là TP, giữ mức rule, confidence thấp."""
    lvl = int(item["rule_level"])
    pr = "critical" if lvl >= 15 else "high" if lvl >= 12 else "medium" if lvl >= 7 else "low"
    return {"is_true_positive": True, "priority": pr, "confidence": 0.5}


def run_config(cfg, items: pd.DataFrame, dataset, client=None, out_dir="results/llm", fallback=conservative_fallback):
    c = {**DEFAULTS, **cfg}
    if c["long"]:
        c["num_predict"] = max(c["num_predict"], 512)  # rationale dài + evidence_fields dễ bị cắt ở 256
    exs = examples_for(dataset, c["k"], split_col=c["split_col"], exclude_scenario=c["ex_exclude"]).to_dict("records")
    opts = {"temperature": c["temperature"], "seed": c["seed"], "num_ctx": c["num_ctx"], "num_thread": c["num_thread"], "num_predict": c["num_predict"],
            "think": False}
    schema = LONG_SCHEMA if c["long"] else OUTPUT_SCHEMA

    def msgs(item):
        return build_messages(item, exs, show_level=c["show_level"], defended=c["defended"], long=c["long"],
                              drop_groups=tuple(c["drop_groups"]), order_seed=c["order_seed"], prio=c["prio"])

    out = f"{out_dir}/{dataset}/{c['name']}.jsonl"
    os.makedirs(os.path.dirname(out), exist_ok=True)
    cache = JsonlCache(f"results/cache/{c['model'].replace(':', '_').replace('/', '_')}.jsonl")
    rows = run_items(items.to_dict("records"), msgs, client, cache, c["model"], opts, schema, fallback, out)
    with open(out.replace(".jsonl", ".config.json"), "w") as f:
        json.dump(c, f, indent=1, default=list)
    return pd.DataFrame(rows)


def client():
    return OllamaClient()
