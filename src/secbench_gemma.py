"""gemma3:4b on the frozen SecAlertBench alert-5% design: same 400 test ids, 704 calibration rows, four arms, prompt.

Reuses src.secbench_alert5 unchanged (its files are hash-frozen); only model, digest and options differ. Own cache.
freeze    write configs/secbench_gemma_protocol.json before any Gemma answer exists
llm       local Ollama, resumable, test arms first; then resend some cached prompts
evaluate  -> results/secbench_gemma/results.json and data/interim/secbench_gemma/*.csv (row level, local)
"""
import argparse
import json
import tempfile
import time

import numpy as np
import pandas as pd
import requests

from src import secbench as s
from src import secbench_alert5 as a
from src import secbench_followup as f
from src.llm.cache import JsonlCache, cache_key
from src.llm.client import OllamaClient
from src.llm.guide_gemma import MODEL, OPTIONS  # temperature 0, seed 0; as Qwen3 except no `think` field
from src.llm.parse import OUTPUT_SCHEMA
from src.llm.runner import run_items

DIGEST = "68ceab7e468a31c988b44d5a4984a0e21f58c4f7158c6ce29c1804babac38df7"  # registry manifest = earlier GUIDE run
WORK = s.Path("data/interim/secbench_gemma")  # gitignored
PROTOCOL = s.Path("configs/secbench_gemma_protocol.json")
OUT = s.Path("results/secbench_gemma")
API = "http://127.0.0.1:11434/api"
PAIRED = len(a.ARMS) * len(a.RULES) * len(a.METRICS)
CODE = ("src/secbench_gemma.py", "src/secbench_alert5.py", "src/secbench_followup.py", "src/secbench.py",
        "src/llm/runner.py", "src/llm/client.py", "src/llm/parse.py")


def sha(path):
    return s.hashlib.sha256(s.Path(path).read_bytes()).hexdigest()


def key(text):
    return cache_key(MODEL, s.messages({"text": text}), OUTPUT_SCHEMA, OPTIONS)


def protocol(p):
    base = json.loads(a.PROTOCOL.read_text())
    if {n: a.describe(d) for n, d in p.items()} != base["parts"]:
        raise SystemExit("Alert ids or labels differ from the Qwen3 study")
    prompts = {f"{part}_{arm}": sorted({key(t) for t in p[part][arm]}) for part in ("test", "cal") for arm in a.ARMS}
    return dict(
        status="Exploratory second model on an opened benchmark. All Qwen3 and SVM results on these ids are known. Frozen "
               "before any Gemma answer on SecAlertBench existed. Not pooled with GUIDE.",
        base_protocol={str(a.PROTOCOL): sha(a.PROTOCOL)}, base_results={str(a.OUT / "results.json"): sha(a.OUT / "results.json")},
        same_as_base=["ids, labels, templates and multiplicities of test (400) and calibration (704)", "four arms",
                      "system and user prompt, output schema, retries, fallback", "threshold rule and 5% budget",
                      "default contrasts and the Bonferroni family of 32"],
        model=dict(name=MODEL, digest=DIGEST, options=OPTIONS, runtime="local Ollama, CPU",
                   differs_from_qwen3="no `think` field (Gemma 3 has no thinking mode); its chat template places the system "
                                      "prompt inside the first user turn"),
        requests_sha256={f"{part}_{arm}": s.digest([key(t) for t in p[part][arm]]) for part in ("test", "cal") for arm in a.ARMS},
        distinct_prompts=dict(per_arm={k: len(v) for k, v in prompts.items()}, total=len(set().union(*prompts.values()))),
        order="four test arms, then four calibration arms",
        primary="default decision (valid not-attack = close): the four field effects on coverage and Attack closure share, "
                "with intervals adjusted for the same 32 contrasts as Qwen3",
        secondary=["calibrated decision: threshold from Gemma's own 704 calibration rows, per arm; Qwen3 thresholds never used",
                   f"Gemma minus Qwen3 on the same ids, per arm x rule x metric; Bonferroni over {PAIRED}",
                   "Gemma effect minus Qwen3 effect, default rule; Bonferroni over 8"],
        replication_rule="An effect is called replicated only if it has the same sign and its family-adjusted interval excludes 0 "
                         "in both models. Otherwise it is reported as not replicated or inconclusive",
        failure="invalid or missing answer after 3 attempts: review, counted",
        timing="one unscored warm-up request, then wall time of non-cached calls only",
        replay=f"{a.REPLAY} cached prompts resent after the run",
        intervals=dict(unit="rule template, paired", draws=a.DRAWS, seed=s.SEED, conditional_on="thresholds"),
        code_sha256={c: sha(c) for c in CODE})


def installed():
    tags = {m["name"]: m for m in requests.get(f"{API}/tags", timeout=10).json()["models"]}
    if tags.get(MODEL, {}).get("digest") != DIGEST:
        raise SystemExit(f"{MODEL} missing or digest differs: {tags.get(MODEL, {}).get('digest')}")
    return dict(ollama=requests.get(f"{API}/version", timeout=10).json()["version"], digest=DIGEST,
                details=tags[MODEL]["details"])


def infer(d, arm, client, cache, path):
    return run_items(a.items(d, arm), s.messages, client, cache, MODEL, OPTIONS, OUTPUT_SCHEMA, a.fallback, path)


def llm(p):
    env = installed()
    WORK.mkdir(parents=True, exist_ok=True)
    client, cache = OllamaClient(), JsonlCache(WORK / "cache.jsonl")
    log = lambda **k: (WORK / "timing.jsonl").open("a").write(json.dumps(dict(at=time.time(), **k)) + "\n")  # noqa: E731
    warm = client.chat(MODEL, s.messages({"text": "rule.description: warm-up"}), OUTPUT_SCHEMA, OPTIONS)
    loaded = [m for m in requests.get(f"{API}/ps", timeout=10).json()["models"] if m["name"] == MODEL]
    log(event="warm_up", wall_s=warm["wall_s"], load_s=warm["load_s"], size_vram=loaded[0].get("size_vram", 0), **env)
    for part in ("test", "cal"):
        for arm in a.ARMS:
            d = p[part]
            for i in range(0, len(d), 25):
                before, t = len(cache._entries), time.perf_counter()
                infer(d.iloc[i:i + 25], arm, client, cache, WORK / f"{part}_{arm}.jsonl")
                log(event="batch", part=part, arm=arm, rows=len(d.iloc[i:i + 25]), calls=len(cache._entries) - before,
                    wall_s=time.perf_counter() - t)
                print(part, arm, min(i + 25, len(d)), len(d), len(cache._entries), time.strftime("%H:%M:%S"), flush=True)
    if not (WORK / "replay.json").exists():
        rows = []
        for t in [t for arm in ("full", "no_both") for t in sorted(p["test"][arm].unique(), key=s.order)[:a.REPLAY // 2]]:
            now, was = client.chat(MODEL, s.messages({"text": t}), OUTPUT_SCHEMA, OPTIONS)["content"], cache.get(key(t))["content"]
            rows.append(dict(key=key(t), same_text=now == was, same_decision=len(
                {(v["is_true_positive"], v["confidence"]) for v in map(json.loads, (now, was))}) == 1))
        (WORK / "replay.json").write_text(json.dumps(rows, indent=1))
    print("complete", flush=True)


def answers(p):
    """Rebuild every row offline from the cache and compare with the stored rows; count validity and calls."""
    cache, out = JsonlCache(WORK / "cache.jsonl"), {}
    with tempfile.TemporaryDirectory() as tmp:
        for part in ("test", "cal"):
            for arm in a.ARMS:
                d, name = p[part], f"{part}_{arm}"
                got = pd.DataFrame(map(json.loads, open(WORK / f"{name}.jsonl")))
                if got.alert_id.tolist() != d.alert_id.tolist() or got.cache_key.tolist() != [key(t) for t in d[arm]]:
                    raise ValueError(f"{name}: rows incomplete, reordered or from another prompt")
                again = pd.DataFrame(infer(d, arm, None, cache, s.Path(tmp) / name))
                cols = ["is_true_positive", "confidence", "source"]
                if not (again[cols].to_numpy() == got[cols].to_numpy()).all():
                    raise ValueError(f"{name}: stored rows differ from the cached answers")
                out[name] = dict(rows=len(got), distinct_prompts=int(got.cache_key.nunique()),
                                 valid=int((got.source == "llm").sum()), valid_first=int(got.valid_first.sum()),
                                 fallback_to_review=int((got.source != "llm").sum()), attempts=int(got.n_attempts.sum()),
                                 rows_from_cache=int(got.from_cache.sum()),
                                 answers={f"{'attack' if v else 'not_attack'}_{c}": int(n) for (v, c), n in
                                          got.groupby(["is_true_positive", "confidence"]).size().items()})
    v = [e for e in cache._entries.values()]
    wall = np.array([e["wall_s"] for e in v])
    log = [json.loads(x) for x in open(WORK / "timing.jsonl")]
    return out, dict(model_calls_scored=len(v), rows=sum(o["rows"] for o in out.values()),
                     rows_from_cache=sum(o["rows_from_cache"] for o in out.values()),
                     warm_ups=[x for x in log if x["event"] == "warm_up"], replays=a.REPLAY,
                     call_wall_s=dict(total=wall.sum(), median=np.median(wall), p95=np.percentile(wall, 95), max=wall.max()),
                     prompt_tokens_median=float(np.median([e["prompt_tokens"] for e in v])),
                     completion_tokens_median=float(np.median([e["completion_tokens"] for e in v])))


def paired(row, unit, codes, w, alpha):
    """Sum(row*unit)/sum(unit) with rule-template bootstrap intervals; row is a per-alert signed difference."""
    per = lambda v: np.bincount(codes, weights=v, minlength=w.shape[1])  # noqa: E731
    num, den = per(row * unit), per(unit)
    with np.errstate(invalid="ignore", divide="ignore"):
        boot = (w @ num) / (w @ den)
    ci = lambda q: np.nanpercentile(boot, [50 * q, 100 - 50 * q]).round(4).tolist()  # noqa: E731
    return dict(diff=float(num.sum() / den.sum()), alerts=int(round(num.sum())), ci95=ci(.05), ci_family=ci(alpha))


def verdict(x, y):
    out = lambda c: c[0] > 0 or c[1] < 0  # noqa: E731
    if out(x["ci_family"]) and out(y["ci_family"]):
        return "replicated" if x["diff"] * y["diff"] > 0 else "opposite"
    return ("only in qwen3" if out(y["ci_family"]) else "only in gemma3" if out(x["ci_family"]) else "inconclusive in both")


def evaluate(p):
    test, cal = p["test"], p["cal"]
    y, groups = test.y.to_numpy(bool), test.group.to_numpy()
    old = json.loads((a.OUT / "results.json").read_text())
    rows_llm, timing = answers(p)
    closed, closed_cal, calib, loo, rows, qwen_t = {}, {}, {}, {}, [], {}
    for arm in a.ARMS:
        for m, work in (("gemma3", WORK), ("qwen3", a.WORK)):
            sc, st = (f.llm_scores(work / f"{part}_{arm}.jsonl", p[part].alert_id)[0] for part in ("cal", "test"))
            closed[m, "default", arm] = st < np.inf
            closed[m, "calibrated", arm], info = f.calibrate(sc, cal, st, False)
            if m == "qwen3":
                qwen_t[arm] = info == old["calibration"][f"qwen3_{arm}"]
                continue
            t = -np.inf if info["always_review"] else info["threshold"]
            closed_cal[f"{m}_calibrated_{arm}"], closed_cal[f"{m}_default_{arm}"] = sc < t, sc < np.inf
            calib[arm], loo[arm] = info, a.leave_one_out(sc, cal, st, y)
            for part, d, score in (("cal", cal, sc), ("test", test, st)):
                rows.append(pd.DataFrame(dict(
                    part=part, alert_id=d.alert_id, template_id=[s.order(x)[:16] for x in d.group], attack=d.y.astype(int),
                    arm=arm, model=m, score=score, threshold=t, closed_default=(score < np.inf).astype(int),
                    closed_calibrated=(score < t).astype(int))))
    a.MODELS = ("gemma3", "qwen3")  # contrasts() reads this global; FAMILY stays 32 as in the Qwen3 study
    effects = a.contrasts(y, closed, groups)
    same = all(effects[k] == old["effects"][k] for k in effects if k.startswith("qwen3")) and all(qwen_t.values())
    if not same:
        raise ValueError("Recomputed Qwen3 calibration or effects differ from the published file")
    codes, names = pd.factorize(groups, sort=True)
    g = len(names)
    w = np.random.default_rng(s.SEED).multinomial(g, np.full(g, 1 / g), size=a.DRAWS)
    units = dict(zip(a.METRICS, (np.ones(len(y)), y.astype(float))))
    versus = {}
    for rule in a.RULES:
        for arm in a.ARMS:
            x, q = closed["gemma3", rule, arm], closed["qwen3", rule, arm]
            versus[f"{rule}_{arm}"] = {k: paired(x.astype(float) - q, u, codes, w, .05 / PAIRED) for k, u in units.items()} | dict(
                both_closed=int((x & q).sum()), only_gemma3=int((x & ~q).sum()), only_qwen3=int((q & ~x).sum()),
                attack_both=int((x & q & y).sum()), attack_only_gemma3=int((x & ~q & y).sum()), attack_only_qwen3=int((q & ~x & y).sum()))
    gap = {}
    for e, weights in a.EFFECTS.items():
        row = sum(k * (closed["gemma3", "default", arm].astype(float) - closed["qwen3", "default", arm])
                  for k, arm in zip(weights, a.ARMS))
        gap[e] = {k: paired(row, u, codes, w, .05 / (len(a.EFFECTS) * len(a.METRICS))) for k, u in units.items()}
    pd.concat(rows).to_csv(WORK / "decisions.csv", index=False)
    result = dict(
        status="EXPLORATORY; opened benchmark; not pooled with GUIDE", protocol_sha256=sha(PROTOCOL), llm=rows_llm,
        timing=timing, replay=json.loads((WORK / "replay.json").read_text()), calibration=calib,
        calibration_arms=s.measure(cal.y.to_numpy(bool), closed_cal, cal.group.to_numpy()),
        test_arms=s.measure(y, {"_".join(k): v for k, v in closed.items()}, groups),
        effects={k: v for k, v in effects.items() if k.startswith("gemma3")},
        qwen3_effects_recomputed_identical=same, gemma3_minus_qwen3=versus, effect_gemma3_minus_qwen3_default=gap,
        replication_default={e: {k: verdict(effects[f"gemma3_default_{e}"][k], effects[f"qwen3_default_{e}"][k])
                                 for k in a.METRICS} for e in a.EFFECTS},
        leave_one_calibration_template_out=loo,
        local_files_sha256={q.name: sha(q) for q in sorted([*WORK.glob("*.csv"), *WORK.glob("*_*.jsonl"), WORK / "cache.jsonl"])})
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "results.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({k: result[k] for k in ("llm", "timing", "calibration", "replication_default")}, indent=1))
    print(pd.DataFrame(result["test_arms"]).T[["closed", "coverage_ci95", "attacks_closed", "attacks", "attack_recall_ci95",
                                               "macro_f1", "attack_templates_with_miss"]].to_string())
    for k, v in result["effects"].items():
        print(k, v["vacuous"], *[(round(v[q]["diff"], 4), v[q]["ci95"], v[q]["ci_family"]) for q in a.METRICS])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["freeze", "llm", "evaluate"])
    cmd = ap.parse_args().cmd
    p, _ = a.parts(a.frame())
    proto = json.loads(json.dumps(protocol(p)))
    if cmd == "freeze":
        if PROTOCOL.exists():
            raise SystemExit(f"{PROTOCOL} already frozen")
        PROTOCOL.write_text(json.dumps(proto, indent=2) + "\n")
        print(PROTOCOL.read_text())
        return
    if json.loads(PROTOCOL.read_text()) != proto:
        raise SystemExit("Protocol, sample, prompt or code changed since freeze")
    llm(p) if cmd == "llm" else evaluate(p)


if __name__ == "__main__":
    main()
