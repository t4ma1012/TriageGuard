"""Định tuyến lai baseline -> LLM và đường cong Pareto chi phí/chất lượng (UC5)."""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src.eval.metrics import macro_f1, recall_counts


def route(base: pd.DataFrame, llm: pd.DataFrame, tau_r: float) -> pd.DataFrame:
    """Định tuyến alert có base.conf < tau_r sang LLM, giữ thứ tự và nhãn gốc từ base."""
    base_r = base.reset_index(drop=True)
    llm_r = llm.set_index("alert_id").loc[base_r["alert_id"]].reset_index(drop=True)

    used_llm = base_r["conf"].to_numpy(dtype=float) < tau_r
    base_tp = base_r["pred_tp"].to_numpy(dtype=bool)
    llm_tp = llm_r["pred_tp"].to_numpy(dtype=bool)
    base_conf = base_r["conf"].to_numpy(dtype=float)
    llm_conf = llm_r["conf"].to_numpy(dtype=float)
    base_cpu = base_r["cpu_s"].to_numpy(dtype=float)
    llm_cpu = llm_r["cpu_s"].to_numpy(dtype=float)
    llm_usd = llm_r["usd"].to_numpy(dtype=float) if "usd" in llm_r.columns else np.zeros(len(base_r), dtype=float)

    out = pd.DataFrame({
        "alert_id": base_r["alert_id"],
        "y_tp": base_r["y_tp"].astype(bool),
        "y_prio": base_r["y_prio"],
        "pred_tp": np.where(used_llm, llm_tp, base_tp),
        "pred_prio": np.where(used_llm, llm_r["pred_prio"], base_r["pred_prio"]),
        "conf": np.where(used_llm, llm_conf, base_conf),
        "weight": base_r["weight"],
        "ts": base_r["ts"],
        "rule_level": base_r["rule_level"],
        "used_llm": used_llm,
        "cpu_s": base_cpu + np.where(used_llm, llm_cpu, 0.0),
        "usd": np.where(used_llm, llm_usd, 0.0),
    })
    if "needs_review" in base_r.columns or "needs_review" in llm_r.columns:
        b_nr = (
            base_r["needs_review"].fillna(False).to_numpy(dtype=bool)
            if "needs_review" in base_r.columns
            else np.zeros(len(base_r), dtype=bool)
        )
        l_nr = llm_r["needs_review"].fillna(False).to_numpy(dtype=bool) if "needs_review" in llm_r.columns else b_nr
        out["needs_review"] = np.where(used_llm, l_nr, b_nr)
    return out


def pareto(base: pd.DataFrame, llm: pd.DataFrame, taus) -> pd.DataFrame:
    """Tính các điểm Pareto theo dãy ngưỡng định tuyến taus."""
    rows = []
    for tau_r in taus:
        routed = route(base, llm, tau_r)
        w = routed["weight"].to_numpy(dtype=float)
        w_sum = float(w.sum())
        y_tp = routed["y_tp"].to_numpy(dtype=bool)
        pred_tp = routed["pred_tp"].to_numpy(dtype=bool)
        hc_mask = routed["y_prio"].isin(["high", "critical"]).to_numpy(dtype=bool)
        hc_k, hc_n = recall_counts(y_tp, pred_tp, mask=hc_mask)
        rows.append({
            "tau_r": float(tau_r),
            "frac_llm": float((w * routed["used_llm"].to_numpy(dtype=bool)).sum() / w_sum) if w_sum > 0 else float("nan"),
            "macro_f1": float(macro_f1(y_tp, pred_tp, w=w, labels=[False, True])),
            "hc_recall": float(hc_k / hc_n) if hc_n > 0 else float("nan"),
            "cpu_s_per_alert": float((w * routed["cpu_s"].to_numpy(dtype=float)).sum() / w_sum) if w_sum > 0 else float("nan"),
            "usd_per_alert": float((w * routed["usd"].to_numpy(dtype=float)).sum() / w_sum) if w_sum > 0 else float("nan"),
        })
    return pd.DataFrame(rows)


def plot_pareto(rows: pd.DataFrame, path) -> None:
    """Vẽ biểu đồ Pareto (x=cpu_s_per_alert, y=macro_f1, nhãn tau_r), lưu PNG và đóng figure."""
    fig, ax = plt.subplots()
    if len(rows) > 0:
        x = rows["cpu_s_per_alert"].to_numpy(dtype=float)
        y = rows["macro_f1"].to_numpy(dtype=float)
        ax.plot(x, y, marker="o")
        if np.all(x > 0):
            ax.set_xscale("log")
        for _, row in rows.iterrows():
            ax.annotate(
                f"{row['tau_r']}",
                (row["cpu_s_per_alert"], row["macro_f1"]),
                textcoords="offset points",
                xytext=(4, 4),
                fontsize=8,
            )
    ax.set_xlabel("cpu_s_per_alert")
    ax.set_ylabel("macro_f1")
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
