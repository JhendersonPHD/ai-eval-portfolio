#!/usr/bin/env python3
"""check_table_unit_alignment.py — portfolio benchmark table unit-alignment checker (MD -> MD).

Schema l3-portfolio/table-unit-alignment/v1. Pure stdlib (argparse/json/os/re/sys),
zero deps, offline, byte-deterministic (no clock, no hostname, no randomness).

Reads Markdown result tables (GFM pipe tables) and judges, PER COLUMN:

  U1 mixed_time_scales      — a column mixes two or more time scales
                              (us | ms | s/sec/secs/seconds | min/mins/minutes).
                              `120 ms` next to `0.12 s` is the planted defect.
  U2 mixed_storage_scales   — a column mixes two or more storage scales
                              (b | kb | kib | mb | mib | gb | gib | tb | tib).
                              KB vs KiB are DIFFERENT scales because 1000 != 1024;
                              `512 MB` next to `1.1 GB` is the planted defect.
  U3 percent_decimal_mix    — a column mixes %-suffixed cells with bare numeric
                              cells (`87%` next to `0.87`).
  U4 unit_convention_drift  — a column mixes bare numerics with unit-bearing
                              cells and one side is a single-cell-or-smaller
                              minority (max(side) >= 2 and min(side) >= 1).
                              Fires only when U3 did NOT already name the column
                              (U3 subsumes the percent/decimal case).
  W1 row_width_drift        — a data row's cell count differs from the header's
                              cell count (short or long row).
  A1 column_width_drift     — ADVISORY (never moves rc): a judged column of 3+
                              cells whose display widths (code points of the
                              decoded, decoration-stripped cell text) span >= 4
                              AND more than a quarter of the column median width.
                              Cosmetic raggedness that usually betrays a U-law
                              cause; the U laws name the cause, A1 names the symptom.
  A2 table_without_delimiter — ADVISORY: a block of 2+ consecutive pipe-bearing
                              lines whose second line is not a GFM delimiter row,
                              so the block was never judged.

A judged column needs at least 2 cells whose kind is pct | num | unit; text
cells (`pass`, `fail`, `n/a`, em-dash) and empty cells never participate.

Measurement laws: cells are split on UNESCAPED pipes only (a pipe preceded by an
odd run of backslashes is literal content, W236 escape law read in reverse);
leading/trailing pipes are structural and dropped; `\\|` and `\\\\` decode inside
cells; wrapping backticks and asterisks are decoration and stripped before
classification (`**84.2%**` and `` `120 ms` `` classify like bare cells); unit
tokens match case-insensitively; a number may carry comma groupings
(`1,234.5`); scientific notation (`1e3`) is TEXT, not a number — documented,
not guessed.

Exit codes: 0 clean | 2 findings | 1 usage/IO error (fail-closed).

Usage:
  check_table_unit_alignment.py FILE... [--root DIR] [--json] [--md]
                                [--out PATH] [--quiet] [--title TEXT]

  --root DIR   every *.md file in DIR (sorted), appended to the FILE list
  --json       print the machine envelope
  --md         force the Markdown report even with --quiet
  --out PATH   write the Markdown report to PATH (atomic); with --json also
               write the envelope to the same stem with a .json suffix
  --quiet      suppress the Markdown report (JSON still prints with --json)
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys

SCHEMA = "l3-portfolio/table-unit-alignment/v1"
TOOL_NAME = "tools/check_table_unit_alignment.py"

FINDING_LAWS = (
    "U1_mixed_time_scales",
    "U2_mixed_storage_scales",
    "U3_percent_decimal_mix",
    "U4_unit_convention_drift",
    "W1_row_width_drift",
)
ADVISORY_LAWS = ("A1_column_width_drift", "A2_table_without_delimiter")

# unit token -> (family, scale). Case-insensitive at match time.
UNITS = {
    "\u00b5s": ("time", "us"), "us": ("time", "us"),
    "ms": ("time", "ms"),
    "s": ("time", "s"), "sec": ("time", "s"), "secs": ("time", "s"),
    "seconds": ("time", "s"),
    "min": ("time", "min"), "mins": ("time", "min"), "minutes": ("time", "min"),
    "b": ("storage", "b"),
    "kb": ("storage", "kb"), "kib": ("storage", "kib"),
    "mb": ("storage", "mb"), "mib": ("storage", "mib"),
    "gb": ("storage", "gb"), "gib": ("storage", "gib"),
    "tb": ("storage", "tb"), "tib": ("storage", "tib"),
}

_NUM = r"[-+]?[\d,]*\.?\d+"
_UNIT_ALT = "|".join(re.escape(t) for t in sorted(UNITS, key=len, reverse=True))
_UNIT_RE = re.compile(rf"({_NUM})\s*({_UNIT_ALT})$", re.IGNORECASE)
_PCT_RE = re.compile(rf"({_NUM})\s*%$")
_NUM_RE = re.compile(rf"^{_NUM}$")
_DELIM_CELL_RE = re.compile(r"^\s*:?-+:?\s*$")


def _strip_decorations(text: str) -> str:
    """Trim whitespace, then wrapping backticks, then wrapping asterisks."""
    t = text.strip()
    t = t.strip("`").strip()
    t = t.strip("*").strip()
    return t


def split_cells(line: str) -> list:
    """Split one pipe-table line into decoded cell texts.

    A pipe is a separator iff preceded by an EVEN run of backslashes. An odd run
    escapes the pipe into literal content. Leading/trailing structural pipes are
    dropped when the line is pipe-delimited on that side.
    """
    cells = []
    buf = []
    i = 0
    n = len(line)
    while i < n:
        ch = line[i]
        if ch == "\\":
            bs = 0
            while i < n and line[i] == "\\":
                bs += 1
                i += 1
            if i < n and line[i] == "|":
                if bs % 2 == 0:
                    buf.append("\\" * (bs // 2))
                    cells.append("".join(buf))
                    buf = []
                    i += 1
                else:
                    buf.append("\\" * ((bs - 1) // 2) + "|")
                    i += 1
            else:
                buf.append("\\" * bs)
            continue
        if ch == "|":
            cells.append("".join(buf))
            buf = []
            i += 1
            continue
        buf.append(ch)
        i += 1
    cells.append("".join(buf))
    if line.lstrip().startswith("|") and cells and not cells[0].strip():
        cells.pop(0)
    if line.rstrip().endswith("|") and cells and not cells[-1].strip():
        cells.pop()
    return cells


def _has_unescaped_pipe(line: str) -> bool:
    bs = 0
    for ch in line:
        if ch == "\\":
            bs += 1
        elif ch == "|":
            if bs % 2 == 0:
                return True
            bs = 0
        else:
            bs = 0
    return False


def _is_delim_row(cells: list) -> bool:
    return len(cells) >= 2 and all(_DELIM_CELL_RE.match(c) for c in cells)


def find_tables(lines: list):
    """Return (tables, stray_line_indices).

    tables: list of (header_line_index_0based, block_lines) where block_lines[0]
    is the header, [1] the delimiter row, [2:] the data rows. A block is a run of
    consecutive pipe-bearing lines. A block of 2+ lines whose second line is NOT a
    delimiter row is STRAY (A2 advisory): it looks like a table but was never judged.
    """
    tables = []
    stray = []
    i = 0
    n = len(lines)
    while i < n:
        if not _has_unescaped_pipe(lines[i]):
            i += 1
            continue
        j = i
        while j < n and _has_unescaped_pipe(lines[j]):
            j += 1
        block = lines[i:j]
        if len(block) >= 2:
            if _is_delim_row(split_cells(block[1])):
                tables.append((i, block))
            else:
                stray.append(i)
        i = j
    return tables, stray


def classify(cell: str) -> dict:
    """Classify one decoded cell: kind in pct | num | unit | text | empty."""
    t = _strip_decorations(cell)
    if not t:
        return {"kind": "empty", "text": ""}
    m = _PCT_RE.fullmatch(t)
    if m:
        return {"kind": "pct", "text": t, "value": _to_float(m.group(1))}
    m = _UNIT_RE.fullmatch(t)
    if m:
        token = m.group(2).lower()
        family, scale = UNITS[token]
        return {"kind": "unit", "text": t, "unit": token,
                "family": family, "scale": scale, "value": _to_float(m.group(1))}
    if _NUM_RE.match(t):
        return {"kind": "num", "text": t, "value": _to_float(t)}
    return {"kind": "text", "text": t}


def _to_float(num: str) -> float:
    return float(num.replace(",", ""))


def _median(xs: list) -> float:
    s = sorted(xs)
    n = len(s)
    if n == 0:
        return 0.0
    mid = n // 2
    if n % 2:
        return float(s[mid])
    return (s[mid - 1] + s[mid]) / 2.0


def _esc(s: str) -> str:
    return s.replace("|", "\\|")


def _sort_key(item: dict):
    return (item["file"], item["line"], item["column_index"], item["law"],
            item["detail"])


def audit(paths: list) -> dict:
    """Audit every file; return the machine envelope (schema SCHEMA)."""
    findings = []
    advisories = []
    tables = []
    columns_judged = 0
    for p in paths:
        with open(p, encoding="utf-8") as f:
            lines = f.read().splitlines()
        found, stray = find_tables(lines)
        for ln in stray:
            advisories.append({
                "law": "A2_table_without_delimiter", "file": p, "line": ln + 1,
                "column_index": -1, "column_label": "", "rows": [],
                "detail": "pipe block of 2+ lines has no GFM delimiter row; "
                          "block not judged",
            })
        for hdr_idx, block in found:
            header_cells = split_cells(block[0])
            ncols = len(header_cells)
            header = [_strip_decorations(c) for c in header_cells]
            rows = []
            for off in range(2, len(block)):
                ridx = hdr_idx + off
                rows.append((ridx, split_cells(block[off])))
            tables.append({
                "file": p, "header_line": hdr_idx + 1, "header": header,
                "columns": ncols, "data_rows": len(rows),
            })
            for ridx, cells in rows:
                if len(cells) != ncols:
                    findings.append({
                        "law": "W1_row_width_drift", "file": p, "line": ridx + 1,
                        "column_index": -1, "column_label": "",
                        "rows": [ridx + 1],
                        "detail": f"row has {len(cells)} cell(s); header has "
                                  f"{ncols}",
                    })
            colcells = {c: [] for c in range(ncols)}
            for ridx, cells in rows:
                for c in range(min(ncols, len(cells))):
                    k = classify(cells[c])
                    if k["kind"] != "empty":
                        colcells[c].append((ridx + 1, k))
            for c in range(ncols):
                judged = [(ln, k) for ln, k in colcells[c]
                          if k["kind"] in ("pct", "num", "unit")]
                if len(judged) < 2:
                    continue
                columns_judged += 1
                label = header[c] if c < len(header) else f"col{c}"
                _judge_column(findings, advisories, p, c, label, judged)
    findings.sort(key=_sort_key)
    advisories.sort(key=_sort_key)
    return {
        "schema": SCHEMA,
        "tool": TOOL_NAME,
        "files": list(paths),
        "tables": tables,
        "columns_judged": columns_judged,
        "findings": findings,
        "advisories": advisories,
        "counts": {
            "files": len(paths),
            "tables": len(tables),
            "columns_judged": columns_judged,
            "findings": len(findings),
            "advisories": len(advisories),
        },
    }


def _judge_column(findings: list, advisories: list, path: str, col: int,
                  label: str, judged: list) -> None:
    rows = sorted({ln for ln, _ in judged})

    def add(law: str, detail: str, hit_rows: list) -> None:
        findings.append({
            "law": law, "file": path, "line": judged[0][0],
            "column_index": col, "column_label": label,
            "rows": sorted(hit_rows), "detail": detail,
        })

    times = sorted({k["scale"] for _, k in judged if k.get("family") == "time"})
    if len(times) >= 2:
        hit = [ln for ln, k in judged if k.get("family") == "time"]
        add("U1_mixed_time_scales",
            f"mixes time scales {times} at rows {sorted(set(hit))}", hit)
    stor = sorted({k["scale"] for _, k in judged if k.get("family") == "storage"})
    if len(stor) >= 2:
        hit = [ln for ln, k in judged if k.get("family") == "storage"]
        add("U2_mixed_storage_scales",
            f"mixes storage scales {stor} at rows {sorted(set(hit))}", hit)
    pct_rows = [ln for ln, k in judged if k["kind"] == "pct"]
    num_rows = [ln for ln, k in judged if k["kind"] == "num"]
    u3 = bool(pct_rows) and bool(num_rows)
    if u3:
        add("U3_percent_decimal_mix",
            f"{len(pct_rows)} percent cell(s) vs {len(num_rows)} bare numeric "
            f"cell(s) at rows {sorted(set(pct_rows + num_rows))}",
            pct_rows + num_rows)
    unit_rows = [ln for ln, k in judged if k["kind"] in ("pct", "unit")]
    if not u3 and unit_rows and num_rows and \
            max(len(unit_rows), len(num_rows)) >= 2 and \
            min(len(unit_rows), len(num_rows)) >= 1:
        minority = num_rows if len(num_rows) < len(unit_rows) else unit_rows
        add("U4_unit_convention_drift",
            f"{len(unit_rows)} unit-bearing cell(s) vs {len(num_rows)} bare "
            f"cell(s); minority at rows {sorted(minority)}",
            minority)
    if len(judged) >= 3:
        widths = [len(k["text"]) for _, k in judged]
        spread = max(widths) - min(widths)
        med = _median(widths)
        if spread >= 4 and 4 * spread > med:
            advisories.append({
                "law": "A1_column_width_drift", "file": path,
                "line": judged[0][0], "column_index": col,
                "column_label": label, "rows": rows,
                "detail": f"cell display widths span {min(widths)}-"
                          f"{max(widths)} code points (spread {spread}, "
                          f"median {med:g})",
            })


def render_md(env: dict, title: str) -> str:
    out = []
    out.append(f"# {title}")
    out.append("")
    out.append(f"`{TOOL_NAME}` — schema `{SCHEMA}` — exit contract "
               "0 clean / 2 findings / 1 error")
    out.append("")
    c = env["counts"]
    out.append("## Summary")
    out.append("")
    out.append(f"- Files scanned: {c['files']}")
    out.append(f"- Tables found: {c['tables']} "
               f"({c['columns_judged']} columns judged)")
    out.append(f"- Findings: {c['findings']} | Advisories: {c['advisories']}")
    verdict = "PASS" if not c["findings"] else "FINDINGS"
    out.append(f"- Verdict: {verdict}")
    out.append("")
    out.append("## Findings")
    out.append("")
    if env["findings"]:
        out.append("| # | File | Line | Column | Law | Detail |")
        out.append("|---:|---|---:|---|---|---|")
        for i, f in enumerate(env["findings"], 1):
            col = f["column_label"] if f["column_index"] >= 0 else "\u2014"
            out.append(f"| {i} | {_esc(f['file'])} | {f['line']} | "
                       f"{_esc(col)} | {f['law']} | {_esc(f['detail'])} |")
    else:
        out.append("_No findings._")
    out.append("")
    out.append("## Advisories")
    out.append("")
    if env["advisories"]:
        out.append("| # | File | Line | Law | Detail |")
        out.append("|---:|---|---:|---|---|")
        for i, a in enumerate(env["advisories"], 1):
            out.append(f"| {i} | {_esc(a['file'])} | {a['line']} | "
                       f"{a['law']} | {_esc(a['detail'])} |")
    else:
        out.append("_No advisories._")
    out.append("")
    out.append("## Tables scanned")
    out.append("")
    if env["tables"]:
        out.append("| File | Header line | Columns | Data rows | Header |")
        out.append("|---|---:|---:|---:|---|")
        for t in env["tables"]:
            out.append(f"| {_esc(t['file'])} | {t['header_line']} | "
                       f"{t['columns']} | {t['data_rows']} | "
                       f"{_esc(', '.join(t['header']))} |")
    else:
        out.append("_No tables found._")
    out.append("")
    return "\n".join(out) + "\n"


def _write_atomic(path: str, text: str) -> None:
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, path)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        prog=TOOL_NAME,
        description="Portfolio benchmark table unit-alignment checker (MD -> MD).")
    ap.add_argument("files", nargs="*", help="Markdown files to audit")
    ap.add_argument("--root", action="append", default=[],
                    help="directory whose *.md files are audited (repeatable)")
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

    paths = list(args.files)
    for root in args.root:
        if not os.path.isdir(root):
            print(f"error: --root is not a directory: {root}", file=sys.stderr)
            return 1
        paths.extend(sorted(
            os.path.join(root, name) for name in os.listdir(root)
            if name.endswith(".md")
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
        env = audit(paths)
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    title = args.title or (
        f"Table Unit Alignment Audit \u2014 {os.path.basename(paths[0])}")
    md = render_md(env, title)
    payload = json.dumps(env, indent=2)

    if args.json:
        print(payload)
    if not args.quiet or args.md:
        print(md, end="")
    if args.out:
        _write_atomic(args.out, md)
        if args.json:
            stem, _ext = os.path.splitext(args.out)
            _write_atomic(stem + ".json", payload + "\n")

    return 2 if env["counts"]["findings"] else 0


if __name__ == "__main__":
    sys.exit(main())
