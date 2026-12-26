"""The same ranking where the text is readable: Rieger-178 (graded by its authors) and AIT-ADS (grades derived from rules, attacker addresses and
attack windows, so rule and address fields must look strong there). The two are never pooled, and neither has organisations.

Every alert becomes 0/1 tokens in seven groups of fields; all 2^7 subsets are refitted with the three models; Shapley values of ROC AUC.
rieger  known: folds at random; new: folds that keep every rule description on one side
ait     known: the other 7 scenarios plus the other half of this one; new: the other 7 only; same test alerts (all TPs, at most 2,000 others per scenario)
-> data/interim/feat2/labs_<name>.parquet, labs_<name>_scores.npz, results/feat2/labs.json (report)
"""
import json
import re
import sys
from collections import defaultdict
from itertools import combinations
from multiprocessing import Pool

import numpy as np
import pandas as pd
from scipy import sparse
from sklearn.model_selection import StratifiedGroupKFold, StratifiedKFold

from src import orgrisk as o
from src.feat import auc
from src.feat2 import OUT, WORK, fingerprint
from src.orgrisk_data import PRIMARY

GROUPS = {"rule": ("rule.", "data.alert.", "level"), "web": ("data.http.", "data.url", "data.id"), "process": ("data.win.eventdata.image", "data.win.eventdata.parentImage", "data.win.eventdata.commandLine",
          "data.win.eventdata.parentCommandLine", "data.win.eventdata.targetFilename", "data.command"), "network": ("data.src_", "data.dest_", "data.srcip", "data.dstip", "data.srcport", "data.dstport", "data.proto", "data.app_proto"),
          "account and host": ("agent.name", "predecoder.hostname", "data.srcuser", "data.dstuser", "data.win.eventdata.user", "data.win.eventdata.targetUserName"), "time": ("hour", "weekday"),
          "raw message": ("full_log", "data.win.system.", "location", "decoder.name", "predecoder.program_name")}
NAMES = list(GROUPS)
SUBSETS = [s for k in range(1, len(NAMES) + 1) for s in combinations(range(len(NAMES)), k)]
REPEATS, FOLDS, LEAST, OTHERS = 5, 5, 3, 2000
WORD = re.compile(r"[A-Za-z][\w\-]{2,}|\d{2,}")
o.THREADS = 1  # run with OMP_NUM_THREADS=1: more threads per process were not faster


def group_of(key):
    return next((n for n, p in GROUPS.items() if key.startswith(p)), None)


def tokens(row):
    """{group: set of tokens}. Rule and coded fields stay whole; free text is cut into words; clock times in log lines are dropped."""
    when = pd.Timestamp(row.ts, unit="s")
    out = defaultdict(set)
    out["time"] = {f"hour={when.hour}", f"weekday={when.day_of_week}"}
    out["rule"] = {f"level={row.rule_level}"}
    for k, v in json.loads(row.fields).items():
        g = group_of(k)
        if g is None:
            raise ValueError(k)
        short = k.split(".")[-1]
        if g in ("rule", "network", "account and host") or k in ("data.id", "data.win.system.eventID", "location", "decoder.name", "predecoder.program_name", "data.http.status", "data.http.http_method"):
            parts = [p.strip() for p in v.split(",")] if k in ("rule.groups", "rule.mitre.tactic", "rule.mitre.technique") else [v]
            out[g] |= {f"{short}={p}" for p in parts}
        else:
            v = re.sub(r"\d+:\d+(:\d+)?(\.\d+)?|\d{4}-\d\d-\d\d|\b(Jan|Feb|Mon|Tue|Wed|Thu|Fri|Sat|Sun)\w*\b", " ", v)
            out[g] |= {f"{short}={w.lower()}" for w in WORD.findall(v)}
    return out


def load(name):
    d = pd.read_parquet(PRIMARY / f"data/processed/{name}.parquet")
    if name == "ait":
        u = pd.Series(o.unit("feat2-ait", d.alert_id), d.index)
        d = d[d.label_tp | (u.where(~d.label_tp).groupby(d.scenario).rank() <= OTHERS)]
    d = d.sort_values(["scenario", "ts", "alert_id"] if name == "ait" else ["ts", "alert_id"]).reset_index(drop=True)
    t = [tokens(r) for r in d.itertuples()]
    vocab, blocks = {}, []
    for g in NAMES:
        words = sorted(set().union(*(x[g] for x in t)))
        at = {w: j for j, w in enumerate(words)}
        ij = [(i, at[w]) for i, x in enumerate(t) for w in sorted(x[g])]
        i, j = np.array(ij).T
        blocks.append(sparse.csr_matrix((np.ones(len(i), np.float32), (i, j)), (len(d), len(words))))
        vocab[g] = words
    return d, blocks, vocab


def plans(name, d):
    """(arm, repeat, fold, train rows, test rows)"""
    y = d.label_tp.to_numpy()
    if name == "rieger":
        rule = d.rule_desc.fillna("none").to_numpy()
        for r in range(REPEATS):
            for arm, cv in (("known", StratifiedKFold(FOLDS, shuffle=True, random_state=r)), ("new", StratifiedGroupKFold(FOLDS, shuffle=True, random_state=r))):
                for k, (a, b) in enumerate(cv.split(y, y, rule)):
                    yield arm, r, k, a, b
        return
    half = o.unit("feat2-half", d.alert_id) < .5
    for k, sc in enumerate(sorted(d.scenario.unique())):
        here = (d.scenario == sc).to_numpy()
        for h in (half, ~half):
            r = int(h is half)
            yield "known", r, k, np.flatnonzero(~here | h), np.flatnonzero(here & ~h)
            yield "new", r, k, np.flatnonzero(~here), np.flatnonzero(here & ~h)


def job(a):
    s, model = a
    x = sparse.hstack([X[j] for j in s], format="csr")
    out = np.full((len(PLANS), len(Y)), np.nan, np.float32)
    for n, (_, _, _, tr, te) in enumerate(PLANS):
        col = np.flatnonzero(np.asarray(x[tr].sum(0)).ravel() >= LEAST)
        if len(col):
            out[n, te] = np.round(o.train(model, x[tr][:, col], Y[tr], np.ones(len(tr)))(x[te][:, col]), 5)
        else:
            out[n, te] = 0.
    return s, model, out


def table(name, d, s, model, out):
    """AUC inside each fold, since every fold has its own model; folds of one repeat (rieger) are averaged by their number of TP-other pairs."""
    rows, y = [], d.label_tp.to_numpy()
    seen = defaultdict(list)
    for (arm, r, k, _, te), v in zip(PLANS, out, strict=True):
        seen[arm, r, 0 if name == "rieger" else k].append((te, v[te]))
    for (arm, r, k), parts in seen.items():
        n = [y[i].sum() * (~y[i]).sum() for i, _ in parts]
        rows.append(dict(subset="".join(map(str, s)), model=model, arm=arm, repeat=r, unit=k, auc=float(np.average([auc(v, y[i]) if m else 0. for (i, v), m in zip(parts, n, strict=True)], weights=n))))
    return rows


def init(name):
    global X, Y, PLANS
    d, X, _ = load(name)
    Y, PLANS = d.label_tp.to_numpy(), list(plans(name, d))


def words(name, d, blocks, vocab):
    """Tokens of the model with all groups: weight in the LR trained on everything, support, and agreement over scenarios (ait) or rules (rieger)."""
    y = d.label_tp.to_numpy()
    x = sparse.hstack(blocks, format="csr")
    lab = [(g, w) for g in NAMES for w in vocab[g]]
    n = np.asarray(x.sum(0)).ravel()
    col = np.flatnonzero(n >= LEAST)
    f = o.train("lr", x[:, col], y, np.ones(len(y)))
    w = dict(zip(col, f.__self__.coef_.ravel(), strict=True))
    unit = d.scenario.to_numpy() if name == "ait" else d.rule_desc.fillna("none").to_numpy()
    out, xc = [], x.tocsc()
    for j in np.flatnonzero((n >= 5) & (n < len(y))):
        i = xc.indices[xc.indptr[j]:xc.indptr[j + 1]]
        units = np.unique(unit[i])
        sign = []
        for q in np.unique(unit) if name == "ait" else []:
            m = unit == q
            a = np.isin(np.flatnonzero(m), i)
            if 0 < a.sum() < m.sum():
                sign.append(y[m][a].mean() > y[m][~a].mean())
        out.append(dict(group=lab[j][0], token=lab[j][1], alerts=len(i), units=len(units), tp=int(y[i].sum()), rate=float(y[i].mean()), rate_without=float((y.sum() - y[i].sum()) / (len(y) - len(i))), weight=float(w[j]),
                        units_compared=len(sign), units_up=int(sum(sign))))
    return out


if __name__ == "__main__":
    name = sys.argv[1]
    init(name)
    d, blocks, vocab = load(name)
    rows, keep = [], {}
    with Pool(3, init, (name,)) as p:
        for s, model, out in p.imap_unordered(job, [(s, m) for s in reversed(SUBSETS) for m in o.MODELS]):
            rows += table(name, d, s, model, out)
            if name == "rieger":
                keep[f"{''.join(map(str, s))}_{model}"] = out
    pd.DataFrame(rows).assign(lock=fingerprint()).to_parquet(WORK / f"labs_{name}.parquet")
    if keep:
        np.savez_compressed(WORK / f"labs_{name}_scores.npz", **keep)
    (WORK / f"labs_{name}_words.json").write_text(json.dumps(dict(alerts=len(d), tp=int(d.label_tp.sum()), tokens={g: len(v) for g, v in vocab.items()}, words=words(name, d, blocks, vocab)), indent=1))
    print(name, len(rows), OUT)
