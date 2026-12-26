import numpy as np

from scripts.feat2_added import four


def test_four_averages_by_hand():
    rng = np.random.default_rng(1)
    org = np.repeat([0, 1, 2], [40, 25, 12])
    y = rng.random(77) < .5
    y[org == 2] = np.arange(12) < 2  # two TPs: not eligible
    s = np.round(rng.random(77) + .3 * y + org, 1)
    r = four(s, y, org)
    win = lambda a, b: ((a[:, None] > b) + .5 * (a[:, None] == b))  # noqa: E731
    each = [win(s[y & (org == g)], s[~y & (org == g)]) for g in (0, 1)]
    k = org < 2
    assert np.isclose(r["pooled"], win(s[y], s[~y]).mean())
    assert np.isclose(r["eligible"], win(s[y & k], s[~y & k]).mean())
    assert np.isclose(r["pairs"], sum(e.sum() for e in each) / sum(e.size for e in each))
    assert np.isclose(r["within"], np.mean([e.mean() for e in each]))


def test_top_shares_places_inside_a_tie():
    from src.feat4 import measures, top
    rank = np.array([1, 99, 2, 99])
    assert top(np.array([3., 2., 1., 0.]), rank, 2) == 1  # one of the experts' first two
    assert top(np.zeros(4), rank, 2) == 1  # random order: 2 good of 4, two places
    assert np.isclose(top(np.array([1., 1., 1., 0.]), rank, 2), 4 / 3)
    r = np.r_[np.arange(1, 21), np.full(180, 99)]
    m = measures(np.zeros(200), r)
    assert np.isclose(m["p10"], 10 / 200) and np.isclose(m["tenth"], 20 / 200)
    assert measures(-r.astype(float), r) == dict(p5=1., p10=1., p20=1., tenth=1.)


def test_confirm_ranks_are_closed_without_a_committed_protocol(monkeypatch, tmp_path):
    import pytest

    from src import feat4
    monkeypatch.setattr(feat4, "LOCK", tmp_path / "none.json")
    with pytest.raises(PermissionError):
        feat4.load_ranks("confirm")
