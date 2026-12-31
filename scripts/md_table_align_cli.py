#!/usr/bin/env python3
"""md_table_align_cli.py — what the RENDERER does to a leaderboard table, and
whether its numbers are written so a reader can compare them (W494).

Schema ``l3-portfolio/md-table-align/v1``. Stdlib only, read-only, no clock, no
network, no randomness: byte-deterministic JSON and Markdown for the same input.

WHY THIS TOOL EXISTS (and why it is not a copy of the two table tools already in
this lane — both were read before writing, and both stay in force):

  * ``scripts/check_md_tables.py`` (W295) is the column-COUNT linter. It emits
    two undifferentiated kinds, ``column_mismatch`` and ``delimiter_mismatch``,
    and reports both at the same severity. GFM does not treat them alike. The
    spec is explicit about three different outcomes for the same shape of
    defect, and only one of them loses data:

        "The header row must match the delimiter row in the number of cells.
         If not, a table will not be recognized"
        "The remainder of the table's rows may vary in the number of cells.  If
         there are a number of cells fewer than the number of cells in the
         header row, empty cells are inserted.  If there are greater, the
         excess is ignored"

    So a short row is legal and padded (cosmetic), a long row silently
    DISCARDS cells (data loss), and a header/delimiter count disagreement
    destroys the table entirely — the whole block renders as a paragraph and
    every row in it stops being a table. W295 cannot tell you which of the
    three you have. This CLI grades them C2 / A1 / C1.

  * ``tools/check_table_unit_alignment.py`` (W206, schema
    ``l3-portfolio/table-unit-alignment/v1``) is the per-column UNIT gate: U1
    mixed time scales, U2 mixed storage scales, U3 percent/decimal mix, U4 unit
    convention drift, W1 row width, A1 column width, A2 table without
    delimiter. Every U law is about the UNIT TOKEN. None of them looks at how
    the digits themselves are written — how many decimal places, whether the
    thousands separator is applied consistently, whether a comma group is
    actually three digits — and none of them reads the delimiter row's
    alignment COLONS at all. Grepping ``scripts/`` and ``tools/`` for an
    auditor that parses ``:?-+:?`` for MEANING finds only W295's
    ``_DELIM_CELL_RE`` (which asks "is this delimiter-shaped?", never "what
    does it align?") and one table GENERATOR. Nothing in the lane answers:
    is this numeric column aligned the way its own table aligns numbers?

  The two boundaries are deliberate and non-overlapping. N1/N2/N3 judge BARE
  numeric cells only, because a unit-bearing column (``522.3 ms``) belongs to
  W206's U laws; the alignment laws L1/L2 judge any numeric-SHAPED cell
  (bare, percent, or number+unit), because alignment is a statement about the
  renderer, not about the value.

MEASUREMENT LAWS. Cell splitting, fence toggling and delimiter detection are
imported from ``check_md_tables`` rather than reimplemented, so the escaped-pipe
law (``\\|`` is content, an even backslash run before a pipe is a separator) and
the w290 fence law cannot drift between the two tools. A table starts at a
header row whose NEXT line is delimiter-shaped; it ends at a blank line, a
fence line, or a line with no unescaped pipe. Decoration is stripped before
classification: wrapping ``**``/``*``/`` `` `` pairs, outermost first, so
``**`370.6 tok/s`**`` classifies like ``370.6 tok/s``.

ERROR laws (rc 1):
  C1 delimiter_count_mismatch  header and delimiter cell counts differ. GFM:
                               "a table will not be recognized" — the block
                               renders as a paragraph, so every row in it
                               stops being table data. The block's column laws
                               are NOT judged, because there are no columns.
  C2 row_overflow_dropped      a body row has MORE cells than the header. GFM:
                               "the excess is ignored" — the trailing cells
                               are silently discarded at render time.
  N1 decimal_drift             a bare-numeric column mixes decimal-place
                               counts (``0.1500`` beside ``0.5``; ``66.7%``
                               beside ``100%``). The column cannot be scanned
                               vertically because the digits do not line up.
  N2 grouping_drift            the SAME column groups some of its 4+ digit
                               values and leaves equally large ones bare
                               (``1,055.5`` beside ``1296.8``). Grouping is
                               magnitude-dependent, so a column that groups
                               nothing (raw byte dumps) and one that groups
                               everything are both consistent house style and
                               never fire — only the intra-column contradiction
                               does, because equal magnitudes then render at
                               different widths.
  N3 malformed_grouping        a bare-numeric value carries exactly one comma
                               whose group is not 3 digits (``1,05``). A value
                               with MORE than one comma is a tuple
                               (``0,90,320,630``), not a grouped number, and is
                               classified TEXT — never judged here.
  L1 numeric_center_aligned    a numeric-shaped column declares ``:---:``.
                               Centred digits do not align on the decimal
                               point, which is the only reason to align a
                               number at all.
  L2 numeric_alignment_split   a table right-aligns at least one numeric
                               column while another numeric column in the SAME
                               table is left or default. The table contradicts
                               itself about how numbers are read.
                               Default-left is NOT a finding on its own — 796
                               of the live corpus's 1196 numeric columns are
                               default-left, so that is the house style, not a
                               defect. Only the intra-table split is.

ADVISORY laws (never move rc unless ``--strict-advisories``):
  A1 row_underflow_padded      a body row has FEWER cells than the header. GFM
                               inserts empty cells: legal, nothing is lost, but
                               the row renders as though it had data in a
                               column it never filled.
  A2 right_on_nondigit         a column with no digit in ANY cell declares
                               ``---:``. Right alignment is a numeric
                               affordance; on prose it is noise.
  A3 sign_convention_drift     a bare-numeric column where some values carry an
                               explicit ``+``/``-`` and others carry none. A
                               reader scanning for a leading minus misses the
                               unsigned positives.

A judged column needs at least 2 participating cells. Exit codes: 0 clean,
1 any ERROR (or any advisory under ``--strict-advisories``), 2 input law (no
input, root not a directory, zero Markdown files, bad ``--max-examples``, an
output path inside the scanned root).

Usage:
  md_table_align_cli.py [--root DIR] [--include GLOB]... [--exclude GLOB]...
                        [--json] [--json-out PATH] [--md-out PATH]
                        [--max-examples N] [--strict-advisories] [--quiet]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

# Cell splitting, fence law and delimiter detection are the W295 laws; importing
# them keeps the two tools from drifting apart (sibling-import precedent:
# check_button_type_attr.py imports check_srcset_width_audit).
from check_md_tables import (  # noqa: E402
    _delimiter_cells,
    _fence_toggle,
    iter_files,
    split_cells,
)

SCHEMA = "l3-portfolio/md-table-align/v1"
TOOL_NAME = "scripts/md_table_align_cli.py"

ERROR_LAWS = (
    "C1_delimiter_count_mismatch",
    "C2_row_overflow_dropped",
    "N1_decimal_drift",
    "N2_grouping_drift",
    "N3_malformed_grouping",
    "L1_numeric_center_aligned",
    "L2_numeric_alignment_split",
)
ADVISORY_LAWS = (
    "A1_row_underflow_padded",
    "A2_right_on_nondigit",
    "A3_sign_convention_drift",
)

# A bare numeric cell: optional sign, digit-led integer part that may carry
# comma groups, optional fraction, optional percent suffix. Nothing else — no
# spaces, no unit token, no thousands separator other than a comma.
_BARE_RE = re.compile(r"^([-+]?)(\d[\d,]*)(?:\.(\d+))?(%?)$")
# A numeric-SHAPED cell: bare, percent, or number followed by a unit-ish token.
# Used by the alignment laws only, which care about the renderer, not the value.
_SHAPED_RE = re.compile(r"^[-+]?\d[\d,]*(?:\.\d+)?\s*(?:%|[A-Za-z][A-Za-z/]*)?$")
# The one separator token whose group must be 3 digits, per SI/ISO 80000-1
# convention (a thousands group is a triplet; 1,05 is a typo, not a number).
_GROUP_LEN = 3


def _strip_decoration(cell: str) -> str:
    """Trim whitespace, then unwrap ``**``/``*``/backtick pairs, outermost first."""
    t = cell.strip()
    for _ in range(4):
        if len(t) >= 4 and t.startswith("**") and t.endswith("**"):
            t = t[2:-2].strip()
            continue
        if len(t) >= 2 and t.startswith("`") and t.endswith("`"):
            t = t[1:-1].strip()
            continue
        if len(t) >= 2 and t.startswith("*") and t.endswith("*"):
            t = t[1:-1].strip()
            continue
        break
    return t


def _alignment(delimiter_cell: str) -> str:
    """GFM alignment of one delimiter cell: center | right | left | default."""
    c = delimiter_cell.strip()
    lead = c.startswith(":")
    trail = c.endswith(":")
    if lead and trail:
        return "center"
    if trail:
        return "right"
    if lead:
        return "left"
    return "default"


def _bare_parts(text: str) -> Optional[Dict[str, Any]]:
    """Parse a bare numeric cell, or None when it is not one.

    Returns ``{sign, int, frac, pct, decimals, grouped, group_ok}``. A value
    with more than one comma is a tuple (``0,90,320,630``), not a grouped
    number, and is refused here so the N laws never judge coordinates.
    """
    m = _BARE_RE.match(text)
    if not m:
        return None
    sign, ipart, frac, pct = m.groups()
    if ipart.count(",") > 1:
        return None
    decimals = len(frac) if frac else 0
    grouped = "," in ipart
    group_ok = True
    if grouped:
        head, tail = ipart.split(",")
        group_ok = bool(head) and len(tail) == _GROUP_LEN
    return {
        "sign": sign,
        "int": ipart,
        "frac": frac or "",
        "pct": pct,
        "decimals": decimals,
        "grouped": grouped,
        "group_ok": group_ok,
    }


def _is_shaped(text: str) -> bool:
    return bool(_SHAPED_RE.match(text))


def _finding(
    rel: str,
    line: int,
    col: int,
    header: str,
    law: str,
    detail: str,
) -> Dict[str, Any]:
    return {
        "file": rel,
        "line": line,
        "column_index": col,
        "header": header,
        "law": law,
        "detail": detail,
    }


def _indent(line: str) -> int:
    """Leading whitespace width, tab = 4. GFM permits a table to be indented up
    to 3 spaces; a line indented by 4 or more is an indented code block, not a
    table row, and is never judged."""
    w = 0
    for ch in line:
        if ch == " ":
            w += 1
        elif ch == "\t":
            w += 4
        else:
            break
    return w


def scan_text(text: str, rel: str) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], Dict[str, int]]:
    """Judge one Markdown document. Returns (errors, advisories, census)."""
    errors: List[Dict[str, Any]] = []
    advisories: List[Dict[str, Any]] = []
    census = {"tables": 0, "rows": 0, "columns": 0,
              "numeric_columns": 0, "bare_numeric_columns": 0}
    lines = text.splitlines()
    n = len(lines)
    in_fence = False
    i = 0
    while i < n:
        line = lines[i]
        if _fence_toggle(line):
            in_fence = not in_fence
            i += 1
            continue
        if in_fence:
            i += 1
            continue
        header = split_cells(line)
        if header is None or i + 1 >= n or _indent(line) > 3:
            i += 1
            continue
        delim = _delimiter_cells(lines[i + 1])
        if delim is None:
            i += 1
            continue
        # A table starts here.
        census["tables"] += 1
        table_line = i + 1  # 1-based header line
        hcount = len(header)
        census["columns"] += hcount
        if len(delim) != hcount:
            errors.append(_finding(
                rel, i + 2, -1, "", "C1_delimiter_count_mismatch",
                f"header has {hcount} cell(s) but the delimiter row has "
                f"{len(delim)}: GFM does not recognize the block as a table, "
                f"so all of its rows render as paragraph text"))
            # No columns exist to judge: the block is not a table. Skip the
            # body entirely rather than report column laws for a paragraph.
            i += 2
            while i < n:
                bl = lines[i]
                if _fence_toggle(bl) or not bl.strip() or split_cells(bl) is None:
                    break
                i += 1
            continue
        aligns = [_alignment(c) for c in delim]
        i += 2
        body: List[Tuple[int, List[str]]] = []
        while i < n:
            bl = lines[i]
            if _fence_toggle(bl) or not bl.strip():
                break
            cells = split_cells(bl)
            if cells is None:
                break
            census["rows"] += 1
            if len(cells) > hcount:
                errors.append(_finding(
                    rel, i + 1, -1, "", "C2_row_overflow_dropped",
                    f"row has {len(cells)} cell(s), header has {hcount}: GFM "
                    f"ignores the excess, so the trailing "
                    f"{len(cells) - hcount} cell(s) are discarded at render "
                    f"time: {bl.strip()!r}"))
            elif len(cells) < hcount:
                advisories.append(_finding(
                    rel, i + 1, -1, "", "A1_row_underflow_padded",
                    f"row has {len(cells)} cell(s), header has {hcount}: GFM "
                    f"inserts {hcount - len(cells)} empty cell(s) — legal, "
                    f"nothing is lost, but the row reads as though it filled a "
                    f"column it never did: {bl.strip()!r}"))
            body.append((i + 1, cells))
            i += 1
        if not body:
            continue
        # Per-column laws, over rows whose width matches the header. A row that
        # overflowed or underflowed cannot be mapped onto a column reliably, so
        # it is excluded here and already reported as C2/A1.
        full = [cells for _, cells in body if len(cells) == hcount]
        shaped_cols: List[Tuple[int, str, str]] = []
        for ci in range(hcount):
            name = header[ci]
            align = aligns[ci]
            values = [_strip_decoration(r[ci]) for r in full]
            if len(values) < 2:
                continue
            shaped = [v for v in values if _is_shaped(v)]
            if len(shaped) >= 2:
                census["numeric_columns"] += 1
                shaped_cols.append((ci, name, align))
                if align == "center":
                    errors.append(_finding(
                        rel, table_line, ci, name, "L1_numeric_center_aligned",
                        f"numeric column {name!r} declares "
                        f"{delim[ci].strip()!r} (centre): centred digits do not "
                        f"align on the decimal point, which is the only reason "
                        f"to align a number at all"))
            elif align == "right" and not any(
                ch.isdigit() for v in values for ch in v
            ):
                advisories.append(_finding(
                    rel, table_line, ci, name, "A2_right_on_nondigit",
                    f"column {name!r} declares {delim[ci].strip()!r} (right) "
                    f"but no cell in it contains a digit: right alignment is a "
                    f"numeric affordance, on prose it is noise"))
            bare = [(v, _bare_parts(v)) for v in values]
            bare = [(v, p) for v, p in bare if p is not None]
            if len(bare) < 2:
                continue
            census["bare_numeric_columns"] += 1
            for v, p in bare:
                if not p["group_ok"]:
                    errors.append(_finding(
                        rel, table_line, ci, name, "N3_malformed_grouping",
                        f"{v!r} carries one comma whose group is not "
                        f"{_GROUP_LEN} digits: a thousands group is a triplet, "
                        f"so this is a typo rather than a grouped number"))
            decimals = {p["decimals"] for _, p in bare}
            if len(decimals) > 1:
                errors.append(_finding(
                    rel, table_line, ci, name, "N1_decimal_drift",
                    f"column {name!r} mixes decimal-place counts "
                    f"{sorted(decimals)} across {len(bare)} numeric cell(s), so "
                    f"the digits do not line up vertically and the column "
                    f"cannot be scanned: {[v for v, _ in bare][:6]}"))
            # Only values that REACH 4 integer digits are candidates for a
            # thousands separator, so only they can contradict each other. A
            # column that groups nothing (raw byte dumps: 10309, 18203) is a
            # consistent house style, and one that groups everything is
            # correct. Neither is drift. N2 fires only when the SAME column
            # groups some of its large values and leaves equally large ones
            # bare, because then equal magnitudes render at different widths.
            big = [(v, p) for v, p in bare
                   if len(p["int"].replace(",", "")) >= 4]
            grouped_big = [v for v, p in big if p["grouped"]]
            plain_big = [v for v, p in big if not p["grouped"]]
            if grouped_big and plain_big:
                errors.append(_finding(
                    rel, table_line, ci, name, "N2_grouping_drift",
                    f"column {name!r} groups {len(grouped_big)} of its "
                    f"{len(big)} value(s) with 4+ integer digits and leaves "
                    f"{len(plain_big)} equally large ones bare, so equal "
                    f"magnitudes read at different widths -- grouped "
                    f"{grouped_big[:4]} vs bare {plain_big[:4]}"))
            signed = {bool(p["sign"]) for _, p in bare}
            if len(signed) > 1:
                advisories.append(_finding(
                    rel, table_line, ci, name, "A3_sign_convention_drift",
                    f"column {name!r} mixes explicitly signed and unsigned "
                    f"values across {len(bare)} numeric cell(s), so a reader "
                    f"scanning for a leading minus misses the positives: "
                    f"{[v for v, _ in bare][:6]}"))
        # L2 is a per-TABLE law: the table contradicts itself.
        if len(shaped_cols) >= 2:
            rights = [nm for _, nm, a in shaped_cols if a == "right"]
            if rights:
                for ci, nm, a in shaped_cols:
                    if a != "right":
                        errors.append(_finding(
                            rel, table_line, ci, nm,
                            "L2_numeric_alignment_split",
                            f"numeric column {nm!r} is {a}-aligned while the "
                            f"same table right-aligns {rights[:3]}: the table "
                            f"contradicts itself about how its numbers are read"))
    return errors, advisories, census


def _sort_key(f: Dict[str, Any]) -> Tuple[Any, ...]:
    return (f["file"], f["line"], f["column_index"], f["law"], f["detail"])


def scan(
    root: Path,
    includes: Optional[List[str]] = None,
    excludes: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Scan every Markdown file under ``root`` read-only."""
    files = iter_files(root, includes, excludes)
    errors: List[Dict[str, Any]] = []
    advisories: List[Dict[str, Any]] = []
    total = {"tables": 0, "rows": 0, "columns": 0,
             "numeric_columns": 0, "bare_numeric_columns": 0}
    for fp in files:
        rel = fp.relative_to(root).as_posix()
        try:
            text = fp.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        e, a, c = scan_text(text, rel)
        errors.extend(e)
        advisories.extend(a)
        for k, v in c.items():
            total[k] += v
    errors.sort(key=_sort_key)
    advisories.sort(key=_sort_key)
    by_law: Dict[str, int] = {}
    for f in errors + advisories:
        by_law[f["law"]] = by_law.get(f["law"], 0) + 1
    return {
        "schema": SCHEMA,
        "tool": TOOL_NAME,
        "root": str(root),
        "includes": list(includes or []),
        "excludes": list(excludes or []),
        "files": len(files),
        "census": {"files": len(files), **total},
        "errors": errors,
        "advisories": advisories,
        "by_law": dict(sorted(by_law.items())),
        "verdict": "findings" if errors else "clean",
    }


def _law_line(payload: Dict[str, Any]) -> str:
    counts = {law: 0 for law in ERROR_LAWS + ADVISORY_LAWS}
    for law, n in payload["by_law"].items():
        counts[law] = n
    parts = [f"{law.split('_', 1)[0]}: {counts[law]}" for law in ERROR_LAWS]
    parts += [f"{law.split('_', 1)[0]}: {counts[law]}" for law in ADVISORY_LAWS]
    return " · ".join(parts)


def render_md(payload: Dict[str, Any], max_examples: int) -> str:
    c = payload["census"]
    out: List[str] = []
    out.append(f"# Markdown leaderboard table alignment audit — `{payload['root']}`")
    out.append("")
    out.append(
        f"Schema `{SCHEMA}` · {c['files']} file(s) · {c['tables']} table(s) · "
        f"{c['rows']} row(s) · {c['columns']} column(s) · "
        f"{c['numeric_columns']} numeric-shaped column(s) · "
        f"{c['bare_numeric_columns']} bare-numeric column(s)"
    )
    out.append("")
    out.append(f"**Errors** — {_law_line(payload)}")
    out.append("")
    out.append(f"## ERROR ({len(payload['errors'])})")
    if not payload["errors"]:
        out.append("- none")
    for f in payload["errors"][:max_examples]:
        loc = f":{f['line']}" if f["line"] else ""
        out.append(
            f"- `{f['file']}{loc}` **{f['law']}** — {f['detail']}"
        )
    if len(payload["errors"]) > max_examples:
        out.append(f"- … {len(payload['errors']) - max_examples} more")
    out.append("")
    out.append(f"## ADVISORY ({len(payload['advisories'])})")
    if not payload["advisories"]:
        out.append("- none")
    for f in payload["advisories"][:max_examples]:
        loc = f":{f['line']}" if f["line"] else ""
        out.append(
            f"- `{f['file']}{loc}` **{f['law']}** — {f['detail']}"
        )
    if len(payload["advisories"]) > max_examples:
        out.append(f"- … {len(payload['advisories']) - max_examples} more")
    out.append("")
    return "\n".join(out)


def _write_atomic(path: Path, data: str) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(data, encoding="utf-8")
    tmp.replace(path)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=Path, default=SCRIPT_DIR.parent,
                    help="Markdown root (default: portfolio repo root)")
    ap.add_argument("--include", action="append", default=[], metavar="GLOB",
                    help="repeatable; scan only root-relative paths matching "
                         "this fnmatch glob (* crosses /)")
    ap.add_argument("--exclude", action="append", default=[], metavar="GLOB",
                    help="repeatable; drop root-relative paths matching this glob")
    ap.add_argument("--json", action="store_true", help="print the JSON envelope")
    ap.add_argument("--json-out", type=Path, metavar="PATH",
                    help="write the JSON envelope to PATH")
    ap.add_argument("--md-out", type=Path, metavar="PATH",
                    help="write the Markdown report to PATH")
    ap.add_argument("--max-examples", type=int, default=40, metavar="N",
                    help="findings listed per section in the Markdown report")
    ap.add_argument("--strict-advisories", action="store_true",
                    help="exit 1 when the only findings are advisories")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress the Markdown report on stdout")
    args = ap.parse_args(argv)

    root = args.root.resolve()
    if not root.is_dir():
        print(f"not a directory: {args.root}", file=sys.stderr)
        return 2
    if args.max_examples < 1:
        print("--max-examples must be >= 1", file=sys.stderr)
        return 2
    for out_path in (args.json_out, args.md_out):
        if out_path is None:
            continue
        resolved = out_path.resolve()
        if resolved == root or root in resolved.parents:
            print(f"output path inside the scanned root: {out_path}",
                  file=sys.stderr)
            return 2
    payload = scan(root, args.include, args.exclude)
    if payload["files"] == 0:
        print(f"no Markdown files under {root}", file=sys.stderr)
        return 2

    md = render_md(payload, args.max_examples)
    if args.json_out is not None:
        _write_atomic(args.json_out, json.dumps(payload, indent=2) + "\n")
    if args.md_out is not None:
        _write_atomic(args.md_out, md)
    if args.json:
        print(json.dumps(payload, indent=2))
    elif not args.quiet:
        print(md)

    if payload["errors"]:
        return 1
    if args.strict_advisories and payload["advisories"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
