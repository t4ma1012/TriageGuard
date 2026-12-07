"""Chia dữ liệu chống rò rỉ (T8). Ghi data/processed/splits/*.parquet + results/data_audit/splits_summary.json.

Rieger-178 (rieger_folds.parquet: alert_id, protocol, repeat, fold):
  - protocol "random": stratified 5-fold ngẫu nhiên (đối chiếu giao thức của bài gốc), 3 lần lặp.
  - protocol "group":  stratified group 5-fold, nhóm = rule id (cùng rule không ở cả train và test), 3 lần lặp.
AIT-ADS (ait_split.parquet: alert_id, main, temporal, ruleout):
  - main     : leave-scenario-out — train/val/test theo kịch bản (configs/data.yaml: splits.ait).
  - temporal : UC6-b — 5 kịch bản diễn ra sớm nhất làm train, 3 kịch bản muộn nhất làm test.
  - ruleout  : UC6-a — trong split main, một phần rule (chọn ngẫu nhiên có seed trong các rule có TP ở test)
               bị loại khỏi train; test chỉ gồm alert của các rule đó ("rule chưa thấy").
Mẫu LLM (llm_sample.parquet: alert_id, set, stratum, weight): mẫu phân tầng theo label_tp × triage_priority
  trong val và test của split main; tầng TP lấy hết, tầng FP lấy ngẫu nhiên; weight = N_tầng / n_tầng.
"""
import json
import os

import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedGroupKFold, StratifiedKFold

from src.data.schema import CFG

OUT = "data/processed/splits"


def rieger_folds(df, seed, k=5, repeats=3):
    rows = []
    y = df.label_tp.astype(int).values
    for r in range(repeats):
        for proto, cv, groups in [
            ("random", StratifiedKFold(k, shuffle=True, random_state=seed + r), None),
            ("group", StratifiedGroupKFold(k, shuffle=True, random_state=seed + r), df["rule_id" if "rule_id" in df else "rule_desc"].fillna("NA").values),
        ]:
            for f, (_, te) in enumerate(cv.split(df, y, groups)):
                rows += [(df.alert_id.iat[i], proto, r, f) for i in te]
    return pd.DataFrame(rows, columns=["alert_id", "protocol", "repeat", "fold"])


def ait_splits(df, cfg, seed):
    sp = pd.DataFrame({"alert_id": df.alert_id})
    role = {sc: name for name in ("train", "val", "test") for sc in cfg["main"][name]}
    sp["main"] = df.scenario.map(role)
    start = df.groupby("scenario").ts.min().sort_values()
    early = set(start.index[:5])
    sp["temporal"] = np.where(df.scenario.isin(early), "train", "test")
    # UC6-a: rule có TP trong test; chọn ngẫu nhiên một phần làm "rule chưa thấy"
    test_tp_rules = sorted(df.loc[(sp.main == "test") & df.label_tp, "rule_id"].unique())
    rng = np.random.default_rng(seed)
    k = max(1, int(round(len(test_tp_rules) * cfg["ruleout_frac"])))
    held = set(rng.choice(test_tp_rules, size=k, replace=False))
    sp["ruleout"] = None
    sp.loc[(sp.main == "train") & ~df.rule_id.isin(held), "ruleout"] = "train"
    sp.loc[(sp.main == "test") & df.rule_id.isin(held), "ruleout"] = "test"
    return sp, sorted(held)


def llm_sample(df, sp, n_fp, seed):
    parts = []
    for s_name, n in n_fp.items():
        d = df[sp.main.values == s_name].copy()
        d["stratum"] = np.where(d.label_tp, "TP_" + d.triage_priority, "FP")
        for st, g in d.groupby("stratum"):
            take = g if st != "FP" else g.sample(min(n, len(g)), random_state=seed)
            parts.append(pd.DataFrame({"alert_id": take.alert_id, "set": s_name, "stratum": st,
                                       "weight": len(g) / len(take)}))
    return pd.concat(parts, ignore_index=True)


def main():
    seed = CFG["seed"]
    cfg = CFG["splits"]
    os.makedirs(OUT, exist_ok=True)
    rg = pd.read_parquet(CFG["rieger"]["out"])
    rf = rieger_folds(rg, seed)
    rf.to_parquet(f"{OUT}/rieger_folds.parquet", index=False)
    ait = pd.read_parquet(CFG["ait"]["out"])
    sp, held = ait_splits(ait, cfg["ait"], seed)
    sp.to_parquet(f"{OUT}/ait_split.parquet", index=False)
    ls = llm_sample(ait, sp, cfg["llm_sample_fp"], seed)
    ls.to_parquet(f"{OUT}/llm_sample.parquet", index=False)
    summ = {
        "ait_main": ait.groupby([sp.main, ait.label_tp]).size().unstack(fill_value=0).to_dict(),
        "ait_main_tp_priority": ait[ait.label_tp].groupby([sp.main[ait.label_tp], "triage_priority"]).size().unstack(fill_value=0).to_dict(),
        "ait_temporal": ait.groupby([sp.temporal, ait.label_tp]).size().unstack(fill_value=0).to_dict(),
        "ait_ruleout_held_rules": held,
        "ait_ruleout": ait.groupby([sp.ruleout, ait.label_tp]).size().unstack(fill_value=0).to_dict(),
        "llm_sample": ls.groupby(["set", "stratum"]).agg(n=("alert_id", "size"), weight=("weight", "first")).reset_index().to_dict("records"),
    }
    os.makedirs("results/data_audit", exist_ok=True)
    with open("results/data_audit/splits_summary.json", "w") as f:
        json.dump(summ, f, indent=1, default=str)
    print(json.dumps(summ, indent=1, default=str)[:3000])


if __name__ == "__main__":
    main()
