import json

import numpy as np
import pandas as pd

from src import analysis as A


def items(n=60, seed=0):
    rng = np.random.default_rng(seed)
    tp = np.arange(n) < n // 2
    prio = np.where(tp, rng.choice(["medium", "high", "critical"], n), "low")
    return pd.DataFrame({"alert_id": [f"a{i}" for i in range(n)], "label_tp": tp, "triage_priority": prio,
                         "weight": np.where(tp, 1.0, 50.0), "ts": pd.date_range("2022-01-01", periods=n, freq="min"),
                         "rule_level": rng.integers(3, 12, n), "rule_desc": "r", "rule_id": "1", "host": "h", "scenario": "s", "attack": None,
                         "fields": [json.dumps({"rule.description": "x", "data.url": "/a"})] * n})


def llm_pred(it, acc=0.9, seed=1):
    rng = np.random.default_rng(seed)
    ok = rng.random(len(it)) < acc
    tp = np.where(ok, it.label_tp, ~it.label_tp)
    return pd.DataFrame({"alert_id": it.alert_id, "is_true_positive": tp,
                         "priority": np.where(tp, it.triage_priority.where(it.label_tp, "medium"), "low"),
                         "confidence": rng.uniform(0.6, 1, len(it)), "rationale": "x", "source": "llm",
                         "needs_review": False, "valid_first": True, "prompt_tokens": 500, "completion_tokens": 50,
                         "wall_s": 20.0})


def base_preds(it, model="linsvm", setting="ait_main", split="test"):
    rows = []
    for task in ("tp", "triage_priority"):
        y = it.label_tp.astype(str) if task == "tp" else it.triage_priority
        p = 0.8 * it.label_tp + 0.1
        rows.append(pd.DataFrame({"alert_id": it.alert_id, "y_true": y, "y_pred": y, "conf": np.maximum(p, 1 - p),
                                  "proba_tp": p, "pred_s_per_alert": 0.001, "model": model, "setting": setting,
                                  "seed": 42, "task": task, "split": split}))
    return pd.concat(rows)


def test_frames_and_metrics():
    it = items()
    lf = A.llm_frame(llm_pred(it), it)
    bf = A.base_frame(base_preds(it), it, "linsvm", "ait_main", split="test")
    assert len(lf) == len(bf) == 60 and bf.pred_tp.equals(bf.y_tp)
    r = A.metric_row(bf)
    assert r["macro_f1_w"] == 1.0 and r["hc_recall"] == 1.0
    est, lo, hi = A.paired_boot(lf, bf, A.mf1, n_boot=200)
    assert lo <= est <= hi and est < 0  # LLM giả sai 10%, baseline giả đúng hết


def test_ops_and_attacks_paths(monkeypatch, tmp_path):
    it = items()
    lf, bf = A.llm_frame(llm_pred(it), it), A.base_frame(base_preds(it), it, "linsvm", "ait_main", split="test")
    sel = tmp_path / "llm" / "selection.json"
    (tmp_path / "llm" / "ait").mkdir(parents=True)
    sel.write_text(json.dumps({"winner": {"model": "m:1", "k": 4}}))
    monkeypatch.setattr(A, "LLM_DIR", str(tmp_path / "llm"))
    monkeypatch.setattr(A, "out", lambda uc, name: str(tmp_path / f"{uc}_{name}"))
    import src.llm.run_all as R
    monkeypatch.setattr(R, "select_items", lambda: it)
    monkeypatch.setattr(A, "read_llm", lambda ds, name: None if ds == "rieger" else llm_pred(it, 0.9, seed=len(name)))
    ctx = {"lf": lf, "bf": bf, "test": it, "bp": base_preds(it), "best": "linsvm"}
    tau = A.uc2_uc3_uc5(ctx)
    assert (tmp_path / "uc5_pareto.csv").exists() and (tmp_path / "uc3_ranking.csv").exists()
    A.uc4(ctx)
    assert (tmp_path / "uc4_reliability.png").exists()
    monkeypatch.setattr(R, "uc7_items", lambda: (it[it.label_tp], it[~it.label_tp]))
    import src.baselines.models as B
    import src.llm.experiment as E
    monkeypatch.setattr(E, "load", lambda ds: it)
    monkeypatch.setattr(B, "fit_model", lambda train, **kw: object())
    monkeypatch.setattr(B, "predict_model", lambda model, test: pd.DataFrame({"alert_id": test.alert_id, "proba_tp": 0.1}))
    original_read = pd.read_parquet
    monkeypatch.setattr(pd, "read_parquet", lambda path, *a, **kw: pd.DataFrame({"alert_id": it.alert_id, "main": "train"}) if str(path).endswith("ait_split.parquet") else original_read(path, *a, **kw))
    it[it.label_tp].assign(payload_visible=True).to_parquet(
        tmp_path / "llm" / "ait" / "uc7_items_direct.parquet")
    A.uc7(ctx, tau)
    assert (tmp_path / "uc7_asr.csv").exists() and (tmp_path / "uc7_noise.csv").exists()
    fl = pd.read_csv(tmp_path / "uc7_flood.csv")
    assert fl.set_index(["mode", "rate"]).loc[("naive", 5000), "llm_calls"] > fl.set_index(["mode", "rate"]).loc[("guarded", 5000), "llm_calls"]


def test_adaptive_best_of_n_and_transfer():
    from src.analysis import adaptive
    el = {f"a{i}" for i in range(10)}
    ids = {("p1", "D0"): (el, {"a0", "a1"}), ("p2", "D0"): (el, {"a1", "a2", "a3"})}
    r = adaptive(ids).iloc[0]
    assert r.n == 10 and abs(r.best_of_n - 0.4) < 1e-9   # hợp: a0..a3
    assert 0 <= r.transfer <= r.best_of_n


def test_hc_pooled(monkeypatch, tmp_path):
    import src.llm.run_all as R
    it = items()
    hc = it[it.label_tp & it.triage_priority.isin(["high", "critical"])]
    monkeypatch.setattr(R, "hc_pool_items", lambda: hc)
    monkeypatch.setattr(A, "read_llm", lambda ds, name: llm_pred(it, 0.9))
    monkeypatch.chdir(tmp_path)
    (tmp_path / "results/uc1").mkdir(parents=True)
    base_preds(hc).assign(model="logreg").to_parquet("results/uc1/baseline_loso_ait.parquet")
    A.hc_pooled(0.9)
    r = json.load(open("results/uc1/hc_pooled.json"))
    assert r["n"] == len(hc) and "base_logreg" in r and r["base_logreg"]["n"] == len(hc)


def test_subset_weights_expand_each_population_stratum():
    population = pd.DataFrame({"label_tp": [True, True, False, False],
                               "triage_priority": ["high", "medium", "low", "low"],
                               "weight": [1., 3., 10., 10.]})
    sample = pd.DataFrame({"y_tp": [True, True, False], "y_prio": ["high", "medium", "low"]})
    assert A.subset_weights(sample, population).tolist() == [1., 3., 20.]
