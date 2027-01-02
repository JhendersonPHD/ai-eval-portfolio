"""Scroll direction + step-band comparator (pure stdlib).

A scroll gesture is a signed delta along one axis: positive = down
(vertical, per ``WheelEvent.deltaY``) or right (horizontal); negative =
up / left. Gestures may be given as a bare number (vertical), a dict
``{"axis": "vertical"|"horizontal", "delta": number}``, or a ``(dx, dy)``
pair (dominant axis wins; ties go vertical).

``check_scroll`` passes iff the predicted direction matches the target
(beyond ``deadzone``) and the step ratio ``|pred| / |target|`` lies in
``[min_ratio, max_ratio]`` (default 0.5-2.0). A zero target requires a
zero prediction; a zero prediction against a nonzero target fails both.

Public API: ``parse_scroll``, ``scroll_direction``, ``direction_matches``,
``step_ratio``, ``step_in_band``, ``check_scroll``, ``check_scrolls``.
Report schema ``l3-portfolio/wt4-scroll-dir-ok/v1``. No CLI.
"""
import math

SCHEMA = "l3-portfolio/wt4-scroll-dir-ok/v1"
_AXES = ("vertical", "horizontal")
_POSITIVE = {"vertical": "down", "horizontal": "right"}
_NEGATIVE = {"vertical": "up", "horizontal": "left"}


def _num(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a real number")
    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite")
    return float(value)


def parse_scroll(gesture):
    """Normalise a gesture to ``(axis, signed_delta)``."""
    if isinstance(gesture, dict):
        axis = gesture.get("axis", "vertical")
        if axis not in _AXES:
            raise ValueError("axis must be 'vertical' or 'horizontal'")
        return axis, _num(gesture.get("delta"), "delta")
    if isinstance(gesture, (list, tuple)):
        if len(gesture) != 2:
            raise ValueError("gesture pair must be (dx, dy)")
        dx, dy = _num(gesture[0], "dx"), _num(gesture[1], "dy")
        return ("horizontal", dx) if abs(dx) > abs(dy) else ("vertical", dy)
    return "vertical", _num(gesture, "delta")


def scroll_direction(gesture, deadzone=0.0):
    """``down``/``up``/``right``/``left``/``none`` for a gesture."""
    axis, delta = parse_scroll(gesture)
    deadzone = _num(deadzone, "deadzone")
    if delta > deadzone:
        return _POSITIVE[axis]
    if delta < -deadzone:
        return _NEGATIVE[axis]
    return "none"


def direction_matches(pred, target, deadzone=0.0):
    """True iff predicted and target directions (and axis) agree."""
    return scroll_direction(pred, deadzone) == scroll_direction(target, deadzone)


def step_ratio(pred, target):
    """``|pred delta| / |target delta|``; None when the target is zero."""
    _, p_delta = parse_scroll(pred)
    _, t_delta = parse_scroll(target)
    if t_delta == 0.0:
        return None
    return abs(p_delta) / abs(t_delta)


def step_in_band(pred, target, min_ratio=0.5, max_ratio=2.0, deadzone=0.0):
    """True iff step ratio is in band (zero target needs zero pred)."""
    _, t_delta = parse_scroll(target)
    if t_delta == 0.0:
        return scroll_direction(pred, deadzone) == "none"
    ratio = step_ratio(pred, target)
    return _num(min_ratio, "min_ratio") <= ratio <= _num(max_ratio, "max_ratio")


def check_scroll(pred, target, min_ratio=0.5, max_ratio=2.0, deadzone=0.0):
    """Score one predicted scroll against one target scroll."""
    p_axis, p_delta = parse_scroll(pred)
    t_axis, t_delta = parse_scroll(target)
    dir_ok = direction_matches(pred, target, deadzone=deadzone)
    step_ok = step_in_band(pred, target, min_ratio=min_ratio,
                           max_ratio=max_ratio, deadzone=deadzone)
    return {"schema": SCHEMA, "pred_axis": p_axis, "pred_delta": p_delta,
            "target_axis": t_axis, "target_delta": t_delta,
            "pred_direction": scroll_direction(pred, deadzone),
            "target_direction": scroll_direction(target, deadzone),
            "direction_ok": dir_ok, "step_ok": step_ok,
            "ratio": (round(step_ratio(pred, target), 4)
                      if step_ratio(pred, target) is not None else None),
            "passes": dir_ok and step_ok,
            "min_ratio": _num(min_ratio, "min_ratio"),
            "max_ratio": _num(max_ratio, "max_ratio"),
            "deadzone": _num(deadzone, "deadzone")}


def check_scrolls(pairs, min_ratio=0.5, max_ratio=2.0, deadzone=0.0):
    """Score ``(pred, target)`` scroll pairs; return (entries, report)."""
    entries = [check_scroll(p, t, min_ratio=min_ratio, max_ratio=max_ratio,
                            deadzone=deadzone) for p, t in pairs]
    n = len(entries)
    ratios = [e["ratio"] for e in entries if e["ratio"] is not None]
    return entries, {"schema": SCHEMA, "checked": n,
                     "passed": sum(1 for e in entries if e["passes"]),
                     "pass_rate": round(sum(1 for e in entries if e["passes"]) / n, 4) if n else 0.0,
                     "direction_rate": round(sum(1 for e in entries if e["direction_ok"]) / n, 4) if n else 0.0,
                     "step_rate": round(sum(1 for e in entries if e["step_ok"]) / n, 4) if n else 0.0,
                     "mean_ratio": round(sum(ratios) / len(ratios), 4) if ratios else None,
                     "min_ratio": _num(min_ratio, "min_ratio"),
                     "max_ratio": _num(max_ratio, "max_ratio"),
                     "entries": entries}
