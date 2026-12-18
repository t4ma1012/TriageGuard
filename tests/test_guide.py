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
