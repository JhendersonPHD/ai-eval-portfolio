"""Action trajectory step diff via longest common subsequence (pure stdlib).

Aligns an expected (golden) GUI agent action sequence with a predicted
one using classic LCS dynamic programming, then backtracks to an edit
script of ``match`` / ``delete`` (expected step missing from pred) /
``insert`` (extra predicted step) operations. Scores: LCS length,
recall = LCS / len(expected), precision = LCS / len(pred), and
``score`` = LCS / max(len(expected), len(pred)) (1.0 when both empty).
``first_divergence`` is the first op index that is not a match, or
None when the sequences are identical.

Actions may be strings (compared verbatim) or dicts, normalized to
``(action, x, y, amount, text)`` tuples using ``action``/``type`` and
whichever of those fields are present. No CLI.
Report schema ``l3-portfolio/wt4-r0905-traj-diff/v1``.
"""
SCHEMA = "l3-portfolio/wt4-r0905-traj-diff/v1"


def normalize_action(action):
    """Normalize an action to a hashable key for LCS comparison."""
    if isinstance(action, str):
        return action
    if isinstance(action, dict):
        kind = action.get("action", action.get("type"))
        if kind is None:
            raise ValueError(f"action dict needs 'action' or 'type': {action!r}")
        return (kind, action.get("x"), action.get("y"),
                action.get("amount"), action.get("text"))
    return action


def _lcs_table(expected, pred):
    n, m = len(expected), len(pred)
    table = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n - 1, -1, -1):
        for j in range(m - 1, -1, -1):
            if expected[i] == pred[j]:
                table[i][j] = table[i + 1][j + 1] + 1
            else:
                table[i][j] = max(table[i + 1][j], table[i][j + 1])
    return table


def diff_trajectories(expected, pred):
    """Return the LCS alignment report for expected vs predicted actions."""
    expected = [normalize_action(a) for a in expected]
    pred = [normalize_action(a) for a in pred]
    table = _lcs_table(expected, pred)
    ops = []
    i = j = 0
    while i < len(expected) and j < len(pred):
        if expected[i] == pred[j]:
            ops.append({"op": "match", "expected_index": i, "pred_index": j,
                        "action": expected[i]})
            i += 1
            j += 1
        elif table[i + 1][j] >= table[i][j + 1]:
            ops.append({"op": "delete", "expected_index": i, "pred_index": None,
                        "action": expected[i]})
            i += 1
        else:
            ops.append({"op": "insert", "expected_index": None, "pred_index": j,
                        "action": pred[j]})
            j += 1
    while i < len(expected):
        ops.append({"op": "delete", "expected_index": i, "pred_index": None,
                    "action": expected[i]})
        i += 1
    while j < len(pred):
        ops.append({"op": "insert", "expected_index": None, "pred_index": j,
                    "action": pred[j]})
        j += 1
    lcs_length = table[0][0]
    first_divergence = next((k for k, op in enumerate(ops) if op["op"] != "match"),
                            None)
    return {
        "schema": SCHEMA,
        "lcs_length": lcs_length,
        "expected_length": len(expected),
        "pred_length": len(pred),
        "recall": lcs_length / len(expected) if expected else 1.0,
        "precision": lcs_length / len(pred) if pred else 1.0,
        "score": (lcs_length / max(len(expected), len(pred))
                  if max(len(expected), len(pred)) else 1.0),
        "first_divergence": first_divergence,
        "ops": ops,
    }


def compare_trajectories(pairs):
    """Aggregate diffs over (expected, pred) pairs; return (entries, report)."""
    entries = [diff_trajectories(e, p) for e, p in pairs]
    n = len(entries)
    report = {
        "schema": SCHEMA,
        "checked": n,
        "mean_score": sum(e["score"] for e in entries) / n if n else 0.0,
        "mean_recall": sum(e["recall"] for e in entries) / n if n else 0.0,
        "mean_precision": sum(e["precision"] for e in entries) / n if n else 0.0,
        "exact_rate": sum(e["first_divergence"] is None for e in entries) / n if n else 0.0,
    }
    return entries, report
