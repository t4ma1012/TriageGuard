"""Ranking quality per arm (exploratory, not in the locked protocol): does the usual random split also flatter the model?"""
import json
from multiprocessing import Pool

import pandas as pd
from sklearn.metrics import roc_auc_score

from src import orgrisk as o


def job(seed):
    d, out = o.Data(), []
    for arm, (fit, _, test) in o.arms(d, seed).items():
        if arm in ("new_org", "random", "temporal"):
            for name in o.MODELS:
                lev, _ = o.fit_scores(d, name, fit)
                out.append(dict(arm=arm, model=name, auc=roc_auc_score(d.y[test], lev[test])))
    return out


if __name__ == "__main__":
    with Pool(2) as p:
        t = pd.DataFrame(sum(p.map(job, range(6), chunksize=1), []))
    s = t.groupby(["arm", "model"]).auc.agg(["mean", "min", "max"]).round(4)
    (o.OUT / "auc.json").write_text(json.dumps(dict(splits=6, rows=s.reset_index().to_dict("records")), indent=1) + "\n")
    print(s.to_string())
