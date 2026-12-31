#!/usr/bin/env python3
"""Model-card completeness linter for local Markdown model cards.

Verifies that each card has non-empty sections for the required
topics — by default ``benchmark``, ``limitation`` and ``dataset`` —
matched case-insensitively against ATX headings (a heading matches
when its text contains the keyword, e.g. ``## Benchmark Results``).
Fenced code blocks are skipped, so example headings in code samples
do not count. A section is non-empty when at least
``--min-content-lines`` (default 1) non-blank lines appear between
its heading and the next heading of the same or higher level.
Duplicate heading texts (normalized) are also flagged.

Usage: python3 tools/model_card_lint.py FILE.md [...] [--root DIR]
        [--require KEYWORD ...] [--min-content-lines N] [--json]
``--root`` scans a directory's ``*.md`` recursively; bare files are
linted directly. Exit 0 clean, 1 issues, 2 bad input.
"""
import argparse
import json
import re
import sys
from pathlib import Path

DEFAULT_REQUIRED = ("benchmark", "limitation", "dataset")
_HEADING = re.compile(r"^(#{1,6})[ \t]+(\S.*)$")
_FENCE = re.compile(r"^(```+|~~~+)")


def parse_headings(text):
    """Return [(level, line, text), ...] for ATX headings, fences skipped."""
    headings, fence = [], None
    for lineno, line in enumerate(text.splitlines(), 1):
        m = _FENCE.match(line.strip())
        if m:
            if fence is None:
                fence = m.group(1)
            elif m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence):
                fence = None
            continue
        if fence is None:
            h = _HEADING.match(line)
            if h:
                headings.append((len(h.group(1)), lineno,
                                 h.group(2).strip()))
    return headings


def _section_content_lines(lines, headings, index):
    """Non-blank lines in the body of headings[index] (until a heading
    of the same or higher level)."""
    level, start, _ = headings[index]
    end = len(lines)
    for next_level, next_line, _ in headings[index + 1:]:
        if next_level <= level:
            end = next_line - 1
            break
    return [line for line in lines[start:end] if line.strip()]


def lint_text(text, required=DEFAULT_REQUIRED, min_content_lines=1):
    """Return issue strings for one model card (empty list = complete)."""
    lines = text.splitlines()
    headings = parse_headings(text)
    issues = []
    for keyword in required:
        matches = [i for i, (_, _, heading) in enumerate(headings)
                   if keyword.casefold() in heading.casefold()]
        if not matches:
            issues.append(f"missing section matching {keyword!r}")
            continue
        for i in matches:
            content = _section_content_lines(lines, headings, i)
            if len(content) < min_content_lines:
                issues.append(
                    f"section {headings[i][2]!r} (line {headings[i][1]}) "
                    f"has {len(content)} content line(s) "
                    f"< {min_content_lines}")
    seen = {}
    for _, line, heading in headings:
        seen.setdefault(" ".join(heading.split()).casefold(), []).append(line)
    for heading, lines_at in sorted(seen.items()):
        if len(lines_at) > 1:
            where = ", ".join(f"line {n}" for n in lines_at)
            issues.append(f"duplicate heading {heading!r} at {where}")
    return issues


def lint_file(path, required=DEFAULT_REQUIRED, min_content_lines=1):
    """Return issue strings for one file."""
    text = path.read_text(encoding="utf-8", errors="replace")
    return lint_text(text, required, min_content_lines)


def lint_roots(roots, required=DEFAULT_REQUIRED, min_content_lines=1):
    """Return (rows, issues) for files under ``roots`` (files with issues)."""
    rows, issues = [], []
    for root in roots:
        files = [root] if root.is_file() else sorted(root.rglob("*.md"))
        for path in files:
            file_issues = lint_file(path, required, min_content_lines)
            if file_issues:
                rows.append({"file": str(path), "issues": file_issues})
                issues.extend(f"{path}: {issue}" for issue in file_issues)
    return rows, issues


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("files", nargs="*", type=Path, help="model card .md files")
    ap.add_argument("--root", type=Path, action="append", default=[],
                    help="directory to scan recursively for *.md (repeatable)")
    ap.add_argument("--require", action="append", default=[],
                    help="extra required section keyword (repeatable)")
    ap.add_argument("--min-content-lines", type=int, default=1)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    roots = list(args.files) + list(args.root)
    if not roots:
        ap.error("give at least one FILE or --root DIR")
    if args.min_content_lines < 0:
        print("error: --min-content-lines must be >= 0", file=sys.stderr)
        return 2
    for root in roots:
        if not root.exists():
            print(f"error: root not found: {root}", file=sys.stderr)
            return 2
    required = DEFAULT_REQUIRED + tuple(args.require)
    rows, issues = lint_roots(roots, required, args.min_content_lines)
    if args.json:
        print(json.dumps({"files_with_issues": len(rows), "issues": issues,
                          "rows": rows}, indent=2))
    elif issues:
        for issue in issues:
            print(issue)
        print(f"checked {len(roots)} root(s), {len(rows)} file(s) with "
              f"issues, {len(issues)} issues")
    else:
        print(f"checked {len(roots)} root(s), 0 issues")
    return 1 if issues else 0


if __name__ == "__main__":
    raise SystemExit(main())
