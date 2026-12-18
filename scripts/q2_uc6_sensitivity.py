"""Recompute exploratory UC6 intervals with protocol membership strata."""

import pandas as pd

from src import analysis


def main():
    _, _, test = analysis.ait_items()
    predictions = pd.read_parquet(analysis.BASE_AIT)
    best, _ = analysis.best_baseline(predictions)
    analysis.LLM_DIR = "results/machine2/llm"
    main_llm = analysis.llm_frame(analysis.read_llm("ait", "test_main"), test)
    main_baseline = analysis.base_frame(predictions, test, best, "ait_main", split="test")
    if len(main_llm) != len(test) or len(main_baseline) != len(test):
        raise ValueError("Expected complete machine 2 predictions and main baseline")
    analysis.uc6(dict(lf=main_llm, bf=main_baseline, bp=predictions, best=best, test=test),
                 membership_strata=True)


if __name__ == "__main__":
    main()
