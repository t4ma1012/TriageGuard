"""Gộp điểm chấm UC4 của 3 LLM chấm mù theo đa số -> results/uc4/labels_rating.csv (amendment 5: không có người chấm).

Mỗi file người chấm: các dòng `item_id,nhãn,lý do`. Không có đa số -> `?`.
Chạy: uv run python -m src.tools.combine_ratings claude=<file> gpt=<file> gemini=<file>
"""
import csv
import json
import sys
from collections import Counter
from itertools import combinations

import pandas as pd

from src.eval.metrics import kappa

LABELS = ("grounded", "hallucination", "incomplete")


def parse(path, ids):
    out = {}
    for row in csv.reader(open(path, encoding="utf-8")):
        if len(row) >= 2 and row[0].strip() in ids and row[1].strip() in LABELS:
            out[row[0].strip()] = row[1].strip()
    return out


def combine(ids, ratings):
    rows = []
    for i in ids:
        votes = {n: r.get(i, "") for n, r in ratings.items()}
        top, n = Counter(v for v in votes.values() if v).most_common(1)[0] if any(votes.values()) else ("?", 0)
        rows.append({"item_id": i, "answer": top if n >= 2 else "?", **votes})
    return pd.DataFrame(rows)


def main(args, inp="results/uc4/rating_input.csv", out="results/uc4/labels_rating.csv"):
    ids = list(pd.read_csv(inp).item_id)
    ratings = {name: parse(path, set(ids)) for name, path in (a.split("=", 1) for a in args)}
    for name, r in ratings.items():
        if len(r) < len(ids):
            sys.exit(f"{name}: chỉ chấm {len(r)}/{len(ids)} mục — chạy lại người chấm này")
    d = combine(ids, ratings)
    d.to_csv(out, index=False)
    summ = {"raters": list(ratings), "n": len(d), "majority": d.answer.value_counts().to_dict(), "pairwise": {}}
    for a, b in combinations(ratings, 2):
        summ["pairwise"][f"{a}-{b}"] = {"agree": int((d[a] == d[b]).sum()), "kappa": float(kappa(d[a], d[b]))}
    json.dump(summ, open(out.replace(".csv", "_summary.json"), "w"), indent=1, ensure_ascii=False)
    print(json.dumps(summ, ensure_ascii=False))


if __name__ == "__main__":
    main(sys.argv[1:])
