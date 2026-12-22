#!/usr/bin/env python3
"""W176 — unused CSS custom-property detector.

Declares every `--*` token found in site/**/*.css and in HTML <style>
blocks, and every var(--x) reference found across site/**/*.css +
site/**/*.html (style attributes, <style> blocks and JS template
strings all count), then judges each declared token.

Laws — findings (rc=2):
  U1 custom_prop_unused — declared one or more times but referenced by
     zero var() anywhere in the scanned scope.

Advisories (rc-independent):
  A1 custom_prop_cross_file_duplicate — the same token declared in two
     or more distinct CSS files (theme duplication across files).

Precedence / quirks (each pinned by test_check_css_custom_props.py):
  - Custom properties are CASE-SENSITIVE (css-variables-1): var(--FOO)
    does NOT satisfy --foo.
  - Comments are stripped before BOTH scans: /* --dead: 1px */ is not a
    declaration and /* var(--live) */ is not a reference.
  - var( --x , 3px ) — whitespace and fallbacks — counts as a reference.
  - A token referenced only from inside another token's value still
    counts as referenced; a token declared with `--a: var(--b)` is
    judged on var() references to --a itself, and --b gets credit.
  - Declarations inside HTML come from <style> blocks only (JS object
    keys and JSON inside <script> cannot fake a declaration); a
    declaration in a CSS *value* (`--x: 0 0 var(--y)`) credits --y.
  - Duplicate declarations within the SAME file are theme blocks
    (:root + dark media + print): recorded with line numbers, never
    an advisory.
  - Case-sensitive names may contain [A-Za-z0-9_-].

Exit codes: 0 clean / 2 findings / 1 bad --root.
Schema: l3-portfolio/css-custom-props/v1
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

SCHEMA = "l3-portfolio/css-custom-props/v1"

DECL_RE = re.compile(r"(--[A-Za-z0-9_-]+)\s*:")
REF_RE = re.compile(r"var\(\s*(--[A-Za-z0-9_-]+)")
COMMENT_RE = re.compile(r"/\*.*?\*/", re.S)
STYLE_BLOCK_RE = re.compile(r"<style[^>]*>(.*?)</style>", re.S | re.I)


def _strip_comments(text: str) -> str:
    return COMMENT_RE.sub("", text)


def _line_of(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def _decl_sites(text: str) -> list[tuple[str, int]]:
    """(name, line) for every declaration in comment-stripped text."""
    stripped = _strip_comments(text)
    return [(m.group(1), _line_of(stripped, m.start())) for m in DECL_RE.finditer(stripped)]


def _ref_sites(text: str) -> list[tuple[str, int]]:
    stripped = _strip_comments(text)
    return [(m.group(1), _line_of(stripped, m.start())) for m in REF_RE.finditer(stripped)]


def audit(root: Path, glob: str = "**/*.css") -> dict:
    css_files = sorted(root.glob(glob))
    html_files = sorted(root.glob("**/*.html"))

    # declarations: name -> {source file -> [lines]}
    decl = defaultdict(lambda: defaultdict(list))
    for f in css_files:
        for name, line in _decl_sites(f.read_text(encoding="utf-8", errors="replace")):
            decl[name][f.name].append(line)
    for f in html_files:
        raw = f.read_text(encoding="utf-8", errors="replace")
        for m in STYLE_BLOCK_RE.finditer(raw):
            for name, line in _decl_sites(m.group(1)):
                decl[name][f"{f.name} (html <style>)"].append(
                    line + raw[: m.start(1)].count("\n")
                )

    # references: name -> [(file, line)]
    refs = defaultdict(list)
    ref_total = 0
    for f in css_files + html_files:
        raw = f.read_text(encoding="utf-8", errors="replace")
        for name, line in _ref_sites(raw):
            refs[name].append((f.name, line))
            ref_total += 1

    unused = []
    for name in sorted(decl):
        if name not in refs:
            unused.append(
                {
                    "name": name,
                    "declared_in": {
                        src: sorted(set(lines)) for src, lines in sorted(decl[name].items())
                    },
                    "ref_count": 0,
                }
            )

    cross_file = []
    for name in sorted(decl):
        css_sources = [s for s in decl[name] if not s.endswith("(html <style>)")]
        if len(css_sources) >= 2:
            cross_file.append({"name": name, "css_files": sorted(css_sources)})

    return {
        "schema": SCHEMA,
        "root": str(root),
        "css_files": [f.name for f in css_files],
        "html_files_scanned": len(html_files),
        "distinct_declared": len(decl),
        "declaration_sites": sum(len(v) for d in decl.values() for v in d.values()),
        "var_refs_total": ref_total,
        "referenced_distinct": sum(1 for n in decl if n in refs),
        "findings": unused,
        "advisories": cross_file,
        "by_law": dict(Counter(["U1"] * len(unused) + ["A1"] * len(cross_file))),
    }


def render_md(report: dict) -> str:
    lines = [
        "# CSS custom-property audit (W176)",
        "",
        f"- root: `{report['root']}`",
        f"- CSS files scanned: {len(report['css_files'])} ({', '.join(report['css_files'])})",
        f"- HTML files scanned: {report['html_files_scanned']}",
        f"- distinct declared tokens: {report['distinct_declared']}"
        f" ({report['declaration_sites']} declaration sites)",
        f"- var() references: {report['var_refs_total']}"
        f" ({report['referenced_distinct']} distinct tokens referenced)",
        f"- findings: {len(report['findings'])}  advisories: {len(report['advisories'])}"
        f"  by_law: {report['by_law']}",
        "",
    ]
    if report["findings"]:
        lines += ["## U1 custom_prop_unused — declared, never referenced", ""]
        for f in report["findings"]:
            srcs = ", ".join(
                f"`{s}`:{','.join(map(str, ls))}" for s, ls in f["declared_in"].items()
            )
            lines.append(f"- `{f['name']}` — declared at {srcs}")
        lines.append("")
    if report["advisories"]:
        lines += ["## A1 custom_prop_cross_file_duplicate (advisory)", ""]
        for a in report["advisories"]:
            lines.append(f"- `{a['name']}` in {', '.join('`%s`' % s for s in a['css_files'])}")
        lines.append("")
    if not report["findings"] and not report["advisories"]:
        lines += ["Clean: every declared token is referenced, no cross-file duplication.", ""]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default="site", type=Path)
    ap.add_argument("--glob", default="**/*.css",
                    help="CSS glob under --root (default **/*.css)")
    ap.add_argument("--json", type=Path, default=None)
    ap.add_argument("--md", type=Path, default=None)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    if not args.root.is_dir():
        print(f"check_css_custom_props: bad --root {args.root}", file=sys.stderr)
        return 1

    report = audit(args.root, args.glob)
    md = render_md(report)
    if args.md:
        args.md.parent.mkdir(parents=True, exist_ok=True)
        args.md.write_text(md, encoding="utf-8")
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(report, indent=1, sort_keys=True) + "\n",
                             encoding="utf-8")
    if not args.quiet:
        print(md, end="" if md.endswith("\n") else "\n")
    else:
        print(
            f"css-custom-props: css_files={len(report['css_files'])}"
            f" html={report['html_files_scanned']}"
            f" declared={report['distinct_declared']}"
            f" refs={report['var_refs_total']}"
            f" unused={len(report['findings'])}"
            f" advisories={len(report['advisories'])}"
            f" by_law={report['by_law']}"
        )
    return 2 if report["findings"] else 0


if __name__ == "__main__":
    raise SystemExit(main())