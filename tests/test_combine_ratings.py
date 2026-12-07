import pandas as pd
import pytest

from src.tools import combine_ratings as C


def test_majority_and_tie(tmp_path):
    inp = tmp_path / "in.csv"
    pd.DataFrame({"item_id": ["ait:x", "ait:y"], "text": ["a", "b"]}).to_csv(inp, index=False)
    for name, a, b in [("c", "grounded", "grounded"), ("g", "grounded", "hallucination"), ("m", "hallucination", "incomplete")]:
        (tmp_path / name).write_text(f"noise line\nait:x,{a},r\nait:y,{b},r\n")
    out = str(tmp_path / "out.csv")
    C.main([f"{n}={tmp_path / n}" for n in "cgm"], inp=str(inp), out=out)
    assert pd.read_csv(out).answer.tolist() == ["grounded", "?"]


def test_missing_rating_stops(tmp_path):
    inp = tmp_path / "in.csv"
    pd.DataFrame({"item_id": ["ait:x"], "text": ["a"]}).to_csv(inp, index=False)
    (tmp_path / "c").write_text("")
    with pytest.raises(SystemExit):
        C.main([f"c={tmp_path / 'c'}"], inp=str(inp), out=str(tmp_path / "out.csv"))
