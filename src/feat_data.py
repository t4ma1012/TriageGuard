"""Every column of GUIDE: what it holds (no label used) and one value list per incident for src/feat.py.

wide   both CSVs, all columns -> data/interim/feat/wide.parquet (same row order as orgrisk's rows.parquet)
card   one record per column over all rows, labelled or not -> results/feat/card.json
lists  distinct (incident, value) pairs within 1 h of the first alert -> data/interim/feat/col_<name>.npz
"""
import json
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.csv as pc
import pyarrow.parquet as pq

from src import orgrisk as o
from src.orgrisk_data import KEY, PRIMARY, WINDOWS, load_rows

WORK, OUT = Path("data/interim/feat"), Path("results/feat")
TEXT = ["Timestamp", "Category", "MitreTechniques", "IncidentGrade", "ActionGrouped", "ActionGranular", "EntityType", "EvidenceRole", "ThreatFamily", "ResourceType",
        "Roles", "AntispamDirection", "SuspicionLevel", "LastVerdict"]
SKIP = {"Usage"}  # exists only in the test file and names the Kaggle split
# entity type whose rows describe the column; used to test that the modal code stands for "nothing here"
OWNER = {"DeviceId": ["Machine"], "DeviceName": ["Machine"], "OSFamily": ["Machine"], "OSVersion": ["Machine"], "Sha256": ["File", "Process"], "FileName": ["File", "Process"],
         "FolderPath": ["File", "Process"], "IpAddress": ["Ip"], "Url": ["Url"], "AccountSid": ["User", "Mailbox"], "AccountUpn": ["User", "Mailbox", "MailMessage", "MailboxConfiguration"], "AccountObjectId": ["User", "Mailbox"],
         "AccountName": ["User", "Mailbox"], "NetworkMessageId": ["MailMessage"], "RegistryKey": ["RegistryKey", "RegistryValue"], "RegistryValueName": ["RegistryValue"],
         "RegistryValueData": ["RegistryValue"], "ApplicationId": ["CloudApplication"], "ApplicationName": ["CloudApplication"], "OAuthApplicationId": ["OAuthApplication"],
         "ResourceIdName": ["AzureResource"], "CountryCode": ["Ip"], "State": ["Ip"], "City": ["Ip"]}


def wide(raw=PRIMARY / "data/raw/guide"):
    writer = None
    for split in ("Train", "Test"):
        names = open(raw / f"GUIDE_{split}.csv").readline().strip().split(",")
        types = {c: pa.string() if c in TEXT or c in SKIP else pa.int64() if c == "Id" else pa.float64() if c == "EmailClusterId" else pa.int32() for c in names}
        for batch in pc.open_csv(raw / f"GUIDE_{split}.csv", read_options=pc.ReadOptions(block_size=64 << 20), convert_options=pc.ConvertOptions(
                include_columns=[c for c in names if c not in SKIP], column_types=types, strings_can_be_null=True, null_values=[""])):
            t = pa.table(batch)
            writer = writer or pq.ParquetWriter(WORK / "wide.parquet", t.schema, compression="zstd")
            writer.write_table(t)
    writer.close()


def names():
    return pq.read_schema(WORK / "wide.parquet").names


def column(c):
    return pq.read_table(WORK / "wide.parquet", columns=[c], read_dictionary=[c] if c in TEXT else None).to_pandas()[c]


def card_row(s, org, entity, c):
    """No labels. Shares are over rows; `one_org` counts values met in a single organisation."""
    code, cats = pd.factorize(s, sort=True)
    n, blank = len(code), code < 0
    size = np.bincount(code[~blank], minlength=len(cats))
    top = int(size.argmax())
    r = dict(column=c, distinct=len(cats), blank=float(blank.mean()), top=str(cats[top]), top_share=float(size[top] / n))
    filled = ~blank
    if c in OWNER:
        own = np.isin(entity, OWNER[c])
        m = code == top
        r.update(top_is_largest_code=bool(top == len(cats) - 1), top_when_other_entity=float(m[~own].mean()), top_when_own_entity=float(m[own].mean()),
                 top_orgs=float(len(np.unique(org[m])) / len(np.unique(org))))
        filled = filled & ~m
    pairs = np.unique(code[filled].astype("int64") * 10 ** 5 + org[filled]) // 10 ** 5
    orgs = np.bincount(pairs, minlength=len(cats))
    used = orgs > 0
    f = np.bincount(code[filled], minlength=len(cats))
    often = f >= 20
    second = f.max() if f.any() else 0
    r.update(filled=float(filled.mean()), values=int(used.sum()), top_filled_share=float(second / max(f.sum(), 1)), one_org_values=float((orgs[used] == 1).mean()),
             one_org_rows=float(f[orgs == 1].sum() / f.sum()), frequent_values=int(often.sum()), one_org_frequent=float((orgs[often] == 1).mean()) if often.any() else None,
             orgs_median=float(np.median(orgs[used])))
    return r


def card_job(c):
    return card_row(column(c), ORG, ENTITY, c)


def card():
    global ORG, ENTITY  # read by the forked workers
    ORG, entity = pd.factorize(column("OrgId"))[0], column("EntityType")
    ENTITY, org = entity.astype(object).to_numpy(), ORG
    with Pool(3) as p:
        rows = p.map(card_job, names(), chunksize=1)
    by = entity.value_counts()
    (OUT / "card.json").write_text(json.dumps(dict(rows=len(org), organisations=int(org.max() + 1), entity_types=by.to_dict(), columns=rows), indent=1) + "\n")


def pairs(i, v, blank):
    """Distinct (incident, value); an incident with any real value drops its blanks, so it is either blank (-1) or filled."""
    v = np.where(blank, -1, v)
    p = pd.DataFrame(dict(i=i, v=v)).drop_duplicates()
    has = np.zeros(i.max() + 1, bool)
    has[p.i[p.v >= 0]] = True
    p = p[(p.v >= 0) | ~has[p.i]].sort_values(["i", "v"])
    return p.i.to_numpy("int32"), p.v.to_numpy("int32")


def list_job(c):
    i = ROW
    if c == "Timestamp":
        ii, v = pairs(i, HOUR, np.zeros(len(i), bool))
        n = 24
    elif c == "MitreTechniques":
        s = column(c)[USE].astype(object).fillna("").str.split(";")
        flat = pd.factorize(np.concatenate(s.to_numpy()), sort=True)
        ii, v = pairs(np.repeat(i, s.str.len()), flat[0], flat[1][flat[0]] == "")
        n = len(flat[1])
    else:
        code, cats = pd.factorize(column(c)[USE], sort=True)
        text = cats.astype(str).to_numpy()
        ii, v = pairs(i, code, (code < 0) | (text[code] == BLANK[c] if c in OWNER else False))
        n = len(cats)
    np.savez(WORK / f"col_{c}.npz", i=ii, v=v, n=n)
    m = len(np.unique(ii))
    return c, n, m, len(np.unique(ii[v >= 0])) / m


def lists():
    d = load_rows()
    assert (d.OrgId.to_numpy() == column("OrgId").to_numpy()).all() and (d.AlertId.to_numpy() == column("AlertId").to_numpy()).all()
    inc = pd.read_parquet(o.WORK / "inc_1h.parquet")
    key, mine = (x.to_numpy("int64") for x in (d.OrgId.astype("int64") * 10 ** 8 + d.IncidentId, inc.org.astype("int64") * 10 ** 8 + inc.incident))
    i = np.searchsorted(mine, key).clip(max=len(mine) - 1)
    use = (mine[i] == key) & (d.ts.to_numpy() - inc.t0.to_numpy()[i] <= WINDOWS["1h"])
    global USE, ROW, HOUR, BLANK  # read by the forked workers
    USE, ROW, HOUR = use, i[use], d.ts.to_numpy()[use] // 3600 % 24
    del d, key
    about = {r["column"]: r for r in json.loads((OUT / "card.json").read_text())["columns"]}
    assert all(about[c]["top_is_largest_code"] and about[c]["top_when_other_entity"] > .999 for c in OWNER)  # the evidence that the modal code means blank
    BLANK = {c: r["top"] for c, r in about.items()}
    with Pool(3) as p:
        for c, n, m, share in p.imap_unordered(list_job, [c for c in names() if c != "IncidentGrade"]):
            assert m == len(inc), c
            print(c, n, round(share, 4), flush=True)


if __name__ == "__main__":
    dict(wide=wide, card=card, lists=lists)[sys.argv[1]]()
