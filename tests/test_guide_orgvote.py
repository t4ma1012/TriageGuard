import numpy as np
import pandas as pd

from src import guide_orgvote as g


def brute(score, y, org, scheme):
    """Plain-loop version of the frozen threshold rule."""
    best, units = np.inf, y.sum() if scheme == "incident" else len(set(org[y]))
    for t in sorted(set(score[np.isfinite(score)]), reverse=True):
        shares = pd.Series((score >= t)[y]).groupby(org[y]).mean()
        risk = (score >= t)[y].mean() if scheme == "incident" else shares.mean()
        if risk <= g.BUDGET + 1e-12 and units >= g.MIN_UNITS:
            best = t
    return best


def data(seed, n=900):
    r = np.random.default_rng(seed)
    org = np.array([f"o{int(v)}" for v in r.zipf(1.6, n) % 150])
    y = r.random(n) < .4
    score = np.round(r.normal(-1.0 * y, 1), 1)  # heavy ties
    score[r.random(n) < .3] = -np.inf
    return org, y, score, np.where(y, 1., 3.)


def test_crossfit_matches_brute_force_and_disjoint_orgs():
    for seed in range(4):
        org, y, s, w = data(seed)
        codes, names = pd.factorize(org, sort=True)
        n = len(names)
        n_tp, w_org = np.bincount(codes, y, n), np.bincount(codes, w, n)
        fold_of = g.allocate(org, y)
        fold = np.array([fold_of[o] for o in names])
        arm = g.Arm(s, y, w, codes, n)
        for scheme in g.SCHEMES:
            got, _ = g.crossfit(arm, np.ones((1, n)), fold, n_tp, w_org, scheme)
            closed = np.zeros(len(y), bool)
            for f in range(g.FOLDS):
                cal = fold[codes] != f
                closed |= ~cal & (s >= brute(s[cal], y[cal], org[cal], scheme))
            want = [closed[y].mean(), pd.Series(closed[y]).groupby(org[y]).mean().mean(), w[closed].sum() / w.sum()]
            assert np.allclose(got[0], want)


def test_bootstrap_copy_equals_duplicated_organisation():
    org, y, s, w = data(9)
    dup = org == "o1"
    org2 = np.r_[org, np.full(dup.sum(), "o1_copy")]
    y2, s2, w2 = (np.r_[v, v[dup]] for v in (y, s, w))
    fold_of = g.allocate(org, y) | {}
    fold_of["o1_copy"] = fold_of["o1"]
    out = []
    for o, yy, ss, ww, times in ((org, y, s, w, 2.), (org2, y2, s2, w2, 1.)):
        codes, names = pd.factorize(o, sort=True)
        n, m = len(names), np.ones((1, len(names)))
        m[0, list(names).index("o1")] = times
        out.append([g.crossfit(g.Arm(ss, yy, ww, codes, n), m, np.array([fold_of[x] for x in names]),
                               np.bincount(codes, yy, n), np.bincount(codes, ww, n), k)[0][0] for k in g.SCHEMES])
    assert np.allclose(*out)


def test_schemes_differ_when_one_org_dominates():
    """100 TP in one org, 30 single-TP orgs. Closing 5 of the big org's TP costs 5/130 by incident, 0.16% by org."""
    org = np.array(["big"] * 100 + [f"s{i}" for i in range(30)])
    y, s = np.ones(130, bool), np.r_[np.full(5, 9.), np.full(5, 8.), np.full(90, 1.), np.full(30, 0.)]
    codes, names = pd.factorize(org, sort=True)
    n_tp, arm = np.bincount(codes, y, 31), g.Arm(s, y, np.ones(130), codes, 31)
    lev = {k: arm.levels[g.pick(arm, np.ones((1, 31)), n_tp, k)[0]] for k in g.SCHEMES}
    assert lev == dict(incident=9., org=1.)  # 10/130 > 5%; 1/31 <= 5%


def test_sparse_or_over_budget_means_always_review():
    for units, s0 in ((19, -np.inf), (25, 1.)):  # too few units; one tied block over budget
        org, y = np.array([f"o{i}" for i in range(units + 1)]), np.r_[np.ones(units, bool), False]
        s = np.r_[np.full(units, s0), 1.]
        codes, _ = pd.factorize(org, sort=True)
        n_tp = np.bincount(codes, y, units + 1)
        for k in g.SCHEMES:
            assert g.pick(g.Arm(s, y, np.ones(units + 1), codes, units + 1), np.ones((1, units + 1)), n_tp, k)[0] == -1
