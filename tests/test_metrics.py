import numpy as np
import pytest

from src.eval import metrics as M


def test_wilson_known_value():
    p, lo, hi = M.wilson(10, 15)  # giá trị Wilson 95% tra tay: 0.4171, 0.8482
    assert p == pytest.approx(2 / 3) and lo == pytest.approx(0.4171, abs=1e-3) and hi == pytest.approx(0.8482, abs=1e-3)
    assert M.wilson(0, 0)[1:] == (0.0, 1.0)


def test_mcnemar_and_holm():
    a = [1] * 10 + [0] * 0 + [1] * 5
    b = [0] * 10 + [1] * 0 + [1] * 5
    bb, c, p = M.mcnemar(a, b)
    assert (bb, c) == (10, 0) and p == pytest.approx(2 * 0.5 ** 10)
    assert list(M.holm([0.01, 0.04, 0.03])) == pytest.approx([0.03, 0.06, 0.06])


def test_fpr_weighted_and_recall_counts():
    y = [False, False, True, True]
    p = [True, False, True, False]
    assert M.fpr(y, p) == 0.5
    assert M.fpr(y, p, w=[3, 1, 1, 1]) == 0.75
    assert M.recall_counts(y, p) == (1, 2)
    assert M.recall_counts(y, p, mask=[1, 1, 1, 0]) == (1, 1)


def test_ordinal_metrics():
    t = ["low", "medium", "high", "critical"]
    assert M.qwk(t, t) == pytest.approx(1.0)
    assert M.ordinal_mae(t, ["low", "low", "low", "low"]) == pytest.approx((0 + 1 + 2 + 3) / 4)


def test_ece():
    assert M.ece([0.9, 0.9], [1, 1]) == pytest.approx(0.1)
    assert M.ece([0.55, 0.95], [1, 0]) == pytest.approx(0.5 * 0.45 + 0.5 * 0.95)


def test_bootstrap_stratified_keeps_strata_sizes():
    strata = np.array([0] * 5 + [1] * 95)
    x = np.array([1.0] * 5 + [0.0] * 95)
    est, lo, hi = M.bootstrap_ci(lambda i: x[i].sum(), 100, strata=strata, n_boot=200)
    assert est == lo == hi == 5.0  # tầng 0 luôn đủ 5 phần tử giá trị 1
    est2, lo2, hi2 = M.bootstrap_ci(lambda i: x[i].mean(), 100, n_boot=500)
    assert lo2 <= est2 <= hi2 and hi2 > lo2
