#!/usr/bin/env python3
"""check_svg_title_accessibility.py — W209 inline-SVG NAME-AGREEMENT audit.

Read-only, stdlib-only, offline, deterministic (byte-stable apart from
``generated_at_utc``). Scans local ``site/**/*.html`` for inline ``<svg>``
roots that carry MORE THAN ONE accessible-name source at the root and judges
whether the sources AGREE — the axis no incumbent SVG a11y CLI in the lane
covers.

WHY THIS CLI EXISTS (divergence stated, not implied)
----------------------------------------------------
Six sibling CLIs grade inline SVG naming, and all six stop at PRESENCE
(each was read line-by-line before this file was written):

* ``portfolio_inline_svg_title_cli.py`` (W282) — V1-V4/A1: does the root have
  A name (direct-child ``<title>`` / ``aria-label`` / resolvable
  ``aria-labelledby``). Credits ANY source; never compares two.
* ``check_inline_svg_a11y.py`` (W175) — S1-S3 role/name presence; likewise.
* ``svg_aria_label_audit_cli.py`` — per-page NAMED/DECORATIVE/UNDECLARED
  census; one boolean per root.
* ``svg_role_title_conformance_cli.py`` (W195) — R1-R5 declaration
  CONTRADICTION (decorative + named, unregistered role tokens); never opens
  two live name sources side by side.
* ``check_svg_title_a11y.py`` (W336) — runtime roots inside ``<script>``
  CDATA; R1 is again presence-only.
* ``check_svg_a11y_labels.py`` (W114) — A2 ``img_svg_double_named`` compares a
  host ``alt`` against a FILE-referenced svg's title; ``<img>``-sandboxed
  internals only. An INLINE svg with a title AND an aria-label is invisible.

The unclaimed fact is the W3C AccName name-source PRECEDENCE: ``aria-labelledby``
> ``aria-label`` > ``<title>``, and "the user agent MUST NOT use any markup
other than the first relevant markup" (w3.org/TR/accname-1.1/). A root named
TWICE with DIFFERENT strings announces exactly one; the others are dead text
that rots silently when a chart caption is edited on one side only. Presence
auditors score such a root clean forever. Grounded live 2026-12-26 (MDN
Web/SVG/Element/title, W3C accname-1.1 §4E, WAI-ARIA APG names-and-
descriptions; URLs in the report footer).

SCOPE OF A NAME SOURCE (why only three things compete)
------------------------------------------------------
Only attributes/children AT THE ROOT are name sources for the root: the
root's own ``aria-label``, the root's own resolvable ``aria-labelledby``, and
EACH direct-child ``<title>`` (AccName takes the FIRST live one; a second
direct title is itself a competing author claim and is graded here too —
a title with DIFFERENT text behind the first is the identical N1 failure:
authored, edited, never spoken). In SVG 2 every graphics element —
containers AND shapes (circle, path…) — may carry a ``<title>`` child, so the
parser models FAITHFUL nesting: every start tag pushes a frame unless it is
an HTML void (img, br…) or self-closed, exactly how a browser parses foreign
content. A point tooltip inside ``<circle>`` is therefore NOT a root name
source; it is census ``dead_nested_titles``. ``<g><title>`` (W282-V2's shape)
likewise never competes at the root. Decorative roots (own
``aria-hidden="true"`` or ``role="presentation"|"none"``) are census only —
an AT never reaches their names, so agreement is moot. Roots nested inside
another ``<svg>`` are judged as their own roots. Unnamed / single-named /
presence verdicts are NEVER re-judged here (W282/W175 own them); this CLI
only fires when a root already carries >= 2 live sources.

LAWS (schema l3-portfolio/svg-name-agreement/v1)
------------------------------------------------
  N1 name_conflict        ERROR  >= 2 live sources whose normalized texts
        DIFFER: only the precedence winner is announced; the finding names
        the winner and the muted sources ("dead text already drifted").
  N2 name_duplicate       ERROR  >= 2 live sources whose normalized texts are
        IDENTICAL: announces the same string today, but duplicated names
        drift into N1 on the next single-sided edit — one canonical source
        should remain.
  N3 title_muted_by_label CO-FINDING  a live direct ``<title>`` loses
        precedence to a label source on the same root. Emitted ONLY
        alongside N1/N2 (never a third violation for one pair) so a page
        can migrate title -> label in one pass.
  A2 punctuation_only     ADVISORY (never fails)  sources identical except
        trailing punctuation/whitespace: benign today, cleanup candidate.

Exit codes: 0 clean · 1 N1/N2/N3 violations · 2 InputLaw (root missing, not
a directory, zero pages, unreadable page, ``--max-examples`` < 1, ``--files``
entry missing).
No network, no browser, no writes except ``--out``/``--json-out``. ZERO
edits to any HTML file.

Importable: scan_page, audit_pages, render_md, main.
"""

from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/svg-name-agreement/v1"
VERSION = "1.2.0"

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
DEFAULT_ROOT = REPO / "site"

DEFAULT_MAX_EXAMPLES = 5
NAME_TRIM = 120                     # example-text truncation width

_WS_RE = re.compile(r"\s+")
_PUNCT_TAIL_RE = re.compile(r"[\s.,;:!?—–'\")\]]+$")

_VOID_HTML = {"area", "base", "br", "col", "embed", "hr", "img", "input",
              "link", "meta", "param", "source", "track", "wbr"}


class InputLaw(Exception):
    pass


def norm(text: str) -> str:
    """Comparison form: flat-string (collapse whitespace runs, trim), then
    casefold, then drop trailing author cadence punctuation."""
    t = _WS_RE.sub(" ", text).strip()
    return _PUNCT_TAIL_RE.sub("", t).casefold()


def flat(text: str) -> str:
    """AccName flat-string only (whitespace + case); punctuation kept."""
    return _WS_RE.sub(" ", text).strip().casefold()


def _attr(attrs: Dict[str, Optional[str]], key: str) -> str:
    v = attrs.get(key)
    return (v or "").strip()


class _SvgNameParser(HTMLParser):
    """Find every inline <svg> root and collect ONLY its own name sources:
    root aria-label, root aria-labelledby, direct-child <title> texts.
    One stack of OPEN frames (tag, owning root idx or None). A <title> is a
    direct child of a root iff the frame below it is that root's <svg>.
    HTML voids never push; self-closed tags push and pop. Faithful SVG 2
    nesting: shape elements can own titles (census only)."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.roots: List[Dict[str, Any]] = []
        self._stack: List[Tuple[str, Optional[int]]] = []  # (tag, root_idx)
        self._title: Optional[Tuple[int, bool, List[str]]] = None
        #                                    (root idx, direct, buf)

    def _innermost_root(self) -> Optional[int]:
        for _tag, rid in reversed(self._stack):
            if rid is not None:
                return rid
        return None

    def _open(self, tag: str, attrs: Dict[str, Optional[str]]) -> None:
        if tag == "svg":
            self.roots.append({
                "line": self.getpos()[0], "attrs": attrs,
                "label": _attr(attrs, "aria-label"),
                "labelledby": _attr(attrs, "aria-labelledby"),
                "titles": [],          # (line, text, direct)
            })
            self._stack.append(("svg", len(self.roots) - 1))
            return
        rid = self._innermost_root()
        if tag == "title":
            if rid is not None:
                direct = bool(self._stack) and self._stack[-1][0] == "svg"
                self._title = (rid, direct, [])
            if tag not in _VOID_HTML:
                self._stack.append((tag, rid))
            return
        if rid is None:
            return                     # outside any svg: not our population
        if tag in _VOID_HTML:
            return
        self._stack.append((tag, rid))

    def _close(self, tag: str) -> None:
        if tag == "title":
            if self._title is not None:
                rid, direct, buf = self._title
                self.roots[rid]["titles"].append(
                    (self.getpos()[0], "".join(buf), direct))
                self._title = None
            if self._stack and self._stack[-1][0] == "title":
                self._stack.pop()
            return
        if tag == "svg":
            for i in range(len(self._stack) - 1, -1, -1):
                if self._stack[i][0] == "svg":
                    del self._stack[i:]
                    break
            return
        if self._stack and self._stack[-1][0] == tag:
            self._stack.pop()

    def handle_starttag(self, tag, attrs) -> None:
        self._open(tag, dict(attrs))

    def handle_startendtag(self, tag, attrs) -> None:
        if tag == "title":
            rid = self._innermost_root()
            if rid is not None:
                direct = bool(self._stack) and self._stack[-1][0] == "svg"
                self.roots[rid]["titles"].append(
                    (self.getpos()[0], "", direct))
            return
        self._open(tag, dict(attrs))
        self._close(tag)

    def handle_data(self, data) -> None:
        if self._title is not None:
            self._title[2].append(data)

    def handle_endtag(self, tag) -> None:
        self._close(tag)

    def close(self) -> None:
        super().close()
        if self._title is not None:          # unterminated <title> at EOF
            rid, direct, buf = self._title
            self.roots[rid]["titles"].append(
                (self.getpos()[0], "".join(buf), direct))
            self._title = None


def collect_ids(html_text: str) -> Dict[str, str]:
    """id -> normalized flat text, for aria-labelledby resolution across the
    page. First definition wins (HTML id law). script/style text skipped."""
    class IdGrab(HTMLParser):
        def __init__(self) -> None:
            super().__init__(convert_charrefs=True)
            self.ids: Dict[str, str] = {}
            self._cur: Optional[str] = None
            self._depth = 0
            self._buf: List[str] = []

        def handle_starttag(self, tag, attrs):
            if tag in ("script", "style"):
                return
            if self._cur is not None:
                self._depth += 1
                return
            d = dict(attrs)
            ident = d.get("id")
            if ident:
                self._cur = ident.strip()
                self._depth = 1
                self._buf = []

        def handle_data(self, data):
            if self._cur is not None:
                self._buf.append(data)

        def handle_endtag(self, tag):
            if self._cur is not None:
                self._depth -= 1
                if self._depth <= 0:
                    self.ids.setdefault(self._cur, norm("".join(self._buf)))
                    self._cur = None
                    self._buf = []

    p = IdGrab()
    p.feed(html_text)
    p.close()
    return p.ids


def scan_page(html_text: str) -> Dict[str, Any]:
    """One page -> roots census + findings. Pure function of the text."""
    pp = _SvgNameParser()
    pp.feed(html_text)
    pp.close()
    ids = collect_ids(html_text)

    roots_out: List[Dict[str, Any]] = []
    findings: List[Dict[str, Any]] = []
    counts = {"svg_roots": 0, "decorative": 0, "single_named": 0,
              "multi_named": 0, "unnamed": 0, "dead_nested_titles": 0,
              "N1": 0, "N2": 0, "N3": 0, "A2": 0}

    for root in pp.roots:
        counts["svg_roots"] += 1
        ad = root["attrs"]
        if _attr(ad, "aria-hidden").lower() == "true" or \
                _attr(ad, "role").lower() in ("presentation", "none"):
            counts["decorative"] += 1
            continue

        # live root sources, AccName precedence order
        sources: List[Tuple[str, str]] = []
        if root["labelledby"]:
            parts = []
            for tok in _WS_RE.split(root["labelledby"].strip()):
                if tok and ids.get(tok):
                    parts.append(ids[tok])
            joined = " ".join(parts).strip()
            if norm(joined):
                sources.append(("aria-labelledby", joined))
        if norm(root["label"]):
            sources.append(("aria-label", root["label"]))
        first_title_seen = False
        dead_extra_titles = 0
        for _line, text, direct in root["titles"]:
            if not norm(text):
                continue                      # empty title: W282-V4's shape
            if not direct:
                counts["dead_nested_titles"] += 1
                continue
            if not first_title_seen:
                sources.append(("title", text.strip()))
                first_title_seen = True
            else:
                sources.append(("title2", text.strip()))
                dead_extra_titles += 1

        rec = {"line": root["line"], "n_sources": len(sources),
               "sources": [[s, t[:NAME_TRIM]] for s, t in sources]}
        roots_out.append(rec)
        if not sources:
            counts["unnamed"] += 1
            continue
        if len(sources) == 1:
            counts["single_named"] += 1
            continue
        counts["multi_named"] += 1

        texts = [norm(t) for _, t in sources]
        raws = [flat(t) for _, t in sources]
        winner = sources[0][0]
        muted = " + ".join(s for s, _ in sources[1:])
        detail = {"line": root["line"], "winner": winner, "muted": muted,
                  "sources": rec["sources"],
                  "dead_extra_titles": dead_extra_titles}
        if len(set(texts)) == 1:
            findings.append({
                "code": "N2", "kind": "name_duplicate",
                "message": (f"svg line {root['line']}: {len(sources)} root "
                            "name sources carry IDENTICAL text — announced "
                            "once today, guaranteed N1 drift on the next "
                            "single-sided edit; keep one canonical source"),
                "detail": detail})
            counts["N2"] += 1
            if len(set(raws)) > 1:
                findings.append({
                    "code": "A2", "kind": "punctuation_only",
                    "message": (f"svg line {root['line']}: sources match "
                                "except trailing punctuation/whitespace"),
                    "detail": detail})
                counts["A2"] += 1
        else:
            loser_text = " | ".join(t[:NAME_TRIM] for _, t in sources[1:])
            findings.append({
                "code": "N1", "kind": "name_conflict",
                "message": (f"svg line {root['line']}: {winner} announces "
                            f"{sources[0][1][:NAME_TRIM]!r} while {muted} "
                            f"(never spoken by AccName) says {loser_text!r} "
                            "— dead text already drifted"),
                "detail": detail})
            counts["N1"] += 1

        # N3 co-finding: a live direct title that LOSES precedence to a
        # label source. Emitted only when an N1/N2 above exists for this
        # root (winner != title guarantees a label beat it).
        has_title_src = any(s in ("title", "title2") for s, _ in sources)
        has_label_src = any(s in ("aria-label", "aria-labelledby")
                            for s, _ in sources)
        if has_title_src and has_label_src and winner != "title":
            findings.append({
                "code": "N3", "kind": "title_muted_by_label",
                "message": (f"svg line {root['line']}: <title> shadowed by "
                            f"{winner} — migrate or delete the title in one "
                            "pass"),
                "detail": detail})
            counts["N3"] += 1

    violations = [f for f in findings if f["code"] in ("N1", "N2", "N3")]
    return {"roots": roots_out, "findings": findings,
            "violations": violations, "counts": counts}


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        raise InputLaw(f"unreadable page {path}: {exc}") from exc


def audit_pages(files: List[Path]) -> Dict[str, Any]:
    per_page: List[Dict[str, Any]] = []
    totals = {"pages": 0, "svg_roots": 0, "decorative": 0, "single_named": 0,
              "multi_named": 0, "unnamed": 0, "dead_nested_titles": 0,
              "N1": 0, "N2": 0, "N3": 0, "A2": 0}
    for f in files:
        res = scan_page(_read(f))
        counts = res["counts"]
        totals["pages"] += 1
        for k, v in counts.items():
            totals[k] = totals.get(k, 0) + v
        per_page.append({"page": f.as_posix(), "counts": counts,
                         "findings": res["findings"], "roots": res["roots"]})
    all_findings = [dict(f, page=p["page"]) for p in per_page
                    for f in p["findings"]]
    violations = [f for f in all_findings if f["code"] in ("N1", "N2", "N3")]
    return {"schema": SCHEMA, "version": VERSION, "totals": totals,
            "per_page": per_page, "findings": all_findings,
            "violations": violations}


def render_md(rep: Dict[str, Any], max_examples: int,
              generated_at_utc: str) -> str:
    t = rep["totals"]
    a = ["# Inline-SVG NAME-AGREEMENT audit — W209", "",
         f"schema `{SCHEMA}` v{rep['version']} · generated "
         f"{generated_at_utc} · read-only, stdlib, zero HTML edits", "",
         f"- pages: {t['pages']} · svg roots: {t['svg_roots']} · decorative: "
         f"{t['decorative']}",
         f"- single-named: {t['single_named']} · multi-named: "
         f"{t['multi_named']} · unnamed: {t['unnamed']} · nested (non-root) "
         f"titles: {t['dead_nested_titles']} — presence is W282/W175's law, "
         "census only here",
         f"- N1 name_conflict: {t['N1']} · N2 name_duplicate: {t['N2']} · "
         f"N3 title_muted co-findings: {t['N3']} · A2 advisories: {t['A2']}",
         "",
         "AccName precedence (aria-labelledby > aria-label > title): losers "
         "are NEVER announced. Every finding below is scored CLEAN by the "
         "presence-only siblings portfolio_inline_svg_title_cli.py (W282), "
         "check_inline_svg_a11y.py (W175), svg_role_title_conformance_cli.py "
         "(W195), check_svg_title_a11y.py (W336).", "",
         "## Findings", ""]
    shown = rep["findings"][:max_examples]
    if not shown:
        a.append("No root carries multiple name sources: nothing to "
                 "reconcile.")
    for f in shown:
        a.append(f"- **{f['code']}** `{f['page']}` — {f['message']}")
    if len(rep["findings"]) > max_examples:
        a.append(f"- … {len(rep['findings']) - max_examples} more")
    a += ["", "## Grounding (live-verified 2026-12-26)",
          "- https://www.w3.org/TR/accname-1.1/  (name source order; first "
          "relevant markup only)",
          "- https://developer.mozilla.org/en-US/docs/Web/SVG/Element/title  "
          "(title = short-text, first child element)",
          "- https://developer.mozilla.org/en-US/docs/Web/SVG/Element/desc",
          "- https://www.w3.org/WAI/ARIA/apg/practices/names-and-"
          "descriptions/",
          "- https://www.w3.org/TR/graphics-aria-1.0/  (SVG role=img naming)",
          ""]
    return "\n".join(a)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="Inline-SVG name-agreement audit (read-only, stdlib).")
    ap.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    ap.add_argument("--files", type=Path, nargs="*", default=None)
    ap.add_argument("--max-examples", type=int, default=DEFAULT_MAX_EXAMPLES)
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--json-out", type=Path, default=None)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    if args.max_examples < 1:
        raise InputLaw("--max-examples must be >= 1")
    if args.files is not None:
        files = [Path(f) for f in args.files]
        if not files:
            raise InputLaw("--files given but empty")
        for f in files:
            if not f.is_file():
                raise InputLaw(f"not a file: {f}")
    else:
        if not args.root.exists():
            raise InputLaw(f"root missing: {args.root}")
        if not args.root.is_dir():
            raise InputLaw(f"root not a directory: {args.root}")
        files = sorted(args.root.rglob("*.html"))
    if not files:
        raise InputLaw(f"zero pages under {args.root}")

    rep = audit_pages(files)
    gen = datetime.datetime.now(datetime.timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%SZ")
    md = render_md(rep, args.max_examples, gen)
    payload = json.dumps(dict(rep, generated_at_utc=gen), indent=2)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(md, encoding="utf-8")
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(payload, encoding="utf-8")
    print(payload if args.json else md)
    return 1 if rep["violations"] else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except InputLaw as e:
        print(f"InputLaw: {e}", file=sys.stderr)
        sys.exit(2)
