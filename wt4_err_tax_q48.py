"""Episode error taxonomizer (pure stdlib).

Buckets failed CUA trajectories into ``grounding_miss``, ``timeout``,
``nav_loop``, or ``parse_error`` (plus ``success`` / ``unknown``).
Signals come from step dicts: status/outcome/error words, explicit
``hit``/``correct`` flags, ``parse_ok``/``valid`` flags, latency
above ``timeout_ms`` (ms or ``*_s`` keys), and consecutive runs of
the same ``(action, target)`` pair (``>= min_loop_run`` = nav loop).
The earliest decisive step wins; ties break parse > timeout > loop >
grounding. Episodes are dicts ``{id?, success?, steps}`` or step
lists. No CLI.

Public API: ``classify_episode``, ``taxonomize_episodes``.
Report schema ``l3-portfolio/wt4-err-tax-q48/v1``.
"""
SCHEMA = "l3-portfolio/wt4-err-tax-q48/v1"
DEFAULT_TIMEOUT_MS = 30000.0
CATEGORIES = ("grounding_miss", "timeout", "nav_loop", "parse_error",
              "success", "unknown")
_WORDS = {
    "parse_error": {"parse_error", "parse", "json_error", "invalid_json",
                    "syntax_error", "decode_error", "bad_action", "malformed"},
    "timeout": {"timeout", "timed_out", "timed-out", "deadline"},
    "nav_loop": {"loop", "stuck", "cycle", "nav_loop"},
    "grounding_miss": {"grounding_miss", "miss", "missed", "wrong_click",
                       "wrong-click", "not_found", "no_target",
                       "target_not_found"},
}
_SUCCESS_WORDS = {"ok", "success", "completed", "complete", "passed", "pass"}
_MS_KEYS = ("latency_ms", "duration_ms", "elapsed_ms", "dt_ms")
_S_KEYS = ("latency_s", "duration_s", "elapsed_s", "dt_s")
_WORD_KEYS = ("status", "outcome", "result", "error", "error_type", "kind")
_HIT_KEYS = ("hit", "correct", "hit_target", "clicked_target")


def _num(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a number")
    return float(value)


def _latency_ms(step):
    for key in _MS_KEYS:
        if key in step and step[key] is not None:
            return _num(step[key], key)
    for key in _S_KEYS:
        if key in step and step[key] is not None:
            return _num(step[key], key) * 1000.0
    return None


def _word(step):
    for key in _WORD_KEYS:
        value = step.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip().casefold()
    return None


def _step_category(step, timeout_ms):
    """Category signal for one step dict, or None."""
    word = _word(step)
    if word in _SUCCESS_WORDS:
        return None
    for category in ("parse_error", "timeout", "nav_loop", "grounding_miss"):
        if word in _WORDS[category]:
            return category
    if step.get("parse_ok") is False or step.get("valid") is False:
        return "parse_error"
    latency = _latency_ms(step)
    if latency is not None and latency > timeout_ms:
        return "timeout"
    if any(step.get(k) is False for k in _HIT_KEYS):
        return "grounding_miss"
    return None


def _loop_start(steps, min_loop_run):
    """Index of first consecutive (action, target) run >= min_loop_run."""
    run_key, run_start, run_len = None, 0, 0
    for index, step in enumerate(steps):
        if not isinstance(step, dict):
            return None
        key = (str(step.get("action", step.get("type", ""))),
               str(step.get("target", "")))
        if key == run_key:
            run_len += 1
        else:
            run_key, run_start, run_len = key, index, 1
        if run_len >= min_loop_run:
            return run_start
    return None


def _episode_steps(episode):
    if isinstance(episode, dict):
        steps = episode.get("steps", episode.get("trajectory", []))
        if not isinstance(steps, (list, tuple)):
            raise ValueError("episode steps must be a list")
        return list(steps)
    if isinstance(episode, (list, tuple)):
        return list(episode)
    raise ValueError("episode must be a dict or step list")


def classify_episode(episode, timeout_ms=DEFAULT_TIMEOUT_MS, min_loop_run=3):
    """Bucket one episode; returns category, decisive step index, signals."""
    if _num(timeout_ms, "timeout_ms") < 0:
        raise ValueError("timeout_ms must be >= 0")
    if not isinstance(min_loop_run, int) or min_loop_run < 2:
        raise ValueError("min_loop_run must be an int >= 2")
    steps = _episode_steps(episode)
    episode_id = episode.get("id") if isinstance(episode, dict) else None
    if isinstance(episode, dict) and episode.get("success") is True:
        return {"schema": SCHEMA, "id": episode_id, "category": "success",
                "step_index": None, "steps": len(steps), "signals": []}
    signals = []
    for index, step in enumerate(steps):
        if isinstance(step, dict):
            category = _step_category(step, timeout_ms)
            if category:
                signals.append({"index": index, "category": category})
    loop_at = _loop_start(steps, min_loop_run)
    if loop_at is not None:
        signals.append({"index": loop_at, "category": "nav_loop"})
    if not signals:
        category = "unknown"
        step_index = None
    else:
        precedence = {"parse_error": 0, "timeout": 1, "nav_loop": 2,
                      "grounding_miss": 3}
        best = min(signals, key=lambda s: (s["index"], precedence[s["category"]]))
        category, step_index = best["category"], best["index"]
    return {"schema": SCHEMA, "id": episode_id, "category": category,
            "step_index": step_index, "steps": len(steps), "signals": signals}


def taxonomize_episodes(episodes, **kwargs):
    """Classify many episodes; return (entries, report)."""
    entries = [classify_episode(e, **kwargs) for e in episodes]
    counts = {c: sum(1 for e in entries if e["category"] == c) for c in CATEGORIES}
    failed = len(entries) - counts["success"]
    return entries, {"schema": SCHEMA, "episodes": len(entries),
                     "counts": counts,
                     "shares": {c: round(counts[c] / len(entries), 4) if entries else 0.0
                                for c in CATEGORIES},
                     "failed_shares": {c: round(counts[c] / failed, 4) if failed else 0.0
                                       for c in CATEGORIES if c != "success"},
                     "dominant": max((c for c in CATEGORIES if c != "success"),
                                     key=lambda c: counts[c], default=None)
                     if any(counts[c] for c in CATEGORIES if c != "success") else None,
                     "entries": entries}
