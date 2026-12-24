"""RAID plan step 1: which GUIDE organisations / incidents / TP are still unused?

Every earlier draw is re-derived from the raw CSVs with its recorded seed and compared, as a set, with the saved
manifest. Reads --primary only; writes aggregate counts (no identifiers, no content) to results/guide_raid/.
Run from the worktree:  python -B -m src.guide_raid_audit --primary /path/to/primary/checkout
"""
import argparse
import hashlib
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

from src.data.guide import GRADES, KEY, TP, chunks, draw, incident_text

OUT = Path("results/guide_raid")
TEXT_COLS = ["AlertId", "Timestamp", "DetectorId", "AlertTitle", "Category", "MitreTechniques", "EntityType"]


def keys(frame):
    return set(map(tuple, frame[KEY].astype(str).to_numpy()))


def from_alert_id(ids):
    return set(map(tuple, ids.str.extract(r"\Aguide:(\d+)_(\d+)\Z").to_numpy()))


def scan(path):
    """Distinct (org, incident, grade), raw row count, and the set of (org, alert) pairs."""
    parts, alerts, rows = [], [], 0
    for df in chunks(path, ["IncidentGrade", "AlertId"]):
        rows += len(df)
        parts.append(df[[*KEY, "IncidentGrade"]].drop_duplicates())
        alerts.append(df[["OrgId", "AlertId"]].drop_duplicates())
    inc = pd.concat(parts).drop_duplicates().rename(columns={"IncidentGrade": "grade"})
    return inc, rows, set(map(tuple, pd.concat(alerts).drop_duplicates().to_numpy()))


def labelled(inc):
    """Same pool, in the same order, as src.data.guide.population (so seeded draws replay exactly)."""
    pool = inc[inc.grade != ""]
    assert not pool.duplicated(KEY).any() and pool.grade.isin(GRADES).all()
    return pool.sort_values(KEY).reset_index(drop=True)


def replay(train_pool, test_pool):
    """Re-run every earlier sampling rule. Returns {name: set of (org, incident)}."""
    out = {}
    pub_train = draw(train_pool, [5000 // 3 + int(i < 5000 % 3) for i in range(3)], 42)
    out["published_svm_train"] = keys(pub_train)
    out["fewshot_pool"] = keys(draw(train_pool.drop(pub_train.index), [100, 50, 50], 42))
    out["published_eval_1200"] = keys(draw(test_pool, [400] * 3, 42))
    out["f1_train"] = keys(draw(train_pool, [20_000] * 3, 42))
    rest = test_pool[[k not in out["published_eval_1200"] for k in zip(test_pool.OrgId, test_pool.IncidentId)]]
    out["f1_holdout"] = keys(draw(rest, [2_000] * 3, 43))

    orgs = np.random.default_rng(42).permutation(np.sort(train_pool.OrgId.unique()))
    edges = np.cumsum([int(len(orgs) * s) for s in (.60, .15, .25)])[:-1]
    for (part, n), group in zip((("fit", 15_000), ("val", 4_000), ("test", 4_000)), np.split(orgs, edges)):
        out[f"seq_{part}"] = keys(draw(train_pool[train_pool.OrgId.isin(set(group))], [n] * 3, 42))

    used = {o for s in out.values() for o, _ in s}
    fresh = train_pool[~train_pool.OrgId.isin(used)]
    n = min(2_000, int(fresh.grade.value_counts().min()))
    out["history_holdout"] = keys(draw(fresh, [n] * 3, 44))
    return out


def saved_manifests(primary):
    proc, interim = primary / "data/processed", primary / "data/interim"
    out = {name: from_alert_id(pd.read_parquet(proc / f"guide_{f}.parquet", columns=["alert_id"]).alert_id)
           for name, f in (("published_svm_train", "train"), ("fewshot_pool", "fewshot"), ("published_eval_1200", "eval"))}
    for name, rel in (("f1_train", "guide_f1/train"), ("f1_holdout", "guide_f1/hold"),
                      ("history_holdout", "guide_history/hold_incidents")):
        out[name] = keys(pd.read_parquet(interim / f"{rel}.parquet", columns=KEY))
    seq = pd.read_parquet(interim / "guide_seq/incidents.parquet", columns=[*KEY, "part"])
    for part, g in seq.groupby("part"):
        out[f"seq_{part}"] = keys(g)
    return out


def counts(pool, orgs):
    sub = pool[pool.OrgId.isin(orgs)]
    tp = sub[sub.grade == TP].groupby("OrgId").size().sort_values(ascending=False)
    total = int(tp.sum())
    return dict(orgs_with_labelled_incidents=int(sub.OrgId.nunique()), incidents=len(sub),
                per_grade={g: int((sub.grade == g).sum()) for g in GRADES}, tp=total, tp_bearing_orgs=len(tp),
                tp_top1_share=float(tp.iloc[0] / total) if total else None,
                tp_top10_share=float(tp.iloc[:10].sum() / total) if total else None,
                tp_effective_orgs_inverse_herfindahl=float(total**2 / (tp**2).sum()) if total else 0.0,
                tp_per_tp_org_max=int(tp.iloc[0]) if total else 0)


def texts(path, wanted_orgs=None, wanted=None):
    frame = pd.DataFrame(sorted(wanted), columns=KEY) if wanted is not None else None
    parts = []
    for df in chunks(path, TEXT_COLS):
        parts.append(df.merge(frame, on=KEY) if frame is not None else df[df.OrgId.isin(wanted_orgs)])
    rows = pd.concat(parts)
    return {k: hashlib.sha1(incident_text(g).encode()).hexdigest() for k, g in rows.groupby(KEY)}


def main(primary):
    start = time.time()
    if (OUT / "audit.json").exists():
        raise SystemExit("results/guide_raid/audit.json exists; remove it to re-audit.")
    raw = {s: primary / f"data/raw/guide/GUIDE_{s}.csv" for s in ("Train", "Test")}
    scans = {s: scan(p) for s, p in raw.items()}
    pools = {s: labelled(scans[s][0]) for s in raw}
    ids = {s: keys(scans[s][0]) for s in raw}
    orgs = {s: set(scans[s][0].OrgId) for s in raw}

    partitions = {s: dict(bytes=raw[s].stat().st_size, rows=scans[s][1], orgs=len(orgs[s]), incidents=len(ids[s]),
                          labelled_incidents=len(pools[s]), unlabelled_incidents=len(ids[s]) - len(pools[s]),
                          per_grade=pools[s].grade.value_counts().to_dict(), org_alert_pairs=len(scans[s][2]))
                  for s in raw}
    overlap = dict(orgs=len(orgs["Train"] & orgs["Test"]), org_incident_keys=len(ids["Train"] & ids["Test"]),
                   org_alert_pairs=len(scans["Train"][2] & scans["Test"][2]))

    rebuilt, saved = replay(pools["Train"], pools["Test"]), saved_manifests(primary)
    manifests = {k: dict(rebuilt_incidents=len(v), saved_incidents=len(saved.get(k, ())),
                         saved_present=k in saved, identical=v == saved.get(k), orgs=len({o for o, _ in v}))
                 for k, v in rebuilt.items()}
    # conservative union: anything either rebuilt or saved counts as used
    used_keys = set().union(*rebuilt.values(), *saved.values())
    used = {o for o, _ in used_keys}
    all_orgs = orgs["Train"] | orgs["Test"]
    unused = all_orgs - used
    both = pd.concat(pools.values()).drop_duplicates(KEY)
    remaining = dict(orgs_total=len(all_orgs), orgs_used=len(used), orgs_unused=len(unused),
                     by_partition={s: counts(pools[s], unused) for s in raw}, combined=counts(both, unused),
                     unused_orgs_in_both_partitions=len(unused & orgs["Train"] & orgs["Test"]))

    seen_text = set()
    for s in raw:
        wanted = {k for k in used_keys if k in ids[s]}
        seen_text |= set(texts(raw[s], wanted=wanted).values())
    for s in raw:
        t = texts(raw[s], wanted_orgs=unused)
        lab = keys(pools[s])
        sub = {k: v for k, v in t.items() if k in lab}
        remaining["by_partition"][s].update(distinct_texts=len(set(sub.values())),
                                            incidents_with_text_seen_in_used=sum(v in seen_text for v in sub.values()))
        tp_keys = keys(pools[s][pools[s].grade == TP])
        remaining["by_partition"][s]["tp_with_text_seen_in_used"] = sum(v in seen_text for k, v in sub.items()
                                                                      if k in tp_keys)

    res = dict(method="draws replayed from raw CSVs with recorded seeds; used = union of replayed and saved manifests; "
                      "an organisation is used if any of its incidents is in any train/few-shot/validation/test sample",
               note="history_holdout run also read unlabelled alert history of all Train organisations (features only)",
               partitions=partitions, partition_overlap=overlap, manifests=manifests,
               used_incidents=len(used_keys), remaining=remaining, seconds=round(time.time() - start, 1))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "audit.json").write_text(json.dumps(res, indent=2) + "\n")
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("--primary", type=Path, required=True)
    main(a.parse_args().primary)
