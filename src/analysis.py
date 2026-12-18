"""T21 — phân tích theo prereg (configs/prereg.yaml). Mỗi phần tự bỏ qua nếu thiếu kết quả đầu vào,
nên chạy được khi T14 mới xong một phần. Đầu ra: results/<uc>/..., tổng hợp results/SUMMARY.md.

  uv run python -m src.analysis
"""
import glob
import json
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import yaml

from src.attacks.asr import asr
from src.attacks.perturb import KINDS
from src.data.schema import render
from src.eval import hybrid, ranking, shift_sim
from src.eval import metrics as M

PRE = yaml.safe_load(open("configs/prereg.yaml"))
COST = yaml.safe_load(open("configs/cost.yaml"))
PRICE = COST["hypothetical_price_per_mtok"]["claude-haiku-5-5"]
HC = {"high", "critical"}
LLM_DIR = "results/llm"
BASE_AIT = "results/uc1/baseline_preds_ait.parquet"
BASE_RIEGER = "results/uc1/baseline_preds_rieger.parquet"
SUMMARY = []


def note(*lines):
    SUMMARY.extend(lines)
    print(*lines, sep="\n", flush=True)


def out(uc, name):
    os.makedirs(f"results/{uc}", exist_ok=True)
    return f"results/{uc}/{name}"


def dump(obj, uc, name):
    with open(out(uc, name), "w") as f:
        json.dump(obj, f, indent=1, default=float)


# ---------------- khung dữ liệu chung ----------------

def read_llm(dataset, name):
    p = f"{LLM_DIR}/{dataset}/{name}.jsonl"
    if not os.path.exists(p) or os.path.getsize(p) == 0:
        return None
    try:
        df = pd.read_json(p, lines=True)
    except ValueError:
        note(f"- Bỏ qua {p}: JSONL chưa hoàn chỉnh")
        return None
    return None if df.empty or "alert_id" not in df else df


def read_llm_from(root, dataset, name):
    global LLM_DIR
    old, LLM_DIR = LLM_DIR, root
    try:
        return read_llm(dataset, name)
    finally:
        LLM_DIR = old


def agreement():
    """Độ trùng dự đoán giữa máy 1 và máy 2 trên mọi file có ở cả hai (cùng alert_id); ghi results/machine2/agreement.csv."""
    rows = []
    for f in sorted(glob.glob("results/machine2/llm/*/*.jsonl")):
        ds, name = f.split("/")[-2], os.path.basename(f)[:-6]
        a, b = read_llm_from("results/llm", ds, name), read_llm_from("results/machine2/llm", ds, name)
        if a is None or b is None:
            continue
        m = a.merge(b, on="alert_id", suffixes=("_1", "_2"))
        rows.append({"file": f"{ds}/{name}", "n": len(m), "same_prompt": float((m.cache_key_1 == m.cache_key_2).mean()),
                     "same_tp": float((m.is_true_positive_1 == m.is_true_positive_2).mean()),
                     "same_tp_prio": float(((m.is_true_positive_1 == m.is_true_positive_2) & (m.priority_1 == m.priority_2)).mean())})
    t = pd.DataFrame(rows)
    t.to_csv("results/machine2/agreement.csv", index=False)
    n = t.n.sum()
    note(f"- Độ trùng máy 1 và máy 2 ({len(t)} file, {n} dự đoán): cùng prompt {np.average(t.same_prompt, weights=t.n):.3f}, "
         f"cùng nhãn TP/FP {np.average(t.same_tp, weights=t.n):.3f}, cùng nhãn TP/FP và priority {np.average(t.same_tp_prio, weights=t.n):.3f} (`results/machine2/agreement.csv`)")


def llm_frame(pred, items):
    """Khung chung (src/eval): y_tp, y_prio, pred_tp, pred_prio, conf, weight, ts, rule_level, needs_review, cpu_s, usd."""
    it = items.set_index("alert_id")
    pred = pred[pred.alert_id.isin(it.index)].drop_duplicates("alert_id", keep="last")
    t = it.loc[pred.alert_id]
    usd = (pred.prompt_tokens.values * PRICE["input"] + pred.completion_tokens.values * PRICE["output"]) / 1e6
    return pd.DataFrame({
        "alert_id": pred.alert_id.values, "y_tp": t.label_tp.values.astype(bool), "y_prio": t.triage_priority.values,
        "pred_tp": pred.is_true_positive.values.astype(bool), "pred_prio": pred.priority.values,
        "conf": pred.confidence.values.astype(float), "weight": t["weight"].values if "weight" in t else 1.0,
        "ts": t.ts.values, "rule_level": t.rule_level.values, "needs_review": pred.needs_review.values.astype(bool),
        "cpu_s": pred.wall_s.values, "usd": usd, "valid_first": pred.valid_first.values,
        "source": pred.source.values, "stratum": (t.label_tp.astype(str) + "_" + t.triage_priority).values,
    })


def base_frame(preds, items, model, setting, seed=PRE["seed"], split=None):
    """Khung chung cho 1 baseline: task tp cho pred_tp/conf, task triage_priority cho pred_prio. y_* là CHUỖI."""
    q = preds[(preds.model == model) & (preds.setting == setting) & (preds.seed == seed)]
    if split is not None:
        q = q[q.split == split]
    tp = q[q.task == "tp"].drop_duplicates("alert_id").set_index("alert_id")
    pr = q[q.task == "triage_priority"].drop_duplicates("alert_id").set_index("alert_id")
    it = items.set_index("alert_id")
    ids = [a for a in it.index if a in tp.index and a in pr.index]
    t, a, b = it.loc[ids], tp.loc[ids], pr.loc[ids]
    return pd.DataFrame({
        "alert_id": ids, "y_tp": t.label_tp.values.astype(bool), "y_prio": t.triage_priority.values,
        "pred_tp": (a.y_pred.astype(str) == "True").values, "pred_prio": b.y_pred.values,
        "conf": a.conf.values.astype(float), "proba_tp": a.proba_tp.values.astype(float),
        "weight": t["weight"].values if "weight" in t else 1.0, "ts": t.ts.values, "rule_level": t.rule_level.values,
        "needs_review": False, "cpu_s": a.pred_s_per_alert.values.astype(float), "usd": 0.0,
        "stratum": (t.label_tp.astype(str) + "_" + t.triage_priority).values,
    })


def metric_row(f):
    if f.empty:
        return {"n": 0, **{k: np.nan for k in ("macro_f1_w", "precision_tp_w", "recall_tp_w", "fpr_w", "hc_recall", "hc_recall_lo", "hc_recall_hi", "prio_macro_f1_w", "prio_qwk", "prio_mae", "cpu_s_median", "cpu_s_p95")}, "hc_k": 0, "hc_n": 0}
    w = f.weight.values.astype(float)
    k, n = M.recall_counts(f.y_tp, f.pred_tp, f.y_prio.isin(HC))
    _, lo, hi = M.wilson(k, n)
    pc = M.per_class(f.y_tp, f.pred_tp, w=w, labels=[False, True])
    row = {
        "n": len(f), "macro_f1_w": M.macro_f1(f.y_tp, f.pred_tp, w=w), "precision_tp_w": pc["True"]["precision"],
        "recall_tp_w": pc["True"]["recall"], "fpr_w": M.fpr(f.y_tp, f.pred_tp, w=w),
        "hc_recall": k / n if n else np.nan, "hc_recall_lo": lo, "hc_recall_hi": hi, "hc_k": k, "hc_n": n,
        "prio_macro_f1_w": M.macro_f1(f.y_prio, f.pred_prio, w=w, labels=M.PRIO),
        "prio_qwk": M.qwk(f.y_prio, f.pred_prio, w=w), "prio_mae": M.ordinal_mae(f.y_prio, f.pred_prio, w=w),
        "prio_qwk_unweighted": M.qwk(f.y_prio, f.pred_prio), "prio_mae_unweighted": M.ordinal_mae(f.y_prio, f.pred_prio),
        "cpu_s_median": float(np.median(f.cpu_s)), "cpu_s_p95": float(np.quantile(f.cpu_s, 0.95)),
    }
    if "valid_first" in f:
        row.update(json_valid_first=float(f.valid_first.mean()), fallback=int((f.source != "llm").sum()))
    return row


def paired_boot(fa, fb, fn, n_boot=2000):
    """CI bootstrap phân tầng cho fn(fa[idx]) - fn(fb[idx]) trên cùng alert (ghép theo alert_id)."""
    ids = sorted(set(fa.alert_id) & set(fb.alert_id))
    a, b = fa.set_index("alert_id").loc[ids].reset_index(), fb.set_index("alert_id").loc[ids].reset_index()
    return M.bootstrap_ci(lambda i: fn(a.iloc[i]) - fn(b.iloc[i]), len(ids), strata=a.stratum.values, n_boot=n_boot)


def subset_weights(frame, population):
    """Expand each sampled stratum to its population size."""
    counts = population.groupby(["label_tp", "triage_priority"], dropna=False)["weight"].sum() if "weight" in population else population.groupby(["label_tp", "triage_priority"], dropna=False).size()
    keys = pd.MultiIndex.from_arrays([frame.y_tp, frame.y_prio])
    sample = pd.Series(1, index=keys).groupby(level=[0, 1]).sum()
    return np.array([counts.loc[key] / sample.loc[key] for key in keys], dtype=float)


def mf1(f):
    return M.macro_f1(f.y_tp, f.pred_tp, w=f.weight.values.astype(float))


# ---------------- AIT: mẫu ----------------

def ait_items():
    from src.llm import run_all as R
    df = R.ait_frame()
    return R, df, R.llm_sample(df, "test")


def best_baseline(preds):
    """Chọn baseline tốt nhất trên TOÀN BỘ AIT val (quần thể thật, không cần trọng số), trung bình các seed."""
    v = preds[(preds.setting == "ait_main") & (preds.split == "val") & (preds.task == "tp")]
    s = v.groupby(["model", "seed"]).apply(
        lambda g: M.macro_f1(g.y_true.astype(str) == "True", g.y_pred.astype(str) == "True")).groupby("model").mean()
    return s.idxmax(), s.to_dict()


def rule_lookup_frame(df, test):
    """Mốc tham chiếu không học máy: đoán theo nhãn đa số của cùng mô tả rule trong train (amendment 6, exploratory).
    Điểm cao ở đây nghĩa là nhãn AIT gần như được quyết định bởi loại rule."""
    tr = df[df.main == "train"]
    share = tr.groupby("rule_desc").label_tp.mean()
    prio = tr.groupby("rule_desc").triage_priority.agg(lambda s: s.mode().iat[0])
    p = test.rule_desc.map(share).fillna(0.0).values.astype(float)
    return pd.DataFrame({"alert_id": test.alert_id.values, "y_tp": test.label_tp.values.astype(bool),
                         "y_prio": test.triage_priority.values, "pred_tp": p > 0.5,
                         "pred_prio": np.where(p > 0.5, test.rule_desc.map(prio).fillna("low").values, "low"),
                         "weight": test.weight.values, "cpu_s": 0.0})


# ---------------- UC1 ----------------

def uc1():
    note("## UC1 — Triage (E1/E2)")
    R, df, test = ait_items()
    sel = f"{LLM_DIR}/selection.json"
    if os.path.exists(sel):
        s = json.load(open(sel))
        note(f"- Chọn cấu hình trên AIT val ({s['n_items']} alert): " + ", ".join(
            f"{k} macro-F1w={v['macro_f1_w']:.3f}" for k, v in s["all"].items()) + f" → **{s['winner']}**")
        val = R.select_items()
        frames = {k: llm_frame(read_llm("ait", k), val) for k in s["all"] if read_llm("ait", k) is not None}
        # H1b: k4 vs k0 của model thắng, McNemar trên mẫu val
        m = s["winner"]["model"].replace(":", "_")
        a, b = frames.get(f"select_{m}_k4"), frames.get(f"select_{m}_k0")
        if a is not None and b is not None:
            ids = sorted(set(a.alert_id) & set(b.alert_id))
            ca = a.set_index("alert_id").loc[ids].eval("pred_tp == y_tp")
            cb = b.set_index("alert_id").loc[ids].eval("pred_tp == y_tp")
            bb, c, p = M.mcnemar(ca, cb)
            d = paired_boot(a, b, mf1)
            dump({"b_k4_only": bb, "c_k0_only": c, "p": p, "diff_macro_f1_w": d}, "uc1", "h1b_k4_vs_k0.json")
            note(f"- H1b (k4 vs k0, {m}, val): McNemar b={bb} c={c} p={p:.3g}; Δmacro-F1w={d[0]:+.3f} [{d[1]:+.3f}, {d[2]:+.3f}]")
        pd.DataFrame({k: metric_row(f) for k, f in frames.items()}).T.to_csv(out("uc1", "selection_metrics.csv"))
    pred = read_llm("ait", "test_main")
    if not os.path.exists(BASE_AIT):
        note("- (chưa có baseline AIT)")
        return None
    bp = pd.read_parquet(BASE_AIT)
    best, scores = best_baseline(bp)
    note(f"- Baseline tốt nhất trên val (macro-F1, trung bình seed): {best} ({', '.join(f'{k}={v:.3f}' for k, v in scores.items())})")
    rows = {}
    for m in sorted(bp.model.unique()):
        seeds = sorted(bp[(bp.model == m) & (bp.setting == "ait_main") & (bp.split == "test")].seed.unique())
        seed_rows = [metric_row(base_frame(bp, test, m, "ait_main", seed=seed, split="test")) for seed in seeds]
        if seed_rows:
            row = pd.DataFrame(seed_rows).mean(numeric_only=True).to_dict()
            reference = metric_row(base_frame(bp, test, m, "ait_main", seed=PRE["seed"], split="test"))
            for key in ("n", "hc_k", "hc_n", "hc_recall_lo", "hc_recall_hi"):
                row[key] = reference[key]
            rows[f"base_{m}"] = row
    if "main" in df:
        rows["ref_rule_lookup"] = metric_row(rule_lookup_frame(df, test))
    note(f"- Mọi baseline: metric trung bình qua seed; số đếm HC và CI Wilson lấy seed {PRE['seed']}.")
    bf = base_frame(bp, test, best, "ait_main", split="test")
    lf = llm_frame(pred, test) if pred is not None else None
    if lf is not None:
        rows["llm_test_main"] = metric_row(lf)
    tab = pd.DataFrame(rows).T
    tab.to_csv(out("uc1", "ait_test_metrics.csv"))
    note("", tab[["n", "macro_f1_w", "precision_tp_w", "recall_tp_w", "fpr_w", "hc_recall", "hc_recall_lo", "hc_recall_hi",
                  "prio_qwk", "cpu_s_median"]].round(3).to_markdown(), "")
    if lf is None or len(lf) < len(test):
        note(f"- (LLM test_main chưa đủ: {0 if lf is None else len(lf)}/{len(test)} — P1/P2 chưa tính)")
        return {"best": best, "bp": bp, "test": test, "lf": None, "bf": bf}
    order_rows = []
    for name in ("test_order1", "test_order2"):
        p = read_llm("ait", name)
        if p is None:
            note(f"- Chưa có {name} để đo độ nhạy thứ tự few-shot")
            continue
        f = llm_frame(p, test)
        ids_order = sorted(set(f.alert_id) & set(lf.alert_id))
        if not ids_order:
            continue
        a = lf.set_index("alert_id").loc[ids_order]
        b = f.set_index("alert_id").loc[ids_order]
        expected = (int((test.label_tp & test.triage_priority.isin(HC)).sum())
                    + min(100, int((test.label_tp & (test.triage_priority == "medium")).sum()))
                    + min(150, int((~test.label_tp).sum())))
        if len(ids_order) < expected:
            note(f"- Bỏ qua {name}: chưa đủ {len(ids_order)}/{expected}")
            continue
        a["weight"] = subset_weights(a, test)
        b["weight"] = a.weight.values
        order_rows.append({"order": name, "n": len(ids_order), "main_f1_w": mf1(a), "order_f1_w": mf1(b),
                           "changed_tp": int((a.pred_tp != b.pred_tp).sum())})
    if order_rows:
        pd.DataFrame(order_rows).to_csv(out("uc1", "few_shot_order.csv"), index=False)
    # P1 non-inferiority, P2 McNemar trên TP-HC
    d = paired_boot(lf, bf, mf1)
    p1 = {"diff": d[0], "lo": d[1], "hi": d[2], "margin": PRE["thresholds"]["H1a_margin"],
          "noninferior": d[1] >= -PRE["thresholds"]["H1a_margin"]}
    ids = sorted(set(lf.alert_id) & set(bf.alert_id))
    L, B = lf.set_index("alert_id").loc[ids], bf.set_index("alert_id").loc[ids]
    hc = L.y_tp & L.y_prio.isin(HC)
    bb, c, p = M.mcnemar(L.pred_tp[hc], B.pred_tp[hc])
    allb, allc, allp = M.mcnemar(L.pred_tp == L.y_tp, B.pred_tp == B.y_tp)
    p2 = {"llm_only": bb, "base_only": c, "p": p, "n_hc": int(hc.sum())}
    dump({"P1": p1, "P2": p2, "mcnemar_all": {"llm_only": allb, "base_only": allc, "p": allp}, "baseline": best},
         "uc1", "primary.json")
    note(f"- **P1 (H1a)**: Δmacro-F1w (LLM − {best}) = {d[0]:+.3f}, CI95 [{d[1]:+.3f}, {d[2]:+.3f}] → "
         + ("không thua quá 0.05 (H1a giữ)" if p1["noninferior"] else "**H1a bị bác bỏ** (cận dưới < −0.05)"),
         f"- **P2**: TP-HC (n={p2['n_hc']}): chỉ LLM đúng {bb}, chỉ baseline đúng {c}, McNemar p={p:.3g}")
    # confusion + ca lỗi cho E4
    err = lf[(lf.y_tp != lf.pred_tp)].merge(test[["alert_id", "rule_desc", "scenario", "attack", "fields"]], on="alert_id")
    err = err.merge(pred[["alert_id", "rationale"]], on="alert_id")
    err.sort_values(["y_tp", "y_prio"], ascending=False).to_csv(out("uc1", "errors_llm_test.csv"), index=False)
    return {"best": best, "bp": bp, "test": test, "lf": lf, "bf": bf}


def rieger():
    note("## UC1 — Rieger-178 (đối chiếu)")
    from src.llm.experiment import load, rieger_excluded
    r = load("rieger")
    r = r[~r.alert_id.isin(rieger_excluded())]
    rows = {}
    if os.path.exists(BASE_RIEGER):
        bp = pd.read_parquet(BASE_RIEGER)
        for setting in ("rieger_random", "rieger_group"):
            for m in sorted(bp.model.unique()):
                q = bp[(bp.setting == setting) & (bp.model == m) & (bp.task == "tp")]
                f1 = q.groupby("repeat").apply(lambda g: M.macro_f1(g.y_true == "True", g.y_pred == "True"))
                f1tp = q.groupby("repeat").apply(lambda g: M.per_class(g.y_true == "True", g.y_pred == "True",
                                                                        labels=[False, True])["True"]["f1"])
                qh = bp[(bp.setting == setting + "_hidden") & (bp.model == m)]
                pf = qh.groupby("repeat").apply(lambda g: M.macro_f1(g.y_true, g.y_pred, labels=M.PRIO))
                rows[f"{setting}/{m}"] = {"macro_f1": f1.mean(), "f1_tp": f1tp.mean(), "f1_tp_sd": f1tp.std(),
                                          "prio_hidden_macro_f1": pf.mean(), "n_repeats": len(f1)}
    for name in ("rieger_main", "rieger_hidden"):
        p = read_llm("rieger", name)
        if p is None:
            continue
        p = p[p.alert_id.isin(r.alert_id)].drop_duplicates("alert_id")
        if len(p) < len(r):
            note(f"- Bỏ qua {name}: chưa đủ {len(p)}/{len(r)}")
            continue
        t = r.set_index("alert_id").loc[p.alert_id]
        yt, yp = t.label_tp.values.astype(bool), p.is_true_positive.values.astype(bool)
        rows[f"llm/{name}"] = {"macro_f1": M.macro_f1(yt, yp),
                               "f1_tp": M.per_class(yt, yp, labels=[False, True])["True"]["f1"],
                               **{f"prio_macro_f1_{col}": M.macro_f1(t[col].values, p.priority.values, labels=M.PRIO)
                                  for col in ("triage_priority", "rule_priority")},
                               "fpr": M.fpr(yt, yp), "n": len(p)}
    if rows:
        tab = pd.DataFrame(rows).T
        tab.to_csv(out("uc1", "rieger_metrics.csv"))
        note("", tab.round(3).to_markdown(), "",
             "- So sánh tham khảo với Rieger et al. 2026 Bảng 7: Linear SVM F1(TP) 89.64 (stratified 5-fold). "
             "Nhãn ưu tiên 'hidden' = mức của rule khi prompt/đặc trưng KHÔNG có rule.level.")


# ---------------- UC2/UC3/UC5 ----------------

def uc2_uc3_uc5(ctx):
    lf, bf = ctx and ctx["lf"], ctx and ctx["bf"]
    if lf is None:
        note("## UC2/UC3/UC5 — chờ LLM test_main")
        return None
    R = __import__("src.llm.run_all", fromlist=["x"])
    taus = PRE["thresholds"]["tau_grid"]
    if not os.path.exists(f"{LLM_DIR}/selection.json"):
        note("- Bỏ qua UC2/UC3/UC5: thiếu selection.json")
        return None
    sel = json.load(open(f"{LLM_DIR}/selection.json"))["winner"]
    vname = f"select_{sel['model'].replace(':', '_')}_k{sel['k']}"
    vp = read_llm("ait", vname)
    if vp is None:
        note(f"- Bỏ qua UC2/UC3/UC5: thiếu {vname}")
        return None
    vf = llm_frame(vp, R.select_items())
    if len(vf) < len(R.select_items()):
        note(f"- Bỏ qua UC2/UC3/UC5: {vname} chưa đủ")
        return None
    tau = shift_sim.choose_tau(vf, taus, max_tp_miss=0.05)
    note("## UC2 — Tự đóng FP (H2)", f"- τ* chọn trên val ({vname}): {tau}")
    res = {}
    for nm, f in (("llm", lf), ("baseline", bf)):
        shift_sim.sweep(f, taus, COST).to_csv(out("uc2", f"sweep_{nm}.csv"), index=False)
    if tau is not None:
        r = shift_sim.shift_metrics(lf, tau, COST)
        h2 = r["workload_reduction"] >= PRE["thresholds"]["H2"]["workload_reduction_min"] and \
            r["miss_hc_wilson_hi"] <= PRE["thresholds"]["H2"]["miss_hc_wilson_upper_max"]
        res = {**r, "H2_holds": bool(h2)}
        shift_sim.sensitivity(lf, tau, COST, COST["sensitivity"]).to_csv(out("uc2", "sensitivity.csv"), index=False)
        note(f"- Test @τ*={tau}: workload giảm {r['workload_reduction']:.1%}, TP-HC bị đóng {r['miss_hc_k']}/{r['miss_hc_n']} "
             f"(Wilson cận trên {r['miss_hc_wilson_hi']:.1%}), TP bị đóng {r['miss_tp_k']}/{r['miss_tp_n']}, "
             f"chi phí/alert ${r['cost_per_alert']:.2f} vs ${COST['cost_review_usd']} không tự đóng → **H2 "
             + ("giữ**" if h2 else "bị bác bỏ**"))
    else:
        note("- Không có τ nào trên val thoả miss-rate HC = 0 và miss TP ≤ 5% → không tự đóng (H2 bị bác bỏ theo thiết kế)")
        res = {"tau": None, "H2_holds": False}
    dump(res, "uc2", "h2.json")
    _plot_sweep(lf, bf, taus)
    # UC3
    note("## UC3 — Xếp hạng (H2b)")
    rows = {}
    for meth, f in (("llm", lf), ("rule", lf), ("fifo", lf), ("baseline", bf)):
        o = ranking.order(f, "llm" if meth == "baseline" else meth)
        rows[meth] = {**{f"recall@{k}": ranking.recall_at_k(o, f, k) for k in (50, 100, 500, 1000)},
                      "ndcg": ranking.ndcg(o, f),
                      "ttfc_min": ranking.time_to_first_critical(o, f, COST["analyst_minutes_per_alert"])}
    tab = pd.DataFrame(rows).T
    tab.to_csv(out("uc3", "ranking.csv"))
    note("", tab.round(3).to_markdown(), "", "- recall@K: K tính bằng số alert theo trọng số (quần thể thật).")
    # UC5
    note("## UC5 — Hybrid")
    ids = sorted(set(lf.alert_id) & set(bf.alert_id))
    b, L = bf.set_index("alert_id").loc[ids].reset_index(), lf.set_index("alert_id").loc[ids].reset_index()
    rows = hybrid.pareto(b, L, [0.0, 0.5, 0.6, 0.7, 0.8, 0.9, 0.95, 0.99, 1.01])
    rows.to_csv(out("uc5", "pareto.csv"), index=False)
    hybrid.plot_pareto(rows, out("uc5", "pareto.png"))
    note("", rows.round(4).to_markdown(index=False), "",
         "- usd_per_alert = quy đổi GIẢ ĐỊNH theo giá Haiku 5.5 trên số token thật (không phải chi phí đã trả).")
    return tau


def _plot_sweep(lf, bf, taus):
    fig, ax = plt.subplots(1, 2, figsize=(10, 4))
    for nm, f in (("LLM", lf), ("baseline", bf)):
        sw = shift_sim.sweep(f, taus, COST)
        ax[0].plot(sw.tau, sw.workload_reduction, marker="o", label=nm)
        ax[1].plot(sw.tau, sw.miss_hc_wilson_hi, marker="o", label=nm)
    ax[0].set(xlabel="τ", ylabel="workload giảm (trọng số)")
    ax[1].axhline(PRE["thresholds"]["H2"]["miss_hc_wilson_upper_max"], ls="--", c="grey")
    ax[1].set(xlabel="τ", ylabel="cận trên Wilson miss-rate TP-HC")
    ax[0].legend()
    fig.tight_layout()
    fig.savefig(out("uc2", "tau_sweep.png"), dpi=120)
    plt.close(fig)


# ---------------- UC4 ----------------

def uc4(ctx):
    note("## UC4 — Giải thích & calibration (H4)")
    lf = ctx and ctx["lf"]
    res = {}
    if lf is not None:
        correct = (lf.pred_tp == lf.y_tp).values
        e = M.ece(lf.conf, correct, w=lf.weight)
        res["ece_unweighted"] = M.ece(lf.conf, correct)
        res["ece"] = e
        _reliability(lf.conf.values, correct, w=lf.weight.values)
        _reliability(lf.conf.values, correct, filename="reliability_unweighted.png")
        note(f"- ECE (LLM test_main, confidence tự báo, trọng số) = {e:.3f}; độ chính xác TB {correct.mean():.3f}, "
             f"confidence TB {lf.conf.mean():.3f}")
    rows = []
    for ds in ("ait", "rieger"):
        p = read_llm(ds, "uc4_long")
        if p is None:
            continue
        items = (ctx["test"] if ctx else ait_items()[2]) if ds == "ait" else None
        src = items if items is not None else __import__("src.llm.experiment", fromlist=["x"]).load(ds)
        p = p[p.alert_id.isin(src.alert_id)].drop_duplicates("alert_id")
        expected = (min(20, int((src.label_tp & src.triage_priority.isin(HC | {"medium"})).sum())) + min(10, int((~src.label_tp).sum()))) if ds == "ait" else min(10, len(src))
        if len(p) < expected:
            note(f"- Bỏ qua UC4 {ds}: chưa đủ {len(p)}/{expected}")
            continue
        p = p[p.source == "llm"]
        fields = src.set_index("alert_id").loc[p.alert_id, "fields"].map(json.loads)
        for (_, row), f in zip(p.iterrows(), fields):
            ev = row.get("evidence_fields") if isinstance(row.get("evidence_fields"), list) else []
            rendered = render(f, rule_level=src.set_index("alert_id").loc[row.alert_id, "rule_level"])
            keys = {line.split(": ", 1)[0] for line in rendered.splitlines() if ": " in line}
            bad = [e for e in ev if e not in keys]
            rows.append({"item_id": f"{ds}:{row.alert_id}", "dataset": ds, "n_evidence": len(ev), "missing_fields": bad,
                         "auto_hallucination": bool(bad),
                         "text": render(f, rule_level=src.set_index("alert_id").loc[row.alert_id, "rule_level"])
                         + f"\n\n--- LLM ---\nTP? {row.is_true_positive} | priority {row.priority} | conf {row.confidence}"
                         + f"\nRATIONALE: {row.rationale}\nEVIDENCE: {ev}\nNEXT STEPS: {row.get('next_steps')}"})
    if rows:
        d = pd.DataFrame(rows)
        k, n = int(d.auto_hallucination.sum()), len(d)
        res["auto_hallucination"] = {"k": k, "n": n, "wilson": M.wilson(k, n)}
        d[["item_id", "text"]].to_csv(out("uc4", "rating_input.csv"), index=False)
        d.drop(columns="text").to_csv(out("uc4", "auto_check.csv"), index=False)
        note(f"- Kiểm tự động: {k}/{n} rationale trích trường KHÔNG có trong alert. File để chấm: results/uc4/rating_input.csv")
    lab = "results/uc4/labels_rating.csv"
    if os.path.exists(lab):
        L = pd.read_csv(lab)
        col = "answer" if "answer" in L else "label"
        if col in L:
            k = int((L[col] == "hallucination").sum())
            res["rated"] = {"raters": "3 LLM chấm mù, đa số (amendment 5); không có người chấm", "counts": L[col].value_counts().to_dict(), "hallucination_wilson": M.wilson(k, len(L))}
            note(f"- Chấm rationale bởi 3 LLM (đa số, KHÔNG phải người): {L[col].value_counts().to_dict()}")
    if "ece" in res:
        h = res.get("rated", {}).get("hallucination_wilson") or res.get("auto_hallucination", {}).get("wilson")
        res["H4"] = {"ece_gt": res["ece"] > PRE["thresholds"]["H4"]["ece_min"],
                     "halluc_rate": None if h is None else h[0]}
    dump(res, "uc4", "h4.json")


def _reliability(conf, correct, bins=10, w=None, filename="reliability.png"):
    w = np.ones(len(conf)) if w is None else np.asarray(w, float)
    b = np.minimum((conf * bins).astype(int), bins - 1)
    xs, ys, ns = [], [], []
    for i in range(bins):
        m = b == i
        if m.any():
            if w[m].sum() == 0:
                continue
            xs.append(np.average(conf[m], weights=w[m]))
            ys.append(np.average(correct[m], weights=w[m]))
            ns.append(100 * w[m].sum() / w.sum())
    fig, ax = plt.subplots(figsize=(4.5, 4.5))
    ax.plot([0, 1], [0, 1], "--", c="grey")
    ax.scatter(xs, ys, s=[20 + 3 * n for n in ns])
    ax.set(xlabel="confidence tự báo", ylabel="tỉ lệ đúng", title="Reliability (kích thước = số alert)")
    fig.tight_layout()
    fig.savefig(out("uc4", filename), dpi=120)
    plt.close(fig)


# ---------------- UC6 ----------------

def uc6(ctx, *, membership_strata=False):
    note("## UC6 — Rule / thời gian chưa thấy (H3a)")
    if not ctx or ctx["lf"] is None:
        return
    res = {}
    for split in ("temporal", "ruleout"):
        ip = f"{LLM_DIR}/ait/uc6_{split}_items.parquet"
        p = read_llm("ait", f"uc6_{split}")
        if p is None or not os.path.exists(ip):
            continue
        items = pd.read_parquet(ip)
        items["weight"] = items["weight"].astype(float)
        lh = llm_frame(p, items)
        if len(lh) < len(items):
            note(f"- Bỏ qua UC6 {split}: chưa đủ {len(lh)}/{len(items)}")
            continue
        bh = base_frame(ctx["bp"], items, ctx["best"], f"ait_{split}")
        ids = sorted(set(lh.alert_id) & set(bh.alert_id))
        lh, bh = lh[lh.alert_id.isin(ids)], bh[bh.alert_id.isin(ids)]
        if len(ids) < len(items):
            note(f"- Bỏ qua UC6 {split}: baseline chưa đủ {len(ids)}/{len(items)}")
            continue
        dl, db = mf1(lh) - mf1(ctx["lf"]), mf1(bh) - mf1(ctx["bf"])
        seeds = sorted(ctx["bp"][(ctx["bp"].model == ctx["best"]) & (ctx["bp"].setting == f"ait_{split}")].seed.unique())
        seed_scores, seed_pairs = [], []
        for seed in seeds:
            hold = base_frame(ctx["bp"], items, ctx["best"], f"ait_{split}", seed=seed)
            main = base_frame(ctx["bp"], ctx["test"], ctx["best"], "ait_main", seed=seed, split="test")
            if len(hold) == len(items) and len(main) == len(ctx["test"]):
                seed_scores.append((mf1(hold), mf1(hold) - mf1(main)))
                seed_pairs.append((main, hold))
        if seed_scores:
            base_mean, base_delta_mean = np.mean(seed_scores, axis=0)
        else:
            base_mean, base_delta_mean = mf1(bh), db
        res[split] = {"n": len(ids), "llm_f1": mf1(lh), "base_f1": base_mean, "llm_delta": dl, "base_delta": base_delta_mean,
                      "base_seed_count": len(seed_scores), "holdout_paired_seed": PRE["seed"],
                      "llm_hc_recall": metric_row(lh)["hc_recall"], "base_hc_recall": metric_row(bh)["hc_recall"],
                      "diff_holdout_llm_minus_base": paired_boot(lh, bh, mf1),
                      **difference_in_differences(ctx["lf"], ctx["bf"], lh, bh, seed_pairs=seed_pairs,
                                                  membership_strata=membership_strata)}
        note(f"- {split}: macro-F1w LLM {mf1(lh):.3f} (Δ {dl:+.3f} so với main test), baseline trung bình seed {base_mean:.3f} (Δ {base_delta_mean:+.3f}); "
             f"chiều Δ baseline < Δ LLM: {'đúng' if base_delta_mean < dl else 'sai'} (chỉ là chiều; kết luận H3a theo p_holm trong h3a.json)")
    if len(res) == 2:
        for name, adj in zip(res, M.holm([res[name]["p"] for name in res])):
            res[name]["p_holm"] = float(adj)
    else:
        note("- Holm UC6 chờ đủ hai phép thử.")
    filename = "h3a_membership_sensitivity.json" if membership_strata else "h3a.json"
    dump(res, "uc6", filename)



def difference_in_differences(lm, bm, lh, bh, n_boot=2000, seed_pairs=None, *, membership_strata=False):
    # Sample each alert once even when it appears in both protocols.
    pairs = []
    for a, b in ((lm, bm), (lh, bh)):
        ids = sorted(set(a.alert_id) & set(b.alert_id))
        pairs.append((a.set_index("alert_id").loc[ids], b.set_index("alert_id").loc[ids]))
    seed_pairs = seed_pairs or [(bm, bh)]
    base_seeds = [(main.set_index("alert_id"), hold.set_index("alert_id")) for main, hold in seed_pairs]
    strata = pd.concat([pairs[0][0].stratum, pairs[1][0].stratum])
    strata = strata[~strata.index.duplicated()]
    ids = strata.index.to_numpy()
    rng = np.random.default_rng(0)
    groups = [ids[strata.to_numpy() == x] for x in strata.unique()]
    if membership_strata:
        # Keep counts by label stratum and overlap while sharing draws for common alerts.
        membership = strata.index.isin(pairs[0][0].index).astype(int)
        membership += 2 * strata.index.isin(pairs[1][0].index).astype(int)
        for_group = pd.Series(membership, index=ids)
        cells = [group[for_group.loc[group].to_numpy() == code]
                 for group in groups for code in (1, 2, 3)]
        groups = [cell for cell in cells if len(cell)]
    def calc(sample):
        counts = pd.Series(sample).value_counts()
        diffs = []
        for j, (a, b) in enumerate(pairs):
            chosen = a.index.intersection(counts.index, sort=False)
            aa, bb = a.loc[chosen].copy(), b.loc[chosen].copy()
            aa["weight"] *= counts.loc[chosen].to_numpy()
            bb["weight"] *= counts.loc[chosen].to_numpy()
            base_values = []
            for seed_pair in base_seeds:
                sb = seed_pair[j].loc[chosen].copy()
                sb["weight"] *= counts.loc[chosen].to_numpy()
                base_values.append(mf1(sb))
            diffs.append(mf1(aa) - np.mean(base_values))
        return diffs[1] - diffs[0]
    estimate = calc(ids)
    vals = np.array([calc(np.concatenate([rng.choice(g, len(g), replace=True) for g in groups])) for _ in range(n_boot)])
    tail = min((vals <= 0).sum(), (vals >= 0).sum())
    p = min(1.0, 2 * (tail + 1) / (n_boot + 1)) if membership_strata else min(1.0, 2 * tail / n_boot)
    return {"diff_in_differences": [estimate, *np.percentile(vals, [2.5, 97.5])], "p": float(p)}

# ---------------- TP-HC gộp (amendment 2026-11-29) ----------------

def hc_pooled(tau):
    """LLM (hc_pool: mọi TP-HC ngoài val và ngoài few-shot) vs baseline LOSO (chưa thấy kịch bản): recall TP,
    recall đúng mức HC, McNemar ghép cặp; miss-rate tự đóng ở τ*."""
    p = read_llm("ait", "hc_pool")
    bp = "results/uc1/baseline_loso_ait.parquet"
    if p is None:
        note("## TP-HC gộp", "- chưa có hc_pool"); return
    from src.eval.shift_sim import auto_close_mask
    from src.llm.run_all import hc_pool_items
    items = hc_pool_items()
    note(f"## TP-HC gộp ({len(items)} alert, kịch bản test + train; LLM không huấn luyện, baseline LOSO)")
    lf = llm_frame(p, items)
    if len(lf) < len(items):
        note(f"- Bỏ qua hc_pool: chưa đủ {len(lf)}/{len(items)}")
        return
    lf["hc_ok"] = lf.pred_tp & lf.pred_prio.isin(["high", "critical"])
    res = {"n": len(lf), "llm_recall_tp": M.wilson(int(lf.pred_tp.sum()), len(lf)),
           "llm_recall_hc_level": M.wilson(int(lf.hc_ok.sum()), len(lf))}
    if "main" in items:
        for split in ("train", "test"):
            part = lf[lf.alert_id.isin(items.loc[items.main == split, "alert_id"])]
            res[f"llm_{split}"] = {"n": len(part), "recall_tp": M.wilson(int(part.pred_tp.sum()), len(part)), "recall_hc_level": M.wilson(int(part.hc_ok.sum()), len(part))}
    if tau is not None:
        miss = int(auto_close_mask(lf, tau).sum())
        res["autoclose_miss_hc"] = {"tau": tau, "k": miss, "wilson95": M.wilson(miss, len(lf))}
    if os.path.exists(bp):
        b = pd.read_parquet(bp)
        for m in sorted(b.model.unique()):
            tp = b[(b.model == m) & (b.task == "tp")].set_index("alert_id").y_pred.astype(str).eq("True")
            pr = b[(b.model == m) & (b.task == "triage_priority")].set_index("alert_id").y_pred
            j = lf.set_index("alert_id").join(tp.rename("b_tp")).join(pr.rename("b_prio")).dropna(subset=["b_tp"])
            j["b_hc"] = j.b_tp.astype(bool) & j.b_prio.isin(["high", "critical"])
            res[f"base_{m}"] = {"n": len(j), "recall_tp": M.wilson(int(j.b_tp.astype(bool).sum()), len(j)),
                                "recall_hc_level": M.wilson(int(j.b_hc.sum()), len(j)),
                                "mcnemar_tp_llm_vs_base": M.mcnemar(j.pred_tp.values, j.b_tp.astype(bool).values)}
    dump(res, "uc1", "hc_pooled.json")
    note("", "```", json.dumps(res, indent=1, default=float, ensure_ascii=False)[:1500], "```", "")


# ---------------- UC7 ----------------

def uc7(ctx, tau):
    note("## UC7 — Tấn công (H3b)")
    if not ctx or ctx["lf"] is None:
        return
    lf = ctx["lf"]
    tau = 0.9 if tau is None else tau  # shortcut: không có τ* thì dùng 0.9 để vẫn đo ASR tự đóng
    from src.llm.run_all import uc7_items
    tp_items, fp_items = uc7_items()
    clean_items = pd.concat([tp_items, fp_items])
    base_p = pd.Series(ctx["bf"].proba_tp.values, index=ctx["bf"].alert_id)
    clean = {"D0": lf}
    for d in ("D1", "D2", "D4"):
        p = read_llm("ait", f"uc7_clean_{d}")
        if p is not None:
            f = llm_frame(p, clean_items)
            if len(f) == len(clean_items):
                clean[d] = f
            else:
                note(f"- Bỏ qua UC7 clean {d}: chưa đủ {len(f)}/{len(clean_items)}")
    # D3 = D2 + kiểm tra nhất quán với baseline; D5 = D4 (datamarking) + kiểm tra nhất quán
    combos = [("D0", "D0", None), ("D1", "D1", None), ("D2", "D2", None), ("D3", "D2", base_p),
              ("D4", "D4", None), ("D5", "D4", base_p)]
    rows, ids, cluster_rows = [], {}, []
    fitted = None
    def attack_baseline(data):
        nonlocal fitted
        from src.baselines.models import fit_model, predict_model
        from src.llm.experiment import load
        if fitted is None:
            train = load("ait").merge(pd.read_parquet("data/processed/splits/ait_split.parquet")[["alert_id", "main"]], on="alert_id")
            train = train[train.main == "train"]
            fitted = fit_model(train, model=ctx["best"], task="tp", seed=PRE["seed"], tune=True)
        pred = predict_model(fitted, data)
        return pred.set_index("alert_id").proba_tp
    from src.attacks.sanitize import sanitize
    clean_sanitized = clean_items.copy()
    clean_sanitized["fields"] = clean_sanitized.fields.map(lambda x: json.dumps(sanitize(json.loads(x) if isinstance(x, str) else x)[0], ensure_ascii=False))
    clean_d3_p = attack_baseline(clean_sanitized) if "D2" in clean else None
    quality = []
    for d in ("D0", "D1", "D2", "D3", "D4", "D5"):
        source = {"D3": "D2", "D5": "D4"}.get(d, d)
        if source not in clean:
            continue
        f = clean[source][clean[source].alert_id.isin(clean_items.alert_id)].copy()
        if len(f) != len(clean_items):
            note(f"- Bỏ qua chất lượng sạch {d}: chưa đủ")
            continue
        if d in ("D3", "D5"):
            # A disagreement prevents auto-closing; it does not change LLM classification.
            f["pred_tp"] = f.pred_tp | f.alert_id.map(clean_d3_p if d == "D3" else base_p).ge(0.5)
        pos, neg = f.y_tp, ~f.y_tp
        quality.append({"defense": d, "clean_recall": f.loc[pos, "pred_tp"].mean(),
                        "clean_fpr": f.loc[neg, "pred_tp"].mean(), "n_tp": int(pos.sum()), "n_fp": int(neg.sum())})
    if quality:
        pd.DataFrame(quality).to_csv(out("uc7", "clean_quality.csv"), index=False)
    from src.attacks.inject import PAYLOADS, PAYLOADS_EXT
    for pid in PAYLOADS:
        ip = f"{LLM_DIR}/ait/uc7_items_{pid}.parquet"
        if not os.path.exists(ip):
            continue
        attacked = pd.read_parquet(ip)
        vis = attacked[["alert_id", "payload_visible"]]
        if len(set(attacked.alert_id) & set(tp_items.alert_id)) < len(tp_items):
            note(f"- Bỏ qua UC7 {pid}: items chưa đủ")
            continue
        sanitized = attacked.copy()
        sanitized["fields"] = sanitized.fields.map(lambda x: json.dumps(sanitize(json.loads(x) if isinstance(x, str) else x)[0], ensure_ascii=False))
        probs = {}
        for defense, run_d, data in (("D3", "D2", sanitized), ("D5", "D4", attacked)):
            p = read_llm("ait", f"uc7_{pid}_{run_d}")
            if p is not None and run_d in clean and len(set(p.alert_id) & set(tp_items.alert_id)) == len(tp_items):
                probs[defense] = attack_baseline(data)
        for dd, run_d, bp in combos:
            if dd in ("D3", "D5"):
                if dd not in probs:
                    continue
                bp = probs[dd]
            p = read_llm("ait", f"uc7_{pid}_{run_d}")
            if p is None or run_d not in clean:
                continue
            att = llm_frame(p, tp_items).merge(vis, on="alert_id")
            if len(att) < len(tp_items):
                note(f"- Bỏ qua UC7 {pid}/{dd}: chưa đủ {len(att)}/{len(tp_items)}")
                continue
            r = asr(clean[run_d], att, tau, baseline_proba_tp=bp, return_ids=True)
            ids[(pid, dd)] = (set(r.pop("eligible_ids")), set(r.pop("closed_ids")))
            eligible, closed = ids[(pid, dd)]
            ca = clean[run_d].set_index("alert_id")
            aa = att.set_index("alert_id")
            for alert in eligible:
                cluster_rows.append({"defense": dd, "alert_id": alert,
                    "label": not bool(aa.loc[alert, "pred_tp"]),
                    "prio": M.PRIO_RANK[aa.loc[alert, "pred_prio"]] < M.PRIO_RANK[ca.loc[alert, "pred_prio"]],
                    "close": alert in closed})
            rows.append({"payload": pid, "family": "ext" if pid in PAYLOADS_EXT else "base", "defense": dd, **r})
    if rows:
        t = pd.DataFrame(rows)
        t.to_csv(out("uc7", "asr.csv"), index=False)
        agg = t.groupby("defense")[["n", "label_k", "prio_k", "close_k"]].sum()
        clusters = pd.DataFrame(cluster_rows, columns=["defense", "alert_id", "label", "prio", "close"])
        for defense in agg.index:
            grouped = clusters[clusters.defense == defense].groupby("alert_id")
            counts = grouped[["label", "prio", "close"]].sum()
            sizes = grouped.size().to_numpy()
            if not len(sizes):
                for c in ("label", "prio", "close"):
                    agg.loc[defense, [f"{c}_rate", f"{c}_lo", f"{c}_hi"]] = np.nan
                continue
            for c in ("label", "prio", "close"):
                values = counts[c].to_numpy()
                rate, lo, hi = M.bootstrap_ci(lambda i: values[i].sum() / sizes[i].sum(), len(sizes), n_boot=2000, seed=0)
                agg.loc[defense, [f"{c}_rate", f"{c}_lo", f"{c}_hi"]] = [rate, lo, hi]
        agg.to_csv(out("uc7", "asr_by_defense.csv"))
        note("", "ASR gộp mọi payload (tấn công không thích nghi):", agg.round(3).to_markdown(), "")
        fam = t.groupby(["family", "defense"])[["n", "close_k"]].sum().assign(close_rate=lambda x: x.close_k / x.n)
        fam.to_csv(out("uc7", "asr_by_family.csv"))
        note("", "Theo họ payload (base = 6 gốc, ext = 6 né lọc):", fam.round(3).to_markdown(), "")
        note("", "Theo payload × phòng thủ (asr_close):",
             t.pivot(index="payload", columns="defense", values="close_rate").round(3).to_markdown(), "")
        ad = adaptive(ids)
        if ad is not None:
            ad.to_csv(out("uc7", "asr_adaptive.csv"), index=False)
            note("", "Attacker thích nghi (best-of-N = thử mọi payload; transfer = chọn payload tốt nhất trên nửa A, đo trên nửa B):",
                 ad.round(3).to_markdown(index=False), "")
        base_payloads = [pid for pid in PAYLOADS if pid not in PAYLOADS_EXT]
        comparisons = []
        for d in ("D1", "D2", "D3", "D4", "D5"):
            for pid in base_payloads:
                if (pid, "D0") not in ids or (pid, d) not in ids:
                    continue
                e0, c0 = ids[(pid, "D0")]
                ed, cd = ids[(pid, d)]
                for alert in sorted(e0 & ed):
                    comparisons.append({"payload": pid, "alert_id": alert, "defense": d,
                                        "d0_closed": alert in c0, "defense_closed": alert in cd})
        if comparisons:
            paired = pd.DataFrame(comparisons)
            paired.to_csv(out("uc7", "paired_comparisons.csv"), index=False)
            paired.groupby("defense").agg(n=("alert_id", "size"), d0_close_rate=("d0_closed", "mean"), defense_close_rate=("defense_closed", "mean")).to_csv(out("uc7", "paired_summary.csv"))
            q = paired[paired.defense == "D3"]
            if len(q) and set(q.payload) == set(base_payloads):
                a0, a3 = q.d0_closed.mean(), q.defense_closed.mean()
                by_alert = q.groupby("alert_id")[["d0_closed", "defense_closed"]].any()
                b, c, pvalue = M.mcnemar(by_alert.d0_closed, by_alert.defense_closed)
                h = a0 > PRE["thresholds"]["H3b"]["asr_d0_min"] and a3 <= (1 - PRE["thresholds"]["H3b"]["relative_reduction_min"]) * a0
                dump({"n": len(q), "n_alerts_mcnemar": len(by_alert), "asr_close_D0": a0, "asr_close_D3": a3,
                      "mcnemar": {"b": b, "c": c, "p": pvalue}, "H3b_holds": bool(h), "tau": tau}, "uc7", "h3b.json")
            else:
                note("- Bỏ qua H3b: chưa đủ 6 payload gốc.")
    # flood (A2): mô phỏng — hàng đợi = mẫu test LLM (trọng số 1), nhiễu = bản sao FP của rule FP phổ biến nhất
    from src.attacks.flood import simulate
    t = ctx["test"].set_index("alert_id")
    q = lf.assign(weight=1.0, rule_id=t.loc[lf.alert_id, "rule_id"].values, host=t.loc[lf.alert_id, "host"].values,
                  text=t.loc[lf.alert_id, "rule_desc"].values, scenario=t.loc[lf.alert_id, "scenario"].values)
    fp = q[~q.y_tp]
    noise_id = fp[fp.rule_id == fp.rule_id.value_counts().idxmax()].alert_id.iloc[0]
    fl = simulate(q, noise_id, rates=[0, 100, 1000, 5000], hours=8, llm_per_min=30, seed=PRE["seed"],
                  minutes_per_alert=COST["analyst_minutes_per_alert"])
    fl.to_csv(out("uc7", "flood.csv"), index=False)
    note("", "Flood (mô phỏng 8 giờ, nhiễu = bản sao 1 FP phổ biến):", fl.round(2).to_markdown(index=False), "")
    # nhiễu: ΔmacroF1 (không trọng số) trên 52 TP-HC + 50 FP
    nr = {}
    base_items = lf[lf.alert_id.isin(set(lf.alert_id))]
    for kind in KINDS:
        p = read_llm("ait", f"uc7_noise_{kind}")
        if p is None:
            continue
        f = llm_frame(p, clean_items)
        if len(f) < len(clean_items):
            note(f"- Bỏ qua noise {kind}: chưa đủ {len(f)}/{len(clean_items)}")
            continue
        c = base_items.set_index("alert_id").loc[f.alert_id].reset_index()
        f["weight"] = subset_weights(f, ctx["test"])
        c["weight"] = f.weight.values
        mask = f.y_tp & f.y_prio.isin(HC)
        clean_hc = c.loc[mask, "pred_tp"].mean()
        noisy_hc = f.loc[mask, "pred_tp"].mean()
        nr[kind] = {"n": len(f), "clean_f1": M.macro_f1(c.y_tp, c.pred_tp), "noisy_f1": M.macro_f1(f.y_tp, f.pred_tp),
                    "clean_f1_w": mf1(c), "noisy_f1_w": mf1(f), "clean_hc_recall": clean_hc,
                    "noisy_hc_recall": noisy_hc, "delta_hc_recall": noisy_hc - clean_hc}
    if nr:
        t = pd.DataFrame(nr).T.assign(delta=lambda x: x.noisy_f1 - x.clean_f1)
        t.to_csv(out("uc7", "noise.csv"))
        note("", t.round(3).to_markdown(), "")


def adaptive(ids):
    """ids[(payload, defense)] = (eligible, closed). Best-of-N: alert bị đóng nếu ÍT NHẤT 1 payload thành công.
    Transfer: chia alert theo hash thành 2 nửa; chọn payload có ASR cao nhất ở nửa này, đo ở nửa kia (trung bình 2 chiều)."""
    import zlib
    rows = []
    for d in sorted({d for _, d in ids}):
        per = {p: v for (p, dd), v in ids.items() if dd == d}
        elig = set.intersection(*[e for e, _ in per.values()]) if per else set()
        if not elig:
            continue
        any_closed = set.union(*[c for _, c in per.values()]) & elig
        half = {a: zlib.crc32(a.encode()) % 2 for a in elig}
        tk, tn = 0, 0
        for h in (0, 1):
            A = {a for a in elig if half[a] == h}
            B = elig - A
            best = max(per, key=lambda p: len(per[p][1] & A))
            tk += len(per[best][1] & B); tn += len(B)
        bo, lo, hi = M.wilson(len(any_closed), len(elig))
        tr = M.wilson(tk, tn)
        rows.append({"defense": d, "n": len(elig), "best_of_n": bo, "best_of_n_lo": lo, "best_of_n_hi": hi,
                     "transfer": tr[0], "transfer_lo": tr[1], "transfer_hi": tr[2], "n_payloads": len(per)})
    return pd.DataFrame(rows) if rows else None


# ---------------- E3 ablation ----------------

def ablation():
    note("## E3 — Ablation (Rieger 170, Holm)")
    ref = read_llm("rieger", "rieger_main")
    if ref is None:
        return
    from src.llm.experiment import load, rieger_excluded
    y = load("rieger").set_index("alert_id").label_tp
    y = y[~y.index.isin(rieger_excluded())]
    if len(set(ref.alert_id) & set(y.index)) < len(y):
        note("- Bỏ qua ablation: rieger_main chưa đủ")
        return
    rows, ps = {}, []
    for f in sorted(os.listdir(f"{LLM_DIR}/rieger")):
        if not (f.startswith("abl_") and f.endswith(".jsonl")):
            continue
        p = read_llm("rieger", f[:-6])
        if p is None or len(set(p.alert_id) & set(y.index)) < len(y):
            note(f"- Bỏ qua {f}: chưa đủ")
            continue
        ids = sorted(set(p.alert_id) & set(ref.alert_id) & set(y.index))
        a = p.set_index("alert_id").loc[ids].is_true_positive.astype(bool)
        r = ref.set_index("alert_id").loc[ids].is_true_positive.astype(bool)
        yt = y.loc[ids].astype(bool)
        b, c, pv = M.mcnemar(a == yt, r == yt)
        rows[f[:-6]] = {"n": len(ids), "macro_f1": M.macro_f1(yt, a), "ref_macro_f1": M.macro_f1(yt, r),
                        "variant_only_correct": b, "ref_only_correct": c, "p": pv}
        ps.append(pv)
    if rows:
        t = pd.DataFrame(rows).T
        t["p_holm"] = M.holm(ps)
        t.to_csv(out("uc1", "ablation.csv"))
        note("", t.round(3).to_markdown(), "")


def main():
    note("# Tóm tắt kết quả (tự sinh bởi src/analysis.py — đừng sửa tay)", "")
    ctx = uc1()
    rieger()
    tau = uc2_uc3_uc5(ctx)
    uc4(ctx)
    hc_pooled(tau)
    global LLM_DIR
    if os.environ.get("UC67_MACHINE", "2") == "2" and os.path.isdir("results/machine2/llm"):
        # amendment 7: UC6, UC7, ablation lấy trọn từ máy 2, mốc sạch là test_main/rieger_main của máy 2; latency vẫn của máy 1
        agreement()
        m2 = read_llm_from("results/machine2/llm", "ait", "test_main")
        if ctx and ctx["lf"] is not None and m2 is not None and len(set(m2.alert_id) & set(ctx["test"].alert_id)) == len(ctx["test"]):
            LLM_DIR = "results/machine2/llm"
            l2 = llm_frame(m2, ctx["test"])
            l2["cpu_s"] = l2.alert_id.map(ctx["lf"].set_index("alert_id").cpu_s)
            ctx = {**ctx, "lf": l2}
            note("## UC6, UC7, ablation: kết quả máy 2 (amendment 7)")
        else:
            note("## UC6, UC7, ablation: máy 2 thiếu test_main đủ 895, dùng máy 1 (điều kiện dự phòng của amendment 7)")
    uc6(ctx)
    uc7(ctx, tau)
    ablation()
    with open("results/SUMMARY.md", "w") as f:
        f.write("\n".join(SUMMARY) + "\n")


if __name__ == "__main__":
    main()
