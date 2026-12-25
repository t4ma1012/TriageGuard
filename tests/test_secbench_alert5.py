import json

import numpy as np
import pandas as pd
import pytest

from src import secbench_alert5 as a
from src import secbench_followup as f

TEXT = "rule.description: a\ndata.alert.category: b\nrule.groups: c\ndata.proto: http"


def fake(groups, texts, y=True):
    d = pd.DataFrame(dict(alert_id=[f"i{i}" for i in range(len(groups))], group=list(groups), text=texts, y=y))
    for arm, drop in a.ARMS.items():
        d[arm] = ["\n".join(x for x in t.split("\n") if not x.startswith(drop or "\0")) for t in d.text]
    return d


def test_arms_only_delete_their_own_line():
    d = fake("a", [TEXT]).iloc[0]
    lines = TEXT.split("\n")
    assert d.full == TEXT and d.no_attack_type.split("\n") == [lines[0], *lines[2:]]
    assert d.no_kill_chain.split("\n") == [*lines[:2], lines[3]] and d.no_both == f.ablate(TEXT)


def test_overlap_is_checked_in_every_arm():
    x, z = fake("a", [TEXT]), fake("b", [TEXT.replace("category: b", "category: other")])
    assert not x.full.isin(z.full).any() and a.shares_tuple(x, z).all()


def test_alert_risk_counts_duplicates():
    """One repeated Attack tuple is 1/20 of tuples but 10/29 of alerts: closing it breaks the per-alert budget."""
    score = np.r_[np.full(10, 0.), np.arange(1., 20.)]
    y, g = np.ones(29, bool), np.arange(29).astype(str)
    assert f.choose(score, y, g, False) == -np.inf
    assert f.choose(np.unique(score), np.ones(20, bool), g[:20], False) == 0.5


def test_failed_answer_is_reviewed(tmp_path):
    path = tmp_path / "x.jsonl"
    path.write_text("\n".join(json.dumps(dict(alert_id=i, source=src, is_true_positive=False, confidence=.95))
                              for i, src in (("a", "llm"), ("b", "fallback"))))
    assert f.llm_scores(path, ["a", "b"])[0] == pytest.approx([-.95, np.inf])
    with pytest.raises(FileNotFoundError):
        f.llm_scores(path, ["a", "c"])


def test_effects_and_interaction(monkeypatch):
    monkeypatch.setattr(a, "DRAWS", 200)
    y = np.array([True, False, True, False])
    masks = dict(full=[0, 0, 0, 0], no_attack_type=[1, 0, 0, 0], no_kill_chain=[0, 1, 0, 0], no_both=[1, 1, 1, 0])
    closed = {(m, r, k): np.array(v, bool) & (m == "svm") for m in a.MODELS for r in a.RULES for k, v in masks.items()}
    out = a.contrasts(y, closed, np.array(list("wxyz")))
    diff = {e: (out[f"svm_default_{e}"]["coverage"]["diff"], out[f"svm_default_{e}"]["attack_closure_share"]["diff"])
            for e in a.EFFECTS}
    assert diff == dict(remove_attack_type=(.25, .5), remove_kill_chain=(.25, 0.), remove_both=(.75, 1.),
                        interaction=(.25, .5))
    assert out["qwen3_default_interaction"]["vacuous"] and not out["svm_default_interaction"]["vacuous"]
    assert len(out) * len(a.METRICS) == a.FAMILY


def test_leave_one_out_shows_dominant_template():
    cal = pd.DataFrame(dict(group=["big"] * 90 + ["small"] * 10, y=True))
    score = np.r_[np.full(90, 5.), np.full(4, 0.), np.full(6, 9.)]
    out = a.leave_one_out(score, cal, np.array([-1., 1., 6.]), np.array([True, False, True]))
    assert out["without_largest_attack_template"] == dict(closed=0, attacks_closed=0)
    assert out["changed_test_closures"] == 2  # dropping "small" leaves one tied block: also always review
