"""Type-action text comparator (pure stdlib).

Scores typed text against expected text, ignoring trailing-whitespace
differences only: trailing spaces/tabs (and other trailing whitespace)
on each line, plus trailing blank lines at the end of the string.
Leading whitespace, internal whitespace, line breaks, and case are
preserved and scored. Similarity is a Levenshtein character ratio on
the normalized strings. No CLI.

Public API: ``normalize_typed``, ``edit_distance``, ``typed_accuracy``,
``exact_match``, ``score_type_action``, ``score_type_actions``.
Report schema ``l3-portfolio/wt4-type-act-norm/v1``.
"""
SCHEMA = "l3-portfolio/wt4-type-act-norm/v1"
DEFAULT_THRESHOLD = 1.0


def normalize_typed(text):
    """Strip trailing whitespace per line and drop trailing blank lines.

    ``None`` becomes ``""``. Non-strings are coerced with ``str``.
    Leading/internal whitespace and case are untouched.
    """
    if text is None:
        return ""
    lines = [line.rstrip() for line in str(text).split("\n")]
    while lines and not lines[-1]:
        lines.pop()
    return "\n".join(lines)


def edit_distance(a, b):
    """Levenshtein distance between two strings (two-row DP)."""
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def typed_accuracy(observed, expected):
    """Character accuracy 1 - distance/max_len on normalized inputs.

    1.0 when both normalize to empty; 0.0 when exactly one does.
    """
    na, nb = normalize_typed(observed), normalize_typed(expected)
    if not na and not nb:
        return 1.0
    if not na or not nb:
        return 0.0
    return 1.0 - edit_distance(na, nb) / max(len(na), len(nb))


def exact_match(observed, expected):
    """True when normalized observed and expected are identical."""
    return normalize_typed(observed) == normalize_typed(expected)


def score_type_action(observed, expected, threshold=DEFAULT_THRESHOLD):
    """Score one typed action against its expected text."""
    if not 0 <= threshold <= 1:
        raise ValueError("threshold must be in [0, 1]")
    score = typed_accuracy(observed, expected)
    return {"schema": SCHEMA, "observed": normalize_typed(observed),
            "expected": normalize_typed(expected), "score": round(score, 4),
            "exact": exact_match(observed, expected),
            "threshold": threshold, "match": score >= threshold}


def score_type_actions(pairs, threshold=DEFAULT_THRESHOLD):
    """Score ``(observed, expected)`` pairs; return (results, report)."""
    results = [score_type_action(o, e, threshold=threshold) for o, e in pairs]
    return results, {"schema": SCHEMA, "checked": len(results),
                     "matched": sum(1 for r in results if r["match"]),
                     "exact": sum(1 for r in results if r["exact"]),
                     "mean_score": round(
                         sum(r["score"] for r in results) / len(results), 4)
                     if results else 0.0,
                     "entries": results}
