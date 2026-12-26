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
