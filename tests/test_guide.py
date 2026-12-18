import pandas as pd
import pytest

from src.data.guide import GRADES, build, population


def test_build(tmp_path):
    for split in ("Train", "Test"):
        rows = []
        for i, grade in enumerate(GRADES * 6 + [""]):
            for j in range(22):
                rows.append(dict(OrgId="org_secret", IncidentId=f"{split}_secret{i}",
                                 IncidentGrade=grade, AlertId=str(min(j, 20)),
                                 Timestamp=f"{j:02}", DetectorId="8", AlertTitle="11",
                                 Category="Discovery", MitreTechniques="", EntityType="Device",
                                 LastVerdict="secret", EvidenceRole="secret"))
        pd.DataFrame(rows[::-1]).to_csv(tmp_path / f"GUIDE_{split}.csv", index=False)

    def run():
        build(tmp_path, tmp_path, n_train=9, n_eval=6, n_fewshot=4, results_dir=tmp_path)
        return [pd.read_parquet(tmp_path / f"guide_{name}.parquet")
                for name in ("train", "eval", "fewshot")]

    train, test, few = run()
    assert not set(train.alert_id).intersection(few.alert_id)
    assert few.label_tp.sum() == 2
    assert test.weight.sum() == train.weight.sum() == 18
    assert set(test.grade) == set(GRADES)
    assert not test.text.str.contains("secret|Verdict|Grade|OrgId|IncidentId|Timestamp").any()
    assert test.text.str.count("alert ").eq(20).all()
    assert test.text.str.endswith("entities: Device=22\nalerts_in_incident: 21").all()
    for a, b in zip((train, test, few), run(), strict=True):
        pd.testing.assert_frame_equal(a, b)


def test_conflict(tmp_path):
    path = tmp_path / "input.csv"
    path.write_text("OrgId,IncidentId,IncidentGrade\n1,2,TruePositive\n1,2,FalsePositive\n")
    with pytest.raises(ValueError, match="Conflicting"):
        population(path)


def test_bundle_blind_and_resume(tmp_path, monkeypatch):
    import json

    from src import guide_bundle
    from src.llm.guide import request_key, run

    pool = pd.DataFrame(dict(label_tp=[True, False] * 2, text=list("abcd")))
    test = pd.DataFrame(dict(alert_id=["secret"], text=["incident"], grade=["TruePositive"]))
    monkeypatch.setattr(guide_bundle, "load", {"fewshot": pool, "eval": test}.__getitem__)
    items = guide_bundle.requests_for_eval()
    msgs = items[0]["messages"]
    assert len(msgs) == 10
    assert msgs[-1]["content"] == "Alert:\nincident"
    assert "secret" not in str(msgs) and "TruePositive" not in str(msgs)
    assert sum(json.loads(m["content"])["is_true_positive"] for m in msgs
               if m["role"] == "assistant") == 2

    class Client:
        def chat(self, *args, **kwargs):
            return {"content": msgs[2]["content"]}

    rows = run(items, Client(), tmp_path)
    assert rows[0]["source"] == "llm"
    assert rows[0]["cache_key"] == request_key(items[0])
    assert run(items, None, tmp_path) == rows
    msgs[-1]["content"] += " changed"
    with pytest.raises(ValueError, match="mismatch"):
        run(items, None, tmp_path)


def test_paired_comparison(monkeypatch):
    from src import guide_eval

    boot = guide_eval.bootstrap_ci
    monkeypatch.setattr(guide_eval, "bootstrap_ci", lambda *a, **kw: boot(*a, **kw, n_boot=5))
    df = pd.DataFrame(dict(grade=GRADES, weight=[1., 2., 3.], label_tp=[True, False, False],
                           svm=[True, False, False], is_true_positive=[False, False, False],
                           confidence=[.95, .94, .96]))
    result = guide_eval.compare(df)
    assert result["workload_reduction"] == pytest.approx(4 / 6)
    assert result["missed_tp"] == 1
    assert result["delta_ci95"][2] < -.05


def test_gemma_bundle_resume_and_analysis(tmp_path):
    import json
    from zipfile import ZipFile

    from src import guide_gemma_eval as ge
    from src.llm import guide, guide_gemma

    reqs = [dict(alert_id=a, messages=[dict(role="user", content=a)]) for a in ("a", "b", "c", "d", "e", "f")]
    base = tmp_path / "base.zip"
    with ZipFile(base, "w") as z:
        z.writestr("requests.json", json.dumps(reqs))
        z.writestr("src/llm/guide.py", "qwen")
        z.writestr("src/llm/cache.py", "shared")
        z.writestr("README.txt", "qwen")
    before = base.read_bytes()
    ge.build(tmp_path / "g.zip", base)
    assert base.read_bytes() == before
    with ZipFile(base) as a, ZipFile(tmp_path / "g.zip") as b:
        assert a.read("requests.json") == b.read("requests.json")
        assert "src/llm/guide.py" not in b.namelist() and "src/llm/guide_gemma.py" in b.namelist()
        assert MODEL_LINE in b.read("README.txt").decode()
    assert guide_gemma.request_key(reqs[0]) != guide.request_key(reqs[0])
    assert "think" not in guide_gemma.OPTIONS

    ok = json.dumps(dict(is_true_positive=True, priority="high", confidence=.9, rationale="x"))

    class Client:
        n = 0

        def chat(self, *args, **kwargs):
            self.n += 1
            return {"content": ok if self.n != 2 else "not json"}

    client = Client()
    rows = guide_gemma.run(reqs[:2], client, tmp_path)
    assert rows[1]["n_attempts"] == 2 and rows[1]["source"] == "llm"  # retry path
    rows = guide_gemma.run(reqs, client, tmp_path)  # resume: first two rows reused
    assert client.n == 3 + 4 and len(rows) == 6
    assert guide_gemma.run(reqs, None, tmp_path) == rows
    assert not (tmp_path / "guide_cache.jsonl").exists()

    pred = tmp_path / "guide_gemma_predictions.jsonl"
    models = tmp_path / "models.txt"
    models.write_text("NAME  ID  SIZE\ngemma3:4b  abc  3.3 GB\n")
    test = pd.DataFrame(dict(alert_id=list("abcdef"), label_tp=[True, False] * 3, weight=[1.] * 6,
                             grade=["TruePositive", "FalsePositive"] * 3))
    svm = pd.DataFrame(dict(alert_id=list("abcdef"), svm=[True, False, True, False, False, True]))
    qwen = [dict(alert_id=r["alert_id"], cache_key=guide.request_key(r), is_true_positive=i % 2 == 0,
                 confidence=.5, source="llm") for i, r in enumerate(reqs)]
    qpath = tmp_path / "q.jsonl"
    qpath.write_text("\n".join(map(json.dumps, qwen)))
    out = ge.analyze(pred, models, qpath, reqs, test, svm, tmp_path / "out")
    assert out["vs_qwen"]["agreement"] == pytest.approx(.5) and out["vs_svm"]["n"] == 6
    assert (tmp_path / "out" / "comparison.json").exists()

    models.write_text("qwen3:8b  abc\n")
    with pytest.raises(ValueError, match="not listed"):
        ge.analyze(pred, models, None, reqs, test, svm)
    models.write_text("gemma3:4b  abc\n")
    for enc in ("utf-16", "utf-8-sig"):  # PowerShell 5.1 / 7 redirection
        models.write_text("NAME  ID\ngemma3:4b  abc\r\n", encoding=enc)
        assert len(ge.read_predictions(pred, reqs, models)) == 6
    models.write_text("gemma3:4b  abc\n")
    lines = pred.read_text().splitlines()
    pred.write_text("\n".join(l.replace("gemma3:4b", "qwen3:8b") for l in lines))
    with pytest.raises(ValueError, match="Wrong model"):
        ge.analyze(pred, models, None, reqs, test, svm)
    pred.write_text("\n".join(lines[:5]))
    with pytest.raises(ValueError, match="mismatched"):
        ge.analyze(pred, models, None, reqs, test, svm)


MODEL_LINE = "ollama pull gemma3:4b"


IDS = [f"guide:{i // 2}_{i}" for i in range(6)]  # 3 organisations


def test_prompt_sensitivity_bundle_smoke_resume_and_eval(tmp_path):
    import json
    from zipfile import ZipFile

    from src import guide_prompt as gp
    from src.llm import guide, guide_gemma
    from src.llm import guide_prompt as worker

    shots = [dict(role="user", content="Alert:\nx"), dict(role="assistant", content="{}")]
    old = [dict(alert_id=a, messages=[dict(role="system", content="WAZUH"), *shots,
                                       dict(role="user", content=f"Alert:\n{a}")]) for a in IDS]
    base = tmp_path / "base.zip"
    with ZipFile(base, "w") as z:
        for name in ("src/__init__.py", "src/llm/guide.py", "src/llm/runner.py"):
            z.writestr(name, "")
        z.writestr("README.txt", "qwen")
        z.writestr("requests.json", json.dumps(old))
    before = base.read_bytes()
    out = tmp_path / "o" / "bundle.zip"
    gp.build(out, base)
    assert base.read_bytes() == before
    with ZipFile(out) as z:
        new = json.loads(z.read("requests.json"))
        assert {"src/llm/guide_prompt.py", "src/llm/guide_gemma.py", "README.txt"} <= set(z.namelist())
        assert "ollama pull gemma3:4b" in z.read("README.txt").decode() and "src/llm/guide.py" in z.namelist()
    assert gp.swap(old) == new and [r["messages"][1:] for r in new] == [r["messages"][1:] for r in old]
    with pytest.raises(ValueError, match="Not equivalent"):
        gp.swap(old, prompt="WAZUH")
    assert guide.request_key(new[0]) != guide.request_key(old[0])
    assert guide_gemma.request_key(new[0]) not in (guide.request_key(new[0]), guide_gemma.request_key(old[0]))

    ok = json.dumps(dict(is_true_positive=True, priority="low", confidence=.9, rationale="x"))

    class Client:
        base_url = "http://x"
        n = 0

        def chat(self, *a, **k):
            self.n += 1
            return {"content": ok}

        class session:  # noqa: N801
            @staticmethod
            def get(url, timeout=0):
                data = {"/api/ps": dict(models=[dict(name="qwen3:8b", size=10, size_vram=10),
                                                dict(name="gemma3:4b", size=10, size_vram=6)]),
                        "/api/version": dict(version="0.40.17"),
                        "/api/tags": dict(models=[dict(name="qwen3:8b", digest="500a1f067a9f" + "0" * 52),
                                                  dict(name="gemma3:4b", digest="68ceab7e468a" + "0" * 52)])}
                return type("R", (), {"json": staticmethod(lambda: data[url[len("http://x"):]])})

    run_dir = tmp_path / "run"
    run_dir.mkdir()
    client = Client()
    for arm in ("qwen", "gemma"):
        assert len(worker.run(new[:3], client, run_dir, arm)) == 3  # smoke
    assert client.n == 6
    for arm in ("qwen", "gemma"):
        assert len(worker.run(new, client, run_dir, arm)) == 6  # resume
        worker.snapshot(client, arm, run_dir)
    assert client.n == 12 and (run_dir / "guide_prompt_qwen_cache.jsonl").exists()
    assert not (run_dir / "guide_cache.jsonl").exists()
    assert json.loads((run_dir / "environment_gemma.json").read_text())["gpu_fraction"] == .6

    # originals: Wazuh-prompt runs for both models, with different answers so deltas are non-trivial
    def write(path, reqs, mod, answers, model=None):
        rows = [dict(alert_id=r["alert_id"], cache_key=mod.request_key(r), model=model or mod.MODEL,
                     is_true_positive=bool(a), priority="low", confidence=.95, source="llm")
                for r, a in zip(reqs, answers, strict=True)]
        path.write_text("\n".join(map(json.dumps, rows)))

    write(tmp_path / "oq.jsonl", old, guide, [1, 0, 1, 0, 1, 1])
    write(tmp_path / "og.jsonl", old, guide_gemma, [1, 1, 1, 1, 1, 1])
    for arm, mod, ans in (("qwen", guide, [1, 0, 1, 0, 0, 0]), ("gemma", guide_gemma, [1, 0, 0, 0, 1, 1])):
        write(run_dir / f"guide_prompt_{arm}_predictions.jsonl", new, mod, ans)
    (run_dir / "models.txt").write_text("NAME ID\ngemma3:4b 68ceab7e468a\nqwen3:8b 500a1f067a9f\n", encoding="utf-16")
    for name in ("results_q", "results_g"):
        (tmp_path / name).write_text("NAME ID\nqwen3:8b 500a1f067a9f\ngemma3:4b 68ceab7e468a\n")
    test = pd.DataFrame(dict(alert_id=IDS, text=list("xxyyzz"), label_tp=[True, False] * 3, weight=[1.] * 6,
                             grade=["TruePositive", "FalsePositive"] * 3))
    svm = pd.DataFrame(dict(alert_id=IDS, svm=[True, False, True, False, False, True]))
    args = dict(orig=dict(qwen=tmp_path / "oq.jsonl", gemma=tmp_path / "og.jsonl"), requests=old, test=test,
                svm=svm, orig_models=tmp_path / "results_g", orig_qwen_models=tmp_path / "results_q",
                out=tmp_path / "res")
    res = gp.analyze(run_dir, **args)
    assert res["qwen"]["digest_matches_original_run"] and res["gemma"]["gpu_fraction"] == .6
    assert res["qwen"]["agreement_old_new"] == pytest.approx(4 / 6)
    assert len(res["interaction_qwen_minus_gemma_prompt_delta"]) == 3
    assert res["qwen"]["new_vs_svm"]["workload_reduction"] > 0 and (tmp_path / "res" / "comparison.json").exists()
    cl = gp.clusters(run_dir, **args)
    assert cl["organization"]["groups"] == 3 and cl["exact_text"]["groups"] == 3
    assert set(cl["organization"]["percentile95"]) == {"qwen_prompt_delta", "gemma_prompt_delta",
                                                       "interaction_qwen_minus_gemma"}
    assert cl["organization"]["draws"] > 0 and gp.clusters(run_dir, **args) == cl  # deterministic
    assert cl["organization"]["estimate"]["qwen_prompt_delta"] == pytest.approx(
        res["qwen"]["prompt_delta_new_minus_old"][0])  # same point estimate as the incident-level analysis

    write(run_dir / "guide_prompt_gemma_predictions.jsonl", new, guide_gemma, [1] * 6, model="qwen3:8b")
    with pytest.raises(ValueError, match="Wrong model"):
        gp.analyze(run_dir, **args)
    write(run_dir / "guide_prompt_gemma_predictions.jsonl", old, guide_gemma, [1] * 6)  # old prompt hashes
    with pytest.raises(ValueError, match="mismatched"):
        gp.analyze(run_dir, **args)
