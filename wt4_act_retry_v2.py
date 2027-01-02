"""Bounded exponential retry backoff for flaky DOM clicks (pure stdlib).

Delay for 0-based ``attempt`` is ``min(base_ms * factor**attempt,
max_ms)``, optionally jittered: ``"full"`` draws uniformly from
``[0, capped]``, ``"equal"`` from ``[capped/2, capped]``. ``rng`` is
any object with ``uniform(a, b)`` (e.g. ``random.Random``); the
``random`` module is used when omitted. No CLI.

Public API: ``retry_delay``, ``retry_schedule``, ``retry_plan``.
Report schema ``l3-portfolio/wt4-act-retry-v2/v1``.
"""
import math
import random

SCHEMA = "l3-portfolio/wt4-act-retry-v2/v1"
DEFAULT_BASE_MS = 100.0
DEFAULT_FACTOR = 2.0
DEFAULT_MAX_MS = 5000.0
_JITTERS = ("none", "full", "equal")


def _num(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a number, got {value!r}")
    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite, got {value!r}")
    return float(value)


def _check(attempt, base_ms, factor, max_ms, jitter):
    if isinstance(attempt, bool) or not isinstance(attempt, int) or attempt < 0:
        raise ValueError(f"attempt must be an int >= 0, got {attempt!r}")
    base_ms, factor, max_ms = (_num(base_ms, "base_ms"), _num(factor, "factor"),
                               _num(max_ms, "max_ms"))
    if base_ms <= 0:
        raise ValueError("base_ms must be > 0")
    if factor < 1:
        raise ValueError("factor must be >= 1")
    if max_ms <= 0:
        raise ValueError("max_ms must be > 0")
    if jitter not in _JITTERS:
        raise ValueError(f"jitter must be one of {_JITTERS}, got {jitter!r}")
    return base_ms, factor, max_ms


def retry_delay(attempt, base_ms=DEFAULT_BASE_MS, factor=DEFAULT_FACTOR,
                max_ms=DEFAULT_MAX_MS, jitter="none", rng=None):
    """Delay in ms before retry ``attempt`` (0-based), capped and jittered."""
    base_ms, factor, max_ms = _check(attempt, base_ms, factor, max_ms, jitter)
    capped = min(base_ms * factor ** attempt, max_ms)
    if jitter == "none":
        return round(capped, 4)
    rng = random if rng is None else rng
    if jitter == "full":
        return round(rng.uniform(0.0, capped), 4)
    return round(rng.uniform(capped / 2, capped), 4)


def retry_schedule(max_attempts, base_ms=DEFAULT_BASE_MS,
                   factor=DEFAULT_FACTOR, max_ms=DEFAULT_MAX_MS,
                   jitter="none", rng=None):
    """Delays for attempts ``0 .. max_attempts - 1`` (empty if 0)."""
    if isinstance(max_attempts, bool) or not isinstance(max_attempts, int) \
            or max_attempts < 0:
        raise ValueError(f"max_attempts must be an int >= 0, got {max_attempts!r}")
    return [retry_delay(a, base_ms=base_ms, factor=factor, max_ms=max_ms,
                        jitter=jitter, rng=rng) for a in range(max_attempts)]


def retry_plan(max_attempts, base_ms=DEFAULT_BASE_MS, factor=DEFAULT_FACTOR,
               max_ms=DEFAULT_MAX_MS, jitter="none", rng=None):
    """Schedule plus total wait and how many delays hit the cap."""
    delays = retry_schedule(max_attempts, base_ms=base_ms, factor=factor,
                            max_ms=max_ms, jitter=jitter, rng=rng)
    return {"schema": SCHEMA, "attempts": max_attempts, "delays_ms": delays,
            "total_ms": round(sum(delays), 4),
            "capped": sum(1 for d in delays if d >= max_ms),
            "base_ms": base_ms, "factor": factor, "max_ms": max_ms,
            "jitter": jitter}
