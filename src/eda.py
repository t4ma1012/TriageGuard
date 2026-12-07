"""Exploratory Data Analysis (EDA) cho Rieger-178 và AIT-ADS."""
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from src.data.schema import CFG, PRIORITIES


def _summarize_dataset(df: pd.DataFrame) -> dict:
    """Tính thống kê tóm tắt cho 1 dataset, ép toàn bộ giá trị sang kiểu Python chuẩn."""
    n = len(df)
    tp_mask = df["label_tp"].astype(bool)
    n_tp = int(tp_mask.sum())
    tp_rate = float(n_tp / n) if n > 0 else 0.0

    by_source = {str(k): int(v) for k, v in df["source"].value_counts(dropna=False).items()}

    ct = pd.crosstab(df["rule_priority"], df["triage_priority"])
    crosstab = {
        str(rp): {str(tp): int(val) for tp, val in row.items()}
        for rp, row in ct.iterrows()
    }

    top_desc_df = (
        df.groupby("rule_desc", dropna=False)
        .agg(n=("label_tp", "size"), n_tp=("label_tp", "sum"))
        .sort_values("n", ascending=False)
        .head(10)
    )
    top_rule_desc = [
        {
            "rule_desc": str(desc),
            "n": int(row["n"]),
            "n_tp": int(row["n_tp"]),
            "tp_rate": float(row["n_tp"] / row["n"]) if row["n"] > 0 else 0.0,
        }
        for desc, row in top_desc_df.iterrows()
    ]

    return {
        "n": n,
        "n_tp": n_tp,
        "tp_rate": tp_rate,
        "n_rule": int(df["rule_id"].nunique()),
        "n_scenario": int(df["scenario"].nunique()),
        "by_source": by_source,
        "priority_crosstab": crosstab,
        "top_rule_desc": top_rule_desc,
    }


def _plot_class_balance(rieger: pd.DataFrame, ait: pd.DataFrame, out_path: Path) -> None:
    """Vẽ cột đếm TP/FP theo triage_priority cho mỗi dataset (trục y log cho AIT)."""
    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    x = list(range(len(PRIORITIES)))
    width = 0.35

    for ax, (name, df) in zip(axes, [("rieger", rieger), ("ait", ait)]):
        tp_mask = df["label_tp"].astype(bool)
        tp_counts = [int(((df["triage_priority"] == p) & tp_mask).sum()) for p in PRIORITIES]
        fp_counts = [int(((df["triage_priority"] == p) & ~tp_mask).sum()) for p in PRIORITIES]

        ax.bar([i - width / 2 for i in x], fp_counts, width=width, label="FP")
        ax.bar([i + width / 2 for i in x], tp_counts, width=width, label="TP")
        ax.set_xticks(x)
        ax.set_xticklabels(PRIORITIES)
        ax.set_title(name)
        ax.set_ylabel("Count")
        ax.legend()
        if name == "ait" and max(tp_counts + fp_counts, default=0) > 0:
            ax.set_yscale("log")

    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def _plot_level_vs_label(rieger: pd.DataFrame, ait: pd.DataFrame, out_path: Path) -> None:
    """Vẽ tỉ lệ TP theo rule_level cho mỗi dataset."""
    fig, axes = plt.subplots(1, 2, figsize=(12, 5))

    for ax, (name, df) in zip(axes, [("rieger", rieger), ("ait", ait)]):
        rates = df.groupby("rule_level")["label_tp"].mean().sort_index()
        ax.bar([str(k) for k in rates.index], [float(v) for v in rates.values])
        ax.set_title(f"{name}: TP rate by rule_level")
        ax.set_xlabel("rule_level")
        ax.set_ylabel("TP rate")
        ax.set_ylim(0, 1.05)

    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def _plot_ait_timeline(ait: pd.DataFrame, out_path: Path) -> None:
    """Vẽ số alert theo giờ cho từng scenario của AIT (tối đa 8 subplot dọc)."""
    df_ait = ait.copy()
    df_ait["ts"] = pd.to_datetime(df_ait["ts"], unit="s" if pd.api.types.is_numeric_dtype(df_ait["ts"]) else None)
    scenarios = sorted(df_ait["scenario"].dropna().unique())[:8]
    nrows = max(len(scenarios), 1)

    fig, axes = plt.subplots(nrows, 1, figsize=(12, 2.5 * nrows), squeeze=False)
    for ax, sc in zip(axes.ravel(), scenarios):
        sub = df_ait[df_ait["scenario"] == sc].set_index("ts").sort_index()
        total = sub["label_tp"].resample("h").size()
        tp = (
            sub[sub["label_tp"].astype(bool)]["label_tp"]
            .resample("h")
            .size()
            .reindex(total.index, fill_value=0)
        )
        ax.plot(total.index, total.values, label="All alerts", color="steelblue")
        ax.plot(tp.index, tp.values, label="TP", color="crimson", marker="o", markersize=3)
        ax.set_title(str(sc))
        ax.set_ylabel("Alerts / h")
        ax.legend(loc="upper right", fontsize="small")

    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def _build_top_rules(rieger: pd.DataFrame, ait: pd.DataFrame) -> pd.DataFrame:
    """Lấy top 20 rule theo số alert cho mỗi dataset."""
    frames = []
    for name, df in [("rieger", rieger), ("ait", ait)]:
        grp = (
            df.groupby(["rule_id", "rule_desc"], dropna=False)
            .agg(n=("label_tp", "size"), n_tp=("label_tp", "sum"))
            .reset_index()
            .sort_values("n", ascending=False)
            .head(20)
        )
        grp.insert(0, "dataset", name)
        grp["n"] = grp["n"].astype(int)
        grp["n_tp"] = grp["n_tp"].astype(int)
        grp["tp_rate"] = grp["n_tp"] / grp["n"]
        frames.append(grp[["dataset", "rule_id", "rule_desc", "n", "n_tp", "tp_rate"]])
    return pd.concat(frames, ignore_index=True)


def run(rieger: pd.DataFrame, ait: pd.DataFrame, out_dir) -> list[str]:
    """Chạy toàn bộ EDA và ghi các file kết quả vào out_dir."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    summary = {
        "rieger": _summarize_dataset(rieger),
        "ait": _summarize_dataset(ait),
    }
    (out / "summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    _plot_class_balance(rieger, ait, out / "class_balance.png")
    _plot_level_vs_label(rieger, ait, out / "level_vs_label.png")
    _plot_ait_timeline(ait, out / "ait_timeline.png")

    top_rules = _build_top_rules(rieger, ait)
    top_rules.to_csv(out / "top_rules.csv", index=False)

    return [
        "summary.json",
        "class_balance.png",
        "level_vs_label.png",
        "ait_timeline.png",
        "top_rules.csv",
    ]


def main() -> None:
    rieger = pd.read_parquet(CFG["rieger"]["out"])
    ait = pd.read_parquet(CFG["ait"]["out"])
    files = run(rieger, ait, "results/eda")
    for f in files:
        print(f)


if __name__ == "__main__":
    main()
