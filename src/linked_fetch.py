"""Original files named in the CredData metadata -> one bare git store per repository, without checkout and without running
CredData's own script. That script rewrites the values of lines labelled T only, so files it generates reveal the label.

usage: python -m src.linked_fetch CREDDATA_CLONE STORE_DIR   (STORE_DIR holds real leaked secrets: keep it outside git, delete after use)
"""
import binascii
import csv
import hashlib
import json
import os
import subprocess
import sys
from multiprocessing.pool import ThreadPool
from pathlib import Path

ENV = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1"}


def git(store, *a, data=None, timeout=900):
    return subprocess.run(["git", "-C", str(store), *a], input=data, capture_output=True, check=True, env=ENV, timeout=timeout).stdout


def repositories(clone):
    """metadata name -> (commit, url)"""
    snap = json.loads((Path(clone) / "snapshot.json").read_text())
    return {f"{binascii.crc32(binascii.unhexlify(k)):08x}": (k[:40], u) for k, u in snap.items()}


def meta(clone, name):
    with open(Path(clone) / f"meta/{name}.csv", newline="") as f:
        return list(csv.DictReader(f))


def fetch(args):
    clone, out, name, commit, url = args
    store, index = out / f"{name}.git", out / f"{name}.json"
    if index.exists():
        return name, "ok"
    assert url.startswith("https://github.com/"), url
    try:
        store.mkdir(parents=True, exist_ok=True)
        git(store, "init", "-q", "--bare")
        git(store, "config", "remote.origin.url", url)
        git(store, "config", "remote.origin.promisor", "true")
        git(store, "config", "remote.origin.partialclonefilter", "blob:none")
        git(store, "fetch", "-q", "--no-tags", "--depth", "1", "--filter=blob:none", "origin", commit)
        want, blob = {r["FileID"] for r in meta(clone, name)}, {}
        for e in git(store, "ls-tree", "-r", "-z", commit).split(b"\0")[:-1]:
            info, path = e.split(b"\t", 1)
            fid = hashlib.sha256(path).hexdigest()[:8]
            if fid in want and not info.startswith((b"120000", b"160000")):
                blob[fid] = info.split()[2].decode()
        git(store, "fetch", "-q", "--no-tags", "--no-write-fetch-head", "--filter=blob:none", "origin", "--stdin",
            data="\n".join(sorted(set(blob.values()))).encode() + b"\n")
        index.write_text(json.dumps(dict(blob=blob, missing=len(want - set(blob)))))
        return name, "ok"
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as e:
        return name, (getattr(e, "stderr", b"") or b"timeout").decode(errors="replace").strip()[-160:]


if __name__ == "__main__":
    clone, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    res = ThreadPool(6).map(fetch, [(clone, out, n, *cu) for n, cu in repositories(clone).items()], chunksize=1)
    bad = [r for r in res if r[1] != "ok"]
    print(len(res) - len(bad), "ok;", len(bad), "failed", *bad, sep="\n")
