"""Confirmatory runs on the 70% of GUIDE organisations not used for any choice. Rules: configs/orgrisk_protocol.json.

main    all arms, models, methods, risk levels          -> main.parquet
jack G  the primary contrasts with organisation group G deleted (0..19) -> jack_G.parquet
audit   guarantees and causes against exactly known risk -> audit.parquet
novel   where the missed TPs sit                         -> novel.parquet
sens    label, window and noise sensitivity              -> sens.parquet
"""
import json
import sys
from multiprocessing import Pool

import numpy as np
import pandas as pd

from src import orgrisk as o

P = json.load(open("configs/orgrisk_protocol.json"))
CAP, FIX, SPLITS, GROUPS = P["cap"], P["fix"], P["splits"], P["jackknife_groups"]
D = None


def init(kw):
    global D
    D = o.Data(**kw)


def fix_rows(seed, alphas, shares, methods=("rcps_inc", "crc_org")):
    fit, cal, test = o.arms(D, seed)["new_org"]
    out = []
    for name in o.MODELS:
        for b in (0., FIX["org_balanced"]):
            lev, g = o.fit_scores(D, name, fit, org_balanced=b)
            cm, cn, _, _ = o.counts(D, lev, g, cal)
            for a in alphas:
                ks = o.calibrate(cm, cn, a, CAP, rng=np.random.default_rng([seed, 3]))
                _, _, whole, n_all = o.counts(D, lev, g, test)
                for days in shares:
                    for method in methods:
                        for mode in ("none", "min", "replace"):
                            k, after, able = o.shadow(D, lev, g, test, ks[method], a, days, "min" if mode == "none" else mode)
                            k = np.full(D.n_org, ks[method]) if mode == "none" else k
                            tm, tn, tc, tt = o.counts(D, lev, g, after)
                            r = o.risks_by_org(tm, tn, tc, tt, k, CAP, a)
                            out.append(dict(seed=seed, arm="shadow", model=name, balanced=b, alpha=a, days=days, method=method,
                                            mode=mode, able=int((able & (tn > 0)).sum()), able_tp=float(tn[able].sum() / tn.sum()),
                                            coverage_total=r["coverage"] * tt / n_all,
                                            coverage_day0=(whole[:, ks[method]].sum() if ks[method] >= 0 else 0) / n_all, **r))
    return out


def main_job(seed):
    return o.replicate(D, seed, CAP) + fix_rows(seed, o.ALPHAS, P["shadow_days"])


def jack_job(seed):
    return (o.replicate(D, seed, CAP, alphas=(.05,), only=("same_org", "new_org"))
            + fix_rows(seed, (.05,), (FIX["days"],)))


# ---- audit: calibration sets are drawn with replacement from a finite population whose risk is known exactly

def spread(rng, size, total):
    """Counts of a uniform random subset of `total` rows in which every organisation keeps at least one."""
    rest = np.repeat(np.arange(len(size)), size - 1)
    return 1 + np.bincount(rng.permutation(rest)[:total - len(size)], minlength=len(size))


def permute_within(rng, values, strata):
    out = values.copy()
    for s in np.unique(strata):
        i = np.flatnonzero(strata == s)
        out[i] = values[rng.permutation(i)]
    return out


def thin(rng, org, keep_n):
    """Random subset keeping keep_n[org] rows of each organisation."""
    order = np.lexsort((rng.random(len(org)), org))
    start = np.r_[0, np.cumsum(np.bincount(org, minlength=len(keep_n)))[:-1]]
    rank = np.empty(len(org), int)
    rank[order] = np.arange(len(org)) - start[org[order]]
    return rank < keep_n[org]


def audit_job(seed):
    rng = np.random.default_rng([seed, 7])
    fit = o.unit(f"split{seed}", D.orgs)[D.org] < .4
    out = []
    for name in o.MODELS:
        lev, g = o.fit_scores(D, name, fit)
        t = np.flatnonzero(~fit & D.y)
        codes, org = np.unique(D.org[t], return_inverse=True)
        lv, text, j = lev[t], D.text[t], len(codes)
        size = np.bincount(org)
        distinct = pd.DataFrame(dict(o=org, t=text)).drop_duplicates()
        first = np.zeros(len(t), bool)
        first[distinct.index] = True
        cap20 = np.minimum(size, 20)
        same_total = spread(rng, size, cap20.sum())
        rank = np.empty(j, int)
        rank[np.argsort(-size)] = np.arange(j)
        strata = np.digitize(rank, [10, 30, 100, 300])[org]  # largest 10, next 20, ...
        pops = {"real": (org, lv), "scores_permuted": (org, rng.permutation(lv)),
                "scores_permuted_in_size_strata": (org, permute_within(rng, lv, strata)),
                "size_cap20": (org[m := thin(rng, org, cap20)], lv[m]),
                "size_cap20_control": (org[m := thin(rng, org, same_total)], lv[m]),
                "dedup": (org[first], lv[first]),
                "dedup_control": (org[m := thin(rng, org, np.bincount(org[first], minlength=j))], lv[m])}
        for pop, (po, pl) in pops.items():
            miss, n = o.cum(po, pl, j, g), np.bincount(po, minlength=j)
            miss, n = miss[n > 0], n[n > 0]
            r, w = miss / n[:, None], np.minimum(n, CAP)[:, None]
            true = dict(inc=miss.sum(0) / n.sum(), org=r.mean(0), cap=(w * r).sum(0) / w.sum())
            hist = np.bincount(pl, minlength=g + 1) / len(pl)
            jc = len(n) // 2
            for design in ("orgs", "incidents") if pop == "real" else ("orgs",):
                for a in o.ALPHAS if pop == "real" else (.05,):
                    hit = {}
                    for d in range(P["audit_draws"]):
                        if design == "orgs":
                            i = rng.integers(0, len(n), jc)
                            cm, cn = miss[i], n[i]
                        else:  # one TP per unit: incidents really are independent draws
                            c = rng.multinomial(n.sum() // 2, hist)
                            cm, cn = c[:-1].cumsum()[None], np.array([c.sum()])
                        if pop == "real" and design == "orgs":
                            ks = o.calibrate(cm, cn, a, CAP, rng=rng)
                        else:
                            q, m = cm.sum(0), cn.sum()
                            ks = dict(rcps_inc=o.last(o.stats.binom.cdf(q, m, a) <= o.DELTA), crc_inc=o.last((q + 1) / (m + 1) <= a))
                        for method, k in ks.items():
                            hit.setdefault(method, []).append([true[z][k] if k >= 0 else 0. for z in ("inc", "org", "cap")])
                    for method, v in hit.items():
                        v = np.array(v)
                        for i, z in enumerate(("inc", "org", "cap")):
                            out.append(dict(seed=seed, model=name, pop=pop, design=design, alpha=a, method=method, target=z,
                                            mean=v[:, i].mean(), exceed=(v[:, i] > a + o.EPS).mean(), n_tp=int(n.sum()), n_org=len(n),
                                            effective=float(n.sum() ** 2 / (n ** 2).sum()), largest=float(n.max() / n.sum())))
    return out


def novel_job(seed):
    out = []
    a = .05
    u = o.unit(f"split{seed}", D.orgs)
    fit, cal, test = o.arms(D, seed)["new_org"]
    pool = np.flatnonzero(u >= .4)
    n_tp = np.bincount(D.org[D.y], minlength=D.n_org)
    rate = n_tp / np.maximum(np.bincount(D.org, minlength=D.n_org), 1)
    rng = np.random.default_rng([seed, 9])
    base = rng.permutation(pool[n_tp[pool] > 0])
    base = base[:len(base) // 2 * 2]
    def paired(key):
        """Oracle control (uses labels): neighbours in `key` go one to calibration, one to test."""
        b = base[np.argsort(key[base], kind="stable")].reshape(-1, 2)
        side = rng.integers(0, 2, len(b))
        c, t = np.zeros(D.n_org, bool), np.zeros(D.n_org, bool)
        c[b[np.arange(len(b)), side]] = t[b[np.arange(len(b)), 1 - side]] = True
        return c[D.org], t[D.org]
    top = np.isin(np.arange(D.n_org), pool[np.argsort(-n_tp[pool])[:10]])[D.org]
    pairs = {"unmatched": (cal, test), "halves": paired(np.zeros(D.n_org)), "matched_size": paired(n_tp.astype(float)),
             "matched_tp_rate": paired(rate), "drop_top10": (cal & ~top, test & ~top)}
    seen = np.isin(D.pair, D.pair[fit | cal])
    for name in o.MODELS:
        lev, g = o.fit_scores(D, name, fit)
        for tag, (c, t) in pairs.items():
            cm, cn, _, _ = o.counts(D, lev, g, c)
            tm, tn, tc, tt = o.counts(D, lev, g, t)
            k = o.calibrate(cm, cn, a, CAP)["rcps_inc"]
            row = dict(seed=seed, model=name, tag=tag, **o.risks(tm, tn, tc, tt, k, CAP, a))
            if tag == "unmatched":
                y = test & D.y
                m = y & (lev <= k)
                by = np.sort(np.bincount(D.org[m], minlength=D.n_org))[::-1]
                row.update(novel_tp=float((~seen[y]).mean()), novel_miss=float((~seen[m]).mean()) if m.any() else np.nan,
                           risk_novel=float((lev[y & ~seen] <= k).mean()), risk_seen=float((lev[y & seen] <= k).mean()),
                           miss_top1=float(by[0] / max(by.sum(), 1)), miss_top5=float(by[:5].sum() / max(by.sum(), 1)))
            out.append(row)
    return out


def sens_job(args):
    seed, noise = args
    keep = D.y
    try:
        clean = keep.copy()
        rng = np.random.default_rng([seed, 11])
        if noise == "incident10":  # 10% of TPs recorded as not TP, independently
            dirty = clean & (rng.random(len(clean)) >= .10)
        elif noise == "org20":  # in 20% of organisations half of the TPs are recorded as not TP
            dirty = clean & ~((rng.random(D.n_org) < .2)[D.org] & (rng.random(len(clean)) < .5))
        else:
            dirty = clean
        fit, cal, test = o.arms(D, seed)["new_org"]
        same = o.arms(D, seed)["same_org"]
        out = []
        for name in o.MODELS:
            D.y = dirty
            lev, g = o.fit_scores(D, name, fit)
            for arm, (c, t) in {"new_org": (cal, test), "same_org": same[1:]}.items():
                D.y = dirty
                cm, cn, _, _ = o.counts(D, lev, g, c)
                ks = o.calibrate(cm, cn, .05, CAP, rng=np.random.default_rng([seed, 3]))
                D.y = clean
                tm, tn, tc, tt = o.counts(D, lev, g, t)
                out += [dict(seed=seed, noise=noise, arm=arm, model=name, method=m, **o.risks(tm, tn, tc, tt, k, CAP, .05))
                        for m, k in ks.items()]
        return out
    finally:
        D.y = keep


def go(job, items, out, kw=None, procs=12):
    path = o.WORK / f"{out}.parquet"
    if path.exists():
        raise SystemExit(f"{path} exists; refusing to overwrite")
    with Pool(procs, init, (kw or {},)) as p:
        rows = [r for part in p.imap_unordered(job, items) for r in part]
    pd.DataFrame(rows).to_parquet(path)
    print(out, len(rows), flush=True)


if __name__ == "__main__":
    stage = sys.argv[1]
    if stage == "main":
        go(main_job, range(SPLITS), "main")
    elif stage == "jack":
        for g in map(int, sys.argv[2:]):
            go(jack_job, range(SPLITS), f"jack_{g}", dict(drop=(g, GROUPS)))
    elif stage == "audit":
        go(audit_job, range(P["audit_fits"]), "audit")
    elif stage == "novel":
        go(novel_job, range(SPLITS), "novel")
    elif stage == "sens":
        n = P["sensitivity_splits"]
        for tag, kw, noises in (("base", {}, ("none", "incident10", "org20")), ("bp_positive", dict(bp_positive=True), ("none",)),
                                ("window_0", dict(window="0"), ("none",)), ("window_all", dict(window="all"), ("none",))):
            go(sens_job, [(s, z) for z in noises for s in range(n)], f"sens_{tag}", kw)
