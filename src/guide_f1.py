"""EXPLORATORY supervised track on GUIDE (not an LLM, not part of G1 or T30).
Structured per-incident features (detector, title, category, MITRE, entity counts) -> gradient boosting, versus a
matched TF-IDF SVM. Stages: `sample` (stream, draw), `freeze` (grouped CV on train only), `final` (ONE holdout score).
Holdout = fresh incidents of GUIDE_Test.csv, disjoint from the published 1,200-incident sample (never read here)."""
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd
import xgboost as xgb
from scipy import sparse
from sklearn.feature_extraction import DictVectorizer
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.model_selection import GridSearchCV, GroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.svm import LinearSVC

from src.data.guide import GRADES, KEY, TP, chunks, draw, incident_text, population
from src.eval.metrics import bootstrap_ci, macro_f1

RAW, INTERIM, OUT = Path("data/raw/guide"), Path("data/interim/guide_f1"), Path("results/guide_f1")
COLS = ["AlertId", "Timestamp", "DetectorId", "AlertTitle", "Category", "MitreTechniques", "EntityType"]
N_TRAIN, N_HOLD, SEED, MIN_DF = 20_000, 2_000, 42, 20  # per grade
CONFIGS = [dict(max_depth=4, n_estimators=600, learning_rate=.05), dict(max_depth=6, n_estimators=400, learning_rate=.08),
           dict(max_depth=8, n_estimators=300, learning_rate=.08)]


def featurize(rows):
    """One row of counts per incident. Only alert-time structure; org/incident IDs are grouping keys, never features."""
    rows = rows.assign(ts=pd.to_datetime(rows.Timestamp, utc=True, errors="coerce"))
    keys, feats = [], []
    for key, g in rows.groupby(KEY, sort=True):
        a = g.drop_duplicates("AlertId")
        f = Counter(n_alerts=len(a), n_rows=len(g), n_detectors=a.DetectorId.nunique(), n_titles=a.AlertTitle.nunique(),
                    n_categories=a.Category.nunique(), n_entity_types=g.EntityType.nunique())
        for col, pre in (("DetectorId", "d"), ("AlertTitle", "t"), ("Category", "c")):
            f.update({f"{pre}={v}": n for v, n in a[col].value_counts().items()})
        f.update(Counter(f"dt={d}:{t}" for d, t in zip(a.DetectorId, a.AlertTitle, strict=True)))
        f.update(Counter(f"m={m}" for s in a.MitreTechniques for m in s.split(";") if m))
        f.update({f"e={v}": n for v, n in g.EntityType.value_counts().items()})
        span = (g.ts.max() - g.ts.min()).total_seconds() if g.ts.notna().any() else 0.
        f["span_log_h"] = float(np.log1p(span / 3600))
        keys.append(key)
        feats.append(dict(f))
    return pd.DataFrame(keys, columns=KEY), feats


def weighted_f1(y, pred, w):
    return macro_f1(np.asarray(y, bool), np.asarray(pred, bool), np.asarray(w, float))


def best_threshold(y, p, w):
    grid = np.linspace(.05, .95, 91)
    return float(grid[int(np.argmax([weighted_f1(y, p >= t, w) for t in grid]))])


def sample():
    INTERIM.mkdir(parents=True, exist_ok=True)
    published = set(pd.read_parquet("data/processed/guide_eval.parquet", columns=["alert_id"]).alert_id)
    out = {}
    for split, name, n in (("Train", "train", N_TRAIN), ("Test", "hold", N_HOLD)):
        pool, _, _ = population(RAW / f"GUIDE_{split}.csv")
        if name == "hold":
            pool = pool[~("guide:" + pool.OrgId + "_" + pool.IncidentId).isin(published)]
        picked = draw(pool, [n] * 3, SEED if name == "train" else SEED + 1)
        wanted = picked[KEY]
        rows = pd.concat([df.merge(wanted, on=KEY) for df in chunks(RAW / f"GUIDE_{split}.csv", COLS)])
        ids, feats = featurize(rows)
        texts = {k: incident_text(g) for k, g in rows.groupby(KEY)}
        meta = ids.merge(picked, on=KEY)
        meta["text"] = [texts[k] for k in meta[KEY].itertuples(index=False, name=None)]
        meta["feats"] = [json.dumps(f) for f in feats]
        meta["y"] = meta.grade == TP
        meta.to_parquet(INTERIM / f"{name}.parquet", index=False)
        out[name] = dict(n=len(meta), weights=picked.groupby("grade").weight.first().to_dict(),
                         population=pool.grade.value_counts().to_dict())
        print(name, out[name], flush=True)
    (OUT).mkdir(parents=True, exist_ok=True)
    (OUT / "sample.json").write_text(json.dumps(out, indent=2) + "\n")


def load(name):
    df = pd.read_parquet(INTERIM / f"{name}.parquet")
    return df, [json.loads(s) for s in df.feats]


def matrix(vec, feats):
    return vec.transform(feats).tocsr()


def fit_vec(feats):
    vec = DictVectorizer()
    x = vec.fit_transform(feats).tocsc()
    keep = np.flatnonzero(np.diff(x.indptr) >= MIN_DF)
    vec.restrict(np.isin(np.arange(x.shape[1]), keep))
    return vec


def booster(cfg):
    return xgb.XGBClassifier(**cfg, subsample=.8, colsample_bytree=.6, tree_method="hist", n_jobs=8, random_state=SEED)


def freeze():
    train, feats = load("train")
    y, w, groups = train.y.to_numpy(), train.weight.to_numpy(), train.OrgId.to_numpy()
    folds = list(GroupKFold(5).split(train, y, groups))
    res = []
    for cfg in CONFIGS:
        oof = np.zeros(len(y))
        for tr, va in folds:
            vec = fit_vec([feats[i] for i in tr])  # vocabulary from the training fold only
            m = booster(cfg).fit(matrix(vec, [feats[i] for i in tr]), y[tr], sample_weight=w[tr] / w[tr].mean())
            oof[va] = m.predict_proba(matrix(vec, [feats[i] for i in va]))[:, 1]
        t = best_threshold(y, oof, w)
        res.append(dict(config=cfg, threshold=t, cv_weighted_macro_f1=weighted_f1(y, oof >= t, w),
                        cv_at_half=weighted_f1(y, oof >= .5, w)))
        print(res[-1], flush=True)
    best = max(res, key=lambda r: r["cv_weighted_macro_f1"])
    svm = make_pipeline(TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True,
                                        token_pattern=r"(?u)\b[\w.\-/]+\b", max_features=20000),
                        LinearSVC(class_weight="balanced", random_state=SEED))
    search = GridSearchCV(svm, {"linearsvc__C": [.1, 1., 10.]}, cv=GroupKFold(5), scoring="f1_macro", error_score="raise")
    search.fit(train.text, y, groups=groups)
    oof = np.zeros(len(y), bool)
    for tr, va in folds:
        oof[va] = svm.set_params(linearsvc__C=search.best_params_["linearsvc__C"]).fit(train.text.iloc[tr], y[tr]).predict(train.text.iloc[va])
    frozen = dict(candidates=res, chosen=best, svm=dict(C=search.best_params_["linearsvc__C"],
                  cv_weighted_macro_f1=weighted_f1(y, oof, w)), n_features_note=f"min_df={MIN_DF} on train folds",
                  excluded_fields="IncidentGrade, Action*, LastVerdict, SuspicionLevel, EvidenceRole, all identifiers except as groups",
                  cv="GroupKFold(5) by OrgId; weights = Train population / sample per grade")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "frozen.json").write_text(json.dumps(frozen, indent=2) + "\n")
    print("FROZEN", frozen["chosen"], frozen["svm"], flush=True)


def final():
    if (OUT / "final.json").exists():
        raise SystemExit("final.json exists: the holdout is scored once. Do not rerun.")
    frozen = json.loads((OUT / "frozen.json").read_text())
    train, tf = load("train")
    hold, hf = load("hold")
    cfg, thr = frozen["chosen"]["config"], frozen["chosen"]["threshold"]
    vec = fit_vec(tf)
    w_tr = train.weight.to_numpy()
    model = booster(cfg).fit(matrix(vec, tf), train.y.to_numpy(), sample_weight=w_tr / w_tr.mean())
    p = model.predict_proba(matrix(vec, hf))[:, 1]
    svm = make_pipeline(TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True,
                                        token_pattern=r"(?u)\b[\w.\-/]+\b", max_features=20000),
                        LinearSVC(C=frozen["svm"]["C"], class_weight="balanced", random_state=SEED)).fit(train.text, train.y)
    y, w, pg, ps = hold.y.to_numpy(), hold.weight.to_numpy(), p >= thr, svm.predict(hold.text)
    gb = hold.grade.to_numpy()
    ci = lambda fn: bootstrap_ci(fn, len(y), strata=gb, seed=SEED)  # noqa: E731
    result = dict(
        status="exploratory supervised track, NOT an LLM, not G1/T30; frozen on train grouped CV, holdout scored once",
        holdout=dict(n=len(y), per_grade=pd.Series(gb).value_counts().to_dict(), weights=hold.groupby("grade").weight.first().to_dict(),
                     source="GUIDE_Test.csv incidents excluding the published 1,200", metric="weighted macro-F1, TP vs FP+BP"),
        boosted=dict(config=cfg, threshold=thr, weighted_macro_f1_ci95=ci(lambda i: macro_f1(y[i], pg[i], w[i])),
                     unweighted_macro_f1=weighted_f1(y, pg, np.ones(len(y))),
                     recall_by_grade={g: float(pg[gb == g].mean()) for g in GRADES}, frozen_cv=frozen["chosen"]["cv_weighted_macro_f1"]),
        tfidf_svm=dict(C=frozen["svm"]["C"], weighted_macro_f1_ci95=ci(lambda i: macro_f1(y[i], ps[i], w[i])),
                       recall_by_grade={g: float(ps[gb == g].mean()) for g in GRADES}, frozen_cv=frozen["svm"]["cv_weighted_macro_f1"]),
        delta_boosted_minus_svm_ci95=ci(lambda i: macro_f1(y[i], pg[i], w[i]) - macro_f1(y[i], ps[i], w[i])),
        caveats=dict(holdout_orgs_also_in_train_sample=float(hold.OrgId.isin(train.OrgId).mean()),
                     holdout_text_seen_in_train_sample=float(hold.text.isin(train.text).mean()),
                     target_080_reached=None, target_090_reached=None))
    f = result["boosted"]["weighted_macro_f1_ci95"][0]
    result["caveats"].update(target_080_reached=bool(f >= .80), target_090_reached=bool(f >= .90))
    (OUT / "final.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps(result, indent=2))
    print("features sha", hashlib.sha256(",".join(sorted(vec.feature_names_)).encode()).hexdigest()[:16])


if __name__ == "__main__":
    stage = {"sample": sample, "freeze": freeze, "final": final}.get(sys.argv[1] if len(sys.argv) == 2 else "")
    if stage is None:
        raise SystemExit("Use: sample | freeze | final")
    stage()
