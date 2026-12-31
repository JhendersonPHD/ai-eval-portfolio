#!/usr/bin/env python3
"""Markdown table lint: column-count symmetry + pipe escaping (stdlib).

Scans Markdown files (or directories, recursively) for GFM tables: a
header row followed by a separator row of ``---``/``:---`` cells. Checks:
every body row has the same number of cells as the header; the separator
row matches the header count and contains only dashes/colons; unescaped
pipes inside inline code spans (GFM still splits there — escape as
``\\|``). Splitting respects ``\\|`` escapes and code spans. Fenced code
blocks and frontmatter are skipped.

Usage:
    python3 tools/md_table_lint.py docs/ case-studies/*.md [--json]
Exit 0 clean, 1 findings, 2 bad input.
"""
import argparse
import json
import re
import sys
from pathlib import Path
_SEP_CELL = re.compile(r"^:?-{1,}:?$")


def _split_row(line):
    """Split a table row on unescaped pipes outside code spans.

    Returns (cells, code_pipes): cells are raw cell strings (outer pipes
    stripped); code_pipes counts unescaped pipes inside backtick spans.
    """
    cells, current, in_code, code_pipes = [], [], False, 0
    i = 0
    while i < len(line):
        ch = line[i]
        if ch == "\\" and i + 1 < len(line) and line[i + 1] == "|":
            current.append("|")
            i += 2
            continue
        if ch == "`":
            in_code = not in_code
            current.append(ch)
            i += 1
            continue
        if ch == "|" and not in_code:
            cells.append("".join(current))
            current = []
            i += 1
            continue
        if ch == "|" and in_code:
            code_pipes += 1
            current.append(ch)
            i += 1
            continue
        current.append(ch)
        i += 1
    cells.append("".join(current))
    # Drop the empty edge cells produced by leading/trailing pipes.
    if cells and cells[0].strip() == "":
        cells.pop(0)
    if cells and cells[-1].strip() == "":
        cells.pop()
    return [c.strip() for c in cells], code_pipes


def _is_table_row(line):
    return "|" in line and line.strip().startswith("|") or (
        "|" in line and line.strip().endswith("|"))


def lint_text(text, source="<text>"):
    """Return list of {source, line, kind, detail} findings for one document."""
    findings = []
    in_fence = False
    in_frontmatter = text.startswith("---\n") or text.startswith("---\r\n")
    lines = text.splitlines()
    i = 0
    if in_frontmatter:
        i = 1
        while i < len(lines) and lines[i].strip() != "---":
            i += 1
        i += 1  # skip closing ---
    while i < len(lines):
        line = lines[i]
        if line.lstrip().startswith(("```", "~~~")):
            in_fence = not in_fence
            i += 1
            continue
        if in_fence or not _is_table_row(line):
            i += 1
            continue
        # Candidate header: next line must be a separator row.
        if i + 1 >= len(lines) or not _is_table_row(lines[i + 1]):
            i += 1
            continue
        header_cells, code_pipes = _split_row(line)
        if code_pipes:
            findings.append({"source": source, "line": i + 1, "kind": "code_pipe",
                             "detail": f"{code_pipes} unescaped pipe(s) in code span"})
        sep_cells, _ = _split_row(lines[i + 1])
        if len(sep_cells) != len(header_cells) or not all(_SEP_CELL.match(c) for c in sep_cells):
            findings.append({"source": source, "line": i + 2, "kind": "separator",
                             "detail": f"separator has {len(sep_cells)} cell(s), header has "
                                       f"{len(header_cells)} or non-dash cell"})
        j = i + 2
        while j < len(lines) and _is_table_row(lines[j]) and not lines[j].lstrip().startswith(("```", "~~~")):
            if j + 1 < len(lines) and _is_table_row(lines[j + 1]):
                _sep, _ = _split_row(lines[j + 1])
                if _sep and all(_SEP_CELL.match(c) for c in _sep):
                    break  # next header row, not a body row
            cells, code_pipes = _split_row(lines[j])
            if len(cells) != len(header_cells):
                findings.append({"source": source, "line": j + 1, "kind": "column_count",
                                 "detail": f"row has {len(cells)} cell(s), header has "
                                           f"{len(header_cells)}"})
            if code_pipes:
                findings.append({"source": source, "line": j + 1, "kind": "code_pipe",
                                 "detail": f"{code_pipes} unescaped pipe(s) in code span"})
            j += 1
        i = j
    return findings


def collect_paths(targets):
    """Expand files/directories to a sorted, deduplicated list of .md paths."""
    paths = []
    for target in targets:
        path = Path(target)
        if path.is_dir():
            paths.extend(sorted(path.rglob("*.md")))
        elif path.suffix == ".md":
            paths.append(path)
        else:
            raise ValueError(f"not a .md file or directory: {target}")
    return sorted(set(paths))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("targets", nargs="+", help="Markdown files or directories")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    try:
        paths = collect_paths(args.targets)
        findings = []
        for path in paths:
            findings.extend(lint_text(path.read_text(), source=str(path)))
    except (OSError, ValueError) as exc:
        print(f"md_table_lint: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(findings, indent=2))
    else:
        for f in findings:
            print(f"{f['source']}:{f['line']}: {f['kind']}: {f['detail']}")
        print(f"{len(findings)} finding(s) across {len(paths)} file(s)")
    return 1 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
