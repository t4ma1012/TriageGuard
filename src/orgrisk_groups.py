"""Post-hoc audit: the same exact-risk population as orgrisk_run.audit_job, calibration units drawn with replacement being
single TPs, alert-sharing groups of TPs, or whole organisations -> results/orgrisk/group_audit.json"""
import json
from multiprocessing import Pool

import numpy as np
import pandas as pd

from src import orgrisk as o
from src import orgrisk_checks as c

FITS, DRAWS, ALPHA = 20, 300, .05


def job(seed):
    d, out = c.D, []
    rng = np.random.default_rng([seed, 13])
    fit = o.unit(f"split{seed}", d.orgs)[d.org] < .4
    t = np.flatnonzero(~fit & d.y)
    for name in o.MODELS:
        lev, g = o.fit_scores(d, name, fit)
        lv = lev[t]
        true = np.bincount(lv, minlength=g + 1)[:-1].cumsum() / len(t)
        for unit, code in (("TP", np.arange(len(t))), ("alert group", d.group[t]), ("organisation", d.org[t])):
            u = np.unique(code, return_inverse=True)[1]
            n, risk = u.max() + 1, []
            for _ in range(DRAWS):
                w = np.bincount(rng.integers(0, n, n // 2), minlength=n)[u]  # half the units, as in the locked audit
                closed = np.bincount(lv, weights=w, minlength=g + 1)[:-1].cumsum()
                k = o.last(o.stats.binom.cdf(closed, w.sum(), ALPHA) <= o.DELTA)
                risk.append(true[k] if k >= 0 else 0.)
            size = np.bincount(u)
            risk = np.array(risk)
            out.append(dict(unit=unit, model=name, mean=risk.mean(), exceed=(risk > ALPHA + o.EPS).mean(), sd=risk.std(), units=int(n), effective=len(t) ** 2 / (size ** 2).sum()))
    return out


if __name__ == "__main__":
    with Pool(3, c.init, (c.groups(o.Data()),)) as p:
        t = pd.DataFrame(sum(p.map(job, range(FITS), chunksize=1), []))
    s = t.groupby(["unit", "model"]).mean()
    (o.OUT / "group_audit.json").write_text(json.dumps(dict(fits=FITS, draws=DRAWS, rows=s.round(5).reset_index().to_dict("records")), indent=1) + "\n")
    print(s.round(3).to_string())
