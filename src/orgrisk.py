"""Does a missed-TP budget calibrated on some organisations hold on others? Engine shared by every orgrisk study.

An incident is auto-closed when its TP score falls at or below the threshold; tied scores close together. Thresholds are
picked on a label-free grid fixed before calibration. Level -1 closes nothing. Model, grid and gates never see calibration
or test labels.
"""
import hashlib
from pathlib import Path

import numpy as np
import pandas as pd
import xgboost as xgb
from scipy import sparse, stats
from sklearn.linear_model import LogisticRegression
from sklearn.svm import LinearSVC

WORK, OUT = Path("data/interim/orgrisk"), Path("results/orgrisk")
TP = "TruePositive"
MODELS = ("svm", "lr", "xgb")
ALPHAS = (.01, .02, .05, .10)
DELTA, MIN_DF, DEV_SHARE, EPS, THREADS = .10, 20, .30, 1e-9, 1
WINDOW_S, DAY = 3600, 86400
START = 1716681600  # 2024-05-26 UTC: 1% quantile of first alerts; earlier stragglers do not start an onboarding


def unit(seed, ids):
    """Stable uniform draw per id: removing some ids leaves the others' draws unchanged."""
    return np.array([int.from_bytes(hashlib.blake2b(f"{seed}|{i}".encode(), digest_size=8).digest(), "big") for i in ids]) / 2 ** 64


def unit_rows(seed, key):
    """Same property per incident, vectorised (splitmix64 of a stable incident key)."""
    z = key.astype("uint64") + np.uint64(int(unit(seed, ["rows"])[0] * 2 ** 63))
    for shift, mult in ((30, 0xBF58476D1CE4E5B9), (27, 0x94D049BB133111EB)):
        z = (z ^ (z >> np.uint64(shift))) * np.uint64(mult)
    return (z ^ (z >> np.uint64(31))) / 2 ** 64


class Data:
    def __init__(self, window="1h", part="confirm", bp_positive=False, drop=None):
        inc = pd.read_parquet(WORK / f"inc_{window}.parquet")
        self.x = sparse.load_npz(WORK / f"X_{window}.npz").tocsr()
        orgs, code = np.unique(inc.org.to_numpy(), return_inverse=True)
        dev = unit("orgrisk-dev", orgs) < DEV_SHARE
        use = {"dev": dev, "confirm": ~dev, "all": np.ones(len(orgs), bool)}[part]
        if drop is not None:  # delete-a-group jackknife
            use &= (unit("orgrisk-jack", orgs) * drop[1]).astype(int) != drop[0]
        rows = np.flatnonzero(use[code])
        self.orgs, self.org = np.unique(code[rows], return_inverse=True)
        d = inc.iloc[rows]
        self.y = d.grade.isin([TP, "BenignPositive"] if bp_positive else [TP]).to_numpy()
        self.key = d.org.to_numpy("int64") * 10 ** 8 + d.incident.to_numpy("int64")
        self.t0, self.pair = d.t0.to_numpy(), d.pair.to_numpy()
        self.texts, first, self.text = np.unique(d.text.to_numpy(), return_index=True, return_inverse=True)
        self.x = self.x[rows[first]]  # one row per distinct feature vector
        self.n_org = len(self.orgs)
        # label-free grid source: incidents of organisations outside this part
        other = dev[code] if part == "confirm" else None
        self.gx = self.gw = None
        if other is not None:
            t, f, w = np.unique(inc.text.to_numpy()[other], return_index=True, return_counts=True)
            self.gx, self.gw = sparse.load_npz(WORK / f"X_{window}.npz").tocsr()[np.flatnonzero(other)[f]], w


def train(name, x, y, w):
    if name == "svm":
        return LinearSVC(C=.1).fit(x, y, sample_weight=w).decision_function
    if name == "lr":
        return LogisticRegression(C=1., solver="liblinear").fit(x, y, sample_weight=w).decision_function
    m = xgb.XGBClassifier(n_estimators=300, max_depth=8, learning_rate=.1, tree_method="hist", n_jobs=THREADS, random_state=0)
    m.fit(x, y, sample_weight=w)
    return lambda z: m.predict(z, output_margin=True).astype(float)


def fit_scores(data, name, fit, org_balanced=0., gate=0):
    """Score of every distinct text (and grid levels). org_balanced: exponent b, each incident weighted n_org ** -b.
    gate: an incident whose first detector:title pair occurred in fewer than `gate` fit organisations is never closed."""
    n = np.bincount(data.org[fit], minlength=data.n_org)
    w = np.maximum(n[data.org[fit]], 1.) ** -org_balanced
    g = pd.DataFrame(dict(t=data.text[fit], y=data.y[fit], w=w)).groupby(["t", "y"]).w.sum().reset_index()
    xf, wf = data.x[g.t.to_numpy()], g.w.to_numpy() * fit.sum() / w.sum()
    count = np.bincount(data.text[fit], minlength=data.x.shape[0])
    col = np.flatnonzero((data.x > 0).T @ count >= MIN_DF)
    f = train(name, xf[:, col], g.y.to_numpy(), wf)
    s = f(data.x[:, col])
    if data.gx is None:
        gs, gw = s[count > 0], count[count > 0]
    else:
        gs, gw = f(data.gx[:, col]), data.gw
    o = np.argsort(gs)
    c = np.cumsum(gw[o]) / gw.sum()
    q = np.r_[np.linspace(0, .1, 200, endpoint=False), np.linspace(.1, 1, 300)]
    grid = np.unique(gs[o][np.minimum(np.searchsorted(c, q), len(o) - 1)])
    lev = np.searchsorted(grid, s, side="left")[data.text]  # closed at level k iff score <= grid[k]
    if gate:
        u = pd.DataFrame(dict(p=data.pair[fit], o=data.org[fit])).drop_duplicates().groupby("p").size()
        lev = np.where(pd.Series(data.pair).map(u).fillna(0).to_numpy() < gate, len(grid), lev)
    return lev, len(grid)


def cum(org, lev, n_org, n_lev):
    """organisations x levels: how many of these incidents are closed at each level."""
    return np.bincount(org * (n_lev + 1) + lev, minlength=n_org * (n_lev + 1)).reshape(n_org, -1)[:, :-1].cumsum(1)


def last(ok):
    """Fixed sequence: deepest level before the first failure."""
    bad = ~ok
    return int(np.argmax(bad)) - 1 if bad.any() else len(ok) - 1


def wsr_safe(w, alpha, delta, rng):
    """Waudby-Smith & Ramdas betting test of mean >= alpha, per column of w in [0, 1]."""
    w = w[rng.permutation(len(w))]
    t = np.arange(1, len(w) + 1)[:, None]
    mu = (.5 + w.cumsum(0)) / (t + 1)
    var = (.25 + ((w - mu) ** 2).cumsum(0)) / (t + 1)
    prev = np.vstack([np.full((1, w.shape[1]), .25), var[:-1]])
    lam = np.minimum(np.sqrt(2 * np.log(1 / delta) / (prev * t * np.log(t + 1))), .75 / (1 - alpha))
    return np.log1p(lam * (alpha - w)).cumsum(0).max(0) >= np.log(1 / delta)


def hb_safe(mean, n, alpha, delta):
    """Hoeffding-Bentkus p-value of mean >= alpha (Learn-then-Test)."""
    a = np.clip(np.minimum(mean, alpha), 1e-12, 1 - 1e-12)
    kl = a * np.log(a / alpha) + (1 - a) * np.log((1 - a) / (1 - alpha))
    p = np.minimum(np.exp(-n * kl), np.e * stats.binom.cdf(np.ceil(n * mean - 1e-9), n, alpha))
    return (p <= delta) & (mean < alpha)


METHODS = ("point_inc", "crc_inc", "rcps_inc", "robust_inc", "point_org", "crc_org", "rcps_org_hb", "rcps_org_wsr",
           "crc_cap", "rcps_cap_wsr")


def calibrate(miss, n, alpha, cap, delta=DELTA, rng=None):
    """miss: TP-bearing organisations x levels (closed TPs); n: their TP counts. -> {method: level}"""
    miss, n = miss[n > 0], n[n > 0]
    rng = rng or np.random.default_rng(0)
    if not len(n):
        return dict.fromkeys(METHODS, -1)
    j, tot, pooled = len(n), n.sum(), miss.sum(0)
    r = miss / n[:, None]
    r_org, r_inc = r.mean(0), pooled / tot
    w = np.minimum(n, cap)[:, None]
    e = miss - r_inc * n[:, None]
    se = np.sqrt(j / max(j - 1, 1) * (e ** 2).sum(0)) / tot
    # a zero-variance level (nothing missed yet) is accepted, as an analyst using this formula would
    out = dict(
        point_inc=r_inc <= alpha + EPS, point_org=r_org <= alpha + EPS,
        crc_inc=(pooled + 1) / (tot + 1) <= alpha + EPS, crc_org=(r.sum(0) + 1) / (j + 1) <= alpha + EPS,
        rcps_inc=stats.binom.cdf(pooled, tot, alpha) <= delta,
        robust_inc=r_inc + stats.t.ppf(1 - delta, max(j - 1, 1)) * se <= alpha + EPS,
        rcps_org_hb=hb_safe(r_org, j, alpha, delta), rcps_org_wsr=wsr_safe(r, alpha, delta, rng),
        crc_cap=(w * (r - alpha)).sum(0) + cap * (1 - alpha) <= EPS,
        rcps_cap_wsr=wsr_safe(w * (r - alpha) / cap + alpha, alpha, delta, rng))
    return {k: last(v) for k, v in out.items()}


def risks(miss, n, closed, total, k, cap, alpha):
    """What happens on the test incidents at level k."""
    m = miss[:, k] if k >= 0 else np.zeros(len(n))
    b = n > 0
    r, w, big = m[b] / n[b], np.minimum(n[b], cap), n[b] >= 5
    return dict(inc=m.sum() / n.sum(), org=r.mean(), cap=(w * r).sum() / w.sum(),
                coverage=(closed[:, k].sum() if k >= 0 else 0) / total,
                **(dict(over5=float((r[big] > alpha).mean()), p95=float(np.quantile(r[big], .95)), worst=float(r[big].max()))
                   if big.any() else dict.fromkeys(("over5", "p95", "worst"), np.nan)))


def counts(data, lev, n_lev, mask):
    y = mask & data.y
    return (cum(data.org[y], lev[y], data.n_org, n_lev), np.bincount(data.org[y], minlength=data.n_org),
            cum(data.org[mask], lev[mask], data.n_org, n_lev), int(mask.sum()))


def arms(data, seed):
    """The first four arms share one fitted model, so they differ only in how calibration and test relate. In the *_later
    arms the model may have seen later incidents of other organisations: they isolate the calibration-to-test gap, they are
    not a forecast. `temporal` is the forecast: everything in time order, 80% of organisations per seed."""
    u = unit(f"split{seed}", data.orgs)[data.org]
    v, v2, keep = unit_rows(f"half{seed}", data.key), unit_rows(f"mix{seed}", data.key), unit(f"sub{seed}", data.orgs)[data.org] < .8
    fit, pool = u < .4, u >= .4
    cut = np.median(data.t0[pool])
    early, late = data.t0 + WINDOW_S < cut, data.t0 >= cut
    cal_org = u < .7
    t1, t2 = np.quantile(data.t0[keep], [.4, .7])
    return {"same_org": (fit, pool & (v < .5), pool & (v >= .5)), "new_org": (fit, pool & cal_org, pool & ~cal_org),
            "same_org_later": (fit, pool & early, pool & late),
            "new_org_later": (fit, pool & cal_org & early, pool & ~cal_org & late),
            "random": (v2 < .4, (v2 >= .4) & (v2 < .7), v2 >= .7),
            "temporal": (keep & (data.t0 + WINDOW_S < t1), keep & (data.t0 >= t1) & (data.t0 + WINDOW_S < t2), keep & (data.t0 >= t2))}


def replicate(data, seed, cap, models=MODELS, alphas=ALPHAS, only=None, **kw):
    rows, cache = [], {}
    for arm, (fit, cal, test) in arms(data, seed).items():
        if only and arm not in only:
            continue
        for name in models:
            key = (name, arm if arm in ("random", "temporal") else "")
            if key not in cache:
                cache[key] = fit_scores(data, name, fit, **kw)
            lev, g = cache[key]
            cm, cn, _, _ = counts(data, lev, g, cal)
            tm, tn, tc, tt = counts(data, lev, g, test)
            for a in alphas:
                for method, k in calibrate(cm, cn, a, cap, rng=np.random.default_rng([seed, 3])).items():
                    rows.append(dict(seed=seed, arm=arm, model=name, alpha=a, method=method, level=k,
                                     **risks(tm, tn, tc, tt, k, cap, a)))
    return rows


def shadow(data, lev, n_lev, test, k_global, alpha, days, mode, delay=1):
    """Shadow period: for `days` after a new organisation's first incident everything is reviewed. From then on, an
    organisation whose TPs from the first `days - delay` days (labels need `delay` days) allow conformal risk control
    (n >= 1/alpha - 1) uses its local level: `min` with the transferred level, or `replace`. Uses no future information.
    -> per-organisation levels, incidents decided after the period, which organisations calibrate locally."""
    start = np.full(data.n_org, np.iinfo("int64").max)
    np.minimum.at(start, data.org[test], np.maximum(data.t0[test], START))
    age = data.t0 - start[data.org]
    seen, after = test & (age + WINDOW_S < (days - delay) * DAY), test & (age >= days * DAY)
    miss, n, _, _ = counts(data, lev, n_lev, seen)
    ok = (miss + 1) / (n[:, None] + 1) <= alpha + EPS
    local = np.where(ok.any(1), n_lev - 1 - ok[:, ::-1].argmax(1), -1)
    able = n >= 1 / alpha - 1 - EPS
    k = np.where(able, np.minimum(local, k_global) if mode == "min" else local, k_global)
    return k, after, able


def risks_by_org(miss, n, closed, total, k, cap, alpha):
    """`risks` with one level per organisation."""
    pick = lambda a: np.where(k >= 0, a[np.arange(len(k)), np.maximum(k, 0)], 0)[:, None]  # noqa: E731
    return risks(pick(miss), n, pick(closed), total, 0, cap, alpha)


def closing_bound(j, mean_n, biggest, alpha, delta):
    """Proposition 1 (paper/raid): a rule that keeps P(TP-weighted risk > alpha) <= delta for every distribution over
    organisations with at most `biggest` TPs closes anything with probability at most this, when calibrated on `j`
    i.i.d. organisations averaging `mean_n` TPs."""
    return float(np.exp(min(0., np.log(delta) + j * np.log1p(alpha * mean_n / ((1 - alpha) * biggest)))))
