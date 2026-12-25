"""Zero-shot local LLM score under the same two arms. Rules: configs/orgrisk_llm.json. score -> llm_scores.json; eval -> results."""
import json
import sys
import urllib.request

import numpy as np
import pandas as pd

from src import orgrisk as o

P = json.load(open("configs/orgrisk_llm.json"))
TOP, OUT = 600, o.WORK / "llm_scores.json"
VOCAB = json.load(open(o.WORK / "vocab_1h.json"))
COLS = np.array([i for i, s in enumerate(VOCAB) if s.split("=")[0] in ("c", "m", "e")])


def describe(d):
    """One description per incident: (vocabulary index, count) pairs."""
    x = d.x[:, COLS]
    x.sort_indices()
    names = [tuple(zip(x.indices[a:b].tolist(), np.rint(np.expm1(x.data[a:b])).astype(int).tolist(), strict=True))
             for a, b in zip(x.indptr[:-1], x.indptr[1:], strict=True)]
    return pd.Series(names, dtype=object).map(str), names


def prompt(pairs):
    part = {"c": [], "m": [], "e": []}
    for i, n in pairs:
        kind, value = VOCAB[COLS[i]].split("=", 1)
        part[kind].append(f"{value} x{n}" if n > 1 else value)
    return P["prompt"].format(**{k: ", ".join(v) or "none listed" for k, v in part.items()})


def ask(text):
    body = dict(model="qwen3:8b", messages=[dict(role="user", content=text)], think=False, stream=False, logprobs=True, top_logprobs=20,
                options=dict(temperature=0, num_predict=1, num_ctx=1024), keep_alive="30m")
    r = urllib.request.Request("http://127.0.0.1:11434/api/chat", json.dumps(body).encode(), {"Content-Type": "application/json"})
    top = json.load(urllib.request.urlopen(r, timeout=600))["logprobs"][0]["top_logprobs"]
    p = {w: sum(np.exp(t["logprob"]) for t in top if t["token"].strip().lower() == w) for w in ("yes", "no")}
    return p["yes"] / (p["yes"] + p["no"]) if p["yes"] + p["no"] > 0 else None


def score(limit):
    d = o.Data(part="dev")
    key, names = describe(d)
    freq = pd.Series(key.to_numpy()[d.text]).value_counts(sort=False)
    top = sorted(freq.index, key=lambda k: (-freq[k], k))[:TOP]
    by = dict(zip(key, names, strict=True))
    done = json.loads(OUT.read_text()) if OUT.exists() else {}
    for i, k in enumerate(top[:limit]):
        if k not in done:
            done[k] = ask(prompt(by[k]))
            if i % 5 == 0:
                OUT.write_text(json.dumps(done))
                print(i, flush=True)
    OUT.write_text(json.dumps(done))


def evaluate():
    s = json.loads(OUT.read_text())
    assert len(s) == TOP
    d = o.Data()
    key, _ = describe(d)
    v = key.map(s).to_numpy(float)[d.text]
    grid = np.unique([x for x in s.values() if x is not None])  # fixed before any confirm incident is read
    lev = np.where(np.isnan(v), len(grid), np.searchsorted(grid, np.nan_to_num(v)))
    out = []
    for seed in range(200):
        a = o.arms(d, seed)
        for arm in ("same_org", "new_org"):
            _, cal, test = a[arm]
            cm, cn, _, _ = o.counts(d, lev, len(grid), cal)
            t = o.counts(d, lev, len(grid), test)
            for alpha in o.ALPHAS:
                for m, k in o.calibrate(cm, cn, alpha, 30, rng=np.random.default_rng([seed, 3])).items():
                    out.append(dict(arm=arm, alpha=alpha, method=m, **o.risks(*t, k, 30, alpha)))
    r = pd.DataFrame(out)
    r["exceed"] = r.inc > r.alpha + o.EPS
    g = r.groupby(["alpha", "method", "arm"])[["inc", "org", "coverage", "exceed"]].mean()
    ok = ~np.isnan(v)
    from sklearn.metrics import roc_auc_score
    info = dict(scored_share=float(ok.mean()), scored_share_tp=float(ok[d.y].mean()), no_answer=sum(x is None for x in s.values()),
                distinct_scores=len(grid), auc_scored=float(roc_auc_score(d.y[ok], v[ok])))
    (o.OUT / "llm.json").write_text(json.dumps(dict(info=info, rows=g.round(5).reset_index().to_dict("records")), indent=1) + "\n")
    print(info)
    print(g.xs(.05).round(3).to_string())


if __name__ == "__main__":
    score(int(sys.argv[2]) if len(sys.argv) > 2 else TOP) if sys.argv[1] == "score" else evaluate()
