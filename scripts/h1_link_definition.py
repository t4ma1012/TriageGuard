"""Does the text filter of the HackerOne link (src/linked_data.h1) change the groups that the locked wording gives? Label-free counts only.
Usage: h1_link_definition.py PARQUET_DIR -> results/linked/h1_definition.json"""
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from src.linked_data import OUT, digest, linked, report_features


def groups(g):
    return set(pd.Series(range(len(g))).groupby(np.asarray(g)).apply(frozenset))


d = pd.concat([pd.read_parquet(f) for f in sorted(Path(sys.argv[1]).rglob("*.parquet"))], ignore_index=True).sort_values("id")
empty = d.vulnerability_information.fillna("").str.strip() == ""
out = dict(all=len(d), states=d.substate.value_counts().to_dict(), dropped_duplicate=int((d.substate == "duplicate").sum()), dropped_empty=int(((d.substate != "duplicate") & empty).sum()))
d = d[(d.substate != "duplicate") & ~empty].reset_index(drop=True)
who, org = d.reporter.map(lambda r: r and r["username"]), d.team.map(lambda t: t["handle"])
used = [report_features(t or "", b) for t, b in zip(d.title, d.vulnerability_information, strict=True)]
locked = [re.findall(r"\w+", ((t or "") + " " + b).lower()) for t, b in zip(d.title, d.vulnerability_information, strict=True)]
a, b = (groups(linked(len(d), org, who, [digest(" ".join(f)) if len(f) >= 5 else None for f in x])) for x in (used, locked))
out.update(kept=len(d), kept_states=d.substate.value_counts().to_dict(), groups_used=len(a), groups_locked_wording=len(b), items_in_differing_groups=len(set().union(*(a ^ b))))
(OUT / "h1_definition.json").write_text(json.dumps(out, indent=1) + "\n")
print(out)
