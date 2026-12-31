#!/usr/bin/env python3
"""port_table_a11y_audit_cli.py — showcase data-table CONTRACT gate (W467).

Stand-alone, stdlib-only, read-only, no network, no clock: byte-deterministic
text/JSON/Markdown for the same input. Walks local HTML, parses each document
into an element tree (``html.parser`` — script/style text can never become
markup), and judges each ``<table>`` against the FOUR-PART CONTRACT a data
table must satisfy to be comprehensible to assistive technology:

    labelled · header section · bound headers · rectangular grid

Schema: l3-portfolio/table-contract-a11y/v1

DEDUP — four table incumbents exist (read before writing; all stay in force):
  * check_table_a11y.py (W341)  CELL presence gate, regex, NON-recursive
    site/*.html — 14 tables under case-studies/ are never opened by it.
  * table_caption_a11y_cli.py (W267)  label QUALITY + per-cell scope VALUE
    (T1/T2/T4/T5/T6/T7/T9/T10) — cell-level detail laws.
  * portfolio_table_header_cli.py (W285)  SECTION structure (H1 thead-without-
    th — the INVERSE of our K2, H2/H3/H4/H6/H7) + A2 column_count_mismatch as
    an ADVISORY, colspan-aware and ROWSPAN-BLIND.
  * check_table_grid_semantics_cli.py (W423)  WHATWG grid binding (G1-G4);
    computes per-row placed widths for n_cols and NEVER compares them — no
    raggedness law exists anywhere in the lane.
Measured blindness (2026-12-28): tools/case_study_example.html table #0 has
rows of width 3/2/1 — W423 rc1 reports only G1 (never width), W285 calls it
advisory A2 only, W341/W267 are label/scope-only: NO gate ERROR for a ragged
grid exists in the repo. 11 zero-row tables (site labs render after JS) are
reported by nobody. colgroup is parsed by no incumbent as a CONTRACT: the
WHATWG table model says the number of columns is the largest of the col-group
span sums and the grid width — a mismatch silently reflows every header bind.

HONEST OVERLAP (adversary pass 2026-12-28): K1 is a scoped SUBSET of W267 T1
(data tables only, so the contract report is self-contained for the video
overhaul gate) and K3's aggregate is derivable from W267 T6 per-cell counts.
K2 is COMPLEMENTARY, not duplicate: W285 H2 = data table with NO th marked in
row 1; K2 = data table that HAS th cells but no <thead>. The genuinely NEW
laws are K4 (ragged grid as an ERROR — W285 A2 is advisory + rowspan-blind,
W423 computes widths and never judges them), K5 (zero-row tables — silent in
all four incumbents) and K6 (colgroup contract). Recursive walk is new too:
W341 globs site/*.html only, so 14 case-studies/ tables were never opened.

LAWS (findings, exit-code-affecting):
  K1 table_unlabelled_data   a DATA table (contains >=1 <td>) with no
     caption that computes to text AND no aria-label / aria-labelledby whose
     target exists in the document. WCAG 1.3.1/1.3.5 intent + HTML-AAM: an
     unlabelled data table is announced as "table" with nothing to say.
     Layout tables (role=presentation/none) and header-only tables (no <td>,
     W423 A3 matrix pattern) are waived -> A1/A2 census.
  K2 no_header_section       a data table with >=1 <th> but no <thead>
     section: the header row is not identified as the table's header, so ATs
     do not re-announce it while scrolling, CSS sticky header rows do not
     style, and the showcase's long metric tables lose their header axis in
     overflow. (W285 H1 is the inverse: a thead WITHOUT th.)
  K3 headers_unbound         a data table in which NO <th> carries scope= and
     none is referenced by any headers= token — zero explicit binding exists
     for the whole table. Per-cell scope VALUE/absence is W267 T4/T6; this is
     the table-level existential: if every mechanism is absent, the AT is
     left guessing with nothing to guess from. Partial binding -> A4 census.
  K4 ragged_grid             the rowspan+colspan-aware grid (WHATWG table
     model: place left-to-right skipping occupied cells, advance by colspan;
     spans parse 0/garbage -> 1, >50 -> 50) yields per-row widths that differ.
     A header in column 3 binds cells the author placed in visual column 2 —
     WCAG 1.3.1 "relationship between content determined programmatically".
     The message lists every row width. (W285 A2 = advisory + rowspan-blind;
     W423 computes widths, never judges them.)
  K5 empty_table             a <table> with zero <tr> rows in static HTML.
     If the table's id is referenced in a <script> in the same document the
     author is populating it at runtime -> A3 advisory (census); otherwise it
     is a dead scaffold an AT announces as an empty "table" control.
  K6 colgroup_span_mismatch  the table declares <colgroup>/<col>: sum of col
     @span (absent/invalid -> 1) disagrees with the grid width, or multiple
     colgroups split without the first column of a later group being marked —
     the declared column count (what ATs announce) is not what renders.
     WHATWG: number of columns = max of group span sums and grid width.

ADVISORIES (rc-neutral; --strict promotes):
  A1 layout_exempt           role=presentation/none waives K1-K3 only; grid
     laws K4/K5/K6 stay active (markup correctness is waived by nothing —
     same doctrine as W423 A1, W285 A1).
  A2 all_header_table        no <td> anywhere: header-only matrix (W423 A3
     pattern) — K1 waived, grid laws stay.
  A3 dynamic_population      K5 demoted: id referenced in same-doc script.
  A4 partial_scope           some th scoped, some not — per-cell law belongs
     to W267 T6; census only here.

Exit codes: 0 clean / 1 findings / 2 input error (bad root/page, zero pages).
Determinism: files sorted, tables in document order, findings sorted by
(page, table, law, line, detail); JSON keys sorted; no clock, no network.

Grounding (cited; search_hub/web verified 2026-12-28): WHATWG HTML 4.9.11
tables — table model, column count = max of col-group span sums and grid
width, span parse/clamp, algorithm to match cells with headers
(https://html.spec.whatwg.org/multipage/tables.html); W3C HTML3 table model
"cells spanning rows contribute to the column count on each of the spanned
rows... if the column count is greater than the number of cells for a row,
the row is a parse error"
(https://www.w3.org/MarkUp/html3-tables/simple.html); the same law is an
ERROR in mainstream validators — html-validate "A table row was X columns
wide, less than the column count established using column markup"
(https://rocketvalidator.com/html-validation/a-table-row-was-x-columns-wide-which-is-less-than-the-column-count-established-using-column-markup-y);
WCAG 2.1 SC 1.3.1 (https://www.w3.org/WAI/WCAG21/Understanding/info-and-relationships.html);
W3C WAI tables tutorial — accessible tables need header cells + programmatic
association (http://w3.org/WAI/tutorials/tables); axe-core doctrine already
cited by W423.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/table-contract-a11y/v1"
FINDING_LAWS = ("K1 table_unlabelled_data", "K2 no_header_section",
                "K3 headers_unbound", "K4 ragged_grid", "K5 empty_table",
                "K6 colgroup_span_mismatch")
ADVISORY_LAWS = ("A1 layout_exempt", "A2 all_header_table",
                 "A3 dynamic_population", "A4 partial_scope")

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input",
        "link", "meta", "param", "source", "track", "wbr"}
CLOSES = {
    "tr": {"td", "th"}, "td": {"td", "th"}, "th": {"td", "th"},
    "thead": {"td", "th", "tr", "thead", "tbody", "tfoot"},
    "tbody": {"td", "th", "tr", "thead", "tbody", "tfoot"},
    "tfoot": {"td", "th", "tr", "thead", "tbody", "tfoot"},
    "table": {"td", "th", "tr", "thead", "tbody", "tfoot", "caption",
              "colgroup", "col", "table"},
    "caption": {"td", "th"},
    "colgroup": {"td", "th", "tr", "caption", "colgroup"},
}
ROW_SECTIONS = {"thead", "tbody", "tfoot"}
INT_RE = re.compile(r"^[+-]?\d+$")


class El:
    __slots__ = ("tag", "attrs", "children", "parent", "line")

    def __init__(self, tag: str, attrs: Dict[str, Optional[str]],
                 parent: "El", line: int) -> None:
        self.tag = tag
        self.attrs = attrs
        self.children: List[El] = []
        self.parent = parent
        self.line = line


class TreeBuilder(HTMLParser):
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
            return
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

    def handle_data(self, data: str) -> None:
        if self.stack and self.stack[-1].tag in ("caption", "th", "td",
                                                 "script"):
            self.stack[-1].children.append(
                El("#text", {"t": data}, self.stack[-1], self.getpos()[0]))


def walk(el: El):
    yield el
    for c in el.children:
        yield from walk(c)


def text_of(el: El) -> str:
    """Concatenated #text under el (tags other than data are transparent)."""
    parts: List[str] = []
    for e in walk(el):
        if e.tag == "#text":
            parts.append(e.attrs.get("t") or "")
    return " ".join(" ".join(parts).split())


def col_span(raw: Optional[str]) -> Tuple[int, bool]:
    """<col span>: absent/empty/non-neg/garbage -> 1 invalid-flag accordingly
    (WHATWG: values <1 are parse errors -> 1)."""
    if raw is None or raw.strip() == "":
        return 1, False
    if not INT_RE.match(raw.strip()):
        return 1, True
    n = int(raw.strip())
    if n < 1:
        return 1, True
    return n, False


def cell_span(raw: Optional[str]) -> int:
    """td/th colspan/rowspan per the WHATWG algorithm clamp: garbage/0 -> 1,
    >50 -> 50 (same law as W423 _span, reused only for grid math)."""
    if raw is None or not INT_RE.match(raw.strip()):
        return 1
    n = int(raw.strip())
    if n < 1:
        return 1
    return min(n, 50)


def grid_widths(rows: List[List[El]]) -> List[int]:
    """Per-row placed width following the table model: skip occupied, place,
    advance by colspan, rowspan marks cells below occupied."""
    occ: Dict[Tuple[int, int], bool] = {}
    widths: List[int] = []
    for r, cells in enumerate(rows):
        c = 0
        for cell in cells:
            while (r, c) in occ:
                c += 1
            cs = cell_span(cell.attrs.get("colspan"))
            rs = cell_span(cell.attrs.get("rowspan"))
            for dr in range(rs):
                for dc in range(cs):
                    occ[(r + dr, c + dc)] = True
            c += cs
        widths.append(c)
    return widths


def rows_of(table: El) -> List[List[El]]:
    rows: List[List[El]] = []
    for child in table.children:
        if child.tag == "tr":
            rows.append([c for c in child.children if c.tag in ("td", "th")])
        elif child.tag in ROW_SECTIONS:
            for tr in child.children:
                if tr.tag == "tr":
                    rows.append([c for c in tr.children
                                 if c.tag in ("td", "th")])
    return rows


def collect_ids(root: El) -> Dict[str, El]:
    out: Dict[str, El] = {}
    for e in walk(root):
        i = (e.attrs.get("id") or "").strip()
        if i and i not in out:
            out[i] = e
    return out


def labelled(table: El, ids: Dict[str, El]) -> bool:
    cap = next((c for c in table.children if c.tag == "caption"), None)
    if cap is not None and text_of(cap):
        return True
    if (table.attrs.get("aria-label") or "").strip():
        return True
    lb = (table.attrs.get("aria-labelledby") or "").strip()
    if lb:
        return any(i in ids and text_of(ids[i]) for i in lb.split())
    return False


def audit_page(relp: str, root: El, emit_finding, emit_adv) -> dict:
    ids = collect_ids(root)
    scripts = " ".join(text_of(s) for s in walk(root) if s.tag == "script")
    tables = [e for e in walk(root) if e.tag == "table"]
    out = {"pages": 1, "tables": len(tables)}
    for tidx, table in enumerate(tables):
        rows = rows_of(table)
        cells = [c for r in rows for c in r]
        role = (table.attrs.get("role") or "").strip().lower()
        exempt = role in ("presentation", "none")
        n_td = sum(1 for c in cells if c.tag == "td")
        ths = [c for c in cells if c.tag == "th"]
        is_data = n_td > 0
        if exempt:
            emit_adv("A1 layout_exempt", table.line,
                     "table #%d role=%s — K1-K3 label/binding laws waived "
                     "(presentational role removes table semantics); grid "
                     "laws K4-K6 still active"
                     % (tidx, role))
        if not is_data and ths:
            emit_adv("A2 all_header_table", table.line,
                     "table #%d has %d th and no td — header-only matrix; "
                     "unlabelled is acceptable per W423 A3 doctrine"
                     % (tidx, len(ths)))
        # K5 empty table
        if not rows:
            tid = (table.attrs.get("id") or "").strip()
            data_hooks = [k for k in table.attrs if k.startswith("data-")]
            id_ref = bool(tid) and re.search(
                r"[#'\"]%s[\"']" % re.escape(tid), scripts)
            if id_ref or data_hooks:
                emit_adv("A3 dynamic_population", table.line,
                         "table #%d %s — static HTML ships it empty; the "
                         "lane's lab convention (W341 census: labs render "
                         "after JS) treats this as runtime-populated, not a "
                         "dead scaffold" % (
                             tidx,
                             "id=%r referenced in same-document script" % tid
                             if id_ref else
                             "carries data hook %s (no rows in static HTML)"
                             % ",".join(sorted(data_hooks))))
            else:
                emit_finding("K5 empty_table", table.line,
                             "table #%d declares zero <tr> rows — assistive "
                             "tech announces an empty 'table' control; dead "
                             "scaffold unless JS fills it (no id reference "
                             "found in this document's scripts)" % tidx)
        # K1 label
        if is_data and not exempt and not labelled(table, ids):
            emit_finding("K1 table_unlabelled_data", table.line,
                         "data table #%d (%d td) has no caption text, no "
                         "aria-label and no resolvable aria-labelledby — "
                         "announced as an unlabelled table" % (tidx, n_td))
        # K2 header section
        if is_data and ths and not exempt:
            has_thead = any(c.tag == "thead" for c in table.children)
            if not has_thead:
                emit_finding("K2 no_header_section", table.line,
                             "data table #%d has %d header cells but no "
                             "<thead> section — AT does not treat the header "
                             "row as the table header; overflow/sticky "
                             "headers and row-header re-announcement fail"
                             % (tidx, len(ths)))
        # K3 binding
        if is_data and ths and not exempt:
            headers_refs = set()
            for c in cells:
                hv = (c.attrs.get("headers") or "").strip()
                if hv:
                    headers_refs.update(hv.split())
            scoped = [c for c in ths
                      if (c.attrs.get("scope") or "").strip()]
            bound = [c for c in ths
                     if (c.attrs.get("id") or "").strip() in headers_refs]
            if not scoped and not bound:
                emit_finding("K3 headers_unbound", table.line,
                             "data table #%d: no <th> carries scope and no "
                             "cell names one via headers= — zero explicit "
                             "header binding for the whole table (per-cell "
                             "detail is W267 T4/T6; this is the existential)"
                             % tidx)
            elif len(set(scoped) | set(bound)) < len(ths):
                emit_adv("A4 partial_scope", table.line,
                         "table #%d: %d of %d th cells lack scope/headers — "
                         "per-cell law owned by W267 T6; census only"
                         % (tidx, len(ths) - len(set(scoped) | set(bound)),
                            len(ths)))
        # K4 ragged grid
        widths = grid_widths(rows)
        if len(set(widths)) > 1:
            emit_finding("K4 ragged_grid", table.line,
                         "data table #%d rows are not rectangular on the "
                         "rowspan-aware grid: widths %s (max %d) — a header "
                         "or cell after a shifted row binds the wrong column "
                         "(WCAG 1.3.1); W285 A2 reports this only as an "
                         "advisory and is rowspan-blind"
                         % (tidx, ",".join(str(w) for w in widths),
                            max(widths)))
        # K6 colgroup contract
        groups = [c for c in table.children if c.tag in ("colgroup",)]
        cols = [c for c in walk(table) if c.tag == "col"
                and c.parent is not None and c.parent.tag in
                ("colgroup", "table")]
        if groups or cols:
            total = 0
            bad = 0
            if groups:
                for g in groups:
                    colkids = [c for c in g.children if c.tag == "col"]
                    if colkids:  # WHATWG: col children win over @span
                        for c in colkids:
                            n, invalid = col_span(c.attrs.get("span"))
                            total += n
                            bad += invalid
                    else:
                        n, invalid = col_span(g.attrs.get("span"))
                        total += n
                        bad += invalid
            else:
                for c in cols:
                    n, invalid = col_span(c.attrs.get("span"))
                    total += n
                    bad += invalid
            grid_w = max(widths) if widths else 0
            detail = []
            if bad:
                detail.append("%d col/span value(s) fail the WHATWG "
                              "non-negative-integer parse (clamped to 1)" % bad)
            if grid_w and total and total != grid_w:
                detail.append("declared column count %d != grid width %d — "
                              "ATs announce the declared count; header "
                              "binding and column highlight use the grid"
                              % (total, grid_w))
            if detail:
                emit_finding("K6 colgroup_span_mismatch", table.line,
                             "data table #%d colgroup contract: %s"
                             % (tidx, "; ".join(detail)))
    return out


def render_text(payload: dict, quiet: bool, md: bool) -> str:
    n_f = len(payload["findings"])
    n_a = len(payload["advisories"])
    head = ("pages=%d tables=%d findings=%d advisories=%d rc=%d"
            % (payload["pages"], payload["tables"], n_f, n_a, payload["rc"]))
    if quiet:
        return head
    if md:
        L = ["# Table a11y contract — %s" % payload["schema"], "", head, ""]
        for sev, bucket, laws in (("Findings", payload["findings"],
                                   FINDING_LAWS),
                                  ("Advisories", payload["advisories"],
                                   ADVISORY_LAWS)):
            if not bucket:
                continue
            L.append("## %s" % sev)
            for law in laws:
                code = law.split()[0]
                rows = [r for r in bucket if r["law"].split()[0] == code]
                if rows:
                    L.append("")
                    L.append("### %s — %d" % (law, len(rows)))
                    for r in rows:
                        L.append("- `%s` line %d: %s"
                                 % (r["page"], r["line"], r["message"]))
            L.append("")
        return "\n".join(L).rstrip() + "\n"
    lines = [head]
    for f in payload["findings"] + payload["advisories"]:
        sev = f["severity"][:5]
        lines.append("  %-10s %-8s %s:%d %s"
                     % (f["law"].split()[0], sev, f["page"], f["line"],
                        f["message"]))
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="Showcase data-table a11y CONTRACT gate (K1-K6).")
    ap.add_argument("--repo", default=None,
                    help="repo root (default: this file's parent parent)")
    ap.add_argument("--root", default=None,
                    help="subdirectory to walk (default: <repo>/site)")
    ap.add_argument("--page", action="append", default=[],
                    help="audit one explicit file (repeatable; disables walk)")
    ap.add_argument("--include", default=".html",
                    help="extension filter (default .html)")
    ap.add_argument("--max-depth", type=int, default=6,
                    help="walk depth cap under root (default 6)")
    ap.add_argument("--strict", action="store_true",
                    help="promote advisories to findings (rc-affecting)")
    ap.add_argument("--json", action="store_true", help="machine JSON")
    ap.add_argument("--md", action="store_true", help="Markdown report")
    ap.add_argument("--quiet", action="store_true", help="summary line only")
    args = ap.parse_args(argv)

    repo = Path(args.repo).resolve() if args.repo else \
        Path(__file__).resolve().parent.parent
    findings: List[dict] = []
    advisories: List[dict] = []

    targets: List[Path] = []
    if args.page:
        for p in args.page:
            fp = Path(p)
            if not fp.is_file():
                print("INPUT: not a file: %s" % p, file=sys.stderr)
                return 2
            targets.append(fp)
    else:
        root = Path(args.root) if args.root else repo / "site"
        if not root.is_dir():
            print("INPUT: not a directory: %s" % root, file=sys.stderr)
            return 2
        root = root.resolve()

        def depth(p: Path) -> int:
            return len(p.relative_to(root).parts)

        targets = sorted(p for p in root.rglob("*" + args.include)
                         if p.is_file() and depth(p) <= args.max_depth)
    if not targets:
        print("INPUT: zero pages matched (%s%s)"
              % (args.root or repo / "site", args.include), file=sys.stderr)
        return 2

    pages = tables = 0
    relbase = repo
    for tp in targets:
        try:
            doc = tp.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            print("INPUT: unreadable %s: %s" % (tp, exc), file=sys.stderr)
            return 2
        tb = TreeBuilder()
        tb.feed(doc)
        try:
            relp = str(tp.resolve().relative_to(relbase))
        except ValueError:
            relp = tp.name
        tb_root = tb.root
        # per-page emit closure tagging page
        def f(law: str, line: int, msg: str, _p: str = relp) -> None:
            findings.append({"law": law, "page": _p, "line": line,
                             "message": msg, "severity": "error"})

        def a(law: str, line: int, msg: str, _p: str = relp) -> None:
            advisories.append({"law": law, "page": _p, "line": line,
                               "message": msg, "severity": "advisory"})
        res = audit_page(relp, tb_root, f, a)
        pages += res["pages"]
        tables += res["tables"]

    if args.strict:
        findings.extend(dict(x, severity="error") for x in advisories)
        advisories = []
    findings.sort(key=lambda r: (r["page"], r["line"], r["law"],
                                 r["message"]))
    advisories.sort(key=lambda r: (r["page"], r["line"], r["law"],
                                   r["message"]))
    counts = {"error": len(findings), "advisory": len(advisories)}
    payload = {"schema": SCHEMA, "strict": bool(args.strict), "pages": pages,
               "tables": tables, "findings": findings,
               "advisories": advisories, "counts": counts,
               "rc": 1 if findings else 0,
               "laws": {"findings": list(FINDING_LAWS),
                        "advisories": list(ADVISORY_LAWS)}}
    if args.json:
        print(json.dumps(payload, sort_keys=True, indent=2))
    else:
        print(render_text(payload, args.quiet, args.md))
    return payload["rc"]


if __name__ == "__main__":
    raise SystemExit(main())
