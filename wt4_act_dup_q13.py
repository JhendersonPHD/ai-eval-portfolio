"""Action sequence deduper (pure stdlib).

Collapses redundant consecutive ``wait``/``noop`` steps inside CUA eval
traces into a single representative (the first of the run). Wait
durations (``duration_ms``/``ms``/``duration_s``/``wait_ms``) across a
collapsed run are summed onto the representative as
``merged_duration_ms`` (input steps are never mutated). Non-redundant
steps pass through untouched, including consecutive identical real
actions. Steps are dicts (``action``/``type``/``name``/``kind``),
strings, or tuples whose first element is the action name. No CLI.

Public API: ``step_action``, ``is_redundant``, ``dedupe_trace``,
``dedupe_traces``.
Report schema ``l3-portfolio/wt4-act-dup-q13/v1``.
"""
SCHEMA = "l3-portfolio/wt4-act-dup-q13/v1"
DEFAULT_REDUNDANT = frozenset({"wait", "wait_for", "wait-for", "sleep",
                               "noop", "no_op", "no-op", "idle", "pause"})
_ACTION_KEYS = ("action", "type", "name", "kind")
_MS_KEYS = ("duration_ms", "ms", "wait_ms", "latency_ms")
_S_KEYS = ("duration_s", "wait_s", "seconds")


def _normalize_action(action):
    return str(action).strip().casefold().replace(" ", "_") if action else ""


def step_action(step):
    """Action name (casefolded) for a dict, string, or tuple step."""
    if isinstance(step, dict):
        for key in _ACTION_KEYS:
            if isinstance(step.get(key), str) and step[key].strip():
                return _normalize_action(step[key])
        return ""
    if isinstance(step, str):
        return _normalize_action(step)
    if isinstance(step, (list, tuple)) and step and isinstance(step[0], str):
        return _normalize_action(step[0])
    return ""


def _redundant_set(redundant_actions):
    if redundant_actions is None:
        return DEFAULT_REDUNDANT
    return frozenset(_normalize_action(a) for a in redundant_actions)


def is_redundant(step, redundant_actions=None):
    """True when the step's action is a wait/noop-style redundant action."""
    return step_action(step) in _redundant_set(redundant_actions)


def _duration_ms(step):
    if not isinstance(step, dict):
        return 0.0
    for key in _MS_KEYS:
        value = step.get(key)
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            return float(value)
    for key in _S_KEYS:
        value = step.get(key)
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            return float(value) * 1000.0
    return 0.0


def dedupe_trace(steps, redundant_actions=None):
    """Collapse consecutive redundant runs; return (deduped, report)."""
    redundant = _redundant_set(redundant_actions)
    deduped, runs = [], []
    index = 0
    while index < len(steps):
        if step_action(steps[index]) not in redundant:
            deduped.append(steps[index])
            index += 1
            continue
        run = []
        while index < len(steps) and step_action(steps[index]) in redundant:
            run.append(steps[index])
            index += 1
        kept = run[0]
        if len(run) > 1:
            if isinstance(kept, dict):
                kept = dict(kept)
                kept["merged_count"] = len(run)
                kept["merged_duration_ms"] = round(
                    sum(_duration_ms(s) for s in run), 4)
            runs.append({"action": step_action(run[0]), "count": len(run),
                         "merged_duration_ms": round(
                             sum(_duration_ms(s) for s in run), 4)})
        deduped.append(kept)
    report = {"schema": SCHEMA, "original_steps": len(steps),
              "deduped_steps": len(deduped),
              "removed": len(steps) - len(deduped),
              "runs_collapsed": len(runs), "runs": runs}
    return deduped, report


def dedupe_traces(traces, redundant_actions=None):
    """Dedupe each trace (step list or ``{id, steps}`` dict)."""
    entries = []
    for trace in traces:
        if isinstance(trace, dict) and "steps" in trace:
            _, report = dedupe_trace(trace["steps"], redundant_actions)
            report["id"] = trace.get("id")
        else:
            _, report = dedupe_trace(trace, redundant_actions)
            report["id"] = None
        entries.append(report)
    return entries, {"schema": SCHEMA, "traces": len(entries),
                     "original_steps": sum(e["original_steps"] for e in entries),
                     "deduped_steps": sum(e["deduped_steps"] for e in entries),
                     "removed": sum(e["removed"] for e in entries),
                     "runs_collapsed": sum(e["runs_collapsed"] for e in entries),
                     "entries": entries}
