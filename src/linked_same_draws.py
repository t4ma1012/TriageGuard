"""Post-hoc, asked for by the second review: item-level splits on the very re-splits that the permutation control used (the first
`scramble_resplits` of each fit), so that the three shares are compared on equal draws. -> results/linked/same_draws.json"""
import json
from multiprocessing import Pool

import pandas as pd

from src import linked as k
from src.linked_data import OUT, WORK

N = k.P["scramble_resplits"]


def job(seed):
    d, fit = k.D, k.fit_mask(k.D, seed)
    pool, out = ~fit[d.y], []
    for name in k.o.MODELS:
        lev, g = k.o.fit_scores(d, name, fit)
        lv = lev[d.y][pool]
        r = dict(seed=seed, model=name)
        for arm, key in (("item", d.key), ("group", d.group)):
            v = [k.halves(key[d.y][pool], seed, s) for s in range(N)]
            r[arm] = sum(k.exceeds(lv, h, ~h, g, k.LIM) for h in v) / N
        out.append(r)
    return out


if __name__ == "__main__":
    res = {}
    for s in ("cred", "h1"):
        with Pool(3, k.init, (s, {})) as p:
            t = pd.DataFrame([r for x in p.imap_unordered(job, range(k.FITS)) for r in x]).rename(columns={"item": "single"})
        m = pd.read_parquet(WORK / f"main_{s}.parquet").query("kind == 'scramble'")
        old = m[m.scramble == 0].set_index(["seed", "model"]).exceed
        new = t.set_index(["seed", "model"]).group
        assert (old.sort_index() == new.sort_index()).all()  # the locked run is reproduced exactly on the grouped arm
        res[s] = dict(item=float(t.single.mean()), group=float(t.group.mean()), permuted=float(m[m.scramble > 0].exceed.mean()), resplits=N)
        print(s, res[s], flush=True)
    (OUT / "same_draws.json").write_text(json.dumps(res, indent=1) + "\n")
