import numpy as np
import pytest
from sklearn.metrics import roc_auc_score

from src import feat as f
from src import feat_data as fd
from src import feat_sets as fs
from src import orgrisk as o

RNG = np.random.default_rng(0)


def test_auc_matches_sklearn_with_ties():
    s, y = RNG.integers(0, 9, 500), RNG.random(500) < .3
    assert f.auc(s, y) == pytest.approx(roc_auc_score(y, s))


def test_within_auc_is_the_mean_over_large_enough_organisations():
    org, s, y = RNG.integers(0, 6, 400), RNG.integers(0, 7, 400) - 3., RNG.random(400) < .4
    org[-3:], y[-3:] = 6, [True, False, True]  # too small, ignored
    want = np.mean([roc_auc_score(y[org == k], s[org == k]) for k in range(6)])
    assert f.within_auc(s, y, org) == (pytest.approx(want), 6)


def test_encoder_reads_training_labels_only_and_unseen_values_fall_back_to_filled():
    i, v = np.array([0, 1, 2, 3, 4, 4, 5]), np.array([0, 0, 1, 2, 0, 2, -1])
    y, train = np.array([1, 0, 1, 1, 1, 0], bool), np.array([1, 1, 1, 0, 0, 1], bool)
    s, blank, filled, unseen = f.encode(i, v, 3, 6, y, train, 10)
    y2 = np.where(train, y, ~y)
    assert (f.encode(i, v, 3, 6, y2, train, 10)[0] == s).all()
    assert s[3] == pytest.approx(blank[3]) and unseen.tolist() == [False, False, False, True, False, False]
    assert s[4] == pytest.approx((s[0] + blank[3]) / 2) and filled.tolist() == [True] * 5 + [False] and s[5] == blank[5]


def test_unseen_values_tie_exactly_whatever_their_number():
    n = np.arange(1, 60)
    i, v = np.repeat(np.arange(len(n)), n), np.arange(n.sum()) + 1
    y, train = np.ones(len(n) + 3, bool), np.zeros(len(n) + 3, bool)
    train[-3:], y[-1] = True, False
    s, blank, _, unseen = f.encode(np.r_[i, len(n) + np.arange(3)], np.r_[v, 0, 0, 0], n.sum() + 1, len(y), y, train, 10)
    assert unseen[:-3].all() and (s[:-3] == blank[0]).all()


def test_missed_at_splits_a_tied_block():
    assert fs.missed_at(np.array([0, 1, 1, 2]), np.array([1, 1, 0, 1], bool), .5) == pytest.approx(.5)


def test_pairs_drop_blanks_of_filled_incidents():
    i, v = fd.pairs(np.array([0, 0, 0, 1, 1]), np.array([5, 7, 5, 7, 7]), np.array([0, 1, 0, 1, 1], bool))
    assert i.tolist() == [0, 1] and v.tolist() == [5, -1]


def test_card_row_separates_the_blank_code():
    import pandas as pd
    entity = np.array(["Ip"] * 4 + ["User"] * 4, object)
    r = fd.card_row(pd.Series([1, 1, 2, 3, 9, 9, 9, 9]), np.array([0, 1, 0, 0, 0, 1, 1, 0]), entity, "IpAddress")
    assert r["top"] == "9" and r["top_is_largest_code"] and r["top_when_other_entity"] == 1 and r["top_when_own_entity"] == 0
    assert r["filled"] == .5 and r["values"] == 3 and r["one_org_values"] == pytest.approx(2 / 3) and r["one_org_rows"] == .5


def test_outcome_agrees_with_the_shared_engine():
    n, g = 3000, 40
    lev, y, cal = RNG.integers(0, g + 1, n), RNG.random(n) < .4, RNG.random(n) < .5
    lev[y] = np.maximum(lev[y], RNG.integers(0, g + 1, y.sum()))
    org = np.zeros(n, int)
    k = o.calibrate(o.cum(org[cal & y], lev[cal & y], 1, g), np.array([(cal & y).sum()]), .05, 30)["rcps_inc"]
    missed, closed = fs.outcome(lev, y, cal, g, fs.limits(n))
    assert missed == pytest.approx((lev[~cal & y] <= k).mean()) and closed == pytest.approx((lev[~cal] <= k).mean())


def test_distinct_rows():
    from scipy import sparse
    first, code = fs.distinct(sparse.csr_matrix(np.array([[1, 0], [0, 1], [1, 0], [0, 0]], float)))
    assert len(first) == 3 and code[0] == code[2] and len({code[0], code[1], code[3]}) == 3


def test_shared_keeps_columns_by_fit_organisations():
    from scipy import sparse
    d = object.__new__(fs.Part)
    d.x, d.gx, d.n_org = sparse.csr_matrix(np.array([[1, 1, 0], [1, 0, 1]], float)), None, 3
    d.org, d.text = np.array([0, 0, 1, 2]), np.array([0, 1, 1, 0])
    assert d.shared(np.array([1, 1, 1, 0], bool), 2).x.shape[1] == 2  # column 1 occurs in organisation 0 only (2 is not in the fit)
    assert d.shared(np.ones(4, bool), 1) is d


def test_conflicts_compare_the_same_incidents_inside_and_outside():
    d = object.__new__(f.Incidents)
    d.text, d.org, d.orgs = np.array([0, 0, 0, 0, 1]), np.array([0, 0, 1, 1, 1]), np.arange(2)
    d.y, d.n = np.array([1, 1, 0, 0, 1], bool), 5
    r = f.conflicts(d)
    assert r["leave_one_out_auc"] <= 1 and r["ceiling_closed"] == pytest.approx(.06)
    assert r["clash_same_org"] == 0 and r["clash_other_org"] == 1 and r["compared"] == .8 and r["in_mixed"] == .8
