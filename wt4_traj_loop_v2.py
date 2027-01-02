"""Trajectory loop detector on action-coordinate triples (pure stdlib).

A step is reduced to an ``(action, x, y)`` triple — from a dict with
``action``/``type``/``name``/``kind`` plus ``x``/``y`` (or a
``point``/``coords``/``position`` pair), or a 3-tuple
``(action, x, y)``. A loop is a block of ``period`` triples repeated
``>= min_repeats`` times back-to-back (period 1 = stuck on one
action+coordinate). ``find_triple_loops`` scans left to right,
smallest period first at each start, skipping past each reported run
so loops never overlap. No CLI.

Public API: ``action_triple``, ``find_triple_loops``,
``triple_loop_report``, ``check_trajectories``.
Report schema ``l3-portfolio/wt4-traj-loop-v2/v1``.
"""
import math

SCHEMA = "l3-portfolio/wt4-traj-loop-v2/v1"
_ACTION_KEYS = ("action", "type", "name", "kind")
_COORD_KEYS = ("point", "coords", "position")


def _num(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)) \
            or not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number, got {value!r}")
    return float(value)


def _pair(value):
    if isinstance(value, dict):
        if "x" not in value or "y" not in value:
            raise ValueError(f"coordinate dict needs x and y: {value!r}")
        return _num(value["x"], "x"), _num(value["y"], "y")
    try:
        coords = tuple(value)
    except TypeError:
        raise ValueError(f"coordinates must be a pair, got {value!r}") from None
    if len(coords) != 2:
        raise ValueError(f"coordinates need 2 values, got {value!r}")
    return _num(coords[0], "x"), _num(coords[1], "y")


def action_triple(step):
    """Normalize one step to ``(action, x, y)``."""
    if isinstance(step, (list, tuple)) and len(step) == 3:
        action, x, y = step
        if not isinstance(action, str) or not action:
            raise ValueError(f"action must be a non-empty string, got {action!r}")
        return action, _num(x, "x"), _num(y, "y")
    if isinstance(step, dict):
        action = next((step[k] for k in _ACTION_KEYS if k in step), None)
        if not isinstance(action, str) or not action:
            raise ValueError(f"step needs a non-empty action string: {step!r}")
        if "x" in step and "y" in step:
            return action, _num(step["x"], "x"), _num(step["y"], "y")
        for key in _COORD_KEYS:
            if key in step:
                x, y = _pair(step[key])
                return action, x, y
        raise ValueError(f"step needs x/y or a coordinate pair: {step!r}")
    raise ValueError(f"step must be a dict or (action, x, y) triple, got {step!r}")


def _pos_int(value, name):
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f"{name} must be a positive int, got {value!r}")
    return value


def _triples(trace):
    if isinstance(trace, (str, bytes)) or not isinstance(trace, (list, tuple)):
        raise ValueError("trace must be a list/tuple of steps")
    return [action_triple(s) for s in trace]


def find_triple_loops(trace, min_repeats=2, max_period=4):
    """Non-overlapping repeated triple blocks, earliest first."""
    min_repeats = _pos_int(min_repeats, "min_repeats")
    max_period = _pos_int(max_period, "max_period")
    triples = _triples(trace)
    loops, i = [], 0
    while i < len(triples):
        found = None
        for period in range(1, min(max_period, (len(triples) - i) // min_repeats) + 1):
            block = triples[i:i + period]
            repeats = 1
            while triples[i + repeats * period:i + (repeats + 1) * period] == block:
                repeats += 1
            if repeats >= min_repeats:
                found = {"period": period, "repeats": repeats, "start": i,
                         "end": i + repeats * period,
                         "triples": [list(t) for t in block]}
                break
        if found:
            loops.append(found)
            i = found["end"]
        else:
            i += 1
    return loops


def _max_consecutive(triples):
    best = run = 0
    for idx, triple in enumerate(triples):
        run = run + 1 if idx and triple == triples[idx - 1] else 1
        best = max(best, run)
    return best


def triple_loop_report(trace, min_repeats=2, max_period=4):
    """Loop report for one episode trace."""
    triples = _triples(trace)
    loops = find_triple_loops(triples, min_repeats=min_repeats,
                              max_period=max_period)
    total = len(triples)
    return {"schema": SCHEMA, "has_loop": bool(loops), "loops": loops,
            "total_steps": total, "unique_triples": len(set(triples)),
            "repeat_fraction": round(1 - len(set(triples)) / total, 4)
            if total else 0.0,
            "max_consecutive": _max_consecutive(triples),
            "loop_steps": sum(l["end"] - l["start"] for l in loops),
            "min_repeats": min_repeats, "max_period": max_period}


def check_trajectories(traces, min_repeats=2, max_period=4):
    """Analyse many episode traces; return (entries, report)."""
    entries = [triple_loop_report(t, min_repeats=min_repeats,
                                  max_period=max_period) for t in traces]
    return entries, {"schema": SCHEMA, "checked": len(entries),
                     "looped": sum(1 for e in entries if e["has_loop"]),
                     "mean_repeat_fraction": round(
                         sum(e["repeat_fraction"] for e in entries) / len(entries), 4)
                     if entries else 0.0,
                     "entries": entries}
