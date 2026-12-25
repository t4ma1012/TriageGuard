import numpy as np

from src import secbench as s
from src import secbench_gemma as m
from src.llm import guide


def test_only_model_and_think_differ_from_qwen():
    assert m.OPTIONS == {k: v for k, v in s.OPTIONS.items() if k != "think"} and guide.MODEL == s.MODEL != m.MODEL
    assert m.key("x") != m.a.key("x")


def test_paired_difference_and_direction():
    y = np.array([1., 1., 0., 0.])
    gemma, qwen = np.array([1, 1, 1, 0]), np.array([0, 1, 0, 0])
    w = np.random.default_rng(0).multinomial(4, np.full(4, .25), size=500)
    out = m.paired(gemma - qwen, y, np.arange(4), w, .05)
    assert out["diff"] == .5 and out["alerts"] == 1 and out["ci95"] == [0., 1.]


def test_verdict_needs_both_adjusted_intervals():
    pos, neg, null = (dict(diff=d, ci_family=c) for d, c in ((.2, [.1, .3]), (-.2, [-.3, -.1]), (.2, [-.1, .5])))
    assert [m.verdict(pos, pos), m.verdict(pos, neg), m.verdict(null, pos), m.verdict(pos, null), m.verdict(null, null)] == [
        "replicated", "opposite", "only in qwen3", "only in gemma3", "inconclusive in both"]
