"""T13 pilot: 20 alert Rieger (phân tầng TP/FP, loại ví dụ few-shot), k ∈ {0, 4}; đo thời gian, % JSON hợp lệ, độ đúng sơ bộ.
Chạy: uv run python -m src.llm.pilot --model qwen3:4b  -> results/pilot/<model>.json"""
import argparse
import json
import os

import pandas as pd

from src.llm.experiment import client, load, rieger_excluded, run_config


def pilot_items(n=20, seed=42):
    df = load("rieger")
    df = df[~df.alert_id.isin(rieger_excluded())]
    return pd.concat([g.sample(n // 2, random_state=seed) for _, g in df.groupby("label_tp")])  # pandas 3: apply bỏ cột nhóm


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--n", type=int, default=20)
    a = ap.parse_args()
    items = pilot_items(a.n)
    truth = items.set_index("alert_id")
    out = {}
    for k in (0, 4):
        name = f"pilot_{a.model.replace(':', '_')}_k{k}"
        r = run_config({"name": name, "model": a.model, "k": k}, items, "rieger", client=client(), out_dir="results/pilot")
        acc = (r.is_true_positive.values == truth.loc[r.alert_id, "label_tp"].values).mean()
        out[f"k{k}"] = {
            "n": len(r), "valid_first": float(r.valid_first.mean()), "fallback": int((r.source != "llm").sum()),
            "acc_tp": float(acc), "prompt_tokens_mean": float(r.prompt_tokens.mean()),
            "prefill_s_mean": float(r.prompt_eval_s.mean()), "gen_s_mean": float(r.eval_s.mean()),
            "wall_s_p50": float(r.wall_s.median()), "wall_s_p95": float(r.wall_s.quantile(0.95)),
        }
        print(k, out[f"k{k}"], flush=True)
    os.makedirs("results/pilot", exist_ok=True)
    json.dump(out, open(f"results/pilot/{a.model.replace(':', '_')}.json", "w"), indent=1)


if __name__ == "__main__":
    main()
