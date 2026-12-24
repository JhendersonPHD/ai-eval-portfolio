#!/usr/bin/env python3
"""table_caption_a11y_cli.py — data-table labelling QUALITY audit (W267).

Read-only, stdlib-only, no network, no clock: byte-deterministic output for the
same input. Walks every ``*.html`` under the site root RECURSIVELY, parses each
document into a small element tree, and reports whether the data tables in it
carry a label that an assistive technology can actually COMPUTE, and whether
their header cells carry a scope whose VALUE is legal. Markdown or JSON.

Why this is not ``check_table_a11y.py`` (W341, schema
``l3-portfolio/table-a11y/v1``), which stays the presence gate and is cited in
every finding it owns. Five measured holes, each closed here:

1. PAGE SCOPE. ``check_table_a11y.py`` globs ``site/*.html``. The corpus has
   ``case-studies/`` and other sub-directories: **14 tables on 6 pages are never
   opened by it**, so a defect there is judged nowhere.
2. ATTRIBUTE ACCURACY. It matches ``SCOPE_RE = r"\\bscope\\s*="`` against the
   captured tag text. ``\\b`` matches after a hyphen, so an author-defined
   ``data-cs-repro-scope="artifact-only"`` (7 pages in this corpus) SATISFIES
   the ``th``-needs-``scope`` rule: an empty match counts as compliance. A DOM
   parse keys on the real ``scope`` attribute name, so a hyphen-prefixed
   attribute can never stand in for it.
3. PRESENCE vs COMPUTABILITY. A regex only proves the text ``aria-label=``
   appeared. ``aria-label=""``, ``aria-label=" "`` and
   ``<caption></caption>`` all pass it while contributing NOTHING to the
   accessible name. Here a label counts only if it yields non-empty text.
4. VALUE LAWS. It never checks what ``scope=`` says. ``scope="banana"`` passes
   it. Screen readers accept only ``row`` / ``col`` / ``rowgroup`` /
   ``colgroup`` (SSA ANDI "Scope Value Invalid"; axe-core ``scope-attr-valid``);
   an illegal value is treated as ABSENT, not as compliance.
5. SCRIPT TEXT. Its ``th_tags_total`` counts ``<th`` anywhere in the file,
   including 36 occurrences inside ``<script>`` strings in this corpus — a census
   that does not describe the rendered document. ``html.parser`` treats
   ``<script>``/``<style>`` as raw text, so they are not elements and cannot be
   counted as headers.

It also owns laws no script in this repo has: a header cell with no accessible
content (WebAIM: "Header cells are never empty"), a ``<caption>`` with no text,
an empty ``aria-label`` value, an illegal ``scope`` value, and a ``<caption>``
that is a table child at all.

Accessible-name precedence for ``<table>`` (WHATWG HTML + Core-AAM): the
computed name comes from ``aria-labelledby``, then ``aria-label``, then the first
``<caption>``; ``summary`` is obsolete and contributes nothing. So a caption
ALONE is a visible, discoverable label, while an ARIA label SILENCES a caption —
the reason T8 is an advisory and not a finding.

LAWS (finding = exit-code-affecting; advisory = census/quality only):

  T1 ``table_unlabelled``      no caption and no aria-label/aria-labelledby that
                               computes to text. The table is announced as
                               "table" with nothing identifying it.
  T2 ``caption_empty``         a ``<caption>`` exists but yields no text (only
                               whitespace / empty inline markup). Present-in-
                               source, absent-to-the-user: the worst case for a
                               regex gate, which scores it clean.
  T3 ``aria_value_empty``      ``aria-label=``/``aria-labelledby=`` is on the tag
                               with an empty or whitespace value. Declared-but-
                               dead; an author meant to fill it in.
  T4 ``scope_value_invalid``   ``scope`` present with a value outside row|col|
                               rowgroup|colgroup (case-insensitive) — the AT
                               ignores it, so it behaves as T6 + a lie in source.
  T5 ``th_empty_header``       a ``<th>`` with no text, no ``title``, no
                               ``aria-label`` and no img[alt]. A column header
                               that is blank leaves every cell in that column
                               unidentifiable. (Two exist in this corpus today.)
  T6 ``th_missing_scope``      a ``<th>`` carrying no usable ``scope`` (absent,
                               empty, or invalid via T4). Real attribute only.
  T7 ``caption_detached``      a ``<caption>`` that is not a child of any
                               ``<table>`` (closed early, or written outside the
                               table). It renders as loose text and names
                               nothing.
  T10 ``caption_not_first``    ADVISORY. ``<caption>`` is a table child but not
                               the first one. The table content model requires
                               it first and the parser calls a late one a parse
                               error, but ``HTMLTableElement.caption`` is "the
                               first caption element child", so the accessible
                               name still computes — a validity defect, not a
                               silent one, which is why it does not gate CI.
  T8 ``caption_and_aria``      ADVISORY. Both a caption and an ARIA label — the
                               ARIA name wins and the visible caption is
                               dropped from the announcement, splitting what
                               sighted and screen-reader users are told.
  A1 ``layout_table_exempt``   census: ``role=presentation``/``none`` waives the
                               scoping/label laws for that table (ARIA 1.2: the
                               presentational role removes the table semantics,
                               so there is no header axis to scope).
  T9 ``labelledby_unresolved`` ``aria-labelledby`` references an id not present
                               in the page. Extends W341 T3 to the pages W341
                               never opens.

  A2 ``obsolete_summary``      ADVISORY: a ``summary`` attribute, which is
                               obsolete and does nothing in any current AT.
  A3 ``th_in_script``          census: ``<th`` text inside ``<script>``/``<style>``
                               that a tag-counting audit would report as a DOM
                               header. Reported so the two audits' numbers can
                               be reconciled rather than argued about.

Exit codes: ``0`` clean (no findings) · ``1`` one or more findings (advisories
too, under ``--strict-advisories``) · ``2`` InputLaw: bad path, unreadable page,
or an empty corpus.

CLI:
  table_caption_a11y_cli.py [--root PATH] [--page P ...] [--json]
                            [--md-out F] [--json-out F] [--strict-advisories]
                            [--max-rows N]
  ``--root`` defaults to ``<repo>/site``; findings sort by (page, table, rule,
  detail) so the report is stable across runs and machine-diffable.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

SCHEMA = "l3-portfolio/table-caption-a11y/v1"

VOID = frozenset({
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link",
    "meta", "param", "source", "track", "wbr",
})
SCOPE_LEGAL = frozenset({"row", "col", "rowgroup", "colgroup"})
FINDING_RULES = (
    "T1 table_unlabelled",
    "T2 caption_empty",
    "T3 aria_value_empty",
    "T4 scope_value_invalid",
    "T5 th_empty_header",
    "T6 th_missing_scope",
    "T7 caption_detached",
    "T9 labelledby_unresolved",
)
ADVISORY_RULES = ("T8 caption_and_aria", "T10 caption_not_first",
                  "A2 obsolete_summary")
RULE_ORDER = {r: i for i, r in enumerate(FINDING_RULES + ADVISORY_RULES)}


class InputLaw(Exception):
    """Bad invocation or unreadable corpus: rc 2, never a silent pass."""


# --------------------------------------------------------------------------
# element model
# --------------------------------------------------------------------------

class El(dict):
    """A parsed element: tag, attrs (lower-cased names, None-valued attrs
    normalised to ""), children, own text, source position."""

    @property
    def tag(self) -> str:
        return self["tag"]

    @property
    def attrs(self) -> Dict[str, str]:
        return self["attrs"]

    @property
    def kids(self) -> List["El"]:
        return self["kids"]

    @property
    def pos(self) -> Tuple[int, int]:
        return self["pos"]


def _el(tag: str, attrs: Sequence[Tuple[str, Optional[str]]],
        pos: Tuple[int, int]) -> El:
    d: Dict[str, str] = {}
    for name, value in attrs:
        key = name.lower()
        # Later duplicates lose: the HTML parser keeps the FIRST value for a
        # repeated attribute, and a repeated aria-label is not our law.
        if key not in d:
            d[key] = "" if value is None else value
    return El(tag=tag.lower(), attrs=d, kids=[], text="", pos=pos)


class TableDoc(HTMLParser):
    """Small robust-enough DOM builder.

    ``<script>``/``<style>`` bodies are CDATA to ``html.parser``: their tag text
    is collected separately (A3) instead of being mistaken for elements, which is
    exactly the error the tag-counting predecessor makes.
    """

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root: El = _el("#document", (), (0, 0))
        self.stack: List[El] = [self.root]
        self.ids: set[str] = set()
        self.raw_tags = 0          # <table>/<th> text inside raw-text elements
        self._raw: Optional[str] = None

    # -- parsing ----------------------------------------------------------
    def handle_starttag(self, tag: str, attrs) -> None:  # noqa: N802
        tag = tag.lower()
        if tag in VOID:
            self._place(_el(tag, attrs, self.getpos()))
            return
        el = _el(tag, attrs, self.getpos())
        if "id" in el.attrs and el.attrs["id"].strip():
            self.ids.add(el.attrs["id"].strip())
        self._place(el)
        self.stack.append(el)
        if tag in ("script", "style", "textarea", "title"):
            self.set_cdata_mode(tag)
            self._raw = tag

    def handle_startendtag(self, tag: str, attrs) -> None:  # noqa: N802
        self.handle_starttag(tag, attrs)
        if tag.lower() not in VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag: str) -> None:  # noqa: N802
        tag = tag.lower()
        if tag in ("script", "style", "textarea", "title"):
            self._raw = None
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i]["tag"] == tag:
                del self.stack[i:]
                return
        # No matching open: ignore (a stray close tag must not abort the audit).

    def handle_data(self, data: str) -> None:  # noqa: N802
        if self._raw is not None:
            self.raw_tags += len(re.findall(r"<(?:table|th)\b", data, re.I))
            return
        if data.strip():
            self.stack[-1]["text"] += data

    def _place(self, el: El) -> None:
        self.stack[-1]["kids"].append(el)


def walk(el: El) -> Iterable[El]:
    yield el
    for kid in el["kids"]:
        yield from walk(kid)


def accessible_text(el: El) -> str:
    """Visible text of a subtree, entities already resolved by the parser."""
    if el["tag"] in ("script", "style"):
        return ""
    parts = [el["text"]]
    for kid in el["kids"]:
        parts.append(accessible_text(kid))
    return " ".join(" ".join(parts).split())


def has_image_label(el: El) -> bool:
    """An ``<img alt="...">`` (or a title) inside a header cell is content."""
    for sub in walk(el):
        if sub["tag"] == "img" and sub["attrs"].get("alt", "").strip():
            return True
    return False


# --------------------------------------------------------------------------
# per-table audit
# --------------------------------------------------------------------------

def line_of(pos: Tuple[int, int]) -> int:
    return pos[0] if pos and pos[0] else 1


def audit_table(tb: El, doc: TableDoc, page_rel: str, index: int,
                ) -> Tuple[List[dict], dict]:
    """Return (rows, census) for one ``<table>``."""
    rows: List[dict] = []
    attrs = tb["attrs"]

    def emit(rule: str, detail: str, pos: Tuple[int, int]) -> None:
        rows.append({
            "rule": rule, "page": page_rel, "table": index,
            "line": line_of(pos), "detail": detail,
        })

    # -- label resolution, in accessible-name precedence order ------------
    # aria-labelledby > aria-label > caption (WHATWG HTML / Core-AAM). A label
    # counts only if it COMPUTES to text; the attribute merely being present is
    # what the presence-only predecessor accepts.
    decorative = tb["attrs"].get("role", "").strip().lower() in (
        "presentation", "none")
    aria_name = ""
    aria_kind = ""
    winner = next((n for n in ("aria-labelledby", "aria-label") if n in attrs),
                  "")
    if winner:
        aria_kind = winner
        value = attrs[winner].strip()
        if not value:
            emit("T3 aria_value_empty",
                 "table #%d declares %s with an empty value — it contributes "
                 "no accessible name, yet a presence-only regex gate scores "
                 "this table as labelled" % (index, winner),
                 tb["pos"])
        elif winner == "aria-label":
            aria_name = value
        else:
            refs = value.split()
            missing = [r for r in refs if r not in doc.ids]
            for ref in missing:
                emit("T9 labelledby_unresolved",
                     'table #%d aria-labelledby references id="%s" which does '
                     "not exist in this page" % (index, ref),
                     tb["pos"])
            by_id: Dict[str, str] = {}
            for node in walk(doc.root):
                nid = node["attrs"].get("id", "").strip()
                if nid in refs and nid:
                    by_id.setdefault(nid, accessible_text(node))
            aria_name = " ".join(by_id[r] for r in refs
                                 if by_id.get(r, "").strip()).strip()
            if refs and not missing and not aria_name:
                emit("T3 aria_value_empty",
                     "table #%d aria-labelledby resolves to id(s) %s, all of "
                     "which are empty — no name is computed"
                     % (index, " ".join(refs)), tb["pos"])

    caption = next((k for k in tb["kids"] if k["tag"] == "caption"), None)
    caption_text = accessible_text(caption) if caption is not None else ""
    if caption is not None and not caption_text:
        emit("T2 caption_empty",
             "table #%d <caption> at line %d has no text — present in source, "
             "silent to a screen reader" % (index, line_of(caption["pos"])),
             caption["pos"])
    if caption is not None and tb["kids"] and tb["kids"][0] is not caption:
        emit("T10 caption_not_first",
             "table #%d <caption> is not the table's first child (it follows "
             "<%s>): the table content model puts caption first and the parser "
             "logs a late one as a parse error, though the accessible name "
             "still resolves because HTMLTableElement.caption is the first "
             "caption child" % (index, tb["kids"][0]["tag"]),
             caption["pos"])
    if "summary" in attrs:
        emit("A2 obsolete_summary",
             "table #%d carries the obsolete summary attribute — no current AT "
             "announces it" % index, tb["pos"])
    # Decorative tables waive the AT-semantics laws (T1/T2/T3/T4/T5/T6/T8): a
    # role=presentation table has no header axis to scope and no name to
    # announce. Markup-correctness laws (T7/T9) still fire.
    if caption is not None and aria_name and not decorative:
        emit("T8 caption_and_aria",
             "table #%d has both a <caption> and %s; the ARIA name wins, so the "
             "visible caption is dropped from the announcement and sighted and "
             "screen-reader users are told different things" % (index, aria_kind),
             caption["pos"])
    labelled = bool(caption_text or aria_name)
    if not labelled and not decorative:
        snippet = " ".join('%s="%s"' % (k, v) for k, v in sorted(attrs.items())
                           if k in ("class", "id"))[:56]
        emit("T1 table_unlabelled",
             "table #%d has no <caption> and no aria-label/aria-labelledby that "
             "computes to text%s" % (index, f" (attrs: {snippet})" if snippet
                                     else ""),
             tb["pos"])

    # -- header cells -----------------------------------------------------
    th_total = 0
    th_scoped = 0
    for th in (e for e in walk(tb) if e["tag"] == "th"):
        th_total += 1
        scope_attr = th["attrs"].get("scope")
        scope_val = (scope_attr or "").strip().lower()
        if scope_attr is None:
            if not decorative:
                emit("T6 th_missing_scope",
                     "table #%d <th> at line %d has no scope attribute"
                     % (index, line_of(th["pos"])), th["pos"])
        elif scope_val in SCOPE_LEGAL:
            th_scoped += 1
        elif not scope_val:
            if not decorative:
                emit("T6 th_missing_scope",
                     'table #%d <th> at line %d has scope="" (empty) — the AT '
                     "treats it as absent" % (index, line_of(th["pos"])),
                     th["pos"])
        else:
            # One row, not two: T4 already explains that the axis is unset, and
            # a duplicate T6 for the same cell would bury other findings.
            emit("T4 scope_value_invalid",
                 "table #%d <th> at line %d has scope=%r; legal values are "
                 "row | col | rowgroup | colgroup, so assistive tech ignores it "
                 "and the axis stays unscoped"
                 % (index, line_of(th["pos"]), scope_attr.strip()), th["pos"])
        if decorative:
            continue
        if not accessible_text(th) and not has_image_label(th) \
                and not th["attrs"].get("title", "").strip() \
                and not th["attrs"].get("aria-label", "").strip():
            emit("T5 th_empty_header",
                 "table #%d <th> at line %d has no header content — every cell "
                 "on that axis is announced against a blank header"
                 % (index, line_of(th["pos"])), th["pos"])

    census = {
        "table": index,
        "line": line_of(tb["pos"]),
        "labelled": labelled,
        "label_source": ("aria" if aria_name else
                         "caption" if caption_text else "none"),
        "decorative": decorative,
        "th": th_total,
        "th_scoped": th_scoped,
    }
    if decorative:
        census["exempt_note"] = "role=%s — scoping laws waived (A1)" % (
            attrs.get("role", "").strip().lower())
    return rows, census


# --------------------------------------------------------------------------
# page + corpus
# --------------------------------------------------------------------------

def parse_pages(root: Path, only: Sequence[str]) -> List[Path]:
    if not root.is_dir():
        raise InputLaw(f"root is not a directory: {root}")
    if only:
        pages: List[Path] = []
        for name in only:
            cand = (root / name) if not Path(name).is_absolute() else Path(name)
            try:
                cand.resolve().relative_to(root.resolve())
            except ValueError:
                raise InputLaw(f"--page escapes the root: {name}") from None
            if not cand.is_file():
                raise InputLaw(f"--page is not a file: {name}")
            pages.append(cand)
        return sorted(set(pages), key=lambda p: str(p.relative_to(root)))
    pages = sorted(p for p in root.rglob("*.html") if p.is_file())
    if not pages:
        raise InputLaw(f"no *.html under {root}")
    return pages


def read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        # A page this repo cannot decode is a corpus defect, not a licence to
        # guess: fail closed so the audit never reports a silent pass.
        raise InputLaw(f"page is not valid UTF-8: {path}") from None
    except OSError as exc:
        raise InputLaw(f"cannot read {path}: {exc}") from None


def audit_page(path: Path, root: Path) -> Tuple[List[dict], dict]:
    text = read_text(path)
    doc = TableDoc()
    doc.feed(text)
    doc.close()
    page_rel = path.relative_to(root).as_posix()
    tables = [e for e in walk(doc.root) if e["tag"] == "table"]
    rows: List[dict] = []
    censuses: List[dict] = []
    for index, tb in enumerate(tables, start=1):
        r, c = audit_table(tb, doc, page_rel, index)
        rows.extend(r)
        censuses.append(c)
    # Page-level law the per-table walk cannot see: a <caption> that is not a
    # child of any <table> (early </table>, or written between tables). It
    # renders as loose text and names nothing — the dead-label case.
    attached = {id(k) for tb in tables for k in walk(tb)}
    for orphan in (e for e in walk(doc.root)
                   if e["tag"] == "caption" and id(e) not in attached):
        rows.append({
            "rule": "T7 caption_detached", "page": page_rel, "table": 0,
            "line": line_of(orphan["pos"]),
            "detail": "<caption> at line %d is not inside any <table> — it "
                      "renders as loose text and gives no table an accessible "
                      "name" % line_of(orphan["pos"]),
        })
    census = {
        "page": page_rel,
        "tables": len(tables),
        "th": sum(c["th"] for c in censuses),
        "th_scoped": sum(c["th_scoped"] for c in censuses),
        "labelled": sum(1 for c in censuses if c["labelled"]),
        "decorative": sum(1 for c in censuses if c["decorative"]),
        "raw_tags_in_script": doc.raw_tags,
        "tables_detail": censuses,
    }
    return rows, census


def sort_rows(rows: Iterable[dict]) -> List[dict]:
    return sorted(rows, key=lambda r: (r["page"], r["table"],
                                        RULE_ORDER.get(r["rule"], 99),
                                        r["line"], r["detail"]))


def build_report(root: Path, pages: Sequence[Path]) -> dict:
    findings: List[dict] = []
    advisories: List[dict] = []
    page_rows: List[dict] = []
    totals = {
        "pages": 0, "tables": 0, "th": 0, "th_scoped": 0, "labelled": 0,
        "decorative": 0, "raw_tags_in_script": 0,
    }
    for page in pages:
        rows, census = audit_page(page, root)
        totals["pages"] += 1
        for key in ("tables", "th", "th_scoped", "labelled", "decorative",
                    "raw_tags_in_script"):
            totals[key] += census[key]
        findings.extend(r for r in rows if r["rule"] in FINDING_RULES)
        advisories.extend(r for r in rows if r["rule"] not in FINDING_RULES)
        if census["tables"]:
            page_rows.append(census)
    rule_counts = {r.split()[0]: 0 for r in FINDING_RULES + ADVISORY_RULES}
    for row in findings + advisories:
        rule_counts[row["rule"].split()[0]] += 1
    return {
        "schema": SCHEMA,
        "root": root.name or str(root),
        "census": {
            "pages": totals["pages"],
            "tables": totals["tables"],
            "pages_with_tables": len(page_rows),
            "th": totals["th"],
            "th_scoped": totals["th_scoped"],
            "labelled_tables": totals["labelled"],
            "decorative_tables": totals["decorative"],
            "th_text_in_script": totals["raw_tags_in_script"],
            "rules": rule_counts,
        },
        "pages": page_rows,
        "findings": sort_rows(findings),
        "advisories": sort_rows(advisories),
    }


def render_md(report: dict, strict: bool) -> str:
    c = report["census"]
    out = [
        "# Table caption / scope accessibility audit",
        "",
        f"Schema `{report['schema']}` · root `{report['root']}` · recursive "
        "`*.html`",
        "",
        "This gate judges label *computability* and `scope` legality. "
        "`check_table_a11y.py` (schema `l3-portfolio/table-a11y/v1`) remains the "
        "presence gate over `site/*.html`; this one reaches sub-directories and "
        "reads parsed attributes, so its counts are deliberately different.",
        "",
        "## Census",
        "",
        "| metric | value |",
        "|---|---|",
        f"| pages | {c['pages']} |",
        f"| pages with tables | {c['pages_with_tables']} |",
        f"| tables | {c['tables']} |",
        f"| tables with a computed label | {c['labelled_tables']} |",
        f"| decorative tables (role=presentation/none) | "
        f"{c['decorative_tables']} |",
        f"| `<th>` elements | {c['th']} |",
        f"| `<th>` with a legal `scope` | {c['th_scoped']} |",
        f"| `<table>`/`<th>` text inside `<script>` (not elements; A3) | "
        f"{c['th_text_in_script']} |",
        f"| findings | {len(report['findings'])} |",
        f"| advisories | {len(report['advisories'])} |",
        "",
        "## Rule counts",
        "",
        "| rule | count |",
        "|---|---|",
    ]
    for rule in FINDING_RULES + ADVISORY_RULES:
        out.append(f"| `{rule}` | {c['rules'][rule.split()[0]]} |")
    out += ["", "## Tables", "",
            "| page | line | tables | labelled | th | th scoped | decorative |",
            "|---|---|---|---|---|---|---|"]
    for page in report["pages"]:
        first = min((t["line"] for t in page["tables_detail"]), default=0)
        out.append("| `%s` | %d | %d | %d | %d | %d | %d |" % (
            page["page"], first, page["tables"], page["labelled"],
            page["th"], page["th_scoped"], page["decorative"]))
    if not report["pages"]:
        out.append("| _none_ | | | | | | |")
    out += ["", "## Findings", ""]
    if report["findings"]:
        for row in report["findings"]:
            out.append("* **%s** `%s:%d` (table %d) — %s" % (
                row["rule"], row["page"], row["line"], row["table"],
                row["detail"]))
    else:
        out.append("None.")
    out += ["", "## Advisories", ""]
    if report["advisories"]:
        for row in report["advisories"]:
            out.append("* **%s** `%s:%d` (table %d) — %s" % (
                row["rule"], row["page"], row["line"], row["table"],
                row["detail"]))
    else:
        out.append("None.")
    if strict:
        out += ["", "_`--strict-advisories`: advisories affect the exit code._"]
    return "\n".join(out) + "\n"


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="table_caption_a11y_cli.py",
        description="Audit whether HTML data tables carry a COMPUTABLE label "
                    "and legal `scope` values; emit Markdown/JSON. Read-only.")
    ap.add_argument("--root", default=None,
                    help="site root to audit (default: <repo>/site)")
    ap.add_argument("--repo", default=None,
                    help="repo root, used to derive the default site root")
    ap.add_argument("--page", action="append", default=[],
                    metavar="PATH",
                    help="audit only these page(s), relative to --root")
    ap.add_argument("--json", action="store_true",
                    help="print the JSON report to stdout")
    ap.add_argument("--md", action="store_true", help="print Markdown to stdout")
    ap.add_argument("--md-out", default=None, metavar="FILE",
                    help="write the Markdown report to FILE")
    ap.add_argument("--json-out", default=None, metavar="FILE",
                    help="write the JSON report to FILE")
    ap.add_argument("--strict-advisories", action="store_true",
                    help="advisories also set the exit code to 1")
    ap.add_argument("--max-rows", type=int, default=0, metavar="N",
                    help="truncate the stdout listing to N rows (files always "
                         "get the full report)")
    args = ap.parse_args(list(argv) if argv is not None else sys.argv[1:])

    here = Path(__file__).resolve().parent
    repo = Path(args.repo).resolve() if args.repo else here.parent
    root = Path(args.root) if args.root else repo / "site"
    root = root.resolve()
    try:
        pages = parse_pages(root, args.page)
        report = build_report(root, pages)
    except InputLaw as exc:
        print(f"rc2 InputLaw: {exc}", file=sys.stderr)
        return 2

    findings = report["findings"]
    advisories = report["advisories"]
    rc = 1 if (findings or (args.strict_advisories and advisories)) else 0

    if args.json:
        text = json.dumps(report, indent=1)
        print(text if not args.max_rows else text[:args.max_rows * 200])
    elif args.md:
        print(render_md(report, args.strict_advisories))
    else:
        c = report["census"]
        shown = findings if not args.max_rows else findings[:args.max_rows]
        for row in shown:
            print("%s:%d [table %d] %s — %s" % (
                row["page"], row["line"], row["table"], row["rule"],
                row["detail"]))
        print("pages=%d tables=%d labelled=%d th=%d th_scoped=%d "
              "findings=%d advisories=%d rc=%d" % (
                  c["pages"], c["tables"], c["labelled_tables"], c["th"],
                  c["th_scoped"], len(findings), len(advisories), rc))

    if args.md_out:
        Path(args.md_out).write_text(render_md(report, args.strict_advisories),
                                     encoding="utf-8")
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(report, indent=1) + "\n",
                                       encoding="utf-8")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
