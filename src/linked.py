"""Prospective test, on two further sources, of what GUIDE showed post hoc: separating linked items hides over-budget splits.
Rules: configs/linked_protocol.json. Engine: src/orgrisk.py.

time              cost of one fit with permuted labels (allowed before the lock)
main SOURCE       all arms on the full source             -> main_SOURCE.parquet
jack SOURCE G..   primary arms, organisation group G deleted -> jack_SOURCE_G.parquet
sens SOURCE       other definitions of label, link, organisation -> sens_SOURCE.parquet
audit SOURCE      exact-risk audit by sampling unit       -> audit_SOURCE.parquet
"""
import hashlib
import json
import sys
import time
from multiprocessing import Pool

import numpy as np
import pandas as pd
from scipy import sparse

from src import orgrisk as o
from src.linked_data import WORK, digest

P = json.load(open("configs/linked_protocol.json"))
FITS, GROUPS = P["fits"], P["jackknife_groups"]
o.MIN_DF, o.THREADS = P["min_df"], 3  # threads leave the fitted trees unchanged
D = SCR = LIM = None


class Items:
    """Same fields as orgrisk.Data. The score grid comes from the fit rows because there is no separate development part."""

    def __init__(self, source, drop=None, org="org", group="group", without=None, no_scope=False):
        d = pd.read_parquet(WORK / f"items_{source}.parquet")
        keep = np.ones(len(d), bool)
        if drop is not None:  # delete-a-group jackknife over organisations
            keep &= (o.unit("linked-jack", d.org) * GROUPS).astype(int) != drop
        if without is not None:
            keep &= ~d[without].to_numpy()
        d = d[keep]
        self.orgs, self.org = np.unique(d[org].to_numpy(str), return_inverse=True)
        _, first, self.text = np.unique(d.text.to_numpy(), return_index=True, return_inverse=True)
        self.x = sparse.load_npz(WORK / f"X_{source}.npz").tocsr()[np.flatnonzero(keep)[first]]
        if no_scope:
            self.x = self.x.multiply(~np.isin(np.arange(self.x.shape[1]), np.load(WORK / f"scope_{source}.npy"))).tocsr()
            self.x.eliminate_zeros()
        self.y, self.key, self.n_org, self.gx = d.y.to_numpy(), d.key.to_numpy("int64"), len(self.orgs), None
        self.code = np.unique(d[group].to_numpy(), return_inverse=True)[1]
        low = np.full(self.code.max() + 1, np.iinfo("int64").max)
        np.minimum.at(low, self.code, self.key)
        self.okey = np.array([digest(i) for i in self.orgs])[self.org]
        self.group = low[self.code]  # key of the group's smallest member: its draw survives removal of other groups


def fit_mask(d, seed):
    return o.unit(f"split{seed}", d.orgs)[d.org] < .4


def halves(key, seed, r):
    """Calibration half of re-split r under fit `seed`; everything sharing a key goes to the same side."""
    return o.unit_rows(f"half{seed}-{r}", key) < .5


def arms(d):
    return dict(same_split=d.key, same_group=d.group, new_org=d.okey)


def scrambles(d, n):
    """Group keys of the positives, true ones first, then n copies permuted within organisations: same sizes, no real link."""
    pos, out = np.flatnonzero(d.y), [d.group[d.y]]
    base = np.argsort(d.org[pos], kind="stable")
    for b in range(n):
        order = np.lexsort((np.random.default_rng([b, 17]).random(len(pos)), d.org[pos]))
        k = np.empty(len(pos), "int64")
        k[order] = out[0][base]
        out.append(k)
    return out


def exceeds(lv, cal, test, n_lev, limit):
    """rcps_inc for one pooled set of positives. limit[n]: most calibration misses that still pass."""
    c = np.bincount(lv[cal], minlength=n_lev + 1)[:-1].cumsum()
    k = o.last(c <= limit[cal.sum()])
    return k >= 0 and (lv[test] <= k).mean() > P["alpha"] + o.EPS


def limits(n):
    m = np.arange(n + 1)
    k = o.stats.binom.ppf(o.DELTA, m, P["alpha"])
    return np.where(o.stats.binom.cdf(k, m, P["alpha"]) <= o.DELTA, k, k - 1)


def split_job(a):
    """One fit, scored under many calibration/test splits of the organisations it has not seen."""
    seed, extra = a
    fit = fit_mask(D, seed)
    pool, rows = np.flatnonzero(~fit), []
    y = D.y[pool]
    pos = pool[y]
    for name in o.MODELS:
        lev, g = o.fit_scores(D, name, fit)
        lv = lev[pos]
        for arm, key in arms(D).items():
            hit, sums = 0, {}
            for r in range(P["resplits"]):
                v = halves(key[pool], seed, r)
                e = exceeds(lv, v[y], ~v[y], g, LIM)
                hit += e
                if not extra or r >= P["described_resplits"]:
                    continue
                cal, test = np.zeros(len(fit), bool), np.zeros(len(fit), bool)
                cal[pool[v]] = test[pool[~v]] = True
                cm, cn, _, _ = o.counts(D, lev, g, cal)
                tm, tn, tc, tt = o.counts(D, lev, g, test)
                for alpha in P["alphas"]:
                    ks = o.calibrate(cm, cn, alpha, P["cap"], rng=np.random.default_rng([seed, r]))
                    for m in ("rcps_inc", "crc_inc", "crc_org"):
                        q = o.risks(tm, tn, tc, tt, ks[m], P["cap"], alpha)
                        over = q["inc"] > alpha + o.EPS
                        assert over == e or m != "rcps_inc" or alpha != P["alpha"]  # fast path and engine agree
                        rows.append(dict(kind="detail", seed=seed, resplit=r, model=name, arm=arm, alpha=alpha, method=m, inc=q["inc"], org=q["org"], coverage=q["coverage"],
                                         exceed=float(over), nothing=float(ks[m] < 0), cal_pos=int(cn.sum()), test_pos=int(tn.sum()),
                                         shared_org=float(tn[cn > 0].sum() / tn.sum()), shared_group=float(np.isin(D.group[test & D.y], D.group[cal & D.y]).mean())))
            rows.append(dict(kind="primary", seed=seed, model=name, arm=arm, exceed=hit / P["resplits"]))
        if extra:
            in_pool = ~fit[D.y]
            for b, key in enumerate(SCR):
                n = 0
                for r in range(P["scramble_resplits"]):
                    v = halves(key[in_pool], seed, r)
                    n += exceeds(lv, v, ~v, g, LIM)
                rows.append(dict(kind="scramble", seed=seed, model=name, scramble=b, exceed=n / P["scramble_resplits"]))
    return rows


def audit_job(seed):
    """Calibration units drawn with replacement from the non-fit positives, whose risk at every level is known exactly."""
    rng = np.random.default_rng([seed, 13])
    fit = fit_mask(D, seed)
    t, rows = np.flatnonzero(~fit & D.y), []
    for name in o.MODELS:
        lev, g = o.fit_scores(D, name, fit)
        lv = lev[t]
        true = np.bincount(lv, minlength=g + 1)[:-1].cumsum() / len(t)
        for unit, code in (("item", np.arange(len(t))), ("group", D.code[t]), ("organisation", D.org[t])):
            u = np.unique(code, return_inverse=True)[1]
            n, risk = u.max() + 1, []
            for _ in range(P["audit_draws"]):
                w = np.bincount(rng.integers(0, n, n // 2), minlength=n)[u]
                closed = np.bincount(lv, weights=w, minlength=g + 1)[:-1].cumsum()
                k = o.last(o.stats.binom.cdf(closed, w.sum(), P["alpha"]) <= o.DELTA)
                risk.append(true[k] if k >= 0 else 0.)
            size = np.bincount(u)
            risk = np.array(risk)
            rows.append(dict(seed=seed, model=name, unit=unit, mean=risk.mean(), exceed=(risk > P["alpha"] + o.EPS).mean(), sd=risk.std(), units=int(n), effective=len(t) ** 2 / (size ** 2).sum()))
    return rows


def fingerprint(source):
    """Protocol, code and inputs of a run; the report refuses rows that were made with anything else."""
    files = ["configs/linked_protocol.json", "src/linked.py", "src/orgrisk.py", WORK / f"items_{source}.parquet", WORK / f"X_{source}.npz"]
    return hashlib.sha256(b"".join(hashlib.sha256(open(f, "rb").read()).digest() for f in files)).hexdigest()[:16]


def init(source, kw):
    global D, SCR, LIM
    D = Items(source, **kw)
    SCR, LIM = scrambles(D, P["scrambles"]), limits(int(D.y.sum()))


def go(job, items, out, source, kw=None):
    path = WORK / f"{out}.parquet"
    if path.exists():
        print(out, "exists, kept", flush=True)
        return
    with Pool(3, init, (source, kw or {})) as p:
        t = pd.DataFrame([r for part in p.imap_unordered(job, items) for r in part])
    t["lock"] = fingerprint(source)
    t.to_parquet(path)
    print(out, len(t), flush=True)


if __name__ == "__main__":
    stage, source = sys.argv[1], sys.argv[2]
    if stage == "time":
        init(source, {})
        D.y = np.random.default_rng(0).permutation(D.y)
        fit = fit_mask(D, 0)
        for m in o.MODELS:
            s = time.time()
            o.fit_scores(D, m, fit)
            print(source, m, int(fit.sum()), "fit rows", round(time.time() - s, 1), "s", flush=True)
    elif stage == "main":
        go(split_job, [(s, True) for s in range(FITS)], f"main_{source}", source)
    elif stage == "jack":
        for g in map(int, sys.argv[3:]) if len(sys.argv) > 3 else range(GROUPS):
            go(split_job, [(s, False) for s in range(FITS)], f"jack_{source}_{g}", source, dict(drop=g))
    elif stage == "sens":
        for tag, kw in P["sensitivity"][source].items():
            go(split_job, [(s, False) for s in range(P["sensitivity_fits"])], f"sens_{source}_{tag}", source, kw)
    elif stage == "audit":
        go(audit_job, range(P["audit_fits"]), f"audit_{source}", source)
