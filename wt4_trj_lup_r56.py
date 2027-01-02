"""Action trajectory loop detector for click/scroll cycles (pure stdlib).

Finds maximal spans where a click/scroll pattern repeats consecutively
inside a recorded agent trajectory, e.g. ``click -> scroll -> click ->
scroll``. Clicks match when their points are within ``tolerance_px``
(Euclidean); scrolls match on direction and amount. Any non-click/scroll
action breaks a run. Spans are non-overlapping, earliest first, and use
the smallest period that repeats at least ``min_repeats`` times.

Actions may be dicts (``action``/``type`` plus ``x``/``y`` for clicks,
``amount`` and optional ``direction`` for scrolls) or tuples:
``("click", x, y)`` / ``("scroll", amount)`` / ``("scroll", direction,
amount)``. A scroll amount's sign implies direction when omitted
(negative = up, positive = down).

Public API: ``normalize_action``, ``actions_match``, ``find_loops``,
``has_loop``, ``summarize``.
Report schema ``l3-portfolio/wt4-trj-lup-r56/v1``. No CLI.
"""
import math

SCHEMA = "l3-portfolio/wt4-trj-lup-r56/v1"
DEFAULT_MIN_REPEATS = 2
DEFAULT_MAX_PERIOD = 4
DEFAULT_TOLERANCE_PX = 8.0


def _num(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)) \
            or not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number, got {value!r}")
    return float(value)


def _pos_int(value, name):
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise ValueError(f"{name} must be a positive int, got {value!r}")
    return value


def normalize_action(action):
    """Return ('click', x, y) / ('scroll', direction, amount) / None.

    None for non-click/scroll actions (run breakers). Raises ValueError
    for malformed click/scroll actions.
    """
    if isinstance(action, dict):
        kind = action.get("action", action.get("type"))
        if kind == "click":
            return ("click", _num(action.get("x"), "x"), _num(action.get("y"), "y"))
        if kind == "scroll":
            amount = _num(action.get("amount"), "amount")
            direction = action.get("direction")
            if direction is None:
                direction = "up" if amount < 0 else "down"
            if direction not in ("up", "down"):
                raise ValueError(f"direction must be 'up' or 'down', got {direction!r}")
            return ("scroll", direction, amount)
        return None
    if isinstance(action, (tuple, list)) and action:
        if action[0] == "click" and len(action) == 3:
            return ("click", _num(action[1], "x"), _num(action[2], "y"))
        if action[0] == "scroll" and len(action) == 2:
            amount = _num(action[1], "amount")
            return ("scroll", "up" if amount < 0 else "down", amount)
        if action[0] == "scroll" and len(action) == 3:
            if action[1] not in ("up", "down"):
                raise ValueError(f"direction must be 'up' or 'down', got {action[1]!r}")
            return ("scroll", action[1], _num(action[2], "amount"))
        return None
    return None


def actions_match(a, b, tolerance_px=DEFAULT_TOLERANCE_PX):
    """True when two normalized click/scroll actions count as the same step."""
    if a is None or b is None or a[0] != b[0]:
        return False
    if a[0] == "click":
        return math.hypot(a[1] - b[1], a[2] - b[2]) <= tolerance_px
    return a[1] == b[1] and a[2] == b[2]


def _pattern_matches(seq, start, period, tolerance_px):
    """True when seq[start:start+period] matches the block before it."""
    for offset in range(period):
        if not actions_match(seq[start + offset], seq[start + offset - period],
                             tolerance_px):
            return False
    return True


def find_loops(trace, min_repeats=DEFAULT_MIN_REPEATS,
               max_period=DEFAULT_MAX_PERIOD,
               tolerance_px=DEFAULT_TOLERANCE_PX):
    """Return loop spans as dicts with start/end (exclusive), period,
    repeats, and the pattern (first period's normalized actions)."""
    _pos_int(min_repeats, "min_repeats")
    _pos_int(max_period, "max_period")
    if tolerance_px < 0:
        raise ValueError(f"tolerance_px must be >= 0, got {tolerance_px!r}")
    seq = [normalize_action(a) for a in trace]
    spans = []
    i = 0
    while i < len(seq):
        if seq[i] is None:
            i += 1
            continue
        emitted = False
        for period in range(1, min(max_period, len(seq) - i) + 1):
            if seq[i + period - 1] is None:
                break  # first block itself broken; longer periods also broken
            repeats = 1
            while (i + (repeats + 1) * period <= len(seq)
                   and all(seq[i + repeats * period + k] is not None
                           for k in range(period))
                   and _pattern_matches(seq, i + repeats * period, period,
                                        tolerance_px)):
                repeats += 1
            if repeats >= min_repeats:
                end = i + repeats * period
                spans.append({
                    "start": i, "end": end, "period": period,
                    "repeats": repeats, "pattern": list(seq[i:i + period]),
                })
                i = end
                emitted = True
                break
        if not emitted:
            i += 1
    return spans


def has_loop(trace, **kwargs):
    """True when the trajectory contains at least one loop span."""
    return bool(find_loops(trace, **kwargs))


def summarize(traces, **kwargs):
    """Aggregate loop stats over many traces (each a list of actions)."""
    per_trace = []
    total_spans = 0
    for trace in traces:
        spans = find_loops(trace, **kwargs)
        per_trace.append(spans)
        total_spans += len(spans)
    n = len(traces)
    return {
        "schema": SCHEMA,
        "traces_checked": n,
        "traces_with_loop": sum(1 for s in per_trace if s),
        "loop_rate": sum(1 for s in per_trace if s) / n if n else 0.0,
        "total_spans": total_spans,
        "spans": per_trace,
    }
