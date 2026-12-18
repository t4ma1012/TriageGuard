"""Exploratory GUIDE prompt sensitivity: Wazuh system prompt (old runs) vs GUIDE-grounded prompt, Qwen3 x Gemma3.
`build` writes output/GUIDE-prompt-machine2.zip; `analyze DIR` compares the returned runs with the saved ones."""
import hashlib
import json
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import pandas as pd

from src.eval.metrics import bootstrap_ci, macro_f1
from src.guide_eval import compare, load
from src.guide_gemma_eval import models_ids
from src.llm.guide_prompt import ARMS

OUT = Path("results/guide_prompt")
PROMPT = Path(__file__).parent / "llm" / "guide_system.txt"
BASE_ZIP = "guide_machine2.zip"  # never rewritten; its bytes are copied
ORIGINAL = {"qwen": "results/guide/guide_predictions.jsonl",
            "gemma": "results/guide_gemma/guide_gemma_predictions.jsonl"}
README = """GUIDE thử nghiệm prompt | Windows PowerShell | Python 3.12 + Ollama | i7-13620H, RTX 4050 Laptop 6 GB
Thay đúng một thứ so với hai lần chạy cũ: system prompt (Wazuh -> prompt cho incident GUIDE). Giữ nguyên ví dụ
few-shot, văn bản incident, 1.200 ID, schema, options từng model (Qwen3 có think=False, Gemma không có), thử lại, fallback.
Chạy lần lượt Qwen3 rồi Gemma3 (GPU 6 GB chỉ chứa một model). Giải nén vào thư mục MỚI, mở PowerShell tại đó, bật Ollama:
py -3.12 -m venv .venv
.\\.venv\\Scripts\\python.exe -m pip install -r requirements.txt
ollama pull qwen3:8b
ollama pull gemma3:4b
ollama list > models.txt
ollama --version > ollama_version.txt
.\\.venv\\Scripts\\python.exe -m src.llm.guide_prompt --check
(Chạy thử 3 incident mỗi model, ghi vào .\\check, in tỉ lệ GPU/CPU. Nếu có CPU offload thì chỉ ghi lại, độ trễ không so sánh
được nhưng dự đoán vẫn hợp lệ. Nếu source là fallback thì dừng và báo.)
.\\.venv\\Scripts\\python.exe -m src.llm.guide_prompt
Gián đoạn thì chạy lại đúng lệnh cuối trong cùng thư mục; mọi prompt đã chạy lấy lại từ cache. Chạy riêng một model: thêm qwen hoặc gemma.
Trong lúc chạy, mở cửa sổ khác gõ `ollama ps` và ghi lại cột PROCESSOR.

Gửi lại (không có nhãn test hay dữ liệu gốc trong gói):
guide_prompt_qwen_predictions.jsonl (1200 dòng), guide_prompt_gemma_predictions.jsonl (1200 dòng),
guide_prompt_qwen_cache.jsonl, guide_prompt_gemma_cache.jsonl,
environment_qwen.json, environment_gemma.json (phiên bản Ollama, digest model đầy đủ, tỉ lệ GPU/CPU),
models.txt, ollama_version.txt, thư mục check.
requests.json SHA-256: {sha}
Chỉ dùng Ollama cục bộ.
"""


def swap(requests, prompt=None):
    """Same requests with only the system prompt replaced; raises if anything else would differ."""
    prompt = (PROMPT.read_text(encoding="utf-8") if prompt is None else prompt).strip()
    new = [dict(r, messages=[dict(r["messages"][0], content=prompt), *r["messages"][1:]]) for r in requests]
    for a, b in zip(requests, new, strict=True):
        if (a["messages"][0]["role"] != "system" or a["alert_id"] != b["alert_id"]
                or a["messages"][1:] != b["messages"][1:] or set(a) != set(b)
                or a["messages"][0]["content"] == prompt):
            raise ValueError(f"Not equivalent apart from the system prompt: {a['alert_id']}")
    return new


def build(out="output/GUIDE-prompt-machine2.zip", base=BASE_ZIP):
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(base) as src, ZipFile(out, "w", compression=ZIP_DEFLATED) as z:
        old = json.loads(src.read("requests.json"))
        data = json.dumps(swap(old), ensure_ascii=False)
        for name in src.namelist():
            if name not in ("README.txt", "requests.json"):
                z.writestr(name, src.read(name))
        z.write("src/llm/guide_gemma.py")
        z.write("src/llm/guide_prompt.py")
        z.writestr("requests.json", data)
        z.writestr("README.txt", README.format(sha=hashlib.sha256(data.encode()).hexdigest()))


def read_run(path, requests, arm):
    mod = ARMS[arm]
    pred = pd.read_json(path, lines=True)
    expected = {r["alert_id"]: mod.request_key(r) for r in requests}
    if len(pred) != len(expected) or dict(zip(pred.alert_id, pred.cache_key, strict=True)) != expected:
        raise ValueError(f"Incomplete or mismatched predictions: {path}")
    if (pred.model != mod.MODEL).any() or pred.is_true_positive.dtype != bool or not pred.confidence.between(0, 1).all():
        raise ValueError(f"Wrong model or invalid prediction: {path}")
    return pred


def _merged(src, orig, requests, test, svm, orig_models, orig_qwen_models):
    from src.guide_bundle import requests_for_eval

    src = Path(src)
    old_reqs = requests_for_eval() if requests is None else requests
    new_reqs = swap(old_reqs)
    test = load("eval") if test is None else test
    svm = pd.read_csv("results/guide/svm.csv") if svm is None else svm
    listed = models_ids(src / "models.txt")
    first = {"qwen": models_ids(orig_qwen_models), "gemma": models_ids(orig_models)}
    df, result = test.merge(svm, on="alert_id", validate="1:1"), dict(
        status="exploratory, not part of G1 or T30; confounds in docs/GUIDE.md")
    cols = ["alert_id", "is_true_positive", "confidence"]
    for arm, mod in ARMS.items():
        if mod.MODEL not in listed:
            raise ValueError(f"{mod.MODEL} not listed in models.txt")
        env = json.loads((src / f"environment_{arm}.json").read_text())
        if env["model"] != mod.MODEL or not env.get("digest"):
            raise ValueError(f"Bad environment file for {arm}")
        new = read_run(src / f"guide_prompt_{arm}_predictions.jsonl", new_reqs, arm)
        old = read_run(orig[arm], old_reqs, arm)
        df = df.merge(old[cols].rename(columns=dict(is_true_positive=f"old_{arm}", confidence=f"old_{arm}_c")),
                      on="alert_id", validate="1:1").merge(
            new[cols].rename(columns=dict(is_true_positive=f"new_{arm}", confidence=f"new_{arm}_c")),
            on="alert_id", validate="1:1")
        result[arm] = dict(
            model=mod.MODEL, ollama_version=env["ollama_version"], digest=env["digest"], gpu_fraction=env["gpu_fraction"],
            digest_matches_original_run=env["digest"].startswith(first[arm].get(mod.MODEL, "?")),
            fallback=dict(old=int((pd.read_json(orig[arm], lines=True).source == "fallback").sum()),
                          new=int((new.source == "fallback").sum())))
    return df, result


def analyze(src, orig=ORIGINAL, requests=None, test=None, svm=None, orig_models="results/guide_gemma/models.txt",
            orig_qwen_models="results/guide/models.txt", out=OUT):
    df, result = _merged(src, orig, requests, test, svm, orig_models, orig_qwen_models)
    y, w = df.label_tp.to_numpy(), df.weight.to_numpy()

    def f1(col, i=slice(None)):
        return macro_f1(y[i], df[col].to_numpy()[i], w[i])

    def ci(fn):
        return bootstrap_ci(fn, len(y), strata=df.grade, seed=42)

    for arm in ARMS:
        for tag in ("old", "new"):
            part = df[["grade", "weight", "label_tp", "svm", f"{tag}_{arm}", f"{tag}_{arm}_c"]].rename(
                columns={f"{tag}_{arm}": "is_true_positive", f"{tag}_{arm}_c": "confidence"})
            result[arm][f"{tag}_vs_svm"] = compare(part)  # F1, delta, closure at 0.95, missed TP (Wilson)
        result[arm]["prompt_delta_new_minus_old"] = ci(lambda i, a=arm: f1(f"new_{a}", i) - f1(f"old_{a}", i))
        result[arm]["predicted_tp_rate"] = dict(old=float(df[f"old_{arm}"].mean()), new=float(df[f"new_{arm}"].mean()))
        result[arm]["agreement_old_new"] = float((df[f"old_{arm}"] == df[f"new_{arm}"]).mean())
    result["interaction_qwen_minus_gemma_prompt_delta"] = ci(
        lambda i: (f1("new_qwen", i) - f1("old_qwen", i)) - (f1("new_gemma", i) - f1("old_gemma", i)))
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "comparison.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    return result


def clusters(src, orig=ORIGINAL, requests=None, test=None, svm=None, orig_models="results/guide_gemma/models.txt",
             orig_qwen_models="results/guide/models.txt", out=OUT):
    """Exploratory: paired new-minus-old prompt effect with whole organisations / exact texts resampled jointly
    (same draw for all four prediction sets), fixed grade mass, seed 42; reuses guide_clusters.sensitivity."""
    from src.guide_clusters import _f1, organizations, sensitivity

    df, _ = _merged(src, orig, requests, test, svm, orig_models, orig_qwen_models)
    df["organization"] = organizations(df.alert_id)
    y = df.label_tp.to_numpy()
    p = {c: df[c].to_numpy() for c in ("old_qwen", "new_qwen", "old_gemma", "new_gemma")}

    def scores(w):
        d = {a: _f1(y, p[f"new_{a}"], w) - _f1(y, p[f"old_{a}"], w) for a in ARMS}
        return dict(qwen_prompt_delta=d["qwen"], gemma_prompt_delta=d["gemma"],
                    interaction_qwen_minus_gemma=d["qwen"] - d["gemma"])

    result = dict(status="exploratory, saved predictions only, not part of G1 or T30", seed=42, n=len(df),
                  calibration="fixed total weight by IncidentGrade",
                  organization=sensitivity(df, "organization", scores_fn=scores),
                  exact_text=sensitivity(df, "text", scores_fn=scores))
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "clusters.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    return result


if __name__ == "__main__":
    if sys.argv[1:] == ["build"]:
        build()
    elif len(sys.argv) == 3 and sys.argv[1] == "analyze":
        print(json.dumps(analyze(sys.argv[2]), indent=2))
    elif len(sys.argv) == 3 and sys.argv[1] == "clusters":
        print(json.dumps(clusters(sys.argv[2]), indent=2))
    else:
        raise SystemExit("Use: build | analyze DIR | clusters DIR (DIR = returned files)")
