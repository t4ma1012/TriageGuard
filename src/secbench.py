"""SecAlertBench metadata-only review-queue measurement. Aggregate outputs only; payload fields are never read.

freeze    write configs/secbench_protocol.json (split, sample, request hashes) - labels are not used
llm       run local Qwen3 on the frozen sample (resumable); --pilot N times N DEV alerts instead
evaluate  score the frozen policies on the frozen sample -> results/secbench/results.json
"""
import argparse
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.model_selection import GroupKFold, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.svm import LinearSVC

from src.eval.metrics import macro_f1
from src.guide_raid import upper
from src.llm.cache import JsonlCache, cache_key
from src.llm.client import OllamaClient
from src.llm.parse import OUTPUT_SCHEMA
from src.llm.runner import run_items

COMMIT = "42a84889fda912ca432c994924a1ccd4b9df6274"
DATA = Path("data/external/secalertbench/42a84889/secalertbench.json")
SHA256 = "33f95305d1c42f8e615e4f94066119570859dee7eb086dff7c2273536c932ea3"
WORK = Path("data/interim/secbench")  # gitignored: cache and per-alert predictions
PROTOCOL = Path("configs/secbench_protocol.json")
OUT = Path("results/secbench")
SEED, N_SAMPLE, DRAWS = 42, 400, 2000
MODEL = "qwen3:8b"
OPTIONS = dict(temperature=0.0, seed=0, num_ctx=8192, num_thread=8, num_predict=256, think=False)
SYSTEM = Path("configs/prompts/system.txt")
TAUS, RECALLS = (0.90, 0.95), (0.90, 0.95)
SUSPECT = re.compile(r"\$\{|<|://|\.\./|\||`|%[0-9a-fA-F]{2}|[\r\n]")
METHODS = {"GET", "POST", "PUT", "DELETE", "HEAD", "OPTIONS", "PATCH", "CONNECT", "TRACE"}


def features(r):
    """Allowlisted pre-triage metadata under AIT field names. Absent or unrecognised values are omitted, never imputed."""
    out = {}
    for key, src in (("rule.description", "rule_name"), ("data.alert.category", "attack_type")):
        v = str(r.get(src) or "").strip()
        if v and v != "nan":
            out[key] = "unlisted" if SUSPECT.search(v) or len(v) > 100 else v
    stages = re.findall(r"([\w]+):0x[0-9a-fA-F]+", str(r.get("kill_chain_all") or ""))
    if stages:
        out["rule.groups"] = ", ".join(stages)
    if str(r.get("proto")).lower() in ("http", "sip"):
        out["data.proto"] = str(r["proto"]).lower()
    if str(r.get("method")).upper() in METHODS:
        out["data.http.http_method"] = str(r["method"]).upper()
    for key, src, lo, hi in (("data.dstport", "dport", 1, 65535), ("data.http.status", "rsp_status", 100, 599)):
        v = r.get(src)
        if isinstance(v, (int, float)) and lo <= v <= hi:
            out[key] = str(int(v))
    return out


def text(f):
    return "\n".join(f"{k}: {v}" for k, v in f.items())


def template(rule_name):
    """Comparable-rule group: vulnerability ids, bracketed notes, digits and spacing removed."""
    s = re.sub(r"(cve|cnvd|cnnvd)[-_ ]?[\d-]+|[(（\[【][^)）\]】]*[)）\]】]", "", str(rule_name).lower())
    return re.sub(r"[\d\s_\-.]+", "", s) or str(rule_name)


def order(key):
    return hashlib.sha256(f"{SEED}|{key}".encode()).hexdigest()


def split_groups(groups, share=0.5):
    """Label-blind: whole groups go to dev in hash order until dev holds `share` of the rows."""
    size, dev, n = Counter(groups), set(), 0
    for g in sorted(size, key=order):
        if n >= share * len(groups):
            break
        dev.add(g)
        n += size[g]
    return np.array([g in dev for g in groups])


def load():
    raw = DATA.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SHA256:
        raise ValueError("Data checksum mismatch")
    rows = json.loads(raw)
    y = np.array([{"Attack": True, "Non-Attack": False}[r.pop("Label")] for r in rows])
    df = pd.DataFrame(dict(alert_id=[f"sab-{i:05d}" for i in range(len(rows))],
                           group=[template(r["rule_name"]) for r in rows],
                           text=[text(features(r)) for r in rows]))
    df["dev"] = split_groups(df.group.tolist())
    return df, y, rows


def sample_ids(df, n=N_SAMPLE):
    return sorted(sorted(df.alert_id[~df.dev], key=order)[:n])


def messages(row):
    return [{"role": "system", "content": SYSTEM.read_text().strip()},
            {"role": "user", "content": "Alert:\n" + row["text"]}]


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def effective(groups):
    p = np.array(list(Counter(groups).values()), float)
    return dict(rows=int(p.sum()), groups=len(p), effective_groups=float(p.sum() ** 2 / (p ** 2).sum()),
                largest_share=float(p.max() / p.sum()))


def protocol(df):
    ids = sample_ids(df)
    s = df.set_index("alert_id").loc[ids].reset_index()
    return dict(
        status="Frozen before any test-split policy was scored. Aggregate label counts per metadata column had been "
               "viewed during the data audit (rule names are near-deterministic for the label).",
        source=dict(repo="https://github.com/Dxsssu/SecAlertBench", commit=COMMIT, file="secalertbench.json",
                    sha256=SHA256, terms="no LICENSE file at this commit; not redistributed"),
        features=["rule_name", "attack_type", "kill_chain_all (stage names only)", "proto", "method", "dport",
                  "rsp_status"],
        excluded=["Label", "sip", "dip", "sport", "host", "xff", "uri", "parameter", "req_header", "req_body",
                  "rsp_header", "rsp_body"],
        split=dict(unit="rule-name template", seed=SEED, dev=effective(df.group[df.dev]),
                   test=effective(df.group[~df.dev]), group_overlap=len(set(df.group[df.dev]) & set(df.group[~df.dev])),
                   exact_metadata_overlap=len(set(df.text[df.dev]) & set(df.text[~df.dev])),
                   unique_metadata_tuples=int(df.text.nunique())),
        sample=dict(n=len(ids), method="simple random (hash order) of test alerts; no weights, no deduplication",
                    ids_sha256=digest(ids), unique_prompts=int(s.text.nunique()), **effective(s.group)),
        llm=dict(model=MODEL, options=OPTIONS, shots=0, system_prompt=str(SYSTEM),
                 system_sha256=hashlib.sha256(SYSTEM.read_bytes()).hexdigest(),
                 requests_sha256=digest([cache_key(MODEL, messages(r), OUTPUT_SCHEMA, OPTIONS)
                                         for r in s.to_dict("records")]),
                 absent_fields="rule.level is never sent; no GUIDE field or prompt is used; nothing is imputed"),
        decisions=dict(
            close="predicted not-attack; thresholded: also confidence >= t",
            llm_thresholds=list(TAUS),
            svm="TF-IDF(1,2)+LinearSVC C=1 balanced, refit on dev templates only (target refit, NOT transfer); "
                "no frozen AIT/GUIDE SVM is run because schemas differ",
            svm_recall_points="margin threshold = largest t whose 5-fold template-grouped dev out-of-fold attack "
                              f"recall >= {list(RECALLS)}; review if score >= t",
            agreement="close if SVM default and Qwen3 >= t both say not-attack",
            failure="invalid or missing response goes to human review and is counted",
            interval=f"{DRAWS} bootstrap draws of rule templates, percentile 95%",
            sensitivity="SVM only, separate table: split grouped by exact metadata tuple (rules seen in dev)"),
    )


def recall_threshold(scores, y, target):
    pos = np.sort(scores[y])[::-1]
    return float(pos[int(np.ceil(target * len(pos) - 1e-9)) - 1])


def fit_svm(df, y, group):
    """Fit on df.dev; return test-capable scores and the recall operating points from grouped OOF dev scores."""
    model = make_pipeline(TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True),
                          LinearSVC(C=1.0, class_weight="balanced", random_state=SEED))
    dev = df.dev.to_numpy()
    oof = cross_val_predict(model, df.text[dev], y[dev], groups=group[dev], cv=GroupKFold(5),
                            method="decision_function")
    points = {r: recall_threshold(oof, y[dev], r) for r in RECALLS}
    return model.fit(df.text[dev], y[dev]).decision_function(df.text), points


def policies(svm, points, pred=None):
    """Policy -> closed mask. pred: DataFrame aligned with svm (is_true_positive, confidence, source)."""
    out = {"always_review": np.zeros(len(svm), bool), "svm_default": svm < 0}
    out |= {f"svm_recall_{r:.2f}": svm < t for r, t in points.items()}
    if pred is not None:
        no = ((pred.source == "llm") & (pred.is_true_positive == False)).to_numpy()  # noqa: E712
        conf = pred.confidence.to_numpy(float)
        out["qwen3_default"] = no
        for t in TAUS:
            out[f"qwen3_{t:.2f}"] = no & (conf >= t)
            out[f"agreement_{t:.2f}"] = no & (conf >= t) & (svm < 0)
    return out


def measure(y, closed, groups):
    """closed = predicted not-attack; everything else is reviewed."""
    codes, names = pd.factorize(groups, sort=True)
    rng = np.random.default_rng(SEED)
    boot = {p: [] for p in closed}
    for _ in range(DRAWS):
        m = np.bincount(rng.integers(len(names), size=len(names)), minlength=len(names))[codes]
        for p, c in closed.items():
            a = m[y].sum()
            boot[p].append((m[c].sum() / m.sum(), m[~c & y].sum() / a if a else np.nan,
                            macro_f1(y, ~c, w=m, labels=[False, True])))
    out = {}
    for p, c in closed.items():
        attacks, missed = int(y.sum()), int((c & y).sum())
        hit = pd.Series(c[y]).groupby(groups[y]).any()
        ci = np.nanpercentile(boot[p], [2.5, 97.5], axis=0).T.round(4).tolist()
        out[p] = dict(n=len(y), closed=int(c.sum()), coverage=float(c.mean()), reviewed=int((~c).sum()),
                      attacks=attacks, attacks_closed=missed, false_closure_rate=missed / attacks,
                      attack_recall=1 - missed / attacks, macro_f1=float(macro_f1(y, ~c, labels=[False, True])),
                      coverage_ci95=ci[0], attack_recall_ci95=ci[1], macro_f1_ci95=ci[2],
                      attack_templates=len(hit), attack_templates_with_miss=int(hit.sum()),
                      upper95_template_any_miss=upper(int(hit.sum()), len(hit), 0.05))
    return out


def run_llm(df, ids, name):
    WORK.mkdir(parents=True, exist_ok=True)
    items = df.set_index("alert_id").loc[ids].reset_index().to_dict("records")
    return run_items(items, messages, OllamaClient(), JsonlCache(WORK / "cache.jsonl"), MODEL, OPTIONS,
                     OUTPUT_SCHEMA, lambda _: dict(is_true_positive=True, priority="medium", confidence=0.5),
                     WORK / f"{name}.jsonl")


def evaluate(df, y, rows):
    frozen = json.loads(PROTOCOL.read_text())
    if frozen != json.loads(json.dumps(protocol(df))):
        raise ValueError("Protocol, sample or prompt changed since freeze")
    ids = sample_ids(df)
    pred = pd.read_json(WORK / "test.jsonl", lines=True).set_index("alert_id").reindex(ids)
    if pred.source.isna().any():
        raise ValueError(f"LLM run incomplete: {int(pred.source.isna().sum())} alerts missing")
    at = df.alert_id.isin(ids).to_numpy()
    test = (~df.dev).to_numpy()
    svm, points = fit_svm(df, y, df.group.to_numpy())
    result = dict(
        protocol_sha256=hashlib.sha256(PROTOCOL.read_bytes()).hexdigest(),
        sample=measure(y[at], policies(svm[at], points, pred.reset_index()), df.group[at].to_numpy()),
        svm_full_test=measure(y[test], policies(svm[test], points), df.group[test].to_numpy()),
        svm_points=points,
        llm=dict(n=len(pred), valid=int((pred.source == "llm").sum()),
                 failed_to_review=int((pred.source != "llm").sum()), valid_first=int(pred.valid_first.sum()),
                 confidence_counts={str(k): int(v) for k, v in pred.confidence.value_counts().sort_index().items()},
                 wall_s_total=float(pred.wall_s.sum()), wall_s_median=float(pred.wall_s.median())),
    )
    # sensitivity: rules may be shared between dev and test, identical metadata may not
    seen = df.assign(dev=split_groups(df.text.tolist()))
    s2, p2 = fit_svm(seen, y, seen.text.to_numpy())
    t2 = (~seen.dev).to_numpy()
    result["sensitivity_seen_rules_svm"] = measure(y[t2], policies(s2[t2], p2), seen.group[t2].to_numpy())

    both = pd.DataFrame(dict(t=df.text, y=y)).groupby("t").y
    mixed = both.transform("nunique") > 1
    drop = ["host", "uri", "parameter", "req_header", "req_body", "rsp_header", "rsp_body", "xff"]
    audit = dict(rows=len(df), attack=int(y.sum()), attack_dev=int(y[df.dev].sum()), attack_test=int(y[test].sum()),
                 rule_names=len({r["rule_name"] for r in rows}), templates=int(df.group.nunique()),
                 rows_in_single_label_rule=int(pd.Series(y).groupby([r["rule_name"] for r in rows])
                                               .transform("nunique").eq(1).sum()),
                 unique_metadata_tuples=int(df.text.nunique()), rows_in_mixed_label_tuples=int(mixed.sum()),
                 nonempty_dropped_fields={c: int(sum(str(r.get(c) or "").strip() not in ("", "nan") for r in rows))
                                          for c in drop},
                 sanitised_to_unlisted=int(df.text.str.contains(": unlisted").sum()))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "audit.json").write_text(json.dumps(audit, indent=2) + "\n")
    (OUT / "results.json").write_text(json.dumps(result, indent=2) + "\n")
    for k in ("sample", "svm_full_test", "sensitivity_seen_rules_svm"):
        print(k)
        print(pd.DataFrame(result[k]).T[["n", "closed", "coverage", "attacks_closed", "attacks", "macro_f1"]])
    print(result["llm"], audit, sep="\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("cmd", choices=["freeze", "llm", "evaluate"])
    ap.add_argument("--pilot", type=int, help="llm: time this many DEV alerts")
    a = ap.parse_args()
    df, y, rows = load()
    if a.cmd == "freeze":
        if PROTOCOL.exists():
            raise SystemExit(f"{PROTOCOL} already frozen")
        PROTOCOL.write_text(json.dumps(protocol(df), indent=2) + "\n")
        print(PROTOCOL.read_text())
    elif a.cmd == "llm":
        if a.pilot:
            out = run_llm(df, sorted(df.alert_id[df.dev], key=order)[:a.pilot], "pilot")
            print([round(r["wall_s"], 1) for r in out], [r["source"] for r in out])
        else:
            if json.loads(PROTOCOL.read_text()) != json.loads(json.dumps(protocol(df))):
                raise SystemExit("Protocol, sample or prompt changed since freeze")
            print(len(run_llm(df, sample_ids(df), "test")), "done")
    else:
        evaluate(df, y, rows)


if __name__ == "__main__":
    main()
