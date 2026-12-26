"""Paired intervals for the AUC inside organisations minus the pooled AUC, configs/feat5_gap_protocol.json -> results/feat5/gap.json.
Reads the stored runs of src/feat2.py and nothing else."""
import json
from pathlib import Path

import pandas as pd

from src.feat import GROUPS
from src.feat2 import EXTRA, SHUFFLED, SUBSETS
from src.feat2_report import KEY, interval, read, shapley

ITEMS = ["title", "detector", "title + detector", "five minus three"]


def measures(part, g):
    """(who, measure, item) of one stored run."""
    d = read(f"fits_{part}_{g}", 5 * 2 * 3 * 2 * (len(SUBSETS) + len(EXTRA) + len(SHUFFLED)), KEY)  # also checks code version, rows and duplicates
    assert (d["drop"] == g).all()
    d = d[(d.shuffled == "") & d.subset.isin(SUBSETS)]
    m, out = d.groupby(["who", "subset"])[["auc", "within"]].mean(), {}
    for who in ("known", "new"):
        for c in m:
            v = m[c][who]
            s = shapley(v, list("tdcme"))
            out |= {(who, c, k): x for k, x in zip(ITEMS, (s["t"], s["d"], s["t"] + s["d"], v["tdcme"] - v["cme"]), strict=True)}
    return pd.Series(out)


def gaps(runs):
    """runs: the full run first, then the run without each group."""
    diff = [r.xs("within", level=1) - r.xs("auc", level=1) for r in runs]
    (_, lo, hi), (_, lo4, hi4) = interval(diff[0], diff[1:]), interval(diff[0], diff[1:], len(ITEMS))
    return {who: {k: dict(inside=runs[0][who, "within", k], pooled=runs[0][who, "auc", k], difference=diff[0][who, k], lo=lo[who, k], hi=hi[who, k], lo4=lo4[who, k], hi4=hi4[who, k]) for k in ITEMS} for who in ("new", "known")}


if __name__ == "__main__":
    out = {part: gaps([measures(part, g) for g in range(-1, GROUPS)]) for part in ("confirm", "dev")}
    Path("results/feat5").mkdir(exist_ok=True)
    Path("results/feat5/gap.json").write_text(json.dumps(out, indent=1) + "\n")
    print(pd.DataFrame({(p, w, k): v for p, a in out.items() for w, b in a.items() for k, v in b.items()}).T.round(4).to_string())
