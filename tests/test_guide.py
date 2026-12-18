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
