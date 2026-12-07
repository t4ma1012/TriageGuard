"""Mô phỏng ca trực & ngưỡng tự đóng alert (UC2)."""
import numpy as np
import pandas as pd

from src.eval.metrics import wilson

HC_PRIOS = {"high", "critical"}


def auto_close_mask(df: pd.DataFrame, tau: float) -> pd.Series:
    """Trả về mask boolean các alert đủ điều kiện tự đóng ở ngưỡng tin cậy tau."""
    needs_review = (
        df["needs_review"].fillna(False).astype(bool)
        if "needs_review" in df.columns
        else pd.Series(False, index=df.index)
    )
    return (
        (~df["pred_tp"].astype(bool))
        & (df["conf"].astype(float) >= tau)
        & (~df["pred_prio"].isin(HC_PRIOS))
        & (~needs_review)
    )


def _closure_stats(df: pd.DataFrame, tau: float) -> dict:
    closed = auto_close_mask(df, tau).to_numpy(dtype=bool)
    open_m = ~closed
    y_tp = df["y_tp"].to_numpy(dtype=bool)
    hc = y_tp & df["y_prio"].isin(HC_PRIOS).to_numpy(dtype=bool)
    w = df["weight"].to_numpy(dtype=float)
    w_total = float(w.sum())

    return {
        "closed": closed,
        "open_m": open_m,
        "y_tp": y_tp,
        "hc": hc,
        "w": w,
        "w_total": w_total,
        "workload_reduction": float(w[closed].sum() / w_total) if w_total > 0 else float("nan"),
        "miss_hc_k": int((closed & hc).sum()),
        "miss_hc_n": int(hc.sum()),
        "miss_tp_k": int((closed & y_tp).sum()),
        "miss_tp_n": int(y_tp.sum()),
        "miss_tp_rate": float(w[closed & y_tp].sum() / w[y_tp].sum()) if w[y_tp].sum() else 0.0,
    }


def shift_metrics(df: pd.DataFrame, tau: float, cost: dict) -> dict:
    """Tính các chỉ số vận hành ca trực (có trọng số), tỉ lệ bỏ sót (đếm + Wilson) và chi phí."""
    s = _closure_stats(df, tau)
    closed, open_m, y_tp, hc, w, w_total = (
        s["closed"], s["open_m"], s["y_tp"], s["hc"], s["w"], s["w_total"]
    )
    _, hc_lo, hc_hi = wilson(s["miss_hc_k"], s["miss_hc_n"])
    _, tp_lo, tp_hi = wilson(s["miss_tp_k"], s["miss_tp_n"])

    fp = ~y_tp
    fp_w = float(w[fp].sum())
    fpr_queue = float(w[open_m & fp].sum() / fp_w) if fp_w > 0 else float("nan")

    w_open = float(w[open_m].sum())
    w_tp_non_hc_closed = float(w[closed & y_tp & (~hc)].sum())
    w_hc_closed = float(w[closed & hc].sum())

    cost_total = (
        w_open * cost["cost_review_usd"]
        + w_tp_non_hc_closed * cost["cost_fn_usd"]
        + w_hc_closed * cost["cost_fn_high_critical_usd"]
    )
    cost_no_auto = w_total * cost["cost_review_usd"]
    cost_per_alert = float(cost_total / w_total) if w_total > 0 else float("nan")
    analyst_hours = float(w_open * cost["analyst_minutes_per_alert"] / 60.0)

    return {
        "tau": float(tau),
        "workload_reduction": s["workload_reduction"],
        "tp_closed_w": float(w[closed & y_tp].sum()),
        "fp_closed_w": float(w[closed & fp].sum()),
        "miss_hc_k": s["miss_hc_k"],
        "miss_hc_n": s["miss_hc_n"],
        "miss_hc_wilson_lo": float(hc_lo),
        "miss_hc_wilson_hi": float(hc_hi),
        "miss_tp_k": s["miss_tp_k"],
        "miss_tp_n": s["miss_tp_n"],
        "miss_tp_rate": s["miss_tp_rate"],
        "miss_tp_wilson_lo": float(tp_lo),
        "miss_tp_wilson_hi": float(tp_hi),
        "fpr_queue": fpr_queue,
        "cost_total": float(cost_total),
        "cost_no_auto": float(cost_no_auto),
        "cost_per_alert": cost_per_alert,
        "analyst_hours": analyst_hours,
    }


def sweep(df: pd.DataFrame, taus, cost: dict) -> pd.DataFrame:
    """Quét shift_metrics theo từng ngưỡng tau, giữ nguyên thứ tự taus."""
    return pd.DataFrame([shift_metrics(df, tau, cost) for tau in taus])


def choose_tau(df_val: pd.DataFrame, taus, max_tp_miss: float = 0.05):
    """Chọn tau cho workload_reduction lớn nhất (hoà lấy tau nhỏ hơn) khi miss_hc_k==0 và TP miss <= max_tp_miss."""
    best = None
    for tau in taus:
        s = _closure_stats(df_val, tau)
        if s["miss_hc_k"] != 0:
            continue
        tp_miss_rate = s["miss_tp_rate"]
        if tp_miss_rate <= max_tp_miss:
            wr = s["workload_reduction"]
            if np.isnan(wr):
                continue
            cand = (-wr, float(tau))
            if best is None or cand < best[0]:
                best = (cand, tau)
    return None if best is None else best[1]


def sensitivity(df: pd.DataFrame, tau: float, cost: dict, grid: dict) -> pd.DataFrame:
    """Phân tích độ nhạy: thay từng tham số trong grid (giữ các tham số khác) và ghi cost_total, cost_no_auto."""
    rows = []
    for param, values in grid.items():
        for val in values:
            cfg = {**cost, param: val}
            metrics = shift_metrics(df, tau, cfg)
            rows.append({"param": param, "value": val, **metrics})
    return pd.DataFrame(rows)
