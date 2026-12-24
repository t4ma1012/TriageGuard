import numpy as np
import pandas as pd
import pytest

from src import guide_raid as r


def data(prefix, orgs=80, svm=-1.0):
    y = np.arange(orgs * 2) % 2  # one TP and one non-TP per organisation
    return pd.DataFrame(dict(org=[f"{prefix}{i // 2}" for i in range(orgs * 2)], incident=np.arange(orgs * 2).astype(str),
                             label_tp=y, weight=1.0, svm_score=np.where(y == 1, 1.0, svm), llm_is_tp=y,
                             llm_confidence=.9))


def test_bounds_and_sample_sizes():
    assert r.upper(0, 72, .05) == pytest.approx(1 - .05 ** (1 / 72))
    assert r.upper(0, 0, .05) == 1
    assert [r.sample_size(t, .05) for t in (.01, .05)] == [299, 59]
    assert r.sample_size(.05, .05, .025) > 59


def test_threshold_closes_nothing_when_underpowered():
    df = data("a", orgs=10)
    assert r.pick_threshold(df, r.closability(df)["svm"], .01, .05) is None


def test_missing_prediction_is_never_closed():
    df = data("a", orgs=2).assign(llm_confidence=np.nan)
    assert not (r.closability(df)["agreement"] > -np.inf).any()


def test_infinite_score_rejected_and_never_closed(tmp_path):
    df = data("a", orgs=2, svm=-np.inf)
    assert not (r.closability(df)["svm"] > -np.inf).any()
    df.to_csv(tmp_path / "x.csv", index=False)
    with pytest.raises(ValueError):
        r.read(tmp_path / "x.csv")


def test_calibrate_then_evaluate_once(tmp_path):
    cal, test, frozen, out = (tmp_path / n for n in ("c.csv", "t.csv", "f.json", "o.json"))
    data("a").to_csv(cal, index=False)
    data("b").to_csv(test, index=False)
    r.calibrate(cal, frozen)
    with pytest.raises(SystemExit, match="overlap"):
        r.evaluate(cal, frozen, out)
    r.evaluate(test, frozen, out)
    res = r.json.loads(out.read_text())["by_target"]["0.05"]["svm"]
    assert res["risk_target_met"] and res["claimed_coverage"] == .5 and res["coverage_weighted"] == .5 and res["tp_closed"] == 0
    with pytest.raises(SystemExit, match="once"):
        r.evaluate(test, frozen, out)
