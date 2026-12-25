"""Recompute the development-part numbers behind the repair (they chose it; they are not results) -> results/orgrisk/dev_fix.json"""
import json
import sys
from multiprocessing import Pool

import pandas as pd

sys.path.insert(0, ".")
from src import orgrisk as o  # noqa: E402
from src import orgrisk_run as r  # noqa: E402

if __name__ == "__main__":
    with Pool(4, r.init, (dict(part="dev"),)) as p:
        d = pd.DataFrame(sum(p.starmap(r.fix_rows, [(s, (.05,), (3,)) for s in range(60)], chunksize=1), []))
    d = d[d.method == "crc_org"]
    out = {k: d[(d["mode"] == m) & (d.balanced == b)][["inc", "coverage"]].mean().round(5).to_dict() for k, m, b in (("baseline", "none", 0), ("repair", "replace", .5))}
    (o.OUT / "dev_fix.json").write_text(json.dumps(dict(splits=60, **out), indent=1) + "\n")
    print(out)
