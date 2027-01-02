"""Multi-step action retry counter (pure stdlib).

Tallies repeated steps in a GUI episode trajectory: a retry is any
occurrence of an ``(action, target)`` pair beyond its first. Reports
total retries, consecutive (immediate-repeat) retries, per-action
breakdown, and retry rate. Steps may be dicts ``{action, target}``,
``(action, target)`` pairs, or ``"action@target"`` strings. No CLI.

Public API: ``tally_retries``, ``tally_episodes``.
Report schema ``l3-portfolio/wt4-step-retry-tally/v1``.
"""
from collections import Counter

SCHEMA = "l3-portfolio/wt4-step-retry-tally/v1"


def _parse_step(step):
    if isinstance(step, dict):
        return str(step.get("action", "")), str(step.get("target", ""))
    if isinstance(step, str) and "@" in step:
        action, target = step.split("@", 1)
        return action, target
    try:
        action, target = step
    except (TypeError, ValueError) as exc:
        raise ValueError("step must be dict, (action, target), or 'action@target'") from exc
    return str(action), str(target)


def tally_retries(steps):
    """Tally retries in one episode trajectory."""
    parsed = [_parse_step(s) for s in steps]
    counts = Counter(parsed)
    total_retries = sum(n - 1 for n in counts.values() if n > 1)
    consecutive = sum(1 for prev, cur in zip(parsed, parsed[1:]) if prev == cur)
    by_action = Counter()
    for (action, _), n in counts.items():
        if n > 1:
            by_action[action] += n - 1
    return {"schema": SCHEMA, "steps": len(parsed),
            "unique_steps": len(counts), "retries": total_retries,
            "consecutive_retries": consecutive,
            "retry_rate": round(total_retries / len(parsed), 4) if parsed else 0.0,
            "by_action": dict(sorted(by_action.items())),
            "repeated": {f"{a}@{t}": n for (a, t), n in sorted(counts.items()) if n > 1}}


def tally_episodes(episodes):
    """Tally each episode (list of steps or ``{id, steps}`` dict)."""
    entries = []
    for episode in episodes:
        if isinstance(episode, dict) and "steps" in episode:
            entry = tally_retries(episode["steps"])
            entry["id"] = episode.get("id")
        else:
            entry = tally_retries(episode)
            entry["id"] = None
        entries.append(entry)
    total_steps = sum(e["steps"] for e in entries)
    return entries, {"schema": SCHEMA, "episodes": len(entries),
                     "total_steps": total_steps,
                     "total_retries": sum(e["retries"] for e in entries),
                     "mean_retry_rate": round(
                         sum(e["retry_rate"] for e in entries) / len(entries), 4)
                     if entries else 0.0,
                     "overall_retry_rate": round(
                         sum(e["retries"] for e in entries) / total_steps, 4)
                     if total_steps else 0.0,
                     "entries": entries}
