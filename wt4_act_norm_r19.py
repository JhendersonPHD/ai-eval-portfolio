"""Action verb canonical (pure stdlib).

Normalize heterogeneous agent click/tap/press/type traces onto one
eval schema: ``{"action", "target", "text", "x", "y", "key",
"amount"}`` (absent fields omitted). Verb aliases fold onto
``click``/``type``/``key``/``scroll``/``wait``/``drag``/``select``;
unknown verbs pass through lowercased. Input steps are dicts with
``action``/``type``/``verb`` (string steps like ``"click:submit"``
also accepted). No CLI.

Public API: ``canonical_action``, ``normalize_step``,
``normalize_trace``.
Report schema ``l3-portfolio/wt4-act-norm-r19/v1``.
"""
import math

SCHEMA = "l3-portfolio/wt4-act-norm-r19/v1"

VERB_ALIASES = {
    "click": "click", "tap": "click", "click_on": "click",
    "click-on": "click", "press": "click", "left_click": "click",
    "type": "type", "input": "type", "enter_text": "type",
    "enter-text": "type", "type_text": "type", "type-text": "type",
    "key": "key", "press_key": "key", "press-key": "key",
    "key_press": "key", "hotkey": "key",
    "scroll": "scroll", "swipe": "scroll", "wheel": "scroll",
    "wait": "wait", "sleep": "wait", "pause": "wait",
    "drag": "drag", "drag_and_drop": "drag", "drag-and-drop": "drag",
    "select": "select", "choose": "select", "pick": "select",
    "hover": "hover", "move": "hover", "move_to": "hover",
    "navigate": "navigate", "goto": "navigate", "open": "navigate",
    "back": "navigate", "forward": "navigate", "refresh": "navigate",
}


def canonical_action(verb):
    """Canonical verb for a raw action name; unknown verbs lowercased."""
    if not isinstance(verb, str) or not verb.strip():
        raise ValueError(f"verb must be a non-empty string, got {verb!r}")
    return VERB_ALIASES.get(verb.strip().lower(), verb.strip().lower())


def _coord(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)) \
            or not math.isfinite(value):
        raise ValueError(f"{name} must be a finite number, got {value!r}")
    return float(value)


def _first(step, keys):
    for key in keys:
        if step.get(key) is not None:
            return step[key]
    return None


def normalize_step(step):
    """Normalize one heterogeneous step onto the canonical schema."""
    if isinstance(step, str):
        verb, _, detail = step.partition(":")
        step = {"action": verb, "target": detail or None}
    if not isinstance(step, dict):
        raise ValueError(f"step must be a dict or string, got {step!r}")
    verb = _first(step, ("action", "type", "verb"))
    if verb is None:
        raise ValueError(f"step needs action/type/verb: {step!r}")
    action = canonical_action(verb)
    # press with a key name is a key press, not a click
    if action == "click" and _first(step, ("key",)) is not None \
            and _first(step, ("target", "element", "selector", "name")) is None:
        action = "key"
    out = {"action": action}
    target = _first(step, ("target", "element", "selector", "name"))
    if isinstance(target, str) and target.strip():
        out["target"] = target.strip()
    text = _first(step, ("text", "value", "input", "content"))
    if isinstance(text, str) and text:
        out["text"] = text
    key = _first(step, ("key",))
    if isinstance(key, str) and key.strip():
        out["key"] = key.strip()
    for coord in ("x", "y"):
        if step.get(coord) is not None:
            out[coord] = _coord(step[coord], coord)
    amount = _first(step, ("amount", "delta", "distance", "ms", "duration"))
    if amount is not None:
        out["amount"] = _coord(amount, "amount")
    return out


def normalize_trace(trace):
    """Normalize a list of steps; returns a list of canonical dicts."""
    if isinstance(trace, (str, dict)):
        raise ValueError("trace must be a list of steps, not a single step")
    return [normalize_step(step) for step in trace]
