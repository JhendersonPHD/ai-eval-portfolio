#!/usr/bin/env python3
"""check_inline_svg_a11y.py — inline-<svg> aria/title accessibility audit CLI
(HTML -> MD + JSON).

Wave 175 (2026-12-22) — ``mm4_ci_portfolio``.

Reads every page under ``--root`` (default ``site``, glob ``**/*.html`` — the
case-study subtree carries inline charts, the W174 glob lesson), parses each
page with ``html.parser`` in ONE pass (no DOM, no JS, no CSS), and judges
every inline ``<svg>`` element against the two accessible shapes a portfolio
chart may ship:

  DECORATIVE  ``aria-hidden="true"`` (or ``role="presentation"``/``role="none"``)
              — the graphic is removed from the accessibility tree; nothing
              inside it is announced. Legal for pure ornament (icon lightning
              bolts, background flourishes).
  NAMED       ``role="img"`` PLUS an accessible name from, in precedence
              order: a non-empty ``aria-label``, an ``aria-labelledby`` whose
              referenced element(s) carry non-empty text, or a non-empty
              descendant ``<title>``. The screen reader announces the name
              and nothing else — the chart's interior text stays silent.

WHY THIS CLI EXISTS (divergence stated, not implied)
----------------------------------------------------
* ``scripts/check_svg_charts.py`` (et6 w289) owns STANDALONE ``*.svg`` FILES
  (title/desc/viewBox laws) and documents inline ``<svg>`` blocks as
  out-of-scope for it — this CLI is exactly that out-of-scope half.
* ``scripts/check_svg_contrast.py`` (W173) owns standalone-SVG colour
  contrast, not the accessibility-tree shape of inline markup.
* ``scripts/check_breadcrumb_jsonld.py`` (W174), ``check_seo_meta.py`` and
  the other page-level auditors never look at ``<svg>`` attributes.

LAWS
----
Findings (change the exit code), one per offending ``<svg>`` element:

* ``S1 svg_missing_role`` — the element carries neither ``role="img"`` (or
  ``role="presentation"``/``"none"``) nor ``aria-hidden="true"``. A bare inline
  ``<svg>`` has undefined screen-reader behaviour: some ATs announce its
  interior text node-by-node, some read it as an unnamed graphics document.
  The two legal shapes must be chosen explicitly.
* ``S2 svg_role_img_unnamed`` — ``role="img"`` but NO name source at all
  (no ``aria-label`` attribute, no ``aria-labelledby``, no ``<title>``
  descendant). An image role without a name announces nothing useful.
* ``S3 svg_name_empty_or_dangling`` — a name source exists but yields no
  text: ``aria-label=""``/whitespace, an ``aria-labelledby`` id that resolves
  to no element on the page (or to an element with empty text), or an empty
  ``<title>``. Fires only when NO source yields a non-empty name (a valid
  ``aria-label`` next to an empty ``<title>`` is a pass — precedence).

Advisories (never change the exit code — W169 D1 / W172 C1 / W174 A-law
precedent):

* ``A1 svg_hidden_and_role_img`` — ``aria-hidden="true"`` together with
  ``role="img"``: contradictory intent. ``aria-hidden`` wins (the element is
  decorative), so this is recorded, not failed; the author should delete one
  of the two attributes.

RESOLUTION LAW
--------------
``aria-labelledby`` accepts MULTIPLE space-separated ids and concatenates the
resolved texts in listed order; at least one non-empty resolution names the
graphic (a dangling id among valid ones is not an error). A ``<title>``
descendant is attributed to the INNERMOST open ``<svg>`` at the moment the
``<title>`` starts (the first-child convention), so a nested decorative
``<svg>`` never steals its parent chart's name. Id resolution is page-wide and
deferred until the page is fully parsed, so a ``<labelledby>`` target defined
BELOW the graphic still resolves.

No CSS is applied and no JS is executed: ``html.parser`` reads the markup in
one pass, so a chart injected only by client-side JS is invisible to this CLI
(documented limit, not a defect).

Exit-code law: ``0`` clean · ``2`` findings · ``1`` usage/IO error
(W172/W173/W174 convention).

Pure stdlib (``argparse``, ``html.parser``, ``json``, ``pathlib``), read-only,
offline, deterministic (findings/advisories/svg rows sorted by page, line,
law).

Usage::

    python3 scripts/check_inline_svg_a11y.py --root site --quiet \
        --md reports/inline-svg-a11y.md \
        --json reports/inline-svg-a11y.json
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/inline-svg-a11y/v1"

DECORATIVE_ROLES = ("presentation", "none")
VOID_TAGS = frozenset((
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link",
    "meta", "param", "source", "track", "wbr",
))


# --------------------------------------------------------------------------
# records
# --------------------------------------------------------------------------
@dataclass
class SvgRecord:
    """One inline ``<svg>`` element, exactly as parsed."""
    line: int = 0
    attrs: Dict[str, Optional[str]] = field(default_factory=dict)
    depth: int = 0            # nesting depth inside other <svg> elements
    title_text: Optional[str] = None   # descendant <title>, innermost-svg rule
    shape: str = "violation"  # decorative | named | violation
    laws: List[str] = field(default_factory=list)
    name_source: Optional[str] = None
    name_preview: str = ""


@dataclass
class PageAudit:
    page: str = ""
    ids: Dict[str, str] = field(default_factory=dict)  # id -> text, page-wide
    records: List[SvgRecord] = field(default_factory=list)
    findings: List[Dict[str, Any]] = field(default_factory=list)
    advisories: List[Dict[str, Any]] = field(default_factory=list)


class _Collector(HTMLParser):
    """One-pass collector: svg records + page-wide id->text map.

    Every open element keeps its own text buffer fed by ALL descendant data
    (so an ``aria-labelledby`` target's text includes nested content); on the
    matching end tag an element with an ``id`` publishes its buffer. A
    ``<title>`` start tag is attributed to the innermost open ``<svg>`` (or to
    nothing when no svg is open — head titles are ignored).
    """

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        # frame = [tag, attrs(dict), id, buffers(list)] (+ rec appended for <svg>)
        self._stack: List[List[Any]] = []
        self._ids: Dict[str, str] = {}
        self._svg_stack: List[List[Any]] = []  # frames of open <svg> elements
        self._pending: List[SvgRecord] = []    # parse order, drained by parse_page
        self._title_owner: Optional[SvgRecord] = None
        self._title_owner_frame: Optional[List[Any]] = None

    # -- helpers ----------------------------------------------------------
    def _push(self, tag: str, attrs: Dict[str, Optional[str]]) -> List[Any]:
        frame: List[Any] = [tag, dict(attrs), attrs.get("id"), []]
        self._stack.append(frame)
        return frame

    def _feed(self, data: str) -> None:
        for frame in self._stack:
            frame[3].append(data)

    def _publish_id(self, frame: List[Any]) -> None:
        if frame[2]:
            text = "".join(frame[3]).strip()
            # first id wins a duplicate (deterministic; duplicates are rare
            # and the labelledby law only needs SOME resolvable target)
            self._ids.setdefault(frame[2], text)

    def _pop_to(self, tag: str) -> None:
        """Pop frames up to and including the nearest open ``tag``."""
        for i in range(len(self._stack) - 1, -1, -1):
            if self._stack[i][0] == tag:
                closed = self._stack[i:]
                del self._stack[i:]
                for frame in closed:
                    self._publish_id(frame)
                    if frame[0] == "svg":
                        for j, open_frame in enumerate(self._svg_stack):
                            if open_frame is frame:  # identity, not == (dup attrs)
                                del self._svg_stack[j]
                                break
                    if (frame[0] == "title"
                            and frame is self._title_owner_frame):
                        if self._title_owner is not None:
                            self._title_owner.title_text = "".join(frame[3]).strip()
                        self._title_owner = None
                        self._title_owner_frame = None
                return

    # -- HTMLParser hooks ---------------------------------------------------
    def handle_starttag(self, tag: str,
                        attrs: List[Tuple[str, Optional[str]]]) -> None:
        attr_dict = {k: v for k, v in attrs}
        line = self.getpos()[0]
        frame = self._push(tag, attr_dict)
        if tag == "svg":
            rec = SvgRecord(line=line, attrs=attr_dict,
                            depth=len(self._svg_stack))
            self._svg_stack.append(frame)
            frame.append(rec)
            self._pending.append(rec)
        elif tag == "title" and self._svg_stack:
            self._title_owner = self._svg_stack[-1][4]
            self._title_owner_frame = frame

    def handle_startendtag(self, tag: str,
                           attrs: List[Tuple[str, Optional[str]]]) -> None:
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    def handle_endtag(self, tag: str) -> None:
        if tag in VOID_TAGS:
            return
        self._pop_to(tag)

    def handle_data(self, data: str) -> None:
        self._feed(data)


def parse_page(path: Path, rel: str) -> Tuple[PageAudit, List[str]]:
    """Parse one HTML file; return its audit plus read/parse error lines."""
    audit = PageAudit(page=rel)
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        return audit, [f"read_error: {exc}"]
    collector = _Collector()
    try:
        collector.feed(text)
        collector.close()
    except AssertionError as exc:  # html.parser's own lenient failures
        return audit, [f"parse_error: {exc}"]
    audit.records = collector._pending  # noqa: SLF001 (documented wiring)
    audit.ids = collector._ids          # noqa: SLF001
    return audit, []


# --------------------------------------------------------------------------
# judging
# --------------------------------------------------------------------------
def _attr(attrs: Dict[str, Optional[str]], name: str) -> str:
    v = attrs.get(name)
    return v.strip() if isinstance(v, str) else ""


def _labelledby_texts(ids: Dict[str, str],
                      raw: str) -> Tuple[List[str], List[str]]:
    """Resolve space-separated labelledby ids -> (non-empty texts, dangling ids)."""
    texts: List[str] = []
    dangling: List[str] = []
    for ref in raw.split():
        t = ids.get(ref)
        if t is None or not t.strip():
            dangling.append(ref)
        else:
            texts.append(t.strip())
    return texts, dangling


def judge_svg(rec: SvgRecord, ids: Dict[str, str]) -> List[Dict[str, Any]]:
    """Attach ``shape``/``laws``/``name_source`` to one record; return findings."""
    findings: List[Dict[str, Any]] = []
    hidden = _attr(rec.attrs, "aria-hidden").lower() == "true"
    role = _attr(rec.attrs, "role").lower()

    if hidden:
        rec.shape = "decorative"
        if role == "img":
            rec.laws.append("A1")
            findings.append({
                "law": "A1", "code": "svg_hidden_and_role_img",
                "page": "", "line": rec.line, "shape": "decorative",
                "detail": (f"<svg> at line {rec.line} carries aria-hidden=\"true\" "
                           "AND role=\"img\"; aria-hidden wins (decorative) — "
                           "delete one attribute"),
            })
        return findings

    if role in DECORATIVE_ROLES:
        rec.shape = "decorative"
        return findings

    if role != "img":
        rec.shape = "violation"
        rec.laws.append("S1")
        findings.append({
            "law": "S1", "code": "svg_missing_role",
            "page": "", "line": rec.line, "shape": "violation",
            "detail": (f"<svg> at line {rec.line} carries neither role=\"img\" "
                       "(nor presentation/none) nor aria-hidden=\"true\" — "
                       "screen-reader behaviour is undefined"),
        })
        return findings

    # role="img": resolve the accessible name by precedence.
    label = rec.attrs.get("aria-label")
    if isinstance(label, str) and label.strip():
        rec.shape = "named"
        rec.name_source = "aria-label"
        rec.name_preview = label.strip()[:80]
        return findings

    sources: List[str] = []  # name sources present but not yet naming
    labelledby_raw = _attr(rec.attrs, "aria-labelledby")
    if labelledby_raw:
        texts, dangling = _labelledby_texts(ids, labelledby_raw)
        if texts:
            rec.shape = "named"
            rec.name_source = "aria-labelledby"
            rec.name_preview = " ".join(texts)[:80]
            return findings
        sources.append("aria-labelledby"
                       + (f" dangling [{', '.join(dangling)}]" if dangling
                          else " empty"))
    if rec.title_text is not None:
        if rec.title_text.strip():
            rec.shape = "named"
            rec.name_source = "title"
            rec.name_preview = rec.title_text.strip()[:80]
            return findings
        sources.append("empty title element")

    if isinstance(label, str) and not label.strip():
        sources.append("empty aria-label")

    if sources:
        rec.shape = "violation"
        rec.laws.append("S3")
        findings.append({
            "law": "S3", "code": "svg_name_empty_or_dangling",
            "page": "", "line": rec.line, "shape": "violation",
            "detail": (f"role=\"img\" <svg> at line {rec.line} has a name source "
                       f"that yields no text: {'; '.join(sources)}"),
        })
    else:
        rec.shape = "violation"
        rec.laws.append("S2")
        findings.append({
            "law": "S2", "code": "svg_role_img_unnamed",
            "page": "", "line": rec.line, "shape": "violation",
            "detail": (f"role=\"img\" <svg> at line {rec.line} has no name source "
                       "(no aria-label, no aria-labelledby, no <title> descendant)"),
        })
    return findings


def judge_page_records(audit: PageAudit) -> None:
    ids = audit.ids
    all_findings: List[Dict[str, Any]] = []
    for rec in audit.records:
        for f in judge_svg(rec, ids):
            f["page"] = audit.page
            all_findings.append(f)
    # advisories never change the exit code; findings sort by (line, law)
    audit.advisories = [f for f in all_findings if f["law"] == "A1"]
    audit.findings = [f for f in all_findings if f["law"] != "A1"]
    audit.findings.sort(key=lambda f: (f["line"], f["law"]))
    audit.advisories.sort(key=lambda f: (f["line"], f["law"]))


# --------------------------------------------------------------------------
# site audit + report
# --------------------------------------------------------------------------
def audit_site(root: Path, glob: str) -> Dict[str, Any]:
    pages = sorted(root.glob(glob))
    audits: List[PageAudit] = []
    errors: List[Dict[str, str]] = []
    for p in pages:
        rel = str(p.relative_to(root))
        audit, errs = parse_page(p, rel)
        for e in errs:
            errors.append({"page": rel, "error": e})
        if errs:
            continue
        judge_page_records(audit)
        audits.append(audit)

    findings: List[Dict[str, Any]] = []
    advisories: List[Dict[str, Any]] = []
    svg_rows: List[Dict[str, Any]] = []
    page_rows: List[Dict[str, Any]] = []
    for a in audits:
        findings.extend(a.findings)
        advisories.extend(a.advisories)
        n_named = sum(1 for r in a.records if r.shape == "named")
        n_dec = sum(1 for r in a.records if r.shape == "decorative")
        n_vio = sum(1 for r in a.records if r.shape == "violation")
        page_rows.append({
            "page": a.page,
            "subtree": "/" in a.page,
            "svgs": len(a.records),
            "named": n_named,
            "decorative": n_dec,
            "violations": n_vio,
            "findings": len(a.findings),
        })
        for r in a.records:
            svg_rows.append({
                "page": a.page, "line": r.line, "depth": r.depth,
                "shape": r.shape, "laws": list(r.laws),
                "name_source": r.name_source, "name_preview": r.name_preview,
                "role": _attr(r.attrs, "role"),
                "aria_hidden": _attr(r.attrs, "aria-hidden"),
                "aria_label": _attr(r.attrs, "aria-label")[:80],
            })

    findings.sort(key=lambda f: (f["page"], f["line"], f["law"]))
    advisories.sort(key=lambda f: (f["page"], f["line"], f["law"]))

    by_law: Dict[str, int] = {}
    for f in findings:
        by_law[f["law"]] = by_law.get(f["law"], 0) + 1
    adv_by_law: Dict[str, int] = {}
    for a in advisories:
        adv_by_law[a["law"]] = adv_by_law.get(a["law"], 0) + 1

    return {
        "schema": SCHEMA,
        "root": str(root),
        "glob": glob,
        "pages_scanned": len(audits),
        "pages_errors": len(errors),
        "errors": errors,
        "pages_with_svgs": sum(1 for r in page_rows if r["svgs"]),
        "svgs_total": sum(r["svgs"] for r in page_rows),
        "svgs_named": sum(r["named"] for r in page_rows),
        "svgs_decorative": sum(r["decorative"] for r in page_rows),
        "svgs_violation": sum(r["violations"] for r in page_rows),
        "findings_total": len(findings),
        "advisories_total": len(advisories),
        "by_law": by_law,
        "advisories_by_law": adv_by_law,
        "findings": findings,
        "advisories": advisories,
        "page_rows": page_rows,
        "svg_rows": svg_rows,
    }


def render_md(report: Dict[str, Any]) -> str:
    s = report
    out: List[str] = []
    out.append("# Inline-SVG accessibility audit")
    out.append("")
    out.append(f"- schema: `{s['schema']}`")
    out.append(f"- root: `{s['root']}` (glob `{s['glob']}`)")
    out.append(f"- pages scanned: **{s['pages_scanned']}** "
               f"(errors {s['pages_errors']}); pages with inline <svg>: "
               f"**{s['pages_with_svgs']}**")
    out.append(f"- inline <svg> elements: **{s['svgs_total']}** — "
               f"named (role=img + name) **{s['svgs_named']}**, "
               f"decorative (aria-hidden/presentation) **{s['svgs_decorative']}**, "
               f"violations **{s['svgs_violation']}**")
    out.append(f"- findings: **{s['findings_total']}** "
               f"({', '.join(f'{k}×{v}' for k, v in sorted(s['by_law'].items())) or 'none'})")
    out.append(f"- advisories: {s['advisories_total']} "
               f"({', '.join(f'{k}×{v}' for k, v in sorted(s['advisories_by_law'].items())) or 'none'})")
    out.append("")
    if s["findings"]:
        out.append("## Findings")
        out.append("")
        out.append("| law | page | line | detail |")
        out.append("| --- | --- | --- | --- |")
        for f in s["findings"]:
            out.append(f"| `{f['law']}` `{f['code']}` | `{f['page']}` | "
                       f"{f['line']} | {f['detail']} |")
        out.append("")
    if s["advisories"]:
        out.append("## Advisories (rc-independent)")
        out.append("")
        out.append("| law | page | line | detail |")
        out.append("| --- | --- | --- | --- |")
        for a in s["advisories"]:
            out.append(f"| `{a['law']}` `{a['code']}` | `{a['page']}` | "
                       f"{a['line']} | {a['detail']} |")
        out.append("")
    svg_pages = [r for r in s["page_rows"] if r["svgs"]]
    if svg_pages:
        out.append("## Pages carrying inline <svg>")
        out.append("")
        out.append("| page | svgs | named | decorative | violations |")
        out.append("| --- | --- | --- | --- | --- |")
        for r in svg_pages:
            out.append(f"| `{r['page']}` | {r['svgs']} | {r['named']} | "
                       f"{r['decorative']} | {r['violations']} |")
        out.append("")
    if s["errors"]:
        out.append("## Page errors")
        out.append("")
        for e in s["errors"]:
            out.append(f"- `{e['page']}` — {e['error']}")
        out.append("")
    return "\n".join(out) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="Inline-<svg> aria/title accessibility audit (HTML -> MD/JSON)")
    ap.add_argument("--root", default="site",
                    help="site directory (default: site)")
    ap.add_argument("--glob", default="**/*.html",
                    help="page glob relative to --root (default: **/*.html — "
                         "the case-study subtree carries inline charts, so a "
                         "root-only default would miss them; W174 glob lesson)")
    ap.add_argument("--md", help="write the Markdown report here")
    ap.add_argument("--json", dest="json_path", help="write the JSON report here")
    ap.add_argument("--quiet", action="store_true",
                    help="print only the summary line")
    args = ap.parse_args(argv)

    root = Path(args.root)
    if not root.is_dir():
        print(f"ERROR: --root {root} is not a directory", file=sys.stderr)
        return 1

    report = audit_site(root, args.glob)
    md = render_md(report)
    if args.md:
        Path(args.md).parent.mkdir(parents=True, exist_ok=True)
        Path(args.md).write_text(md, encoding="utf-8")
    if args.json_path:
        Path(args.json_path).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json_path).write_text(
            json.dumps(report, indent=1) + "\n", encoding="utf-8")

    if not args.quiet:
        print(md, end="")
    print(f"inline-svg-a11y: pages={report['pages_scanned']} "
          f"svg_pages={report['pages_with_svgs']} svgs={report['svgs_total']} "
          f"named={report['svgs_named']} decorative={report['svgs_decorative']} "
          f"violations={report['svgs_violation']} "
          f"findings={report['findings_total']} "
          f"advisories={report['advisories_total']} "
          f"by_law={report['by_law']}")
    return 2 if report["findings_total"] else 0


if __name__ == "__main__":
    raise SystemExit(main())