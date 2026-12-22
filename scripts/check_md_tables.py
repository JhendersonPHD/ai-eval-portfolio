#!/usr/bin/env python3
"""check_md_tables.py — Markdown pipe-table column-count & header linter for
ai-eval-portfolio (et6 wave 295).

Laws (GitHub Flavored Markdown / cmark-gfm table extension —
deepwiki.com/github/cmark-gfm + markdific.com/docs/markdown/tables):
  * A table starts at a HEADER row: a line with >=1 UNESCAPED pipe whose
    NEXT line is a delimiter candidate. A header with no delimiter row is
    plain paragraph text — not a violation.
  * ESCAPED-pipe law: a pipe is a cell separator only when preceded by an
    EVEN number of backslashes (``\\|`` = literal backslash + separator;
    ``\\||`` = separator + escaped pipe inside the cell... pinned by tests).
    Cell values unescape ``\\|`` -> ``|``.
  * DELIMITER row: >=1 cell, every cell matches ``^:?-+:?$`` after strip
    (alignment colons allowed). Pipe-less ``---`` is ONE cell, so it only
    matches a single-column header.
  * COLUMN-COUNT law: every body row of a table must have the same cell
    count as the header, else ``column_mismatch`` (line = the offending
    row). The delimiter row itself must match the header count, else
    ``delimiter_mismatch``.
  * A table ENDS at a blank line, a fence line, or a line without an
    unescaped pipe. Rows inside fenced code blocks are never tables
    (single-level ``` / ~~~ toggle grammar, w290 law).
  * Empty header cells are legal (``| | |`` is a valid 2-column header).

Violation kinds (each ``{file, line, kind, detail}``, sorted by
``(file, line, kind)``; line = 1-based):
    column_mismatch     (body row cell count != header cell count)
    delimiter_mismatch  (delimiter row cell count != header cell count)
    read_error          (unreadable file)

Exit codes: 0 = clean, 2 = violations, 1 = bad --root.

CLI:
    --root PATH     Markdown root (default: portfolio repo root)
    --json          print the JSON payload
                    {root, includes, excludes, files, tables, rows,
                     violations, by_kind}
    --include GLOB  repeatable; scan only root-relative paths matching this
                    fnmatch glob (``*`` crosses ``/``)
    --exclude GLOB  repeatable; drop root-relative paths matching this glob

Importable API: ``split_cells(line)``, ``is_delimiter_row(line)``,
``scan_text(text, fname)``, ``scan(root, includes, excludes)``.
Stdlib-only, read-only, deterministic, CWD-independent. No git, no network.
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO = Path(__file__).resolve().parents[1]  # portfolio root

_DELIM_CELL_RE = re.compile(r"^:?-+:?$")
_FENCE_RE = re.compile(r"^ {0,3}(```+|~~~+)")


def _ends_unescaped_pipe(s: str) -> bool:
    """True when the final char is ``|`` preceded by an even backslash run."""
    if not s.endswith("|"):
        return False
    j = len(s) - 2
    bs = 0
    while j >= 0 and s[j] == "\\":
        bs += 1
        j -= 1
    return bs % 2 == 0


def split_cells(line: str) -> Optional[List[str]]:
    """Cell values of a pipe row, or None when the row has no unescaped pipe.

    Even-backslash law: a ``|`` is a separator only when preceded by an EVEN
    number of backslashes; ``\\|`` (odd run) is a literal ``|`` INSIDE the
    cell; a ``\\\\`` run contributes ``\\`` to the cell (GFM escapes).
    Leading and/or trailing UNESCAPED edge pipes are not cells (each side
    independently: ``| a | b`` and ``a | b |`` are both 2 cells).
    """
    s = line.strip()
    parts: List[str] = []
    buf: List[str] = []
    seps = 0
    i = 0
    n = len(s)
    while i < n:
        ch = s[i]
        if ch == "\\":
            j = i
            while j < n and s[j] == "\\":
                j += 1
            bs = j - i
            if j < n and s[j] == "|" and bs % 2 == 1:
                buf.append("\\" * ((bs - 1) // 2) + "|")
                i = j + 1
            else:
                buf.append("\\" * (bs // 2))
                i = j
            continue
        if ch == "|":
            parts.append("".join(buf))
            buf = []
            seps += 1
            i += 1
            continue
        buf.append(ch)
        i += 1
    parts.append("".join(buf))
    if seps == 0:
        return None
    # GFM edge law: unescaped leading/trailing pipes are not cells
    if s.startswith("|") and parts and parts[0].strip() == "":
        parts = parts[1:]
    if _ends_unescaped_pipe(s) and parts and parts[-1].strip() == "":
        parts = parts[:-1]
    return [p.strip() for p in parts]


def _delimiter_cells(line: str) -> Optional[List[str]]:
    """Delimiter-candidate cells, or None when not delimiter-shaped.

    A pipe-less row matching ``^:?-+:?$`` is a ONE-cell delimiter row (it
    matches a single-column header only; a multi-column header gets
    ``delimiter_mismatch``).
    """
    cells = split_cells(line)
    if cells is not None:
        if all(_DELIM_CELL_RE.match(c) for c in cells):
            return cells
        return None
    s = line.strip()
    if _DELIM_CELL_RE.match(s):
        return [s]
    return None


def is_delimiter_row(line: str) -> bool:
    """True when the line is a GFM delimiter row (>=1 cell, all ``:?-+:?``)."""
    return bool(_delimiter_cells(line))


def _fence_toggle(line: str) -> bool:
    return bool(_FENCE_RE.match(line))


def scan_text(text: str, fname: str) -> Tuple[List[Dict[str, Any]], int, int]:
    """Scan one Markdown document; return (violations, tables, rows).

    ``tables`` counts detected header+delimiter pairs; ``rows`` counts body
    rows checked against the column-count law.
    """
    violations: List[Dict[str, Any]] = []
    lines = text.splitlines()
    tables = 0
    rows = 0
    in_fence = False
    i = 0
    n = len(lines)

    def viol(line: int, kind: str, detail: str) -> None:
        violations.append({"file": fname, "line": line, "kind": kind,
                           "detail": detail})

    while i < n:
        line = lines[i]
        if _fence_toggle(line):
            in_fence = not in_fence
            i += 1
            continue
        if in_fence:
            i += 1
            continue
        cells = split_cells(line)
        if cells is None or i + 1 >= n:
            i += 1
            continue
        delim = _delimiter_cells(lines[i + 1])
        if delim is None:
            i += 1
            continue
        # header + delimiter detected
        tables += 1
        hcount = len(cells)
        if len(delim) != hcount:
            viol(i + 2, "delimiter_mismatch",
                 f"delimiter row has {len(delim)} cells, header has "
                 f"{hcount}: {line.strip()!r}")
        i += 2
        # body rows: contiguous pipe rows outside fences/blanks
        while i < n:
            bl = lines[i]
            if _fence_toggle(bl):
                break  # fence line ends the table (toggle handled by loop)
            if not bl.strip():
                break
            bcells = split_cells(bl)
            if bcells is None:
                break
            rows += 1
            if len(bcells) != hcount:
                viol(i + 1, "column_mismatch",
                     f"row has {len(bcells)} cells, header has {hcount}: "
                     f"{bl.strip()!r}")
            i += 1
    violations.sort(key=lambda v: (v["file"], v["line"], v["kind"]))
    return violations, tables, rows


def iter_files(
    root: Path,
    includes: Optional[List[str]] = None,
    excludes: Optional[List[str]] = None,
) -> List[Path]:
    """Non-hidden ``*.md`` files under ``root`` surviving include/exclude.

    ``includes``/``excludes``: fnmatch globs over root-relative POSIX paths
    (``*`` crosses ``/``); hidden directories are skipped (w290 law).
    Deterministic sorted order.
    """
    inc = includes or []
    exc = excludes or []
    out: List[Path] = []
    for p in sorted(root.rglob("*.md")):
        if not p.is_file():
            continue
        rel = p.relative_to(root).as_posix()
        if any(part.startswith(".") for part in p.relative_to(root).parts):
            continue
        if inc and not any(fnmatch.fnmatchcase(rel, g) for g in inc):
            continue
        if any(fnmatch.fnmatchcase(rel, g) for g in exc):
            continue
        out.append(p)
    return out


def scan(
    root: Path,
    includes: Optional[List[str]] = None,
    excludes: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Scan all Markdown files read-only; return the measurement dict."""
    files = iter_files(root, includes, excludes)
    violations: List[Dict[str, Any]] = []
    tables = 0
    rows = 0
    for fp in files:
        try:
            text = fp.read_text(encoding="utf-8", errors="replace")
        except OSError:
            rel = fp.relative_to(root).as_posix()
            violations.append({"file": rel, "line": 0, "kind": "read_error",
                               "detail": "unreadable file"})
            continue
        rel = fp.relative_to(root).as_posix()
        vs, t, r = scan_text(text, rel)
        violations.extend(vs)
        tables += t
        rows += r
    violations.sort(key=lambda v: (v["file"], v["line"], v["kind"]))
    vkind: Dict[str, int] = {}
    for v in violations:
        vkind[v["kind"]] = vkind.get(v["kind"], 0) + 1
    return {
        "root": str(root),
        "includes": list(includes or []),
        "excludes": list(excludes or []),
        "files": len(files),
        "tables": tables,
        "rows": rows,
        "violations": violations,
        "by_kind": dict(sorted(vkind.items())),
    }


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument(
        "--root", type=Path, default=REPO,
        help="Markdown root (default: portfolio repo root)",
    )
    ap.add_argument("--json", action="store_true", help="print the JSON payload")
    ap.add_argument(
        "--include", action="append", default=[], metavar="GLOB",
        help="repeatable; scan only root-relative paths matching this "
        "fnmatch glob (* crosses /)",
    )
    ap.add_argument(
        "--exclude", action="append", default=[], metavar="GLOB",
        help="repeatable; drop root-relative paths matching this fnmatch glob",
    )
    args = ap.parse_args(argv)
    if not args.root.is_dir():
        print(f"not a directory: {args.root}", file=sys.stderr)
        return 1
    result = scan(args.root, args.include, args.exclude)
    if args.json:
        print(json.dumps(result, indent=1))
    else:
        for v in result["violations"]:
            print(f"{v['file']}:{v['line']}: {v['kind']}: {v['detail']}")
        print(
            f"files={result['files']} tables={result['tables']} "
            f"rows={result['rows']} violations={len(result['violations'])} "
            f"by_kind={result['by_kind']}"
        )
    return 2 if result["violations"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
