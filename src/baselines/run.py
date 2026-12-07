"""Chạy toàn bộ thực nghiệm baseline (Rieger-178 + AIT-ADS) và lưu results/uc1/baseline_preds.parquet."""
import argparse
import os

import pandas as pd

from src.baselines.models import fit_predict
from src.data.schema import CFG

MODELS = ["logreg", "linsvm", "rf", "xgb"]
OUT_PATH = "results/uc1/baseline_preds_{}.parquet"  # một file mỗi dataset, chạy riêng không ghi đè nhau
# CHÚ Ý: y_true/y_pred lưu dạng CHUỖI (cột gộp nhãn bool và priority) -> task "tp" phải so == "True", KHÔNG dùng astype(bool).


def _run_one(
    train_df: pd.DataFrame,
    test_df: pd.DataFrame,
    *,
    dataset: str,
    setting: str,
    repeat,
    fold,
    model: str,
    task: str,
    seed: int,
    show_level: bool,
    tune: bool,
    split_vals=None,
) -> pd.DataFrame:
    res = fit_predict(
        train_df,
        test_df,
        model=model,
        task=task,
        seed=seed,
        show_level=show_level,
        tune=tune,
    )
    # Chuẩn hoá sang chuỗi để gộp task nhị phân (bool) và đa lớp (str) vào chung một file Parquet.
    res["y_true"] = res["y_true"].astype(str)
    res["y_pred"] = res["y_pred"].astype(str)
    res["dataset"] = dataset
    res["setting"] = setting
    res["repeat"] = repeat
    res["fold"] = fold
    res["model"] = model
    res["task"] = task
    res["seed"] = seed
    res["show_level"] = show_level
    res["split"] = split_vals if split_vals is not None else None

    print(
        f"[{dataset}] setting={setting} repeat={repeat} fold={fold} "
        f"model={model} task={task} seed={seed} show_level={show_level} "
        f"n_tr={len(train_df)} n_te={len(test_df)} fit_s={res['fit_s'].iloc[0]:.2f}",
        flush=True,
    )
    return res


def run_rieger(base_seed: int) -> list[pd.DataFrame]:
    rg = pd.read_parquet(CFG["rieger"]["out"])
    folds = pd.read_parquet("data/processed/splits/rieger_folds.parquet")
    parts = []

    for protocol in ("random", "group"):
        sub_proto = folds[folds["protocol"] == protocol]
        for repeat in sorted(sub_proto["repeat"].unique()):
            sub_rep = sub_proto[sub_proto["repeat"] == repeat]
            merged = rg.merge(sub_rep[["alert_id", "fold"]], on="alert_id", how="inner")
            seed = base_seed + int(repeat)
            tasks = [
                ("tp", True, f"rieger_{protocol}"),
                ("triage_priority", True, f"rieger_{protocol}"),
                ("rule_priority", False, f"rieger_{protocol}_hidden"),
            ]
            for fold in sorted(sub_rep["fold"].unique()):
                train_df = merged[merged["fold"] != fold]
                test_df = merged[merged["fold"] == fold]
                for task, show_level, setting in tasks:
                    for model in MODELS:
                        parts.append(
                            _run_one(
                                train_df,
                                test_df,
                                dataset="rieger",
                                setting=setting,
                                repeat=int(repeat),
                                fold=int(fold),
                                model=model,
                                task=task,
                                seed=seed,
                                show_level=show_level,
                                tune=True,
                            )
                        )
    return parts


def run_ait(base_seed: int) -> list[pd.DataFrame]:
    ait = pd.read_parquet(CFG["ait"]["out"])
    sp = pd.read_parquet("data/processed/splits/ait_split.parquet")
    df = ait.merge(sp, on="alert_id", how="inner")

    configs = [
        ("ait_main", df[df["main"] == "train"], df[df["main"].isin(["val", "test"])], True, True),
        ("ait_temporal", df[df["temporal"] == "train"], df[df["temporal"] == "test"], False, False),
        ("ait_ruleout", df[df["ruleout"] == "train"], df[df["ruleout"] == "test"], False, False),
    ]
    parts = []
    for setting, train_df, test_df, tune, has_split in configs:
        split_vals = test_df["main"].to_numpy() if has_split else None
        for task in ("tp", "triage_priority"):
            for model in MODELS:
                seeds = [base_seed + i for i in range(5)] if model in ("rf", "xgb") else [base_seed]
                for seed in seeds:
                    parts.append(
                        _run_one(
                            train_df,
                            test_df,
                            dataset="ait",
                            setting=setting,
                            repeat=None,
                            fold=None,
                            model=model,
                            task=task,
                            seed=seed,
                            show_level=True,
                            tune=tune,
                            split_vals=split_vals,
                        )
                    )
    return parts


def main():
    parser = argparse.ArgumentParser(description="Chạy baseline UC1 cho Rieger-178 và AIT-ADS.")
    parser.add_argument("--only", choices=["rieger", "ait"], default=None, help="Chỉ chạy một dataset.")
    args = parser.parse_args()

    base_seed = int(CFG["seed"])
    for ds, fn in (("rieger", run_rieger), ("ait", run_ait)):
        if args.only not in (None, ds):
            continue
        out = pd.concat(fn(base_seed), ignore_index=True)
        for c in ("repeat", "fold"):
            if c in out:
                out[c] = out[c].astype("Int64")
        if "split" in out:
            out["split"] = out["split"].astype("string")
        path = OUT_PATH.format(ds)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        out.to_parquet(path, index=False)
        print(f"Đã ghi {len(out)} dòng vào {path}", flush=True)


if __name__ == "__main__":
    main()
