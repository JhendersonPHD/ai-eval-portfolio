#!/usr/bin/env python3
"""check_table_grid_semantics_cli.py — rowspan-aware table grid semantics.

Offline, stdlib-only, no clock: byte-deterministic Markdown + JSON for the
same input. Walks every *.html under the root RECURSIVELY, parses each
document into a small element tree with html.parser (script/style text can
never become markup), builds the WHATWG table ALGORITHM grid per table
(colspan/rowspan placement incl. browser clamping), and judges header->data
binding and span-integrity. Schema l3-portfolio/table-grid-semantics/v1.

DEDUP (read before writing; every sibling stays in force):
  * check_table_a11y.py (W341) is the regex PRESENCE gate, non-recursive.
  * table_caption_a11y_cli.py (W267) owns label + per-cell ATTRIBUTE laws:
    T1 unlabelled, T2 empty caption, T4 scope VALUE, T6 scope ABSENT, etc.
  * portfolio_table_header_cli.py (W285) owns SECTION structure: H1 thead
    without th, H2 unmarked header row, H3/H4 scope-vs-section placement,
    H6 headers= absent/non-th target, H7 section order; A2 sums colspan per
    row (rowspan-blind).
  * check_table_scroll_wrap.py (W199) only totals colspan per row for width.
  NO tool in the lane models the 2D grid. Four measured holes closed here:
  1. rowspan-blindness: a colspan sum agrees while the rendered grid does
     not (a rowspan silently shifts every later cell right; W285 A2 passes).
  2. binding: a <th scope=col> whose column has no data cell below it is
     announced as a header of NOTHING (axe th-has-data-cells, WCAG 1.3.1
     serious, dequeuniversity.com/rules/axe/4.13/th-has-data-cells;
     WebAIM). Neither W267 (attribute law) nor W285 (section law) checks
     what a scope actually binds.
  3. clamping: colspan=0/rowspan=0 is the old "extend to end" Netscape
     hack; the WHATWG parser maps 0 -> 1 and garbage -> 1, so the intended
     merge silently vanishes (html.spec table model; browserscap 50).
     W285 falls back to 1 internally and reports NOTHING.
  4. cross-table headers=: H6 checks id existence and th-ness only; a
     headers= pointing at a th of ANOTHER table resolves fine for H6 yet
     binds nothing (WHATWG: "the th elements that provide the headers for
     THIS cell"; AT scopes the reference to the table).

Laws (finding = exit-code-affecting):
  G1 th_no_data_cells     a th (explicit or implicit scope) in a table that
     has data cells whose scope range is EMPTY — the column/row it claims to
     head contains no cell at all (dead-ended by a rowspan shift, an
     out-of-range span clamp, or a header on a lone-cell row). Nothing any
     AT can bind to. Implicit scope per html.spec: FIRST row -> column-like
     (cells below); else first cell of its row -> row-like (siblings right);
     else the union of both.
  G2 span_invalid         colspan=/rowspan= present with a value outside
     1..50 after integer parse (0, "abc", valueless, >50): the browser's
     clamp rewrites the author's merge to something else.
  G3 rowspan_overrun      rowspan extends past the table's last row: clamped
     (html.spec: cells in the last column... clamped to the row group); the
     intended vertical merge is silently lost.
  G4 headers_cross_table  headers= token resolves to a th that lives in a
     DIFFERENT table than the referencing cell (existence/non-th is W285 H6,
     never re-reported here).
Advisories (rc-neutral census; --strict-advisories promotes):
  A1 presentational_exempt  role=presentation/none table waiving G1 (G2-G4
     stay active: markup correctness is waived by nothing, same doctrine as
     W285 A1).
  A2 span_census            per table: colspan/rowspan attribute counts —
     the subject pool for G2/G3 (this corpus: 0, so those laws are
     correct-by-construction until the overhaul authors spanned headers).
  A3 all_header_table       a data-less table (only th cells): G1 skipped,
     recorded so the binding census reconciles.
  A4 th_binds_only_headers  a th whose scope range holds only OTHER th cells
     (matrix pattern: first-row column labels over first-column row labels).
     Conformant per W3C H63 + html.spec 4.9.11 — a row-label th still
     RECEIVES its column header — so never a finding, but there is no
     explicit binding and the page leans on AT heuristics.

Exit codes: 0 clean / 1 findings / 2 InputLaw (bad root, zero *.html).
Determinism: files sorted, tables in document order, findings sorted by
(page, table, law, line, detail); sorted JSON keys; no clock, no network.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/table-grid-semantics/v1"
ERROR_LAWS = ("th_no_data_cells", "span_invalid", "rowspan_overrun",
              "headers_cross_table")
ADVISORY_LAWS = ("presentational_exempt", "span_census", "all_header_table",
                 "th_binds_only_headers")

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input",
        "link", "meta", "param", "source", "track", "wbr"}
# auto-close: on starting <tag>, pop open elements listed here
CLOSES = {
    "tr": {"td", "th"}, "td": {"td", "th"}, "th": {"td", "th"},
    "thead": {"td", "th", "tr", "thead", "tbody", "tfoot"},
    "tbody": {"td", "th", "tr", "thead", "tbody", "tfoot"},
    "tfoot": {"td", "th", "tr", "thead", "tbody", "tfoot"},
    "table": {"td", "th", "tr", "thead", "tbody", "tfoot", "caption",
              "colgroup", "col", "table"},
    "caption": {"td", "th"},
}
ROW_SECTIONS = {"thead", "tbody", "tfoot"}
NON_NEG_RE = re.compile(r"^[+-]?\d+$")


class El:
    __slots__ = ("tag", "attrs", "children", "parent", "line")

    def __init__(self, tag: str, attrs: Dict[str, Optional[str]],
                 parent: "El", line: int) -> None:
        self.tag = tag
        self.attrs = attrs
        self.children: List[El] = []
        self.parent = parent
        self.line = line


class _TreeBuilder(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = El("#doc", {}, None, 1)
        self.stack: List[El] = [self.root]

    def handle_starttag(self, tag: str,
                        attrs: List[Tuple[str, Optional[str]]]) -> None:
        close = CLOSES.get(tag)
        if close:
            while self.stack and self.stack[-1].tag in close:
                self.stack.pop()
        if tag == "html" and any(e.tag == "html" for e in self.stack):
            return  # stray duplicate <html> after auto-open
        ad: Dict[str, Optional[str]] = {}
        for k, v in attrs:
            ad.setdefault(k, v)
        node = El(tag, ad, self.stack[-1], self.getpos()[0])
        self.stack[-1].children.append(node)
        if tag not in VOID:
            self.stack.append(node)

    def handle_startendtag(self, tag: str,
                           attrs: List[Tuple[str, Optional[str]]]) -> None:
        ad: Dict[str, Optional[str]] = {}
        for k, v in attrs:
            ad.setdefault(k, v)
        self.stack[-1].children.append(El(tag, ad, self.stack[-1],
                                          self.getpos()[0]))

    def handle_endtag(self, tag: str) -> None:
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                return
        # unmatched close: ignored, html.spec tree-builder drops it


def walk(el: El):
    yield el
    for c in el.children:
        yield from walk(c)


def _span(raw: Optional[str]) -> Tuple[int, bool]:
    """(effective span, invalid) per WHATWG non-negative-integer parse:
    absent/empty -> 1 ok; non-numeric or <1 -> 1 invalid; >50 -> 50 invalid."""
    if raw is None or raw.strip() == "":
        return 1, False
    s = raw.strip()
    if not NON_NEG_RE.match(s):
        return 1, True
    n = int(s)
    if n < 1:
        return 1, True
    if n > 50:
        return 50, True
    return n, False


def _rows(table: El) -> List[Tuple[El, El, List[El]]]:
    """(section, tr, cells) in doc order; nested tables are their own rows."""
    rows: List[Tuple[El, El, List[El]]] = []
    for child in table.children:
        if child.tag == "tr":
            rows.append((table, child,
                         [c for c in child.children if c.tag in ("td", "th")]))
        elif child.tag in ROW_SECTIONS:
            for tr in child.children:
                if tr.tag == "tr":
                    rows.append((child, tr,
                                 [c for c in tr.children
                                  if c.tag in ("td", "th")]))
    return rows


def _grid(rows: List[Tuple[El, El, List[El]]], flags: List[List[str]]):
    """Place cells left-to-right skipping occupied; returns occupancy map
    {(r, c): cell_index_in_row} and per-row placed widths. flags[r][ci]
    receives 'collision' when a span hit an occupied position."""
    occ: Dict[Tuple[int, int], Tuple[int, int]] = {}
    widths: List[int] = []
    for r, (_, _tr, cells) in enumerate(rows):
        c = 0
        for ci, cell in enumerate(cells):
            while (r, c) in occ:
                c += 1
            cs, _ = _span(cell.attrs.get("colspan"))
            rs, _ = _span(cell.attrs.get("rowspan"))
            hit = any((r + dr, c + dc) in occ
                      for dr in range(rs) for dc in range(cs))
            if hit:
                flags[r][ci] = "collision"
            for dr in range(rs):
                for dc in range(cs):
                    occ.setdefault((r + dr, c + dc), (r, ci))
            c += cs
        widths.append(c)
    return occ, widths


def audit_table(root: Path, page_rel: str, tidx: int, table: El,
                page_th_ids: Dict[str, El],
                findings: List[dict], advisories: List[dict]) -> dict:
    rows = _rows(table)
    nrows = len(rows)
    flags = [[""] * len(cells) for (_, _s, cells) in rows]
    occ, widths = _grid(rows, flags)
    n_cols = max(widths) if widths else 0
    cells_of = {(r, ci): cell
                for r, (_, _s, cs) in enumerate(rows) for ci, cell in
                enumerate(cs)}
    role = (table.attrs.get("role") or "").lower()
    presentational = role in ("presentation", "none")
    has_td = any(c.tag == "td" for c in cells_of.values())
    span_attrs = sum(1 for c in cells_of.values()
                     if c.attrs.get("colspan") is not None
                     or c.attrs.get("rowspan") is not None)
    n_th = sum(1 for c in cells_of.values() if c.tag == "th")
    n_td = sum(1 for c in cells_of.values() if c.tag == "td")

    def add(kind_law: str, line: int, detail: str, adv: bool = False,
            extra: Optional[dict] = None) -> None:
        rec = {"page": page_rel, "table": tidx, "law": kind_law,
               "line": line, "detail": detail}
        if extra:
            rec.update(extra)
        (advisories if adv else findings).append(rec)

    for r, (_sec, _tr, cs) in enumerate(rows):
        for ci, cell in enumerate(cs):
            raws = [(k, cell.attrs.get(k)) for k in ("colspan", "rowspan")
                    if cell.attrs.get(k) is not None]
            for name, raw in raws:
                _eff, bad = _span(raw)
                if bad:
                    add("span_invalid", cell.line,
                        f"{name}={raw!r} parses to the browser default "
                        f"1 (or 50): the intended merge is lost")
            if flags[r][ci] == "collision":
                add("span_invalid", cell.line,
                    "span overlaps an occupied grid cell; placement "
                    "shifted silently")
            rs = _span(cell.attrs.get("rowspan"))[0]
            if rs > 1 and r + rs > nrows:
                add("rowspan_overrun", cell.line,
                    f"rowspan={rs} from row {r + 1}/{nrows}: clamped at "
                    "the last row, the merge does not render")
            hdr = cell.attrs.get("headers")
            if hdr is not None:
                for tok in hdr.split():
                    target = page_th_ids.get(tok)
                    if target is None:
                        continue  # absent / non-th is W285 H6, not ours
                    anc: Optional[El] = target.parent
                    inside = False
                    while anc is not None:
                        if anc is table:
                            inside = True
                            break
                        anc = anc.parent
                    if not inside:
                        add("headers_cross_table", cell.line,
                            f"headers={tok!r} resolves to a th in a "
                            "different table; the reference binds nothing")

    if not presentational and has_td:
        # positions of every cell
        pos: Dict[int, List[Tuple[int, int]]] = {}
        for (r, c), (rr, ci) in occ.items():
            idcell = id(cells_of[(rr, ci)])
            pos.setdefault(idcell, []).append((r, c))
        first_row = 0
        for cell in cells_of.values():
            if cell.tag != "th":
                continue
            my = pos.get(id(cell), [])
            if not my:
                continue
            rows_here = {r for r, _ in my}
            cols_here = {c for _, c in my}
            r0 = min(rows_here)
            row_min_c = min(c for (rr, c) in occ if rr == r0)
            is_first_cell = min(cols_here) == row_min_c
            scope = (cell.attrs.get("scope") or "").lower()
            r_max = max(r for r, _ in my) + 1
            occupied = 0
            td_seen = 0

            def td_in(pairs) -> None:
                nonlocal occupied, td_seen
                for p in pairs:
                    who = occ.get(p)
                    if not who:
                        continue
                    occupied += 1
                    if cells_of[who].tag == "td":
                        td_seen += 1

            if scope == "row":
                td_in((r0, c) for c in range(n_cols) if c not in cols_here)
            elif scope == "col":
                td_in((r, c) for r in range(r_max, nrows)
                      for c in cols_here)
            elif scope == "rowgroup":
                sec = rows[r0][0]
                sec_rows = [i for i in range(nrows) if rows[i][0] is sec]
                td_in((r, c) for r in sec_rows for c in range(n_cols)
                      if (r, c) not in my)
            elif scope == "colgroup":
                td_in((r, c) for r in range(nrows) for c in cols_here
                      if (r, c) not in my)
            else:  # implicit per html.spec
                if r0 == first_row:
                    td_in((r, c) for r in range(r_max, nrows)
                          for c in cols_here)
                elif is_first_cell:
                    td_in((r0, c) for c in range(n_cols)
                          if c not in cols_here)
                else:
                    td_in((r, c) for r in range(r_max, nrows)
                          for c in cols_here)
                    td_in((r0, c) for c in range(n_cols)
                          if c not in cols_here)
            if not occupied:
                add("th_no_data_cells", cell.line,
                    f"th scope={scope or 'implicit'} heads an EMPTY range: "
                    f"no cell to bind (grid {nrows}x{n_cols})")
            elif not td_seen:
                add("th_binds_only_headers", cell.line,
                    f"th scope={scope or 'implicit'} heads {occupied} th "
                    "labels and 0 td cells (H63 simple-table pattern)",
                    adv=True)

    if presentational:
        add("presentational_exempt", table.line,
            "role waives G1; G2-G4 remain active", adv=True)
    if span_attrs:
        add("span_census", table.line,
            f"{span_attrs} spanned cells; grid {nrows}x{n_cols}", adv=True)
    if n_th and not has_td:
        add("all_header_table", table.line,
            f"{n_th} th, 0 td: binding law skipped", adv=True)
    return {"th": n_th, "td": n_td, "rows": nrows, "cols": n_cols}


def summarize(root: Path) -> dict:
    findings: List[dict] = []
    advisories: List[dict] = []
    pages_out: List[dict] = []
    tables_total = th_total = td_total = data_tables = 0
    files = sorted(p for p in root.rglob("*.html") if p.is_file())
    for f in files:
        rel = f.relative_to(root).as_posix()
        doc = _TreeBuilder()
        doc.feed(f.read_text(encoding="utf-8", errors="replace"))
        page_th_ids: Dict[str, El] = {}
        for el in walk(doc.root):
            if el.tag == "th" and el.attrs.get("id"):
                page_th_ids.setdefault(el.attrs["id"], el)
        tables = [el for el in walk(doc.root) if el.tag == "table"]
        page_th = page_td = 0
        for tidx, t in enumerate(tables):
            census = audit_table(root, rel, tidx, t, page_th_ids,
                                 findings, advisories)
            tables_total += 1
            page_th += census["th"]
            page_td += census["td"]
            if census["td"]:
                data_tables += 1
        th_total += page_th
        td_total += page_td
        if tables:
            pages_out.append({"page": rel, "tables": len(tables),
                              "th": page_th, "td": page_td})
    findings.sort(key=lambda d: (d["page"], d["table"], d["law"],
                                 d["line"], d["detail"]))
    advisories.sort(key=lambda d: (d["page"], d["table"], d["law"],
                                   d["line"], d["detail"]))
    by_law: Dict[str, int] = {}
    for d in findings:
        by_law[d["law"]] = by_law.get(d["law"], 0) + 1
    by_adv: Dict[str, int] = {}
    for d in advisories:
        by_adv[d["law"]] = by_adv.get(d["law"], 0) + 1
    summary = {"html_files": len(files), "tables": tables_total,
               "data_tables": data_tables, "th_cells": th_total,
               "td_cells": td_total, "findings": len(findings),
               "advisories": len(advisories), "by_law": by_law,
               "by_advisory": by_adv, "clean": not findings}
    return {"schema": SCHEMA, "root": root.as_posix(),
            "summary": summary, "findings": findings,
            "advisories": advisories, "pages": pages_out}


def render_md(payload: dict) -> str:
    s = payload["summary"]
    out = [f"# Table grid semantics — {payload['root']}", "",
           f"Pages: {s['html_files']} · tables: {s['tables']} "
           f"({s['data_tables']} with data cells) · th: {s['th_cells']} · "
           f"td: {s['td_cells']} · findings: {s['findings']} · "
           f"advisories: {s['advisories']}", ""]
    if payload["findings"]:
        out += ["## Findings", "", "|page|table|line|law|detail|",
                "|---|---|---|---|---|"]
        out += [f"|{d['page']}|{d['table']}|{d['line']}|{d['law']}|"
                f"{d['detail']}|" for d in payload["findings"]]
        out.append("")
    else:
        out += ["No findings: every th binds data cells and every span "
                "parses within 1..50.", ""]
    if payload["advisories"]:
        out += ["## Advisories", "", "|page|table|line|law|detail|",
                "|---|---|---|---|---|"]
        out += [f"|{d['page']}|{d['table']}|{d['line']}|{d['law']}|"
                f"{d['detail']}|" for d in payload["advisories"]]
        out.append("")
    out += ["## Pages carrying tables", "",
            "|page|tables|th|td|", "|---|---|---|---|"]
    out += [f"|{p['page']}|{p['tables']}|{p['th']}|{p['td']}|"
            for p in payload["pages"]]
    out += ["", "## Law reference", "",
            "G1 th_no_data_cells (finding; axe th-has-data-cells, WCAG "
            "1.3.1)",
            "G2 span_invalid (finding; colspan/rowspan outside 1..50 or "
            "collision)",
            "G3 rowspan_overrun (finding; rowspan past last row, "
            "clamped)",
            "G4 headers_cross_table (finding; headers= target th lives in "
            "another table)",
            "A1 presentational_exempt · A2 span_census · A3 "
            "all_header_table (advisories)", ""]
    return "\n".join(out)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="table grid semantics (G1-G4/A1-A3)")
    ap.add_argument("--root", default=str(Path(__file__).resolve()
                                          .parent.parent / "site"))
    ap.add_argument("--md-out", default=None)
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--strict-advisories", action="store_true")
    args = ap.parse_args(argv)
    root = Path(args.root)
    if not root.is_dir():
        print(f"table-grid InputLaw: root missing: {root}",
              file=sys.stderr)
        return 2
    if not any(root.rglob("*.html")):
        print(f"table-grid InputLaw: no *.html under {root}",
              file=sys.stderr)
        return 2
    payload = summarize(root)
    if args.strict_advisories and payload["advisories"]:
        payload["summary"]["findings"] = len(payload["findings"]) + \
            len(payload["advisories"])
        payload["summary"]["clean"] = False
    md = render_md(payload)
    if args.md_out:
        Path(args.md_out).write_text(md, encoding="utf-8")
    else:
        print(md)
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(payload, indent=2, sort_keys=True) + "\n",
            encoding="utf-8")
    s = payload["summary"]
    gate = s["findings"] > 0
    print(f"table-grid: pages={s['html_files']} tables={s['tables']} "
          f"th={s['th_cells']} findings={s['findings']} "
          f"advisories={s['advisories']} rc={1 if gate else 0}")
    return 1 if gate else 0


if __name__ == "__main__":
    sys.exit(main())
