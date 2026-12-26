"""Which of the five GUIDE columns do the models lean on when they read them together, and does that hold at organisations they have not seen?

Every subset of the five columns gets its own three fitted models. The value of a subset is the ROC AUC of TP against the rest; Shapley
values, leave-one-column-out and any grouped version follow from these 32 numbers (src/feat2_report.py). Split as in src/feat.py:
organisations halved, alert-sharing groups halved, one fit per organisation half, both halves scored on the held-back groups, so
`known` and `new` share fits, training sizes and test incidents. Deleting organisations leaves all other draws unchanged.

own     label-free features from an organisation's own past -> data/interim/feat/col_own_*.npz (both parts)
fits    PART SEEDS [DROP..]  subsets, permutations -> data/interim/feat2/fits_PART_DROP.parquet
base    PART SEEDS           same with training labels shuffled inside every organisation, which keeps each organisation's TP count
later   PART SEEDS           same, training on incidents complete before the median first alert and testing on later ones
"""
import hashlib
import json
import sys
from itertools import combinations
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import sparse

from src import orgrisk as o
from src.feat import GROUPS, Incidents, auc, halves, within_auc
from src.feat_data import WORK as OLD

WORK, OUT = Path("data/interim/feat2"), Path("results/feat2")
LETTER = {"t": "AlertTitle", "d": "DetectorId", "c": "Category", "m": "MitreTechniques", "e": "EntityType"}
SUBSETS = ["".join(s) for k in range(1, 6) for s in combinations(LETTER, k)]
OWN = ["alerts", "evidence", "entity_types", "techniques", "detectors", "past_alerts", "title_share", "detector_share", "title_gap"]
EXTRA = ["o", "tdcmeo"]  # own-history features alone, and added to all five columns
SHUFFLED = ["t", "d", "c", "m", "e", "td"]  # permuted in the test incidents
o.THREADS = 1  # run with OMP_NUM_THREADS=1: more threads per process were not faster
D = None


def blocks(s):
    """Matrix blocks of a subset. The detector-title pair belongs to neither column alone."""
    return [b for b in s] + (["dt"] if "t" in s and "d" in s else [])


def past(org, t, value, q_org, q_t, q_value):
    """For every query: rows of that organisation strictly before q_t, those with the same value, and the time of the last of those (-1: none)."""
    def count(key, qkey):
        order = np.lexsort((t, key))
        k, tt = key[order], t[order]
        u, start = np.unique(k, return_index=True)
        at = np.searchsorted(u, qkey)
        known = (at < len(u)) & (u[at.clip(max=len(u) - 1)] == qkey)
        span = int(t.max()) - int(t.min()) + 2  # a row and a query of one key keep their order in time after joining both in one number
        joint = np.unique(k, return_inverse=True)[1] * span + (tt - t.min())
        pos = np.searchsorted(joint, at.clip(max=len(u) - 1) * span + (q_t - t.min()).clip(0, span - 1), side="left")
        n = np.where(known, pos - start[at.clip(max=len(u) - 1)], 0)
        return n, np.where(n > 0, tt[(pos - 1).clip(0)], -1)
    width = int(max(value.max(), q_value.max())) + 1
    return count(org, q_org)[0], *count(org * width + value, q_org * width + q_value)


def own():
    """Values are bin numbers; edges are deciles over the development organisations, computed without labels. No past at all and a title
    (detector) never seen before get bins of their own."""
    from src.orgrisk_data import KEY, load_rows
    d = load_rows()
    inc = pd.read_parquet(o.WORK / "inc_1h.parquet", columns=["org", "incident", "t0"])
    key = d.OrgId.to_numpy("int64") * 10 ** 8 + d.IncidentId.to_numpy("int64")
    mine = inc.org.to_numpy("int64") * 10 ** 8 + inc.incident.to_numpy("int64")
    i = np.searchsorted(mine, key).clip(max=len(mine) - 1)
    use = (mine[i] == key) & (d.ts.to_numpy() - inc.t0.to_numpy()[i] <= o.WINDOW_S)
    n = len(inc)
    v = {"evidence": np.bincount(i[use], minlength=n)}
    alerts = d[KEY + ["AlertId", "ts", "DetectorId", "AlertTitle"]]
    a = alerts[use].assign(i=i[use]).drop_duplicates(["i", "AlertId"])
    v["alerts"] = np.bincount(a.i, minlength=n)
    v["detectors"] = np.bincount(a.drop_duplicates(["i", "DetectorId"]).i, minlength=n)
    for name, c in (("entity_types", "EntityType"), ("techniques", "MitreTechniques")):
        f = np.load(OLD / f"col_{c}.npz")
        v[name] = np.bincount(f["i"][f["v"] >= 0], minlength=n)
    h = alerts.sort_values("ts", kind="stable").drop_duplicates(["OrgId", "AlertId"])  # every alert once, graded incident or not
    past_n = {}
    for name, c in (("title", "AlertTitle"), ("detector", "DetectorId")):
        q = a.drop_duplicates(["i", c])
        t0 = inc.t0.to_numpy()[q.i]
        total, same, last = past(h.OrgId.to_numpy("int64"), h.ts.to_numpy(), h[c].to_numpy("int64"), q.OrgId.to_numpy("int64"), t0, q[c].to_numpy("int64"))
        past_n = np.zeros(n, "int64")
        past_n[q.i] = total
        share = np.full(n, np.inf)
        np.minimum.at(share, q.i.to_numpy(), same / np.maximum(total, 1))  # the rarest title (detector) of the incident
        v[f"{name}_share"] = np.where(past_n > 0, share, -1.)
        if name == "title":
            gap = np.zeros(n)
            np.maximum.at(gap, q.i.to_numpy(), np.where(last >= 0, t0 - last, np.inf))  # its longest silent title
            v["title_gap"] = np.where(past_n > 0, gap, -1.)
    v["past_alerts"] = past_n
    dev = pd.Series(o.unit("orgrisk-dev", np.unique(inc.org)) < o.DEV_SHARE, np.unique(inc.org))[inc.org].to_numpy()
    info = {}
    for name in OWN:
        x = v[name].astype(float)
        apart = [-1.] if "past" not in name and "_" in name and name != "entity_types" else []
        apart += [0.] if "share" in name else [np.inf] if "gap" in name else []
        usual = ~np.isin(x, apart)
        edge = np.unique(np.quantile(x[dev & usual], np.arange(1, 10) / 10, method="inverted_cdf"))
        b = np.searchsorted(edge, x, side="left")
        for k, special in enumerate(apart):
            b[x == special] = len(edge) + 1 + k
        np.savez(OLD / f"col_own_{name}.npz", i=np.arange(n, dtype="int32"), v=b.astype("int32"), n=len(edge) + 1 + len(apart))
        info[name] = dict(edges=edge.tolist(), apart=[str(z) for z in apart], median=float(np.median(x[dev])))
    (OUT / "own_bins.json").write_text(json.dumps(info, indent=1) + "\n")
    print(json.dumps(info, indent=1))


class Part(Incidents):
    def __init__(self, part):
        super().__init__(part)
        x = sparse.load_npz(o.WORK / "X_1h.npz").tocsr()[self.rows]
        name = np.array([v.split("=", 1)[0] for v in json.loads((o.WORK / "vocab_1h.json").read_text())])
        self.b = {k: x[:, name == k] for k in ("t", "d", "dt", "c", "m", "e")}
        self.names = {k: [v for v in np.array(json.loads((o.WORK / "vocab_1h.json").read_text()), object)[name == k]] for k in self.b}
        z = []
        for c in OWN:
            i, v, _ = self.column(f"own_{c}")
            z.append(sparse.csr_matrix((np.ones(len(i), np.float32), (i, v)), (self.n, v.max() + 1)))
        self.b["o"] = sparse.hstack(z, format="csr")
        self.group = np.load(OLD / f"group_{part}.npy")
        real = np.unique(self.key // 10 ** 8)  # OrgId, sorted like self.orgs; the deleted groups are those of the earlier studies
        self.jack = (o.unit("orgrisk-jack", real) * GROUPS).astype(int)[self.org]
        rng = np.random.default_rng(0)
        self.h = {k: m @ rng.random((m.shape[1], 2)) for k, m in self.b.items()}
        self.cache = {}

    def subset(self, s):
        """One row per distinct input of this subset, and the input of every incident."""
        if s not in self.cache:
            h = np.round(sum(self.h[k] for k in blocks(s)), 9)
            first, code = np.unique(h[:, 0] + 1j * h[:, 1], return_index=True, return_inverse=True)[1:]
            self.cache[s] = sparse.hstack([self.b[k] for k in blocks(s)], format="csr")[first], code
        return self.cache[s]


def fit(d, s, model, train, y):
    """Fitted score function and the columns it reads (seen in MIN_DF training incidents)."""
    x, code = d.subset(s)
    g = pd.DataFrame(dict(c=code[train], y=y[train])).value_counts(sort=False).reset_index()
    col = np.flatnonzero((x > 0).T @ np.bincount(code[train], minlength=x.shape[0]) >= o.MIN_DF)
    return o.train(model, x[g.c.to_numpy()][:, col], g.y.to_numpy(), g["count"].to_numpy(float)), col


def split(d, seed, drop, later=False):
    keep = d.jack != drop
    side, half, early, late = halves(d, seed, d.group)
    train, test = (early & keep, late & keep) if later else (half & keep, ~half & keep)
    return side, train, test & np.isin(d.org, d.org[train])


def measure(s, y, org):
    w, k = within_auc(s, y, org)
    return dict(auc=auc(s, y), within=w, within_orgs=k)


def level_labels(d, train, seed):
    """Training labels shuffled among the training incidents of each organisation."""
    r = np.random.default_rng([seed, 11]).random(d.n)
    i = np.flatnonzero(train)
    y = d.y.copy()
    y[i[np.lexsort((d.org[i],))]] = d.y[i[np.lexsort((r[i], d.org[i]))]]
    return y


def job(a):
    drop, seed, s, how = a
    d, out = D, []
    side, train, test = split(d, seed, drop, how == "later")
    y = level_labels(d, train, seed) if how == "base" else d.y
    x, code = d.subset(s)
    for direction, half in enumerate((side, ~side)):
        for model in o.MODELS:
            f, col = fit(d, s, model, train & half, y)
            score = np.round(f(x[:, col]), 9)[code]
            for who, q in (("known", test & half), ("new", test & ~half)):
                key = dict(drop=drop, seed=seed, subset=s, direction=direction, model=model, who=who)
                out.append(dict(key, shuffled="", **measure(score[q], d.y[q], d.org[q])))
                if s == "tdcme" and how == "fits":
                    i = np.flatnonzero(q)
                    other = i[np.random.default_rng([seed, 12]).permutation(len(i))]
                    for c in SHUFFLED:  # the pair moves with either of its columns
                        move = {*c} | ({"dt"} if {*c} & {"t", "d"} else set())
                        z = sparse.hstack([d.b[k][other if k in move else i] for k in blocks(s)], format="csr")
                        out.append(dict(key, shuffled=c, **measure(np.round(f(z[:, col]), 9), d.y[q], d.org[q])))
    return out


def fingerprint():
    h = [hashlib.sha256(b"".join(open(f, "rb").read() for f in fs if Path(f).exists())).hexdigest()[:12] for fs in (("src/feat2.py", "src/feat.py", "src/orgrisk.py"), ("configs/feat2_protocol.json",))]
    return "-".join(h)


def init(part):
    global D
    D = Part(part)


def run(part, name, jobs):
    if not (WORK / f"{name}.parquet").exists():
        rows = [r for x in POOL.imap_unordered(job, jobs) for r in x]
        pd.DataFrame(rows).assign(lock=fingerprint()).to_parquet(WORK / f"{name}.parquet")
        print(name, len(rows), flush=True)


if __name__ == "__main__":
    WORK.mkdir(exist_ok=True), OUT.mkdir(exist_ok=True)
    stage = sys.argv[1]
    if stage == "own":
        own()
        sys.exit()
    part, seeds = sys.argv[2], range(int(sys.argv[3]))
    big_first = sorted(SUBSETS + EXTRA, key=len, reverse=True)
    with Pool(3, init, (part,)) as POOL:
        if stage != "fits":
            run(part, f"{stage}_{part}", [(-1, k, s, stage) for k in seeds for s in big_first if "o" not in s])
        else:
            for g in map(int, sys.argv[4:]) if len(sys.argv) > 4 else range(-1, GROUPS):
                run(part, f"fits_{part}_{g}", [(g, k, s, "fits") for k in seeds for s in big_first])
