import numpy as np
import pandas as pd

from src import secbench_followup as f


def test_ablate_removes_only_the_two_fields():
    text = "rule.description: a\ndata.alert.category: b\nrule.groups: c\ndata.proto: http"
    assert f.ablate(text) == "rule.description: a\ndata.proto: http"


def test_threshold_respects_budget_and_certification_can_fail():
    score = np.arange(40.0)
    y = np.arange(40) % 2 == 0
    g = np.arange(40).astype(str)
    t = f.choose(score, y, g, certified=False)
    assert (score < t)[y].mean() <= f.BUDGET < (score < t + 2)[y].mean()
    assert f.choose(score, y, g, certified=True) == -np.inf  # 20 templates cannot certify 5%


def test_support_split_never_shares_a_tuple():
    df = pd.DataFrame(dict(alert_id=[str(i) for i in range(8)], group=list("aaaabbbc"),
                           text=list("pqrsttuv"), y=True, dev=False))
    pool, ev = f.support_split(df)
    assert not set(pool.text) & set(ev.text)
    assert set(pool.group) == {"a", "b"} == set(ev.group)


def test_paired_differences():
    y = np.array([True, False, True, False])
    a, b = np.zeros(4, bool), np.array([True, True, False, False])
    out = f.paired(y, a, b, np.array(list("wxyz")))
    assert out["coverage"]["diff"] == 0.5 and out["attack_closure_share"]["diff"] == 0.5


def test_by_template_weights_templates_equally():
    y = np.array([True, True, True, False])
    unseen, seen = np.array([True, True, True, False]), np.array([False, False, False, False])
    out = f.by_template(y, unseen, seen, np.array(list("aaab")), {"a": 5, "b": 1})
    assert out["all"]["better"] == 1 and out["all"]["worse"] == 0 and out["all"]["same"] == 1
    assert out["all"]["accuracy"]["mean_diff"] == 0.5
    assert out["support_ge_5"]["attack_closure_share"]["mean_diff"] == -1
