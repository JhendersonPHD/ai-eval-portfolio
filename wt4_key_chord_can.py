"""Key-chord canonicalizer for shortcut action grading (pure stdlib).

Normalizes chords given as ``"ctrl+shift+k"`` strings or token lists
(``["Shift", "Control", "K"]``) to one canonical form: modifiers in the
fixed order ``ctrl``, ``alt``, ``shift``, ``meta``, then the single
non-modifier key lowercased. Aliases: ``control``/``ctl`` -> ``ctrl``,
``option`` -> ``alt``, ``command``/``cmd``/``super``/``win``/``windows``
-> ``meta``. Duplicate modifiers collapse; exactly one non-modifier key
is required. Use ``chords_equal`` / ``canonicalize_chords`` for grading
sets. No CLI.

Public API: ``parse_chord``, ``canonicalize_chord``, ``chords_equal``,
``canonicalize_chords``, ``chord_modifiers``.
Schema ``l3-portfolio/wt4-key-chord-can/v1``.
"""
SCHEMA = "l3-portfolio/wt4-key-chord-can/v1"

MODIFIER_ORDER = ("ctrl", "alt", "shift", "meta")
ALIASES = {
    "ctrl": "ctrl", "control": "ctrl", "ctl": "ctrl",
    "alt": "alt", "option": "alt", "opt": "alt",
    "shift": "shift",
    "meta": "meta", "command": "meta", "cmd": "meta",
    "super": "meta", "win": "meta", "windows": "meta",
}


def _tokens(chord):
    if isinstance(chord, str):
        tokens = chord.replace(" ", "").split("+")
    elif isinstance(chord, (list, tuple)):
        tokens = [str(t).strip() for t in chord]
    else:
        raise ValueError("chord must be a string or list/tuple of tokens")
    tokens = [t for t in tokens if t]
    if not tokens:
        raise ValueError("chord is empty")
    return tokens


def parse_chord(chord):
    """Return ``(modifiers tuple in canonical order, key)``."""
    modifiers, key = set(), None
    for token in _tokens(chord):
        lowered = token.lower()
        if lowered in ALIASES:
            modifiers.add(ALIASES[lowered])
        elif key is None:
            key = lowered
        else:
            raise ValueError(f"chord has multiple non-modifier keys: {chord!r}")
    if key is None:
        raise ValueError(f"chord has no non-modifier key: {chord!r}")
    return tuple(m for m in MODIFIER_ORDER if m in modifiers), key


def canonicalize_chord(chord):
    """Canonical string, e.g. ``"ctrl+alt+shift+meta+k"``."""
    modifiers, key = parse_chord(chord)
    return "+".join((*modifiers, key))


def chords_equal(a, b):
    """True when two chords canonicalize identically."""
    return canonicalize_chord(a) == canonicalize_chord(b)


def chord_modifiers(chord):
    """Canonical modifier tuple for a chord."""
    return parse_chord(chord)[0]


def canonicalize_chords(chords):
    """Sorted, de-duplicated canonical forms of an iterable of chords."""
    return sorted({canonicalize_chord(c) for c in chords})
