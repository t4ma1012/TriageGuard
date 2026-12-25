"""Which GUIDE columns still rank incidents at organisations the encoder has not seen? One column at a time.

A column becomes a score through the smoothed TP rate of its values in the training incidents. An incident is blank (no value) or
filled, and an unseen value gets the rate of filled incidents, so at new organisations a column can always fall back on `is it filled`.
Crossover: organisations are halved, incidents are halved. One encoder per organisation half, each tested on held-back incidents of
both halves, so `known` and `new` share encoders, training size and test incidents.
"""
import hashlib
import json
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import sparse

from src import orgrisk as o
from src.feat_data import OUT, WORK, names

GROUPS, SEEDS, M = 20, 10, 10
MODEL = ["DetectorId", "AlertTitle", "Category", "MitreTechniques", "EntityType"]  # what the paper's models read
TOGETHER = {"model input": MODEL, "without rule codes": MODEL[2:], "places": ["CountryCode", "State", "City"]}
COLS = [c for c in names() if c not in ("IncidentGrade", "Id")] if (WORK / "wide.parquet").exists() else []
D = None


class Incidents:
    """Labelled incidents of one part, split seeds as in orgrisk.Data."""

    def __init__(self, part, drop=None):
        inc = pd.read_parquet(o.WORK / "inc_1h.parquet")
        orgs, code = np.unique(inc.org.to_numpy(), return_inverse=True)
        dev = o.unit("orgrisk-dev", orgs) < o.DEV_SHARE
        use = {"dev": dev, "confirm": ~dev}[part].copy()
        self.part_rows = np.flatnonzero(use[code])
        if drop is not None:
            use &= (o.unit("orgrisk-jack", orgs) * GROUPS).astype(int) != drop
        self.rows = np.flatnonzero(use[code])
        self.orgs, self.org = np.unique(code[self.rows], return_inverse=True)
        d = inc.iloc[self.rows]
        self.y, self.t0, self.n = d.grade.eq(o.TP).to_numpy(), d.t0.to_numpy(), len(d)
        self.key = d.org.to_numpy("int64") * 10 ** 8 + d.incident.to_numpy("int64")
        self.text, self.total = d.text.to_numpy(), len(inc)

    def column(self, c):
        """(incident, value) pairs of this part; value -1 is blank."""
        f = np.load(WORK / f"col_{c}.npz")
        at = np.full(self.total, -1)
        at[self.rows] = np.arange(self.n)
        i = at[f["i"]]
        ok = i >= 0
        i, v = i[ok], f["v"][ok]
        u, w = np.unique(v[v >= 0], return_inverse=True)
        v = v.copy()
        v[v >= 0] = w
        return i, v, len(u)


def auc(s, y):
    u, r = np.unique(s, return_inverse=True)
    p, n = np.bincount(r[y], minlength=len(u)), np.bincount(r[~y], minlength=len(u))
    return float((p * (n.cumsum() - n / 2)).sum() / (p.sum() * n.sum()))


def within_auc(s, y, org, least=5):
    """Mean over organisations with at least `least` incidents of each class."""
    p = np.bincount(org[y], minlength=org.max() + 1)
    n = np.bincount(org[~y], minlength=org.max() + 1)
    keep = ((p >= least) & (n >= least))[org]
    s, y, org = s[keep], y[keep], np.unique(org[keep], return_inverse=True)[1]
    r = np.unique(s, return_inverse=True)[1]
    cell, k = np.unique(org.astype("int64") * (r.max() + 1) + r, return_inverse=True)
    g = cell // (r.max() + 1)
    p, n = np.bincount(k[y], minlength=len(cell)), np.bincount(k[~y], minlength=len(cell))
    before = n.cumsum() - n
    before -= before[np.searchsorted(g, np.arange(g.max() + 1))][g]
    return float((np.bincount(g, p * (before + n / 2)) / (np.bincount(g, p) * np.bincount(g, n))).mean()), int(g.max() + 1)


def encode(i, v, n_val, n_inc, y, train, m):
    """Smoothed TP rate of every value, of filled and of blank training incidents -> score of every incident."""
    full = v >= 0
    a, b = i[full], v[full]
    seen, tp = np.bincount(b, train[a], n_val), np.bincount(b, train[a] & y[a], n_val)
    filled = np.zeros(n_inc, bool)
    filled[a] = True
    base = y[train].mean()
    rate = {k: (y[train & q].sum() + base) / ((train & q).sum() + 1) for k, q in ((1, filled), (0, ~filled))}
    value = (tp + m * rate[1]) / (seen + m)
    cnt = np.bincount(a, minlength=n_inc)
    s = np.where(filled, np.bincount(a, value[b], n_inc) / np.maximum(cnt, 1), rate[0])
    new = np.bincount(a, seen[b] == 0, n_inc) == cnt  # every value unseen
    s = np.where(new & filled, rate[1], np.round(s, 12))  # equal evidence must tie exactly
    return s, np.where(filled, rate[1], rate[0]), filled, new & filled


def halves(d, seed, group):
    """org half, half by alert-sharing group (or by incident), early, late"""
    side = o.unit(f"feat-org{seed}", d.orgs)[d.org] < .5
    v = o.unit_rows(f"feat-half{seed}", group) < .5
    cut = np.median(d.t0)
    return side, v, d.t0 + o.WINDOW_S < cut, d.t0 >= cut


def scan(d, c, seed, m, group, full=True, time=True):
    i, v, k = d.column(c)
    side, half, early, late = halves(d, seed, group)
    out = []
    for arm, train, test in (("split", half, ~half),) + ((("time", early, late),) if time else ()):
        test = test & np.isin(d.org, d.org[train])  # `known` means met in training; the same incidents serve as `new`
        for direction, half_org in enumerate((side, ~side)):
            s, p, filled, unseen = encode(i, v, k, d.n, d.y, train & half_org, m)
            for who, q in (("known", test & half_org), ("new", test & ~half_org)):
                r = dict(column=c, seed=seed, arm=arm, who=who, direction=direction, auc=auc(s[q], d.y[q]), blank_auc=auc(p[q], d.y[q]))
                r["within"], r["within_orgs"] = within_auc(s[q], d.y[q], d.org[q])
                if full:
                    r.update(unseen=float(unseen[q].sum() / max(filled[q].sum(), 1)), filled=float(filled[q].mean()))
                out.append(r)
    return out


def guess_org(d, cols, seed):
    """Top-1 accuracy of naming the organisation: mean of P(organisation | value) over the values, half of each organisation's incidents known."""
    i, v, at = [], [], 0
    for c in cols:
        a, b, k = d.column(c)
        i.append(a), v.append(np.where(b < 0, k, b) + at)
        at += k + 1
    x = sparse.csr_matrix((np.ones(sum(map(len, i)), np.float32), (np.concatenate(i), np.concatenate(v))), (d.n, at))
    train = halves(d, seed, GROUP)[1]
    size = np.bincount(d.org[train], minlength=len(d.orgs))
    p = (x[train].T @ sparse.csr_matrix((np.ones(train.sum(), np.float32), (np.arange(train.sum()), d.org[train])), (train.sum(), len(d.orgs)))).tocsr()
    p = sparse.diags_array(1 / np.maximum(np.asarray(p.sum(1)).ravel(), 1)) @ p
    x = x[~train]
    r = np.random.default_rng(0).random((at, 2))
    _, first, pat = np.unique(np.round(x @ r, 9), axis=0, return_index=True, return_inverse=True)
    x, best = x[first], np.empty(len(first), int)
    for a in range(0, len(first), 500):
        z = (x[a:a + 500] @ p).toarray()
        best[a:a + 500] = np.where(z.max(1) > 0, z.argmax(1), size.argmax())
    hit = best[pat.ravel()] == d.org[~train]
    return dict(columns="+".join(cols), seed=seed, top1=float(hit.mean()), top1_org=float((np.bincount(d.org[~train], hit) / np.maximum(np.bincount(d.org[~train]), 1))[np.unique(d.org[~train])].mean()),
                largest=float((d.org[~train] == size.argmax()).mean()))


def conflicts(d):
    """Incidents with identical model input. Ceiling: scoring each distinct input by its own TP share in these very data (optimistic)."""
    t = np.unique(d.text, return_inverse=True)[1]
    n, p = np.bincount(t), np.bincount(t, d.y)
    q = p / n
    mixed = (p > 0) & (p < n)
    loo = np.where(n[t] > 1, (p[t] - d.y) / np.maximum(n[t] - 1, 1), (d.y.sum() - d.y) / (d.n - 1))
    order = np.argsort(q)
    limit, spent = .05 * d.y.sum(), p[order].cumsum()
    b = np.searchsorted(spent, limit, side="right")
    closed = n[order][:b].sum() + ((limit - (spent[b - 1] if b else 0)) / q[order][b] if b < len(n) else 0)  # fractional knapsack: an upper bound
    cell, k = np.unique(t.astype("int64") * len(d.orgs) + d.org, return_inverse=True)  # same input, same organisation
    cn, cp = np.bincount(k), np.bincount(k, d.y)
    other_in, other_out = cn[k] - 1, n[t] - cn[k]
    ok = (other_in > 0) & (other_out > 0)  # both comparisons exist for the same incident
    tp_in, tp_out = cp[k] - d.y, p[t] - cp[k]
    clash = lambda tp, m: np.where(d.y, m - tp, tp)[ok] / m[ok]  # noqa: E731
    return dict(incidents=d.n, distinct=len(n), repeated=float((n[t] > 1).mean()), in_mixed=float(mixed[t].mean()), tp_in_mixed=float(mixed[t][d.y].mean()),
                best_accuracy=float(np.maximum(p, n - p).sum() / d.n), majority=float(1 - d.y.mean()), ceiling_auc=auc(q[t], d.y), leave_one_out_auc=auc(loo, d.y),
                ceiling_closed=float(closed / d.n), compared=float(ok.mean()), clash_same_org=float(clash(tp_in, other_in).mean()),
                clash_other_org=float(clash(tp_out, other_out).mean()))


def fingerprint():
    """Code and protocol behind a run; the report refuses other code, and for confirm runs another protocol."""
    h = [hashlib.sha256(b"".join(open(f, "rb").read() for f in fs)).hexdigest()[:12] for fs in (("src/feat.py", "src/feat_sets.py", "src/feat_data.py", "src/orgrisk.py"), ("configs/feat_protocol.json",))]
    return "-".join(h)


def init(part, drop=None):
    global D, GROUP
    D = Incidents(part, drop)
    GROUP = np.load(WORK / f"group_{part}.npy")[np.isin(D.part_rows, D.rows)]


def job(a):
    c, seeds, m, tag = a
    return [dict(r, m=m, tag=tag) for s in seeds for r in scan(D, c, s, m, D.key if tag == "incident" else GROUP, tag != "jack", tag != "jack")]


def org_job(a):
    return guess_org(D, *a)


def run(part, jobs, f, drop=None):
    with Pool(3, init, (part, drop)) as p:
        return pd.DataFrame([r for x in p.imap_unordered(f, jobs, chunksize=1) for r in (x if isinstance(x, list) else [x])])


if __name__ == "__main__":
    stage, part = sys.argv[1:3]
    if stage == "group":
        from src.orgrisk_checks import groups
        np.save(WORK / f"group_{part}.npy", groups(Incidents(part)))
    elif stage == "m":  # development only: how much smoothing
        t = run("dev", [(c, range(3), m, "jack") for c in COLS for m in (1, 10, 100)], job)
        print(t[t.arm == "split"].groupby(["m", "who"]).auc.mean().unstack().round(4))
    elif stage == "scan":
        t = run(part, [(c, [s], M, tag) for c in COLS for s in range(SEEDS) for tag in ("group", "incident")], job)
        t.assign(lock=fingerprint()).to_parquet(WORK / f"scan_{part}.parquet")
    elif stage == "jack":
        for g in map(int, sys.argv[3:]) if len(sys.argv) > 3 else range(GROUPS):
            f = WORK / f"jack_{part}_{g}.parquet"
            if not f.exists():
                run(part, [(c, range(SEEDS), M, "jack") for c in COLS], job, g).assign(lock=fingerprint()).to_parquet(f)
                print(f.name, flush=True)
    elif stage == "who":
        t = run(part, [(c, s) for c in [[c] for c in COLS] + list(TOGETHER.values()) for s in range(3)], org_job)
        d = Incidents(part)
        (WORK / f"who_{part}.json").write_text(json.dumps(dict(lock=fingerprint(), guess=t.to_dict("records"), conflicts=conflicts(d)), indent=1))
