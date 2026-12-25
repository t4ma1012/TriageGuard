import numpy as np

from src import orgrisk as o


def sample(rng, j, sizes, spread):
    """organisation-specific miss curves: sd `spread` on the logit, 40 levels"""
    n = rng.choice(sizes, j)
    base = np.linspace(-6, 1, 40)
    p = 1 / (1 + np.exp(-(base + spread * rng.standard_normal((j, 1)))))
    u = [np.sort(rng.random(k)) for k in n]
    return np.stack([np.searchsorted(a, q) for a, q in zip(u, p, strict=True)]), n


def frequency(sizes, spread, method, metric, reps=300, alpha=.1):
    rng = np.random.default_rng(1)
    big_m, big_n = sample(rng, 40_000, sizes, spread)
    truth = dict(inc=big_m.sum(0) / big_n.sum(), org=(big_m / big_n[:, None]).mean(0),
                 cap=(np.minimum(big_n, 5)[:, None] * big_m / big_n[:, None]).sum(0) / np.minimum(big_n, 5).sum())[metric]
    ks = [o.calibrate(*sample(rng, 150, sizes, spread), alpha, 5, rng=rng)[method] for _ in range(reps)]
    r = np.array([truth[k] if k >= 0 else 0. for k in ks])
    return (r > alpha).mean(), r.mean()


def test_incident_rcps_holds_without_and_fails_with_clustering():
    assert frequency([1, 5, 50], 0., "rcps_inc", "inc")[0] <= .15
    assert frequency([1, 5, 200], 2., "rcps_inc", "inc")[0] > .25


def test_org_level_guarantees_hold_under_clustering():
    for m in ("rcps_org_hb", "rcps_org_wsr"):
        assert frequency([1, 5, 200], 2., m, "org")[0] <= .15
    assert frequency([1, 5, 200], 2., "rcps_cap_wsr", "cap")[0] <= .15
    assert frequency([1, 5, 200], 2., "crc_org", "org")[1] <= .105
    assert frequency([1, 5, 200], 2., "crc_cap", "cap")[1] <= .105


def test_ties_close_together_and_cumulate():
    got = o.cum(np.array([0, 0, 1, 1]), np.array([0, 2, 1, 3]), 2, 3)
    assert got.tolist() == [[1, 1, 2], [0, 1, 1]]  # level 3 = above the grid, never closed


def test_last_stops_at_first_failure():
    assert o.last(np.array([1, 1, 0, 1], bool)) == 1 and o.last(np.array([0, 1], bool)) == -1 and o.last(np.ones(3, bool)) == 2


def test_no_tp_or_too_few_closes_nothing():
    assert set(o.calibrate(np.zeros((2, 4)), np.zeros(2, int), .05, 5).values()) == {-1}
    k = o.calibrate(np.zeros((5, 4)), np.ones(5, int), .05, 5)
    assert k["crc_org"] == k["crc_inc"] == k["rcps_inc"] == k["rcps_org_wsr"] == -1 and k["point_inc"] == 3


def test_unit_is_stable_when_ids_removed():
    assert (o.unit("s", range(9))[1:] == o.unit("s", range(1, 9))).all()


def test_row_hash_is_uniform_and_ignores_other_rows():
    k = np.arange(100_000)
    u = o.unit_rows("a", k)
    assert abs(u.mean() - .5) < .01 and (o.unit_rows("a", k[7:]) == u[7:]).all() and abs(np.corrcoef(u, o.unit_rows("b", k))[0, 1]) < .02


def test_shadow_uses_only_labels_older_than_the_delay():
    class D:
        n_org = 1
        org = np.zeros(60, int)
        y = np.ones(60, bool)
        t0 = o.START + np.r_[np.arange(30) * 3600, np.full(30, 5 * o.DAY)]  # 30 TPs in 30 h, 30 on day 5
    lev = np.r_[np.full(30, 3), np.zeros(30, int)]
    k, after, able = o.shadow(D, lev, 4, np.ones(60, bool), 0, .05, 3, "replace")
    assert able[0] and k[0] == 2 and after.sum() == 30  # the late, easily missed TPs did not inform the level
    assert not o.shadow(D, lev, 4, np.ones(60, bool), 0, .05, 1, "replace")[2][0]


def test_closing_bound_is_what_contamination_forces():
    """A rule that closes more often than the bound must exceed its budget under the proof's contaminated population."""
    j, big, alpha, delta = 50, 100, .05, .1
    n = np.r_[np.full(99, 2), big]  # population P: mean 2.98 TPs, nothing missed at the only level
    bound = o.closing_bound(j, n.mean(), big, alpha, delta)
    eps = 1.0001 * alpha * n.mean() / (alpha * n.mean() + (1 - alpha) * big)
    risk = eps * big / ((1 - eps) * n.mean() + eps * big)
    assert risk > alpha and bound < .2
    rng, hits = np.random.default_rng(0), 0
    for _ in range(4000):
        bad = rng.random(j) < eps
        size = np.where(bad, big, rng.choice(n, j))
        hits += o.calibrate((bad * size)[:, None], size, alpha, 5, delta)["rcps_inc"] == 0
    assert hits / 4000 > delta  # closes far more often than the bound allows, so it exceeds alpha more often than delta
    assert o.closing_bound(15_000, 1, 1, alpha, delta) == 1
