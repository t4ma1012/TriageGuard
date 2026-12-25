import numpy as np
import pandas as pd
import pytest
from scipy import sparse

from src import linked as k
from src import linked_data as d
from src import linked_report as r
from src import orgrisk as o


@pytest.fixture
def items(tmp_path, monkeypatch):
    rng = np.random.default_rng(0)
    n = 1200
    org = rng.integers(0, 60, n)
    t = pd.DataFrame(dict(org=[f"o{i}" for i in org], group=org * 100 + rng.integers(0, 6, n), key=rng.permutation(10 ** 6)[:n], y=rng.random(n) < .5, text=np.arange(n)))
    t.to_parquet(tmp_path / "items_toy.parquet")
    sparse.save_npz(tmp_path / "X_toy.npz", sparse.csr_matrix(rng.integers(0, 2, (n, 5)).astype("float32")))
    monkeypatch.setattr(k, "WORK", tmp_path)
    return k.Items("toy")


def test_arms_keep_what_they_promise(items):
    for r in range(5):
        v = {a: k.halves(key, 0, r) for a, key in k.arms(items).items()}
        both = lambda a, code: np.intersect1d(code[v[a]], code[~v[a]]).size  # noqa: E731
        assert not both("same_group", items.group) and not both("new_org", items.org)
        assert both("same_split", items.group) and both("same_group", items.org)


def test_scrambles_keep_organisation_and_group_sizes(items):
    true, *other = k.scrambles(items, 3)
    org = items.org[items.y]
    for s in other:
        assert (s != true).any()
        for i in np.unique(org):
            assert (np.sort(s[org == i]) == np.sort(true[org == i])).all()


def test_fast_path_equals_engine(items):
    rng = np.random.default_rng(1)
    lim = k.limits(int(items.y.sum()))
    lev = rng.integers(0, 101, len(items.y))
    for r in range(20):
        for key in k.arms(items).values():
            cal = k.halves(key, 0, r)
            cm, cn, _, _ = o.counts(items, lev, 100, cal)
            q = o.calibrate(cm, cn, .05, 30)["rcps_inc"]
            want = o.risks(*o.counts(items, lev, 100, ~cal), q, 30, .05)["inc"] > .05 + o.EPS
            assert k.exceeds(lev[items.y], cal[items.y], ~cal[items.y], 100, lim) == want


def test_deleting_organisations_leaves_other_draws_unchanged(items):
    small = k.Items("toy", drop=3)
    assert 0 < len(small.key) < len(items.key)
    at = {key: i for i, key in enumerate(items.key)}
    idx = [at[key] for key in small.key]
    assert (k.fit_mask(items, 1)[idx] == k.fit_mask(small, 1)).all()
    for a, b in zip(k.arms(items).values(), k.arms(small).values(), strict=True):
        assert (k.halves(a, 1, 0)[idx] == k.halves(b, 1, 0)).all()


def test_links_never_cross_organisations_and_none_links_nothing():
    g = d.linked(5, ["a", "a", "b", "a", "a"], ["f", "f", "f", None, None], [1, 2, 1, 2, None])
    assert g[0] == g[1] == g[3] and len({g[0], g[2], g[4]}) == 3


def test_features_hide_strings_but_keep_their_shape():
    f = d.line_features('api_key = "Zx81Zx81Zx81Zx81qw"', "data/r/test/f.py")
    assert "k=key" in f and "s=test" in f and "x=.py" in f and not any("Zx81" in t or "zx81" in t for t in f)
    assert d.report_features("a ██ [REDACTED]", "Stored XSS") == ["w=stored", "w=xss"]


def test_verdicts():
    got = [r.verdict(*x, .1) for x in ((.01, .3), (.01, .05), (-.3, -.01), (-.1, .09), (-.1, .11))]
    assert got == ["replicated", "increase, smaller than half of GUIDE's", "reversed", "not replicated", "inconclusive"]
