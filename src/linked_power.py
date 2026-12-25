"""Before the lock: what can the locked decision rule detect? Uses labels, organisations and links only; no model is fitted.

Synthetic scores of the positives = organisation effect + link-group effect + noise (variance shares rho_org, rho_group). The
shares are first chosen so that the three arms on GUIDE's own structure land near the published 5 / 30 / 38% exceedance, then
applied to the structure of the new sources. -> results/linked/power_<source>.json

usage: python -m src.linked_power guide | cred | h1
"""
import json
import sys
from multiprocessing import Pool

import numpy as np
import pandas as pd
from scipy import stats

from src import orgrisk as o
from src.linked_data import OUT, WORK

FITS, RESPLITS, GROUPS, ALPHA = 200, 20, 20, .05
ARMS = ("same_split", "same_group", "new_org")
MARGIN = dict(link=.125, org=.04)  # half of GUIDE's effect
T = stats.t.ppf(1 - .05 / 8, GROUPS - 1)  # two-sided, Bonferroni over 4 contrasts
S = None


def structure(name):
    if name == "guide":
        from src import orgrisk_checks as c
        d = o.Data()
        g = c.groups(d)
        return d.org[d.y], np.unique(g[d.y], return_inverse=True)[1], d.key[d.y]
    d = pd.read_parquet(WORK / f"items_{name}.parquet").query("y")
    return pd.factorize(d.org)[0], pd.factorize(d.group)[0], d.key.to_numpy()


def init(name):
    global S
    org, group, key = structure(name)
    n = org.max() + 1
    first = np.zeros(group.max() + 1, "int64")
    first[group[::-1]] = key[::-1]
    S = dict(org=org, group=group, key=key, first=first[group], okey=np.arange(n)[org] * 7919 + 1, jack=(o.unit("linked-jack", range(n)) * GROUPS).astype(int)[org],
             pool=np.stack([o.unit(f"split{s}", range(n)) >= .4 for s in range(FITS)]), limit=limits(len(org)))


def limits(n):
    m = np.arange(n + 1)
    k = stats.binom.ppf(o.DELTA, m, ALPHA)
    return np.where(stats.binom.cdf(k, m, ALPHA) <= o.DELTA, k, k - 1)


def over(cal, test, jack, limit):
    """Is the threshold RCPS picks (continuous grid) over budget? cal, test: masks in increasing score order.
    -> full data, then each organisation group deleted."""
    hot = np.eye(GROUPS, dtype=bool)[jack] if jack is not None else np.zeros((len(cal), 0), bool)
    def left(m):  # cumulative counts without group g, column 0 = nothing deleted
        c = np.c_[np.zeros(len(m)), hot[:len(m)] * m[:, None]].cumsum(0)
        return m.cumsum()[:, None] - c
    for part in (len(cal) // 5, len(cal)):  # the threshold sits near the 5% quantile, so look at the low end first
        c, t = left(cal[:part]), left(test[:part])
        gone = np.r_[0, np.bincount(jack[cal], minlength=GROUPS)] if jack is not None else np.zeros(1, int)
        gone_t = np.r_[0, np.bincount(jack[test], minlength=GROUPS)] if jack is not None else np.zeros(1, int)
        lim, n_t = limit[cal.sum() - gone], np.maximum(test.sum() - gone_t, 1)
        hit = c > lim
        if hit.any(0).all() or part == len(cal):
            break
    stop = np.where(hit.any(0), hit.argmax(0), len(c) - 1)
    return (lim >= 0) & ((t[stop, np.arange(len(stop))]) / n_t > ALPHA + o.EPS)


def job(a):
    rep, rho_org, rho_group, full = a
    rng = np.random.default_rng([rep, 21])
    org, group = S["org"], S["group"]
    s = (np.sqrt(rho_org) * rng.standard_normal(org.max() + 1)[org] + np.sqrt(rho_group) * rng.standard_normal(group.max() + 1)[group]
         + np.sqrt(1 - rho_org - rho_group) * rng.standard_normal(len(org)))
    order = np.argsort(s)
    q = {k: S[k][order] for k in ("key", "first", "okey", "jack", "org")}
    e, resplits = np.zeros((GROUPS + 1 if full else 1, 3)), RESPLITS if full else 3
    for fit in range(FITS):
        pool = S["pool"][fit][q["org"]]
        x = {k: v[pool] for k, v in q.items()}
        for r in range(resplits):
            for j, k in enumerate(("key", "first", "okey")):
                v = o.unit_rows(f"half{fit}-{r}", x[k]) < .5
                e[:, j] += over(v, ~v, x["jack"] if full else None, S["limit"])
    e /= FITS * resplits
    d = np.c_[e, e[:, 1] - e[:, 0], e[:, 2] - e[:, 1]]
    out = dict(rho_org=rho_org, rho_group=rho_group, **dict(zip((*ARMS, "link", "org"), d[0])))
    if full:
        se = np.sqrt((GROUPS - 1) / GROUPS * ((d[1:] - d[1:].mean(0)) ** 2).sum(0))
        out.update(se_link=se[3], se_org=se[4])
    return out


def main(name):
    path = OUT / f"power_{name}.json"
    grid = ([(ro, rg, 6, False) for ro in (.02, .05, .1) for rg in (.05, .15, .3, .5)] if name == "guide"
            else [(ro, rg, 60, True) for ro, rg in ((0, 0), (.02, .5), (.05, .3), (.1, 0))])  # 2nd and 3rd are the GUIDE-like ones
    with Pool(3, init, (name,)) as p:
        t = pd.DataFrame(p.map(job, [(r, ro, rg, f) for ro, rg, n, f in grid for r in range(n)], chunksize=2))
    if name != "guide":
        for c in ("link", "org"):
            half, truth = T * t[f"se_{c}"], t.groupby(["rho_org", "rho_group"])[c].transform("mean")
            t[f"half_{c}"], t[f"above0_{c}"], t[f"covers_{c}"] = half, t[c] - half > 0, (t[c] - truth).abs() <= half
            t[f"excludes_{c}"] = t[c] + half < MARGIN[c]
    g = t.groupby(["rho_org", "rho_group"])
    s = g.mean().dropna(axis=1).join(g[["link", "org"]].std().add_prefix("sd_"))
    path.write_text(json.dumps(s.round(4).reset_index().to_dict("records"), indent=1) + "\n")
    print(s.round(3).to_string())


if __name__ == "__main__":
    main(sys.argv[1])
