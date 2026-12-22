#!/usr/bin/env python3
r"""check_heading_order.py — HTML heading-order hierarchy linter (HTML -> MD).

Flags two document-structure defects across local HTML files:

* ``skipped-level``  a heading whose level jumps more than one BELOW the
  PREVIOUS heading (h1 -> h3). Law (axe-core "heading-order"; MDN heading
  elements + SEO/accessibility hierarchy guides, cited 2026-12-22 via
  search_hub): levels should only increase by one. DESCENT (h5 -> h2) is
  always fine, and the FIRST heading is never skipped (no predecessor).
* ``duplicate-h1``   an ``<h1>`` after the first one in the same file
  (one-h1-per-page convention). The first h1 is clean; every later h1 is
  flagged with its occurrence number.

Mechanics:
* Headings are ``<h1>``..``<h6>`` OPENING tags, case-insensitive, matched
  with ``<h([1-6])(?=[\s/>])`` so ``<header>``/``<nav>`` never match.
  Single-line tag law (same as check_img_alt.py): a tag wrapped across
  lines is audited at its first line only.
* ``<!-- ... -->`` comments are stripped before scanning; the strip keeps
  line numbers (newlines preserved, other chars blanked) and counts the
  headings hidden inside comments (``headings_in_comments``).
* Multiple headings on one line are all audited; findings sort by
  (line, kind) — a stable sort keeps same-line duplicates in document
  order.

CLI: paths (files or dirs; dirs expand to sorted *.html + *.htm),
--format md|json, --out PATH, --check REPORT.md (drift mode: re-render,
sha256-compare against the committed artifact; rc 0 IDENTICAL / rc 1
DRIFT + unified diff; exact by construction — NO CLOCK).
Schema l3-portfolio/check-heading-order/v1. rc: 0 clean, 2 findings,
1 IO/usage. Zero deps.
"""
from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import re
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/check-heading-order/v1"

KIND_STAT_KEY = {"skipped-level": "skipped_level",
                 "duplicate-h1": "duplicate_h1"}

HEADING_RE = re.compile(r"<h([1-6])(?=[\s/>])", re.IGNORECASE)
COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)


def _strip_comments(text: str) -> tuple[str, int]:
    """Blank HTML comments, preserving line numbers (newlines kept).
    Returns (stripped_text, headings_hidden_in_comments)."""
    hidden = 0

    def repl(m: re.Match) -> str:
        nonlocal hidden
        hidden += len(HEADING_RE.findall(m.group(0)))
        return re.sub(r"[^\n]", " ", m.group(0))

    return COMMENT_RE.sub(repl, text), hidden


def scan_text(text: str) -> tuple[list[dict], dict]:
    """Audit one file's text. Returns (findings, file_stats)."""
    stripped, hidden = _strip_comments(text)
    findings: list[dict] = []
    stats = {"headings_total": 0, "skipped_level": 0, "duplicate_h1": 0,
             "h1_total": 0, "headings_in_comments": hidden}
    prev_level: int | None = None
    h1_seen = 0

    def record(kind: str, line: int, detail: str) -> None:
        findings.append({"line": line, "kind": kind, "detail": detail})
        stats[KIND_STAT_KEY[kind]] += 1

    for idx, line in enumerate(stripped.splitlines()):
        lineno = idx + 1
        for m in HEADING_RE.finditer(line):
            level = int(m.group(1))
            stats["headings_total"] += 1
            if prev_level is not None and level > prev_level + 1:
                record("skipped-level", lineno,
                       "h%d -> h%d" % (prev_level, level))
            if level == 1:
                h1_seen += 1
                stats["h1_total"] += 1
                if h1_seen > 1:
                    record("duplicate-h1", lineno,
                           "occurrence #%d in file" % h1_seen)
            prev_level = level
    findings.sort(key=lambda f: (f["line"], f["kind"]))
    return findings, stats


def _walk(paths: list[Path]) -> list[Path]:
    files: list[Path] = []
    for p in paths:
        if p.is_dir():
            files.extend(sorted(list(p.rglob("*.html")) + list(p.rglob("*.htm"))))
        elif p.is_file():
            files.append(p)
    return files


def audit(paths: list[Path]) -> dict:
    files = _walk(paths)
    file_reports = []
    totals = {"files_scanned": len(files), "headings_total": 0,
              "skipped_level": 0, "duplicate_h1": 0, "h1_total": 0,
              "headings_in_comments": 0}
    for f in files:
        text = f.read_text(encoding="utf-8", errors="replace")
        findings, stats = scan_text(text)
        file_reports.append({"file": str(f), "findings": findings,
                             **stats})
        for k in totals:
            if k != "files_scanned":
                totals[k] += stats.get(k, 0)
    return {"schema": SCHEMA, **totals, "files": file_reports}


def render_md(result: dict) -> str:
    lines = [
        "# check-heading-order.md",
        "",
        "schema: %s" % result["schema"],
        "",
        "files_scanned: %d" % result["files_scanned"],
        "headings_total: %d" % result["headings_total"],
        "skipped_level: %d" % result["skipped_level"],
        "duplicate_h1: %d" % result["duplicate_h1"],
        "h1_total: %d" % result["h1_total"],
        "headings_in_comments: %d" % result["headings_in_comments"],
        "",
        "## Findings",
        "",
    ]
    if result["skipped_level"] + result["duplicate_h1"] == 0:
        lines.append("_(none — every level step increases by at most one"
                     " and no file repeats h1)_")
    for fr in result["files"]:
        for f in fr["findings"]:
            lines.append("- `%s:%d` **%s**: %s"
                         % (fr["file"], f["line"], f["kind"], f["detail"]))
    lines.append("")
    lines.append("## Per-file totals")
    lines.append("")
    for fr in result["files"]:
        if fr["headings_total"] or fr["findings"]:
            lines.append("- `%s`: headings=%d skipped=%d duplicate_h1=%d"
                         % (fr["file"], fr["headings_total"],
                            fr["skipped_level"], fr["duplicate_h1"]))
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="HTML heading-order hierarchy linter (HTML -> MD).")
    ap.add_argument("paths", nargs="+", type=Path)
    ap.add_argument("--format", choices=("md", "json"), default="md")
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--check", type=Path, default=None,
                    help="drift mode: re-render and sha256-compare against "
                         "this committed report; rc 0 identical, rc 1 drift "
                         "+ unified diff")
    args = ap.parse_args(argv)

    missing = [str(p) for p in args.paths if not p.exists()]
    if missing:
        print("check-heading-order: no such path: %s" % ", ".join(missing),
              file=sys.stderr)
        return 1

    result = audit(args.paths)
    rendered = (render_md(result) if args.format == "md"
                else json.dumps(result, indent=2, sort_keys=True) + "\n")
    if args.check is not None:
        if not args.check.exists():
            print("check-heading-order: --check target missing: %s"
                  % args.check, file=sys.stderr)
            return 1
        old = args.check.read_text(encoding="utf-8")
        old_sha = hashlib.sha256(old.encode("utf-8")).hexdigest()
        new_sha = hashlib.sha256(rendered.encode("utf-8")).hexdigest()
        if old == rendered:
            print("IDENTICAL sha256=%s" % new_sha)
            return 0
        sys.stdout.write("".join(difflib.unified_diff(
            old.splitlines(keepends=True),
            rendered.splitlines(keepends=True),
            fromfile="%s (committed)" % args.check,
            tofile="re-render")))
        print("DRIFT sha_committed=%s sha_rerender=%s" % (old_sha, new_sha))
        return 1
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(rendered, encoding="utf-8")
    else:
        sys.stdout.write(rendered)

    findings = result["skipped_level"] + result["duplicate_h1"]
    return 2 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
