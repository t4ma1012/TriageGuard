"""Does the choice of columns change how often a threshold calibrated for 5% missed TPs goes over budget at new organisations?

Models, grid, RCPS rule and split seeds are those of src/orgrisk.py. Each fit is scored under several calibration/test splits of the
organisations it has not seen: by incident, by alert-sharing group, by organisation. `random` refits with organisations on all sides.
sets PART FITS [NAME..]  -> data/interim/feat/sets_PART_NAME.parquet
jack PART FITS NAME      -> the paper's columns and NAME with every organisation group deleted, setsjack_PART_G.parquet
"""
import json
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import sparse

from src import orgrisk as o
from src.feat import GROUPS, auc, fingerprint
from src.feat_data import WORK

ALPHA, RESPLITS = .05, 10
o.THREADS = 3  # leaves the fitted trees unchanged
IDS = ["DeviceId", "DeviceName", "AccountSid", "AccountUpn", "AccountObjectId", "AccountName", "IpAddress", "Url", "Sha256", "FileName", "FolderPath", "NetworkMessageId", "EmailClusterId",
       "RegistryKey", "RegistryValueName", "RegistryValueData", "ApplicationId", "ApplicationName", "OAuthApplicationId", "ResourceIdName"]
PLACE, CONTEXT = ["CountryCode", "State", "City"], ["OSFamily", "OSVersion", "ThreatFamily", "ResourceType", "Roles", "AntispamDirection"]
RULE, TAX, ENT = ["d", "t", "dt"], ["c", "m"], ["e"]
FULL = RULE + TAX + ENT
# name -> (column blocks, least number of fit organisations a value must occur in)
SETS = {"full": (FULL, 1), "no rule codes": (TAX + ENT, 1), "no category or technique": (RULE + ENT, 1), "no entity type": (RULE + TAX, 1),
        "only rule codes": (RULE, 1), "only category and technique": (TAX, 1), "only entity type": (ENT, 1), "plus places": (FULL + PLACE, 1), "plus identifiers": (FULL + IDS, 1),
        "only identifiers": (IDS, 1), "plus organisation": (FULL + ["OrgId"], 1), "only title": (["t"], 1), "no detector": (["t"] + TAX + ENT, 1), "title, technique, entity type": (["t", "m", "e"], 1), **{f"shared by {k}": (FULL, k) for k in (2, 5, 10, 20)}}
D = RAW = None
plain_train = o.train


def train(*a):
    """orgrisk.train, keeping the first scores (every distinct input) so that AUC does not depend on the threshold grid."""
    f = plain_train(*a)

    def g(x):
        global RAW
        s = f(x)
        RAW = s if RAW is None else RAW
        return s
    return g


o.train = train


def features(blocks):
    """All incidents x the chosen blocks, and the block of every column. Extra columns are 0/1 per value; rare ones could never pass MIN_DF."""
    x = sparse.load_npz(o.WORK / "X_1h.npz").tocsr()
    name = np.array([v.split("=", 1)[0] for v in json.loads((o.WORK / "vocab_1h.json").read_text())])
    keep = np.isin(name, blocks)
    parts = [x[:, keep]]
    for c in blocks:
        if c not in FULL:
            f = np.load(WORK / f"col_{c}.npz")
            ok = f["v"] >= 0
            z = sparse.csr_matrix((np.ones(ok.sum(), np.float32), (f["i"][ok], f["v"][ok])), (x.shape[0], int(f["n"])))
            parts.append(z[:, np.bincount(z.indices, minlength=z.shape[1]) >= o.MIN_DF])
    return sparse.hstack(parts, format="csr") if len(parts) > 1 else parts[0]


def distinct(x):
    """First row and code of identical rows, by two random projections."""
    h = np.round(x @ np.random.default_rng(0).random((x.shape[1], 2)), 9)
    _, first, code = np.unique(h, axis=0, return_index=True, return_inverse=True)
    return first, code.ravel()


class Part(o.Data):
    """orgrisk.Data with other columns: same organisations, seeds and label-free grid source."""

    def __init__(self, part, blocks, drop=None):
        inc = pd.read_parquet(o.WORK / "inc_1h.parquet")
        orgs, code = np.unique(inc.org.to_numpy(), return_inverse=True)
        dev = o.unit("orgrisk-dev", orgs) < o.DEV_SHARE
        whole = {"dev": dev, "confirm": ~dev}[part]
        use = whole if drop is None else whole & ((o.unit("orgrisk-jack", orgs) * GROUPS).astype(int) != drop)
        rows = np.flatnonzero(use[code])
        self.orgs, self.org = np.unique(code[rows], return_inverse=True)
        d, self.n_org = inc.iloc[rows], len(self.orgs)
        self.y, self.t0, self.pair = d.grade.eq(o.TP).to_numpy(), d.t0.to_numpy(), d.pair.to_numpy()
        self.key = d.org.to_numpy("int64") * 10 ** 8 + d.incident.to_numpy("int64")
        self.group = np.load(WORK / f"group_{part}.npy")[use[code][np.flatnonzero(whole[code])]]
        self.okey = d.org.to_numpy("int64") + 1
        x = features(blocks)
        first, self.text = distinct(x[rows])
        self.x, self.gx, self.gw = x[rows][first], None, None
        if part == "confirm":
            z = x[np.flatnonzero(dev[code])]
            f, c = distinct(z)
            self.gx, self.gw = z[f], np.bincount(c)

    def shared(self, fit, k):
        """This data restricted to columns that occur in at least k organisations of the fit part."""
        if k <= 1:
            return self
        p = np.unique(self.org[fit].astype("int64") * self.x.shape[0] + self.text[fit])
        b = sparse.csr_matrix((np.ones(len(p), np.float32), (p // self.x.shape[0], p % self.x.shape[0])), (self.n_org, self.x.shape[0])) @ (self.x > 0).astype(np.float32)
        col = np.flatnonzero(np.bincount(b.indices[b.data > 0], minlength=self.x.shape[1]) >= k)
        q = object.__new__(Part)
        q.__dict__ = dict(self.__dict__, x=self.x[:, col], gx=None if self.gx is None else self.gx[:, col])
        return q


def limits(n):
    """Most calibration misses that still pass the exact binomial test, for every number of calibration TPs."""
    m = np.arange(n + 1)
    k = o.stats.binom.ppf(o.DELTA, m, ALPHA)
    return np.where(o.stats.binom.cdf(k, m, ALPHA) <= o.DELTA, k, k - 1)


def outcome(lev, y, cal, n_lev, limit):
    """Per-TP RCPS on the calibration rows; missed share and closed share on the others."""
    c = np.bincount(lev[cal & y], minlength=n_lev + 1)[:-1].cumsum()
    k = o.last(c <= limit[(cal & y).sum()])
    return float((lev[~cal & y] <= k).mean()), float((lev[~cal] <= k).mean())


def missed_at(s, y, share):
    """Share of TPs among the lowest-scored `share` of incidents; a tied block at the edge counts in proportion."""
    r = np.unique(s, return_inverse=True)[1]
    n, p = np.bincount(r), np.bincount(r, y)
    left = np.clip(share * len(y) - (n.cumsum() - n), 0, n) / n
    return float((left * p).sum() / p.sum())


def job(a):
    name, blocks_k, seed, light = a
    d, k = D, blocks_k
    fit_org = o.unit(f"split{seed}", d.orgs)[d.org] < .4
    fits = [("org", fit_org)] + ([] if light else [("random", o.unit_rows(f"mix{seed}", d.key) < .4)])
    out = []
    for kind, fit in fits:
        q, pool = d.shared(fit, k), ~fit
        for model in o.MODELS:
            global RAW
            RAW = None
            lev, g = o.fit_scores(q, model, fit)
            lev, y, raw = lev[pool], d.y[pool], np.round(RAW, 9)[d.text[pool]]
            a, miss10 = auc(raw, y), missed_at(raw, y, .10)
            mixed = lev.copy()
            mixed[y] = np.random.default_rng([seed, 5]).permutation(lev[y])  # TP scores no longer belong to organisations
            keys = dict(same=d.key, group=d.group, new=d.okey, shuffled=d.okey) if kind == "org" else dict(random=d.key)
            for arm, key in keys.items():
                r = np.array([outcome(mixed if arm == "shuffled" else lev, y, o.unit_rows(f"half{seed}-{s}", key[pool]) < .5, g, LIM) for s in range(RESPLITS)])
                out.append(dict(set=name, seed=seed, model=model, arm=arm, auc=a, miss10=miss10, missed=r[:, 0].mean(), exceed=(r[:, 0] > ALPHA + o.EPS).mean(), sd=r[:, 0].std(), closed=r[:, 1].mean()))
    return out


def init(part, blocks, drop):
    global D, LIM
    D = Part(part, blocks, drop)
    LIM = limits(int(D.y.sum()))


def run(part, which, seeds, path, drop=None, light=False):
    if Path(path).exists():
        return
    parts = []
    for blocks in {tuple(SETS[n][0]) for n in which}:  # one load of the data per column choice
        jobs = [(n, SETS[n][1], s, light) for n in which if tuple(SETS[n][0]) == blocks for s in seeds]
        with Pool(3, init, (part, list(blocks), drop)) as p:
            parts += [r for x in p.imap_unordered(job, jobs) for r in x]
        print(path.name, blocks, len(jobs), flush=True)
    pd.DataFrame(parts).assign(lock=fingerprint()).to_parquet(path)


if __name__ == "__main__":
    stage, part = sys.argv[1:3]
    if stage == "sets":
        for n in sys.argv[4:] or SETS:
            run(part, [n], range(int(sys.argv[3])), WORK / f"sets_{part}_{n.replace(' ', '_')}.parquet")
    elif stage == "jack":
        for g in range(GROUPS):
            run(part, ["full", sys.argv[4]], range(int(sys.argv[3])), WORK / f"setsjack_{part}_{g}.parquet", g, True)
