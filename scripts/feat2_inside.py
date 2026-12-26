"""How far the inside-organisation AUC of src/feat2.py reaches -> results/feat2/inside.json. Added in round 6, after the results were known.
confirm: nothing is computed on incidents, only the stored counts `within_orgs` of the locked run are read.
dev: organisations and TPs behind that AUC, and the stored control with shuffled grades, averaged inside organisations."""
import json

import numpy as np
import pandas as pd

from src import feat2 as f

SEEDS, LEAST = 5, 5


def reach(d):
    """Per seed: scored organisations and TPs, and those in organisations with LEAST scored incidents of each class."""
    out = []
    for seed in range(SEEDS):
        _, _, test = f.split(d, seed, -1)
        tp, other = np.bincount(d.org[test & d.y], minlength=len(d.orgs)), np.bincount(d.org[test & ~d.y], minlength=len(d.orgs))
        keep = (tp >= LEAST) & (other >= LEAST)
        out.append(dict(seed=seed, orgs=int(((tp + other) > 0).sum()), tp_orgs=int((tp > 0).sum()), inside_orgs=int(keep.sum()), tp=int(tp.sum()), inside_tp=int(tp[keep].sum()), incidents=int(test.sum()), inside_incidents=int((tp + other)[keep].sum())))
    return out


def stored_orgs(part):
    """Organisations behind the inside AUC per seed: the two organisation halves of a seed are disjoint, so their counts add up."""
    d = pd.read_parquet(f.WORK / f"fits_{part}_-1.parquet", columns=["seed", "direction", "who", "within_orgs"])
    d = d[d.who == "new"].drop_duplicates(["seed", "direction"])
    assert (d.groupby("seed").size() == 2).all()
    return d.groupby("seed").within_orgs.sum().tolist()


if __name__ == "__main__":
    rows = reach(f.Part("dev"))
    assert [r["inside_orgs"] for r in rows] == stored_orgs("dev")
    base = pd.read_parquet(f.WORK / "base_dev.parquet")
    real = pd.read_parquet(f.WORK / "fits_dev_-1.parquet")
    mean = lambda d: d[(d.subset == "tdcme") & (d.shuffled == "")].groupby("who").within.mean().to_dict()  # noqa: E731
    out = dict(least=LEAST, confirm=dict(inside_orgs=stored_orgs("confirm")), dev=dict(reach=rows, within_auc=mean(real), within_auc_shuffled_grades=mean(base)))
    (f.OUT / "inside.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))
