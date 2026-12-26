import json
from itertools import permutations

import numpy as np
import pandas as pd
import pytest
from scipy import sparse

from src import feat as f1
from src import feat2 as f
from src import feat2_labs as fl
from src import feat2_values as fv

RNG = np.random.default_rng(0)


def test_past_counts_only_earlier_rows_of_the_same_organisation():
    org, t, v = RNG.integers(0, 4, 300), RNG.integers(100, 160, 300), RNG.integers(0, 5, 300)
    qo, qt, qv = RNG.integers(0, 6, 80), RNG.integers(90, 170, 80), RNG.integers(0, 7, 80)
    total, same, last = f.past(org, t, v, qo, qt, qv)
    for k in range(80):
        a = (org == qo[k]) & (t < qt[k])
        b = a & (v == qv[k])
        assert (total[k], same[k], last[k]) == (a.sum(), b.sum(), t[b].max() if b.any() else -1)


def test_pair_block_only_with_both_columns():
    assert len(f.SUBSETS) == 31 and "dt" in f.blocks("tdc") and "dt" not in f.blocks("tce") and "dt" not in f.blocks("dm")


def test_level_labels_keep_every_organisations_count_and_touch_training_only():
    d = f1.Incidents.__new__(f1.Incidents)
    d.n, d.org, d.y = 500, RNG.integers(0, 9, 500), RNG.random(500) < .3
    train = RNG.random(500) < .5
    y = f.level_labels(d, train, 0)
    assert (y[~train] == d.y[~train]).all() and (y != d.y).any()
    assert (np.bincount(d.org[train], y[train]) == np.bincount(d.org[train], d.y[train])).all()


def data(n=600, k=12):
    v = RNG.integers(-1, k, n)
    return np.arange(n), v, k, RNG.integers(0, 10, n), RNG.random(n) < .4, np.arange(n) % 2 == 0


def test_encoder_parts_reproduce_the_first_study():
    i, v, k, org, y, train = data()
    e = fv.encoder(i, v, k, org, y, train)
    s = f1.encode(i, v, k, len(y), y, train, f1.M)[0]
    assert np.allclose(fv.switched(e, e, (False,) * 3, i, v, k, len(y)), s) and np.allclose(e["level"] + e["extra"], e["value"])


def test_switching_everything_gives_the_other_encoder():
    i, v, k, org, y, train = data()
    a, b = fv.encoder(i, v, k, org, y, train & (org < 5)), fv.encoder(i, v, k, org, y, train & (org >= 5))
    assert np.allclose(fv.switched(a, b, (True,) * 3, i, v, k, len(y)), fv.switched(b, b, (False,) * 3, i, v, k, len(y)))


def test_labels_set_by_organisation_alone_leave_no_grading_part():
    i, v, k, org, _, train = data()
    e = fv.encoder(i, v, k, org, org < 3, train)
    assert np.allclose(e["extra"], 0)


def test_parts_add_up():
    a = {s: RNG.random() for s in fv.STATES}
    r = fv.additive(a)
    assert len(fv.STATES) == 8 and sum(r[s] for s in fv.SWITCH) == pytest.approx(a[fv.STATES[0]] - a[fv.STATES[-1]])
    assert all(r[f"{s}_lo"] <= r[s] <= r[f"{s}_hi"] for s in fv.SWITCH)


def test_shapley_by_orders():
    from src.feat2_report import shapley
    v = pd.Series(RNG.random(31), f.SUBSETS)
    got = shapley(v, "tdcme")
    look = lambda s: v["".join(x for x in "tdcme" if x in s)] if s else .5  # noqa: E731
    for c in "tdcme":
        assert got[c] == pytest.approx(np.mean([look(p[:p.index(c) + 1]) - look(p[:p.index(c)]) for p in permutations("tdcme")]))
    assert got.sum() == pytest.approx(v["tdcme"] - .5)


def test_rank_range():
    from src.feat2_report import rank_range
    lo = pd.DataFrame([[0, .1, .1], [-.3, 0, -.1], [-.3, -.2, 0]], list("abc"), list("abc"))  # lower limits of row minus column
    assert rank_range(lo) == {"a": (1, 1), "b": (2, 3), "c": (2, 3)}


def test_lab_tokens_keep_groups_apart_and_drop_times():
    r = pd.Series(dict(ts=1642213952., rule_level=5, fields=json.dumps({"rule.groups": "web, attack", "data.url": "/wp-login.php", "full_log": "Jan 15 02:32:32 GET /wp-login.php", "data.srcip": "ip-priv-1"})))
    t = fl.tokens(r)
    assert t["rule"] == {"level=5", "groups=web", "groups=attack"} and t["network"] == {"srcip=ip-priv-1"} and "url=wp-login" in t["web"]
    assert not any("02" in w or "32" in w for w in t["raw message"]) and t["time"] == {"hour=2", "weekday=5"}


def test_distinct_inputs_do_not_change_the_fit():
    d = f.Part.__new__(f.Part)
    x = sparse.csr_matrix((RNG.random((400, 6)) < .4).astype(np.float32))
    d.b, d.cache, d.n = {"c": x}, {}, 400
    d.h = {"c": x @ np.random.default_rng(0).random((6, 2))}
    first, code = d.subset("c")
    assert (first[code] != x).nnz == 0 and first.shape[0] < 400


def test_deleted_groups_are_those_of_the_earlier_studies():
    if not (f1.o.WORK / "inc_1h.parquet").exists():
        pytest.skip("needs the local tables")
    d = f1.Incidents("dev")
    real = np.unique(d.key // 10 ** 8)
    jack = (f1.o.unit("orgrisk-jack", real) * f1.GROUPS).astype(int)[d.org]
    left = f1.Incidents("dev", drop=3)
    assert set(d.key[jack != 3]) == set(left.key)


def test_a_value_the_trees_ignore_has_no_direction():
    r = pd.Series(dict(compared_orgs=50, fits=10, lo=-.2, hi=-.1, up=.1, down=.9) | {f"{m}_{k}": v for m in f1.o.MODELS for k, v in (("up", 0.), ("down", 1.))})
    assert fv.direction(r) == "away from TP"
    assert fv.direction(r.where(r.index != "xgb_down", 0.)) == "mixed"  # neither up nor down: effect exactly zero
