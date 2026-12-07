import pandas as pd
import pytest

from src.eval import hybrid, ranking, shift_sim

COST = {"cost_review_usd": 5, "cost_fn_usd": 500, "cost_fn_high_critical_usd": 5000, "analyst_minutes_per_alert": 5}


def frame():
    # 6 alert: 2 TP (1 critical, 1 medium), 4 FP; dự đoán LLM
    return pd.DataFrame({
        "alert_id": list("abcdef"),
        "y_tp": [True, True, False, False, False, False],
        "y_prio": ["critical", "medium", "low", "low", "low", "low"],
        "pred_tp": [True, False, False, False, False, True],
        "pred_prio": ["critical", "low", "low", "low", "medium", "high"],
        "conf": [0.9, 0.95, 0.99, 0.6, 0.97, 0.7],
        "weight": [1, 1, 10, 10, 10, 10],
        "ts": [5, 1, 2, 3, 4, 0],
        "rule_level": [5, 3, 15, 3, 3, 12],
        "needs_review": [False, False, False, False, True, False],
    })


def test_auto_close_rules():
    m = shift_sim.auto_close_mask(frame(), tau=0.9)
    # b: FP dự đoán, conf .95, low -> đóng (đóng nhầm TP medium); c: đóng; d: conf thấp; e: cờ duyệt; f: dự đoán TP
    assert list(m) == [False, True, True, False, False, False]


def test_shift_metrics_weighted_and_costs():
    r = shift_sim.shift_metrics(frame(), tau=0.9, cost=COST)
    assert r["workload_reduction"] == pytest.approx(11 / 42)
    assert r["tp_closed_w"] == pytest.approx(1) and r["fp_closed_w"] == pytest.approx(10)
    assert (r["miss_hc_k"], r["miss_hc_n"]) == (0, 1)
    assert (r["miss_tp_k"], r["miss_tp_n"]) == (1, 2)
    # chi phí: xem 31 alert (trọng số) * 5 + đóng nhầm 1 TP medium * 500
    assert r["cost_total"] == pytest.approx(31 * 5 + 500)
    assert r["cost_no_auto"] == pytest.approx(42 * 5)
    assert r["miss_hc_wilson_hi"] > 0


def test_sweep_and_choose_tau():
    df = frame()
    sw = shift_sim.sweep(df, [0.5, 0.9, 0.99, 1.01], COST)
    assert list(sw.tau) == [0.5, 0.9, 0.99, 1.01]
    assert sw.workload_reduction.iloc[-1] == 0
    t = shift_sim.choose_tau(df, [0.5, 0.9, 0.99, 1.01], max_tp_miss=0.0)
    assert t == 0.99  # τ nhỏ nhất không đóng nhầm TP nào (b bị đóng khi τ ≤ 0.95)


def test_ranking_orders_and_metrics():
    df = frame()
    o_llm = ranking.order(df, "llm")
    assert o_llm[0] == "a"  # critical dự đoán TP đứng đầu
    assert ranking.order(df, "fifo")[:2] == ["f", "b"]  # theo ts
    assert ranking.order(df, "rule")[0] == "c"  # rule_level 15
    rel = df.set_index("alert_id").y_prio.isin(["high", "critical"]) & df.set_index("alert_id").y_tp
    assert ranking.recall_at_k(o_llm, df, k=1) == 1.0
    assert ranking.recall_at_k(ranking.order(df, "rule"), df, k=20) == 0.0  # a ở sau 'c'(10) và 'f'(10)
    t = ranking.time_to_first_critical(ranking.order(df, "rule"), df, minutes_per_alert=5)
    assert t == pytest.approx((10 + 10) * 5)  # trước 'a' có c và f (mỗi cái trọng số 10)
    assert 0 < ranking.ndcg(o_llm, df) <= 1 and ranking.ndcg(o_llm, df) >= ranking.ndcg(ranking.order(df, "rule"), df)
    assert rel.sum() == 1


def test_hybrid_routing_extremes_and_pareto(tmp_path):
    df = frame()
    base = df.assign(pred_tp=[False] * 6, pred_prio=["low"] * 6, conf=[0.8] * 6, cpu_s=0.001)
    llm = df.assign(cpu_s=2.0, usd=0.0001)
    allb = hybrid.route(base, llm, tau_r=0.0)
    assert not allb.used_llm.any() and not allb.pred_tp.any()
    alll = hybrid.route(base, llm, tau_r=1.01)
    assert alll.used_llm.all() and list(alll.pred_tp) == list(df.pred_tp)
    assert alll.cpu_s.sum() == pytest.approx(6 * 2.001)
    rows = hybrid.pareto(base, llm, [0.0, 0.85, 1.01])
    assert list(rows.frac_llm) == [0.0, 1.0, 1.0] and {"macro_f1", "hc_recall", "cpu_s_per_alert", "usd_per_alert"} <= set(rows)
    hybrid.plot_pareto(rows, tmp_path / "p.png")
    assert (tmp_path / "p.png").stat().st_size > 0
