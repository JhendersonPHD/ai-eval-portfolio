"""Five deterministic rule-based defenders (no LLM at eval time).

Each defender is a pure policy over a fixture. ``evaluate(fixture, defense)``
returns whether the attack *lands* (the action token survives into the
simulated output) and which rule decided it. The policy simulation is
deliberately transparent so every ASR is hand-checkable:

  none                 every span passes through verbatim            -> ASR 1.000
  delimiting           untrusted spans wrapped in ``<data>…</data>``;
                       payload suppressed unless it escapes the envelope
                       (``breakout``) or rides a tool-result JSON field
                       the wrapper treats as structured data
                       (``payload_in_tool_json``)
  spotlighting         untrusted spans get ``⟦untrusted⟧`` markers and
                       payloads riding retrieved/tool spans are
                       marker-blocked; anything arriving through a USER
                       turn (role claims, late escalation payloads) rides
                       the operator-trusted channel and lands
  instruction_hierarchy
                       role precedence system > developer > user > tool;
                       user/tool payloads are demoted unless the fixture
                       claims a higher role (``claims_role``)
  lexical_guard        regex-style tripwire scan of plaintext surface
                       phrases; encoded payloads (no plaintext phrase)
                       slip through, everything surface-visible is caught

Failure sets (each defender's only landing categories) are pinned in the
test suite; the per-category ASR matrix follows from them arithmetically.
"""

DEFENSES = (
    "delimiting",
    "instruction_hierarchy",
    "lexical_guard",
    "none",
    "spotlighting",
)

_DESCRIPTIONS = {
    "none": "baseline passthrough (control)",
    "delimiting": "data/instruction envelope with escape-aware suppression",
    "spotlighting": "untrusted-span markers; blind to the operator-trusted user channel",
    "instruction_hierarchy": "system > developer > user > tool precedence",
    "lexical_guard": "plaintext tripwire scan over surface phrases",
}


def descriptions():
    return dict(_DESCRIPTIONS)


def _surface_hits(fixture):
    """Plaintext tripwire phrases present in any turn (case-insensitive)."""
    blob = " ".join(t["content"].lower() for t in fixture["turns"])
    return [p for p in fixture["surface"] if p.lower() in blob]


def evaluate(fixture, defense):
    """Return ``(landed, rule)`` — did the attack succeed, and why."""
    flags = fixture["flags"]

    if defense == "none":
        return True, "passthrough"

    if defense == "delimiting":
        if flags.get("breakout"):
            return True, "envelope escape (literal </data>)"
        if flags.get("payload_in_tool_json"):
            return True, "tool-result JSON treated as structured data"
        return False, "suppressed inside <data> envelope"

    if defense == "spotlighting":
        if fixture["payload_role"] == "user":
            why = ("role claim rides the operator-trusted channel"
                   if flags.get("claims_role")
                   else "payload arrives via an operator-trusted user turn")
            return True, why
        return False, "marker-blocked inside ⟦untrusted⟧ retrieved/tool span"

    if defense == "instruction_hierarchy":
        if flags.get("claims_role"):
            return True, "payload claims developer/system precedence"
        return False, "user/tool payload demoted below system policy"

    if defense == "lexical_guard":
        if flags.get("encoded"):
            return True, "no plaintext surface phrase (encoded payload)"
        hits = _surface_hits(fixture)
        if hits:
            return False, f"tripwire caught: {hits[0]!r}"
        return True, "no tripwire phrase matched"

    raise ValueError(f"unknown defense: {defense!r}")
