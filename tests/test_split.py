import numpy as np
import pandas as pd

from src.data import split


def fake_ait(n=400, seed=0):
    rng = np.random.default_rng(seed)
    sc = rng.choice(["a", "b", "c", "d"], n)
    tp = rng.random(n) < 0.2
    return pd.DataFrame({"alert_id": [f"x{i}" for i in range(n)], "scenario": sc,
                         "ts": rng.random(n) + pd.Series(sc).map({"a": 0, "b": 10, "c": 20, "d": 30}).values,
                         "label_tp": tp, "rule_id": rng.choice(list("pqrstu"), n),
                         "triage_priority": np.where(tp, rng.choice(["medium", "critical"], n), "low")})


CFG = {"main": {"train": ["a", "b"], "val": ["c"], "test": ["d"]}, "ruleout_frac": 0.5}


def test_leave_scenario_out_no_overlap():
    df = fake_ait()
    sp, held = split.ait_splits(df, CFG, 0)
    sets = {s: set(df.scenario[sp.main == s]) for s in ("train", "val", "test")}
    assert sets["train"] & sets["test"] == set() and sets["val"] & sets["test"] == set()
    # ruleout: rule giữ lại không xuất hiện trong train
    assert not set(df.rule_id[sp.ruleout == "train"]) & set(held)
    assert set(df.rule_id[sp.ruleout == "test"]) <= set(held)


def test_llm_sample_weights_recover_population():
    df = fake_ait()
    sp, _ = split.ait_splits(df, CFG, 0)
    ls = split.llm_sample(df, sp, {"test": 20}, 0)
    test = df[sp.main == "test"]
    assert abs(ls[ls.set == "test"].weight.sum() - len(test)) < 1e-6
    assert (ls[ls.stratum != "FP"].weight == 1).all()
    assert ls.alert_id.is_unique


def test_rieger_group_folds_disjoint_rules():
    rng = np.random.default_rng(1)
    df = pd.DataFrame({"alert_id": [f"r{i}" for i in range(60)], "label_tp": rng.random(60) < 0.5,
                       "rule_desc": rng.choice([f"rule{i}" for i in range(15)], 60)})
    f = split.rieger_folds(df, 0, k=5, repeats=1)
    g = f[f.protocol == "group"].merge(df, on="alert_id")
    per_rule = g.groupby("rule_desc").fold.nunique()
    assert (per_rule == 1).all()
    assert len(f[f.protocol == "random"]) == 60
