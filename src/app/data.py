"""Nạp và tổng hợp kết quả offline cho CLI demo và dashboard Streamlit (UC1–UC8)."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pandas as pd

UC_TITLES: dict[int, str] = {
    1: "Triage alert đơn lẻ",
    2: "Lọc FP & giảm alert fatigue",
    3: "Xếp hạng hàng đợi ưu tiên",
    4: "Giải thích & hiệu chuẩn",
    5: "Định tuyến hybrid (Pareto)",
    6: "Alert / rule chưa từng thấy (drift)",
    7: "Tấn công & phòng thủ triage",
    8: "Giám sát vận hành",
}

PRED_COLUMNS: list[str] = [
    "alert_id",
    "scenario",
    "ts",
    "rule_level",
    "weight",
    "y_tp",
    "y_prio",
    "pred_tp",
    "pred_prio",
    "conf",
    "cpu_s",
    "rationale",
    "needs_review",
    "override",
]

DAILY_COLUMNS: list[str] = [
    "day",
    "n",
    "mean_conf",
    "cpu_hours",
    "override_rate",
    "n_pred_high_critical",
    "dist",
]


def _empty_predictions() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "alert_id": pd.Series(dtype="object"),
            "scenario": pd.Series(dtype="object"),
            "ts": pd.Series(dtype="object"),
            "rule_level": pd.Series(dtype="int64"),
            "weight": pd.Series(dtype="float64"),
            "y_tp": pd.Series(dtype="bool"),
            "y_prio": pd.Series(dtype="object"),
            "pred_tp": pd.Series(dtype="bool"),
            "pred_prio": pd.Series(dtype="object"),
            "conf": pd.Series(dtype="float64"),
            "cpu_s": pd.Series(dtype="float64"),
            "rationale": pd.Series(dtype="object"),
            "needs_review": pd.Series(dtype="bool"),
            "override": pd.Series(dtype="bool"),
        }
    )


def parse_fields(val: Any) -> dict[str, Any]:
    """Chuyển trường `fields` (JSON str hoặc dict) về dict."""
    if isinstance(val, dict):
        return dict(val)
    if isinstance(val, str) and val.strip():
        try:
            parsed = json.loads(val)
            return dict(parsed) if isinstance(parsed, dict) else {}
        except json.JSONDecodeError:
            return {}
    return {}


def read_jsonl(rel_path: str | Path, root: str | Path = "results") -> pd.DataFrame | None:
    """Đọc file JSONL tương đối từ `root`; trả None nếu không tồn tại hoặc rỗng."""
    path = Path(root) / rel_path
    if not path.exists():
        return None
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            stripped = line.strip()
            if not stripped:
                continue
            rows.append(json.loads(stripped))
    return pd.DataFrame(rows) if rows else pd.DataFrame()


def read_csv_opt(rel_path: str | Path, root: str | Path = "results") -> pd.DataFrame | None:
    """Đọc file CSV tương đối từ `root`; trả None nếu chưa có."""
    path = Path(root) / rel_path
    return pd.read_csv(path) if path.exists() else None


def read_json_opt(rel_path: str | Path, root: str | Path = "results") -> Any | None:
    """Đọc file JSON tương đối từ `root`; trả None nếu chưa có."""
    path = Path(root) / rel_path
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def summary_section(uc: int, root: str | Path = "results") -> str:
    """Trích mọi mục `## UC{uc} ...` trong `root/SUMMARY.md`; thiếu -> chuỗi rỗng."""
    path = Path(root) / "SUMMARY.md"
    if not path.exists():
        return ""
    pattern = re.compile(rf"^##\s+UC{int(uc)}\b")
    sections: list[str] = []
    buf: list[str] = []
    in_section = False

    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("## ") or line.startswith("# "):
            if in_section and buf:
                sections.append("\n".join(buf).strip())
                buf = []
            in_section = bool(line.startswith("## ") and pattern.match(line))
            if in_section:
                buf.append(line)
        elif in_section:
            buf.append(line)

    if in_section and buf:
        sections.append("\n".join(buf).strip())
    return "\n\n".join(s for s in sections if s)


def predictions(
    items: pd.DataFrame,
    root: str | Path = "results",
    name: str = "test_main",
    dataset: str = "ait",
) -> pd.DataFrame:
    """Nạp `root/llm/<dataset>/<name>.jsonl`, ghép với `items` và tính cột `override` mô phỏng."""
    if items is None or len(items) == 0:
        return _empty_predictions()

    pred = read_jsonl(Path("llm") / dataset / f"{name}.jsonl", root=root)
    if pred is None or len(pred) == 0 or "alert_id" not in pred.columns:
        return _empty_predictions()

    it = items.drop_duplicates("alert_id").set_index("alert_id")
    pred = pred[pred["alert_id"].isin(it.index)].drop_duplicates("alert_id", keep="last")
    if len(pred) == 0:
        return _empty_predictions()

    matched = it.loc[pred["alert_id"]]
    n = len(pred)

    y_tp = matched["label_tp"].astype(bool).to_numpy()
    pred_tp = pred["is_true_positive"].astype(bool).to_numpy()

    scenario = (
        matched["scenario"].fillna("").astype(str).to_numpy()
        if "scenario" in matched.columns
        else [""] * n
    )
    ts = matched["ts"].to_numpy() if "ts" in matched.columns else [pd.NaT] * n
    rule_level = (
        matched["rule_level"].fillna(0).astype(int).to_numpy()
        if "rule_level" in matched.columns
        else [0] * n
    )
    weight = (
        matched["weight"].astype(float).to_numpy()
        if "weight" in matched.columns
        else [1.0] * n
    )
    cpu_s = (
        pred["wall_s"].fillna(0.0).astype(float).to_numpy()
        if "wall_s" in pred.columns
        else [0.0] * n
    )
    rationale = (
        pred["rationale"].fillna("").astype(str).to_numpy()
        if "rationale" in pred.columns
        else [""] * n
    )
    needs_review = (
        pred["needs_review"].fillna(False).astype(bool).to_numpy()
        if "needs_review" in pred.columns
        else [False] * n
    )

    return pd.DataFrame(
        {
            "alert_id": pred["alert_id"].to_numpy(),
            "scenario": scenario,
            "ts": ts,
            "rule_level": rule_level,
            "weight": weight,
            "y_tp": y_tp,
            "y_prio": matched["triage_priority"].astype(str).to_numpy(),
            "pred_tp": pred_tp,
            "pred_prio": pred["priority"].astype(str).to_numpy(),
            "conf": pred["confidence"].astype(float).to_numpy(),
            "cpu_s": cpu_s,
            "rationale": rationale,
            "needs_review": needs_review,
            "override": pred_tp != y_tp,
        }
    )


def _to_datetime(ts: pd.Series) -> pd.Series:
    """Chuyển chuỗi, datetime hoặc Unix epoch giây sang Timestamp không timezone."""
    non_null = ts.dropna()
    if non_null.empty:
        return pd.to_datetime(ts, errors="coerce")

    is_num = (
        pd.api.types.is_numeric_dtype(ts) and not pd.api.types.is_bool_dtype(ts)
    ) or non_null.map(lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)).all()

    if is_num:
        vals = pd.to_numeric(ts, errors="coerce")
        med = float(vals.dropna().abs().median())
        unit = "s" if med < 1e11 else ("ms" if med < 1e14 else ("us" if med < 1e17 else "ns"))
        return pd.to_datetime(vals, unit=unit, errors="coerce")

    dt = pd.to_datetime(ts, errors="coerce")
    if isinstance(dt.dtype, pd.DatetimeTZDtype):
        dt = dt.dt.tz_convert("UTC").dt.tz_localize(None)
    return dt


def daily(f: pd.DataFrame) -> pd.DataFrame:
    """Tổng hợp chỉ số vận hành theo ngày của `ts`."""
    if f is None or len(f) == 0:
        return pd.DataFrame(columns=DAILY_COLUMNS)

    dt = _to_datetime(f["ts"])
    valid = dt.notna()
    if not valid.any():
        return pd.DataFrame(columns=DAILY_COLUMNS)

    work = f.loc[valid].copy()
    work["_day"] = dt.loc[valid].dt.strftime("%Y-%m-%d")

    rows: list[dict[str, Any]] = []
    for day_val, g in work.groupby("_day", sort=True):
        prios = g["pred_prio"].astype(str)
        dist = {str(k): int(v) for k, v in prios.value_counts().items()}
        rows.append(
            {
                "day": str(day_val),
                "n": len(g),
                "mean_conf": float(g["conf"].astype(float).mean()),
                "cpu_hours": float(g["cpu_s"].astype(float).sum() / 3600.0),
                "override_rate": float(g["override"].astype(bool).mean()),
                "n_pred_high_critical": int(prios.isin(["high", "critical"]).sum()),
                "dist": dist,
            }
        )
    return pd.DataFrame(rows, columns=DAILY_COLUMNS)


def drift_alerts(d: pd.DataFrame, z: float = 2.0) -> pd.DataFrame:
    """Đánh dấu ngày có confidence lệch > z·σ ('confidence drift') hoặc n > μ + z·σ ('volume spike')."""
    if d is None or len(d) == 0:
        return pd.DataFrame(columns=["day", "reason"])

    mc = d["mean_conf"].astype(float)
    mc_mean = float(mc.mean())
    mc_std = float(mc.std(ddof=0))

    nv = d["n"].astype(float)
    n_mean = float(nv.mean())
    n_std = float(nv.std(ddof=0))

    alerts: list[dict[str, Any]] = []
    for _, row in d.iterrows():
        day = row["day"]
        if pd.notna(mc_std) and mc_std > 0 and abs(float(row["mean_conf"]) - mc_mean) > z * mc_std:
            alerts.append({"day": day, "reason": "confidence drift"})
        if pd.notna(n_std) and n_std > 0 and float(row["n"]) > n_mean + z * n_std:
            alerts.append({"day": day, "reason": "volume spike"})

    return pd.DataFrame(alerts, columns=["day", "reason"])
