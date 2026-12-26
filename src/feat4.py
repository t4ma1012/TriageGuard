"""Which GUIDE columns put the incidents that experts picked at the top of an organisation's queue?

Queue: all incidents of an organisation in GUIDE_Test (499 organisations, the authors' own choice), ranks 1 to 20 from
GUIDE_Test_Queue_Rankings.csv. The model of a queue never saw that organisation. Two teachers: the expert ranks of other queues, and the
customers' TP grades of other organisations. Precision@K compares the K highest scores with the experts' K first incidents, as in the paper
that published the ranks; tied scores share their places, so P@K is the expectation over random order inside a tie.

Features: all evidence of an incident, as the experts saw it (`1h`: first hour only).
dev        development queues, cross-fitted over organisation folds -> data/interim/feat4/*_dev*.parquet
confirm    fitted on the development queues, confirm queues scored once; refuses to read their ranks unless the protocol is committed
"""
import hashlib
import json
import subprocess
import sys
from itertools import combinations
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import sparse

from src import orgrisk as o
from src.orgrisk_data import PRIMARY

RANKS = PRIMARY / "data/raw/guide/GUIDE_Test_Queue_Rankings.csv"
WORK, OUT, LOCK = Path("data/interim/feat4"), Path("results/feat4"), Path("configs/feat4_protocol.json")
ALL = "tdcme"
SUBSETS = ["".join(s) for k in range(1, 6) for s in combinations(ALL, k)]
FOLDS, GROUPS = 5, 20
D = None


def locked():
    """The protocol says LOCKED and git holds exactly this text of it and of the code."""
    files = [str(LOCK), "src/feat4.py", "src/feat4_report.py"]
    return LOCK.exists() and json.loads(LOCK.read_text())["status"].startswith("LOCKED") and not subprocess.run(["git", "status", "--porcelain", "--", *files], capture_output=True, text=True, check=True).stdout


def is_dev(orgs):
    return o.unit("orgrisk-dev", orgs) < o.DEV_SHARE


def load_ranks(part):
    r = pd.read_csv(RANKS)
    if part != "dev" and not locked():
        raise PermissionError("expert ranks of confirm organisations stay closed until configs/feat4_protocol.json is committed")
    return r[is_dev(r.OrgId.to_numpy()) == (part == "dev")]


class Queues:
    """Rows: incidents of all development organisations (`train` for the customers' grades) and of the queues of `part`."""

    def __init__(self, part, window="1h"):
        inc = pd.read_parquet(o.WORK / f"inc_{window}.parquet")
        queue_orgs = np.unique(pd.read_csv(RANKS, usecols=["OrgId"]).OrgId)
        dev = pd.Series(is_dev(u := np.unique(inc.org)), u)[inc.org].to_numpy()
        in_queue = inc.test_file.to_numpy() & np.isin(inc.org, queue_orgs)
        rows = np.flatnonzero(dev | in_queue if part == "confirm" else dev)
        d = inc.iloc[rows]
        self.org, self.dev, self.queue = d.org.to_numpy(), dev[rows], in_queue[rows]
        self.tp, self.n = d.grade.eq(o.TP).to_numpy(), len(d)
        key = d.org.to_numpy("int64") * 10 ** 8 + d.incident.to_numpy("int64")
        self.rank = np.full(self.n, 99)
        order = np.argsort(key)
        for p in {"dev", part}:
            r = load_ranks(p)
            at = order[np.searchsorted(key[order], r.OrgId.to_numpy("int64") * 10 ** 8 + r.IncidentId.to_numpy("int64"))]
            assert (key[at] == r.OrgId.to_numpy("int64") * 10 ** 8 + r.IncidentId.to_numpy("int64")).all() and self.queue[at].all()
            self.rank[at] = r.QueueRank
        x = sparse.load_npz(o.WORK / f"X_{window}.npz").tocsr()
        name = np.array([v.split("=", 1)[0] for v in json.loads((o.WORK / f"vocab_{window}.json").read_text())])
        corpus = x[np.flatnonzero(~inc.test_file.to_numpy())]  # GUIDE_Train of all organisations, no grade or rank used
        n_c = np.asarray((corpus > 0).sum(0)).ravel()
        x = x[rows]
        self.b = {k: x[:, name == k] for k in ("t", "d", "dt", "c", "m", "e")}
        self.idf = {k: np.where(n_c[name == k] > 0, np.log((corpus.shape[0] + 1) / (n_c[name == k] + 1)), 0) for k in self.b}  # never seen before: ignored, as in AIP
        self.length = {k: float(np.expm1(corpus[:, name == k].data).sum() / corpus.shape[0]) for k in self.b}
        h = np.random.default_rng(0)
        self.h = {k: m @ h.random((m.shape[1], 2)) for k, m in self.b.items()}
        self.cache = {}

    def subset(self, s):
        """One row per distinct input of this subset, and the input of every incident. The detector-title pair needs both columns."""
        if s not in self.cache:
            use = [*s] + (["dt"] if "t" in s and "d" in s else [])
            h = np.round(sum(self.h[k] for k in use), 9)
            first, code = np.unique(h[:, 0] + 1j * h[:, 1], return_index=True, return_inverse=True)[1:]
            self.cache[s] = sparse.hstack([self.b[k] for k in use], format="csr")[first], code
        return self.cache[s]


def top(score, rank, k, limit=None):
    """Expected hits among the k highest scores with ties in random order; hit = one of the experts' first `limit` (default k) incidents."""
    limit = limit or k
    if k >= len(score):
        return float((rank <= limit).sum())
    cut = np.partition(score, len(score) - k)[len(score) - k]
    above, tied = score > cut, score == cut
    good = rank <= limit
    return float(good[above].sum() + good[tied].sum() * (k - above.sum()) / tied.sum())


def measures(score, rank):
    n = len(score)
    k = int(np.ceil(.1 * n))
    return dict(p5=top(score, rank, 5) / 5, p10=top(score, rank, 10) / 10, p20=top(score, rank, 20) / 20, tenth=top(score, rank, k, min(k, 20)) / min(k, 20))


def per_queue(d, score, use):
    """One row per queue among the rows `use`."""
    i = np.flatnonzero(use & d.queue)
    i = i[np.argsort(d.org[i], kind="stable")]
    orgs, start = np.unique(d.org[i], return_index=True)
    return [dict(org=int(g), n=len(j), **measures(score[j], d.rank[j])) for g, j in zip(orgs, np.split(i, start[1:]), strict=True)]


def bm25(d, s, k1=2., b=.5):
    """AIP's public score over the columns of s: saturated count times log inverse frequency."""
    f = sparse.hstack([d.b[k] for k in s], format="csr").copy()
    f.data = np.expm1(f.data)
    size = np.asarray(f.sum(1)).ravel()
    rows = np.repeat(np.arange(f.shape[0]), np.diff(f.indptr))
    f.data = f.data * (k1 + 1) / (f.data + k1 * (1 - b + b * size[rows] / sum(d.length[k] for k in s)))
    return np.round(f @ np.concatenate([d.idf[k] for k in s]), 9)


def rarest(d, k="d"):
    """Log inverse frequency of the rarest value of one column."""
    m = d.b[k].copy()
    m.data = d.idf[k][m.indices]
    return np.asarray(m.max(1).todense()).ravel().round(9)


def fit_score(d, s, model, train, y, by_queue):
    """Scores of all rows from a model that read the rows `train`; by_queue: every training organisation weighs the same."""
    x, code = d.subset(s)
    w = np.ones(d.n)
    if by_queue:
        u, i, c = np.unique(d.org[train], return_inverse=True, return_counts=True)
        w[train] = (c.mean() / c)[i]
    g = pd.DataFrame(dict(c=code[train], y=y[train], w=w[train])).groupby(["c", "y"]).w.sum().reset_index()
    col = np.flatnonzero((x > 0).T @ np.bincount(code[train], minlength=x.shape[0]) >= o.MIN_DF)
    f = o.train(model, x[g.c.to_numpy()][:, col], g.y.to_numpy(), g.w.to_numpy())
    return np.round(f(x[:, col]), 9)[code]


def teacher(d, name):
    """Training rows and target. expertK: one of the experts' first K; grade: the customers' TP; gradeq: the same on the expert queues only."""
    if name.startswith("expert"):
        return d.dev & d.queue, d.rank <= int(name[6:])
    return d.dev & (d.queue if name == "gradeq" else True), d.tp


def fold(orgs, seed):
    return (o.unit(f"feat4-fold{seed}", orgs) * FOLDS).astype(int)


def job(a):
    part, name, by_queue, s, model, seed, drop = a
    d = D
    rows, y = teacher(d, name)
    u, i = np.unique(d.org, return_inverse=True)
    if drop >= 0:  # leaves out a twentieth of the training organisations
        rows = rows & ((o.unit("orgrisk-jack", u) * GROUPS).astype(int) != drop)[i]
    key = dict(teacher=name, by_queue=by_queue, subset=s, model=model, seed=seed, drop=drop)
    if part == "confirm":
        return [dict(key, **r) for r in per_queue(d, fit_score(d, s, model, rows, y, by_queue), ~d.dev)]
    f, out = fold(u, seed)[i], []
    for k in range(FOLDS):
        out += [dict(key, **r) for r in per_queue(d, fit_score(d, s, model, rows & (f != k), y, by_queue), d.dev & (f == k))]
    return out


def rules(d, part):
    """Orders that need no label, and the level of a random order."""
    use = d.dev == (part == "dev")
    alerts = np.asarray(np.expm1(d.b["d"].data)).copy()
    count = np.bincount(np.repeat(np.arange(d.n), np.diff(d.b["d"].indptr)), alerts, d.n).round()
    s = {"random": np.zeros(d.n), "alert count": count, "rarest detector": rarest(d, "d"), "rarest title": rarest(d, "t"), "customer grade itself": d.tp.astype(float)} | {f"rarity {c}": bm25(d, c) for c in SUBSETS}
    return pd.DataFrame([dict(rule=k, **r) for k, v in s.items() for r in per_queue(d, v, use)])


def init(part, window="1h"):
    global D
    D = Queues(part, window)


def fingerprint():
    return hashlib.sha256(Path("src/feat4.py").read_bytes()).hexdigest()[:12]


def run(jobs, part, window="1h"):
    jobs = sorted(jobs, key=lambda a: (a[1] != "grade", -len(a[3])))  # long ones first
    with Pool(3, init, (part, window)) as p:
        return pd.DataFrame([r for x in p.imap_unordered(job, jobs) for r in x]).assign(lock=fingerprint())


TEACHERS = ("expert10", "grade")


def plan(part):
    seeds = range(3) if part == "dev" else [0]  # seeds only move the development folds
    main = [(part, t, False, s, m, k, -1) for t in TEACHERS for s in SUBSETS for m in o.MODELS for k in (seeds if t == "expert10" else [0])]
    main += [(part, "gradeq", False, s, m, 0, -1) for s in (ALL, "cme") for m in o.MODELS]
    return main + [(part, t, False, s, m, 0, g) for t in TEACHERS for s in (ALL, "cme") for m in o.MODELS for g in range(GROUPS)]


if __name__ == "__main__":
    part = sys.argv[1]
    if part == "confirm" and ((WORK / "scores_confirm.parquet").exists() or not locked()):
        sys.exit("confirm runs once, after the protocol is committed")
    run(plan(part), part, "all").to_parquet(WORK / f"scores_{part}.parquet")
    run([(part, t, False, s, m, 0, -1) for t in TEACHERS for s in (ALL, "cme") for m in o.MODELS], part, "1h").to_parquet(WORK / f"scores_{part}_1h.parquet")
    for w in ("all", "1h"):
        d = Queues(part, w)
        rules(d, part).assign(lock=fingerprint()).to_parquet(WORK / f"rules_{part}_{w}.parquet")
        if w == "all":
            q = d.queue & (d.dev == (part == "dev"))
            seen = np.bincount(d.b["d"][np.flatnonzero(d.dev & d.queue)].indices, minlength=d.b["d"].shape[1]) >= o.MIN_DF
            new = np.asarray((d.b["d"] @ seen.astype(float))).ravel() == 0  # no detector of the incident is known to the expert-taught model
            pd.DataFrame(dict(org=d.org[q], rank=d.rank[q], tp=d.tp[q], new=new[q])).to_parquet(WORK / f"queue_{part}.parquet")
