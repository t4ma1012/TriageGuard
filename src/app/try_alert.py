"""Tab "Thử alert": dán 1 alert Wazuh JSON (thô, lồng nhau) → chuẩn hoá + ẩn danh → LLM (cache, hoặc gọi Ollama nếu bật live)
và baseline Logistic Regression (huấn luyện trên AIT train lấy mẫu) để so sánh."""
import json
import os
import time

import pandas as pd

from src.baselines import models
from src.data.schema import extract_fields, render
from src.llm.cache import JsonlCache, cached_chat
from src.llm.client import OllamaClient
from src.llm.experiment import DEFAULTS, examples_for
from src.llm.parse import OUTPUT_SCHEMA, parse_output
from src.llm.prompts import build_messages


def to_item(raw: str) -> dict:
    alert = json.loads(raw)
    lvl = int(alert.get("rule", {}).get("level", 0))
    src = "suricata" if "alert" in alert.get("data", {}) else "wazuh"
    return {"alert_id": "pasted", "fields": json.dumps(extract_fields(alert)), "rule_level": lvl, "source": src,
            "label_tp": False, "triage_priority": "low", "rule_priority": "low"}


def winner():
    p = "results/llm/selection.json"
    return json.load(open(p))["winner"] if os.path.exists(p) else {"model": "qwen3:4b", "k": 4}


def llm(item: dict, live: bool):
    w = winner()
    c = {**DEFAULTS, "k": w["k"]}
    msgs = build_messages(item, examples_for("ait", w["k"]).to_dict("records"))
    opts = {"temperature": c["temperature"], "seed": c["seed"], "num_ctx": c["num_ctx"], "num_thread": c["num_thread"],
            "num_predict": c["num_predict"], "think": False}
    cache = JsonlCache(f"results/cache/{w['model'].replace(':', '_')}.jsonl")
    t0 = time.perf_counter()
    try:
        res, hit = cached_chat(OllamaClient() if live else None, cache, w["model"], msgs, OUTPUT_SCHEMA, opts)
    except KeyError:
        return {"error": "Không có trong cache — bật 'Gọi LLM thật' (cần Ollama đang chạy)."}
    except Exception as e:  # Ollama không chạy
        return {"error": f"Lỗi gọi LLM: {e}"}
    return {**parse_output(res["content"]), "model": w["model"], "from_cache": hit, "latency_s": time.perf_counter() - t0}


def baseline_train(n_fp=5000, seed=42):
    """shortcut: LR huấn luyện trên tất cả TP + 5000 FP của AIT train cho nhanh (~giây); kết quả chính dùng toàn bộ train."""
    from src.llm.experiment import load
    df = load("ait")
    sp = pd.read_parquet("data/processed/splits/ait_split.parquet")
    tr = df[sp.main.values == "train"]
    return pd.concat([tr[tr.label_tp], tr[~tr.label_tp].sample(n_fp, random_state=seed)])


def baseline(item: dict, train: pd.DataFrame):
    test = pd.DataFrame([item])
    tp = models.fit_predict(train, test, model="logreg", task="tp", seed=42, tune=False).iloc[0]
    pr = models.fit_predict(train, test, model="logreg", task="triage_priority", seed=42, tune=False).iloc[0]
    return {"is_true_positive": bool(tp.y_pred), "proba_tp": float(tp.proba_tp), "priority": pr.y_pred}


def show_text(item):
    return render(json.loads(item["fields"]), rule_level=item["rule_level"])
