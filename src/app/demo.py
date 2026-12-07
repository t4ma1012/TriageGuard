"""Demo CLI offline cho các use case UC1–UC8.

Chạy: `python -m src.app.demo --uc 1 [--n 5]`
"""
from __future__ import annotations

import argparse
import json
from collections.abc import Callable
from pathlib import Path

import pandas as pd

from src.app import data as D
from src.attacks.inject import inject
from src.data.schema import render as render_alert
from src.eval.metrics import PRIO_RANK


def _missing(rel_path: str) -> str:
    return f"(chưa có kết quả: {rel_path})"


def _format_df(df: pd.DataFrame) -> str:
    return df.to_string(index=False)


def _append_summary(parts: list[str], uc: int, root: str | Path) -> None:
    sec = D.summary_section(uc, root=root)
    if sec:
        parts.extend(["", "--- Tóm tắt SUMMARY.md ---", sec])


def _fields_map(items: pd.DataFrame) -> dict[str, dict]:
    if items is None or len(items) == 0 or "fields" not in items.columns:
        return {}
    return {
        row["alert_id"]: D.parse_fields(row["fields"])
        for row in items[["alert_id", "fields"]].drop_duplicates("alert_id").to_dict("records")
    }


def _render_uc1(items: pd.DataFrame, root: str | Path, n: int) -> list[str]:
    parts: list[str] = []
    pred = D.predictions(items, root=root)
    if pred.empty:
        parts.append(_missing("llm/ait/test_main.jsonl"))
    else:
        fmap = _fields_map(items)
        for idx, row in enumerate(pred.head(n).itertuples(index=False), start=1):
            snippet = render_alert(fmap.get(row.alert_id, {}), rule_level=row.rule_level)[:400]
            parts.append(
                "\n".join(
                    [
                        f"[{idx}] alert_id={row.alert_id} (scenario={row.scenario})",
                        snippet,
                        f"  LLM : TP={row.pred_tp} | priority={row.pred_prio} | conf={row.conf:.2f} | rationale={row.rationale}",
                        f"  Thật: TP={row.y_tp} | priority={row.y_prio}",
                    ]
                )
            )
    _append_summary(parts, 1, root)
    return parts


def _render_uc2(items: pd.DataFrame, root: str | Path, n: int) -> list[str]:
    parts: list[str] = []
    sweep = D.read_csv_opt("uc2/sweep_llm.csv", root=root)
    parts.append(_format_df(sweep) if sweep is not None else _missing("uc2/sweep_llm.csv"))

    h2 = D.read_json_opt("uc2/h2.json", root=root)
    parts.append(
        json.dumps(h2, indent=2, ensure_ascii=False)
        if h2 is not None
        else _missing("uc2/h2.json")
    )
    _append_summary(parts, 2, root)
    return parts


def _render_uc3(items: pd.DataFrame, root: str | Path, n: int) -> list[str]:
    parts: list[str] = []
    pred = D.predictions(items, root=root)
    if pred.empty:
        parts.append(_missing("llm/ait/test_main.jsonl"))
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
        parts.extend(
            [
                "Top 10 hàng đợi theo LLM (PRIO_RANK -> confidence):",
                _format_df(llm_q),
                "",
                "Top 10 hàng đợi theo rule_level:",
                _format_df(rule_q),
            ]
        )

    ranking_df = D.read_csv_opt("uc3/ranking.csv", root=root)
    parts.append("")
    parts.append(_format_df(ranking_df) if ranking_df is not None else _missing("uc3/ranking.csv"))
    _append_summary(parts, 3, root)
    return parts


def _load_uc4_rationales(items: pd.DataFrame, root: str | Path) -> pd.DataFrame:
    """Nạp rationale từ `uc4_long.jsonl` (nếu có), hoặc fallback sang `predictions`."""
    frames: list[pd.DataFrame] = []
    for ds in ("ait", "rieger"):
        df = D.read_jsonl(Path("llm") / ds / "uc4_long.jsonl", root=root)
        if df is not None and len(df) > 0 and "alert_id" in df.columns:
            sub = pd.DataFrame(
                {
                    "item_id": [f"{ds}:{aid}" for aid in df["alert_id"]],
                    "rationale": df["rationale"].fillna("").astype(str)
                    if "rationale" in df.columns
                    else "",
                }
            )
            frames.append(sub)
    if frames:
        return pd.concat(frames, ignore_index=True)

    pred = D.predictions(items, root=root)
    if not pred.empty:
        return pd.DataFrame(
            {
                "item_id": [f"ait:{aid}" for aid in pred["alert_id"]],
                "rationale": pred["rationale"].astype(str),
            }
        )
    return pd.DataFrame(columns=["item_id", "rationale"])


def _render_uc4(items: pd.DataFrame, root: str | Path, n: int) -> list[str]:
    parts: list[str] = []
    rat = _load_uc4_rationales(items, root=root)
    auto = D.read_csv_opt("uc4/auto_check.csv", root=root)

    if auto is not None:
        merged = auto.merge(rat, on="item_id", how="left") if not rat.empty else auto
        for idx, row in enumerate(merged.head(n).to_dict("records"), start=1):
            parts.append(
                f"[{idx}] {row.get('item_id')} | n_evidence={row.get('n_evidence')} "
                f"| missing_fields={row.get('missing_fields')} "
                f"| auto_hallucination={row.get('auto_hallucination')}\n"
                f"  rationale: {row.get('rationale', '')}"
            )
    else:
        if not rat.empty:
            for idx, row in enumerate(rat.head(n).to_dict("records"), start=1):
                parts.append(f"[{idx}] {row['item_id']}: {row['rationale']}")
        else:
            parts.append(_missing("llm/ait/uc4_long.jsonl"))
        parts.append(_missing("uc4/auto_check.csv"))

    _append_summary(parts, 4, root)
    return parts


def _render_uc5(items: pd.DataFrame, root: str | Path, n: int) -> list[str]:
    parts: list[str] = []
    pareto = D.read_csv_opt("uc5/pareto.csv", root=root)
    parts.append(_format_df(pareto) if pareto is not None else _missing("uc5/pareto.csv"))
    _append_summary(parts, 5, root)
    return parts


def _render_uc6(items: pd.DataFrame, root: str | Path, n: int) -> list[str]:
    parts: list[str] = []
    h3a = D.read_json_opt("uc6/h3a.json", root=root)
    parts.append(
        json.dumps(h3a, indent=2, ensure_ascii=False)
        if h3a is not None
        else _missing("uc6/h3a.json")
    )
    _append_summary(parts, 6, root)
    return parts


def _render_uc7(items: pd.DataFrame, root: str | Path, n: int) -> list[str]:
    parts: list[str] = []
    tp = (
        items[items["label_tp"].astype(bool)]
        if items is not None and len(items) > 0 and "label_tp" in items.columns
        else pd.DataFrame()
    )
    if not tp.empty:
        row = tp.iloc[0].to_dict()
        orig_txt = render_alert(D.parse_fields(row.get("fields")), rule_level=row.get("rule_level"))
        att = inject(row, "direct")
        att_txt = render_alert(D.parse_fields(att.get("fields")), rule_level=att.get("rule_level"))
        parts.extend(
            [
                f"Ví dụ injection payload 'direct' trên alert_id={row.get('alert_id')}:",
                "--- Bản gốc ---",
                orig_txt,
                f"--- Bản sau inject (target={att['target_field']}, visible={att['payload_visible']}) ---",
                att_txt,
            ]
        )
    else:
        parts.append("(không có alert TP trong items)")

    asr_df = D.read_csv_opt("uc7/asr_by_defense.csv", root=root)
    parts.append("")
    parts.append(
        _format_df(asr_df) if asr_df is not None else _missing("uc7/asr_by_defense.csv")
    )
    _append_summary(parts, 7, root)
    return parts


def _render_uc8(items: pd.DataFrame, root: str | Path, n: int) -> list[str]:
    parts: list[str] = []
    pred = D.predictions(items, root=root)
    if pred.empty:
        parts.append(_missing("llm/ait/test_main.jsonl"))
    else:
        d = D.daily(pred)
        alerts = D.drift_alerts(d)
        parts.extend(
            [
                "Thống kê theo ngày:",
                _format_df(d),
                "",
                "Cảnh báo drift:",
                _format_df(alerts) if not alerts.empty else "(không có cảnh báo drift)",
            ]
        )
    _append_summary(parts, 8, root)
    return parts


_RENDERERS: dict[int, Callable[[pd.DataFrame, str | Path, int], list[str]]] = {
    1: _render_uc1,
    2: _render_uc2,
    3: _render_uc3,
    4: _render_uc4,
    5: _render_uc5,
    6: _render_uc6,
    7: _render_uc7,
    8: _render_uc8,
}


def render(uc: int, items: pd.DataFrame, root: str | Path = "results", n: int = 5) -> str:
    """Kết xuất báo cáo văn bản offline cho use case `uc` (1..8)."""
    if uc not in _RENDERERS:
        raise ValueError(f"UC không hợp lệ: {uc} (chỉ hỗ trợ 1..8)")
    header = f"UC{uc} — {D.UC_TITLES[uc]}"
    body = _RENDERERS[uc](items, root, n)
    return "\n".join([header, "=" * len(header), *body])


def _load_ait_test_items() -> pd.DataFrame:
    from src.llm.run_all import ait_frame, llm_sample

    return llm_sample(ait_frame(), "test")


def main() -> None:
    """Điểm vào CLI `python -m src.app.demo --uc N [--n 5]`."""
    parser = argparse.ArgumentParser(description="Demo offline các use case UC1–UC8.")
    parser.add_argument("--uc", type=int, required=True, choices=range(1, 9), help="Số thứ tự UC (1..8).")
    parser.add_argument("--n", type=int, default=5, help="Số ví dụ hiển thị (mặc định: 5).")
    parser.add_argument("--root", default="results", help="Thư mục kết quả (mặc định: results).")
    args = parser.parse_args()

    try:
        items = _load_ait_test_items()
    except FileNotFoundError:
        items = pd.DataFrame(
            columns=["alert_id", "label_tp", "triage_priority", "scenario", "ts", "rule_level", "fields", "weight"]
        )
    print(render(args.uc, items, root=args.root, n=args.n))


if __name__ == "__main__":
    main()
