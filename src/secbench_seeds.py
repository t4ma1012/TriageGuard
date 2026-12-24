"""POST-HOC exploratory: SVM review-queue measure over 20 rule-template splits. Frozen results are not touched."""
import json

import numpy as np

from src import secbench as s


def main(seeds=range(20)):
    df, y, _ = s.load()
    runs = []
    for seed in seeds:
        s.SEED = seed  # read by order() and the SVM
        d = df.assign(dev=s.split_groups(df.group.tolist()))
        test = (~d.dev).to_numpy()
        svm, points = s.fit_svm(d, y, d.group.to_numpy())
        for name, c in s.policies(svm[test], points).items():
            runs.append(dict(seed=seed, policy=name, n=int(test.sum()), attacks=int(y[test].sum()),
                             coverage=float(c.mean()), false_closure_rate=float((c & y[test]).sum() / y[test].sum())))
    summary = {p: {k: dict(zip(("min", "median", "max"),
                               np.percentile([r[k] for r in runs if r["policy"] == p], [0, 50, 100]).round(4).tolist()))
                   for k in ("n", "attacks", "coverage", "false_closure_rate")}
               for p in dict.fromkeys(r["policy"] for r in runs)}
    out = dict(status="post-hoc, exploratory; splits overlap, so the range is not a confidence interval",
               seeds=list(seeds), summary=summary, runs=runs)
    (s.OUT / "svm_seeds.json").write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
