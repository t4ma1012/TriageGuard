"""Rieger-178: verify ids and denominators of the SAVED results and restate them on common rows. No model is run.

python -B -m src.rieger_saved --primary /path/to/checkout   -> results/rieger_saved/results.json
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from src.eval.metrics import PRIO, macro_f1, wilson
from src.guide_raid import sha

LEVELS = [(15, "critical"), (12, "high"), (7, "medium"), (0, "low")]


def binary(y, yhat):
    """yhat True = predicted TP. missed = TP predicted not-TP (would be closed)."""
    tp, fp = int((y & yhat).sum()), int((~y & yhat).sum())
    missed = int((y & ~yhat).sum())
    return dict(n=len(y), tp=int(y.sum()), fp=int((~y).sum()), missed_tp=missed, missed_tp_wilson95=wilson(missed, int(y.sum())),
                false_alarms=fp, cleared_fp=int((~y & ~yhat).sum()), f1_tp=2 * tp / (2 * tp + fp + missed),
                macro_f1=float(macro_f1(y, yhat)))


def main(primary):
    raw = [json.loads(x) for x in next((primary / "data/raw/rieger178").glob("2_alerts*.jsonl")).open() if x.strip()]
    lab, level = {r["id"]: r["label"] == "TP" for r in raw}, {r["id"]: int(r["rule_level"]) for r in raw}
    ref = pd.read_parquet(primary / "data/processed/rieger.parquet").set_index("alert_id")
    base = pd.read_parquet(primary / "results/uc1/baseline_preds_rieger.parquet")
    assert len(raw) == len(lab) == len(ref) == 178 and ref.label_tp.to_dict() == lab
    mapped = {i: next(p for lo, p in LEVELS if v >= lo) for i, v in level.items()}
    assert ref.rule_priority.to_dict() == mapped
    files, llm = {}, {}
    for machine, root in (("machine1", Path("results/llm/rieger")), ("machine2", Path("results/machine2/llm/rieger"))):
        for name in ("rieger_main", "rieger_hidden"):
            path = root / f"{name}.jsonl"
            llm[name, machine] = pd.read_json(path, lines=True).set_index("alert_id")
            files[str(path)] = sha(path)
    ids = llm["rieger_main", "machine1"].index
    out, y = {}, ref.label_tp[ids].to_numpy(bool)
    for (name, machine), p in llm.items():
        assert p.index.is_unique and set(p.index) == set(ids) <= set(lab) and len(p) == 170
        p = p.loc[ids]
        out[f"qwen3_{name}_{machine}"] = binary(y, p.is_true_positive.to_numpy(bool)) | dict(
            fallback=int((p.source != "llm").sum()),
            priority_macro_f1={c: float(macro_f1(ref[c][ids].to_numpy(), p.priority.to_numpy(), labels=PRIO))
                               for c in ("rule_priority", "triage_priority")})
    for protocol in ("random", "group"):
        for rows, keep in (("178", list(lab)), ("same_170", list(ids))):
            runs = []
            for _, d in base[(base.setting == f"rieger_{protocol}") & (base.model == "linsvm") & (base.task == "tp")].groupby("repeat"):
                d = d.set_index("alert_id")
                assert d.index.is_unique and set(d.index) == set(lab)
                assert ((d.y_true == "True") == ref.label_tp[d.index]).all()
                runs.append(binary(ref.label_tp[keep].to_numpy(bool), (d.y_pred[keep] == "True").to_numpy()))
            out[f"svm_cv_{protocol}_{rows}"] = dict(repeats=len(runs), n=runs[0]["n"], tp=runs[0]["tp"], fp=runs[0]["fp"],
                missed_tp=[r["missed_tp"] for r in runs], false_alarms=[r["false_alarms"] for r in runs],
                f1_tp=float(np.mean([r["f1_tp"] for r in runs])), macro_f1=float(np.mean([r["macro_f1"] for r in runs])))
    saved = pd.read_csv("results/uc1/rieger_metrics.csv", index_col=0)
    for k, q in (("llm/rieger_main", "qwen3_rieger_main_machine1"), ("llm/rieger_hidden", "qwen3_rieger_hidden_machine1"),
                 ("rieger_random/linsvm", "svm_cv_random_178"), ("rieger_group/linsvm", "svm_cv_group_178")):
        assert np.allclose(saved.loc[k, ["macro_f1", "f1_tp"]].astype(float), [out[q]["macro_f1"], out[q]["f1_tp"]])
    res = dict(status="Saved results only; nothing was rerun. Reference evidence, not a replication of the RAID studies",
               labels=dict(tp_fp="manual, from the authors", tp=104, fp=74,
                           priority="NOT manual: a fixed map of Wazuh rule.level (178/178 rows verified)"),
               ids=dict(all=178, llm_evaluated=170, excluded_as_few_shot_examples=8,
                        excluded_tp=int(sum(lab[i] for i in set(lab) - set(ids)))),
               protocol_differences=["Qwen3: 4 fixed examples taken from the same 178, 8 candidate examples excluded, one pass on 170",
                                     "SVM: out-of-fold predictions on all 178, 5 folds x 3 repeats; random folds share rules, group folds do not",
                                     "Published Rieger LLMs were zero-shot on all 178 with other models: not comparable with this Qwen3 run"],
               results=out, saved_metrics_table_reproduced=True, input_sha256=files)
    Path("results/rieger_saved").mkdir(parents=True, exist_ok=True)
    Path("results/rieger_saved/results.json").write_text(json.dumps(res, indent=2) + "\n")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--primary", type=Path, required=True)
    main(ap.parse_args().primary)
