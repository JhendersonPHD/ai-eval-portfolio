#!/usr/bin/env python3
"""mobile_card_clamp_budget_cli.py — card title/subtitle 2-line clamp BUDGET
auditor at the 390px mobile viewport (HTML+CSS -> Markdown / JSON).

Read-only, stdlib-only, offline, no clock, no RNG, byte-deterministic.
Schema: ``l3-portfolio/mobile-card-clamp-budget/v1``.

The question: a card title or subtitle that CSS clamps to N lines
(``-webkit-line-clamp``) but whose text needs MORE than N lines at the mobile
viewport is silently truncated in the browser. The author sees the full
string in the source; the visitor sees a sentence cut mid-word with no
ellipsis affordance and no error anywhere in CI.

Why this tool and not a law on a sibling (measured 2026-12-26):
  scripts/check_mobile_390.py (W55) — the 390px CASCADE owner: horizontal
    overflow, 44px tap targets, viewport meta. It owns the engine this CLI
    imports (parse_html / parse_css / StyleEngine / _visible_walk /
    resolve_pages / estimate_width) but applies NO text-length or line-count
    law, and never reads ``-webkit-line-clamp``.
  scripts/check_meta_description_bounds.py — character bounds on
    ``<title>`` / ``<meta name=description>`` with a SERP pixel proxy. It
    reads no element geometry, no clamp and no viewport.
  scripts/check_case_study_reading_cards.py — reading-time cards, not
    rendered line counts.
  scripts/check_og_card_parity.py / check_social_card_* — social/OG image
    cards, a different artifact entirely.
  No sibling estimates how many lines a clamped string occupies. This CLI
  owns that, and it IMPORTS the cascade rather than retyping it, so it cannot
  disagree with the overflow auditor about which declarations win at 390px.

Text model (documented, deterministic, no font metrics available offline):
  * per-character advance = ``estimate_width``'s own factor, DERIVED at
    runtime by probing the sibling estimator (never hard-coded here), times
    the element's resolved ``font-size``;
  * available width = viewport minus the horizontal padding + border of every
    ancestor up to ``<body>``;
  * line count = greedy word wrap at that capacity; a token wider than one
    line is split only when the element's resolved ``overflow-wrap`` allows
    breaking (``anywhere`` / ``break-word``), otherwise it overflows its line
    and is reported as one line plus an advisory;
  * ``letter-spacing`` is NOT applied: it is negative on the live card
    headings, so ignoring it OVER-estimates width and keeps findings
    conservative.

Laws:
  M1 clamp_overflow            SEVERE   a card TITLE (h1-h6) whose estimated
                               lines exceed its declared clamp: the card's
                               identity text is cut. Carries measured lines,
                               capacity and the overshoot in characters.
  A5 subtitle_truncated       ADVISORY a clamped NON-heading (subtitle /
                               summary / body copy) whose estimated lines
                               exceed its clamp. Same measurement, lower
                               severity: an ellipsis on teaser copy is the
                               declared design, while a cut title hides which
                               card the visitor is looking at.
  M2 clamp_inert               SEVERE   the LEGACY ``-webkit-line-clamp``
                               declared without its
                               ``display:-webkit-box|-webkit-inline-box`` +
                               ``-webkit-box-orient:vertical``
                               co-dependency, so the clamp does not activate.
  A6 legacy_box_with_standard_clamp
                              ADVISORY the standard ``line-clamp`` paired with
                               ``display:-webkit-box``: the standard property
                               applies to block containers, so it may not
                               take effect.
  A7 clamp_not_clipped        ADVISORY a clamp whose element has no
                               ``overflow:hidden``. Per MDN the ellipsis still
                               shows, but the excess lines are not clipped.
                               Not a clamp failure — a visual leak.
  M3 clamp_value_invalid       SEVERE   a clamp that is not a positive integer.
  A1 unclamped_card_heading    ADVISORY a heading inside a card-like
                               container with no clamp: height is unbounded.
  A2 width_unresolved          ADVISORY the available width could not be
                               resolved (multi-track grid ancestor or a fixed
                               ancestor wider than the viewport). M1 is
                               SUPPRESSED for that element rather than guessed.
  A3 heading_clamp_over_budget ADVISORY a heading whose clamp exceeds
                               ``--max-lines`` (default 2).
  A4 unbreakable_token         ADVISORY a single token wider than one line
                               that CSS will not break. For a heading this
                               also raises M1: the clamp's own
                               ``overflow:hidden`` clips the token
                               horizontally, so the title is cut even though
                               the greedy line count stays at one.

Exit codes: 0 clean (advisories only), 1 severe findings, 2 usage/IO error.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

SCRIPTS = Path(__file__).resolve().parent
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

# The 390px cascade IS the law; import it, never retype it.
import check_mobile_390 as mobile_law  # noqa: E402

SCHEMA = "l3-portfolio/mobile-card-clamp-budget/v1"
VIEWPORT_PX = mobile_law.VIEWPORT_PX
HEADINGS = ("h1", "h2", "h3", "h4", "h5", "h6")
CARD_HINT = re.compile(r"(?:^|[-_ ])(card|bento|pillar|tile)(?:$|[-_ ])",
                       re.I)
CLAMP_PROPS = ("-webkit-line-clamp", "line-clamp")
BREAKABLE = ("anywhere", "break-word")
SEVERITY = {
    "M1_clamp_overflow": "SEVERE",
    "M2_clamp_inert": "SEVERE",
    "M3_clamp_value_invalid": "SEVERE",
    "A5_subtitle_truncated": "ADVISORY",
    "A1_unclamped_card_heading": "ADVISORY",
    "A2_width_unresolved": "ADVISORY",
    "A3_heading_clamp_over_budget": "ADVISORY",
    "A4_unbreakable_token": "ADVISORY",
    "A6_legacy_box_with_standard_clamp": "ADVISORY",
    "A7_clamp_not_clipped": "ADVISORY",
}
VIOLATING = ("SEVERE",)
CODES = tuple(SEVERITY)


class InputError(Exception):
    """Usage/IO/shape error -> rc 2, one stderr line."""


# --------------------------------------------------------------- engine ----

def build_engine(html: str, page_dir: Path,
                 viewport: float) -> Tuple[Any, Any, List[str]]:
    """One document -> (root, StyleEngine, missing stylesheet hrefs)."""
    root = mobile_law.parse_html(html)
    rules: List[Any] = []
    order = 0
    missing: List[str] = []
    for node in mobile_law._iter_nodes(root):
        if node.tag == "style":
            css = "".join(node.text_parts)
            for child in node.children:
                css += "".join(child.text_parts)
            parsed, order = mobile_law.parse_css(css, viewport, order)
            rules.extend(parsed)
        elif node.tag == "link":
            rels = node.attrs.get("rel", "").lower().split()
            href = node.attrs.get("href", "").strip()
            if "stylesheet" not in rels or not href:
                continue
            if href.lower().startswith(("http://", "https://", "//", "data:")):
                continue
            target = (page_dir / href.split("?")[0].split("#")[0]).resolve()
            try:
                css = target.read_text(encoding="utf-8")
            except OSError:
                missing.append(href)
                continue
            parsed, order = mobile_law.parse_css(css, viewport, order)
            rules.extend(parsed)
    return root, mobile_law.StyleEngine(rules), missing


def char_factor(node: Any) -> float:
    """Per-character advance as a fraction of font-size, DERIVED from the
    sibling estimator so this CLI cannot drift from it."""
    probe = {"font-size": "100px"}
    empty, _ = mobile_law.estimate_width(probe, node, "")
    forty, _ = mobile_law.estimate_width(probe, node, "x" * 40)
    factor = (forty - empty) / (40 * 100.0)
    if factor <= 0:
        raise InputError("derived per-character factor is not positive")
    return factor


def _grid_tracks(value: str) -> int:
    """Track count of a resolved grid-template-columns value (0 = unknown)."""
    rep = re.match(r"^\s*repeat\(\s*(\d+)\s*,", value)
    if rep:
        return int(rep.group(1))
    if not value.strip():
        return 0
    parts = [p for p in mobile_law._split_top(value, " ") if p.strip()]
    return len(parts)


def _grid_span(style: Dict[str, str]) -> Optional[int]:
    """Resolved ``grid-column`` span of a grid item, or None when undeclared."""
    for key in ("grid-column", "grid-column-start"):
        raw = (style.get(key) or "").strip().lower()
        m = re.match(r"^span\s+(\d+)$", raw)
        if m:
            return int(m.group(1))
    return None


def available_width(node: Any, style_of: Dict[int, Dict[str, str]],
                    viewport: float) -> Tuple[Optional[float], Optional[str]]:
    """Viewport minus ancestor horizontal padding/border; None + reason when
    the estimate cannot be trusted.

    A multi-track grid ancestor is only trusted when the grid ITEM on the
    path spans every track (``grid-column: span N`` with N >= track count),
    which is what the live 390px media query does to the bento cards. Any
    other multi-track split is left unresolved rather than guessed.
    """
    total = viewport
    child = node
    parent = node.parent
    while parent is not None and parent.tag not in ("body", "html", "#document"):
        st = style_of.get(id(parent), {})
        if (st.get("display") or "").strip().lower() in ("grid", "inline-grid"):
            tracks = _grid_tracks(st.get("grid-template-columns", ""))
            if tracks > 1:
                span = _grid_span(style_of.get(id(child), {}))
                if span is None or span < tracks:
                    return None, (f"grid ancestor with {tracks} tracks and a "
                                  f"{span or 'undeclared'}-track item")
        fixed = mobile_law.length_px(st.get("width"))
        if fixed is not None and fixed > viewport:
            return None, f"fixed ancestor width {fixed:g}px"
        total -= (mobile_law._pad(st, "left") + mobile_law._pad(st, "right")
                  + mobile_law._border_box_w(st))
        child = parent
        parent = parent.parent
    if total <= 0:
        return None, "ancestor padding exceeds the viewport"
    return total, None


def wrap_lines(text: str, capacity: float, breakable: bool) -> Tuple[int, bool]:
    """Greedy word wrap -> (line count, saw an unbreakable over-wide token)."""
    if not text:
        return 0, False
    cap = max(capacity, 1.0)
    lines = 1
    used = 0.0
    unbreakable = False
    for token in text.split():
        width = float(len(token))
        if used and used + 1 + width > cap:
            lines += 1
            used = 0.0
        if width > cap:
            if breakable:
                extra = int(math.ceil(width / cap)) - 1
                lines += extra
                used = width - extra * cap
            else:
                unbreakable = True
                used = width
            continue
        used = width if not used else used + 1 + width
    return lines, unbreakable


# ----------------------------------------------------------------- audit ----

def _declared_clamp(style: Dict[str, str]) -> Optional[str]:
    for prop in CLAMP_PROPS:
        if prop in style:
            return style[prop]
    return None


def _in_card(node: Any) -> bool:
    parent = node.parent
    while parent is not None and parent.tag not in ("body", "html", "#document"):
        if CARD_HINT.search(parent.attrs.get("class", "")):
            return True
        parent = parent.parent
    return False


def audit_html(html: str, page: str, page_dir: Path,
               viewport: float = VIEWPORT_PX,
               max_lines: int = 2) -> Dict[str, Any]:
    root, engine, missing = build_engine(html, page_dir, viewport)
    body = next((n for n in mobile_law._iter_nodes(root) if n.tag == "body"),
                root)
    walked = mobile_law._visible_walk(body, engine)
    style_of = {id(n): st for n, _v, st in walked}
    factor = char_factor(body)

    findings: List[Dict[str, Any]] = []
    rows: List[Dict[str, Any]] = []
    for node, visible, style in walked:
        if not visible:
            continue
        is_heading = node.tag in HEADINGS
        raw_clamp = _declared_clamp(style)
        text = " ".join(mobile_law.text_content(node).split())
        if raw_clamp is not None and not text:
            continue  # nothing to truncate
        if raw_clamp is None:
            if is_heading and _in_card(node) and text:
                findings.append({
                    "code": "A1_unclamped_card_heading", "page": page,
                    "element": mobile_law._locator(node),
                    "detail": f"{page}: {mobile_law._locator(node)} is a card "
                              f"heading with no clamp; {len(text)} chars grow "
                              "the card height without bound"})
            continue
        loc = mobile_law._locator(node)
        try:
            clamp = int(str(raw_clamp).strip())
        except ValueError:
            clamp = 0
        if clamp <= 0:
            findings.append({
                "code": "M3_clamp_value_invalid", "page": page,
                "element": loc,
                "detail": f"{page}: {loc} declares line-clamp {raw_clamp!r}, "
                          "not a positive integer"})
            continue

        display = (style.get("display") or "").strip().lower()
        orient = (style.get("-webkit-box-orient") or "").strip().lower()
        # the standard property wins wherever it is supported, so the legacy
        # activation rule is only applied when the element relies on the
        # prefixed property alone.
        legacy = (bool((style.get("-webkit-line-clamp") or "").strip())
                  and not (style.get("line-clamp") or "").strip())
        # the imported cascade expands the ``overflow`` shorthand into
        # overflow-x/overflow-y, so read the longhands (and the shorthand for
        # an inline style the expander never sees).
        overflow = ""
        for key in ("overflow-y", "overflow-x", "overflow"):
            raw = (style.get(key) or "").strip().lower().split()
            if raw:
                overflow = raw[0]
                break
        # MDN (line-clamp): the legacy -webkit-line-clamp only works with
        # display:-webkit-box|-webkit-inline-box AND -webkit-box-orient:
        # vertical -- a fully specified co-dependency. The unprefixed
        # line-clamp (CSS Overflow 4) has no such requirement. overflow:
        # hidden is NOT part of activation: without it the content is not
        # clipped but an ellipsis is still shown after N lines.
        if legacy and not (display in ("-webkit-box", "-webkit-inline-box")
                           and orient == "vertical"):
            findings.append({
                "code": "M2_clamp_inert", "page": page, "element": loc,
                "detail": f"{page}: {loc} declares the legacy "
                          f"-webkit-line-clamp {clamp} without the "
                          f"display:-webkit-box|-webkit-inline-box + "
                          f"-webkit-box-orient:vertical co-dependency "
                          f"(display={display or 'unset'}, "
                          f"box-orient={orient or 'unset'}), so the clamp "
                          "does not activate"})
        elif not legacy and display in ("-webkit-box", "-webkit-inline-box"):
            # display:-webkit-box on an element that ALSO carries the
            # standard property: the standard clamp applies to block
            # containers, and the webkit box layout path does not honour it.
            findings.append({
                "code": "A6_legacy_box_with_standard_clamp", "page": page,
                "element": loc,
                "detail": f"{page}: {loc} pairs the standard line-clamp with "
                          f"display:{display}, which is not a block "
                          "container, so the standard clamp may not apply; "
                          "prefer display:block with line-clamp, or keep the "
                          "legacy -webkit-line-clamp triad"})
        if overflow != "hidden":
            findings.append({
                "code": "A7_clamp_not_clipped", "page": page, "element": loc,
                "detail": f"{page}: {loc} clamps to {clamp} lines with "
                          f"overflow={overflow or 'visible'}; per spec the "
                          "ellipsis still renders but the excess lines are "
                          "NOT clipped, so the clamped lines stay visible"})

        font_px = mobile_law._font_px(style)
        avail, reason = available_width(node, style_of, viewport)
        if avail is None:
            findings.append({
                "code": "A2_width_unresolved", "page": page, "element": loc,
                "detail": f"{page}: {loc} width unresolved ({reason}); "
                          f"{len(text)} chars at {font_px:g}px not measured"})
            rows.append({"page": page, "element": loc, "clamp": clamp,
                         "chars": len(text), "font_px": font_px,
                         "avail_px": None, "capacity_chars": None,
                         "lines": None, "measured": False})
            continue

        capacity = avail / (factor * font_px)
        breakable = (style.get("overflow-wrap") or "").strip().lower() \
            in BREAKABLE
        lines, unbreakable = wrap_lines(text, capacity, breakable)
        capacity_chars = int(capacity)
        budget_chars = capacity_chars * clamp
        rows.append({"page": page, "element": loc, "clamp": clamp,
                     "chars": len(text), "font_px": font_px,
                     "avail_px": round(avail, 2),
                     "capacity_chars": capacity_chars, "lines": lines,
                     "measured": True})
        if is_heading and clamp > max_lines:
            findings.append({
                "code": "A3_heading_clamp_over_budget", "page": page,
                "element": loc,
                "detail": f"{page}: {loc} clamps to {clamp} lines, over the "
                          f"{max_lines}-line heading budget"})
        if unbreakable:
            findings.append({
                "code": "A4_unbreakable_token", "page": page, "element": loc,
                "detail": f"{page}: {loc} holds a token wider than the "
                          f"{capacity_chars}-char line and overflow-wrap does "
                          "not allow breaking it"})
            if is_heading:
                # the clamp's own overflow:hidden clips the over-wide token
                # horizontally, so the TITLE is cut even though the greedy
                # line count stays at one.
                findings.append({
                    "code": "M1_clamp_overflow", "page": page, "element": loc,
                    "detail": f"{page}: title {loc} holds a token wider than "
                              f"the {capacity_chars}-char line at "
                              f"{font_px:g}px/{avail:.0f}px; the clamp's "
                              "overflow:hidden clips it — the title cannot "
                              "be read in full"})
        if lines > clamp:
            over = len(text) - budget_chars
            tail = (f"{over} chars past the {budget_chars}-char budget are cut"
                    if over > 0 else
                    f"greedy wrap still needs {lines} lines inside the "
                    f"{budget_chars}-char budget, so a word straddles the cut")
            code = "M1_clamp_overflow" if is_heading else "A5_subtitle_truncated"
            role = "title" if is_heading else "subtitle/body"
            findings.append({
                "code": code, "page": page, "element": loc,
                "detail": f"{page}: {role} {loc} needs ~{lines} lines at "
                          f"{font_px:g}px/{avail:.0f}px "
                          f"({capacity_chars} chars/line) but clamps to "
                          f"{clamp} — {tail}"})
    for href in missing:
        findings.append({
            "code": "A2_width_unresolved", "page": page,
            "element": f"link[href={href!r}]",
            "detail": f"{page}: local stylesheet {href} not found; geometry "
                      "for this page is incomplete"})
    findings.sort(key=lambda f: (f["code"], f["page"], f["element"],
                                 f["detail"]))
    return {"page": page, "rows": rows, "findings": findings}


def audit_site(site: Path, files: Optional[Sequence[str]] = None,
               viewport: float = VIEWPORT_PX,
               max_lines: int = 2) -> Dict[str, Any]:
    if not site.is_dir():
        raise InputError(f"site root is not a directory: {site}")
    pages = mobile_law.resolve_pages(site, files)
    if not pages:
        raise InputError(f"no pages resolved under {site}")
    page_reports: List[Dict[str, Any]] = []
    for path in pages:
        if not path.is_file():
            raise InputError(f"page not found: {path}")
        try:
            html = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            raise InputError(f"{path.name}: {exc}") from exc
        rel = str(path.relative_to(site)) if path.is_relative_to(site) \
            else path.name
        page_reports.append(audit_html(html, rel, path.parent, viewport,
                                       max_lines))
    findings = [f for pr in page_reports for f in pr["findings"]]
    rows = [r for pr in page_reports for r in pr["rows"]]
    counts = {f"code_{c}": sum(1 for f in findings if f["code"] == c)
              for c in CODES}
    counts["findings_total"] = len(findings)
    counts["violators"] = sum(1 for f in findings
                              if SEVERITY[f["code"]] in VIOLATING)
    counts["pages"] = len(page_reports)
    counts["clamped_elements"] = len(rows)
    counts["measured"] = sum(1 for r in rows if r["measured"])
    return {"pages": page_reports, "rows": rows, "findings": findings,
            "counts": counts, "viewport_px": viewport,
            "max_lines": max_lines, "char_factor": round(
                char_factor(mobile_law.parse_html("<body></body>")), 6),
            "clean": counts["violators"] == 0,
            "exit_code": 1 if counts["violators"] else 0}


# ---------------------------------------------------------------- render ----

def render_markdown(res: Dict[str, Any]) -> str:
    c = res["counts"]
    by_code = {k[5:]: v for k, v in c.items()
               if k.startswith("code_") and v}
    out = ["# Mobile card clamp-budget audit (390px)", "",
           f"- schema: `{SCHEMA}` · engine: imported "
           "`check_mobile_390` (390px cascade)",
           f"- viewport: {res['viewport_px']:g}px · heading budget: "
           f"{res['max_lines']} lines · per-char factor: "
           f"{res['char_factor']} em (derived from the sibling estimator)",
           f"- pages: {c['pages']} · clamped elements: {c['clamped_elements']} "
           f"· measured: {c['measured']} · findings: {c['findings_total']} · "
           f"verdict: {'CLEAN' if res['clean'] else 'VIOLATIONS'}",
           f"- by law: {json.dumps(by_code, sort_keys=True)}", ""]
    measured = [r for r in res["rows"] if r["measured"]]
    if measured:
        out += ["| page | element | clamp | chars | font px | avail px | "
                "chars/line | lines |", "|---|---|---:|---:|---:|---:|---:|---:|"]
        for r in measured:
            out.append(f"| {r['page']} | {r['element']} | {r['clamp']} | "
                       f"{r['chars']} | {r['font_px']:g} | {r['avail_px']:g} | "
                       f"{r['capacity_chars']} | {r['lines']} |")
        out.append("")
    out += ["## Findings", ""]
    for f in res["findings"]:
        out.append(f"- [{SEVERITY[f['code']]}] {f['detail']}")
    if not res["findings"]:
        out.append("- (none)")
    out += ["", "## Zero-write", "",
            "Read-only audit: zero site/CSS bytes written, zero network, zero "
            "clock, zero hostnames or credentials in output.", ""]
    return "\n".join(out)


def render_json(res: Dict[str, Any]) -> str:
    face = dict(res)
    face["schema"] = SCHEMA
    face["severity"] = dict(SEVERITY)
    return json.dumps(face, indent=2, sort_keys=True)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="mobile_card_clamp_budget_cli.py",
        description="Flag card titles/subtitles that overflow their mobile "
                    "line clamp at 390px (read-only, offline, stdlib).")
    ap.add_argument("--site", default=str(mobile_law.DEFAULT_SITE))
    ap.add_argument("--files", nargs="*", default=None)
    ap.add_argument("--viewport", type=float, default=VIEWPORT_PX)
    ap.add_argument("--max-lines", type=int, default=2)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--out", default="")
    args = ap.parse_args(argv)
    if args.viewport <= 0 or args.max_lines <= 0:
        print(f"{SCHEMA}: --viewport and --max-lines must be positive",
              file=sys.stderr)
        return 2
    try:
        res = audit_site(Path(args.site), args.files, args.viewport,
                         args.max_lines)
        rendered = render_json(res) if args.json else render_markdown(res)
    except InputError as exc:
        print(f"{SCHEMA}: {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"{SCHEMA}: {exc}", file=sys.stderr)
        return 2
    if args.out:
        Path(args.out).write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    return res["exit_code"]


if __name__ == "__main__":
    sys.exit(main())
