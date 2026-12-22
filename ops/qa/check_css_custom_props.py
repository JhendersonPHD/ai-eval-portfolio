#!/usr/bin/env python3
"""check_css_custom_props.py — CSS custom-property linter (Markdown -> MD).

For every Markdown file: extract ```css fenced blocks, then find
custom-property tokens that are DEFINED (`--name: value`) but NEVER referenced
via `var(--name)` anywhere in the same file ("unused"), and tokens REFERENCED
via `var(--name)` but NEVER defined in the same file ("undefined"). Every
finding carries its exact 1-based MARKDOWN line number.

Laws pinned by ops/qa/test_check_css_custom_props_w343.py:
  * ```css fenced blocks AND bare ``` fences are scanned (backtick fences;
    a non-empty info-string's first word == "css", case-insensitive; an EMPTY
    info-string is a css candidate per the token-sheet law, w343-2); prose,
    other fences (js/text/sh/json...) and ~~~ fences are ignored; an unclosed
    fence runs to EOF.
  * CSS comments /* ... */ are stripped BEFORE matching, preserving line
    structure so line numbers stay exact; a definition or a reference inside
    a comment never counts (multi-line comments included).
  * definitions = any `--name:` occurrence in a css block; references = every
    `var(--name` occurrence INCLUDING fallbacks (`var(--x, red)` references
    --x; a fallback NEVER rescues an undefined token — stylelint issue 8099
    false-negative law) and nested vars (`var(--a, var(--b))` references both).
  * tokens are CASE-SENSITIVE (--Color != --color, MDN custom-property law).
  * scope is PER FILE: a token defined in one file and referenced in another
    is unused in the first and undefined in the second (cross-file resolution
    is out of scope by law).
  * findings are PER TOKEN (deduped), reported at the FIRST definition /
    reference line, sorted by (line, token).
Exit codes: 0 clean / 2 unused-or-undefined / 1 CLI misuse or IO error.
NO CLOCK -> byte-deterministic output; --out parity with stdout.
Schema (in --json): l3-portfolio/check-css-custom-props/v1
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/check-css-custom-props/v1"

_FENCE_RE = re.compile(r"^(\s*)(`{3,})(.*)$")
_DEF_RE = re.compile(r"(--[A-Za-z0-9_-]+)\s*:")
_VAR_RE = re.compile(r"var\(\s*(--[A-Za-z0-9_-]+)")


class _Parser(argparse.ArgumentParser):
    """argparse error() exits rc 2 by default; the rc law is 0/2/1 (2 = findings)."""

    def error(self, message: str) -> None:
        self.print_usage(sys.stderr)
        print("%s: error: %s" % (self.prog, message), file=sys.stderr)
        raise SystemExit(1)


def css_block_lines(text: str) -> list[tuple[int, str]]:
    """(1-based markdown lineno, line) pairs inside ```css AND bare ``` fences."""
    out: list[tuple[int, str]] = []
    in_fence = False
    collecting = False
    ticks = ""
    for idx, line in enumerate(text.split("\n")):
        m = _FENCE_RE.match(line)
        if in_fence:
            closer = (
                m is not None
                and not m.group(3).strip()
                and len(m.group(2)) >= len(ticks)
            )
            if closer:
                in_fence = False
                collecting = False
            elif collecting:
                out.append((idx + 1, line))
            continue
        if m:
            ticks = m.group(2)
            info = m.group(3).strip()
            in_fence = True
            collecting = (not info) or info.split()[0].lower() == "css"
    return out


def strip_comments(pairs: list[tuple[int, str]]) -> list[tuple[int, str]]:
    """Blank /* ... */ spans across lines, preserving line structure."""
    out: list[tuple[int, str]] = []
    in_comment = False
    for lineno, line in pairs:
        chars = list(line)
        i = 0
        n = len(chars)
        while i < n:
            if in_comment:
                if chars[i] == "*" and i + 1 < n and chars[i + 1] == "/":
                    chars[i] = chars[i + 1] = " "
                    in_comment = False
                    i += 2
                    continue
                chars[i] = " "
                i += 1
                continue
            if chars[i] == "/" and i + 1 < n and chars[i + 1] == "*":
                chars[i] = chars[i + 1] = " "
                in_comment = True
                i += 2
                continue
            i += 1
        out.append((lineno, "".join(chars)))
    return out


def check_file(path: str, text: str) -> dict:
    """Scan one Markdown file: definition/reference counts + per-token findings."""
    pairs = strip_comments(css_block_lines(text))
    defs: dict[str, int] = {}
    refs: dict[str, int] = {}
    def_lines = 0
    ref_lines = 0
    for lineno, line in pairs:
        for m in _DEF_RE.finditer(line):
            def_lines += 1
            defs.setdefault(m.group(1), lineno)
        for m in _VAR_RE.finditer(line):
            ref_lines += 1
            refs.setdefault(m.group(1), lineno)
    unused = [
        {"token": tok, "line": ln} for tok, ln in defs.items() if tok not in refs
    ]
    undefined = [
        {"token": tok, "line": ln} for tok, ln in refs.items() if tok not in defs
    ]
    unused.sort(key=lambda f: (f["line"], f["token"]))
    undefined.sort(key=lambda f: (f["line"], f["token"]))
    return {
        "file": path,
        "css_lines": len(pairs),
        "definitions": def_lines,
        "references": ref_lines,
        "unused": unused,
        "undefined": undefined,
    }


def render_markdown(results: list[dict]) -> str:
    """Deterministic Markdown report (no clock)."""
    total_defs = sum(r["definitions"] for r in results)
    total_refs = sum(r["references"] for r in results)
    total_unused = sum(len(r["unused"]) for r in results)
    total_undef = sum(len(r["undefined"]) for r in results)
    lines: list[str] = [
        "# CSS Custom-Property Audit — %d file(s)" % len(results),
        "",
        "- files: %d" % len(results),
        "- css fence lines: %d" % sum(r["css_lines"] for r in results),
        "- custom-property definitions: %d" % total_defs,
        "- var() references: %d" % total_refs,
        "- unused (defined, never referenced): %d" % total_unused,
        "- undefined (referenced, never defined): %d" % total_undef,
        "",
        "## Per file",
        "",
    ]
    for r in results:
        lines.append("### %s" % r["file"])
        lines.append("")
        lines.append(
            "- definitions: %d, references: %d, unused: %d, undefined: %d"
            % (r["definitions"], r["references"], len(r["unused"]), len(r["undefined"]))
        )
        if r["unused"]:
            lines.append("- unused:")
            for f in r["unused"]:
                lines.append("  - line %d -> %s" % (f["line"], f["token"]))
        else:
            lines.append("- unused: none")
        if r["undefined"]:
            lines.append("- undefined:")
            for f in r["undefined"]:
                lines.append("  - line %d -> %s" % (f["line"], f["token"]))
        else:
            lines.append("- undefined: none")
        lines.append("")
    lines.append("## Verdict")
    lines.append("")
    if total_unused + total_undef == 0:
        lines.append(
            "CLEAN — every custom property is referenced and every var() token is defined."
        )
    else:
        lines.append(
            "FINDINGS — %d unused + %d undefined custom-property token(s)."
            % (total_unused, total_undef)
        )
    lines.append("")
    lines.append("schema: %s" % SCHEMA)
    lines.append("")
    return "\n".join(lines)


def render_json(results: list[dict]) -> str:
    """Deterministic JSON payload (no clock)."""
    payload = {
        "schema": SCHEMA,
        "files": results,
        "totals": {
            "files": len(results),
            "definitions": sum(r["definitions"] for r in results),
            "references": sum(r["references"] for r in results),
            "unused": sum(len(r["unused"]) for r in results),
            "undefined": sum(len(r["undefined"]) for r in results),
        },
    }
    return json.dumps(payload, indent=2, sort_keys=True)


def main(argv: list[str] | None = None) -> int:
    ap = _Parser(
        prog="check_css_custom_props.py",
        description=(
            "CSS custom-property linter: defined-but-unreferenced and "
            "undefined var(--*) tokens in Markdown ```css blocks, with exact "
            "line numbers, as Markdown."
        ),
    )
    ap.add_argument("md_files", nargs="+", help="Markdown files to scan")
    ap.add_argument("--out", default=None, help="write the report here (also printed)")
    ap.add_argument("--json", action="store_true", help="append the JSON payload")
    args = ap.parse_args(argv)

    results: list[dict] = []
    for path in args.md_files:
        try:
            text = Path(path).read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            print("check_css_custom_props: %s: %s" % (path, exc), file=sys.stderr)
            return 1
        results.append(check_file(path, text))

    md = render_markdown(results)
    out = md + (("\n" + render_json(results)) if args.json else "")
    if args.out:
        Path(args.out).write_text(out, encoding="utf-8")
    print(out, end="")
    total_findings = sum(len(r["unused"]) + len(r["undefined"]) for r in results)
    return 2 if total_findings else 0


if __name__ == "__main__":
    sys.exit(main())
