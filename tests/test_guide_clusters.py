import json

import numpy as np
import pandas as pd
import pytest

from src.eval.metrics import macro_f1
from src.guide_clusters import attach, main, organizations, sensitivity


def sample():
    return pd.DataFrame(dict(
        alert_id=[f"guide:{i // 3}_{i}" for i in range(6)],
        text=["same", "same", "a", "b", "a", "c"],
        grade=["TP", "FP", "BP"] * 2, label_tp=[True, False, False] * 2,
        weight=[2., 5., 3.] * 2, svm=[True, False, True, False, True, False],
    ))


def test_cluster_resampling_paired():
    frame = sample()
    frame["is_true_positive"] = frame.svm
    result = sensitivity(frame, "text", 100)
    assert result == sensitivity(frame.sample(frac=1, random_state=2), "text", 100)
    assert result["groups"] == 4
    assert result["mixed_label_groups"] == 1
    assert result["incidents_in_mixed_label_groups"] == 2
    assert result["largest_weighted_share"] == .4
    assert result["estimate"]["svm"] == pytest.approx(macro_f1(frame.label_tp, frame.svm, frame.weight))
    assert result["percentile95"]["llm_minus_svm"] == [0., 0.]
    assert 0 < result["skipped_missing_grade"] < 100


def test_same_cluster_duplicate_draw_recalibrates_grades():
    frame = sample()
    frame["org"] = organizations(frame.alert_id)
    # Every organization contains the same prediction pattern by grade.
    frame["svm"] = [False, True, False] * 2
    frame["weight"] = [1., 2., 3., 4., 5., 6.]
    result = sensitivity(frame, "org", 100)
    expected = macro_f1(frame.label_tp, frame.svm, frame.weight)
    assert result["percentile95"]["svm"] == pytest.approx([expected, expected])
    assert result["skipped_missing_grade"] == 0
    frame.loc[1, "weight"] = np.nan
    with pytest.raises(ValueError):
        sensitivity(frame, "org", 1)


def test_safe_id_join():
    frame = sample()
    assert organizations(frame.alert_id).tolist() == ["0"] * 3 + ["1"] * 3
    for vals in [["guide:1_2_3"], ["guide:1_2\n"], ["1_2"], ["guide:1_2"] * 2]:
        with pytest.raises(ValueError):
            organizations(pd.Series(vals))
    pred = frame[["alert_id", "svm"]].iloc[::-1]
    assert attach(frame.drop(columns="svm"), pred, "svm").svm.equals(frame.svm)
    for invalid in [pred.iloc[1:], pred.assign(svm="False"), pred.assign(alert_id="guide:1_2")]:
        with pytest.raises(ValueError):
            attach(frame.drop(columns="svm"), invalid, "svm")


def test_paired_import(tmp_path, monkeypatch):
    from src import guide_bundle, guide_clusters
    from src.llm.guide import MODEL, request_key

    frame = pd.concat([sample()] * 200, ignore_index=True)
    frame["alert_id"] = [f"guide:{i // 3}_{i}" for i in range(len(frame))]
    frame[["alert_id", "svm"]].to_csv(tmp_path / "svm.csv", index=False)
    monkeypatch.setattr(guide_clusters, "OUT", tmp_path)
    monkeypatch.setattr(guide_clusters, "load", lambda _: frame.drop(columns="svm"))
    result = {}
    monkeypatch.setattr(guide_clusters, "save", lambda _, data: result.update(data))
    requests = [dict(alert_id=i, messages=[]) for i in frame.alert_id]
    monkeypatch.setattr(guide_bundle, "requests_for_eval", lambda: requests)
    rows = [dict(alert_id=r["alert_id"], cache_key=request_key(r), model=MODEL, is_true_positive=p)
            for r, p in zip(requests, frame.svm, strict=True)]
    path = tmp_path / "pred.jsonl"
    path.write_text("\n".join(map(json.dumps, rows[::-1])))
    main(path)
    assert result["organization"]["estimate"]["llm_minus_svm"] == 0.
    rows[0]["cache_key"] = "mismatch"
    path.write_text("\n".join(map(json.dumps, rows)))
    with pytest.raises(ValueError, match="Mismatched"):
        main(path)
