from src import secbench_provenance as v


def test_key_lines_reports_keys_and_never_values():
    text = '{\n "a": "secret\\": \\"x",\n "b": 1,\n "a": 2\n}'
    assert dict(v.key_lines(text)) == {"a": [2, 4], "b": [3]}


def test_single_valued_counts_functional_keys():
    rows = [dict(r="x", k=1), dict(r="x", k=1), dict(r="y", k=1), dict(r="y", k=2)]
    assert v.single_valued(rows, "r", "k") == dict(values=2, mapping_to_one_value=1)
