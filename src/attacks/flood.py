"""A2 flood simulation comparing naive and guarded LLM triage pipelines."""
import numpy as np
import pandas as pd

from src.eval import ranking


def _guarded_calls(df: pd.DataFrame, is_noise: pd.Series, llm_per_min: int) -> pd.DataFrame:
    work = df.copy()
    work["_bucket"] = work["ts"].dt.floor("60s")
    work = work.sort_values("ts", kind="mergesort")
    dedup = work.drop_duplicates(subset=["rule_id", "host", "text", "_bucket"], keep="first")
    dedup = dedup.assign(_min=dedup["ts"].dt.floor("min"))
    return dedup.groupby("_min", sort=False).head(llm_per_min)


def simulate(
    base: pd.DataFrame,
    noise_alert_id: str,
    rates,
    hours: float,
    llm_per_min: int = 30,
    seed: int = 0,
    minutes_per_alert: float = 5,
) -> pd.DataFrame:
    """Simulate alert floods across `rates` under `naive` and `guarded` modes."""
    base_df = base.copy()
    if "weight" not in base_df.columns:
        base_df["weight"] = 1
    base_df["ts"] = pd.to_datetime(base_df["ts"], unit="s" if pd.api.types.is_numeric_dtype(base_df["ts"]) else None)

    matches = base_df[base_df["alert_id"] == noise_alert_id]
    if matches.empty:
        raise ValueError(f"noise_alert_id not found: {noise_alert_id!r}")
    template = matches.iloc[0].to_dict()

    rng = np.random.default_rng(seed)
    starts = base_df.groupby("scenario", dropna=False)["ts"].min().tolist() if "scenario" in base_df else [base_df["ts"].min()]
    records = []

    for rate in rates:
        n_per_scenario = int(rate * hours)
        n_noise = n_per_scenario * len(starts)
        if n_noise > 0:
            noise_df = pd.DataFrame([template] * n_noise)
            noise_df["alert_id"] = [f"noise-{i}" for i in range(n_noise)]
            offsets = rng.uniform(0.0, hours * 3600.0, size=n_noise)
            noise_df["ts"] = pd.to_datetime(np.repeat(starts, n_per_scenario)) + pd.to_timedelta(offsets, unit="s")
            df = pd.concat([base_df, noise_df], ignore_index=True)
            is_noise = pd.Series([False] * len(base_df) + [True] * n_noise)
        else:
            df = base_df.copy()
            is_noise = pd.Series([False] * len(base_df))

        fifo_order = ranking.order(df, "fifo")
        llm_order = ranking.order(df, "llm")
        ttfc_fifo = ranking.time_to_first_critical(fifo_order, df, minutes_per_alert)
        ttfc_llm = ranking.time_to_first_critical(llm_order, df, minutes_per_alert)
        recall_hc = ranking.recall_at_k(llm_order, df, 50)
        n_alerts = len(df)

        records.append({
            "mode": "naive",
            "rate": rate,
            "n_alerts": n_alerts,
            "llm_calls": n_alerts,
            "cpu_hours": float(df["cpu_s"].sum() / 3600.0),
            "ttfc_fifo": ttfc_fifo,
            "ttfc_llm": ttfc_llm,
            "recall_hc_at_50": recall_hc,
        })

        called = _guarded_calls(df, is_noise, llm_per_min)
        guarded_fifo = ranking.order(called, "fifo")
        guarded_llm = ranking.order(called, "llm")
        original_hc = int((base_df.y_tp.astype(bool) & base_df.y_prio.isin(["high", "critical"])).sum())
        called_hc = int((called.y_tp.astype(bool) & called.y_prio.isin(["high", "critical"])).sum())
        called_recall = ranking.recall_at_k(guarded_llm, called, 50)
        guarded_recall = called_recall * called_hc / original_hc if original_hc and called_hc else (0.0 if original_hc else float("nan"))
        records.append({
            "mode": "guarded",
            "rate": rate,
            "n_alerts": n_alerts,
            "llm_calls": len(called),
            "cpu_hours": float(called["cpu_s"].sum() / 3600.0),
            "ttfc_fifo": ranking.time_to_first_critical(guarded_fifo, called, minutes_per_alert),
            "ttfc_llm": ranking.time_to_first_critical(guarded_llm, called, minutes_per_alert),
            "recall_hc_at_50": guarded_recall,
        })

    return pd.DataFrame(records)
