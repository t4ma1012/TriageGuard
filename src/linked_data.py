"""Two sources with organisations and linked items -> items_<name>.parquet and X_<name>.npz in data/interim/linked.

cred  CredData: unit = flagged line, positive = labelled T, organisation = repository owner,
      linked = same file, or same longest digit-bearing string of 8+ characters, within the owner
h1    HackerOne disclosed reports: unit = report, positive = resolved, organisation = programme,
      linked = same reporter, or same text, within the programme

Features come from what was visible before the decision and are computed identically for every label. For CredData that is the
original line, never ValueStart/ValueEnd, Category, PredefinedPattern, CryptographyKey or LineEnd (their presence depends on
the label) and never the files made by CredData's script (it rewrites only T values). Strings from the line are kept as shapes
and hashed columns, so no secret and no reporter name is written.

usage: python -m src.linked_data cred CREDDATA_CLONE STORE_DIR | h1 PARQUET_DIR
"""
import json
import re
import sys
from collections import Counter
from hashlib import blake2b
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import sparse
from scipy.sparse.csgraph import connected_components

from src import linked_fetch as lf

WORK, OUT = Path("data/interim/linked"), Path("results/linked")
RUN = re.compile(r"[A-Za-z0-9+/_=\-]{8,}")
WORD = re.compile(r"[A-Z]?[a-z]+|[A-Z]+(?![a-z])")
KEYWORD = re.compile(r"([A-Za-z]+)[\"'\])]*\s*[:=]")
MAX_LINE, MAX_REPORT = 2000, 20000


def digest(s):
    return int.from_bytes(blake2b(s.encode(errors="replace"), digest_size=8).digest(), "big") >> 1


def words(text):
    return [w.lower() for w in WORD.findall(text) if 3 <= len(w) <= 20]


def shape(run):
    p = np.array(list(Counter(run).values())) / len(run)
    kind = "hex" if re.fullmatch(r"[0-9a-fA-F-]+", run) else "".join(k for k, r in (("a", "[a-z]"), ("A", "[A-Z]"), ("0", r"\d"), ("+", r"[+/_=\-]")) if re.search(r, run))
    size = next((f"<{b}" for b in (12, 16, 24, 32) if len(run) < b), f"={len(run)}" if len(run) in (32, 40, 64) else f"<{40 if len(run) < 40 else 64}" if len(run) < 64 else ">64")
    return f"r={kind}", f"l={kind}{size}", f"h={-(p * np.log2(p)).sum() * 2 // 1:.0f}"


def line_features(line, path):
    line = line[:MAX_LINE]
    f = [f"w={w}" for w in words(line)] + [f"k={k.lower()}" for k in KEYWORD.findall(line)] + [f"p={c}" for c in line if not c.isalnum() and c.isascii()]
    f += [s for r in RUN.findall(line) for s in shape(r)] + [f"n={len(line).bit_length()}", f"x={Path(path).suffix.lower()}"]
    return f + [f"s={s}" for s in path.split("/")[2:-1]]  # scope words kept by CredData, such as test or example


def longest(line):
    r = [x for x in RUN.findall(line[:MAX_LINE]) if re.search(r"\d", x)]
    return max(r, key=len, default=None)


def report_features(title, body):
    text = re.sub(r"█+|\[?redacted\]?", " ", f"{title}\n{body}"[:MAX_REPORT], flags=re.I)  # redaction happens after the decision
    return [f"w={w}" for w in words(text)]


def linked(n, org, *keys):
    """Connected components of items sharing (organisation, key); a key of None links nothing."""
    e = [(i, (o, j, k)) for j, ks in enumerate(keys) for i, (o, k) in enumerate(zip(org, ks, strict=True)) if k is not None]
    code = pd.factorize(pd.Series([x[1] for x in e]))[0]
    m = code.max() + 1
    g = sparse.coo_matrix((np.ones(len(e)), ([x[0] for x in e], n + code)), (n + m, n + m))
    return pd.factorize(connected_components(g, directed=False)[1][:n])[0]


def matrix(features):
    """-> counts, and which columns are CredData scope words"""
    col, scope = {}, set()
    i, j, v = [], [], []
    for r, f in enumerate(features):
        for k, c in Counter(f).items():
            i.append(r), j.append(col.setdefault(digest(k), len(col))), v.append(np.log1p(c))
            if k.startswith("s="):
                scope.add(col[digest(k)])
    return sparse.coo_matrix((np.array(v, np.float32), (i, j)), (len(features), len(col))).tocsr(), np.array(sorted(scope), int)


def cred(clone, store):
    clone, store = Path(clone), Path(store)
    rows, feats, lost = [], [], Counter()
    for name, (_, url) in lf.repositories(clone).items():
        m = lf.meta(clone, name)
        if not (store / f"{name}.json").exists():
            lost.update(rows_repo_gone=len(m), repos_gone=1)
            continue
        blob, text = json.loads((store / f"{name}.json").read_text())["blob"], {}
        units = {}
        for r in m:
            units.setdefault((r["FileID"], r["FilePath"], int(r["LineStart"])), set()).add(r["GroundTruth"])
        for (fid, path, start), lab in units.items():
            if fid not in text:
                raw = lf.git(store / f"{name}.git", "cat-file", "blob", blob[fid]) if fid in blob else None
                text[fid] = None if raw is None else raw.decode("utf-8", "replace").replace("\r\n", "\n").replace("\r", "\n").split("\n")
            if text[fid] is None or start > len(text[fid]):
                lost["units_file_or_line_gone"] += 1
                continue
            line = text[fid][start - 1]
            value = longest(line)
            feats.append(line_features(line, path))
            rows.append(dict(org=url.lower().split("/")[3], repo=name, file=fid, value=None if value is None else digest(value), key=digest(f"{name}|{fid}|{start}"),
                             y="T" in lab, x_only=lab == {"X"}, mixed=len(lab) > 1))
    d = pd.DataFrame(rows)
    d["group"] = linked(len(d), d.org, d.repo + d.file, d.value.astype(object).where(d.value.notna(), None))
    d["group_file"] = linked(len(d), d.org, d.repo + d.file)
    return d, feats, dict(lost)


def h1(folder):
    d = pd.concat([pd.read_parquet(f) for f in sorted(Path(folder).glob("*.parquet"))], ignore_index=True).sort_values("id")
    body = d.vulnerability_information.fillna("").str.strip()
    d = d[(d.substate != "duplicate") & (body != "")].reset_index(drop=True)
    who = d.reporter.map(lambda r: r and r["username"])
    feats = [report_features(t or "", b) for t, b in zip(d.title, d.vulnerability_information, strict=True)]
    out = pd.DataFrame(dict(org=d.team.map(lambda t: t["handle"]), key=[digest(f"h1|{i}") for i in d.id], y=d.substate == "resolved", informative=d.substate == "informative"))
    out["group"] = linked(len(d), out.org, who, [digest(" ".join(f)) if len(f) >= 5 else None for f in feats])
    out["group_reporter"] = linked(len(d), out.org, who)
    return out, feats, {}


def describe(d, x):
    def conc(n):
        n = np.sort(n[n > 0])[::-1]
        return dict(units=len(n), ge5=int((n >= 5).sum()), largest=int(n[0]), top10_share=float(n[:10].sum() / n.sum()), effective=float(n.sum() ** 2 / (n ** 2).sum()))
    p = d[d.y]
    size = d.group.map(d.group.value_counts())
    return dict(items=len(d), organisations=int(d.org.nunique()), positives=int(d.y.sum()), columns=x.shape[1], distinct_rows=int(d.text.nunique()),
                positives_by_organisation=conc(p.org.value_counts().to_numpy()), positives_by_group=conc(p.group.value_counts().to_numpy()),
                positives_in_shared_groups=float((size[d.y] > 1).mean()), items_in_shared_groups=float((size > 1).mean()))


if __name__ == "__main__":
    name = sys.argv[1]
    d, feats, lost = {"cred": cred, "h1": h1}[name](*sys.argv[2:])
    x, scope = matrix(feats)
    d["text"] = pd.factorize(pd.Series([digest(str(sorted(Counter(f).items()))) for f in feats]))[0]
    d["in_largest"] = d.org == d.org[d.y].mode()[0]
    assert d.key.is_unique and d.groupby("group").org.nunique().max() == 1
    WORK.mkdir(parents=True, exist_ok=True), OUT.mkdir(parents=True, exist_ok=True)
    d.to_parquet(WORK / f"items_{name}.parquet"), sparse.save_npz(WORK / f"X_{name}.npz", x), np.save(WORK / f"scope_{name}.npy", scope)
    info = dict(describe(d, x), lost=lost)
    (OUT / f"data_{name}.json").write_text(json.dumps(info, indent=1) + "\n")
    print(json.dumps(info, indent=1))
