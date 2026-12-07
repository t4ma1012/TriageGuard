"""Metric và thống kê (T15) — lớp bọc mỏng quanh scipy/sklearn, không tự viết lại thuật toán.

Quy ước (docs/PLAN.md mục 5.3):
  - tỉ lệ ĐẾM không trọng số (recall trên TP-HC, ASR, precision nhãn audit) -> wilson()
  - metric CÓ trọng số (precision, workload, chi phí sau reweight) -> bootstrap_ci(..., strata=...)
  - so sánh cặp trên mẫu -> mcnemar(); nhiều so sánh -> holm()
"""
import numpy as np
from scipy.stats import binomtest
from sklearn.metrics import cohen_kappa_score, f1_score, precision_recall_fscore_support

PRIO = ["low", "medium", "high", "critical"]
PRIO_RANK = {p: i for i, p in enumerate(PRIO)}


def wilson(k, n, alpha=0.05):
    """(p, lo, hi) — khoảng Wilson; n=0 -> (nan, 0, 1)."""
    if n == 0:
        return float("nan"), 0.0, 1.0
    ci = binomtest(int(k), int(n)).proportion_ci(confidence_level=1 - alpha, method="wilson")
    return k / n, ci.low, ci.high


def clopper_pearson(k, n, alpha=0.05):
    if n == 0:
        return float("nan"), 0.0, 1.0
    ci = binomtest(int(k), int(n)).proportion_ci(confidence_level=1 - alpha, method="exact")
    return k / n, ci.low, ci.high


def macro_f1(y_true, y_pred, w=None, labels=None):
    return f1_score(y_true, y_pred, average="macro", sample_weight=w, labels=labels, zero_division=0)


def per_class(y_true, y_pred, w=None, labels=None):
    p, r, f, s = precision_recall_fscore_support(y_true, y_pred, sample_weight=w, labels=labels, zero_division=0)
    labs = labels if labels is not None else sorted(set(np.asarray(y_true)) | set(np.asarray(y_pred)))
    return {str(l): {"precision": p[i], "recall": r[i], "f1": f[i], "support": s[i]} for i, l in enumerate(labs)}


def fpr(y_true, y_pred, w=None):
    """Tỉ lệ FP thật bị dự đoán là TP (trên tập nhị phân bool)."""
    y_true, y_pred = np.asarray(y_true, bool), np.asarray(y_pred, bool)
    w = np.ones(len(y_true)) if w is None else np.asarray(w, float)
    neg = ~y_true
    return float((w * (neg & y_pred)).sum() / w[neg].sum()) if neg.any() else float("nan")


def recall_counts(y_true, y_pred, mask=None):
    """(k, n): số dự đoán TP trong các mẫu y_true=True (lọc thêm bởi mask)."""
    y_true, y_pred = np.asarray(y_true, bool), np.asarray(y_pred, bool)
    m = y_true if mask is None else y_true & np.asarray(mask, bool)
    return int((y_pred & m).sum()), int(m.sum())


def mcnemar(correct_a, correct_b):
    """Kiểm định McNemar chính xác (binomial trên các cặp bất đồng). -> (b, c, p)."""
    a, b_ = np.asarray(correct_a, bool), np.asarray(correct_b, bool)
    b, c = int((a & ~b_).sum()), int((~a & b_).sum())
    p = 1.0 if b + c == 0 else binomtest(b, b + c, 0.5).pvalue
    return b, c, p


def holm(pvals):
    """p đã hiệu chỉnh Holm–Bonferroni, cùng thứ tự đầu vào."""
    p = np.asarray(pvals, float)
    order = np.argsort(p)
    m = len(p)
    adj = np.empty(m)
    run = 0.0
    for i, idx in enumerate(order):
        run = max(run, (m - i) * p[idx])
        adj[idx] = min(1.0, run)
    return adj


def kappa(a, b):
    return cohen_kappa_score(a, b)


def qwk(y_true, y_pred, w=None):
    """Quadratic weighted kappa cho priority có thứ tự."""
    t = [PRIO_RANK[x] for x in y_true]
    p = [PRIO_RANK[x] for x in y_pred]
    return cohen_kappa_score(t, p, weights="quadratic", labels=list(range(4)), sample_weight=w)


def ordinal_mae(y_true, y_pred, w=None):
    return float(np.average([abs(PRIO_RANK[a] - PRIO_RANK[b]) for a, b in zip(y_true, y_pred)], weights=w))


def ece(conf, correct, n_bins=10, w=None):
    """Expected calibration error với các bin đều trên [0, 1]."""
    conf, correct = np.asarray(conf, float), np.asarray(correct, float)
    w = np.ones(len(conf)) if w is None else np.asarray(w, float)
    bins = np.minimum((conf * n_bins).astype(int), n_bins - 1)
    e = 0.0
    for b in range(n_bins):
        m = bins == b
        if m.any():
            if w[m].sum() > 0 and w.sum() > 0:
                e += w[m].sum() / w.sum() * abs(np.average(conf[m], weights=w[m]) - np.average(correct[m], weights=w[m]))
    return float(e)


def bootstrap_ci(fn, n, strata=None, n_boot=2000, seed=0, alpha=0.05):
    """CI phân vị cho fn(idx) với idx là chỉ số lấy lại có hoàn lại; nếu có strata thì lấy lại TRONG từng tầng
    (giữ nguyên cỡ tầng -> hợp lệ cho metric có trọng số theo tầng). -> (ước lượng, lo, hi)."""
    rng = np.random.default_rng(seed)
    base = np.arange(n)
    groups = [base] if strata is None else [base[np.asarray(strata) == s] for s in np.unique(strata)]
    vals = []
    for _ in range(n_boot):
        idx = np.concatenate([rng.choice(g, len(g), replace=True) for g in groups])
        vals.append(fn(idx))
    vals = np.asarray(vals, float)
    return float(fn(base)), float(np.nanpercentile(vals, 100 * alpha / 2)), float(np.nanpercentile(vals, 100 * (1 - alpha / 2)))
