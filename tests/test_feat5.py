import numpy as np
import pandas as pd
import pytest
from scipy import sparse

from scripts.feat5_gap import ITEMS, gaps
from src import feat5 as r


def toy():
    """Three organisations with two GUIDE_Train incidents each and one queue incident; detector j only at organisation j, detector 3 everywhere."""
    code = np.repeat([0, 1, 2], 3)
    old = np.tile([True, True, False], 3)
    det = np.zeros((9, 5))
    det[np.arange(9), [0, 3, 0, 1, 3, 1, 2, 3, 4]] = np.log(2)
    b = {k: sparse.csr_matrix(det) for k in "tdcme"}
    return b, code, r.count(b, code, old, 3)


def test_rarity_reference():
    b, code, counts = toy()
    train = np.array([True, True, False])
    rows = np.array([2, 5, 8])
    others = r.rarity(b, code, counts, train, rows, "others", ["d"]).ravel()
    own = r.rarity(b, code, counts, train, rows, "own", ["d"]).ravel()
    # one alert of average length: the score is the inverse frequency itself
    np.testing.assert_allclose(others, np.log([3, 3, 5]), atol=1e-8)  # own organisation never counted; two or four incidents in the reference
    np.testing.assert_allclose(own, np.log([5 / 2, 5 / 2, 7]), atol=1e-8)  # detector 4 is in no GUIDE_Train incident, so it stays rarest
    # what the scored organisation holds must not reach the `others` numbers
    i = np.flatnonzero(code == 2)[:2]
    changed = {k: v.tolil() for k, v in b.items()}
    for v in changed.values():
        v[i] = 0
        v[i, 4] = np.log(2)
    changed = {k: v.tocsr() for k, v in changed.items()}
    c2 = r.count(changed, code, np.tile([True, True, False], 3), 3)
    np.testing.assert_array_equal(r.rarity(changed, code, c2, train, rows, "others", ["d"]).ravel(), others)
    assert r.rarity(changed, code, c2, train, rows, "own", ["d"])[2, 0] < own[2]


def test_gap_is_paired():
    key = pd.MultiIndex.from_product([("known", "new"), ("auc", "within"), ITEMS])
    base = pd.Series(np.arange(len(key)) / 100, key)
    runs = [base] + [base + k / 10 for k in range(20)]  # both measures move together: no uncertainty in their difference
    g = gaps(runs)["new"]["title"]
    assert g["lo"] == pytest.approx(g["difference"]) == pytest.approx(.04) and g["hi4"] == pytest.approx(.04)
