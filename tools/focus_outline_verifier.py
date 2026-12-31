#!/usr/bin/env python3
"""Wave 62 — skip-nav focus-outline verifier CLI (CSS -> Markdown audit).

Flags every declaration that removes the outline (``outline: none|0|0px``,
``outline-style: none``, ``outline-width: 0``) whose selector family has NO
focus-visible replacement in the same scope, and emits a Markdown audit
table. Grounded on WCAG 2.4.7 (Focus Visible, AA): a removed outline is a
failure only when nothing visible replaces it for keyboard users
(w3.org/WAI/WCAG22/Understanding/focus-visible.html;
accessknight.com/wcag/focus-visible.html - "fix outline:none with a
:focus-visible outline or box-shadow").

Laws (fenced by test_focus_outline_verifier_pins.py):
  - OUTLINE-NONE law: outline:none/0/0px, outline-style:none,
    outline-width:0 all flag; a visible outline declaration does not.
  - REPLACEMENT law: a rule whose selector is BASE:focus-visible or
    BASE:focus (BASE = the flagged selector part minus a trailing focus
    pseudo) carrying a VISIBLE outline or a box-shadow rescues the flag;
    a box-shadow on the flagged rule ITSELF also rescues ("self:box-shadow").
  - SAME-SCOPE law: the replacement must sit in the same @media scope;
    a global replacement does not rescue a media-flagged rule and vice
    versa.
  - COMMENT / STRING laws: commented-out declarations never flag; a brace
    inside a string never breaks the parser.
  - MULTI-SELECTOR law: comma lists are judged per part.
  - LINE law: every audit row carries the declaration's source line.
  - MD law + DETERMINISM law: stable Markdown table, byte-identical runs.
  - RC law: 0 clean, 2 any flagged row, 1 IO/CLI failure.

Usage:
  focus_outline_verifier.py --css A.css [B.css ...] [--out audit.md]
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

_FOCUS_PSEUDOS = (":focus-visible", ":focus")
_NONE_VALUES = {"none", "0", "0px"}
_VISIBLE_RE = re.compile(r"\d|auto|solid|dashed|dotted|double|groove")


# ------------------------------------------------------------------ parsing

def strip_comments(css: str) -> str:
    """Replace /*...*/ with spaces (newlines preserved) so lines stay true."""
    out: list[str] = []
    i, n = 0, len(css)
    while i < n:
        if css.startswith("/*", i):
            j = css.find("*/", i + 2)
            j = n if j < 0 else j + 2
            out.append("".join(c if c == "\n" else " " for c in css[i:j]))
            i = j
        else:
            out.append(css[i])
            i += 1
    return "".join(out)


def _skip_string(block: str, i: int) -> int:
    """Index just past the string literal starting at block[i]."""
    q = block[i]
    i += 1
    n = len(block)
    while i < n and block[i] != q:
        i += 2 if block[i] == "\\" else 1
    return i + 1


def _walk(block: str, base: int):
    """Yield (selector, sel_start_abs, inner_start_abs, inner_text).

    Strings are skipped so a '}' inside content:"}" cannot split a rule.
    """
    out = []
    i, n = 0, len(block)
    start = 0                      # start of current selector/decl run
    while i < n:
        c = block[i]
        if c in "\"'":
            i = _skip_string(block, i)
            continue
        if c == "{":
            sel = block[start:i].strip()
            sel_start = base + (i - len(block[start:i].lstrip()))
            depth = 1
            j = i + 1
            while j < n and depth:
                if block[j] in "\"'":
                    j = _skip_string(block, j)
                    continue
                if block[j] == "{":
                    depth += 1
                elif block[j] == "}":
                    depth -= 1
                j += 1
            out.append((sel, sel_start, base + i + 1, block[i + 1:j - 1]))
            i = j
            start = j
            continue
        if c == "}":
            i += 1
            start = i
            continue
        i += 1
    return out


def _head_before_nested(inner: str) -> str:
    """Declarations of a rule = its text before the first nested '{'."""
    depth = 0
    i, n = 0, len(inner)
    while i < n:
        c = inner[i]
        if c in "\"'":
            i = _skip_string(inner, i)
            continue
        if c == "{":
            if depth == 0:
                return inner[:i]
            depth += 1
        elif c == "}":
            depth -= 1
        i += 1
    return inner


def _decl_runs(decl_text: str, css: str, base_abs: int):
    """Yield (key, value, abs_line) over ';' separated declarations."""
    out = []
    i, n = 0, len(decl_text)
    start = 0
    while i < n:
        c = decl_text[i]
        if c in "\"'":
            i = _skip_string(decl_text, i)
            continue
        if c == ";":
            out.append(_mk_decl(decl_text[start:i], css, base_abs + start))
            start = i + 1
        i += 1
    tail = decl_text[start:]
    if tail.strip():
        out.append(_mk_decl(tail, css, base_abs + start))
    return [d for d in out if d]


def _mk_decl(text: str, css: str, abs_pos: int):
    if ":" not in text:
        return None
    key, _, value = text.partition(":")
    key = key.strip().lower()
    value = value.strip()
    if not key or not value:
        return None
    return (key, value, css.count("\n", 0, abs_pos) + 1)


def parse_rules(css: str) -> list[dict]:
    """Flat rule list: {selector, scope, line, decls:[(key,value,line)]}."""
    css = strip_comments(css)
    rules: list[dict] = []

    def walk(block: str, base: int, scope: str) -> None:
        for sel, sel_start, inner_start, inner in _walk(block, base):
            if sel.startswith("@"):
                walk(inner, inner_start, sel)
                continue
            head = _head_before_nested(inner)
            rules.append({
                "selector": sel, "scope": scope,
                "line": css.count("\n", 0, sel_start) + 1,
                "decls": _decl_runs(head, css, inner_start),
            })

    walk(css, 0, "")
    return rules


def is_outline_none(key: str, value: str) -> bool:
    v = value.strip().lower()
    if key == "outline":
        return v in _NONE_VALUES
    if key == "outline-style":
        return v == "none"
    if key == "outline-width":
        return v in {"0", "0px"}
    return False


def has_visible_replacement(decls) -> bool:
    for key, value, _line in decls:
        v = value.strip().lower()
        if key in ("outline", "outline-style", "outline-width"):
            if v not in _NONE_VALUES and _VISIBLE_RE.search(v):
                return True
        elif key == "box-shadow" and v != "none":
            return True
    return False


def _base_of(part: str) -> str:
    for ps in _FOCUS_PSEUDOS:
        if part.endswith(ps):
            return part[: -len(ps)].strip()
    return part


def _parts(selector: str) -> list[str]:
    return [p.strip() for p in selector.split(",") if p.strip()]


def audit_file(path: str, css: str) -> list[dict]:
    rules = parse_rules(css)
    rows: list[dict] = []
    for rule in rules:
        kinds = sorted({("outline-style:none" if k == "outline-style"
                         else "outline-width:0" if k == "outline-width"
                         else "outline:none")
                        for k, v, _l in rule["decls"] if is_outline_none(k, v)})
        if not kinds:
            continue
        for part in _parts(rule["selector"]):
            base = _base_of(part)
            replacement = ""
            if any(k == "box-shadow" and v.strip().lower() != "none"
                   for k, v, _l in rule["decls"]):
                replacement = "self:box-shadow"
            for other in rules:
                if replacement:
                    break
                if other["scope"] != rule["scope"]:
                    continue
                if not has_visible_replacement(other["decls"]):
                    continue
                for cand in (base + ":focus-visible", base + ":focus"):
                    if cand in _parts(other["selector"]):
                        replacement = cand
                        break
                if replacement:
                    break
            rows.append({"file": path, "line": rule["line"],
                         "selector": part, "kind": kinds[0],
                         "verdict": "ok" if replacement else "flagged",
                         "replacement": replacement})
    rows.sort(key=lambda r: (r["file"], r["line"], r["selector"]))
    return rows


# ------------------------------------------------------------------ output

def render_md(rows: list[dict]) -> str:
    lines = ["# Focus-outline verifier - skip-nav audit", "",
             "| file | line | selector | kind | verdict | replacement |",
             "|---|---|---|---|---|---|"]
    for r in rows:
        lines.append(f"| {r['file']} | {r['line']} | {r['selector']} | "
                     f"{r['kind']} | {r['verdict']} | "
                     f"{r['replacement'] or '-'} |")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    ap.add_argument("--css", nargs="+", required=True)
    ap.add_argument("--out", default=None)
    args = ap.parse_args(argv)
    rows: list[dict] = []
    try:
        for path in args.css:
            rows += audit_file(path, Path(path).read_text(encoding="utf-8"))
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    md = render_md(rows)
    if args.out:
        Path(args.out).write_text(md, encoding="utf-8")
    else:
        sys.stdout.write(md)
    return 2 if any(r["verdict"] == "flagged" for r in rows) else 0


if __name__ == "__main__":
    sys.exit(main())