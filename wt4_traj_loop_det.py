"""Trajectory loop detector: repeated identical action blocks in episodes.

A loop is a block of ``period`` actions repeated ``>= min_repeats`` times
back-to-back (period 1 = same action stuck). ``find_loops`` scans left to
right, smallest period first at each start, and skips past each reported
run so loops never overlap. Actions are compared canonically (dict key
order irrelevant, 1 != "1"), same as ``wt4_act_edit_dist``.

Public API: ``find_loops``, ``has_loop``, ``max_consecutive_identical``,
``check_trajectory``, ``check_trajectories``.
Report schema ``l3-portfolio/wt4-traj-loop-det/v1``. No CLI.
"""
import math

SCHEMA = "l3-portfolio/wt4-traj-loop-det/v1"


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


def _parse_trace(trace):
    if isinstance(trace, (str, bytes)) or not isinstance(trace, (list, tuple)):
        raise ValueError("trace must be a list/tuple of actions")
    return [_key(a) for a in trace]


def _pos_int(value, name):
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f"{name} must be a positive int")
    return value


def find_loops(trace, min_repeats=2, max_period=8):
    """Non-overlapping repeated blocks, earliest first, smallest period first."""
    keys = _parse_trace(trace)
    min_repeats = _pos_int(min_repeats, "min_repeats")
    max_period = _pos_int(max_period, "max_period")
    loops, start = [], 0
    while start + 2 <= len(keys):
        found = None
        for period in range(1, min(max_period, (len(keys) - start) // min_repeats) + 1):
            block = keys[start:start + period]
            repeats = 1
            while (start + (repeats + 1) * period <= len(keys)
                   and keys[start + repeats * period:start + (repeats + 1) * period] == block):
                repeats += 1
            if repeats >= min_repeats:
                found = {"period": period, "pattern": list(trace[start:start + period]),
                         "start": start, "repeats": repeats,
                         "end": start + repeats * period}
                break
        if found is None:
            start += 1
        else:
            loops.append(found)
            start = found["end"]
    return loops


def has_loop(trace, min_repeats=2, max_period=8):
    """True iff the trace contains at least one repeated action block."""
    return bool(find_loops(trace, min_repeats=min_repeats, max_period=max_period))


def max_consecutive_identical(trace):
    """Longest run of the same action in a row (0 for an empty trace)."""
    keys = _parse_trace(trace)
    best = run = 0
    for i, key in enumerate(keys):
        run = run + 1 if i and key == keys[i - 1] else 1
        best = max(best, run)
    return best


def check_trajectory(trace, min_repeats=2, max_period=8):
    """Analyse one episode trace for loops."""
    loops = find_loops(trace, min_repeats=min_repeats, max_period=max_period)
    keys = _parse_trace(trace)
    loop_actions = sum(l["repeats"] * l["period"] for l in loops)
    return {"schema": SCHEMA, "length": len(keys), "has_loop": bool(loops),
            "loops": loops, "loop_count": len(loops),
            "loop_fraction": round(loop_actions / len(keys), 4) if keys else 0.0,
            "max_consecutive_identical": max_consecutive_identical(trace),
            "distinct_actions": len(set(keys)),
            "min_repeats": _pos_int(min_repeats, "min_repeats"),
            "max_period": _pos_int(max_period, "max_period")}


def check_trajectories(traces, min_repeats=2, max_period=8):
    """Analyse many episode traces; return (entries, report)."""
    entries = [check_trajectory(t, min_repeats=min_repeats, max_period=max_period)
               for t in traces]
    n = len(entries)
    return entries, {"schema": SCHEMA, "checked": n,
                     "looping": sum(1 for e in entries if e["has_loop"]),
                     "loop_rate": round(sum(1 for e in entries if e["has_loop"]) / n, 4) if n else 0.0,
                     "mean_loop_fraction": round(sum(e["loop_fraction"] for e in entries) / n, 4) if n else 0.0,
                     "entries": entries}
