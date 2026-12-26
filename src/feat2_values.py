"""What the five GUIDE columns say, and what is lost at a new organisation. Descriptions next to src/feat2.py, same split and seeds.

split    known-minus-new AUC of every single column in three parts that add up -> data/interim/feat2/parts_PART.parquet;
         the five columns and the own-history features one at a time -> single_PART.parquet
values   direction of every readable value (category, technique, entity type), inside organisations and in the fitted models
cases    incidents picked by rule, with the contribution of every column, scored with and without their own organisation in training
overlap  how far title and detector repeat each other
"""
import json
import sys
from itertools import permutations
from multiprocessing import Pool

import numpy as np
import pandas as pd
import xgboost as xgb
from scipy import stats

from src import feat2 as f
from src import orgrisk as o
from src.feat import GROUPS, M, MODEL, auc, encode

SWITCH = ("unseen", "level", "grading")
STATES = [tuple(s in w for s in SWITCH) for w in ((), ("unseen",), ("level",), ("grading",), ("unseen", "level"), ("unseen", "grading"), ("level", "grading"), SWITCH)]
READABLE = ("c", "m", "e")
D = None


def name(state):
    return "".join("on"[x] for x in state)  # o: own encoder, n: the encoder that never met the organisation


def encoder(i, v, k, d_org, y, train):
    """The value score of src/feat.py, (tp + M r1) / (n + M), written as `level` (the same score with every label replaced by the TP rate of
    its organisation) plus `extra` (the rest: grading of this value beyond that rate, case mix and noise). Last entry: the blank incident."""
    full = v >= 0
    a, b = i[full], v[full]
    filled = np.zeros(len(y), bool)
    filled[a] = True
    p = np.bincount(d_org[train], y[train], d_org.max() + 1) / np.maximum(np.bincount(d_org[train], minlength=d_org.max() + 1), 1)
    p, base = p[d_org] * train, y[train].mean()
    q1, q0 = train & filled, train & ~filled
    r1 = (y[q1].sum() + base) / (q1.sum() + 1)
    l1 = (p[q1].sum() + base) / (q1.sum() + 1)
    seen = np.bincount(b, train[a], k)
    value = (np.bincount(b, train[a] & y[a], k) + M * r1) / (seen + M)
    level = (np.bincount(b, p[a], k) + M * l1) / (seen + M)
    r0, l0 = (y[q0].sum() + base) / (q0.sum() + 1), (p[q0].sum() + base) / (q0.sum() + 1)
    value, level = np.r_[value, r0], np.r_[level, l0]
    return dict(value=value, level=level, extra=value - level, seen=np.r_[seen > 0, True])


def switched(own, other, state, i, v, k, n):
    """Incident scores when the marked parts come from the encoder that never met the organisation."""
    e = (own, other)
    unseen, level, extra = state
    token = np.where(own["seen"] & other["seen"], e[level]["level"] + e[extra]["extra"], e[unseen]["value"])
    return np.round(np.bincount(i, token[np.where(v < 0, k, v)], n) / np.bincount(i, minlength=n), 11)


def additive(a):
    """Shapley parts of a[none] - a[all], `a` being averaged over seeds; `lo`, `hi`: range of a part over the six orders of switching."""
    out = {}
    for s in SWITCH:
        step = []
        for order in permutations(SWITCH):
            before = set(order[:order.index(s)])
            step.append(a[tuple(x in before for x in SWITCH)] - a[tuple(x in before | {s} for x in SWITCH)])
        out |= {s: float(np.mean(step)), f"{s}_lo": min(step), f"{s}_hi": max(step)}
    return out


def split_job(a):
    c, seed, drop = a
    i, v, k = D.column(c)
    side, train, test = f.split(D, seed, drop)
    enc = [encoder(i, v, k, D.org, D.y, train & h) for h in (side, ~side)]
    out = []
    for direction, h in enumerate((side, ~side)):  # the incidents of src/feat.py's direction, met by this encoder
        q = test & h & np.isin(D.org, D.org[train & h])
        r = {s: auc(switched(enc[direction], enc[1 - direction], s, i, v, k, D.n)[q], D.y[q]) for s in STATES}
        flat = {**enc[direction], "value": enc[direction]["level"], "extra": 0 * enc[direction]["extra"]}  # organisations' TP levels and nothing about the value itself
        level_only = auc(switched(flat, flat, STATES[0], i, v, k, D.n)[q], D.y[q])
        out.append(dict(column=c, seed=seed, drop=drop, direction=direction, level_only=level_only, **{name(z): x for z, x in r.items()}))
    return out


def single_job(a):
    """The scan of src/feat.py for the five columns and the own-history features, with organisation groups deleted."""
    c, seed, drop = a
    i, v, k = D.column(c)
    side, train, test = f.split(D, seed, drop)
    out = []
    for direction, h in enumerate((side, ~side)):
        s, blank, _, _ = encode(i, v, k, D.n, D.y, train & h, M)
        out += [dict(column=c, seed=seed, drop=drop, direction=direction, who=who, blank_auc=auc(blank[q], D.y[q]), **f.measure(s[q], D.y[q], D.org[q])) for who, q in (("known", test & h), ("new", test & ~h))]
    return out


def fits(seeds):
    for seed in seeds:
        side, train, test = f.split(D, seed, -1)
        for direction, h in enumerate((side, ~side)):
            yield seed, direction, train & h, test & ~h


def value_job(a):
    """Coefficients (LR, SVM) and mean TreeSHAP contribution of a value where present minus where absent (XGB), at new organisations."""
    seed, direction = a
    train, new = next((t, n) for s, e, t, n in fits([seed]) if e == direction)
    x, code = D.subset("tdcme")
    names = np.array([n for b in f.blocks("tdcme") for n in D.names[b]], object)
    out, share = [], []
    for model in ("lr", "svm"):
        g, col = f.fit(D, "tdcme", model, train, D.y)
        w = g.__self__.coef_.ravel()
        out += [dict(value=n, model=model, effect=float(z)) for n, z in zip(names[col], w, strict=True) if n[0] in READABLE and n[1] == "="]
    booster, col = booster_of(D, train)
    n = np.bincount(code[new], minlength=x.shape[0])
    rows = np.flatnonzero(n)
    on, off = np.zeros(len(col)), np.zeros(len(col))
    group = np.array([v.split("=", 1)[0] for v in names[col]])
    size = {b: 0. for b in np.unique(group)}
    for r in np.array_split(rows, max(len(rows) // 1500, 1)):
        z = x[r][:, col]
        s = booster.predict(xgb.DMatrix(z), pred_contribs=True)[:, :-1]
        here = np.asarray((z > 0).todense())
        on += (s * here * n[r, None]).sum(0)
        off += (s * ~here * n[r, None]).sum(0)
        for b in size:
            size[b] += float((np.abs(s[:, group == b].sum(1)) * n[r]).sum())
    count = np.asarray((x[rows][:, col] > 0).T @ n[rows]).ravel()
    both = (count > 0) & (count < n.sum())
    e = on / np.maximum(count, 1) - off / np.maximum(n.sum() - count, 1)
    out += [dict(value=v, model="xgb", effect=float(z)) for v, z, c in zip(names[col], e, both, strict=True) if v[0] in READABLE and v[1] == "=" and c]
    share = [dict(value=f"block {b}", model="xgb", effect=z / n.sum()) for b, z in size.items()]
    return [dict(r, seed=seed, direction=direction) for r in out + share]


def booster_of(d, train):
    """The same boosted trees as orgrisk.train, but the booster itself."""
    g, col = f.fit(d, "tdcme", "xgb", train, d.y)
    m = next(c.cell_contents for c in g.__closure__ if isinstance(c.cell_contents, xgb.XGBClassifier))
    return m.get_booster(), col


def inside(d, least=5):
    """TP share with minus without a value inside every organisation that has `least` incidents of both kinds and both TP and other grades."""
    out = []
    tp = np.bincount(d.org, d.y)
    size = np.bincount(d.org)
    mixed = (tp > 0) & (tp < size)
    jack = np.zeros(len(size), int)
    jack[d.org] = d.jack
    for b in READABLE:
        x = (d.b[b] > 0).tocsc()
        for j, name in enumerate(d.names[b]):
            i = x.indices[x.indptr[j]:x.indptr[j + 1]]
            if len(i) < 100:
                continue
            n1, t1 = np.bincount(d.org[i], minlength=len(size)), np.bincount(d.org[i], d.y[i], len(size))
            n0, t0 = size - n1, tp - t1
            ok = mixed & (n1 >= least) & (n0 >= least)
            r = dict(value=name, incidents=len(i), orgs=int((n1 > 0).sum()), rate=float(d.y[i].mean()), rate_without=float(t0.sum() / n0.sum()), compared_orgs=int(ok.sum()))
            if ok.sum() >= 10:
                diff = (t1[ok] / n1[ok]) - (t0[ok] / n0[ok])
                mean = np.array([diff[jack[ok] != g].mean() for g in range(GROUPS)])
                se = np.sqrt((GROUPS - 1) / GROUPS * ((mean - mean.mean()) ** 2).sum())
                q = stats.t.ppf(.975, GROUPS - 1)
                r |= dict(diff=float(diff.mean()), lo=float(diff.mean() - q * se), hi=float(diff.mean() + q * se), up=float((diff > 0).mean()), down=float((diff < 0).mean()))
            out.append(r)
    return pd.DataFrame(out)


def direction(r):
    """Fixed rule: enough organisations, an interval on one side, and two thirds of the organisations and of each model's fits on that side."""
    if not r.compared_orgs >= 20:
        return "too few organisations"
    for word, s, share in (("towards TP", 1, r.up), ("away from TP", -1, r.down)):
        if min(s * r.lo, s * r.hi) > 0 and share >= 2 / 3 and r.fits >= 6 and all(r[f"{m}_{'up' if s > 0 else 'down'}"] >= 2 / 3 for m in o.MODELS):
            return word
    return "mixed"


def cases(d):
    """Seed 0. Among incidents whose organisation the first fit has not met: highest-scored TP, highest-scored other, lowest-scored TP, and the TP
    whose score falls most (in rank) once its organisation is unknown. Ties: first row. The second fit has met all of these organisations."""
    side, train, test = f.split(d, 0, -1)
    q = np.flatnonzero(test & ~side & np.isin(d.org, d.org[train & ~side]))
    x, code = d.subset("tdcme")
    names = np.array([n for b in f.blocks("tdcme") for n in d.names[b]], object)
    got = {}
    linear = {}
    for who, h in (("new", side), ("known", ~side)):
        for m in ("lr", "svm"):
            g, col = f.fit(d, "tdcme", m, train & h, d.y)
            linear[who, m] = g.__self__, col
        booster, col = booster_of(d, train & h)
        s = booster.predict(xgb.DMatrix(x[:, col]), output_margin=True)
        got[who] = booster, col, s[code], stats.rankdata(s[code[q]]) / len(q), h
    new, y = got["new"][2][q], d.y[q]
    fall = got["known"][3] - got["new"][3]
    pick = {"highest TP": np.where(y, new, -np.inf).argmax(), "highest other": np.where(~y, new, -np.inf).argmax(), "lowest TP": np.where(y, new, np.inf).argmin(), "largest fall TP": np.where(y, fall, -np.inf).argmax()}
    out = []
    for what, j in pick.items():
        i = q[j]
        r = dict(case=what, tp=bool(d.y[i]), organisation_incidents=int((d.org == d.org[i]).sum()), organisation_tp_share=float(d.y[d.org == d.org[i]].mean()),
                 values={f.LETTER[b]: [n.split("=", 1)[1] for n in np.array(d.names[b], object)[d.b[b][i].indices]] for b in READABLE})
        for who, (booster, col, s, rank, h) in got.items():
            c = booster.predict(xgb.DMatrix(x[code[i]][:, col]), pred_contribs=True)[0]
            g = np.array([n.split("=", 1)[0] for n in names[col]])
            tr = train & h
            r[who] = dict(score=float(s[i]), rank=float(rank[j]), start=float(c[-1]), **{b: float(c[:-1][g == b].sum()) for b in f.blocks("tdcme")},
                          **{f"{f.LETTER[b]}_in_training": int((d.b[b][tr][:, d.b[b][i].indices].sum(1) > 0).sum()) for b in ("t", "d")})
            for m in ("lr", "svm"):
                w, col = linear[who, m]
                c, g = x[code[i]][:, col].multiply(w.coef_.ravel()).toarray().ravel(), np.array([n.split("=", 1)[0] for n in names[col]])
                total = float(w.decision_function(x[code[i]][:, col])[0])
                assert abs(c.sum() + w.intercept_[0] - total) < 1e-4
                r[who][m] = dict(score=total, start=float(w.intercept_[0]), **{b: float(c[g == b].sum()) for b in f.blocks("tdcme")})
        out.append(r)
    return out


def overlap(d):
    """Over alerts: what is left to learn about the detector once the title is known, and the reverse. No labels."""
    z = d.b["dt"]
    n = np.bincount(z.indices, np.expm1(z.data), z.shape[1])
    pair = np.array([int(v.split("=", 1)[1]) for v in d.names["dt"]])[n > 0]
    n = n[n > 0]
    g = pd.DataFrame(dict(d=pair // 10 ** 7, t=pair % 10 ** 7, n=n))
    h = lambda s: float(-(s / s.sum() * np.log2(s / s.sum())).sum())  # noqa: E731
    hd, ht, hdt = h(g.groupby("d").n.sum()), h(g.groupby("t").n.sum()), h(g.n)
    one = g.groupby("t").d.transform("size") == 1
    first = g.sort_values("n").groupby("t").n.last().sum() / g.n.sum()
    return dict(alerts=float(g.n.sum()), titles=int(g.t.nunique()), detectors=int(g.d.nunique()), titles_with_one_detector=float((g.groupby("t").size() == 1).mean()), alerts_with_such_titles=float(g.n[one].sum() / g.n.sum()),
                detector_guessed_from_title=float(first), title_guessed_from_detector=float(g.sort_values("n").groupby("d").n.last().sum() / g.n.sum()),
                detector_information_in_title=1 - (hdt - ht) / hd, title_information_in_detector=1 - (hdt - hd) / ht)


def init(part):
    global D
    D = f.D = f.Part(part)


if __name__ == "__main__":
    stage, part = sys.argv[1:3]
    if stage == "split":
        with Pool(3, init, (part,)) as p:
            for name, work, columns in (("parts", split_job, MODEL), ("single", single_job, MODEL + [f"own_{c}" for c in f.OWN])):
                r = [x for y in p.imap_unordered(work, [(c, s, g) for g in range(-1, GROUPS) for s in range(10) for c in columns], chunksize=4) for x in y]
                pd.DataFrame(r).assign(lock=f.fingerprint()).to_parquet(f.WORK / f"{name}_{part}.parquet")
    elif stage == "values":
        seeds = int(sys.argv[3])
        effects = f.WORK / f"effects_{part}.parquet"
        if not effects.exists():
            with Pool(3, init, (part,)) as p:
                pd.DataFrame([x for y in p.imap_unordered(value_job, [(s, e) for s in range(seeds) for e in (0, 1)]) for x in y]).to_parquet(effects)
        r = pd.read_parquet(effects)
        init(part)
        e = r[~r.value.str.startswith("block")].pivot(index=["value", "seed", "direction"], columns="model", values="effect").dropna()  # fits in which all three models can judge the value
        g = e.groupby("value")
        t = inside(D).merge(pd.concat([g.mean(), g.agg(lambda z: (z > 0).mean()).add_suffix("_up"), g.agg(lambda z: (z < 0).mean()).add_suffix("_down"), g.size().rename("fits")], axis=1).reset_index(), on="value", how="left")
        t["direction"] = t.apply(direction, axis=1)
        out = dict(lock=f.fingerprint(), values=json.loads(t.to_json(orient="records")), overlap=overlap(D), cases=cases(D), blocks=r[r.value.str.startswith("block")].groupby("value").effect.mean().to_dict())
        (f.WORK / f"values_{part}.json").write_text(json.dumps(out, indent=1) + "\n")
        print(t.sort_values("incidents", ascending=False).head(40).round(3).to_string())
