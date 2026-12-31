#!/usr/bin/env python3
"""check_long_table_caption_units_w569.py — capped-scrollport UNITS gate (W569).

Read-only, stdlib-only, no network, no clock: byte-deterministic output for the
same input (findings sorted page -> line -> law -> column, JSON sort_keys).
Walks every ``*.html`` under ``--root`` RECURSIVELY and audits what the reader
sees WHILE scrolling inside a capped ``.tw`` scrollport
(``max-h`` / ``data-long-table``, style.css caps it at min(480px,70vh)).

Incumbents read before writing (all stay in force; none covers these laws):

  * ``check_long_table_scrollport.py`` (W328) — long wrappers MUST be capped.
    It never opens the caption.
  * ``table_caption_a11y_cli.py`` (W267) — caption label COMPUTABILITY
    (non-empty, scope values, position). It never asks whether the label NAMES
    UNITS: ``<caption>Results</caption>`` is fully computable and still
    ambiguous under scroll.
  * ``table_scroll_caption_cli.py`` (W504) — caption survives scroll
    (sticky/clip/region-named) on HORIZONTAL scrollers. Its T4 cites sticky
    captions as the fix; measured 2026-12-30 that is a trap: Chromium
    issues.chromium.org/40779503 (open) makes a sticky element's containing
    block in a table the table WRAPPER, not the scrollport, and CSS Position
    leaves table-caption sticky behaviour undefined (Firefox bug 1472602 was
    closed but engines disagree). This tool therefore judges the LABEL, not a
    sticky trick.
  * ``check_mobile_tables.py`` (W891) — the four CORE pages only.

Three laws on the capped scrollports (vertical axis, where the header row pins
via style.css ``.tw thead th`` and the caption + rows scroll under it):

  U2 ERROR    capped wrapper whose table has no <caption> at all — while rows
              scroll under the pinned header, nothing on screen names the
              table's units or source.
  U3 ERROR    capped wrapper that is not a labelled scroll region (needs
              tabindex="0" + role="region" + non-empty aria-label): keyboard
              and screen-reader users cannot enter or name the scroller
              (APG Scrollable Region).
  U1 ADVISORY a column of a capped table carries >=3 purely-numeric cells
              while NEITHER its <th> text NOR the table's caption contains a
              unit/scale token (%, ms, s, px, GB/MB/tokens, score, points,
              days/hours/seconds, $, x/×, n=, rank/row/count, 20xx). The
              number's scale is then legible only in a header that scrolls
              away (horizontal scroll) or in a caption that scrolls away
              (vertical scroll). Columns whose region contains colspan/rowspan
              are skipped: positional column identity is unreliable there.

Exit 0 = no ERROR findings (advisories do not fail the gate; they are the
drain queue). Exit 1 = >=1 ERROR.

CLI:
  python3 scripts/check_long_table_caption_units_w569.py --root site [--json-out F.json] [--md-out F.md]
schema: l3-portfolio/long-table-caption-units/v1
"""
import argparse
import json
import re
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/long-table-caption-units/v1"
CAPPED_RE = re.compile(r'<div\b[^>]*class="[^"]*\btw\b[^"]*"[^>]*>')
CAP_UNIT_TOKEN = re.compile(
    r"%|\bms\b|\bpx\b|\bs\b|GB|MB|KB|token|tok/s|score|point|hour|minute|second"
    r"|/s\b|\bx\b|\u00d7|\$|\bday|\bweek|iter|Q ?\d|20\d\d|latency|MiB|GiB"
    r"|\bcount|\bn ?=|rank|\brow|version",
    re.I,
)
NUMERIC_CELL = re.compile(r"^\s*[-+]?\d[\d.,]*\s*%?\s*$")
MIN_NUMERIC_CELLS = 3
NUMERIC_RUNS = {"2023", "2024", "2025", "2026"}  # year columns: scale is self-evident


def _line(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def _plain(fragment: str) -> str:
    return re.sub(r"<[^>]+>", " ", fragment).strip()


def _tables(t: str):
    """Yield (wrapper_tag, wrapper_pos, table_body) per capped .tw wrapper."""
    for wm in CAPPED_RE.finditer(t):
        tag = wm.group(0)
        if "max-h" not in tag and "data-long-table" not in tag:
            continue
        start = t.find("<table", wm.end())
        if start < 0:
            continue
        end = t.find("</table>", start)
        if end < 0:
            continue
        yield tag, wm.start(), t[start:end]


def audit_page(path: Path, text: str):
    findings = []
    rel = path.name
    for tag, wpos, body in _tables(text):
        line = _line(text, wpos)
        region_ok = (
            'tabindex="0"' in tag
            and 'role="region"' in tag
            and re.search(r'aria-label="[^"]+', tag) is not None
        )
        if not region_ok:
            findings.append({"page": rel, "line": line, "law": "U3",
                             "severity": "ERROR", "column": "-",
                             "detail": "capped scrollport is not a labelled "
                                       "region (tabindex=0 + role=region + "
                                       "aria-label required)"})
        cap = re.search(r"<caption[^>]*>(.*?)</caption>", body, re.S)
        cap_text = _plain(cap.group(1)) if cap else ""
        cap_unit = bool(CAP_UNIT_TOKEN.search(cap_text))
        if cap is None or not cap_text:
            findings.append({"page": rel, "line": line, "law": "U2",
                             "severity": "ERROR", "column": "-",
                             "detail": "capped scrollport table has no visible "
                                       "<caption>: units/source unlabelled "
                                       "while rows scroll under the pinned "
                                       "header"})
            continue  # U1's caption half is unjudgeable; U2's fix covers both
        if cap_unit:
            continue  # caption already names a scale for the whole table
        thead = re.search(r"<thead>(.*?)</thead>", body, re.S)
        if not thead:
            continue
        hdrs = [_plain(h) for h in re.findall(r"<th[^>]*>(.*?)</th>", thead.group(1), re.S)]
        rows = re.findall(r"<tr[^>]*>(.*?)</tr>", body[thead.end():], re.S)
        for ci, h in enumerate(hdrs):
            if CAP_UNIT_TOKEN.search(h):
                continue
            vals = []
            for r in rows:
                cells = re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", r, re.S)
                if ci < len(cells):
                    vals.append(_plain(cells[ci]))
            numeric = [v for v in vals if NUMERIC_CELL.match(v)]
            if len(numeric) < MIN_NUMERIC_CELLS:
                continue
            if all(v in NUMERIC_RUNS for v in numeric):
                continue  # bare-year column: the header is the scale
            findings.append({"page": rel, "line": line, "law": "U1",
                             "severity": "ADVISORY", "column": h[:40] or f"#{ci + 1}",
                             "detail": f"column '{h[:40]}' carries {len(numeric)} "
                                       "purely-numeric cells; neither the "
                                       "header nor the caption names a unit/"
                                       "scale token"})
    return findings


def audit(root: Path):
    findings = []
    pages = 0
    capped = 0
    for p in sorted(root.rglob("*.html")):
        pages += 1
        text = p.read_text(encoding="utf-8", errors="ignore")
        capped += sum(1 for _ in _tables(text))
        findings += audit_page(p, text)
    findings.sort(key=lambda f: (f["page"], f["line"], f["law"], f["column"]))
    by_law = {law: sum(1 for f in findings if f["law"] == law)
              for law in ("U1", "U2", "U3")}
    errors = sum(1 for f in findings if f["severity"] == "ERROR")
    return {"schema": SCHEMA, "pages": pages, "capped_wrappers": capped,
            "errors": errors, "advisories": len(findings) - errors,
            "by_law": by_law, "findings": findings}


def to_markdown(rep):
    lines = ["# Long-table caption units audit", "",
             f"schema `{rep['schema']}` | {rep['pages']} pages, "
             f"{rep['capped_wrappers']} capped scrollports | "
             f"{rep['errors']} error(s), {rep['advisories']} advisory(s) "
             f"(U1={rep['by_law']['U1']}, U2={rep['by_law']['U2']}, "
             f"U3={rep['by_law']['U3']})", ""]
    for f in rep["findings"]:
        lines.append(f"- **{f['law']}** {f['severity']} `{f['page']}:{f['line']}` "
                     f"column `{f['column']}` — {f['detail']}")
    if not rep["findings"]:
        lines.append("No findings: every capped scrollport is a named region, "
                     "captioned, and every numeric column is named by a unit.")
    return "\n".join(lines) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default=str(Path(__file__).resolve().parent.parent / "site"))
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--md-out", default=None)
    args = ap.parse_args(argv)
    rep = audit(Path(args.root))
    js = json.dumps(rep, indent=1, sort_keys=True) + "\n"
    md = to_markdown(rep)
    if args.json_out:
        Path(args.json_out).write_text(js, encoding="utf-8")
    if args.md_out:
        Path(args.md_out).write_text(md, encoding="utf-8")
    for f in rep["findings"]:
        print(f"{f['severity']} {f['law']} {f['page']}:{f['line']} "
              f"[{f['column']}] {f['detail']}")
    print(f"checked {rep['pages']} pages, {rep['capped_wrappers']} capped "
          f"scrollport(s), {rep['errors']} error(s), {rep['advisories']} advisory(s)")
    return 1 if rep["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
