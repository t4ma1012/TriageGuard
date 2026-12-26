import numpy as np
import pandas as pd
import pytest
from scipy import sparse
from scipy.optimize import minimize
from sklearn.metrics import roc_auc_score

from src import feat3 as f

RNG = np.random.default_rng(0)


def test_first_and_later_leave_a_gap_and_share_no_alert():
    n = 400
    org, t0, key, group = RNG.integers(0, 6, n), RNG.integers(0, 10 ** 6, n), np.arange(n), RNG.integers(0, 900, n)
    org[org == 5] = np.where(RNG.random((org == 5).sum()) < .2, 5, 0)  # one organisation too small
    first, test = f.first_and_later(org, t0, key, group, 20)
    for g in range(6):
        i = np.flatnonzero(org == g)
        if len(i) <= 20:
            assert (first[g] == -1).all() and not test[i].any()
            continue
        assert set(first[g]) == set(i[np.argsort(t0[i], kind="stable")][:20]) and (np.diff(t0[first[g]]) >= 0).all()
        assert t0[i[test[i]]].min() > t0[first[g]].max() + 3600 and not np.isin(group[i[test[i]]], group[first[first >= 0]]).any()


def test_areas_match_sklearn_with_counts_and_ties():
    org, s = np.sort(RNG.integers(0, 5, 200)), RNG.integers(0, 12, 200) / 3
    pos, neg = RNG.integers(0, 4, 200), RNG.integers(0, 4, 200)
    long = lambda q: (np.r_[np.ones(pos[q].sum()), np.zeros(neg[q].sum())], np.r_[np.repeat(s[q], pos[q]), np.repeat(s[q], neg[q])])  # noqa: E731
    r = f.areas(s, pos, neg, org)
    assert r["auc"] == pytest.approx(roc_auc_score(*long(org >= 0)))
    assert r["within"] == pytest.approx(np.mean([roc_auc_score(*long(org == g)) for g in range(5)])) and r["within_orgs"] == 5


def problem(rows=7, k=12, p=6):
    x = RNG.integers(0, 3, (rows, k, p)) * .7
    return x, RNG.normal(0, 4, (rows, k)), (RNG.random((rows, k)) < .4).astype(float)


def test_weights_give_the_penalised_mode():
    x, off, y = problem()
    kernel = 2. + .5 * x @ x.transpose(0, 2, 1)
    a = f.weights(kernel, off, y)
    for g in range(len(x)):
        z = np.c_[np.ones(12) * 2 ** .5, x[g] * .5 ** .5]
        loss = lambda b: -(y[g] * (off[g] + z @ b) - np.logaddexp(0, off[g] + z @ b)).sum() + b @ b / 2  # noqa: E731
        b = minimize(loss, np.zeros(7), method="BFGS", options=dict(gtol=1e-9)).x
        assert np.allclose(kernel[g] @ a[g], z @ b, atol=1e-4)


def test_level_is_the_mode_without_values_and_reads_only_the_number_of_tps():
    _, off, y = problem()
    d = f.level(off, y, 3.)
    assert np.allclose(d, (np.full((7, 12, 12), 3.) @ f.weights(np.full((7, 12, 12), 3.), off, y)[:, :, None])[:, 0, 0], atol=1e-5)
    assert np.allclose(d, f.level(off, y[:, ::-1], 3.))


def toy():
    d = f.Newcomers.__new__(f.Newcomers)
    n = 300
    d.n, d.org, d.t0, d.key, d.group = n, np.repeat(np.arange(3), 100), np.tile(np.arange(100) * 7200, 3), np.arange(n), np.arange(n)
    x = sparse.csr_matrix(np.eye(4, dtype=np.float32)[RNG.integers(0, 4, n)])
    d.b = dict.fromkeys(("t", "d", "dt", "c", "m", "e"), x)
    d.value = np.asarray(x.argmax(1)).ravel()
    d.y = (d.value + d.org) % 2 == 0  # every organisation grades the values in its own way
    first, test = f.first_and_later(d.org, d.t0, d.key, d.group, 50)
    d.tested, d.first = np.arange(3), first
    d.rep = np.flatnonzero(test)
    d.at = d.org[d.rep]
    d.pos, d.neg = d.y[d.rep].astype(int), (~d.y[d.rep]).astype(int)
    return d


def test_correction_learns_what_each_organisation_calls_a_tp_and_level_cannot():
    d, g = toy(), np.array([0, 2])  # a subset of organisations: rows must stay aligned
    loc = f.Local(d, "tdcme", g)
    y = d.y[d.first[g]].astype(float)
    s = loc.correct(np.zeros((2, 50)), y, 3., .3)
    assert ((s > 0) == d.y[d.rep[loc.cells]]).all()
    assert f.areas(f.level(np.zeros((2, 50)), y, 3.)[loc.row], d.pos[loc.cells], d.neg[loc.cells], loc.row)["within"] == .5
    x = d.b["t"].toarray()  # by hand: six identical blocks, weights on the first ten incidents only
    a = f.weights(3 + .3 * 6 * x[d.first[g[1], :10]] @ x[d.first[g[1], :10]].T[None], np.zeros((1, 10)), y[1:, :10])[0]
    hand = 3 * a.sum() + .3 * 6 * x[d.rep[loc.cells][loc.row == 1]] @ x[d.first[g[1], :10]].T @ a
    assert np.allclose(loc.correct(np.zeros((2, 10)), y[:, :10], 3., .3)[loc.row == 1], hand)


def test_last_grade_uses_the_latest_match_and_falls_back_to_the_rate():
    d, g = toy(), np.array([1, 2])
    loc = f.Local(d, "t", g)
    s, met = f.last_grade(d, "t", g, loc.cells, loc.row, 5)
    for c, r, z, m in zip(loc.cells, loc.row, s, met):
        i = d.first[g[r], :5]
        same = i[d.value[i] == d.value[d.rep[c]]]
        assert m == bool(len(same)) and z == pytest.approx(float(d.y[same[-1]]) if len(same) else (d.y[i].sum() + .5) / 6)


def test_shares_of_a_gain_add_up_and_start_at_zero():
    from src.feat2 import SUBSETS
    from src.feat3_report import shares
    v = pd.Series(RNG.random(31), SUBSETS)
    assert shares(v, 0.).sum() == pytest.approx(v["tdcme"]) and shares(v, .7).sum() == pytest.approx(v["tdcme"] - .7)
    only = pd.Series({s: .2 * ("m" in s) for s in SUBSETS})
    assert shares(only, 0.)["m"] == pytest.approx(.2) and shares(only, 0.).drop("m").abs().max() < 1e-12


def test_a_constant_grade_teaches_nothing_about_equal_rows():
    x, off, _ = problem()
    x[:] = x[:, :1]  # every incident looks alike: the correction moves all of them together, whichever were the TPs
    y = (RNG.random((7, 12)) < .5).astype(float)
    kernel = 2. + .5 * x @ x.transpose(0, 2, 1)
    off[:] = off[:, :1]
    a, b = f.weights(kernel, off, y), f.weights(kernel, off, np.repeat(y.mean(1, keepdims=True), 12, 1))
    assert np.allclose((kernel @ a[:, :, None]), (kernel @ b[:, :, None]), atol=1e-5)
