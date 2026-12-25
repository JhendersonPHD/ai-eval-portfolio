#!/usr/bin/env python3
"""portfolio_table_header_cli.py — table HEADER STRUCTURE gate: thead, header-row
marking, and scope↔section↔position consistency (W285, 2026-12-25).

Read-only, stdlib-only, no network, no clock: byte-deterministic Markdown + JSON
for the same input. Walks every ``*.html`` under the site root RECURSIVELY, builds
a small element tree with ``html.parser`` (so ``<script>``/``<style>`` text can
never be counted as markup), and reports whether each table's HEADER STRUCTURE —
the ``<thead>`` section, which rows are marked as header rows, and whether every
declared ``scope`` agrees with where the cell actually sits — matches what the
HTML table model tells assistive technology.

WHY THIS TOOL EXISTS (and why it is not a copy of the two table tools already in
this repo — both were read before writing, and both stay in force):

  * ``check_table_a11y.py`` (W341, schema ``l3-portfolio/table-a11y/v1``) is the
    regex PRESENCE gate: ``<table>`` labelled somehow (T1), every ``<th>`` carries
    the text ``scope=`` (T2), ``aria-labelledby`` resolves (T3). It globs
    ``site/*.html`` non-recursively and matches ``scope`` by regex, so it neither
    sees sub-directory pages nor understands ``<thead>`` at all.
  * ``table_caption_a11y_cli.py`` (W267, schema
    ``l3-portfolio/table-caption-a11y/v1``) is the DOM labelling-QUALITY gate: T1
    unlabelled, T2 empty caption, T3 empty aria value, T4 illegal scope VALUE, T5
    empty header cell, T6 scope ABSENT, T7 detached caption, T9 unresolved
    labelledby, T10 caption not first, A1 presentational exemption, A2 obsolete
    ``summary``, A3 ``<th`` inside script. Every one of those is a LABEL or a
    per-cell ATTRIBUTE law.
  * NEITHER tool opens ``<thead>``. grep for ``thead`` across ``scripts/`` finds
    only table GENERATORS (``tools/*_html.py``), never an auditor. Nothing in the
    lane answers: does a declared header section actually contain header cells;
    is a data table missing its header row entirely; does ``scope="row"`` sit in
    the column-header section (where the row it "belongs to" is a header row); is
    a ``scope="col"`` header split into ``<tbody>`` while a ``<thead>`` exists; is
    a ``scope="row"`` cell not the first cell of its row; does ``headers=`` point
    at an id that does not exist or is not a ``<th>``; is the table's section
    order legal (``thead`` after ``tbody``, two ``thead``s). Each of those lets a
    screen-reader bind the WRONG cells to a header, or bind nothing, while every
    existing gate reports the table clean.

  Deliberately NOT owned here, with the owner named: scope PRESENCE (W267 T6 /
  W341 T2), scope VALUE legality (W267 T4), caption/label semantics (W341 T1,
  W267 T1/T2/T3/T5/T7/T8/T9/T10/A2), page-wide duplicate ``id`` (W280
  ``html_duplicate_id_cli.py`` — a duplicate ``<th id>`` is reported THERE and
  only cross-referenced here by ``headers`` resolution), and the description/meta
  axes (W263/W276/W284). This tool's findings never change what W341/W267 say; it
  reads the section structure they skip. ``th_missing_scope`` counts are CENSUSED
  (never re-reported as a finding) so the three reports' numbers reconcile.

GROUNDING (live, 2026-12-25; cited in findings too):
  * MDN "HTML table header element" /developer.mozilla.org/en-US/docs/Web/HTML/
    Reference/Elements/th — ``scope=row`` "the header relates to all cells of the
    ROW IT BELONGS TO"; ``scope=col`` "…all cells of the COLUMN IT BELONGS TO";
    ``rowgroup``/``colgroup`` "belongs to a rowgroup/colgroup"; and ``headers``
    "space-separated strings corresponding to the ``id`` attributes of the ``<th>``
    ELEMENTS that provide the headers for this header cell". If ``scope`` is absent
    or illegal "browsers automatically select the set of cells" — the HTML5
    implicit algorithm, which is why a header INSIDE ``<thead>`` still works
    unscoped (W267 T6 is the lane's stricter editorial law, not this tool's).
  * WHATWG table content model / rocketvalidator.com "Table cell spans past the
    end of its row group established by a thead element" — a table carries at most
    ONE ``<thead>``, ordered ``caption`` → ``col`` → ``thead`` → (``tbody`` |
    ``tfoot``); the parser will happily nest what the model forbids.
  * WebAIM "Designing Accessible Tables" / stanford.edu uit techniques — the
    classic bug list: header cells must identify the row/column they head; empty
    or misplaced headers break the virtual buffer's cell announcement.

LAWS (finding = exit-code-affecting; advisory = census/quality only):

  H1 ``thead_without_header_cells``  a ``<thead>`` with at least one ``<tr>`` but
     NO ``<th>`` anywhere inside it. The declared header section is made of data
     cells: every column of the table is then unheaded for AT, and the section is
     announced as an empty header group.
  H2 ``data_table_without_header_row``  a table with ≥2 rows and at least one
     ``<td>``, no ``<thead>``, and no ``<th>`` in the first row of any section —
     a data table whose header row was never marked (a caption alone still leaves
     the columns anonymous). Presentational tables are exempt (A1).
  H3 ``scope_row_in_thead``  ``scope="row"`` on a ``<th>`` inside ``<thead>``. Per
     MDN the header relates to the cells of its own row — in a header section
     those cells ARE the headers, so the announcement inverts: the reader scopes
     the header row to itself and leaves the body rows unheaded.
  H4 ``col_header_outside_thead``  the table HAS a ``<thead>``, yet a
     ``<th scope="col">`` (or ``colgroup``) sits in a ``<tbody>``/``<tfoot>`` row.
     Column headers split across two sections: the implicit algorithm and the
     explicit declaration disagree, and a two-row header whose second row lives in
     ``<tbody>`` loses its top row from the header group.
  H5 ``scope_position_convention``  ADVISORY. ``scope="row"`` on a cell that is
     not the first cell of its row (an index/number column precedes it), or a
     ``scope="col"`` header not in the first row of its section. MEASURED, NOT
     GATED: MDN gives scope=row "relates to all cells of the row it belongs to"
     with NO first-cell requirement, and grouped two-row headers legitimately put
     ``col`` in row 2 — so this is a readability convention (WebAIM style), not a
     spec defect. 9 instances exist in this corpus today (all the index-column
     pattern); promoting it to a finding would be a false positive.
  H6 ``headers_unresolved``  a ``headers`` attribute that is empty, or references
     an id absent from the page, or references an element that is not a ``<th>``.
     The documented association mechanism silently binds nothing.
  H7 ``table_section_structure``  more than one ``<thead>`` in a table, a
     ``<thead>`` following a ``<tbody>``, or a ``<tfoot>`` preceding the
     ``<thead>`` — outside the table content model, so row-group and colspan
     clamping (rocketvalidator) behave unpredictably.

  A1 ``presentational_exempt``      census: ``role="presentation"``/``"none"`` on
     the table waives H1–H5 and A2 (ARIA removes table semantics; there is no
     header axis to bind). H6/H7 stay active: markup correctness is waived by
     nothing. Same core exemption law as W267 A1, extended to the structural axes.
  A2 ``column_count_mismatch``      ADVISORY: colspan-aware cell counts differ
     between rows of a section. Not a WCAG SC and not an AT announcement defect,
     so it does not gate by default.
  A3 ``header_id_census``           census: ``<th>`` carrying an ``id`` (the
     target pool for ``headers``) and ``<td headers>`` usage — reported so the
     site's association style is visible (this corpus: id+headers association is
     NOT used at all; scope-only binding is).
  A4 ``th_in_script_reconcile``     census: raw ``<th`` text occurrences minus
     parsed DOM ``<th>`` elements. W341 counts raw text (843 in this corpus); the
     DOM sees 820 — the 23 delta is ``<th`` inside ``<script>``/``<style>`` (the
     regex gate's blind spot, named as a finding by W267 A3), so the two audits'
     totals reconcile by construction instead of merely disagreeing.

Exit-code law (fail-closed, lane convention):
  ``0`` clean · ``1`` one or more gate errors (H1, H2, H3, H4, H6, H7; H5/A2
  promoted under ``--strict-advisories``) · ``2`` InputLaw (bad path, no pages,
  out-inside-root, unreadable page, non-positive limits) · ``3`` SFW gate refused
  to emit (secret-looking text, executable markup, or an absolute/home-leaking
  page path in the report surface).

CLI:
  portfolio_table_header_cli.py [--root PATH ...] [--exclude GLOB ...]
      [--page RELPATH ...] [--top N] [--max-examples N] [--strict-advisories]
      [--out FILE] [--json-out FILE] [--quiet]
  ``--root`` defaults to ``<repo>/site``; findings sort by
  (page, table index, rule, detail) so the report is machine-diffable.
  ``--exclude`` skips page paths containing the pattern; ``--page`` narrows to
  specific relative pages (rc2 if absent). ``--out``/``--json-out`` refuse to
  write inside a scanned root.
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

SCHEMA = "l3-portfolio/table-header-structure/v1"
REPO = Path(__file__).resolve().parent.parent

ERROR_RULES = (
    "H1 thead_without_header_cells",
    "H2 data_table_without_header_row",
    "H3 scope_row_in_thead",
    "H4 col_header_outside_thead",
    "H6 headers_unresolved",
    "H7 table_section_structure",
)
ADVISORY_RULES = ("H5 scope_position_convention", "A2 column_count_mismatch")
CENSUS_RULES = ("A1 presentational_exempt", "A3 header_id_census",
                "A4 th_in_script_reconcile")
ERROR_CODES = tuple(r.split()[0] for r in ERROR_RULES)
ADVISORY_CODES = tuple(r.split()[0] for r in ADVISORY_RULES)
COL_SCOPES = {"col", "colgroup"}
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link",
        "meta", "param", "source", "track", "wbr"}
SCOPE_ENUM = {"row", "col", "rowgroup", "colgroup"}


class InputLaw(Exception):
    """rc 2: the tool cannot honestly run."""


class Node:
    __slots__ = ("tag", "attrs", "children", "parent")

    def __init__(self, tag: str, attrs: Dict[str, str],
                 parent: Optional["Node"] = None) -> None:
        self.tag = tag
        self.attrs = attrs
        self.children: List["Node"] = []
        self.parent: Optional["Node"] = parent

    @property
    def role(self) -> str:
        return (self.attrs.get("role") or "").strip().lower()


class TreeBuilder(HTMLParser):
    """Minimal element tree. ``html.parser`` treats <script>/<style> as RAWTEXT,
    so their text never becomes elements (W267 A3's reconciliation)."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = Node("document", {})
        self.stack: List[Node] = [self.root]

    def _add(self, tag: str, attrs: Sequence[Tuple[str, Optional[str]]]) -> Node:
        d: Dict[str, str] = {}
        for k, v in attrs:
            key = k.lower()
            if key not in d:                      # repeated attr: first wins
                d[key] = v if v is not None else ""
        node = Node(tag, d, self.stack[-1])
        self.stack[-1].children.append(node)
        return node

    def handle_starttag(self, tag: str, attrs) -> None:
        tag = tag.lower()
        node = self._add(tag, attrs)
        if tag not in VOID:
            self.stack.append(node)

    def handle_startendtag(self, tag: str, attrs) -> None:
        self._add(tag.lower(), attrs)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                return
        # unmatched close: ignore (parser-recovery parity with browsers)

    def _last(self) -> Node:
        return self.stack[-1]


def children(n: Node, tags: Optional[frozenset] = None) -> List[Node]:
    if tags is None:
        return list(n.children)
    return [c for c in n.children if c.tag in tags]


def find_all(n: Node, tag: str) -> List[Node]:
    out: List[Node] = []
    for c in n.children:
        if c.tag == tag:
            out.append(c)
        out.extend(find_all(c, tag))
    return out


def row_cells(row: Node) -> List[Node]:
    return children(row, frozenset({"th", "td"}))


def cell_width(row: Node) -> int:
    total = 0
    for c in row_cells(row):
        raw = (c.attrs.get("colspan") or "1").strip()
        try:
            span = int(raw)
        except ValueError:
            span = 1
        total += max(1, span)
    return total


def norm_scope(v: Optional[str]) -> str:
    return (v or "").strip().lower()


def section_of(cell: Node, table: Node) -> str:
    """Which table section the cell lives in: thead/tbody/tfoot, or 'direct' for
    rows that are table children (implicit tbody), or '' if not in this table."""
    node: Optional[Node] = cell.parent
    while node is not None and node is not table:
        if node.tag in ("thead", "tbody", "tfoot"):
            return node.tag
        node = node.parent
    return "direct" if node is table else ""


def rows_of(section: Node) -> List[Node]:
    if section.tag == "table":
        return children(section, frozenset({"tr"}))
    return find_all(section, "tr")


def emit_page_ids(root: Node) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for n in _all_elements(root):
        i = n.attrs.get("id")
        if i:
            out.setdefault(i.strip(), n.tag)
    return out


def _all_elements(n: Node) -> List[Node]:
    out: List[Node] = []
    for c in n.children:
        out.append(c)
        out.extend(_all_elements(c))
    return out


def safe_page(rel: str) -> bool:
    return bool(rel) and not rel.startswith("/") and "~" not in rel \
        and ".." not in rel.split("/")

TH_RAW_RE = re.compile(r"<th(?=[\s/>])", re.I)


def scan_page(rel: str, html: str) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """One page -> (findings, per-page census). All rules are per-table."""
    tb = TreeBuilder()
    tb.feed(html)
    tb.close()
    root = tb.root
    findings: List[Dict[str, Any]] = []
    tables = find_all(root, "table")
    ids_local = emit_page_ids(root)

    def add(code: str, rule: str, detail: str, table: int,
            severity: str) -> None:
        findings.append({
            "code": code, "rule": rule, "page": rel, "table": table,
            "detail": detail, "severity": severity,
        })

    cen = {
        "tables": len(tables),
        "th_raw": len(TH_RAW_RE.findall(html)),   # A4 reconcile vs W341 regex
        "thead_sections": 0,
        "thead_rows": 0,
        "th_total": 0,
        "th_in_thead": 0,
        "th_scoped": 0,
        "th_missing_scope": 0,          # census only: W267 T6 owns the finding
        "th_id": 0,
        "td_headers": 0,
        "presentational_tables": 0,
        "headerless_tables": 0,
    }

    for ti, table in enumerate(tables):
        exempt = table.role in ("presentation", "none")
        if exempt:
            cen["presentational_tables"] += 1
        theads = children(table, frozenset({"thead"}))
        bodies = children(table, frozenset({"tbody"}))
        tfoots = children(table, frozenset({"tfoot"}))
        cen["thead_sections"] += len(theads)

        # H7 section structure (markup correctness; not waived by A1)
        if len(theads) > 1:
            add("H7", "table_section_structure",
                f"carries {len(theads)} <thead> sections; the table"
                " content model allows at most one (WHATWG: caption? col* thead?"
                " tbody*), so row-group colspan clamping is unpredictable",
                ti, "error")
        seq = [(c, i) for i, c in enumerate(children(table))
               if c.tag in ("thead", "tbody", "tfoot")]
        first_tbody = next((i for c, i in seq if c.tag == "tbody"), None)
        first_thead = next((i for c, i in seq if c.tag == "thead"), None)
        first_tfoot = next((i for c, i in seq if c.tag == "tfoot"), None)
        if first_thead is not None and first_tbody is not None \
                and first_thead > first_tbody:
            add("H7", "table_section_structure",
                f"<thead> follows a <tbody> (position "
                f"{first_thead} vs {first_tbody}); the content model orders"
                " thead before tbody, and browsers treat the later group as a"
                " separate row group",
                ti, "error")
        if first_tfoot is not None and first_thead is not None \
                and first_tfoot < first_thead:
            add("H7", "table_section_structure",
                f"<tfoot> precedes <thead> (position"
                f" {first_tfoot} vs {first_thead}) — legal only before the"
                " content-model reorder of 2014; the header group must come"
                " first for row-group binding",
                ti, "error")

        sections = theads + bodies + tfoots + (
            [table] if any(c.tag == "tr" for c in table.children) else [])
        all_th = find_all(table, "th")
        all_rows = find_all(table, "tr")
        cen["th_total"] += len(all_th)
        cen["th_id"] += sum(1 for x in all_th if (x.attrs.get("id") or "").strip())
        for x in find_all(table, "td"):
            if (x.attrs.get("headers") or "").strip():
                cen["td_headers"] += 1

        # H1 thead with no header cells
        for h in theads:
            hrows = rows_of(h)
            cen["thead_rows"] += len(hrows)
            inner = find_all(h, "th")
            cen["th_in_thead"] += len(inner)
            if hrows and not inner and not exempt:
                add("H1", "thead_without_header_cells",
                    f"<thead> has {len(hrows)} row(s) but no"
                    " <th> inside it — the declared header group holds only data"
                    " cells, so no column is headed for AT (MDN: a header comes"
                    " from <th>; the implicit algorithm applies to <th> in"
                    " <thead>, not to <td>)",
                    ti, "error")

        scoped = [x for x in all_th if norm_scope(x.attrs.get("scope"))
                  in SCOPE_ENUM]
        cen["th_scoped"] += len(scoped)
        cen["th_missing_scope"] += len(all_th) - len(scoped)

        # H3 / H4 / H5 scope <-> section <-> position consistency
        for x in all_th:
            sc = norm_scope(x.attrs.get("scope"))
            if sc not in SCOPE_ENUM:
                continue                     # absent -> W267 T6; invalid -> W267 T4
            sec = section_of(x, table)
            row = x.parent if x.parent and x.parent.tag == "tr" else None
            if sc == "row" and sec == "thead" and not exempt:
                add("H3", "scope_row_in_thead",
                    f"<th scope=\"row\"> inside <thead> —"
                    " scope=row relates the header to the cells of ITS OWN ROW"
                    " (MDN), and in a header section those cells are the"
                    " headers; the body rows it was meant to name stay"
                    " unheaded",
                    ti, "error")
            if sc in COL_SCOPES and sec in ("tbody", "tfoot", "direct") \
                    and theads and not exempt:
                add("H4", "col_header_outside_thead",
                    f"<th scope=\"{sc}\"> sits in <{sec}>"
                    " although the table declares a <thead> — column headers"
                    " split across row groups, so the header group and the"
                    " explicit declaration disagree",
                    ti, "error")
            if sc == "row" and row is not None and not exempt:
                cells = row_cells(row)
                if cells and cells[0] is not x:
                    pos = cells.index(x) + 1
                    add("H5", "scope_position_convention",
                        f"<th scope=\"row\"> is cell {pos} of its row (an index"
                        " column precedes it) — VALID per MDN (scope=row relates"
                        " to all cells of its row, no first-cell rule); a"
                        " readability convention only, non-gating",
                        ti, "advisory")
            if sc in COL_SCOPES and not exempt:
                holder = None
                for s in sections:
                    if x in find_all(s, "th"):
                        holder = s
                        break
                if holder is not None:
                    srows = rows_of(holder)
                    if srows and row is not None and srows[0] is not row:
                        add("H5", "scope_position_convention",
                            f"<th scope=\"{sc}\"> is in row"
                            f" {srows.index(row) + 1} of its <{holder.tag}>"
                            ", not the first row — legal for grouped two-row"
                            " headers (W3C H63: multi-level headers number the"
                            " groups; use rowgroup/colgroup to bind them); a"
                            " convention note, non-gating",
                            ti, "advisory")

        # H6 headers= resolution (also cross-references id pool)
        cells_with_headers = [c for c in all_th + find_all(table, "td")
                              if "headers" in c.attrs]
        for c in cells_with_headers:
            raw = (c.attrs.get("headers") or "")
            refs = raw.split()
            if not refs:
                add("H6", "headers_unresolved",
                    f"headers attribute is present but empty —"
                    " the documented association mechanism names no header ids"
                    " (MDN: space-separated <th> ids)",
                    ti, "error")
                continue
            for rid in refs:
                tag = ids_local.get(rid)
                if tag is None:
                    add("H6", "headers_unresolved",
                        f"headers=\"{raw.strip()}\" references"
                        f" id \"{rid}\" which is not present in the page — the"
                        " cell binds to no header",
                        ti, "error")
                elif tag != "th":
                    add("H6", "headers_unresolved",
                        f"headers=\"{raw.strip()}\" references"
                        f" id \"{rid}\" on a <{tag}>; MDN defines headers as"
                        " pointing at <th> ids, so AT ignores it",
                        ti, "error")

        # H2 data table with no marked header row
        tds = find_all(table, "td")
        if len(all_rows) >= 2 and tds and not exempt:
            first_rows = [rows_of(s)[0] for s in sections if rows_of(s)]
            marked = any(any(c.tag == "th" for c in row_cells(r))
                         for r in first_rows)
            if not marked and not theads:
                cen["headerless_tables"] += 1
                add("H2", "data_table_without_header_row",
                    f"{len(all_rows)} rows, {len(tds)} data"
                    " cells, no <thead> and no <th> in the first row of any"
                    " section — a data table with no marked header row; each"
                    " column is anonymous to AT whatever the caption says",
                    ti, "error")

        # A2 column-count consistency (advisory)
        for s in [] if exempt else sections:
            srows = rows_of(s)
            if len(srows) < 2:
                continue
            widths = [(i + 1, len(row_cells(r)), cell_width(r)) for i, r in
                      enumerate(srows)]
            base = widths[0][2]
            odd = [w for w in widths if w[2] != base]
            if odd:
                add("A2", "column_count_mismatch",
                    f"<{s.tag}>: rows differ in colspan-aware"
                    f" width (row 1 = {base}, "
                    + ", ".join(f"row {i} = {cw}" for i, _, cw in odd[:5])
                    + (", …" if len(odd) > 5 else "")
                    + ") — not an AT defect, but a signal of hand-maintained"
                      " tables drifting",
                    ti, "advisory")

    findings.sort(key=lambda f: (f["page"], f["table"], f["code"], f["detail"]))
    return findings, cen


def discover(roots: List[Path], excludes: List[str],
             pages: List[str]) -> List[Tuple[str, Path]]:
    out: List[Tuple[str, Path]] = []
    seen = set()
    for r in roots:
        if not r.is_dir():
            raise InputLaw(f"InputLaw: --root is not a directory: {r}")
        for p in sorted(r.rglob("*.html")):
            rel = p.relative_to(r).as_posix()
            if any(pat in rel for pat in excludes) \
                    or any(fnmatch.fnmatch(rel, pat) for pat in excludes):
                continue
            if rel in seen:
                continue
            seen.add(rel)
            out.append((rel, p))
    if pages:
        want = set(pages)
        have = {rel for rel, _ in out}
        missing = sorted(want - have)
        if missing:
            raise InputLaw("InputLaw: --page not found in scanned root(s): "
                           + ", ".join(missing))
        out = [(rel, p) for rel, p in out if rel in want]
    if not out:
        raise InputLaw("InputLaw: no *.html pages matched the root/exclude set")
    return out


def render_md(rep: Dict[str, Any], top: int, max_examples: int) -> str:
    ln: List[str] = []
    c = rep["counts"]
    ln.append("# Portfolio table header-structure audit (W285)")
    ln.append("")
    ln.append(f"- schema: `{rep['schema']}` · pages scanned: {rep['pages']}"
              f" · tables: {rep['census']['tables']}")
    ln.append(f"- roots: {', '.join('`' + r + '`' for r in rep['roots'])}")
    if rep["excludes"]:
        ln.append(f"- excludes: {', '.join('`' + e + '`' for e in rep['excludes'])}")
    if rep["pages_filter"]:
        ln.append(f"- --page filter: {', '.join(rep['pages_filter'])}")
    ln.append(f"- findings: {rep['finding_count']} across"
              f" {rep['pages_with_findings']} page(s)"
              f" · gate errors: {rep['gate_errors']}")
    ln.append("")
    ln.append("| rule | severity | count |")
    ln.append("|---|---|---|")
    for code in ERROR_CODES + ADVISORY_CODES:
        rule = next(r for r in (ERROR_RULES + ADVISORY_RULES) if r.startswith(code))
        ln.append(f"| `{rule}` | {('error' if code in ERROR_CODES else 'advisory')}"
                  f" | {c.get(code.lower(), 0)} |")
    for k in ("A1 presentational_exempt", "A3 header_id_census",
              "A4 th_in_script_reconcile"):
        ln.append(f"| `{k}` | census | {c.get(k.split()[0].lower(), 0)} |")
    ln.append("")
    ln.append("## Structure census")
    ln.append("")
    cs = rep["census"]
    ln.append(f"- `<thead>` sections: {cs['thead_sections']} "
              f"({cs['thead_rows']} header rows)")
    ln.append(f"- `<th>` cells: {cs['th_total']} — {cs['th_in_thead']} inside a"
              f" `<thead>`, {cs['th_scoped']} with a valid `scope`,"
              f" {cs['th_missing_scope']} without (W267 T6 owns that finding;"
              " counted here only to reconcile totals)")
    ln.append(f"- A4 reconcile: raw `<th` text {cs['th_raw']} − DOM `<th>`"
              f" {cs['th_total']} = delta {cs['th_raw'] - cs['th_total']}"
              " (inside script/style elements; reconciles the W341 regex count)")
    ln.append(f"- header ids: {cs['th_id']} `<th id=…>` · `headers=`"
              f" associations: {cs['td_headers']} (A3)")
    ln.append(f"- presentational tables (A1 exempt):"
              f" {cs['presentational_tables']} · unmarked header rows (H2):"
              f" {cs['headerless_tables']}")
    ln.append("")
    if rep["findings"]:
        ln.append("## Findings")
        ln.append("")
        by_code: Dict[str, List[Dict[str, Any]]] = {}
        for f in rep["findings"]:
            by_code.setdefault(f["code"], []).append(f)
        for code in ERROR_CODES + ADVISORY_CODES:
            fs = by_code.get(code)
            if not fs:
                continue
            rule = next(r for r in (ERROR_RULES + ADVISORY_RULES)
                        if r.startswith(code))
            ln.append(f"### {rule} — {len(fs)}")
            ln.append("")
            for f in fs[:max_examples]:
                ln.append(f"- `{f['page']}` table #{f['table'] + 1}: {f['detail']}")
            if len(fs) > max_examples:
                ln.append(f"- … {len(fs) - max_examples} more")
            ln.append("")
    else:
        ln.append("## Findings")
        ln.append("")
        ln.append("None. Every table's header section, header-row marking,")
        ln.append("scope↔section↔position agreement, `headers=` resolution and")
        ln.append("section order match the HTML table model.")
        ln.append("")
    ln.append("## Top pages by finding count")
    ln.append("")
    per: Dict[str, int] = {}
    for f in rep["findings"]:
        per[f["page"]] = per.get(f["page"], 0) + 1
    ranked = sorted(per.items(), key=lambda kv: (-kv[1], kv[0]))[:top]
    if ranked:
        ln.append("| page | findings |")
        ln.append("|---|---|")
        for pg, n in ranked:
            ln.append(f"| `{pg}` | {n} |")
    else:
        ln.append("_no findings_")
    ln.append("")
    ln.append("## Scope of this gate")
    ln.append("")
    ln.append("Structure only. Scope PRESENCE is W267 T6 / W341 T2, scope VALUE")
    ln.append("legality is W267 T4, caption/label semantics are W341 T1 and W267")
    ln.append("T1/T2/T3/T5/T7/T8/T9/T10, page-wide duplicate ids are W280. MDN")
    ln.append("(Web/HTML/Reference/Elements/th) is the authority for the scope")
    ln.append("bindings asserted by H3/H4 (H5 is a non-gating convention note);")
    ln.append("the WHATWG table content model is the authority for H7.")
    ln.append("")
    return "\n".join(ln)


SFW_RE = re.compile(
    r"(<script|javascript:|data:text/html|passwd|password\s*=|secret\s*=|"
    r"api[_-]?key|token\s*=|BEGIN [A-Z ]*PRIVATE KEY)", re.I)


def sfw_clean(rep: Dict[str, Any], md: str) -> bool:
    if SFW_RE.search(md):
        return False
    if SFW_RE.search(json.dumps(rep, default=str)):
        return False
    for f in rep["findings"]:
        if not safe_page(f["page"]):
            return False
    return True


def run(roots: List[Path], excludes: List[str], pages: List[str],
        strict: bool) -> Dict[str, Any]:
    corpus = discover(roots, excludes, pages)
    findings: List[Dict[str, Any]] = []
    census = {"tables": 0, "th_raw": 0, "thead_sections": 0, "thead_rows": 0,
              "th_total": 0, "th_in_thead": 0, "th_scoped": 0,
              "th_missing_scope": 0, "th_id": 0, "td_headers": 0,
              "presentational_tables": 0, "headerless_tables": 0}
    rel_roots = [r.as_posix() for r in roots]
    for rel, path in corpus:
        try:
            html = path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            raise InputLaw(f"InputLaw: unreadable page {rel}: {exc}") from exc
        fs, cs = scan_page(rel, html)
        findings.extend(fs)
        for k in census:
            census[k] += cs[k]
    counts: Dict[str, int] = {}
    for f in findings:
        counts[f["code"].lower()] = counts.get(f["code"].lower(), 0) + 1
    counts["a1"] = census["presentational_tables"]
    counts["a3"] = census["th_id"] + census["td_headers"]
    counts["a4"] = census["th_raw"] - census["th_total"]
    pages_with = len({f["page"] for f in findings})
    gate_errors = sum(1 for f in findings
                      if f["code"] in ERROR_CODES and f["severity"] == "error")
    if strict:
        gate_errors += sum(1 for f in findings if f["code"] in ADVISORY_CODES)
    rep = {
        "schema": SCHEMA,
        "roots": rel_roots,
        "excludes": list(excludes),
        "pages_filter": list(pages),
        "pages": len(corpus),
        "pages_with_findings": pages_with,
        "finding_count": len(findings),
        "gate_errors": gate_errors,
        "counts": counts,
        "census": census,
        "findings": findings,
        "laws": list(ERROR_RULES),
        "advisories": list(ADVISORY_RULES),
        "ownership_note": ("H-axes are structural; scope presence=W267 T6/W341 T2,"
                           " scope value=W267 T4, labels=W341 T1/W267 T1-T9,"
                           " duplicate ids=W280"),
    }
    return rep


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="portfolio_table_header_cli.py",
        description="Audit HTML table header structure (thead, header-row"
                    " marking, scope/section/position consistency, headers="
                    " resolution) into Markdown/JSON. Read-only.")
    ap.add_argument("--root", action="append", default=None,
                    help="directory to scan (repeatable); default <repo>/site")
    ap.add_argument("--exclude", action="append", default=[],
                    help="skip pages whose relative path contains/globs this")
    ap.add_argument("--page", action="append", default=[],
                    help="narrow to specific relative page path(s)")
    ap.add_argument("--top", type=int, default=15,
                    help="pages in the ranked table (default 15)")
    ap.add_argument("--max-examples", type=int, default=25,
                    help="findings printed per rule (default 25)")
    ap.add_argument("--strict-advisories", action="store_true",
                    help="advisories also affect the exit code")
    ap.add_argument("--json", action="store_true", dest="json_stdout",
                    help="print JSON instead of Markdown")
    ap.add_argument("--out", default=None, help="write Markdown here")
    ap.add_argument("--json-out", default=None, help="write JSON here")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress stdout report")
    args = ap.parse_args(argv)

    if args.top < 1 or args.max_examples < 1:
        print("InputLaw: --top and --max-examples must be >= 1", file=sys.stderr)
        return 2
    roots = [Path(r).resolve() for r in (args.root or [REPO / "site"])] \
        if (args.root or [REPO / "site"]) else []
    if not roots:
        print("InputLaw: no --root given", file=sys.stderr)
        return 2
    for opt in (args.out, args.json_out):
        if opt:
            p = Path(opt).resolve()
            if any(p == r or r in p.parents for r in roots):
                print(f"InputLaw: refusing --out/--json-out inside a scanned"
                      f" root: {opt}", file=sys.stderr)
                return 2
    try:
        rep = run(roots, args.exclude, args.page, args.strict_advisories)
    except InputLaw as exc:
        print(str(exc), file=sys.stderr)
        return 2

    md = render_md(rep, args.top, args.max_examples)
    if not sfw_clean(rep, md):
        print("SFW gate: refusing to emit report (path or content leak)",
              file=sys.stderr)
        return 3
    if args.out:
        Path(args.out).write_text(md, encoding="utf-8")
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(rep, indent=1, sort_keys=True,
                                                  default=str) + "\n",
                                       encoding="utf-8")
    if not args.quiet:
        sys.stdout.write(json.dumps(rep, indent=1, sort_keys=True, default=str)
                         + "\n" if args.json_stdout else md)
    return 1 if rep["gate_errors"] > 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
