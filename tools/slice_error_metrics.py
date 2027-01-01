#!/usr/bin/env python3
"""Slice error metrics parity for site/slice-error-lab.js.

Pure, stdlib only. Mirrors site/oss-tools/confusion_matrix_gate.py
formulas (zero-denominator -> 0.0, ratios rounded to 4 dp) so the
browser lab and the offline gate agree on the same counts.
"""
from __future__ import annotations

FIELDS = ("tp", "fp", "tn", "fn")


def _ratio(num: int, den: int) -> float:
    return round(num / den, 4) if den else 0.0


def metrics_from_counts(tp, fp, tn, fn) -> dict:
    """Score one confusion matrix; raises ValueError on bad counts."""
    for name, v in (("tp", tp), ("fp", fp), ("tn", tn), ("fn", fn)):
        if isinstance(v, bool) or not isinstance(v, int) or v < 0:
            raise ValueError(f"{name} must be a non-negative integer")
    if tp + fp + tn + fn == 0:
        raise ValueError("total must be at least 1")
    precision = _ratio(tp, tp + fp)
    recall = _ratio(tp, tp + fn)
    specificity = _ratio(tn, tn + fp)
    f1 = round(2 * precision * recall / (precision + recall), 4) if precision + recall else 0.0
    return {
        "tp": tp, "fp": fp, "tn": tn, "fn": fn,
        "total": tp + fp + tn + fn,
        "accuracy": _ratio(tp + tn, tp + fp + tn + fn),
        "precision": precision, "recall": recall,
        "specificity": specificity, "f1": f1,
        "balanced_accuracy": round((recall + specificity) / 2, 4),
    }


def command_snippet(tp: int, fp: int, tn: int, fn: int) -> str:
    """Reproducible offline command for the same counts."""
    payload = '{"tp": %d, "fp": %d, "tn": %d, "fn": %d}' % (tp, fp, tn, fn)
    return (
        "printf '%s\\n' '" + payload + "' > /tmp/slice-error-input.json\n"
        "python3 site/oss-tools/confusion_matrix_gate.py "
        "--input /tmp/slice-error-input.json --json"
    )
