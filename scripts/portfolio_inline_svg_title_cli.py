#!/usr/bin/env python3
"""W282 (2026-12-25) mm4_ci_portfolio — inline-SVG ROOT-NAME audit CLI (HTML -> MD).

Read-only stdlib. The video-overhaul spec (PORTFOLIO-VIDEO-OVERHAUL-SPEC-
2026-12-22.md) fills the 30s case-study explainers and Deep-Dive panels with
inline SVG diagrams. Every inline diagram that is NOT effectively aria-hidden
must name its ROOT ``<svg>`` element, or a screen reader lands on a graphics
document that announces nothing. Per inline ``<svg>`` this CLI asks exactly
that: does the root carry a resolvable accessible name, or does the name only
exist somewhere deeper in the subtree?

Laws (schema l3-portfolio/inline-svg-title/v1)
----------------------------------------------
Violations (rc 1; one finding per root ``<svg>``):
  V1 root_unnamed          no name source at all: no direct-child ``<title>``,
                           no ``aria-label``, no ``aria-labelledby``.
  V2 title_nested_only     a ``<title>`` exists in the subtree but only as a
                           child of a nested ``<g>``/``<defs>``/other element
                           (or of a nested ``<svg>``) and the root itself has
                           no name source. Grounded live 2026-12-25 (CSS-Tricks
                           "Accessible SVGs"; SVG2/SVG-AAM): "The title element
                           must be the first child of its parent element" — a
                           title inside ``<g>`` names the GROUP; the root stays
                           unnamed to assistive tech.
  V4 name_yields_nothing   a name source IS on the root (``<title>`` and/or
                           ``aria-label`` and/or ``aria-labelledby`` present)
                           but none yields non-empty text: empty/whitespace
                           title, blank ``aria-label``, ids resolving to
                           absent or empty elements.
Advisories (never change rc; ``--strict-advisories`` promotes V3):
  V3 title_not_first_child the root is named ONLY by a direct-child ``<title>``
                           that FOLLOWS other element children. Support is
                           partial (a11ysupport.io tech/svg/title_element:
                           "Screen Reader support level: partial (7/11)";
                           tests/html_svg_inline_with_title: VoiceOver partial)
                           — named-but-fragile ordering.
  A1 svg_hidden_inherited  the ``<svg>`` has no own ``aria-hidden`` but sits
                           inside an ``aria-hidden="true"`` ancestor: it is
                           already out of the accessibility tree, so it is
                           EXCLUDED from V1/V2/V4 (no false positive) and
                           recorded here for the author to hoist or re-decide.

Exit codes: 0 clean (advisories allowed) · 1 violations (V1/V2/V4; plus V3
under ``--strict-advisories``) · 2 InputLaw (root missing / not a directory /
zero pages matched / unreadable page / --max-examples < 1 / --out or
--json-out inside a scanned root / emitted page path
absolute-or-home-leaking) · 3 SFW gate on the emitted Markdown+JSON.

WHY THIS CLI EXISTS (divergence stated, not implied)
----------------------------------------------------
* ``scripts/check_inline_svg_a11y.py`` (W175) owns inline-SVG ROLE laws (S1
  bare ``<svg>`` without role/aria-hidden, S2 role=img unnamed, S3 name
  empty/dangling, A1 hidden+role). Two blind spots close here: it credits ANY
  descendant ``<title>`` as naming the root (its resolution law attributes a
  title to the innermost open svg at the moment the title STARTS — a chart
  whose title lives inside ``<defs>`` or ``<g>`` reads NAMED there while the
  ROOT exposes nothing), and it judges only the element's OWN aria-hidden —
  an svg wrapped in ``<span aria-hidden="true">`` is still audited visible.
* ``scripts/svg_aria_label_audit_cli.py`` (W176) rolls the same
  tag-credited shapes up per page (NAMED/DECORATIVE/UNDECLARED/
  ROLE-IMG-UNNAMED); same two blind spots, and its title-to-OUTERMOST-svg
  rule mis-credits nested icons onto the parent chart.
* ``scripts/check_svg_a11y_labels.py`` (W114) owns the standalone ``*.svg``
  FILE root + host ``<img>`` name contract and ignores inline blocks.
THIS CLI owns inline name-AT-THE-ROOT validity (direct-child title vs
nested-only vs present-but-empty) and EFFECTIVE hidden-ness through ancestor
inheritance. It deliberately does NOT judge role declaration (W175 S1 owns
that): a named root without ``role="img"`` passes here and still fails there.

Parser: one pass, ``html.parser``; no DOM, no JS, no CSS. An element stack
gives every ``<title>`` its TRUE parent element: the title is credited
directly only to the svg that is its immediate parent (first-child iff the
svg had no prior element children); every other open svg in the stack
records it as nested-only, so an inner icon's title can never impersonate
the outer chart's name and a group title can never name the root.
``aria-labelledby`` resolves against a page-wide id->text map deferred until
the page is fully parsed, so targets defined BELOW the graphic still resolve
(W175's deferred precedent). SVG leaf tags (path/rect/.../use) are treated
void, the way the HTML parser treats them in foreign content; whitespace
text siblings do not defeat first-child. A chart injected only by
client-side JS is invisible (documented limit, not a defect).

Usage:
  python3 portfolio_inline_svg_title_cli.py [--root DIR ...]
      [--pattern '**/*.html'] [--exclude SUBSTR ...] [--max-examples N]
      [--strict-advisories] [--out F] [--json-out F] [--quiet]
Default root ``site`` (the W175/W268 inner convention). NO CLOCK in tables.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/inline-svg-title/v1"
DEFAULT_MAX_EXAMPLES = 5

LAW_TEXT = {
    "V1": "root <svg> carries no name source (no <title>, aria-label or aria-labelledby)",
    "V2": "<title> exists only nested under a child element — it names the group, not the root",
    "V3": "root named only by a direct-child <title> that is not its first child (partial AT support)",
    "V4": "name source present on root but yields no text (empty title / blank aria-label / dangling aria-labelledby)",
    "A1": "<svg> not hidden itself but inside an aria-hidden ancestor (excluded from V1/V2/V4)",
}
VIOLATION_CODES = ("V1", "V2", "V4")

# HTML void + SVG leaf tags: browsers close them at the next tag; html.parser
# does not, so treat them void to keep the element stack honest.
_VOID = {"img", "br", "hr", "input", "meta", "link", "area", "base", "col",
         "embed", "source", "track", "wbr", "param",
         "path", "rect", "circle", "ellipse", "line", "polyline", "polygon",
         "use", "stop", "animate", "animatetransform", "discard"}

_BANNED = {"porn", "nsfw", "explicit"}
_WORD_RE = re.compile(r"[a-z0-9]+")
_HOME_RE = re.compile(r"(/home/|/Users/|~/)")


def words(text: str) -> set:
    return set(_WORD_RE.findall((text or "").lower()))


def sfw_violation(text: str) -> Optional[str]:
    hit = words(text) & _BANNED
    if hit:
        return "SFW gate: non-SFW token(s) " + ", ".join(sorted(hit))
    return None


def boundary_violation(rel: str) -> Optional[str]:
    if rel.startswith("/") or _HOME_RE.search(rel):
        return f"InputLaw: emitted path leaks absolute/home location: {rel!r}"
    return None


def die(msg: str, code: int = 2) -> None:
    print(f"{Path(sys.argv[0]).name}: {msg}", file=sys.stderr)
    raise SystemExit(code)


class InputLaw(Exception):
    pass


class SvgRec:
    """One inline <svg> element and everything learned about its name."""

    __slots__ = ("line", "tag_src", "label_present", "aria_label", "lb_ids",
                 "hidden_self", "hidden_by_ancestor", "elem_children",
                 "direct_title", "title_first", "title_text", "nested_title")

    def __init__(self, line: int, attrs: Dict[str, str], tag_src: str) -> None:
        self.line = line
        self.tag_src = tag_src
        self.label_present = "aria-label" in attrs
        self.aria_label = (attrs.get("aria-label") or "").strip()
        self.lb_ids = (attrs.get("aria-labelledby") or "").split()
        self.hidden_self = (attrs.get("aria-hidden") or "").strip().lower() == "true"
        self.hidden_by_ancestor = False
        self.elem_children = 0
        self.direct_title = False
        self.title_first = False
        self.title_text = ""
        self.nested_title = False

    def audit(self, id_texts: Dict[str, str]) -> Optional[str]:
        """Return a law code for this svg, or None when compliant/hidden."""
        if self.hidden_self:
            return None                      # decorative by own choice (W175 A1)
        if self.hidden_by_ancestor:
            return "A1"
        t_ok = self.direct_title and self.title_text.strip() != ""
        l_ok = self.label_present and self.aria_label != ""
        b_ok = any(id_texts.get(i, "").strip() for i in self.lb_ids)
        if t_ok or l_ok or b_ok:
            sole_title_name = t_ok and not l_ok and not b_ok
            if sole_title_name and not self.title_first:
                return "V3"
            return None
        if self.direct_title or self.label_present or self.lb_ids:
            return "V4"
        return "V2" if self.nested_title else "V1"


class InlineSvgTitleParser(HTMLParser):
    """Element stack -> true parent of every <title>; ancestor aria-hidden
    depth; page-wide id->text map for deferred aria-labelledby resolution."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.records: List[SvgRec] = []
        self.ids: Dict[str, List[str]] = {}
        # stack entry: [tag, svg_rec_or_None, hidden_bool, id_buf_or_None]
        self._stack: List[List[Any]] = []
        self._hidden_depth = 0
        self._title_owner: Optional[SvgRec] = None
        self._title_buf: Optional[List[str]] = None

    # ------------------------------------------------------------------
    def _open(self, tag: str, attrs: Dict[str, str], void: bool) -> None:
        parent = self._stack[-1] if self._stack else None
        rec: Optional[SvgRec] = None
        hidden = (attrs.get("aria-hidden") or "").strip().lower() == "true"

        if tag == "svg":
            rec = SvgRec(self.getpos()[0], attrs, self.get_starttag_text() or "<svg>")
            rec.hidden_by_ancestor = self._hidden_depth > 0 and not hidden
            if parent is not None and parent[1] is not None:
                parent[1].elem_children += 1      # nested svg is a child element
        elif parent is not None and parent[1] is not None:
            owner: Optional[SvgRec] = parent[1]
            if tag == "title":
                self._title_owner = owner
                first = owner.elem_children == 0
                owner.elem_children += 1
                self._title_buf = []
                self._pending_first = first       # consumed at </title>
            else:
                owner.elem_children += 1

        ident = (attrs.get("id") or "").strip()
        buf: Optional[List[str]] = None
        if ident:
            buf = self.ids.setdefault(ident, [])
        self._stack.append([tag, rec, hidden, buf])
        if hidden:
            self._hidden_depth += 1
        if void:
            self._close(tag)

    def _close(self, tag: str) -> None:
        for i in range(len(self._stack) - 1, -1, -1):
            if self._stack[i][0] != tag:
                continue
            entry = self._stack[i]
            rec = entry[1]
            if tag == "title":
                owner = self._title_owner
                if owner is not None:
                    owner.direct_title = True
                    owner.title_first = getattr(self, "_pending_first", False)
                    owner.title_text = "".join(self._title_buf or [])
                self._title_owner = None
                self._title_buf = None
                if rec is None:
                    # title whose parent was NOT an svg: nested for open svgs
                    for ent in self._stack[:i]:
                        if ent[1] is not None:
                            ent[1].nested_title = True
            for ent in self._stack[i:]:
                if ent[2]:
                    self._hidden_depth -= 1
                if ent[1] is not None:
                    self.records.append(ent[1])
            del self._stack[i:]
            return

    # ------------------------------------------------------------------
    def handle_starttag(self, tag, attrs):
        low = {k.lower(): (v or "") for k, v in attrs if k}
        self._open(tag.lower(), low, void=tag.lower() in _VOID)

    def handle_startendtag(self, tag, attrs):
        low = {k.lower(): (v or "") for k, v in attrs if k}
        self._open(tag.lower(), low, void=True)

    def handle_endtag(self, tag):
        self._close(tag.lower())

    def handle_data(self, data):
        if self._title_buf is not None:
            self._title_buf.append(data)
        for entry in self._stack:
            if entry[3] is not None:
                entry[3].append(data)

    def finish(self) -> Dict[str, str]:
        """Close any still-open records; return id -> text map."""
        while self._stack:
            entry = self._stack.pop()
            if entry[1] is not None:
                self.records.append(entry[1])
            if entry[2]:
                self._hidden_depth -= 1
        return {k: "".join(v) for k, v in self.ids.items()}




def scan_page(text: str) -> Tuple[List[Tuple[SvgRec, Optional[str], str]], Dict[str, int]]:
    parser = InlineSvgTitleParser()
    parser.feed(text)
    parser.close()
    id_texts = parser.finish()
    results = []
    census = {"total": 0, "hidden_own": 0, "hidden_inherited": 0,
              "named": 0, "nested_only": 0, "empty": 0}
    for rec in parser.records:
        census["total"] += 1
        law = rec.audit(id_texts)
        if rec.hidden_self:
            census["hidden_own"] += 1
        elif law == "A1":
            census["hidden_inherited"] += 1
        elif law is None:
            census["named"] += 1
        elif law == "V2":
            census["nested_only"] += 1
        elif law == "V4":
            census["empty"] += 1
        src = rec.tag_src if len(rec.tag_src) <= 90 else rec.tag_src[:87] + "..."
        results.append((rec, law, src))
    return results, census


def collect_pages(roots: List[Path], pattern: str,
                  excludes: List[str]) -> List[Tuple[str, Path, Path]]:
    pages: List[Tuple[str, Path, Path]] = []
    seen: set = set()
    for root in roots:
        if not root.is_dir():
            raise InputLaw(f"root is not a directory: {root}")
        for page in sorted(root.glob(pattern)):
            if not page.is_file():
                continue
            rp = page.resolve()
            if rp in seen:
                continue
            rel = rp.relative_to(root.resolve()).as_posix()
            if any(x in rel for x in excludes):
                continue
            leak = boundary_violation(rel)
            if leak:
                raise InputLaw(leak)
            seen.add(rp)
            pages.append((rel, page, root))
    if not pages:
        raise InputLaw("zero HTML pages matched the pattern under the given root(s)")
    return pages


def render_markdown(rep: Dict[str, Any]) -> str:
    out: List[str] = []
    a = out.append
    a("# Portfolio inline-SVG root-name audit")
    a("")
    a(f"Schema `{SCHEMA}` · wave W282 · generated {rep['generated']}.")
    a("")
    a("Every inline `<svg>` that is not effectively `aria-hidden` must name its")
    a("ROOT element: a direct-child `<title>`, a non-empty `aria-label`, or an")
    a("`aria-labelledby` whose ids resolve to non-empty text. A `<title>` buried")
    a("inside `<g>`/`<defs>` names the group, not the root (CSS-Tricks *Accessible")
    a("SVGs*; SVG2 title-first-child rule), so it does not count.")
    a("")
    a("| law | class | meaning |")
    a("|---|---|---|")
    for code in ("V1", "V2", "V4", "V3", "A1"):
        cls = "violation" if code in VIOLATION_CODES else "advisory"
        a(f"| {code} | {cls} | {LAW_TEXT[code]} |")
    a("")
    c = rep["counts"]
    a("## Census")
    a("")
    a(f"- roots scanned: {', '.join(rep['roots'])}")
    a(f"- pages scanned: {c['pages']} · inline `<svg>` elements: {c['total']}")
    a(f"- hidden by own `aria-hidden`: {c['hidden_own']} · "
      f"hidden via ancestor (A1): {c['hidden_inherited']}")
    a(f"- named root (pass): {c['named']} · nested-title-only (V2): "
      f"{c['nested_only']} · name yields nothing (V4): {c['empty']}")
    a(f"- unnamed roots (V1): {c['unnamed']} · late-title advisories (V3): "
      f"{c['late_title']}")
    a("")
    tally = sum(rep["by_law"].get(k, 0) for k in VIOLATION_CODES)
    if tally == 0:
        a(f"**Verdict: clean — 0 violations across {c['total']} inline `<svg>` "
          f"element(s) in {c['pages']} page(s).**")
    else:
        parts = ", ".join(f"{k}={rep['by_law'][k]}" for k in VIOLATION_CODES
                          if rep["by_law"].get(k))
        a(f"**Verdict: {tally} violation(s) — {parts}.**")
    a("")
    if rep["findings"]:
        a("## Findings")
        a("")
        cur: Optional[str] = None
        shown = 0
        for f in rep["findings"]:
            shown += 1
            if shown > rep["max_examples"]:
                a(f"- … {len(rep['findings']) - rep['max_examples']} more "
                  "suppressed (`--max-examples`)")
                break
            if f["page"] != cur:
                cur = f["page"]
                a(f"- `{cur}`")
            a(f"  - {f['law']} line {f['line']}: `{f['src']}`")
        a("")
    a("## Notes")
    a("")
    a("- `role` declaration is judged by W175 `check_inline_svg_a11y.py`; this")
    a("  audit is name-only, so a named root without `role=\"img\"` passes here.")
    a("- V3/A1 are advisories unless `--strict-advisories` promotes V3.")
    a("- JS-injected `<svg>` is invisible to this static pass.")
    a("")
    return "\n".join(out)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="Audit inline-SVG accessible NAMES at the root element (W282).")
    ap.add_argument("--root", action="append", default=None,
                    help="directory to scan (repeatable); default: repo site/")
    ap.add_argument("--pattern", default="**/*.html")
    ap.add_argument("--exclude", action="append", default=[],
                    help="substring skip on page path (repeatable)")
    ap.add_argument("--max-examples", type=int, default=DEFAULT_MAX_EXAMPLES)
    ap.add_argument("--strict-advisories", action="store_true",
                    help="V3 advisories count as rc-1 failures")
    ap.add_argument("--out", default=None, help="write Markdown report to file")
    ap.add_argument("--json-out", default=None, help="write JSON payload to file")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    if args.max_examples < 1:
        die("InputLaw: --max-examples must be >= 1")
    repo = Path(__file__).resolve().parent.parent
    roots = [Path(r) for r in (args.root or [repo / "site"])]

    for flag, val in (("--out", args.out), ("--json-out", args.json_out)):
        if val:
            vp = Path(val).resolve()
            for root in roots:
                try:
                    vp.relative_to(root.resolve())
                except ValueError:
                    continue
                die(f"InputLaw: {flag} inside scanned root {root} (self-write)")
    try:
        pages = collect_pages(roots, args.pattern, args.exclude)
    except InputLaw as exc:
        die(str(exc))

    findings: List[Dict[str, Any]] = []
    by_law: Dict[str, int] = {}
    census = {"pages": 0, "total": 0, "hidden_own": 0, "hidden_inherited": 0,
              "named": 0, "nested_only": 0, "empty": 0, "unnamed": 0,
              "late_title": 0}
    for rel, page, root in pages:
        try:
            text = page.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            die(f"InputLaw: cannot read page {rel}: {exc}")
        census["pages"] += 1
        results, pc = scan_page(text)
        for k in ("total", "hidden_own", "hidden_inherited", "named",
                  "nested_only", "empty"):
            census[k] += pc[k]
        for rec, law, src in results:
            if law is None:
                continue
            by_law[law] = by_law.get(law, 0) + 1
            if law == "V1":
                census["unnamed"] += 1
            elif law == "V3":
                census["late_title"] += 1
            findings.append({"page": rel, "line": rec.line, "law": law,
                             "src": src})
    findings.sort(key=lambda f: (f["law"], f["page"], f["line"]))

    rep = {"schema": SCHEMA, "generated": "2026-12-25", "strict": args.strict_advisories,
           "roots": [r.as_posix() for r in roots], "pattern": args.pattern,
           "exclude": args.exclude, "max_examples": args.max_examples,
           "counts": census, "by_law": by_law, "findings": findings}
    md = render_markdown(rep)

    sfw = sfw_violation(md + json.dumps(rep, sort_keys=True))
    if sfw:
        die(sfw, 3)
    if not args.quiet:
        print(md)
    if args.out:
        Path(args.out).write_text(md, encoding="utf-8")
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(rep, indent=2, sort_keys=True) + "\n",
                                       encoding="utf-8")

    hard = sum(by_law.get(k, 0) for k in VIOLATION_CODES)
    if hard or (args.strict_advisories and by_law.get("V3")):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
