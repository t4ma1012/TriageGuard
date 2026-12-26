"""Development only, added after a review: the rarity rule with inverse frequencies from the training organisations alone, so that it knows no
more about the scored organisation than the taught models do -> results/feat4/matched.json. Seconds, one process."""
import json

import numpy as np
import pandas as pd

from src import feat4 as f
from src.orgrisk import WORK

d = f.Queues("dev", "all")
inc = pd.read_parquet(WORK / "inc_all.parquet", columns=["org", "test_file"])
old = ~inc[f.is_dev(u := np.unique(inc.org))[np.searchsorted(u, inc.org)]].test_file.to_numpy()  # same rows as d: all development incidents
assert len(old) == d.n
part = f.fold(u := np.unique(d.org), 0)[np.searchsorted(u, d.org)]
idf, out = d.idf, {}
for s in ("d", "dm", "cme", "tdcme"):
    out[f"all organisations {s}"] = pd.DataFrame(f.per_queue(d, f.bm25(d, s), d.dev))[["p5", "p10", "p20"]].mean().to_dict()
    for unseen in ("ignored", "as rare as possible"):
        rows = []
        for k in range(f.FOLDS):
            train = old & (part != k)
            n = {c: np.asarray((d.b[c][np.flatnonzero(train)] > 0).sum(0)).ravel() for c in s}
            d.idf = {c: np.where((v > 0) | (unseen != "ignored"), np.log((train.sum() + 1) / (v + 1)), 0) for c, v in n.items()}
            rows += f.per_queue(d, f.bm25(d, s), part == k)
        d.idf = idf
        out[f"training organisations {s}, unseen values {unseen}"] = pd.DataFrame(rows)[["p5", "p10", "p20"]].mean().to_dict()
(f.OUT / "matched.json").write_text(json.dumps(out, indent=1) + "\n")
print(pd.DataFrame(out).T.round(3).to_string())
