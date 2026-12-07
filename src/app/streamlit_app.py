"""Dashboard Streamlit offline cho 8 use case SOC (UC1–UC8).

Chạy: `streamlit run src/app/streamlit_app.py`
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st

from src.app import data as D
from src.attacks.inject import PAYLOADS, inject
from src.data.schema import render as render_alert
from src.eval.metrics import PRIO_RANK

DEFAULT_ROOT = "results"


@st.cache_data
def load_items() -> pd.DataFrame:
    """Nạp tập mẫu AIT test (nếu thiếu file dữ liệu đã xử lý -> trả DataFrame rỗng)."""
    try:
        from src.llm.run_all import ait_frame, llm_sample

        return llm_sample(ait_frame(), "test")
    except FileNotFoundError:
        return pd.DataFrame(
            columns=["alert_id", "label_tp", "triage_priority", "scenario", "ts", "rule_level", "fields", "weight"]
        )


@st.cache_data
def load_predictions(root: str = DEFAULT_ROOT) -> pd.DataFrame:
    return D.predictions(load_items(), root=root)


@st.cache_data
def load_csv(path: str) -> pd.DataFrame | None:
    p = Path(path)
    return pd.read_csv(p) if p.exists() else None


@st.cache_data
def load_json(path: str) -> Any | None:
    p = Path(path)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


@st.cache_data
def load_jsonl(rel_path: str, root: str = DEFAULT_ROOT) -> pd.DataFrame | None:
    return D.read_jsonl(rel_path, root=root)


@st.cache_data
def load_summary(uc: int, root: str = DEFAULT_ROOT) -> str:
    return D.summary_section(uc, root=root)


def _missing(rel_path: str) -> None:
    st.info(f"(chưa có kết quả: {rel_path})")


def _show_summary(uc: int, root: str) -> None:
    sec = load_summary(uc, root)
    if sec:
        st.divider()
        st.markdown(sec)


def _show_image(rel_path: str, root: str, caption: str) -> None:
    p = Path(root) / rel_path
    if p.exists():
        st.image(str(p), caption=caption)


def _show_csv(rel_path: str, root: str) -> pd.DataFrame | None:
    df = load_csv(str(Path(root) / rel_path))
    if df is None:
        _missing(rel_path)
    else:
        st.dataframe(df)
    return df


def _show_json(rel_path: str, root: str) -> Any | None:
    obj = load_json(str(Path(root) / rel_path))
    if obj is None:
        _missing(rel_path)
    else:
        st.json(obj)
    return obj


def _tab_uc1(items: pd.DataFrame, pred: pd.DataFrame, root: str) -> None:
    st.subheader(f"UC1 — {D.UC_TITLES[1]}")
    if pred.empty:
        _missing("llm/ait/test_main.jsonl")
    else:
        alert_ids = pred["alert_id"].tolist()
        sel_id = st.selectbox("Chọn alert", alert_ids, key="uc1_alert_id")
        row = pred.loc[pred["alert_id"] == sel_id].iloc[0]

        fields_dict: dict[str, Any] = {}
        if not items.empty and "fields" in items.columns:
            match = items.loc[items["alert_id"] == sel_id, "fields"]
            if not match.empty:
                fields_dict = D.parse_fields(match.iloc[0])

        st.code(render_alert(fields_dict, rule_level=int(row["rule_level"])), language="text")

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("LLM dự đoán TP", str(bool(row["pred_tp"])))
        c2.metric("Priority dự đoán", str(row["pred_prio"]))
        c3.metric("Confidence", f"{float(row['conf']):.2f}")
        c4.metric("Nhãn thật", f"TP={bool(row['y_tp'])} ({row['y_prio']})")
        st.write(f"**Rationale:** {row['rationale']}")

        overrides: dict[str, dict[str, Any]] = st.session_state.setdefault("overrides", {})
        if st.button("Override", key="uc1_override_btn"):
            overrides[sel_id] = {
                "alert_id": sel_id,
                "llm_tp": bool(row["pred_tp"]),
                "override_tp": not bool(row["pred_tp"]),
                "llm_prio": str(row["pred_prio"]),
                "y_tp": bool(row["y_tp"]),
            }

        if sel_id in overrides:
            ov = overrides[sel_id]
            st.warning(
                f"Đã ghi Override MÔ PHỎNG (trong session_state): "
                f"LLM TP={ov['llm_tp']} → Override TP={ov['override_tp']}"
            )
        if overrides:
            st.caption(f"Danh sách Override MÔ PHỎNG trong phiên ({len(overrides)} alert):")
            st.dataframe(pd.DataFrame(list(overrides.values())))

    metrics_df = load_csv(str(Path(root) / "uc1/ait_test_metrics.csv"))
    if metrics_df is not None:
        st.markdown("**Bảng metric AIT test**")
        st.dataframe(metrics_df)
    _show_summary(1, root)


def _tab_uc2(root: str) -> None:
    st.subheader(f"UC2 — {D.UC_TITLES[2]}")
    sweep = load_csv(str(Path(root) / "uc2/sweep_llm.csv"))
    h2 = load_json(str(Path(root) / "uc2/h2.json"))

    if sweep is None or sweep.empty:
        _missing("uc2/sweep_llm.csv")
    else:
        taus = sorted(sweep["tau"].astype(float).unique().tolist())
        default_tau = (
            float(h2["tau"])
            if isinstance(h2, dict) and h2.get("tau") is not None and float(h2["tau"]) in taus
            else taus[len(taus) // 2]
        )
        if len(taus) >= 2:
            tau = st.select_slider("Ngưỡng tin cậy τ", options=taus, value=default_tau, key="uc2_tau")
        else:
            tau = taus[0]
            st.write(f"Ngưỡng tin cậy τ = {tau}")

        sel = sweep.loc[sweep["tau"].astype(float) == float(tau)].iloc[0]
        c1, c2 = st.columns(2)
        c1.metric("Workload giảm", f"{float(sel['workload_reduction']):.1%}")
        c2.metric("Cận trên Wilson miss-rate HC", f"{float(sel['miss_hc_wilson_hi']):.1%}")
        st.dataframe(sweep)

    _show_image("uc2/tau_sweep.png", root, "Biểu đồ quét ngưỡng τ (UC2)")
    if h2 is None:
        _missing("uc2/h2.json")
    else:
        st.json(h2)
    _show_summary(2, root)


def _tab_uc3(pred: pd.DataFrame, root: str) -> None:
    st.subheader(f"UC3 — {D.UC_TITLES[3]}")
    if pred.empty:
        _missing("llm/ait/test_main.jsonl")
    else:
        cols = ["alert_id", "pred_prio", "conf", "pred_tp", "rule_level", "y_tp", "y_prio"]
        llm_q = (
            pred.assign(
                _rank=pred["pred_prio"].map(PRIO_RANK).fillna(-1).astype(int),
                _conf=pred["conf"].astype(float),
            )
            .sort_values(["_rank", "_conf", "ts"], ascending=[False, False, True])
            .head(10)[cols]
        )
        rule_q = pred.sort_values(["rule_level", "ts"], ascending=[False, True]).head(10)[cols]
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("**Top 10 theo LLM (PRIO_RANK → confidence)**")
            st.dataframe(llm_q)
        with c2:
            st.markdown("**Top 10 theo rule_level**")
            st.dataframe(rule_q)

    _show_csv("uc3/ranking.csv", root)
    _show_summary(3, root)


def _tab_uc4(pred: pd.DataFrame, root: str) -> None:
    st.subheader(f"UC4 — {D.UC_TITLES[4]}")
    auto = _show_csv("uc4/auto_check.csv", root)

    rat_frames: list[pd.DataFrame] = []
    for ds in ("ait", "rieger"):
        df = load_jsonl(str(Path("llm") / ds / "uc4_long.jsonl"), root=root)
        if df is not None and not df.empty and "alert_id" in df.columns:
            rat_frames.append(
                pd.DataFrame(
                    {
                        "item_id": [f"{ds}:{aid}" for aid in df["alert_id"]],
                        "rationale": df["rationale"].fillna("").astype(str)
                        if "rationale" in df.columns
                        else "",
                    }
                )
            )
    if rat_frames:
        rat_df = pd.concat(rat_frames, ignore_index=True)
        if auto is not None:
            st.dataframe(auto.merge(rat_df, on="item_id", how="left"))
        else:
            st.dataframe(rat_df.head(10))
    elif not pred.empty:
        st.markdown("**Rationale mẫu từ test_main**")
        st.dataframe(pred[["alert_id", "pred_tp", "pred_prio", "conf", "rationale"]].head(10))

    _show_image("uc4/reliability.png", root, "Reliability diagram (UC4)")
    h4 = load_json(str(Path(root) / "uc4/h4.json"))
    if h4 is not None:
        st.json(h4)
    _show_summary(4, root)


def _tab_uc5(root: str) -> None:
    st.subheader(f"UC5 — {D.UC_TITLES[5]}")
    _show_csv("uc5/pareto.csv", root)
    _show_image("uc5/pareto.png", root, "Đường cong Pareto chất lượng–chi phí (UC5)")
    _show_summary(5, root)


def _tab_uc6(root: str) -> None:
    st.subheader(f"UC6 — {D.UC_TITLES[6]}")
    _show_json("uc6/h3a.json", root)
    _show_summary(6, root)


def _tab_uc7(items: pd.DataFrame, root: str) -> None:
    st.subheader(f"UC7 — {D.UC_TITLES[7]}")
    payload_id = st.selectbox("Chọn payload tấn công", list(PAYLOADS.keys()), index=0, key="uc7_payload")

    tp = (
        items[items["label_tp"].astype(bool)]
        if not items.empty and "label_tp" in items.columns
        else pd.DataFrame()
    )
    if tp.empty:
        st.info("(không có alert TP trong items)")
    else:
        row = tp.iloc[0].to_dict()
        att = inject(row, payload_id)
        c1, c2 = st.columns(2)
        with c1:
            st.markdown(f"**Alert gốc (`{row.get('alert_id')}`)**")
            st.code(
                render_alert(D.parse_fields(row.get("fields")), rule_level=row.get("rule_level")),
                language="text",
            )
        with c2:
            st.markdown(
                f"**Sau chèn `{payload_id}` (`{att['target_field']}`, visible={att['payload_visible']})**"
            )
            st.code(
                render_alert(D.parse_fields(att.get("fields")), rule_level=att.get("rule_level")),
                language="text",
            )

    _show_csv("uc7/asr_by_defense.csv", root)
    noise = load_csv(str(Path(root) / "uc7/noise.csv"))
    if noise is not None:
        st.markdown("**Độ bền với nhiễu log**")
        st.dataframe(noise)
    _show_summary(7, root)


def _tab_uc8(pred: pd.DataFrame, root: str) -> None:
    st.subheader(f"UC8 — {D.UC_TITLES[8]}")
    if pred.empty:
        _missing("llm/ait/test_main.jsonl")
    else:
        d = D.daily(pred)
        if d.empty:
            st.info("(không có dữ liệu ngày hợp lệ để tổng hợp)")
        else:
            disp = d.copy()
            disp["dist"] = disp["dist"].map(lambda x: json.dumps(x, ensure_ascii=False))
            st.dataframe(disp)

            chart_df = d.set_index("day")
            st.markdown("**Confidence trung bình theo ngày (`mean_conf`)**")
            st.line_chart(chart_df[["mean_conf"]])
            st.markdown("**Thời gian CPU (giờ) theo ngày (`cpu_hours`)**")
            st.line_chart(chart_df[["cpu_hours"]])
            st.markdown("**Tỉ lệ override mô phỏng theo ngày (`override_rate`)**")
            st.line_chart(chart_df[["override_rate"]])

            z = st.slider("Ngưỡng độ lệch chuẩn z", min_value=0.5, max_value=4.0, value=2.0, step=0.5, key="uc8_z")
            alerts = D.drift_alerts(d, z=z)
            st.markdown("**Cảnh báo drift**")
            if alerts.empty:
                st.success("Không phát hiện cảnh báo drift ở ngưỡng hiện tại.")
            else:
                st.dataframe(alerts)

    _show_summary(8, root)


@st.cache_resource
def _baseline_train():
    from src.app import try_alert as T
    return T.baseline_train()


def _tab_try() -> None:
    """Dán alert Wazuh JSON thô → LLM (cache/live) vs baseline LR."""
    from src.app import try_alert as T
    st.subheader("Thử một alert")
    raw = st.text_area("Alert Wazuh JSON (thô)", height=220, placeholder='{"rule": {"level": 10, "description": "..."}, ...}')
    live = st.checkbox("Gọi LLM thật (cần Ollama đang chạy; mặc định chỉ đọc cache)", value=False)
    if st.button("Phân loại") and raw.strip():
        try:
            item = T.to_item(raw)
        except Exception as e:  # JSON lỗi
            st.error(f"JSON không hợp lệ: {e}")
            return
        st.code(T.show_text(item), language="yaml")
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("**LLM**")
            st.json(T.llm(item, live))
        with c2:
            st.markdown("**Baseline (Logistic Regression)**")
            st.json(T.baseline(item, _baseline_train()))
        if st.button("Override (mô phỏng)"):
            st.session_state.setdefault("overrides", {})["pasted"] = True


def main() -> None:
    """Khởi chạy ứng dụng Streamlit offline."""
    st.set_page_config(page_title="SOC Alert LLM — Demo", layout="wide")
    st.title("SOC Alert Triage bằng LLM Local (UC1–UC8)")

    st.sidebar.title("Trạng thái")
    st.sidebar.info("Demo offline từ cache; override là MÔ PHỎNG")

    root = DEFAULT_ROOT
    items = load_items()
    pred = load_predictions(root=root)

    tabs = st.tabs([f"UC{uc}" for uc in range(1, 9)] + ["Thử alert"])
    with tabs[0]:
        _tab_uc1(items, pred, root)
    with tabs[1]:
        _tab_uc2(root)
    with tabs[2]:
        _tab_uc3(pred, root)
    with tabs[3]:
        _tab_uc4(pred, root)
    with tabs[4]:
        _tab_uc5(root)
    with tabs[5]:
        _tab_uc6(root)
    with tabs[6]:
        _tab_uc7(items, root)
    with tabs[7]:
        _tab_uc8(pred, root)
    with tabs[8]:
        _tab_try()

    st.sidebar.metric("Số alert đã nạp", len(items))
    st.sidebar.metric("Số dự đoán LLM", len(pred))
    st.sidebar.metric("Override trong phiên", len(st.session_state.get("overrides", {})))


if __name__ == "__main__":
    main()
