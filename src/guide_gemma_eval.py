"""Exploratory gemma3:4b on GUIDE: build the machine-2 bundle, verify and compare returned predictions."""
import hashlib
import json
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import pandas as pd

from src.eval.metrics import bootstrap_ci, macro_f1
from src.guide_eval import compare, load
from src.llm.guide_gemma import MODEL, request_key

OUT = Path("results/guide_gemma")
BASE_ZIP = "guide_machine2.zip"  # never rewritten; its bytes are copied, so requests.json is identical
README = f"""GUIDE exploratory | Windows PowerShell | Python 3.12 + Ollama | {MODEL}
Extract into a fresh folder, separate from the Qwen3 one. Open PowerShell there. Start Ollama and run:
py -3.12 -m venv .venv
.\\.venv\\Scripts\\python.exe -m pip install -r requirements.txt
ollama pull {MODEL}
ollama list > models.txt
ollama --version > ollama_version.txt
.\\.venv\\Scripts\\python.exe -m src.llm.guide_gemma --check
ollama ps
(The check writes only to .\\check and prints the GPU/CPU split. If PROCESSOR is not 100% GPU, report the
CPU offload: latency is then not comparable, but if the check shows source 'llm' you may continue for quality metrics.)
.\\.venv\\Scripts\\python.exe -m src.llm.guide_gemma

Resume by repeating the last line in the same directory. Keep the JSONL files.
Return guide_gemma_predictions.jsonl (1200 lines), models.txt, ollama_version.txt and
guide_gemma_cache.jsonl. requests.json SHA-256: {{sha}}
Use local Ollama only.
"""


def build(out="guide_gemma_machine2.zip", base=BASE_ZIP):
    with ZipFile(base) as src, ZipFile(out, "w", compression=ZIP_DEFLATED) as z:
        for name in src.namelist():
            if name not in ("src/llm/guide.py", "README.txt"):
                z.writestr(name, src.read(name))
        z.write("src/llm/guide_gemma.py")
        z.writestr("README.txt", README.format(sha=hashlib.sha256(src.read("requests.json")).hexdigest()))


def models_ids(path):
    """name -> short ID from `ollama list`; PowerShell 5.1 `>` writes UTF-16LE with BOM."""
    raw = Path(path).read_bytes()
    text = raw.decode("utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig", errors="ignore")
    return {ln.split()[0]: ln.split()[1] for ln in text.splitlines() if len(ln.split()) > 1}


def read_predictions(path, requests, models_path):
    if MODEL not in models_ids(models_path):
        raise ValueError(f"{MODEL} not listed in {models_path}")
    pred = pd.read_json(path, lines=True)
    expected = {row["alert_id"]: request_key(row) for row in requests}
    if len(pred) != len(expected) or dict(zip(pred.alert_id, pred.cache_key, strict=True)) != expected:
        raise ValueError("Incomplete or mismatched Gemma predictions")
    if (pred.model != MODEL).any() or pred.is_true_positive.dtype != bool or not pred.confidence.between(0, 1).all():
        raise ValueError("Wrong model or invalid prediction")
    return pred


def analyze(pred_path, models_path, qwen_path=None, requests=None, test=None, svm=None, out=OUT):
    from src.guide_bundle import requests_for_eval
    from src.llm.guide import request_key as qwen_key

    requests = requests_for_eval() if requests is None else requests
    test = load("eval") if test is None else test
    svm = pd.read_csv("results/guide/svm.csv") if svm is None else svm
    gem = read_predictions(pred_path, requests, models_path)
    cols = ["alert_id", "is_true_positive", "confidence"]
    df = test.merge(svm, on="alert_id", validate="1:1").merge(gem[cols], on="alert_id", validate="1:1")
    result = dict(status="exploratory, not part of G1 or T30", model=MODEL,
                  fallback=int((gem.source == "fallback").sum()), vs_svm=compare(df))
    if qwen_path:
        qwen = pd.read_json(qwen_path, lines=True)
        if dict(zip(qwen.alert_id, qwen.cache_key, strict=True)) != {r["alert_id"]: qwen_key(r) for r in requests}:
            raise ValueError("Qwen predictions do not match the same requests")
        df = df.merge(qwen[cols].rename(columns=dict(is_true_positive="qwen", confidence="qwen_conf")),
                      on="alert_id", validate="1:1")
        y, w, g, q = (df[c].to_numpy() for c in ["label_tp", "weight", "is_true_positive", "qwen"])
        result["vs_qwen"] = dict(
            delta_ci95=bootstrap_ci(lambda i: macro_f1(y[i], g[i], w[i]) - macro_f1(y[i], q[i], w[i]),
                                    len(y), strata=df.grade, seed=42),
            qwen=macro_f1(y, q, w), gemma=macro_f1(y, g, w), agreement=float((g == q).mean()),
            fallback_qwen=int((qwen.source == "fallback").sum()))
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "comparison.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    return result


if __name__ == "__main__":
    if sys.argv[1:] == ["build"]:
        build()
    elif len(sys.argv) in (4, 5) and sys.argv[1] == "analyze":
        print(json.dumps(analyze(*sys.argv[2:]), indent=2))
    else:
        raise SystemExit("Use: build | analyze PRED.jsonl models.txt [QWEN_PRED.jsonl]")
