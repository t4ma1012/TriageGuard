"""Are GUIDE's published integer codes ordered by how often they occur? No label used. -> results/feat/code_order.json"""
import json

from scipy.stats import spearmanr

from src.feat_data import OUT, OWNER, column

out = {}
for c in ["OrgId", "IncidentId", "AlertId", "DetectorId", "AlertTitle", *OWNER]:
    v = column(c)
    f = (v[v != v.max()] if c in OWNER else v).value_counts()
    out[c] = float(spearmanr(f.index, f.to_numpy())[0])
(OUT / "code_order.json").write_text(json.dumps(out, indent=1) + "\n")
print({k: round(v, 3) for k, v in out.items()})
