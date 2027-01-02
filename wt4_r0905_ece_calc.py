"""Expected calibration error (ECE) for GUI click confidence (pure stdlib).

Bins confidence predictions into equal-width bins over [0, 1] (a
confidence of exactly 1.0 lands in the last bin) and computes::

    ECE = sum_b (n_b / N) * |accuracy_b - mean_confidence_b|
    MCE = max_b |accuracy_b - mean_confidence_b|

Empty bins are omitted. Records may be ``(confidence, correct)`` pairs
or dicts with ``confidence`` and ``correct`` keys; ``correct`` must be
a bool and confidence must be in [0, 1].

Public API: ``bin_index``, ``calibration_bins``, ``compute_ece``.
Report schema ``l3-portfolio/wt4-r0905-ece-calc/v1``. No CLI.
"""
SCHEMA = "l3-portfolio/wt4-r0905-ece-calc/v1"
DEFAULT_NUM_BINS = 10


def _parse_record(record):
    if isinstance(record, dict):
        try:
            confidence, correct = record["confidence"], record["correct"]
        except KeyError:
            raise ValueError(f"record needs confidence and correct: {record!r}") from None
    else:
        try:
            confidence, correct = record
        except (TypeError, ValueError):
            raise ValueError(f"record must be (confidence, correct), got {record!r}") from None
    if isinstance(confidence, bool) or not isinstance(confidence, (int, float)) \
            or not 0.0 <= confidence <= 1.0:
        raise ValueError(f"confidence must be in [0, 1], got {confidence!r}")
    if not isinstance(correct, bool):
        raise ValueError(f"correct must be a bool, got {correct!r}")
    return float(confidence), correct


def _validate_num_bins(num_bins):
    if isinstance(num_bins, bool) or not isinstance(num_bins, int) or num_bins < 1:
        raise ValueError(f"num_bins must be a positive int, got {num_bins!r}")
    return num_bins


def bin_index(confidence, num_bins=DEFAULT_NUM_BINS):
    """Equal-width bin index for a confidence in [0, 1]; 1.0 -> last bin."""
    _validate_num_bins(num_bins)
    if isinstance(confidence, bool) or not isinstance(confidence, (int, float)) \
            or not 0.0 <= confidence <= 1.0:
        raise ValueError(f"confidence must be in [0, 1], got {confidence!r}")
    return min(int(confidence * num_bins), num_bins - 1)


def calibration_bins(records, num_bins=DEFAULT_NUM_BINS):
    """Non-empty bins sorted by lower edge, with counts and gap stats."""
    _validate_num_bins(num_bins)
    buckets = {}
    for record in records:
        confidence, correct = _parse_record(record)
        buckets.setdefault(bin_index(confidence, num_bins), []).append(
            (confidence, correct))
    bins = []
    for index in sorted(buckets):
        members = buckets[index]
        n = len(members)
        mean_confidence = sum(c for c, _ in members) / n
        accuracy = sum(1 for _, ok in members if ok) / n
        bins.append({
            "bin": index,
            "lower": index / num_bins,
            "upper": (index + 1) / num_bins,
            "count": n,
            "mean_confidence": mean_confidence,
            "accuracy": accuracy,
            "gap": abs(accuracy - mean_confidence),
        })
    return bins


def compute_ece(records, num_bins=DEFAULT_NUM_BINS):
    """ECE/MCE report over (confidence, correct) records."""
    records = list(records)
    bins = calibration_bins(records, num_bins=num_bins)
    total = len(records)
    ece = (sum(b["count"] / total * b["gap"] for b in bins) if total else 0.0)
    return {
        "schema": SCHEMA,
        "num_bins": _validate_num_bins(num_bins),
        "checked": total,
        "ece": ece,
        "mce": max((b["gap"] for b in bins), default=0.0),
        "bins": bins,
    }
