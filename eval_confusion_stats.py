"""Confusion-matrix metrics (pure Python, stdlib only).

Binary and multiclass precision, recall, F1, accuracy, and
macro/micro/weighted averages for benchmark reports. Zero-division
yields 0.0 (sklearn ``zero_division=0`` convention).

Public API:
    validate_matrix(matrix), per_class(matrix), binary_stats(matrix),
    summarize(matrix), build_matrix(y_true, y_pred, labels=None),
    summarize_predictions(y_true, y_pred, labels=None)
"""
SCHEMA = "l3-portfolio/eval-confusion-stats/v1"


def validate_matrix(matrix):
    """Return the matrix if valid, else raise ValueError."""
    if not isinstance(matrix, (list, tuple)) or not matrix:
        raise ValueError("matrix must be a non-empty list of rows")
    n = len(matrix)
    for row in matrix:
        if not isinstance(row, (list, tuple)) or len(row) != n:
            raise ValueError("matrix must be square")
        for value in row:
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise ValueError("matrix entries must be non-negative integers")
    return matrix


def _prf(tp, fp, fn):
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return precision, recall, f1


def per_class(matrix):
    """One entry per class: tp/fp/fn, support, precision, recall, f1."""
    validate_matrix(matrix)
    entries = []
    for label in range(len(matrix)):
        tp = matrix[label][label]
        fp = sum(matrix[r][label] for r in range(len(matrix)) if r != label)
        fn = sum(matrix[label][c] for c in range(len(matrix)) if c != label)
        precision, recall, f1 = _prf(tp, fp, fn)
        entries.append({"label": label, "tp": tp, "fp": fp, "fn": fn,
                        "support": sum(matrix[label]),
                        "precision": precision, "recall": recall, "f1": f1})
    return entries


def binary_stats(matrix):
    """Binary (2x2) stats; positive class is index 1."""
    validate_matrix(matrix)
    if len(matrix) != 2:
        raise ValueError("binary_stats needs a 2x2 matrix")
    tn, fp, fn, tp = matrix[0][0], matrix[0][1], matrix[1][0], matrix[1][1]
    precision, recall, f1 = _prf(tp, fp, fn)
    total = tn + fp + fn + tp
    return {"schema": SCHEMA, "tn": tn, "fp": fp, "fn": fn, "tp": tp,
            "accuracy": (tp + tn) / total if total else 0.0,
            "specificity": tn / (tn + fp) if tn + fp else 0.0,
            "precision": precision, "recall": recall, "f1": f1,
            "support": tp + fn, "total": total}


def _average(entries, key, mode):
    if mode == "macro":
        return sum(e[key] for e in entries) / len(entries) if entries else 0.0
    if mode == "weighted":
        total = sum(e["support"] for e in entries)
        return (sum(e[key] * e["support"] for e in entries) / total
                if total else 0.0)
    raise ValueError(f"unknown average mode: {mode!r}")


def summarize(matrix):
    """Full report: per-class, macro/micro/weighted, accuracy, total."""
    entries = per_class(matrix)
    total = sum(sum(row) for row in matrix)
    correct = sum(matrix[i][i] for i in range(len(matrix)))
    tp = sum(e["tp"] for e in entries)
    fp = sum(e["fp"] for e in entries)
    fn = sum(e["fn"] for e in entries)
    micro_precision, micro_recall, micro_f1 = _prf(tp, fp, fn)
    report = {
        "schema": SCHEMA, "n_classes": len(entries), "total": total,
        "accuracy": correct / total if total else 0.0,
        "per_class": entries,
        "macro": {key: _average(entries, key, "macro")
                  for key in ("precision", "recall", "f1")},
        "weighted": {key: _average(entries, key, "weighted")
                     for key in ("precision", "recall", "f1")},
        "micro": {"precision": micro_precision, "recall": micro_recall,
                  "f1": micro_f1},
    }
    if len(entries) == 2:
        report["binary"] = binary_stats(matrix)
    return report


def build_matrix(y_true, y_pred, labels=None):
    """Build a confusion matrix from parallel label sequences."""
    if len(y_true) != len(y_pred):
        raise ValueError("y_true and y_pred must have the same length")
    if not y_true:
        raise ValueError("y_true and y_pred must be non-empty")
    if labels is None:
        labels = sorted(set(y_true) | set(y_pred),
                        key=lambda v: (str(type(v)), str(v)))
    index = {label: i for i, label in enumerate(labels)}
    if any(v not in index for v in y_true) or any(v not in index for v in y_pred):
        raise ValueError("all labels must appear in `labels`")
    matrix = [[0] * len(labels) for _ in labels]
    for true, pred in zip(y_true, y_pred):
        matrix[index[true]][index[pred]] += 1
    return matrix, list(labels)


def summarize_predictions(y_true, y_pred, labels=None):
    """Build the matrix from predictions and return summarize() plus labels."""
    matrix, labels = build_matrix(y_true, y_pred, labels=labels)
    report = summarize(matrix)
    report["labels"] = labels
    report["matrix"] = matrix
    return report
