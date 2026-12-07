"""Baseline leave-one-scenario-out trên AIT (amendment 2026-11-29): dự đoán 'chưa thấy kịch bản' cho mọi alert TP
và một mẫu FP mỗi kịch bản, để so với LLM trên tập TP-HC gộp (hc_pool). Chỉ LR + Linear SVM (nhanh), không tuning.
Chạy: uv run python -m src.baselines.loso  → results/uc1/baseline_loso_ait.parquet"""
import pandas as pd

from src.baselines.models import fit_predict
from src.llm.experiment import load

OUT = "results/uc1/baseline_loso_ait.parquet"


def main(models=("logreg", "linsvm"), n_fp=2000, seed=42):
    df = load("ait")
    parts = []
    for sc in sorted(df.scenario.unique()):
        tr, te = df[df.scenario != sc], df[df.scenario == sc]
        te = pd.concat([te[te.label_tp], te[~te.label_tp].sample(min(n_fp, (~te.label_tp).sum()), random_state=seed)])
        for m in models:
            for task in ("tp", "triage_priority"):
                r = fit_predict(tr, te, model=m, task=task, seed=seed, tune=False)
                r["y_true"] = r["y_true"].astype(str)
                r["y_pred"] = r["y_pred"].astype(str)
                parts.append(r.assign(model=m, task=task, held_out=sc))
                print(sc, m, task, len(te), flush=True)
    pd.concat(parts).to_parquet(OUT)


if __name__ == "__main__":
    main()
