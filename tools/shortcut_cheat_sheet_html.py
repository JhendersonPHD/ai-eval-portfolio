#!/usr/bin/env python3
"""Wave 98 (2026-12-21) — keyboard-shortcut cheat-sheet HTML CLI (JSON->HTML).

Standalone, stdlib-only, offline, deterministic: reads a synthetic web-app
shortcut map (ACTION -> key CHORD / SEQUENCE) and renders an accessible,
printable dark-theme HTML reference panel with one ``<table>`` per group, each
key in its own ``<kbd>``, a spoken form on every chord, and a results.json
envelope. Zero external references in the output.

Divergence from the wave-97 sibling ``tools/control_evidence_matrix_html.py``:
that tool renders a control x artifact STATUS matrix and resolves a repeated
(control, artifact) pair by FIRST-WINS, because a repeated census record is
redundant data. This tool resolves a repeated (scope, chord) pair as a
CONFLICT violation and marks BOTH rows, because a chord bound to two actions
is not redundant data — it is an ambiguous binding, and a reference panel that
silently picked one would misstate what the app does.

Accepted input schema (``l3-portfolio/shortcut-cheat-sheet/v1``)::

    {
      "title": "...",                 # optional
      "app":   "VexPivot",            # optional
      "groups": ["Global"],           # optional explicit GROUP order
      "shortcuts": [
        {"action": "Open command palette",
         "keys": "Control+K",                    # string form
         "group": "Global", "scope": "global",
         "remedy": "remap", "note": "..."},
        {"action": "Go to agenda",
         "keys": [["G"], ["A"]]}                 # list form: steps of tokens
      ]
    }

``keys`` accepts two spellings. The STRING form splits on ``" then "`` into
steps and on ``"+"`` into tokens — readable for the common case. The LIST form
(``[[token, ...], ...]``) exists so a literal ``+`` KEY is expressible without
inventing a non-spec token for it; that is the whole reason both exist.

Laws (all pinned by tools/test_shortcut_cheat_sheet_html.py):

  - KEY-VOCAB law: every token must be a canonical ``KeyboardEvent.key`` value
    from the W3C UI Events KeyboardEvent key Values REC (2025-04-22) or a
    single printable character. The tool NEVER guesses a synonym: ``Cmd`` is
    not ``Meta``, ``Esc`` is not ``Escape``, ``Del`` is not ``Delete``,
    ``Left`` is not ``ArrowLeft``, ``Ctrl`` is not ``Control``, ``Spacebar``
    is not ``" "``. A cheat sheet that prints a name the app does not bind is
    a lie about the binding, so an unknown token is a ``bad_key`` violation
    whose detail names the canonical spelling.
  - MODIFIER-ORDER law: within a step, tokens in
    (Control, Alt, Shift, Meta) are sorted into that fixed order and other
    tokens keep their declared order after them, so one binding never prints
    two ways (``Shift+Control+K`` renders as ``Control+Shift+K``).
  - CONFLICT law (disclosed divergence from wave-97's duplicate-first-wins):
    two shortcuts with the same (scope, canonical chord) are a ``conflict``
    violation. BOTH rows carry a visible "conflicts with" marker in text; the
    tool does not pick a winner.
  - CHARACTER-KEY law (WCAG 2.1.4, Level A; ACT rule ffbc54): a shortcut in
    which EVERY step is a single bare printable character with no modifier is
    a character-key shortcut, and must declare ``remedy`` as one of
    ``off`` / ``remap`` / ``focus`` — the three mechanisms the success
    criterion accepts. Missing or unrecognised remedy is a
    ``character_key_unmitigated`` violation. The panel PRINTS the remedy in
    text; it cannot itself provide the mechanism, so it never implies one.
  - SCOPE law: conflicts are computed per (scope, chord). A non-global scope
    shadows rather than conflicts with the same chord bound globally, so
    ``("editor", Control+S)`` and ``("global", Control+S)`` is not a conflict.
  - Violations (deterministically sorted by (kind, action, chord)):
      bad_json                      — root is not an object
      bad_record                    — record is not an object or lacks
                                      action/keys
      bad_keys                      — keys is neither a non-empty string nor
                                      a non-empty list of non-empty token
                                      lists
      bad_key                       — token is not a canonical key value nor a
                                      single printable character
      bad_axis                      — groups is not a list of non-empty
                                      strings
      bad_scope                     — scope is not a non-empty string
      bad_remedy                    — remedy not in off/remap/focus
      conflict                      — same (scope, chord) bound twice
      character_key_unmitigated     — bare-character shortcut with no remedy
      empty_input                   — zero valid shortcuts after parsing
  - Accessibility: one ``<table>`` per group with ``<caption>``, ``th
    scope="col"`` / ``th scope="row"``, each chord wrapped in an outer
    ``<kbd>`` with one nested ``<kbd>`` per key (MDN's "keystrokes within an
    input" pattern) and an ``aria-label`` spoken form ("Control plus K", "G
    then A") so the join character is never read as punctuation noise.
  - PRINT law: an ``@media print`` block inverts the dark theme to ink-safe
    black-on-white with bordered keys and no page-break inside a row. A
    reference panel that prints as white-on-black is not printable.
  - Zero-external law: NO http:// or https:// reference anywhere in output
    (inline ``<style>`` only; no script/link/img/src).
  - rc law (house): 0 = rendered clean, 2 = violations, 1 = IO/CLI error.
  - Determinism: no clock, no hostname, no RNG -> byte-identical re-renders.
  - Leak law: envelope ``input`` spelled repo-root-relative via
    relocatable(); committed artefacts pinned free of the private home root.

Search grounding (2026-12-21): MDN ``<kbd>`` reference (fetched) supplies the
outer-plus-nested ``<kbd>`` pattern for a multi-key input and confirms ``<kbd>``
has no implicit ARIA role; MDN "Key values for keyboard events" (fetched,
mirroring W3C REC uievents-key 2025-04-22) supplies the canonical token
vocabulary and the legacy spellings this tool refuses to guess; W3C WAI
"Understanding SC 2.1.4 Character Key Shortcuts" (fetched) supplies the
off/remap/focus triad and states that a SEQUENCE of character keys is still a
character-key shortcut. No law was invented beyond those three sources plus
the house laws.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/shortcut-cheat-sheet/v1"
HTML_NAME = "cheat-sheet.html"
JSON_NAME = "results.json"
DEFAULT_TITLE = "Keyboard shortcut reference"
DEFAULT_INPUT = Path(__file__).resolve().parent / \
    "shortcut_cheat_sheet_example.json"
DEFAULT_OUT = Path(__file__).resolve().parent.parent / \
    "runs" / "shortcut-cheat-sheet"

# Canonical KeyboardEvent.key values (W3C REC uievents-key 2025-04-22).
KEYS = (
    # modifiers
    "Alt", "AltGraph", "CapsLock", "Control", "Fn", "FnLock", "Hyper",
    "Meta", "NumLock", "ScrollLock", "Shift", "Super", "Symbol", "SymbolLock",
    # whitespace
    "Enter", "Tab", " ",
    # navigation
    "ArrowDown", "ArrowLeft", "ArrowRight", "ArrowUp", "End", "Home",
    "PageDown", "PageUp",
    # editing
    "Backspace", "Clear", "Copy", "CrSel", "Cut", "Delete", "EraseEof",
    "ExSel", "Insert", "Paste", "Redo", "Undo",
    # UI
    "Accept", "Again", "Attn", "Cancel", "ContextMenu", "Escape", "Execute",
    "Find", "Finish", "Help", "Pause", "Play", "Props", "Select", "ZoomIn",
    "ZoomOut",
    # function keys
    "F1", "F2", "F3", "F4", "F5", "F6", "F7", "F8", "F9", "F10", "F11", "F12",
)
KEY_SET = frozenset(KEYS)
MODIFIER_ORDER = ("Control", "Alt", "Shift", "Meta")
MODIFIER_RANK = {k: i for i, k in enumerate(MODIFIER_ORDER)}
REMEDIES = ("off", "remap", "focus")
REMEDY_TEXT = {
    "off": "can be turned off",
    "remap": "can be remapped to include a non-character key",
    "focus": "only active while its control has focus",
}

BG = "#0d1b2a"
PANEL = "#161b22"
FG = "#e6e7e3"
MUTED = "#9aa4b2"
BORDER = "#30363d"
KEYBG = "#21262d"
WARN = "#d29922"


def esc(s: object) -> str:
    return (str(s).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def relocatable(path: Path) -> Optional[str]:
    """Repo-root-relative spelling of *path* (leak law), else None."""
    try:
        return str(path.resolve().relative_to(DEFAULT_OUT.parent.parent))
    except (ValueError, OSError):
        return None


def _is_str(x: object) -> bool:
    return isinstance(x, str) and x != ""


def is_printable_char(tok: str) -> bool:
    """Single printable character that is not a canonical named key."""
    return (len(tok) == 1 and tok.isprintable()
            and tok not in KEY_SET and tok != " ")


def key_display(tok: str) -> str:
    return "Space" if tok == " " else tok


# -------------------------------------------------------------------- parse


def parse_steps(raw: object) -> Tuple[Optional[List[List[str]]], Optional[str]]:
    """Normalise the two accepted ``keys`` spellings into steps of tokens."""
    if _is_str(raw):
        steps = [[t for t in part.split("+")] for part in raw.split(" then ")]
    elif isinstance(raw, list) and raw and all(
            isinstance(st, list) and st and all(_is_str(t) for t in st)
            for st in raw):
        steps = [[str(t) for t in st] for st in raw]
    else:
        return None, "keys must be a non-empty string or a non-empty list " \
                     "of non-empty token lists"
    if any(tok == "" for st in steps for tok in st):
        return None, "empty token (a literal + key needs the list form)"
    return steps, None


def canonical_step(tokens: List[str]) -> List[str]:
    """MODIFIER-ORDER law: fixed modifier order, others keep declared order."""
    mods = sorted((t for t in tokens if t in MODIFIER_RANK),
                  key=lambda t: MODIFIER_RANK[t])
    rest = [t for t in tokens if t not in MODIFIER_RANK]
    return mods + rest


def chord_text(steps: List[List[str]]) -> str:
    return " then ".join("+".join(key_display(t) for t in st) for st in steps)


def spoken_text(steps: List[List[str]]) -> str:
    return " then ".join(" plus ".join(key_display(t) for t in st)
                         for st in steps)


def is_character_key(steps: List[List[str]]) -> bool:
    """Every step is one bare printable character (WCAG 2.1.4 + sequence note)."""
    return all(len(st) == 1 and is_printable_char(st[0]) for st in steps)


def parse_input(payload: object) -> Tuple[List[dict], List[str], List[dict]]:
    """(valid_records, groups_axis, violations)."""
    viol: List[dict] = []
    if not isinstance(payload, dict):
        return [], [], [{"kind": "bad_json", "action": "", "chord": "",
                         "detail": "root is not an object"}]
    raw = payload.get("shortcuts")
    if not isinstance(raw, list):
        raw = []
        viol.append({"kind": "bad_record", "action": "", "chord": "",
                     "detail": "shortcuts is not a list"})
    grp_axis = payload.get("groups")
    if grp_axis is not None and (not isinstance(grp_axis, list)
                                 or not all(_is_str(x) for x in grp_axis)):
        viol.append({"kind": "bad_axis", "action": "", "chord": "",
                     "detail": "groups must be a list of non-empty strings"})
        grp_axis = []
    valid: List[dict] = []
    identity: set = set()
    for rec in raw:
        if not isinstance(rec, dict) or not _is_str(rec.get("action")) \
                or "keys" not in rec:
            viol.append({"kind": "bad_record",
                         "action": rec.get("action", "")
                         if isinstance(rec, dict)
                         and _is_str(rec.get("action")) else "",
                         "chord": "",
                         "detail": "record lacks action/keys"})
            continue
        action = rec["action"]
        steps, err = parse_steps(rec["keys"])
        if steps is None:
            viol.append({"kind": "bad_keys", "action": action, "chord": "",
                         "detail": err or "bad keys"})
            continue
        bad = [t for st in steps for t in st
               if t not in KEY_SET and not is_printable_char(t)]
        if bad:
            viol.append({"kind": "bad_key", "action": action,
                         "chord": chord_text(steps),
                         "detail": f"not a canonical KeyboardEvent.key value "
                                   f"or single printable character: "
                                   f"{sorted(set(bad))}"})
            continue
        scope = rec.get("scope", "global")
        if not _is_str(scope):
            viol.append({"kind": "bad_scope", "action": action,
                         "chord": chord_text(steps),
                         "detail": "scope must be a non-empty string"})
            continue
        remedy = rec.get("remedy")
        if remedy is not None and remedy not in REMEDIES:
            viol.append({"kind": "bad_remedy", "action": action,
                         "chord": chord_text(steps),
                         "detail": f"remedy must be one of {list(REMEDIES)}"})
            continue
        steps = [canonical_step(st) for st in steps]
        chord = chord_text(steps)
        key = (action, scope, chord)
        if key in identity:
            # An identical repeated record is redundant DATA, not an ambiguous
            # binding — the CONFLICT law is about two DIFFERENT actions on one
            # chord. Collapse silently so a double-pasted record is not
            # reported as a conflict the app does not have.
            continue
        identity.add(key)
        valid.append({
            "action": action,
            "group": rec.get("group") if _is_str(rec.get("group"))
            else "Ungrouped",
            "scope": scope,
            "steps": steps,
            "chord": chord,
            "spoken": spoken_text(steps),
            "character_key": is_character_key(steps),
            "remedy": remedy,
            "note": rec.get("note") if _is_str(rec.get("note")) else "",
        })
    return valid, grp_axis or [], viol


def order_groups(valid: List[dict], axis: List[str]) -> List[str]:
    seen = [g for g in axis if any(r["group"] == g for r in valid)]
    for r in valid:
        if r["group"] not in seen:
            seen.append(r["group"])
    return seen


# ------------------------------------------------------------------ report


def build_report(doc: object, title: Optional[str] = None,
                 source_path: Optional[Path] = None
                 ) -> Tuple[str, Dict[str, Any], int]:
    heading = title or (doc.get("title") if isinstance(doc, dict)
                        and _is_str(doc.get("title")) else DEFAULT_TITLE)
    app = (doc.get("app") if isinstance(doc, dict)
           and _is_str(doc.get("app")) else "")
    inp = relocatable(source_path) if source_path is not None else None
    valid, grp_axis, viol = parse_input(doc)

    def envelope(rows: List[dict], groups: List[str],
                 violations: List[dict]) -> Dict[str, Any]:
        conflicts = [v for v in violations if v["kind"] == "conflict"]
        ck = [r for r in rows if r["character_key"]]
        return {
            "schema": SCHEMA, "title": heading, "app": app, "input": inp,
            "n_groups": len(groups), "n_shortcuts": len(rows),
            "n_chords": len({(r["scope"], r["chord"]) for r in rows}),
            "n_keys": len({t for r in rows for st in r["steps"] for t in st}),
            "groups": groups, "rows": rows,
            "group_counts": {g: sum(1 for r in rows if r["group"] == g)
                             for g in groups},
            "character_key_shortcuts": [r["action"] for r in ck],
            "character_key_count": len(ck),
            "conflict_count": len(conflicts),
            "modifiers": list(MODIFIER_ORDER), "remedies": list(REMEDIES),
            "violations": violations,
        }

    if not valid:
        viol = sorted(viol + [{"kind": "empty_input", "action": "",
                               "chord": "",
                               "detail": "no valid shortcuts"}],
                      key=lambda v: (v["kind"], v["action"], v["chord"]))
        env = envelope([], [], viol)
        return render_html(env), env, 2

    groups = order_groups(valid, grp_axis)
    index: Dict[Tuple[str, str], List[str]] = {}
    for r in valid:
        index.setdefault((r["scope"], r["chord"]), []).append(r["action"])
    for r in valid:
        others = [a for a in index[(r["scope"], r["chord"])]
                  if a != r["action"]]
        r["conflicts_with"] = sorted(others)
        if others:
            viol.append({"kind": "conflict", "action": r["action"],
                         "chord": r["chord"],
                         "detail": f"scope {r['scope']}: also bound to "
                                   f"{sorted(others)}"})
        if r["character_key"] and r["remedy"] is None:
            viol.append({"kind": "character_key_unmitigated",
                         "action": r["action"], "chord": r["chord"],
                         "detail": "character-key shortcut declares no "
                                   "remedy (off / remap / focus)"})
    viol = sorted(viol, key=lambda v: (v["kind"], v["action"], v["chord"]))
    rows = sorted(valid, key=lambda r: (groups.index(r["group"]),
                                        r["action"], r["chord"]))
    env = envelope(rows, groups, viol)
    return render_html(env), env, 2 if viol else 0


# ------------------------------------------------------------------- render


STYLE = """
body{background:%(bg)s;color:%(fg)s;font-family:ui-monospace,SFMono-Regular,
Menlo,Consolas,monospace;margin:0;padding:24px}
h1{font-size:20px;margin:0 0 4px}
h2{font-size:15px;margin:24px 0 6px;color:%(fg)s}
p.meta{color:%(muted)s;font-size:13px;margin:0 0 16px}
table{border-collapse:collapse;background:%(panel)s;width:100%%;
margin-bottom:8px}
caption{caption-side:top;text-align:left;color:%(muted)s;font-size:13px;
padding:0 0 6px}
th,td{padding:6px 10px;font-size:14px;text-align:left;vertical-align:top;
border-bottom:1px solid %(border)s}
th{color:%(fg)s;font-weight:600}
td.keys{white-space:nowrap}
td.scope,td.note{color:%(muted)s;font-size:13px}
kbd{font-family:inherit;font-size:13px}
kbd>kbd{background:%(keybg)s;border:1px solid %(border)s;border-radius:3px;
padding:1px 5px;color:%(fg)s}
span.join{color:%(muted)s;padding:0 3px}
span.warn{color:%(warn)s}
p.summary{font-size:14px;margin:16px 0 8px}
footer{color:%(muted)s;font-size:12px;margin-top:16px}
@media print{
body{background:#fff;color:#000}
h1,h2,th{color:#000}
table{background:#fff}
caption,p.meta,td.scope,td.note,span.join,footer{color:#000}
kbd>kbd{background:#fff;border:1px solid #000;color:#000}
span.warn{color:#000}
tr{break-inside:avoid}
}
""" % {"bg": BG, "fg": FG, "panel": PANEL, "muted": MUTED,
       "border": BORDER, "keybg": KEYBG, "warn": WARN}


def _chord_html(steps: List[List[str]], spoken: str) -> str:
    inner = []
    for i, st in enumerate(steps):
        if i:
            inner.append('<span class="join">then</span>')
        for j, tok in enumerate(st):
            if j:
                inner.append('<span class="join">+</span>')
            inner.append(f"<kbd>{esc(key_display(tok))}</kbd>")
    return (f'<kbd aria-label="{esc(spoken)}">' + "".join(inner) + "</kbd>")


def render_html(env: Dict[str, Any]) -> str:
    rows: List[dict] = env["rows"]
    out: List[str] = []
    out.append("<!DOCTYPE html>")
    out.append('<html lang="en"><head><meta charset="utf-8">')
    out.append('<meta name="viewport" content="width=device-width, '
               'initial-scale=1">')
    out.append(f"<title>{esc(env['title'])}</title>")
    out.append(f"<style>{STYLE}</style>")
    out.append("</head><body>")
    out.append(f"<h1>{esc(env['title'])}</h1>")
    out.append(f'<p class="meta">schema {esc(env["schema"])}'
               + (f' · app {esc(env["app"])}' if env["app"] else "")
               + (f' · input {esc(env["input"])}' if env["input"] else "")
               + f' · {env["n_shortcuts"]} shortcuts in '
               f'{env["n_groups"]} groups · {env["n_chords"]} chords · '
               f'{env["n_keys"]} distinct keys</p>')
    for g in env["groups"]:
        out.append(f'<h2 id="g-{esc(g)}">{esc(g)}</h2>')
        out.append(f'<table aria-label="{esc(g)} shortcuts">')
        out.append(f'<caption>{esc(g)}: '
                   f'{env["group_counts"][g]} shortcut(s). Keys read left to '
                   f'right; "then" separates sequential steps, "+" joins keys '
                   f'pressed together.</caption>')
        out.append('<thead><tr><th scope="col">action</th>'
                   '<th scope="col">keys</th>'
                   '<th scope="col">scope</th>'
                   '<th scope="col">notes</th></tr></thead><tbody>')
        for r in rows:
            if r["group"] != g:
                continue
            notes = [esc(r["note"])] if r["note"] else []
            if r["character_key"]:
                tail = (REMEDY_TEXT[r["remedy"]] if r["remedy"]
                        else "no turn-off / remap / focus mechanism declared")
                notes.append('<span class="warn">character-key shortcut — '
                             + esc(tail) + "</span>")
            if r["conflicts_with"]:
                notes.append('<span class="warn">conflicts with '
                             + esc(", ".join(r["conflicts_with"]))
                             + ' in scope ' + esc(r["scope"]) + '</span>')
            out.append(f'<tr><th scope="row">{esc(r["action"])}</th>')
            out.append(f'<td class="keys">'
                       f'{_chord_html(r["steps"], r["spoken"])}</td>')
            out.append(f'<td class="scope">{esc(r["scope"])}</td>')
            out.append(f'<td class="note">{"; ".join(notes)}</td>')
            out.append("</tr>")
        out.append("</tbody></table>")
    out.append(f'<p class="summary" role="status">'
               f'{env["n_shortcuts"]} shortcuts, {env["n_chords"]} distinct '
               f'(scope, chord) bindings, {env["character_key_count"]} '
               f'character-key shortcut(s), {env["conflict_count"]} '
               f'conflict(s)'
               + (f', {len(env["violations"])} violation(s).'
                  if env["violations"] else ".") + "</p>")
    out.append("<footer>Synthetic data. Every chord carries a spoken form as "
               "aria-label; a "+"-joined chord is one simultaneous press and "
               "a \"then\" is a sequence. Print stylesheet inverts the theme "
               "to ink-safe black on white.</footer>")
    out.append("</body></html>")
    return "\n".join(out) + "\n"


# --------------------------------------------------------------------- main


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="shortcut_cheat_sheet_html",
        description="Keyboard-shortcut cheat-sheet HTML panel. rc 0 clean / "
                    "1 unreadable / 2 violations.")
    ap.add_argument("input", nargs="?", type=Path, default=DEFAULT_INPUT,
                    help=f"shortcut JSON (default {DEFAULT_INPUT.name})")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT,
                    help="output directory")
    ap.add_argument("--title", default=None, help="heading override")
    ap.add_argument("--json", action="store_true",
                    help="print the results envelope to stdout")
    args = ap.parse_args(argv)
    try:
        doc = json.loads(args.input.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    text, env, rc = build_report(doc, args.title, source_path=args.input)
    rendered = {
        HTML_NAME: text,
        JSON_NAME: json.dumps(env, indent=1, sort_keys=True) + "\n",
    }
    if args.json:
        print(rendered[JSON_NAME], end="")
    args.out.mkdir(parents=True, exist_ok=True)
    for name, body in rendered.items():
        (args.out / name).write_text(body, encoding="utf-8")
    print(f"wrote {len(rendered)} artefacts to {args.out}: "
          + ", ".join(sorted(rendered)), file=sys.stderr)
    return rc


if __name__ == "__main__":
    sys.exit(main())
