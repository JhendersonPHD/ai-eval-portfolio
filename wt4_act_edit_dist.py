"""Levenshtein edit distance between agent and reference GUI action traces.

Compares two ordered action sequences with unit-cost insert / delete /
substitute. ``normalized_edit_distance`` divides by the longer trace, so
0.0 = identical and 1.0 = no shared structure (all substituted / one
empty). Actions may be strings or nested dicts/lists/scalars; equality is
by canonical form (dict key order and 1 vs "1" do not matter / do matter
respectively). Traces must be lists/tuples, not bare strings.

Public API: ``edit_distance``, ``normalized_edit_distance``,
``trace_similarity``, ``edit_alignment``, ``check_trace``,
``check_traces``. Report schema ``l3-portfolio/wt4-act-edit-dist/v1``.
No CLI.
"""
import math

SCHEMA = "l3-portfolio/wt4-act-edit-dist/v1"


def _key(action):
    """Canonical hashable form of one action."""
    if isinstance(action, str):
        return ("str", action)
    if isinstance(action, dict):
        return ("dict", tuple(sorted((str(k), _key(v))
                                     for k, v in action.items())))
    if isinstance(action, (list, tuple)):
        return ("seq", tuple(_key(v) for v in action))
    return ("val", type(action).__name__, repr(action))


def _parse_trace(trace, name):
    if isinstance(trace, (str, bytes)) or not isinstance(trace, (list, tuple)):
        raise ValueError(f"{name} must be a list/tuple of actions")
    return [_key(a) for a in trace]


def edit_distance(agent, reference):
    """Unit-cost Levenshtein distance between two action traces."""
    a, b = _parse_trace(agent, "agent"), _parse_trace(reference, "reference")
    if not a:
        return len(b)
    if not b:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ka in enumerate(a, 1):
        cur = [i] + [0] * len(b)
        for j, kb in enumerate(b, 1):
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1,
                         prev[j - 1] + (ka != kb))
        prev = cur
    return prev[-1]


def normalized_edit_distance(agent, reference):
    """Edit distance / max trace length; 0.0 when both traces are empty."""
    a, b = _parse_trace(agent, "agent"), _parse_trace(reference, "reference")
    longest = max(len(a), len(b))
    if longest == 0:
        return 0.0
    return edit_distance(a, b) / longest


def trace_similarity(agent, reference):
    """1 - normalized edit distance; 1.0 for identical traces."""
    return 1.0 - normalized_edit_distance(agent, reference)


def edit_alignment(agent, reference):
    """Optimal alignment as ops: match / substitute / delete / insert.

    ``delete`` consumes an agent action only; ``insert`` a reference
    action only. Replaying the ops in order reconstructs both traces.
    """
    a, b = _parse_trace(agent, "agent"), _parse_trace(reference, "reference")
    n, m = len(a), len(b)
    dp = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        dp[i][0] = i
    for j in range(1, m + 1):
        dp[0][j] = j
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            dp[i][j] = min(dp[i - 1][j] + 1, dp[i][j - 1] + 1,
                           dp[i - 1][j - 1] + (a[i - 1] != b[j - 1]))
    ops, i, j = [], n, m
    while i > 0 or j > 0:
        if i > 0 and j > 0 and dp[i][j] == dp[i - 1][j - 1] + (a[i - 1] != b[j - 1]):
            ops.append({"op": "match" if a[i - 1] == b[j - 1] else "substitute",
                        "agent": agent[i - 1], "reference": reference[j - 1]})
            i, j = i - 1, j - 1
        elif i > 0 and dp[i][j] == dp[i - 1][j] + 1:
            ops.append({"op": "delete", "agent": agent[i - 1], "reference": None})
            i -= 1
        else:
            ops.append({"op": "insert", "agent": None, "reference": reference[j - 1]})
            j -= 1
    return list(reversed(ops))


def check_trace(agent, reference, max_normalized=0.0):
    """Score one agent trace against one reference trace."""
    distance = edit_distance(agent, reference)
    normalized = normalized_edit_distance(agent, reference)
    return {"schema": SCHEMA, "distance": distance,
            "normalized": round(normalized, 4),
            "similarity": round(1.0 - normalized, 4),
            "exact": distance == 0,
            "passes": normalized <= _num(max_normalized, "max_normalized"),
            "max_normalized": _num(max_normalized, "max_normalized"),
            "agent_len": len(_parse_trace(agent, "agent")),
            "reference_len": len(_parse_trace(reference, "reference"))}


def _num(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a real number")
    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite")
    return float(value)


def check_traces(pairs, max_normalized=0.0):
    """Score ``(agent, reference)`` trace pairs; return (entries, report)."""
    entries = [check_trace(a, r, max_normalized=max_normalized) for a, r in pairs]
    n = len(entries)
    return entries, {"schema": SCHEMA, "checked": n,
                     "exact": sum(1 for e in entries if e["exact"]),
                     "exact_rate": round(sum(1 for e in entries if e["exact"]) / n, 4) if n else 0.0,
                     "passed": sum(1 for e in entries if e["passes"]),
                     "pass_rate": round(sum(1 for e in entries if e["passes"]) / n, 4) if n else 0.0,
                     "mean_distance": round(sum(e["distance"] for e in entries) / n, 4) if n else 0.0,
                     "mean_normalized": round(sum(e["normalized"] for e in entries) / n, 4) if n else 0.0,
                     "mean_similarity": round(sum(e["similarity"] for e in entries) / n, 4) if n else 0.0,
                     "max_normalized": _num(max_normalized, "max_normalized"),
                     "entries": entries}
