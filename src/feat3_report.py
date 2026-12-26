"""Runs of src/feat3.py -> results/feat3/{dev,results}.json. Fits nothing.

report PART      every number with its jackknife interval, and the verdicts of the locked family
width            chance of a conclusive interval on the confirm part, from the development jackknife -> results/feat3/width.json
"""
import json
import sys
from itertools import combinations

import numpy as np
import pandas as pd
from scipy import stats

from src.feat import GROUPS
from src.feat2 import LETTER, SUBSETS
from src.feat2_report import interval, rank_range, shapley
from src.feat3 import ALL, KS, OUT, WORK, fingerprint
from src.orgrisk import MODELS

SEEDS, MAIN = 5, 20  # MAIN: the k of the tested family
# (measure, contrast): the family. `level` is what the TP count of the k incidents buys; `values` is what comes on top of it; `over_rate`
# compares with the same correction fed with the TP rate instead of the single grades.
FAMILY = [("auc", "level"), ("auc", "values"), ("auc", "over_rate"), ("within", "values")]
WIDEST, EFFECTS = .05, (.02, .05, .1)  # the study goes on if every expected half-width stays below WIDEST: a quarter of the known-new gap of round 4 (.221)
KEY = ["drop", "seed", "direction", "subset", "model", "k", "arm"]


def read(name):
    d = pd.read_parquet(WORK / f"{name}.parquet")
    now = fingerprint()
    assert set(d.lock) == {now} or "_dev" in name and {x[:12] for x in d.lock} == {now[:12]}, f"{name}: made with other code or protocol"
    rows = SEEDS * 2 * (4 * len(KS) + len(MODELS) * (len(SUBSETS) * (1 + 2 * len(KS)) + 2 * len(KS)))
    assert len(d) == rows and not d.duplicated(KEY).any() and d[["auc", "within"]].notna().all().all(), (name, len(d), rows)
    return d


def shares(v, empty):
    """Shapley values of the columns when no column at all is worth `empty` instead of .5; they add up to the full value minus `empty`.
    The value of a subset may be any number, such as the gain of one arm over another (`empty` 0)."""
    s = shapley(v, list(ALL))
    return s - (empty - .5) / len(s)  # the empty set enters each value once, with weight 1/5


def quantities(d):
    """One flat Series: (measure, k, quantity, item)."""
    out = {}
    for scope, names in (("", MODELS), *((m, (m,)) for m in MODELS)):
        a = d[d.model.isin(names)].groupby(["arm", "k", "subset"])[["auc", "within"]].mean()
        own = d[d.model == ""].groupby(["arm", "k"])[["auc", "within"]].mean()
        for m in ("auc", "within"):
            q = m + ("_" + scope if scope else "")
            v = a[m]
            for k in (0, *KS):
                full = v["full", k]
                out |= {(q, k, "value", s): x for s, x in full.items()}
                empty = own[m]["level", k] if k else .5
                now = shares(full, empty)
                out |= {(q, k, "share", c): now[c] for c in ALL} | {(q, k, "share", "rate alone"): empty - .5}
                if k:
                    gain = shares(full - v["level", k], 0.)  # which columns carry what the values add to the TP rate
                    out |= {(q, k, "values_by", c): gain[c] for c in ALL} | {(q, k, "values_diff", a_ + b): gain[a_] - gain[b] for a_, b in combinations(ALL, 2)}
                    level, mixed, rate = v["level", k, ALL], v["shuffled", k, ALL], v["rate", k, ALL]
                    out |= {(q, k, "arm", "rate"): rate, (q, k, "gain", "over_rate"): full[ALL] - rate}
                    out |= {(q, k, "arm", "level"): level, (q, k, "arm", "shuffled"): mixed, (q, k, "gain", "total"): full[ALL] - v["full", 0, ALL], (q, k, "gain", "level"): level - v["full", 0, ALL],
                            (q, k, "gain", "values"): full[ALL] - level, (q, k, "gain", "over_shuffled"): full[ALL] - mixed}
                    for arm in ("local", "last_t", "last_d"):
                        out |= {(q, k, "arm", arm): own[m][arm, k], (q, k, "gain", f"over_{arm}"): full[ALL] - own[m][arm, k]}
    return pd.Series(out).sort_index()


def report(part):
    raw = {g: read(f"fits_{part}_{g}") for g in range(-1, GROUPS)}
    runs = {g: quantities(d) for g, d in raw.items()}
    est, jack = runs[-1], [runs[g].reindex(runs[-1].index) for g in range(GROUPS)]
    se, lo, hi = interval(est, jack)
    fam = [(m, MAIN, "gain", c) for m, c in FAMILY]
    s_, l_, h_ = interval(est[fam], [j[fam] for j in jack], len(fam))
    out = dict(fingerprint=fingerprint(), part=part, main_k=MAIN, within_orgs=raw[-1].groupby("direction").within_orgs.mean().tolist(),
               met={f"{a}_{k}": x for (a, k), x in raw[-1][raw[-1].arm.str.startswith("last")].groupby(["arm", "k"]).met.mean().items()})
    out["family"] = [dict(measure=k[0], k=k[1], contrast=k[3], estimate=est[k], se=s_[k], lo=l_[k], hi=h_[k], one_group_deleted=[j[k] for j in jack], fragile=any(j[k] * est[k] <= 0 for j in jack),
                          verdict="above" if l_[k] > 0 else "below" if h_[k] < 0 else "inconclusive") for k in fam]
    _, l20, h20 = interval(est, jack, 20)  # which column gains most: ten pairs, pooled and inside organisations together
    out["order_of_gains"] = {}
    for m in ("auc", "within"):
        w = pd.DataFrame(0., list(ALL), list(ALL))
        for a, b in combinations(ALL, 2):
            w.loc[a, b], w.loc[b, a] = l20[m, MAIN, "values_diff", a + b], -h20[m, MAIN, "values_diff", a + b]
        place = est[m, MAIN, "values_by"].rank(ascending=False).astype(int)
        out["order_of_gains"][m] = {LETTER[c]: dict(rank=int(place[c]), lowest=r[0], highest=r[1]) for c, r in rank_range(w).items()}
    out["seeds"] = {f"{k[0]} {k[3]}": [quantities(x)[k] for _, x in raw[-1].groupby("seed")] for k in fam}
    out["quantities"] = [dict(measure=k[0], k=k[1], quantity=k[2], item=k[3], estimate=est[k], se=se[k], lo=lo[k], hi=hi[k]) for k in est.index]
    (OUT / ("results.json" if part == "confirm" else "dev.json")).write_text(json.dumps(out, indent=1, default=float) + "\n")
    print(pd.DataFrame(out["family"]).round(4).to_string())
    t = pd.DataFrame(out["quantities"])
    t["ci"] = t.apply(lambda r: f"{r.estimate:.3f} [{r.lo:.3f};{r.hi:.3f}]", axis=1)
    t = t[t.measure.isin(["auc", "within"]) & ((t.quantity != "value") | (t["item"] == ALL))].replace({"item": LETTER})
    print(json.dumps(out["order_of_gains"]))
    print(t[t.quantity != "values_diff"].pivot(index=["measure", "quantity", "item"], columns="k", values="ci").to_string())


def width(draws=20000):
    """Expected half-width on the confirm part (development error times .65, also .5 and 1) and the chance that the interval excludes zero
    if the true effect were .02, .05, .1 or the development estimate."""
    rng, out, q = np.random.default_rng(0), [], stats.t.ppf(1 - .025 / len(FAMILY), GROUPS - 1)
    for r in json.loads((OUT / "dev.json").read_text())["family"]:
        for shrink in (.5, .65, 1.):
            se = r["se"] * shrink
            power = lambda truth, se=se: float((np.abs(truth + se * rng.standard_normal(draws)) > q * se * np.sqrt(rng.chisquare(GROUPS - 1, draws) / (GROUPS - 1))).mean())  # noqa: E731
            out.append(dict(measure=r["measure"], contrast=r["contrast"], shrink=shrink, half_width=q * se, **{f"power_{e}": power(e) for e in EFFECTS}, power_development=power(r["estimate"]), development=r["estimate"]))
    go = all(r["half_width"] <= WIDEST for r in out if r["shrink"] == .65)
    (OUT / "width.json").write_text(json.dumps(dict(widest_allowed=WIDEST, go=go, rows=out), indent=1) + "\n")
    print(pd.DataFrame(out).round(3).to_string(), "GO" if go else "STOP")


if __name__ == "__main__":
    dict(report=lambda: report(sys.argv[2]), width=width)[sys.argv[1]]()
