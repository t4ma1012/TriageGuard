"""How many graded incidents of its own does a new organisation need before the columns rank its later incidents again?

The models of src/feat2.py are fitted on one half of the organisations and applied to the other half, so every tested organisation is new.
Of a tested organisation the first k incidents count as graded. Its scores are the global logit plus a correction with a Gaussian prior
around zero: one intercept (its TP level) and one deviation per value of the columns in use (a random-effects logistic regression, fitted
by its mode). Controls: `level`, the intercept alone, whose mode depends on the k grades only through their number of TPs; `rate`, the full
correction after every one of the k grades was replaced by their mean; `shuffled`, after they were permuted.

The same organisations and test incidents serve every k: organisations with more than KMAX incidents, incidents starting more than an hour
after the KMAX-th and sharing no alert with the first KMAX. Deleting organisations leaves all other draws unchanged.

count PART                    who can be tested -> results/feat3/feasibility_PART.json
tune                          prior variances, development part -> results/feat3/tune.json
fits  PART SEEDS [DROP..]     -> data/interim/feat3/fits_PART_DROP.parquet
"""
import hashlib
import json
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import sparse
from scipy.special import expit, logit
from sklearn.linear_model import LogisticRegression

from src import orgrisk as o
from src.feat import GROUPS
from src.feat2 import SUBSETS, Part, blocks, fit

WORK, OUT = Path("data/interim/feat3"), Path("results/feat3")
KS, KMAX, ALL = (5, 10, 20, 50), 50, "tdcme"
V0, V1 = (.3, 1, 3, 10, 30), (.1, .3, 1, 3, 10, 30)
PRIOR = json.loads((OUT / "tune.json").read_text())["chosen"] if (OUT / "tune.json").exists() else None  # arm -> variances of level and value
D = None


class Newcomers(Part):
    def __init__(self, part, kmax=KMAX):
        super().__init__(part)
        first, test = first_and_later(self.org, self.t0, self.key, self.group, kmax)
        self.tested = np.unique(self.org[test])
        self.first = first[self.tested]  # organisation x order of arrival -> incident
        i = np.flatnonzero(test)
        cell, rep, at = np.unique(self.org[i].astype("int64") * self.n + self.subset(ALL)[1][i], return_index=True, return_inverse=True)
        self.rep = i[rep]  # one incident per organisation and distinct input
        self.at = np.searchsorted(self.tested, self.org[self.rep])
        self.pos, self.neg = np.bincount(at, self.y[i], len(cell)), np.bincount(at, ~self.y[i], len(cell))


def first_and_later(org, t0, key, group, kmax):
    """The first kmax incidents of every organisation (-1 if it has no more than kmax) and the mask of its test incidents."""
    order = np.lexsort((key, t0, org))
    n = np.bincount(org)
    start = np.cumsum(n) - n
    first = np.full((len(n), kmax), -1)
    ok = n > kmax
    first[ok] = order[start[ok, None] + np.arange(kmax)]
    end = np.full(len(n), np.iinfo("int64").max)
    end[ok] = t0[first[ok, -1]] + o.WINDOW_S
    return first, (t0 > end[org]) & ~np.isin(group, group[first[ok].ravel()])


def areas(s, pos, neg, org, least=5):
    """AUC over all incidents, and mean AUC inside organisations with `least` incidents of each class; pos and neg are counts per score."""
    def auc(cell, g):
        u, k = np.unique(cell, return_inverse=True)
        p, n, g = np.bincount(k, pos_), np.bincount(k, neg_), g(u)
        before = n.cumsum() - n
        before -= before[np.searchsorted(g, np.arange(g.max() + 1))][g]
        return np.bincount(g, p * (before + n / 2)) / (np.bincount(g, p) * np.bincount(g, n))
    r = np.unique(np.round(s, 9), return_inverse=True)[1]
    pos_, neg_ = pos, neg
    pooled = float(auc(r, lambda u: np.zeros(len(u), int))[0])
    keep = ((np.bincount(org, pos) >= least) & (np.bincount(org, neg) >= least))[org]
    pos_, neg_, m = pos[keep], neg[keep], int(r.max()) + 1
    inside = auc(np.unique(org[keep], return_inverse=True)[1] * m + r[keep], lambda u: u // m)
    return dict(auc=pooled, within=float(inside.mean()), within_orgs=len(inside))


def level(f, y, v0):
    """Mode of one intercept per row with prior variance v0, given offsets f. The slope is decreasing, so bisection is safe."""
    lo = np.full(len(f), -v0 * f.shape[1] - 1.)
    hi = -lo
    for _ in range(60):
        mid = (lo + hi) / 2
        up = (y - expit(f + mid[:, None])).sum(1) > mid / v0
        lo, hi = np.where(up, mid, lo), np.where(up, hi, mid)
    return (lo + hi) / 2


def weights(kernel, f, y):
    """Dual weights a of the penalised logistic mode (correction = kernel @ a), one problem per row, by Newton steps with halving."""
    a, u, step = np.zeros_like(f), np.zeros_like(f), np.ones(len(f))
    best, eye = value_at(f, y, a, u), np.eye(f.shape[1])
    for _ in range(200):
        p = expit(f + u)
        gap = np.abs(y - p - a).max(1)  # zero at the mode
        go = np.flatnonzero((gap > 1e-8) & (step > 1e-9))
        if not len(go):
            break
        w = np.sqrt(p[go] * (1 - p[go]))
        b = w ** 2 * u[go] + y[go] - p[go]
        k = kernel[go]
        new = b - w * np.linalg.solve(eye + w[:, :, None] * k * w[:, None, :], (w * (k @ b[:, :, None])[:, :, 0])[:, :, None])[:, :, 0]
        new = a[go] + step[go, None] * (new - a[go])
        nu = (k @ new[:, :, None])[:, :, 0]
        nv = value_at(f[go], y[go], new, nu)
        ok = nv >= best[go] - 1e-12
        a[go[ok]], u[go[ok]], best[go[ok]] = new[ok], nu[ok], nv[ok]
        step[go] = np.where(ok, np.minimum(1, 2 * step[go]), step[go] / 2)
    assert np.abs(y - expit(f + u) - a).max() < 1e-6, "a correction did not converge"
    return a


def value_at(f, y, a, u):
    z = f + u
    return (y * z - np.logaddexp(0, z)).sum(1) - (a * u).sum(1) / 2


class Local:
    """What the first incidents of the organisations `g` say about their later ones, through the columns of `s`."""

    def __init__(self, d, s, g):
        self.g, k = g, d.first.shape[1]
        self.cells = np.flatnonzero(np.isin(d.at, g))
        self.row = np.searchsorted(g, d.at[self.cells])
        x = sparse.hstack([d.b[b] for b in blocks(s)], format="csr")
        self.x = x[d.first[g].ravel()]
        use = np.unique(self.x.indices)  # a value that no local incident has gets no correction
        self.x, self.z = self.x[:, use], x[d.rep[self.cells]][:, use]
        cube = np.zeros((len(g), k, k))
        r = np.repeat(np.arange(self.x.shape[0]) // k, np.diff(self.x.indptr))  # columns of its own for every organisation: only pairs inside one
        own = sparse.csr_matrix((self.x.data.astype(float), r * len(use) + self.x.indices, self.x.indptr), (self.x.shape[0], len(g) * len(use)))
        same = (own @ own.T).tocoo()
        cube[same.row // k, same.row % k, same.col % k] = same.data
        self.kernel, self.k = cube, k
        self.nz = np.repeat(self.row, np.diff(self.z.indptr))

    def correct(self, f, y, v0, v1):
        """Correction of every cell from offsets and grades of the first f.shape[1] incidents."""
        n, k = f.shape
        a = weights(v0 + v1 * self.kernel[:, :k, :k], f, y)
        full = np.zeros((n, self.k))
        full[:, :k] = a
        theta = (sparse.csr_matrix((full.ravel(), (np.repeat(np.arange(n), self.k), np.arange(n * self.k))), (n, n * self.k)) @ self.x).toarray()
        return v0 * a.sum(1)[self.row] + v1 * np.bincount(np.repeat(np.arange(len(self.row)), np.diff(self.z.indptr)), self.z.data * theta[self.nz, self.z.indices], len(self.row))


def last_grade(d, c, g, cells, row, k):
    """Rule without a model: the grade of the latest of the first k incidents with a title (detector) of this incident; otherwise their TP rate."""
    x, y = d.b[c], d.y[d.first[g, :k]]
    latest = np.zeros((len(g), x.shape[1]), int)
    for j in range(k):  # later incidents overwrite earlier ones
        r = x[d.first[g, j]].tocoo()
        latest[r.row[r.data > 0], r.col[r.data > 0]] = j + 1
    z = x[d.rep[cells]]
    m = np.asarray(sparse.csr_matrix((latest[np.repeat(row, np.diff(z.indptr)), z.indices] + 1, z.indices, z.indptr), z.shape).max(1).todense()).ravel() - 1
    return np.where(m > 0, y[row, np.maximum(m, 1) - 1], ((y.sum(1) + .5) / (k + 1))[row]), m > 0


def as_logit(model, raw, y, w):
    """SVM margins become logits by a logistic fit on the training incidents; the other two models give logits already."""
    if model != "svm":
        return lambda s: s
    m = LogisticRegression(C=1e6).fit(raw[:, None], y, sample_weight=w)
    return lambda s: m.coef_[0, 0] * s + m.intercept_[0]


def offsets(d, s, model, train):
    """Global logit of every distinct input of the subset."""
    x, code = d.subset(s)
    f, col = fit(d, s, model, train, d.y)
    raw = f(x[:, col])
    c = pd.DataFrame(dict(c=code[train], y=d.y[train])).value_counts(sort=False).reset_index()
    return as_logit(model, raw[c.c], c.y, c["count"])(raw)[code]


def setup(d, seed, direction, drop):
    side = (o.unit(f"feat-org{seed}", d.orgs) < .5) ^ bool(direction)
    keep = d.jack != drop
    g = np.flatnonzero(~side[d.tested] & keep[d.first[:, 0]])
    return side[d.org] & keep, g


def job(a):
    drop, seed, s = a
    d, out, prior = D, [], PRIOR["full"]
    for direction in (0, 1):
        train, g = setup(d, seed, direction, drop)
        loc = Local(d, s or ALL, g)
        cells, row, first = loc.cells, loc.row, d.first[g]
        y = d.y[first].astype(float)
        base = np.full(d.n, logit(d.y[train].mean()))

        def add(model, k, arm, score):
            out.append(dict(drop=drop, seed=seed, direction=direction, subset=s, model=model, k=k, arm=arm, **areas(score, d.pos[cells], d.neg[cells], row)))
        if not s:  # no column of the model: only the organisation's own TP count
            for k in KS:
                add("", k, "level", level(base[first[:, :k]], y[:, :k], PRIOR["level"][0])[row])
                add("", k, "local", loc.correct(np.zeros((len(g), k)), y[:, :k], *PRIOR["local"]))  # all five columns, nothing from other organisations
                for c in "td":
                    score, met = last_grade(d, c, g, cells, row, k)
                    add("", k, f"last_{c}", score)
                    out[-1]["met"] = float((met * (d.pos + d.neg)[cells]).sum() / (d.pos + d.neg)[cells].sum())
            continue
        for model in o.MODELS:
            f = offsets(d, s, model, train)
            add(model, 0, "full", f[d.rep[cells]])
            for k in KS:
                fk, yk, there = f[first[:, :k]], y[:, :k], f[d.rep[cells]]
                add(model, k, "full", there + loc.correct(fk, yk, *prior))
                add(model, k, "level", there + level(fk, yk, PRIOR["level"][0])[row])
                if s == ALL:
                    add(model, k, "rate", there + loc.correct(fk, np.repeat(yk.mean(1, keepdims=True), k, 1), *prior))
                    mix = np.random.default_rng([seed, k, 13]).random(d.first.shape)[g, :k].argsort(1)  # same draws whatever is deleted
                    add(model, k, "shuffled", there + loc.correct(fk, np.take_along_axis(yk, mix, 1), *prior))
    return out


def tune_job(a):
    """Every arm gets the variances that suit it best, so that `level` and `local` are not handicapped."""
    seed, model = a
    d, out = D, []
    for direction in (0, 1):
        train, g = setup(d, seed, direction, -1)
        loc = Local(d, ALL, g)
        f, first = offsets(d, ALL, model, train) if model else np.zeros(d.n), d.first[g]
        there = f[d.rep[loc.cells]]
        for k in KS:
            fk, yk = f[first[:, :k]], d.y[first[:, :k]].astype(float)
            for v0 in V0:
                if model:
                    out.append(dict(arm="level", seed=seed, k=k, v0=v0, v1=0., **areas(there + level(fk, yk, v0)[loc.row], d.pos[loc.cells], d.neg[loc.cells], loc.row)))
                for v1 in V1:
                    out.append(dict(arm="full" if model else "local", seed=seed, k=k, v0=v0, v1=v1, **areas(there + loc.correct(fk, yk, v0, v1), d.pos[loc.cells], d.neg[loc.cells], loc.row)))
    return out


def fingerprint():
    files = ("src/feat3.py", "src/feat2.py", "src/feat.py", "src/orgrisk.py", "results/feat3/tune.json"), ("configs/feat3_protocol.json",)
    return "-".join(hashlib.sha256(b"".join(open(f, "rb").read() for f in fs if Path(f).exists())).hexdigest()[:12] for fs in files)


def count(d, kmax):
    """No model. How many organisations and TPs the design rests on."""
    p, q = np.bincount(d.at, d.pos), np.bincount(d.at, d.neg)
    y = d.y[d.first]
    big = (p >= 5) & (q >= 5)
    size = np.bincount(d.org)
    days = lambda a, b: np.quantile((b - a) / 86400, [.25, .5, .75]).round(2).tolist()  # noqa: E731
    t = d.t0[d.first]
    return dict(kmax=kmax, organisations=len(size), tested=len(d.tested), test_incidents=int(p.sum() + q.sum()), test_tp=int(p.sum()), incidents=d.n, tp=int(d.y.sum()),
                both_classes=int(((p > 0) & (q > 0)).sum()), five_of_each=int(big.sum()), effective_tp_organisations=float(p.sum() ** 2 / (p ** 2).sum()),
                largest_tp_share=float(p.max() / p.sum()), five_largest_tp_share=float(np.sort(p)[-5:].sum() / p.sum()),
                median_size_tested=float(np.median(size[d.tested])), median_size_all=float(np.median(size)),
                tp_rate_tested=float(p.sum() / (p + q).sum()), days_to_kmax=days(t[:, 0], t[:, -1]),
                per_k={k: dict(no_tp=float((y[:, :k].sum(1) == 0).mean()), only_tp=float((y[:, :k].sum(1) == k).mean()),
                               mixed_among_five_of_each=float(((y[big, :k].sum(1) > 0) & (y[big, :k].sum(1) < k)).mean()), days=days(t[:, 0], t[:, k - 1])) for k in KS if k <= kmax})


def init(part):
    global D
    D = Newcomers(part)


if __name__ == "__main__":
    WORK.mkdir(exist_ok=True), OUT.mkdir(exist_ok=True)
    stage = sys.argv[1]
    if stage == "count":
        part = sys.argv[2]
        r = [count(Newcomers(part, k), k) for k in (20, 50, 100)]
        (OUT / f"feasibility_{part}.json").write_text(json.dumps(r, indent=1) + "\n")
        print(json.dumps(r, indent=1))
    elif stage == "tune":
        with Pool(3, init, ("dev",)) as p:
            t = pd.DataFrame([r for x in p.imap_unordered(tune_job, [(s, m) for s in range(3) for m in (*o.MODELS, "")]) for r in x])
        t["score"] = (t.auc + t.within) / 2
        g = t.groupby(["arm", "v0", "v1"])[["auc", "within", "score"]].mean()
        (OUT / "tune.json").write_text(json.dumps(dict(rule="per arm: highest mean of pooled AUC and mean AUC inside organisations over k, models, three seeds; development part",
                                                       chosen={a: [float(z) for z in g.score[a].idxmax()] for a in ("full", "level", "local")}, grid=g.round(4).reset_index().to_dict("records")), indent=1) + "\n")
        print(g.score.unstack().round(4).to_string()), print((OUT / "tune.json").read_text()[:400])
    else:
        part, seeds = sys.argv[2], range(int(sys.argv[3]))
        with Pool(3, init, (part,)) as p:
            for g in map(int, sys.argv[4:]) if len(sys.argv) > 4 else range(-1, GROUPS):
                f = WORK / f"fits_{part}_{g}.parquet"
                if not f.exists():
                    rows = [r for x in p.imap_unordered(job, [(g, k, s) for k in seeds for s in [*sorted(SUBSETS, key=len, reverse=True), ""]]) for r in x]
                    pd.DataFrame(rows).assign(lock=fingerprint()).to_parquet(f)
                    print(f.name, len(rows), flush=True)
