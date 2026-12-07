import csv

from src.tools import annotate


def _write(path, rows):
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["item_id", "text"])
        w.writeheader()
        w.writerows(rows)


def test_annotate_resume_and_quit(tmp_path):
    inp, out = tmp_path / "in.csv", tmp_path / "out.csv"
    _write(inp, [{"item_id": str(i), "text": f"alert {i}"} for i in range(4)])
    answers = iter(["TP", "bad", "FP", "q"])  # "bad" không hợp lệ -> hỏi lại
    n = annotate.run(inp, out, choices=["TP", "FP", "?"], ask=lambda prompt: next(answers), show=lambda s: None)
    assert n == 2
    rows = list(csv.DictReader(open(out)))
    assert [(r["item_id"], r["answer"]) for r in rows] == [("0", "TP"), ("1", "FP")]
    assert all(r["note"] == "" and r["ts"] for r in rows)
    # chạy lại: bỏ qua item đã chấm, tiếp từ item 2; ghi chú dạng "TP # lý do"
    answers2 = iter(["? # khong ro", "TP"])
    n2 = annotate.run(inp, out, choices=["TP", "FP", "?"], ask=lambda prompt: next(answers2), show=lambda s: None)
    assert n2 == 2
    rows = list(csv.DictReader(open(out)))
    assert [r["item_id"] for r in rows] == ["0", "1", "2", "3"]
    assert rows[2]["answer"] == "?" and rows[2]["note"] == "khong ro"
