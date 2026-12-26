"""How far the inside-organisation AUC of src/feat2.py reaches -> results/feat2/inside.json. Added in round 6, after the results were known.
confirm: nothing is computed on incidents, only the stored counts `within_orgs` of the locked run are read.
dev: organisations and TPs behind that AUC; the stored control with shuffled grades, averaged inside organisations; and, prompted by a
review, the pooled AUC of the same fits on the incidents of just those organisations, and differences between column sets inside organisations.
With OMP_NUM_THREADS=1 about two minutes on three processes."""
import json
from multiprocessing import Pool

import numpy as np
import pandas as pd

from src import feat2 as f
from src.feat import GROUPS, auc
from src.feat2_report import interval, shapley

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


def same_job(a):
    """Pooled AUC of every fit, over all scored incidents and over those in organisations with LEAST of each class."""
    seed, s = a
    d, out = f.D, []
    side, train, test = f.split(d, seed, -1)
    x, code = d.subset(s)
    for half in (side, ~side):
        for model in f.o.MODELS:
            g, col = f.fit(d, s, model, train & half, d.y)
            score = np.round(g(x[:, col]), 9)[code]
            for who, q in (("known", test & half), ("new", test & ~half)):
                tp, other = np.bincount(d.org[q & d.y], minlength=len(d.orgs)), np.bincount(d.org[q & ~d.y], minlength=len(d.orgs))
                k = q & ((tp >= LEAST) & (other >= LEAST))[d.org]
                out.append(dict(subset=s, who=who, all=auc(score[q], d.y[q]), eligible=auc(score[k], d.y[k])))
    return out


def same_orgs():
    with Pool(3, f.init, ("dev",)) as p:
        d = pd.DataFrame([r for x in p.imap_unordered(same_job, [(k, s) for k in range(SEEDS) for s in sorted(f.SUBSETS, key=len, reverse=True)]) for r in x])
    m, out = d.groupby(["who", "subset"])[["all", "eligible"]].mean(), {}
    for who in ("known", "new"):
        for c in m:
            v = m[c][who]
            out[f"{who} {c}"] = dict(auc=v[["tdcme", "td", "cme", *"tdcme"]].to_dict(), share=shapley(v, list("tdcme")).to_dict())
    return out


def contrasts():
    """All five columns minus fewer columns, mean AUC inside new organisations, pointwise jackknife intervals from the stored fits."""
    def one(g):
        d = pd.read_parquet(f.WORK / f"fits_dev_{g}.parquet")
        w = d[(d.shuffled == "") & (d.who == "new")].groupby("subset").within.mean()
        return pd.Series({s: w["tdcme"] - w[s] for s in ("td", "cme", "e")})
    est = one(-1)
    se, lo, hi = interval(est, [one(g) for g in range(GROUPS)])
    return {s: dict(estimate=est[s], lo=lo[s], hi=hi[s]) for s in est.index}


if __name__ == "__main__":
    rows = reach(f.Part("dev"))
    assert [r["inside_orgs"] for r in rows] == stored_orgs("dev")
    base = pd.read_parquet(f.WORK / "base_dev.parquet")
    real = pd.read_parquet(f.WORK / "fits_dev_-1.parquet")
    mean = lambda d: d[(d.subset == "tdcme") & (d.shuffled == "")].groupby("who").within.mean().to_dict()  # noqa: E731
    out = dict(least=LEAST, confirm=dict(inside_orgs=stored_orgs("confirm")), dev=dict(reach=rows, within_auc=mean(real), within_auc_shuffled_grades=mean(base), same_orgs=same_orgs(), all_five_minus=contrasts()))
    (f.OUT / "inside.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))
