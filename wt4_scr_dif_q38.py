"""Screen diff change ratio (pure stdlib).

Measures the fraction of action steps where the screen hash stayed
identical (no visual change after the action). Steps carry
``hash_before``/``hash_after`` (aliases ``before_hash``/``after_hash``,
``prev_hash``/``next_hash``, ``screen_hash_before``/
``screen_hash_after``), or a trace may be a bare list of hashes whose
consecutive pairs are the transitions. Reports unchanged/changed
counts and ratios, per-action breakdown, and the longest unchanged
run. No CLI.

Public API: ``step_hashes``, ``unchanged_ratio``, ``evaluate_traces``.
Report schema ``l3-portfolio/wt4-scr-dif-q38/v1``.
"""
from collections import Counter

from wt4_act_dup_q13 import step_action

SCHEMA = "l3-portfolio/wt4-scr-dif-q38/v1"
_BEFORE_KEYS = ("hash_before", "before_hash", "prev_hash",
                "screen_hash_before", "hash_prev")
_AFTER_KEYS = ("hash_after", "after_hash", "next_hash",
               "screen_hash_after", "hash_next")


def _first(step, keys):
    for key in keys:
        if key in step and step[key] is not None:
            return step[key]
    return None


def step_hashes(step):
    """Return ``(before, after)`` hash pair for a step dict, or None."""
    if not isinstance(step, dict):
        return None
    before, after = _first(step, _BEFORE_KEYS), _first(step, _AFTER_KEYS)
    if before is None and after is None:
        return None
    return str(before) if before is not None else None, \
        str(after) if after is not None else None


def _transitions(steps):
    """Yield (action, before, after) for each measurable transition."""
    if steps and all(isinstance(s, str) for s in steps):
        for before, after in zip(steps, steps[1:]):
            yield "", before, after
        return
    for step in steps:
        pair = step_hashes(step)
        if pair is not None and pair[0] is not None and pair[1] is not None:
            yield step_action(step), pair[0], pair[1]


def unchanged_ratio(steps):
    """Fraction of steps whose screen hash stayed identical."""
    transitions = list(_transitions(steps))
    unchanged = sum(1 for _, before, after in transitions if before == after)
    by_action = {}
    for action, before, after in transitions:
        bucket = by_action.setdefault(action, {"steps": 0, "unchanged": 0})
        bucket["steps"] += 1
        bucket["unchanged"] += before == after
    longest = run = 0
    for _, before, after in transitions:
        run = run + 1 if before == after else 0
        longest = max(longest, run)
    total = len(transitions)
    return {"schema": SCHEMA, "steps": total,
            "unchanged": unchanged, "changed": total - unchanged,
            "unchanged_ratio": round(unchanged / total, 4) if total else 0.0,
            "changed_ratio": round((total - unchanged) / total, 4) if total else 0.0,
            "longest_unchanged_run": longest,
            "by_action": {action: {**bucket,
                                   "unchanged_ratio": round(
                                       bucket["unchanged"] / bucket["steps"], 4)}
                          for action, bucket in sorted(by_action.items())}}


def evaluate_traces(traces):
    """Evaluate each trace (step list or ``{id, steps}`` dict)."""
    entries = []
    for trace in traces:
        if isinstance(trace, dict) and "steps" in trace:
            entry = unchanged_ratio(trace["steps"])
            entry["id"] = trace.get("id")
        else:
            entry = unchanged_ratio(trace)
            entry["id"] = None
        entries.append(entry)
    total_steps = sum(e["steps"] for e in entries)
    return entries, {"schema": SCHEMA, "traces": len(entries),
                     "total_steps": total_steps,
                     "total_unchanged": sum(e["unchanged"] for e in entries),
                     "overall_unchanged_ratio": round(
                         sum(e["unchanged"] for e in entries) / total_steps, 4)
                     if total_steps else 0.0,
                     "entries": entries}
