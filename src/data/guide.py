"""Microsoft GUIDE, Amendment 8. Two streaming passes per split."""
import json
from pathlib import Path

import pandas as pd

KEY = ["OrgId", "IncidentId"]
TP, FP, BP = "TruePositive", "FalsePositive", "BenignPositive"
GRADES = [TP, FP, BP]
FEATURES = ["AlertTitle", "Category", "MitreTechniques", "DetectorId", "EntityType"]


def chunks(path, cols):
    return pd.read_csv(path, usecols=KEY + cols, dtype=str, keep_default_na=False,
                       chunksize=250_000, encoding="utf-8-sig")


def population(path):
    parts, rows = [], 0
    for df in chunks(path, ["IncidentGrade"]):
        rows += len(df)
        parts.append(df.drop_duplicates())
    pool = pd.concat(parts).drop_duplicates().rename(columns={"IncidentGrade": "grade"})
    total = len(pool.drop_duplicates(KEY))
    pool = pool[pool.grade != ""]
    if pool.duplicated(KEY).any() or not pool.grade.isin(GRADES).all():
        raise ValueError(f"Conflicting or unknown grade in {path}")
    return pool.sort_values(KEY).reset_index(drop=True), rows, total


def draw(pool, sizes, seed):
    blocks = []
    for grade, n in zip(GRADES, sizes, strict=True):
        group = pool[pool.grade == grade]
        if n:
            block = group.sample(n, random_state=seed)
            block["weight"] = len(group) / n
            blocks.append(block)
    return pd.concat(blocks).sample(frac=1, random_state=seed)


def incident_text(df):
    alerts = df.sort_values(["Timestamp", "AlertId"]).drop_duplicates("AlertId")
    lines = [
        f"alert {i}: detector={a.DetectorId} title_id={a.AlertTitle} "
        f"category={a.Category} mitre={a.MitreTechniques or 'none'}"
        for i, a in enumerate(alerts.head(20).itertuples(), 1)
    ]
    counts = df.EntityType.value_counts().sort_index()
    lines.append("entities: " + ", ".join(f"{k}={v}" for k, v in counts.items()))
    if len(alerts) > 20:
        lines.append(f"alerts_in_incident: {len(alerts)}")
    return "\n".join(lines)


def build(raw_dir="data/raw/guide", out_dir="data/processed", seed=42, n_eval=1200,
          n_train=5000, n_fewshot=200, results_dir="results/guide"):
    if min(n_eval, n_train) < 3 or n_fewshot < 4 or n_fewshot % 2:
        raise ValueError("Need all grades and an even, balanced few-shot pool")
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    summary = {"seed": seed}
    train_ids = None
    for split, name, n in [("Train", "train", n_train), ("Test", "eval", n_eval)]:
        path = Path(raw_dir) / f"GUIDE_{split}.csv"
        pool, rows, total = population(path)
        ids = pd.MultiIndex.from_frame(pool[KEY])
        if train_ids is None:
            train_ids = ids
        elif ids.isin(train_ids).any():
            raise ValueError("Train/test incident overlap")
        samples = {name: draw(pool, [n // 3 + int(i < n % 3) for i in range(3)], seed)}
        if name == "train":
            half = n_fewshot // 2
            samples["fewshot"] = draw(pool.drop(samples[name].index),
                                      [half, half // 2, half - half // 2], seed)
        summary[split] = {"rows": rows, "total": total, "unlabeled": total - len(pool),
                          "population": pool.grade.value_counts().to_dict()}
        wanted = pd.concat(samples.values())[KEY]
        del pool
        parts = []
        for df in chunks(path, ["AlertId", "Timestamp", *FEATURES]):
            parts.append(df.merge(wanted, on=KEY, how="inner"))
        texts = {key: incident_text(group) for key, group in pd.concat(parts).groupby(KEY)}
        for tag, frame in samples.items():
            frame = frame.copy()
            frame["alert_id"] = "guide:" + frame.OrgId + "_" + frame.IncidentId
            frame["text"] = [texts[key] for key in frame[KEY].itertuples(index=False, name=None)]
            frame["label_tp"] = frame.grade == TP
            frame.drop(columns=KEY).to_parquet(out / f"guide_{tag}.parquet", index=False)
            summary[tag] = frame.groupby("grade").weight.agg(["size", "first"]).rename(
                columns={"first": "weight"}).to_dict("index")
        print(split, summary[split], flush=True)
    Path(results_dir).mkdir(parents=True, exist_ok=True)
    (Path(results_dir) / "sample_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    return summary


if __name__ == "__main__":
    build()
