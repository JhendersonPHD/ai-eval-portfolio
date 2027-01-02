"""Step timeout failure tagger for CUA evaluation episodes (pure stdlib).

Classifies each step as ``ok``, ``timeout``, ``wrong_click``,
``timeout_wrong_click``, or ``aborted``. A step times out when its
latency (``latency_ms``/``duration_ms``/``elapsed_ms``/``dt_ms`` in ms,
or ``*_s`` in seconds) is strictly greater than ``timeout_ms``, or its
``status``/``outcome`` says so. A click is wrong when ``hit``,
``correct``, ``hit_target``, or ``clicked_target`` is False, or the
status/outcome is ``wrong_click``/``miss``. An episode takes the tag of
its first non-``ok`` step. No CLI.

Public API: ``step_latency_ms``, ``is_wrong_click``, ``classify_step``,
``tag_episode``, ``tag_episodes``.
Report schema ``l3-portfolio/wt4-step-to-flag/v1``.
"""
import math

SCHEMA = "l3-portfolio/wt4-step-to-flag/v1"
DEFAULT_TIMEOUT_MS = 30000.0
_MS_KEYS = ("latency_ms", "duration_ms", "elapsed_ms", "dt_ms")
_S_KEYS = ("latency_s", "duration_s", "elapsed_s", "dt_s")
_HIT_KEYS = ("hit", "correct", "hit_target", "clicked_target")
_TIMEOUT_WORDS = {"timeout", "timed_out", "timed-out"}
_WRONG_WORDS = {"wrong_click", "wrong-click", "miss", "missed"}
TAGS = ("ok", "timeout", "wrong_click", "timeout_wrong_click", "aborted")


def _num(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a number, got {value!r}")
    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite, got {value!r}")
    return float(value)


def step_latency_ms(step):
    """Step latency in ms, or None when the step carries none."""
    if not isinstance(step, dict):
        raise ValueError(f"step must be a dict, got {step!r}")
    for key in _MS_KEYS:
        if key in step:
            value = _num(step[key], key)
            if value < 0:
                raise ValueError(f"{key} must be >= 0, got {step[key]!r}")
            return value
    for key in _S_KEYS:
        if key in step:
            value = _num(step[key], key)
            if value < 0:
                raise ValueError(f"{key} must be >= 0, got {step[key]!r}")
            return value * 1000.0
    return None


def _word(step):
    for key in ("status", "outcome", "result"):
        value = step.get(key)
        if isinstance(value, str):
            return value.strip().lower()
    return None


def is_wrong_click(step):
    """True when a click step missed its target (explicit signals only)."""
    if not isinstance(step, dict):
        raise ValueError(f"step must be a dict, got {step!r}")
    if any(step.get(key) is False for key in _HIT_KEYS):
        return True
    return _word(step) in _WRONG_WORDS


def _check_timeout(timeout_ms):
    timeout_ms = _num(timeout_ms, "timeout_ms")
    if timeout_ms <= 0:
        raise ValueError("timeout_ms must be > 0")
    return timeout_ms


def classify_step(step, timeout_ms=DEFAULT_TIMEOUT_MS):
    """Tag one step; returns dict with tag, flags, and latency_ms."""
    timeout_ms = _check_timeout(timeout_ms)
    latency = step_latency_ms(step)
    timed_out = (latency is not None and latency > timeout_ms) \
        or _word(step) in _TIMEOUT_WORDS or step.get("timed_out") is True
    wrong = is_wrong_click(step)
    if timed_out and wrong:
        tag = "timeout_wrong_click"
    elif timed_out:
        tag = "timeout"
    elif wrong:
        tag = "wrong_click"
    elif step.get("aborted") is True or _word(step) == "aborted":
        tag = "aborted"
    else:
        tag = "ok"
    return {"schema": SCHEMA, "tag": tag, "timed_out": timed_out,
            "wrong_click": wrong, "latency_ms": latency,
            "timeout_ms": timeout_ms}


def _episode_steps(episode):
    if isinstance(episode, dict):
        steps = episode.get("steps")
        if steps is None:
            raise ValueError("episode dict has no 'steps' list")
        return list(steps)
    return list(episode)


def tag_episode(episode, timeout_ms=DEFAULT_TIMEOUT_MS):
    """Tag an episode by its first non-ok step; include per-step tags."""
    timeout_ms = _check_timeout(timeout_ms)
    results = [classify_step(s, timeout_ms=timeout_ms)
               for s in _episode_steps(episode)]
    tag = next((r["tag"] for r in results if r["tag"] != "ok"), "ok")
    counts = {t: sum(1 for r in results if r["tag"] == t) for t in TAGS}
    return {"schema": SCHEMA, "tag": tag, "aborted": tag != "ok",
            "counts": counts, "steps": results}


def tag_episodes(episodes, timeout_ms=DEFAULT_TIMEOUT_MS):
    """Tag many episodes; return (results, report with tag counts)."""
    results = [tag_episode(e, timeout_ms=timeout_ms) for e in episodes]
    counts = {t: sum(1 for r in results if r["tag"] == t) for t in TAGS}
    return results, {"schema": SCHEMA, "checked": len(results),
                     "aborted": sum(1 for r in results if r["aborted"]),
                     "counts": counts, "entries": results}
