"""Four descriptive numbers of configs/feat2_added_protocol.json, on either part -> results/feat2/added.json. Added in round 7, after all results were known.
(b) refits the locked fits, so their pooled and inside AUC are first compared with the stored ones; (a) counts, (c) and (d) read stored runs.
With OMP_NUM_THREADS=1 about five minutes on three processes."""
import json
import sys
from multiprocessing import Pool

import numpy as np
import pandas as pd

from scripts import feat2_inside as i
from src import feat2 as f
from src.feat import GROUPS, auc, within_auc
from src.feat2_report import interval, shapley

NAMES = dict(pooled="all organisations, all pairs", eligible="eligible organisations, all pairs", pairs="eligible, pairs inside an organisation, by pairs", within="eligible, inside, one vote each")
LEAST = i.LEAST


def four(s, y, org):
    """The four averages of one score, and which part of the pooled pairs lies inside one organisation."""
    p, n = np.bincount(org[y], minlength=org.max() + 1), np.bincount(org[~y], minlength=org.max() + 1)
    keep = (p >= LEAST) & (n >= LEAST)
    k = keep[org]
    # wins inside organisations: rank the pair (organisation, score), then count per organisation
    o, r = np.unique(org[k], return_inverse=True)[1], np.unique(s[k], return_inverse=True)[1]
    cell, c = np.unique(o.astype("int64") * (r.max() + 1) + r, return_inverse=True)
    g = cell // (r.max() + 1)
    a, b = np.bincount(c[y[k]], minlength=len(cell)), np.bincount(c[~y[k]], minlength=len(cell))
    before = b.cumsum() - b
    before = before - before[np.searchsorted(g, np.arange(g.max() + 1))][g]
    return dict(pooled=auc(s, y), eligible=auc(s[k], y[k]), pairs=float((a * (before + b / 2)).sum() / (p[keep] * n[keep]).sum()), within=within_auc(s, y, org)[0],
                inside_pairs=float((p * n).sum() / (p.sum() * n.sum())), inside_pairs_eligible=float((p * n)[keep].sum() / (p[keep].sum() * n[keep].sum())))


def job(a):
    seed, s = a
    d, out = f.D, []
    side, train, test = f.split(d, seed, -1)
    x, code = d.subset(s)
    for direction, half in enumerate((side, ~side)):
        for model in f.o.MODELS:
            g, col = f.fit(d, s, model, train & half, d.y)
            score = np.round(g(x[:, col]), 9)[code]
            out += [dict(seed=seed, subset=s, direction=direction, model=model, who=who, **four(score[q], d.y[q], d.org[q])) for who, q in (("known", test & half), ("new", test & ~half))]
    return out


def averages(part):
    with Pool(3, f.init, (part,)) as p:
        d = pd.DataFrame([r for x in p.imap_unordered(job, [(k, s) for k in range(i.SEEDS) for s in sorted(f.SUBSETS, key=len, reverse=True)]) for r in x])
    key = ["seed", "subset", "direction", "model", "who"]
    old = pd.read_parquet(f.WORK / f"fits_{part}_-1.parquet")
    old = old[(old.shuffled == "") & old.subset.isin(f.SUBSETS)].set_index(key)[["auc", "within"]]
    new = d.set_index(key).loc[old.index]
    gap = dict(pooled=float((new.pooled - old.auc).abs().max()), within=float((new.within - old.within).abs().max()), fits=len(old))
    print(part, "largest difference from the stored run", gap, flush=True)
    assert max(gap["pooled"], gap["within"]) <= 1e-9 and len(old) == len(d)
    m, out = d.groupby(["who", "subset"])[[*NAMES, "inside_pairs", "inside_pairs_eligible"]].mean(), {}
    for who in ("known", "new"):
        t = m.loc[who]
        out[who] = {c: dict(auc=t[c][["tdcme", "cme", *"tdcme"]].to_dict(), share=shapley(t[c], list("tdcme")).to_dict(), five_minus_three=t[c]["tdcme"] - t[c]["cme"],
                            five_minus_three_by_model={k: v[c]["tdcme"] - v[c]["cme"] for k, v in d[d.who == who].groupby(["model", "subset"])[[*NAMES]].mean().groupby(level=0) for v in [v.droplevel(0)]}) for c in NAMES}
        out[who] |= dict(inside_pairs=t.inside_pairs["tdcme"], inside_pairs_eligible=t.inside_pairs_eligible["tdcme"])
    return dict(check=gap, **out)


def without_codes(part):
    def one(g):
        d = pd.read_parquet(f.WORK / f"fits_{part}_{g}.parquet")
        w = d[d.shuffled == ""].groupby(["who", "subset"]).within.mean()
        return pd.Series({who: w[who, "tdcme"] - w[who, "cme"] for who in ("known", "new")})
    est = one(-1)
    se, lo, hi = interval(est, [one(g) for g in range(GROUPS)])
    return {w: dict(estimate=est[w], se=se[w], lo=lo[w], hi=hi[w]) for w in est.index}


def stored(name):
    """Inside AUC and shares of a stored control run."""
    d = pd.read_parquet(f.WORK / f"{name}.parquet")
    d = d[d.shuffled == ""]
    m, seeds = d.groupby(["who", "subset"]).within.mean(), d[d.subset == "tdcme"].groupby(["who", "seed"]).within.mean()
    orgs = d[d.subset == "tdcme"].drop_duplicates(["seed", "direction", "who"]).groupby(["who", "seed"]).within_orgs.sum()
    return {w: dict(within=m[w, "tdcme"], range=[seeds[w].min(), seeds[w].max()], share=shapley(m[w], list("tdcme")).to_dict(), five_minus_three=m[w, "tdcme"] - m[w, "cme"], orgs=[int(orgs[w].min()), int(orgs[w].max())]) for w in ("known", "new")}


if __name__ == "__main__":
    out = {}
    for part in sys.argv[1:] or ("dev", "confirm"):
        d = f.Part(part)
        rows = i.reach(d)
        assert [r["inside_orgs"] for r in rows] == i.stored_orgs(part)
        out[part] = dict(a_reach=rows, a_share={k: float(np.mean([r[f"inside_{k}"] / r[k] for r in rows])) for k in ("tp", "incidents", "orgs")},
                         b_averages=averages(part), c_five_minus_three=without_codes(part), d_shuffled_grades=stored(f"base_{part}"))
        del d
        if part == "dev":
            out[part]["later"] = stored("later_dev")
        (f.WORK / f"added_{part}.json").write_text(json.dumps(out[part]))
    done = {p: json.loads((f.WORK / f"added_{p}.json").read_text()) for p in ("dev", "confirm") if (f.WORK / f"added_{p}.json").exists()}
    (f.OUT / "added.json").write_text(json.dumps(done, indent=1) + "\n")
