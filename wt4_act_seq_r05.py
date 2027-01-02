"""Action trajectory check (pure stdlib).

Score predicted GUI click/type step sequences against golden
trajectories with Levenshtein edit distance and ratio
``1 - distance / max(len(pred), len(gold))`` (both empty -> 1.0).
Steps are strings (``"click:submit"``) or dicts with an
``action``/``type`` key plus optional ``target``/``text``; dicts
canonicalize to ``action`` or ``action:target``/``action:text``.
No CLI.

Public API: ``canonical_step``, ``canonicalize``, ``levenshtein``,
``levenshtein_ratio``, ``score_pair``, ``evaluate_pairs``.
Report schema ``l3-portfolio/wt4-act-seq-r05/v1``.
"""
SCHEMA = "l3-portfolio/wt4-act-seq-r05/v1"
DEFAULT_THRESHOLDS = (0.5, 0.8, 1.0)


def canonical_step(step):
    """Canonical string for one step; raises ValueError if malformed."""
    if isinstance(step, str):
        text = step.strip().lower()
        if not text:
            raise ValueError("step string must be non-empty")
        return text
    if isinstance(step, dict):
        action = step.get("action", step.get("type"))
        if not isinstance(action, str) or not action.strip():
            raise ValueError(f"step dict needs non-empty action/type: {step!r}")
        detail = step.get("target", step.get("text"))
        if detail is None:
            return action.strip().lower()
        if not isinstance(detail, str) or not detail.strip():
            raise ValueError(f"step target/text must be non-empty string: {step!r}")
        return f"{action.strip().lower()}:{detail.strip().lower()}"
    raise ValueError(f"step must be str or dict, got {step!r}")


def canonicalize(sequence):
    """Canonicalize a sequence of steps to a tuple of strings."""
    if isinstance(sequence, (str, dict)):
        raise ValueError("sequence must be a list/tuple of steps, not a single step")
    try:
        return tuple(canonical_step(s) for s in sequence)
    except TypeError:
        raise ValueError(f"sequence must be iterable, got {sequence!r}") from None


def levenshtein(a, b):
    """Edit distance (insert/delete/substitute) between two sequences."""
    a, b = canonicalize(a), canonicalize(b)
    if a == b:
        return 0
    if len(a) < len(b):
        a, b = b, a  # keep inner row short
    previous = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        current = [i]
        for j, cb in enumerate(b, 1):
            current.append(min(previous[j] + 1, current[j - 1] + 1,
                               previous[j - 1] + (ca != cb)))
        previous = current
    return previous[-1]


def levenshtein_ratio(a, b):
    """1 - distance/max(len); 1.0 when both empty, 0.0 when one empty."""
    a, b = canonicalize(a), canonicalize(b)
    if not a and not b:
        return 1.0
    return 1.0 - levenshtein(a, b) / max(len(a), len(b))


def score_pair(pred, gold, thresholds=DEFAULT_THRESHOLDS):
    """Score one predicted trajectory against its golden trajectory."""
    pred, gold = canonicalize(pred), canonicalize(gold)
    distance = levenshtein(pred, gold)
    ratio = 1.0 if not pred and not gold else 1.0 - distance / max(len(pred), len(gold))
    return {
        "distance": distance,
        "ratio": ratio,
        "exact_match": pred == gold,
        "pred_len": len(pred),
        "gold_len": len(gold),
        "passes": {str(t): ratio >= t for t in thresholds},
    }


def evaluate_pairs(pairs, thresholds=DEFAULT_THRESHOLDS):
    """Score (pred, gold) pairs; return (entries, aggregate report)."""
    entries = [score_pair(p, g, thresholds) for p, g in pairs]
    n = len(entries)
    report = {
        "schema": SCHEMA,
        "checked": n,
        "mean_ratio": sum(e["ratio"] for e in entries) / n if n else 0.0,
        "exact_match_rate": sum(e["exact_match"] for e in entries) / n if n else 0.0,
    }
    for t in thresholds:
        report[f"pass@{t}"] = sum(e["passes"][str(t)] for e in entries) / n if n else 0.0
    return entries, report
