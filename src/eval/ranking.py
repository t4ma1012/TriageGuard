"""Xếp hạng hàng đợi alert và đánh giá theo vị trí có trọng số (UC3)."""
import numpy as np
import pandas as pd

from src.eval.metrics import PRIO_RANK

GAIN = {"critical": 3.0, "high": 2.0, "medium": 1.0, "low": 0.0}


def order(df: pd.DataFrame, method: str) -> list:
    """Trả về danh sách alert_id theo phương pháp 'llm', 'fifo', hoặc 'rule' với sort ổn định."""
    if len(df) == 0:
        return []
    alert_ids = df["alert_id"].tolist()
    ts = df["ts"].tolist()
    idx = list(range(len(df)))

    if method == "fifo":
        idx.sort(key=lambda i: ts[i])
    elif method == "llm":
        pred_tp = df["pred_tp"].astype(bool).tolist()
        conf = df["conf"].astype(float).tolist()
        pred_prio = df["pred_prio"].tolist()
        scores = [
            PRIO_RANK[p] + (c if tp else 1.0 - c)
            for p, tp, c in zip(pred_prio, pred_tp, conf)
        ]
        idx.sort(key=lambda i: ts[i])
        idx.sort(key=lambda i: scores[i], reverse=True)
    elif method == "rule":
        rule_level = df["rule_level"].tolist()
        idx.sort(key=lambda i: ts[i])
        idx.sort(key=lambda i: rule_level[i], reverse=True)
    else:
        raise ValueError(f"Unknown ranking method: {method!r}")

    return [alert_ids[i] for i in idx]


def _ordered_frame(order_ids: list, df: pd.DataFrame) -> pd.DataFrame:
    return df.set_index("alert_id").loc[order_ids]


def recall_at_k(order: list, df: pd.DataFrame, k: float) -> float:
    """Tỉ lệ TP-HC có vị trí kết thúc có trọng số <= k (không có TP-HC -> nan)."""
    ordered = _ordered_frame(order, df)
    hc = (ordered["y_tp"].astype(bool) & ordered["y_prio"].isin(["high", "critical"])).to_numpy(dtype=bool)
    if not hc.any():
        return float("nan")
    end_pos = np.cumsum(ordered["weight"].to_numpy(dtype=float))
    return float((hc & (end_pos <= k)).sum() / hc.sum())


def _dcg(gains: np.ndarray, weights: np.ndarray) -> float:
    if len(gains) == 0:
        return 0.0
    # Integral discount over each alert's weighted span, including fractional weights.
    from scipy.special import expi
    ends = np.cumsum(weights)
    starts = ends - weights
    discount = np.log(2.0) * (expi(np.log(2.0 + ends)) - expi(np.log(2.0 + starts)))
    return float(np.dot(gains, discount))


def ndcg(order: list, df: pd.DataFrame) -> float:
    """NDCG tích phân discount trên khoảng vị trí của mỗi alert (gain: 3/2/1)."""
    ordered = _ordered_frame(order, df)
    if len(ordered) == 0:
        return 0.0
    y_tp = ordered["y_tp"].to_numpy(dtype=bool)
    prio_gain = ordered["y_prio"].map(GAIN).fillna(0.0).to_numpy(dtype=float)
    gains = np.where(y_tp, prio_gain, 0.0)
    weights = ordered["weight"].to_numpy(dtype=float)

    ideal_idx = sorted(range(len(gains)), key=lambda i: (-gains[i], weights[i]))
    idcg = _dcg(gains[ideal_idx], weights[ideal_idx])
    if idcg == 0.0:
        return 0.0
    return _dcg(gains, weights) / idcg


def time_to_first_critical(order: list, df: pd.DataFrame, minutes_per_alert: float) -> float:
    """Tổng weight của các alert đứng trước TP-critical đầu tiên nhân minutes_per_alert (không có -> nan)."""
    ordered = _ordered_frame(order, df)
    crit = (ordered["y_tp"].astype(bool) & (ordered["y_prio"] == "critical")).to_numpy(dtype=bool)
    if not crit.any():
        return float("nan")
    first_idx = int(np.argmax(crit))
    weights = ordered["weight"].to_numpy(dtype=float)
    return float(weights[:first_idx].sum() * minutes_per_alert)
