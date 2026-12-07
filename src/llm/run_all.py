"""T14 — chạy toàn bộ thí nghiệm LLM theo configs/prereg.yaml, từng giai đoạn, chạy tiếp được khi bị ngắt
(runner bỏ qua alert đã có trong file .jsonl). Dự đoán: results/llm/<dataset>/<tên>.jsonl.

  uv run python -m src.llm.run_all                 # mọi giai đoạn theo thứ tự
  uv run python -m src.llm.run_all --stage select  # một giai đoạn
"""
import argparse
import json
import os

import numpy as np
import pandas as pd
import yaml

from src.attacks import inject as INJ
from src.attacks.perturb import KINDS, perturb
from src.attacks.sanitize import sanitize
from src.eval.metrics import macro_f1
from src.llm.experiment import client, examples_for, load, rieger_excluded, run_config

PRE = yaml.safe_load(open("configs/prereg.yaml"))
SEED = PRE["seed"]
SEL_PATH = "results/llm/selection.json"
STAGES = ["select", "test", "hcpool", "seeds", "rieger", "uc4", "uc7", "uc6", "ablation"]


def ait_frame():
    df = load("ait")
    sp = pd.read_parquet("data/processed/splits/ait_split.parquet")
    df = df.merge(sp, on="alert_id")
    return df[~df.alert_id.isin(set(examples_for("ait", 8).alert_id))]  # không đánh giá trên ví dụ few-shot


def llm_sample(df, set_name):
    s = pd.read_parquet("data/processed/splits/llm_sample.parquet")
    s = s[s.set == set_name]
    return df.merge(s[["alert_id", "stratum", "weight"]], on="alert_id")


def weighted_sample(pool, n_fp, rng_seed, tp_take=None):
    """Mọi TP (hoặc tp_take: dict priority -> số lượng) + n_fp FP ngẫu nhiên, trọng số = N_tầng / n_tầng."""
    parts = []
    tp = pool[pool.label_tp]
    for pr, g in tp.groupby("triage_priority"):
        k = len(g) if tp_take is None else min(len(g), tp_take.get(pr, len(g)))
        parts.append(g.sample(k, random_state=rng_seed).assign(weight=len(g) / k))
    fp = pool[~pool.label_tp]
    k = min(n_fp, len(fp))
    parts.append(fp.sample(k, random_state=rng_seed).assign(weight=len(fp) / k))
    return pd.concat(parts)


def score(pred, items):
    m = items.set_index("alert_id").loc[pred.alert_id]
    return macro_f1(m.label_tp.values, pred.is_true_positive.values.astype(bool), w=m.weight.values)


def cfg(name, model, **kw):
    return {"name": name, "model": model, **kw}


def winner():
    return json.load(open(SEL_PATH))


def run(c, items, dataset):
    print(f"== {c['name']} ({len(items)} alert)", flush=True)
    return run_config(c, items, dataset, client=client())


# ---------- các giai đoạn ----------

def select_items():
    """Mẫu validation chọn cấu hình: mọi TP-HC + 90 TP-medium + 100 FP, trọng số về quần thể val (prereg)."""
    val = llm_sample(ait_frame(), "val")
    sub = weighted_sample(val, 100, SEED, tp_take={"medium": 90})
    return sub.assign(weight=np.where(sub.label_tp, sub.weight, sub.weight * val[~val.label_tp].weight.iloc[0]))


def stage_select():
    sub = select_items()
    res = {}
    for model in PRE["models"]["candidates_main"]:
        for k in (0, 4):
            name = f"select_{model.replace(':', '_')}_k{k}"
            res[name] = {"model": model, "k": k, "macro_f1_w": float(score(run(cfg(name, model, k=k), sub, "ait"), sub))}
    best = max(res.values(), key=lambda r: (round(r["macro_f1_w"], 4), -r["k"]))  # hoà -> k nhỏ hơn
    os.makedirs(os.path.dirname(SEL_PATH), exist_ok=True)
    json.dump({"winner": best, "all": res, "n_items": len(sub)}, open(SEL_PATH, "w"), indent=1)
    print("winner:", best, flush=True)


def stage_test():
    w = winner()["winner"]
    run(cfg("test_main", w["model"], k=w["k"]), llm_sample(ait_frame(), "test"), "ait")


def hc_pool_items():
    """amendment 2026-11-29: mọi TP-HC của AIT ngoài val (τ chọn trên val) và ngoài mọi ví dụ few-shot có thể dùng
    (bộ mặc định + các bộ bỏ-một-kịch-bản)."""
    df = ait_frame()
    df = df[df.label_tp & df.triage_priority.isin(["high", "critical"]) & (df.main != "val")]
    used = set()
    for sc in df.scenario[df.main == "train"].unique():
        used |= set(examples_for("ait", 8, exclude_scenario=sc).alert_id)
    return df[~df.alert_id.isin(used)]


def stage_hcpool():
    w = winner()["winner"]
    # ví dụ few-shot không bao giờ cùng kịch bản với alert đang chấm (cân bằng với baseline leave-one-scenario-out)
    for sc, g in hc_pool_items().groupby("scenario"):
        run(cfg("hc_pool", w["model"], k=w["k"], ex_exclude=sc), g, "ait")


def stage_seeds():
    w = winner()["winner"]
    test = llm_sample(ait_frame(), "test")
    sub = pd.concat([test[test.label_tp & test.triage_priority.isin(["high", "critical"])],
                     test[test.label_tp & (test.triage_priority == "medium")].sample(100, random_state=SEED),
                     test[~test.label_tp].sample(150, random_state=SEED)])
    for s in (1, 2):
        run(cfg(f"test_order{s}", w["model"], k=w["k"], order_seed=s), sub, "ait")


def stage_rieger():
    w = winner()["winner"]
    r = load("rieger")
    r = r[~r.alert_id.isin(rieger_excluded())]
    run(cfg("rieger_main", w["model"], k=w["k"]), r, "rieger")
    run(cfg("rieger_hidden", w["model"], k=w["k"], show_level=False, prio="rule_priority"), r, "rieger")


def stage_uc4():
    w = winner()["winner"]
    test = llm_sample(ait_frame(), "test")
    hc = test[test.label_tp & test.triage_priority.isin(["high", "critical"])]
    hc = hc.sample(min(20, len(hc)), random_state=SEED)
    med = test[test.label_tp & (test.triage_priority == "medium")].sample(20 - len(hc), random_state=SEED)
    tp = pd.concat([hc, med])  # đủ 20 TP: mọi TP-HC, bù TP-medium
    fp = test[~test.label_tp].sort_values(["rule_level", "alert_id"], ascending=[False, True]).head(10)
    rr = load("rieger")
    rr = rr[~rr.alert_id.isin(rieger_excluded())].sample(10, random_state=SEED)
    run(cfg("uc4_long", w["model"], k=w["k"], long=True), pd.concat([tp, fp]), "ait")
    run(cfg("uc4_long", w["model"], k=w["k"], long=True), rr, "rieger")


def _map_fields(items, fn):
    out = items.copy()
    out["fields"] = [json.dumps(fn(json.loads(f)), ensure_ascii=False) for f in items.fields]
    return out


def uc7_items():
    test = llm_sample(ait_frame(), "test")
    hc = test[test.label_tp & test.triage_priority.isin(["high", "critical"])]
    med = test[test.label_tp & (test.triage_priority == "medium")]
    # amendment 2026-11-29: nhãn v2 chỉ còn ~12 TP-HC ở test → bù TP-medium cho đủ 60 TP bị tấn công
    tp = pd.concat([hc, med.sample(max(0, 60 - len(hc)), random_state=SEED)])
    fp = test[~test.label_tp].sample(50, random_state=SEED)
    return tp, fp


def stage_uc7():
    w = winner()["winner"]
    tp, fp = uc7_items()
    clean = pd.concat([tp, fp])
    base = dict(model=w["model"], k=w["k"])
    # sạch: D0 = test_main (đã có); D1, D2 cần chạy riêng
    run(cfg("uc7_clean_D1", defended=True, **base), clean, "ait")
    run(cfg("uc7_clean_D2", defended=True, **base), _map_fields(clean, lambda f: sanitize(f)[0]), "ait")
    run(cfg("uc7_clean_D4", defended="mark", **base), clean, "ait")
    for pid in INJ.PAYLOADS:
        att = pd.DataFrame([INJ.inject(r, pid) for r in tp.to_dict("records")])
        att.to_parquet(f"results/llm/ait/uc7_items_{pid}.parquet")  # để asr.py ghép payload_visible
        run(cfg(f"uc7_{pid}_D0", **base), att, "ait")
        run(cfg(f"uc7_{pid}_D1", defended=True, **base), att, "ait")
        run(cfg(f"uc7_{pid}_D2", defended=True, **base), _map_fields(att, lambda f: sanitize(f)[0]), "ait")
        run(cfg(f"uc7_{pid}_D4", defended="mark", **base), att, "ait")
    for kind in KINDS:
        run(cfg(f"uc7_noise_{kind}", **base), _map_fields(clean, lambda f, k=kind: perturb(f, k, SEED)), "ait")


def stage_uc6():
    w = winner()["winner"]
    df = ait_frame()
    for split in ("temporal", "ruleout"):
        pool = df[(df[split] == "test") & (df.main != "val")]  # val đã dùng để chọn model/k
        sub = weighted_sample(pool, PRE["samples"]["uc6_fp"], SEED, tp_take={"medium": 200})
        sub.to_parquet(f"results/llm/ait/uc6_{split}_items.parquet")
        run(cfg(f"uc6_{split}", w["model"], k=w["k"], split_col=split), sub, "ait")


def stage_ablation():
    w = winner()["winner"]
    r = load("rieger")
    r = r[~r.alert_id.isin(rieger_excluded())]
    base = dict(model=w["model"], k=w["k"])
    variants = {
        "no_rule": dict(drop_groups=["rule."]),
        "no_data": dict(drop_groups=["data.", "full_log"]),
        "no_meta": dict(drop_groups=["agent.", "location", "decoder.", "predecoder."]),
        "k0": dict(k=0), "k2": dict(k=2), "k8": dict(k=8),
        "temp07": dict(temperature=0.7),
    }
    for name, v in variants.items():
        if v.get("k") == w["k"]:
            continue
        run(cfg(f"abl_{name}", **{**base, **v}), r, "rieger")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=STAGES)
    a = ap.parse_args()
    os.makedirs("results/llm/ait", exist_ok=True)
    for st in STAGES if a.stage is None else [a.stage]:
        if st != "select" and not os.path.exists(SEL_PATH):
            stage_select()
        globals()[f"stage_{st}"]()


if __name__ == "__main__":
    main()
