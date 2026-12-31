#!/usr/bin/env python3
"""README markdown table linter (pure Python, stdlib only).

Verifies every GitHub-flavoured table in a README: a header row followed
by a ``|---|---|`` separator, then body rows. Every row must have exactly
the header's column count, every header/body cell must be non-empty, and
every separator cell must be a valid delimiter (``---``, ``:---``,
``---:``, ``:---:``). Pipes inside inline code spans and escaped ``\\|``
do not split cells. Fenced code blocks are skipped.

Usage: python3 scripts/check_readme_tables.py [FILE ...] [--json]
Default: the repo-root README.md. Exit 0 clean, 1 drift.
"""
import argparse
import json
import re
import sys
from pathlib import Path

_DELIM = re.compile(r"^:?-+:?$")


def split_row(line):
    """Split a table row into cells, honouring code spans and ``\\|``."""
    s = line.strip()
    # Drop the outer pipes only when they are unescaped delimiters.
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|") and not s.endswith("\\|"):
        s = s[:-1]
    cells, buf, in_code = [], [], False
    i = 0
    while i < len(s):
        ch = s[i]
        if ch == "\\" and i + 1 < len(s) and s[i + 1] == "|":
            buf.append("|")
            i += 2
            continue
        if ch == "`":
            in_code = not in_code
            buf.append(ch)
            i += 1
            continue
        if ch == "|" and not in_code:
            cells.append("".join(buf))
            buf = []
            i += 1
            continue
        buf.append(ch)
        i += 1
    cells.append("".join(buf))
    return [c.strip() for c in cells]


def _is_separator(cells):
    return bool(cells) and all(_DELIM.match(c) for c in cells)


def check_text(text):
    """Return issue strings (with 1-based line numbers) for markdown text."""
    lines = text.splitlines()
    issues = []
    in_fence = False
    i = 0
    while i < len(lines):
        stripped = lines[i].strip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            in_fence = not in_fence
            i += 1
            continue
        if in_fence or "|" not in lines[i] or i + 1 >= len(lines):
            i += 1
            continue
        sep = split_row(lines[i + 1])
        if not _is_separator(sep):
            i += 1
            continue
        header = split_row(lines[i])
        if len(sep) != len(header):
            issues.append(
                f"line {i + 2}: separator has {len(sep)} column(s), "
                f"header has {len(header)}")
        for col, cell in enumerate(header, 1):
            if not cell:
                issues.append(f"line {i + 1}: empty header cell {col}")
        j = i + 2
        while j < len(lines) and lines[j].strip() and "|" in lines[j]:
            row = split_row(lines[j])
            if len(row) != len(header):
                issues.append(
                    f"line {j + 1}: row has {len(row)} column(s), "
                    f"header has {len(header)}")
            for col, cell in enumerate(row, 1):
                if not cell:
                    issues.append(f"line {j + 1}: empty cell {col}")
            j += 1
        i = j
    return issues


def check_file(path):
    """Return issue strings for one markdown file (empty = clean)."""
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        return [f"unreadable: {exc}"]
    return [f"{path}: {issue}" for issue in check_text(text)]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("files", nargs="*", type=Path,
                    help="markdown files (default: repo-root README.md)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    repo = Path(__file__).resolve().parents[1]
    files = args.files or [repo / "README.md"]
    results = {}
    for path in files:
        issues = check_file(path)
        if issues:
            results[str(path)] = issues
    if args.json:
        print(json.dumps(results, indent=2))
    else:
        for name, issues in sorted(results.items()):
            for issue in issues:
                print(f"  {issue}")
        print(f"checked {len(files)} file(s), {len(results)} with issues")
    return 0 if not results else 1


if __name__ == "__main__":
    raise SystemExit(main())
