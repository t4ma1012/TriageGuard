"""All labelled GUIDE incidents (Train + Test) -> one row per (OrgId, IncidentId) and a sparse alert-time feature matrix.

Only evidence stamped within WINDOW of the incident's first alert is used. IncidentGrade is the label. Identifiers, Action*,
LastVerdict, SuspicionLevel and EvidenceRole never become features (`leak` keeps the last three aside for the audit only).
rows   -> data/interim/orgrisk/rows.parquet          (one streaming pass over both CSVs)
table  -> data/interim/orgrisk/{inc,X,vocab}_<window>.*  and results/orgrisk/data_<window>.json
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.csv as pc
import pyarrow.parquet as pq
from scipy import sparse

PRIMARY = Path("/home/t4ma/projects/PPHM")
WORK, OUT = Path("data/interim/orgrisk"), Path("results/orgrisk")
WINDOWS = {"1h": 3600, "0": 0, "all": np.inf}
KEY = ["OrgId", "IncidentId"]
CAT = ["Category", "MitreTechniques", "IncidentGrade", "EntityType", "EvidenceRole", "SuspicionLevel", "LastVerdict"]
TYPES = {**{c: pa.int32() for c in KEY + ["AlertId", "DetectorId", "AlertTitle"]}, "Timestamp": pa.string(),
         **{c: pa.string() for c in CAT}}


def rows(raw=PRIMARY / "data/raw/guide"):
    writer, n = None, {}
    for split in ("Train", "Test"):
        reader = pc.open_csv(raw / f"GUIDE_{split}.csv", read_options=pc.ReadOptions(block_size=64 << 20),
                             convert_options=pc.ConvertOptions(include_columns=list(TYPES), column_types=TYPES))
        for batch in reader:
            t = pa.table(batch).append_column("test_file", pa.array(np.full(len(batch), split == "Test")))
            writer = writer or pq.ParquetWriter(WORK / "rows.parquet", t.schema)
            writer.write_table(t)
            n[split] = n.get(split, 0) + len(batch)
    writer.close()
    print(n)


def load_rows():
    d = pq.read_table(WORK / "rows.parquet", read_dictionary=CAT).to_pandas()
    d["ts"] = pd.to_datetime(d.pop("Timestamp"), utc=True, format="ISO8601").astype("int64")  # unit handled below
    d["ts"] = d.ts // (10 ** (len(str(int(d.ts.iloc[0]))) - 10))  # seconds
    codes, _ = pd.factorize(d.OrgId.astype("int64") * 10 ** 8 + d.IncidentId, sort=True)
    d["inc"] = codes
    return d


def table(window, d=None):
    d = load_rows() if d is None else d
    n = int(d.inc.max()) + 1
    grade = d.IncidentGrade.cat.codes.to_numpy()
    names = list(d.IncidentGrade.cat.categories)
    known = np.array([bool(names[g]) if g >= 0 else False for g in range(len(names))] + [False])[grade]
    lo, hi = np.full(n, 99), np.full(n, -1)
    np.minimum.at(lo, d.inc[known], grade[known])
    np.maximum.at(hi, d.inc[known], grade[known])
    if (lo[hi >= 0] != hi[hi >= 0]).any():
        raise ValueError("conflicting grades")
    t0 = np.full(n, np.iinfo(np.int64).max)
    np.minimum.at(t0, d.inc.to_numpy(), d.ts.to_numpy())
    first = np.zeros(n, int)
    first[d.inc.to_numpy()[::-1]] = np.arange(len(d))[::-1]
    inc = pd.DataFrame({"org": d.OrgId.to_numpy()[first], "incident": d.IncidentId.to_numpy()[first], "t0": t0,
                        "test_file": d.test_file.to_numpy()[first],
                        "grade": np.array(names + [""], dtype=object)[np.where(hi >= 0, hi, len(names))]})
    keep = np.flatnonzero(hi >= 0)
    new = np.full(n, -1)
    new[keep] = np.arange(len(keep))
    w = d[(new[d.inc] >= 0) & (d.ts.to_numpy() - t0[d.inc] <= window)]
    i_row = new[w.inc]
    a = w.drop_duplicates(["inc", "AlertId"])
    i_al = new[a.inc]
    blocks, vocab = [], []

    def add(i, values, prefix):
        code, cats = pd.factorize(values, sort=True)
        ok = code >= 0
        blocks.append(sparse.coo_matrix((np.ones(ok.sum(), np.float32), (i[ok], code[ok])), (len(keep), len(cats))).tocsr())
        vocab.extend(f"{prefix}={c}" for c in cats)

    add(i_al, a.DetectorId.to_numpy(), "d")
    add(i_al, a.AlertTitle.to_numpy(), "t")
    add(i_al, a.DetectorId.to_numpy().astype("int64") * 10 ** 7 + a.AlertTitle.to_numpy(), "dt")
    add(i_al, a.Category.astype(object).to_numpy(), "c")
    m = a.MitreTechniques.astype(object).fillna("").str.split(";")
    ln = m.str.len().to_numpy()
    flat = np.concatenate(m.to_numpy())
    add(np.repeat(i_al, ln)[flat != ""], flat[flat != ""], "m")
    add(i_row, w.EntityType.astype(object).to_numpy(), "e")
    x = sparse.hstack(blocks, format="csr", dtype=np.float32)
    x.data = np.log1p(x.data)
    inc = inc.iloc[keep].reset_index(drop=True)
    inc["n_alerts"] = np.bincount(i_al, minlength=len(keep))
    h = pd.util.hash_array(np.array([x.indices[s:e].tobytes() + x.data[s:e].tobytes()
                                     for s, e in zip(x.indptr[:-1], x.indptr[1:], strict=True)], dtype=object), categorize=False)
    inc["text"] = pd.factorize(h)[0]  # identical feature rows share a code
    r0 = a[a.ts.to_numpy() == t0[a.inc]].drop_duplicates("inc")
    pair = np.full(len(keep), -1, "int64")
    pair[new[r0.inc]] = r0.DetectorId.to_numpy().astype("int64") * 10 ** 7 + r0.AlertTitle.to_numpy()
    inc["pair"] = pair
    leak = {}
    for c in ("EvidenceRole", "SuspicionLevel", "LastVerdict"):
        s = w[c].astype(object).fillna("")
        for v in sorted(set(s.unique()) - {""}):
            z = np.zeros(len(keep), bool)
            z[i_row[(s == v).to_numpy()]] = True
            leak[f"{c}={v}"] = z
    return inc, x, vocab, pd.DataFrame(leak)


def describe(inc, x):
    tp = inc[inc.grade == "TruePositive"].groupby("org").size().sort_values(ascending=False)
    s = tp / tp.sum()
    t = pd.to_datetime(inc.t0, unit="s")
    return dict(incidents=len(inc), organisations=int(inc.org.nunique()), grades=inc.grade.value_counts().to_dict(),
                features=x.shape[1], distinct_feature_rows=int(inc.text.nunique()), tp=int(tp.sum()), tp_orgs=len(tp),
                tp_orgs_ge5=int((tp >= 5).sum()), largest_org_tp_share=float(s.iloc[0]), top10_tp_share=float(s.iloc[:10].sum()),
                effective_orgs=float(1 / (s ** 2).sum()), tp_per_org_quantiles={str(q): float(tp.quantile(q)) for q in (.1, .25, .5, .75, .9, .99)},
                single_alert_share=float((inc.n_alerts == 1).mean()), t0={str(q): str(t.quantile(q)) for q in (0, .01, .25, .5, .75, 1)},
                test_file={str(k): dict(n=len(g), t_min=str(t[g.index].quantile(.01)), t_max=str(t[g.index].max())) for k, g in inc.groupby("test_file")})


if __name__ == "__main__":
    if sys.argv[1] == "rows":
        rows()
    else:
        d = load_rows()
        for name in sys.argv[2:] or WINDOWS:
            inc, x, vocab, leak = table(WINDOWS[name], d)
            inc.to_parquet(WORK / f"inc_{name}.parquet")
            leak.to_parquet(WORK / f"leak_{name}.parquet")
            sparse.save_npz(WORK / f"X_{name}.npz", x, compressed=False)
            (WORK / f"vocab_{name}.json").write_text(json.dumps(vocab))
            info = describe(inc, x)
            (OUT / f"data_{name}.json").write_text(json.dumps(info, indent=1) + "\n")
            print(name, json.dumps(info))
