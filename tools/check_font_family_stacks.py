#!/usr/bin/env python3
"""check_font_family_stacks.py — CSS font-family stack auditor (CSS -> MD/JSON).

Scans local stylesheets for ``font-family`` declarations and judges each
stack against the CSS Fonts 4 family-list laws (stdlib only):

Findings (move the exit code)
  G1_missing_generic_fallback  the stack names no generic family keyword
                               (serif, sans-serif, monospace, cursive, fantasy,
                               system-ui, ui-serif, ui-sans-serif, ui-monospace,
                               ui-rounded, math, emoji, fangsong). If the user
                               has none of the named faces there is no UA
                               fallback: the font falls back to the browser
                               default, not to a metric-similar class.
  G2_unquoted_multiword_font   an entry is an unquoted multi-identifier name
                               (``Times New Roman``) or an unquoted atom that
                               is NOT a valid CSS identifier (leading digit,
                               ``.``, ``+``, …). Multi-ident unquoted parses as
                               a per-browser guess of the name sequence and the
                               spec (CSS Fonts 4 §6.1, "font family name
                               sequences") only guarantees it for well-formed
                               ident runs; MDN and Bynens both make quoting the
                               portable choice, and an invalid ident is dropped
                               outright (whole declaration becomes invalid).
  G3_excessive_family_count    more than ``--max-families`` (default 5)
                               entries: past ~4 named faces nobody has any of
                               the remaining faces either, and the extra bytes
                               ship on every stylesheet for nothing.
  G4_duplicate_family_name     the same family listed twice (ASCII
                               case-insensitive; ``Arial, arial`` duplicates,
                               a generic keyword is never a duplicate name).

Advisories (never move the exit code)
  A1_generic_not_last          a generic keyword is present but is not the
                               LAST entry: a generic always matches, so every
                               entry after it is dead code.
  A2_unanalyzable_var          the value contains ``var(`` — the resolved
                               stack is not statically knowable, so the G-laws
                               are not judged (fail-open, stated).

Measurement laws (stated because they are observable)
  * ``/* … */`` comments are blanked first (newlines preserved so line numbers
    stay true). Quoted strings are PRESERVED (family names live in them) and
    are never comma-split sources: a comma inside ``"Fira, Mono"`` does not
    split the stack.
  * Values end at the first top-level ``;`` ``}`` ``{`` or ``!`` (the
    ``!important`` marker); ``font-FAMILY`` matches case-insensitively.
  * A ``font-family`` descriptor INSIDE an ``@font-face`` block is a single
    NAME DEFINITION, not a stack: excluded from every law, counted in
    ``counts.font_face_descriptors``. ``@media``/``@supports`` nesting is
    respected (depth-1 blocks inside an at-rule still count as inside it).
  * Generic keywords count ONLY as unquoted single identifiers, ASCII
    case-insensitive: ``font-family: Arial, "sans-serif"`` is G1, because per
    CSS Fonts 4 a quoted string names a custom family, never a generic class.
  * CSS-wide keywords (``inherit``/``initial``/``unset``/``revert``/
    ``revert-layer``) as the whole value are skipped, counted in
    ``counts.css_wide_values``.
  * ``system-ui`` and the ``ui-*``/``math``/``emoji``/``fangsong`` keywords are
    generics (CSS Fonts 4); they satisfy G1 but the classic five
    (serif/sans-serif/monospace/cursive/fantasy) are reported separately in
    the ledger so a system-dependent tail is still visible.

Divergence check (why a new tool)
  tools/check_webfont_hints.py and tools/portfolio_font_swap_cli.py judge the
  @font-face ``font-display`` descriptor, never the family LIST.
  scripts/check_font_preload_parity.py joins face srcs to disk URLs, not
  stack composition. tools/check_css_custom_properties.py audits ``--token``
  usage. Nobody judges generic-fallback presence, quoting of multi-word
  names, stack length, or duplicates. Disjoint judgment, so a new tool.

Exit contract: 0 = clean, 2 = findings, 1 = usage/IO error (fail-closed).
Same 0/2/1 family as tools/check_css_custom_properties.py (W207).

Stdlib only: argparse, json, os, re, sys. No clock, no hostname, no network,
no randomness. Findings/advisories sorted by (law, file, line).

Usage:
  python3 tools/check_font_family_stacks.py site.css [more.css ...]
  python3 tools/check_font_family_stacks.py --root site/css --json
  python3 tools/check_font_family_stacks.py tools/font_family_stacks_example.css \
      --max-families 5 --out reports/font-stacks.md
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys

SCHEMA = "l3-portfolio/css-font-family-stack-audit/v1"
TOOL_NAME = "tools/check_font_family_stacks.py"

FINDING_LAWS = (
    "G1_missing_generic_fallback",
    "G2_unquoted_multiword_font",
    "G3_excessive_family_count",
    "G4_duplicate_family_name",
)
ADVISORY_LAWS = (
    "A1_generic_not_last",
    "A2_unanalyzable_var",
)

CORE_GENERIC = frozenset(
    ["serif", "sans-serif", "monospace", "cursive", "fantasy"])
EXT_GENERIC = frozenset(
    ["system-ui", "ui-serif", "ui-sans-serif", "ui-monospace", "ui-rounded",
     "math", "emoji", "fangsong"])
GENERIC = CORE_GENERIC | EXT_GENERIC
CSS_WIDE = frozenset(
    ["inherit", "initial", "unset", "revert", "revert-layer"])

_COMMENT_RE = re.compile(r"(/\*.*?(?:\*/|$))", re.S)
_DECL_RE = re.compile(r"font-family[ \t]*:", re.I)
_FACE_RE = re.compile(r"@font-face\b", re.I)
_ATOM_RE = re.compile(
    r'"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\'|[^\s]+')
# A well-formed CSS identifier: starts [-_a-z]/non-ASCII/escape, never a
# digit and never -<digit>; continues with [-_a-z0-9]/non-ASCII/escape.
_IDENT_RE = re.compile(
    r"^-?(?:[A-Za-z_]|[^\x00-\x7F]|\\.)"
    r"(?:[-A-Za-z0-9_]|[^\x00-\x7F]|\\.)*$", re.I)


def _line_of(text: str, idx: int) -> int:
    return text.count("\n", 0, idx) + 1


def strip_comments(text: str) -> str:
    """Blank /* */ comments, preserving length and newlines."""
    parts = _COMMENT_RE.split(text)
    out = []
    for k, part in enumerate(parts):
        if k % 2 == 0:
            out.append(part)
        else:
            out.append("".join("\n" if c == "\n" else " " for c in part))
    return "".join(out)


def font_face_ranges(text: str):
    """[(start, end_exclusive), …] for every @font-face block body.

    ``end`` is the index just past the block's matching close brace; an
    unterminated block runs to end-of-text.
    """
    ranges = []
    for m in _FACE_RE.finditer(text):
        i = text.find("{", m.end())
        if i < 0:
            continue
        depth = 0
        j = i
        n = len(text)
        while j < n:
            c = text[j]
            if c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0:
                    ranges.append((i, j + 1))
                    break
            j += 1
        else:
            ranges.append((i, n))
    return ranges


def _in_ranges(idx: int, ranges) -> bool:
    return any(lo <= idx < hi for lo, hi in ranges)


def _split_entries(value: str):
    """Split a declaration value on top-level commas.

    Returns [(atom_start_in_value, atom_end_in_value), …] spanning each entry
    (leading/trailing whitespace excluded). Commas inside quotes never split.
    """
    spans = []
    depth = 0          # (), [] nesting — var()/attr() guards
    quote = ""
    start = 0
    i = 0
    n = len(value)
    while i < n:
        c = value[i]
        if quote:
            if c == "\\":
                i += 2
                continue
            if c == quote:
                quote = ""
        elif c in "\"'":
            quote = c
        elif c in "([":
            depth += 1
        elif c in ")]":
            depth = max(0, depth - 1)
        elif c == "," and depth == 0:
            spans.append((start, i))
            start = i + 1
        i += 1
    spans.append((start, n))
    out = []
    for lo, hi in spans:
        while lo < hi and value[lo] in " \t\r\n":
            lo += 1
        while hi > lo and value[hi - 1] in " \t\r\n":
            hi -= 1
        if hi > lo:
            out.append((lo, hi))
    return out


def _parse_entry(text: str, lo: int, hi: int):
    """Classify one stack entry from text[lo:hi].

    Returns a dict: {text, kind, name, valid_ident}.
      kind: 'generic-core' | 'generic-ext' | 'name' | 'csswide'
      name: lowercased comparable identity (None for csswide)
      valid_ident: False when the entry is unquoted multi-ident or holds an
        atom that is not a well-formed CSS identifier (G2 evidence).
    """
    raw = text[lo:hi]
    atoms = [m.group(0) for m in _ATOM_RE.finditer(raw)]
    if len(atoms) == 1:
        a = atoms[0]
        if a[0] in "\"'":
            inner = a[1:-1]
            return {"text": raw, "kind": "name",
                    "name": inner.lower(), "valid_ident": True,
                    "quoted": True}
        low = a.lower()
        if low in CORE_GENERIC:
            return {"text": raw, "kind": "generic-core", "name": low,
                    "valid_ident": _IDENT_RE.match(a) is not None,
                    "quoted": False}
        if low in EXT_GENERIC:
            return {"text": raw, "kind": "generic-ext", "name": low,
                    "valid_ident": _IDENT_RE.match(a) is not None,
                    "quoted": False}
        if low in CSS_WIDE:
            return {"text": raw, "kind": "csswide", "name": None,
                    "valid_ident": True, "quoted": False}
        return {"text": raw, "kind": "name", "name": low,
                "valid_ident": _IDENT_RE.match(a) is not None,
                "quoted": False}
    # multiple atoms: unquoted name sequence iff NO atom is quoted and every
    # atom is ident-shaped; quoted + anything else is malformed anyway.
    if all(a[0] not in "\"'" and _IDENT_RE.match(a) for a in atoms):
        joined = " ".join(a.lower() for a in atoms)
        return {"text": raw, "kind": "name", "name": joined,
                "valid_ident": False, "quoted": False}
    return {"text": raw, "kind": "name",
            "name": re.sub(r"\s+", " ", raw.strip().lower()),
            "valid_ident": False, "quoted": False}


def _value_end(text: str, start: int) -> int:
    """Index just past the declaration value: first top-level ; } { or !."""
    i = start
    n = len(text)
    quote = ""
    while i < n:
        c = text[i]
        if quote:
            if c == "\\":
                i += 2
                continue
            if c == quote:
                quote = ""
        elif c in "\"'":
            quote = c
        elif c in ";}!{":
            return i
        i += 1
    return n


def scan(text: str):
    """Scan comment-blanked CSS. Returns (stacks, ff_desc_count, csswide).

    stacks = [(decl_idx, value_lo, value_hi, entries), …] for every JUDGED
    font-family declaration (not @font-face, not css-wide, not var()-bearing —
    var()-bearing ones are returned separately as ('var', idx) markers so the
    caller can raise A2).
    """
    ranges = font_face_ranges(text)
    out = []
    ff_desc = 0
    csswide = 0
    for m in _DECL_RE.finditer(text):
        idx = m.start()
        if _in_ranges(idx, ranges):
            ff_desc += 1
            continue
        v_lo = m.end()
        v_hi = _value_end(text, v_lo)
        value = text[v_lo:v_hi]
        stripped = value.strip()
        if not stripped:
            continue
        if re.search(r"\bvar\s*\(", value, re.I):
            out.append((idx, -1, -1, None))
            continue
        entries = [_parse_entry(value, lo, hi)
                   for lo, hi in _split_entries(value)]
        if not entries:
            continue
        if len(entries) == 1 and entries[0]["kind"] == "csswide":
            csswide += 1
            continue
        entries = [e for e in entries if e["kind"] != "csswide"]
        out.append((idx, v_lo, v_hi, entries))
    return out, ff_desc, csswide


def audit_file(path: str, max_families: int = 5):
    """Audit one stylesheet; return (ledger_rows, findings, advisories,
    counts_partial)."""
    with open(path, encoding="utf-8") as fh:
        raw = fh.read()
    text = strip_comments(raw)
    stacks, ff_desc, csswide = scan(text)
    rows, findings, advisories = [], [], []
    for idx, _v_lo, _v_hi, entries in stacks:
        line = _line_of(text, idx)
        if entries is None:                     # var() → A2, unjudged
            advisories.append({
                "law": "A2_unanalyzable_var", "file": path, "line": line,
                "detail": "font-family value contains var(); the resolved "
                          "stack is not statically knowable, G-laws skipped"})
            continue
        kinds = [e["kind"] for e in entries]
        generics = [k for k in kinds if k.startswith("generic")]
        names = [e for e in entries if e["kind"] == "name"]
        laws = []

        for e in entries:
            if e["kind"] != "name":
                continue
            if not e["valid_ident"]:
                laws.append("G2")
                findings.append({
                    "law": "G2_unquoted_multiword_font", "file": path,
                    "line": line,
                    "detail": (f"unquoted multi-identifier or invalid "
                               f"identifier {e['text']!r}: quote it "
                               "(CSS Fonts 4 §6.1; MDN font-family)")})
        if not generics:
            laws.append("G1")
            findings.append({
                "law": "G1_missing_generic_fallback", "file": path,
                "line": line,
                "detail": f"stack {', '.join(e['text'] for e in entries)} "
                          "names no generic family: no metric-class fallback "
                          "when the user owns none of these faces"})
        else:
            last_generic = max(
                k for k, e in enumerate(entries)
                if e["kind"].startswith("generic"))
            if last_generic != len(entries) - 1:
                laws.append("A1")
                dead = len(entries) - 1 - last_generic
                advisories.append({
                    "law": "A1_generic_not_last", "file": path, "line": line,
                    "detail": f"generic keyword is not the last entry: "
                              f"{dead} entr{'y' if dead == 1 else 'ies'} "
                              "after it can never be used"})
        if len(entries) > max_families:
            laws.append("G3")
            findings.append({
                "law": "G3_excessive_family_count", "file": path,
                "line": line,
                "detail": f"{len(entries)} families (limit {max_families}): "
                          "faces past ~4 are ones the user does not have "
                          "either"})
        seen = {}
        for e in names:
            if e["name"] in seen:
                laws.append("G4")
                findings.append({
                    "law": "G4_duplicate_family_name", "file": path,
                    "line": line,
                    "detail": f"{e['text']!r} listed twice in one stack"})
                break
            seen[e["name"]] = True
        rows.append({
            "file": path, "line": line,
            "stack": ", ".join(e["text"] for e in entries),
            "families": len(entries),
            "generic": next((e["text"].lower() for e in reversed(entries)
                             if e["kind"].startswith("generic")), None),
            "generic_is_core": bool(
                entries and entries[-1]["kind"] == "generic-core"),
            "laws": laws,
        })
    counts = {"font_face_descriptors": ff_desc, "css_wide_values": csswide}
    return rows, findings, advisories, counts


def _sort_key(item: dict):
    return (item["law"], item["file"], item["line"])


def audit(paths: list, max_families: int = 5) -> dict:
    """Audit every stylesheet; return the machine envelope (schema SCHEMA)."""
    rows, findings, advisories = [], [], []
    ff_desc = 0
    csswide = 0
    for p in paths:
        r, f, a, c = audit_file(p, max_families)
        rows.extend(r)
        findings.extend(f)
        advisories.extend(a)
        ff_desc += c["font_face_descriptors"]
        csswide += c["css_wide_values"]
    rows.sort(key=lambda x: (x["file"], x["line"]))
    findings.sort(key=_sort_key)
    advisories.sort(key=_sort_key)
    return {
        "schema": SCHEMA,
        "tool": TOOL_NAME,
        "files": list(paths),
        "max_families": max_families,
        "declarations": rows,
        "findings": findings,
        "advisories": advisories,
        "counts": {
            "files": len(paths),
            "stacks": len(rows),
            "font_face_descriptors": ff_desc,
            "css_wide_values": csswide,
            "findings": len(findings),
            "advisories": len(advisories),
        },
    }


def _esc(s: str) -> str:
    return s.replace("|", "\\|")


def render_md(env: dict, title: str) -> str:
    out = []
    out.append(f"# {title}")
    out.append("")
    out.append(f"`{env['tool']}` — schema `{env['schema']}` — exit contract "
               "0 clean / 2 findings / 1 error")
    out.append("")
    out.append("## Summary")
    out.append("")
    c = env["counts"]
    out.append(f"- Stylesheets scanned: {c['files']}")
    out.append(f"- font-family stacks judged: {c['stacks']} "
               f"(@font-face descriptors excluded: "
               f"{c['font_face_descriptors']}, CSS-wide skipped: "
               f"{c['css_wide_values']})")
    out.append(f"- Max families law: {env['max_families']}")
    out.append(f"- Findings: {c['findings']} | Advisories: {c['advisories']}")
    out.append(f"- Verdict: {'FINDINGS' if c['findings'] else 'CLEAN'}")
    out.append("")
    out.append("## Stack ledger")
    out.append("")
    out.append("| # | File | Line | Stack | Families | Generic tail | Laws |")
    out.append("|---:|---|---:|---|---:|---|---|")
    for i, r in enumerate(env["declarations"], 1):
        gen = f"`{_esc(r['generic'] or '—')}`"
        if r["generic"] and r["generic"] not in CORE_GENERIC:
            gen += " (ext)"
        out.append(f"| {i} | {_esc(r['file'])} | {r['line']} "
                   f"| `{_esc(r['stack'])}` | {r['families']} | {gen} "
                   f"| {_esc(', '.join(r['laws']) or '—')} |")
    if not env["declarations"]:
        out.append("| — | — | — | — | 0 | — | — |")
    out.append("")
    out.append("## Findings")
    out.append("")
    out.append("| # | File | Line | Law | Detail |")
    out.append("|---:|---|---:|---|---|")
    for i, f in enumerate(env["findings"], 1):
        out.append(f"| {i} | {_esc(f['file'])} | {f['line']} "
                   f"| {f['law']} | {_esc(f['detail'])} |")
    if not env["findings"]:
        out.append("| — | — | — | — | none |")
    out.append("")
    out.append("## Advisories")
    out.append("")
    out.append("| # | File | Line | Law | Detail |")
    out.append("|---:|---|---:|---|---|")
    for i, a in enumerate(env["advisories"], 1):
        out.append(f"| {i} | {_esc(a['file'])} | {a['line']} "
                   f"| {a['law']} | {_esc(a['detail'])} |")
    if not env["advisories"]:
        out.append("| — | — | — | — | none |")
    out.append("")
    return "\n".join(out) + "\n"


def _write_atomic(path: str, text: str) -> None:
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(text)
    os.replace(tmp, path)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        prog=TOOL_NAME,
        description="CSS font-family stack auditor: generic-fallback "
                    "presence, quoting, stack length, duplicates.")
    ap.add_argument("files", nargs="*", help="CSS files to audit")
    ap.add_argument("--root", action="append", default=[],
                    help="directory whose *.css files are audited "
                         "(repeatable)")
    ap.add_argument("--max-families", type=int, metavar="N", default=5,
                    help="G3 threshold for the stack length law "
                         "(default 5; must be >= 1)")
    ap.add_argument("--json", action="store_true",
                    help="print the machine envelope")
    ap.add_argument("--md", action="store_true",
                    help="force the Markdown report even with --quiet")
    ap.add_argument("--out", metavar="PATH",
                    help="write the Markdown report to PATH (atomic); with "
                         "--json also write <stem>.json")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress the Markdown report")
    ap.add_argument("--title", metavar="TEXT", help="report title")
    args = ap.parse_args(argv)

    if args.max_families < 1:
        print("error: --max-families must be >= 1", file=sys.stderr)
        return 1

    paths = list(args.files)
    for root in args.root:
        if not os.path.isdir(root):
            print(f"error: --root is not a directory: {root}", file=sys.stderr)
            return 1
        paths.extend(sorted(
            os.path.join(root, name) for name in os.listdir(root)
            if name.endswith(".css")
            and os.path.isfile(os.path.join(root, name))))
    if not paths:
        print("error: no input files (pass FILE... or --root DIR)",
              file=sys.stderr)
        return 1
    for p in paths:
        if not os.path.isfile(p):
            print(f"error: not a file: {p}", file=sys.stderr)
            return 1

    try:
        env = audit(paths, args.max_families)
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    title = args.title or (
        f"CSS Font-Family Stack Audit \u2014 {os.path.basename(paths[0])}")
    md = render_md(env, title)
    if args.out:
        _write_atomic(args.out, md)
        if args.json:
            stem = args.out[:-3] if args.out.endswith(".md") else args.out
            _write_atomic(stem + ".json",
                          json.dumps(env, indent=2) + "\n")
    if args.json:
        print(json.dumps(env, indent=2))
    elif not args.quiet or args.md:
        print(md)
    return 2 if env["counts"]["findings"] else 0


if __name__ == "__main__":
    sys.exit(main())
