"""Action verb histogram (pure stdlib).

Tallies click/type/scroll/wait (and other) action frequencies across
benchmark trace JSONL rows. Each row may be a step dict/string, an
episode dict with ``steps``/``actions``, or a bare action string;
action names are canonicalized (``left_click`` -> ``click``,
``type_text`` -> ``type``, ``scroll_down`` -> ``scroll``,
``sleep``/``noop`` -> ``wait``, ``press`` -> ``key``). No CLI.

Public API: ``canonical_verb``, ``parse_jsonl``, ``histogram``,
``histogram_jsonl``.
Report schema ``l3-portfolio/wt4-act-hst-q38/v1``.
"""
import json
from collections import Counter

from wt4_act_dup_q13 import step_action

SCHEMA = "l3-portfolio/wt4-act-hst-q38/v1"
_ALIASES = {
    "click": "click", "left_click": "click", "double_click": "click",
    "right_click": "click", "middle_click": "click",
    "type": "type", "type_text": "type", "keyboard_type": "type",
    "enter_text": "type",
    "scroll": "scroll", "scroll_down": "scroll", "scroll_up": "scroll",
    "scroll_to": "scroll",
    "wait": "wait", "wait_for": "wait", "sleep": "wait", "noop": "wait",
    "no_op": "wait", "idle": "wait", "pause": "wait",
    "key": "key", "press": "key", "keypress": "key", "key_press": "key",
    "drag": "drag", "drag_and_drop": "drag",
}


def canonical_verb(step):
    """Canonical verb for a step, or None when no action is present."""
    action = step_action(step)
    if not action:
        return None
    return _ALIASES.get(action, action)


def parse_jsonl(text):
    """Parse JSONL text into rows; blank lines skipped, bad lines raise."""
    rows = []
    for lineno, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError as exc:
            raise ValueError(f"invalid JSON on line {lineno}: {exc}") from exc
    return rows


def _iter_steps(rows):
    for row in rows:
        if isinstance(row, dict) and ("steps" in row or "actions" in row):
            steps = row.get("steps", row.get("actions"))
            if isinstance(steps, (list, tuple)):
                yield from steps
                continue
        yield row


def histogram(rows):
    """Tally canonical verbs over rows (steps or episode dicts)."""
    counts = Counter()
    total = skipped = 0
    for step in _iter_steps(rows):
        verb = canonical_verb(step)
        if verb is None:
            skipped += 1
            continue
        counts[verb] += 1
        total += 1
    ordered = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    return {"schema": SCHEMA, "total": total, "skipped": skipped,
            "rows": len(rows),
            "counts": dict(ordered),
            "shares": {verb: round(n / total, 4) if total else 0.0
                       for verb, n in ordered},
            "dominant": ordered[0][0] if ordered else None}


def histogram_jsonl(text):
    """Parse JSONL text and tally canonical verbs."""
    return histogram(parse_jsonl(text))
