"""Confusion matrix summary for grounding error buckets (pure stdlib).

Given (gold, pred) label pairs (e.g. grounding error tags such as
``off-by-margin`` / ``wrong-sibling`` / ``scroll-needed`` /
``hallucinated`` / ``hit``), builds a gold-rows x pred-columns count
matrix and per-class precision, recall, F1 and support. Zero denominators
yield 0.0 (never NaN). Macro averages are unweighted over labels;
weighted averages weight by support (gold count).

Public API: ``build_matrix``, ``per_class_metrics``, ``summarize``.
Report schema ``l3-portfolio/wt4-cnf-mtx-r57/v1``. No CLI.
"""
SCHEMA = "l3-portfolio/wt4-cnf-mtx-r57/v1"


def _resolve_labels(pairs, labels):
    if labels is None:
        seen = set()
        for gold, pred in pairs:
            seen.add(gold)
            seen.add(pred)
        return sorted(seen)
    labels = list(labels)
    if len(set(labels)) != len(labels):
        raise ValueError(f"labels must be unique, got {labels!r}")
    allowed = set(labels)
    for gold, pred in pairs:
        if gold not in allowed or pred not in allowed:
            raise ValueError(f"pair {(gold, pred)!r} outside labels {labels!r}")
    return labels


def build_matrix(pairs, labels=None):
    """Return (labels, matrix) where matrix[gold][pred] is a count."""
    pairs = list(pairs)
    labels = _resolve_labels(pairs, labels)
    matrix = {gold: {pred: 0 for pred in labels} for gold in labels}
    for gold, pred in pairs:
        matrix[gold][pred] += 1
    return labels, matrix


def per_class_metrics(labels, matrix):
    """Per-label precision/recall/F1/support from a built matrix."""
    out = {}
    for label in labels:
        tp = matrix[label][label]
        pred_total = sum(matrix[gold][label] for gold in labels)
        gold_total = sum(matrix[label].values())
        precision = tp / pred_total if pred_total else 0.0
        recall = tp / gold_total if gold_total else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        out[label] = {"precision": precision, "recall": recall, "f1": f1,
                      "support": gold_total}
    return out


def summarize(pairs, labels=None):
    """Full report: matrix, per-class metrics, accuracy, macro/weighted avgs."""
    pairs = list(pairs)
    labels, matrix = build_matrix(pairs, labels)
    per_class = per_class_metrics(labels, matrix)
    total = len(pairs)
    correct = sum(matrix[label][label] for label in labels)
    if labels:
        macro = {k: sum(m[k] for m in per_class.values()) / len(labels)
                 for k in ("precision", "recall", "f1")}
        weighted = {
            k: (sum(m[k] * m["support"] for m in per_class.values()) / total
                if total else 0.0)
            for k in ("precision", "recall", "f1")}
    else:
        macro = weighted = {"precision": 0.0, "recall": 0.0, "f1": 0.0}
    return {
        "schema": SCHEMA,
        "labels": labels,
        "matrix": matrix,
        "per_class": per_class,
        "checked": total,
        "accuracy": correct / total if total else 0.0,
        "macro_avg": macro,
        "weighted_avg": weighted,
    }
