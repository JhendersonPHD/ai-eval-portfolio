#!/usr/bin/env python3
"""table_sticky_scroll_axis_cli.py — sticky-header / scroll-AXIS gate (W337).

Read-only, stdlib-only, offline, deterministic (no clock, no mtime; findings
sorted by page -> line -> law -> rule-order -> detail; JSON ``sort_keys=True``).
Walks every ``*.html`` under ``--root``, REUSES the W199 parser and the W367
selector engine, and audits the third leg of the horizontal-overflow story:
once a wide table HAS a wrapper (W199) whose cells reflow (W367), does the
sticky header actually stick to THAT wrapper, and are the overflow keywords
the browser going to honour at all.

WHY THIS TOOL EXISTS (incumbents read before writing, all stay in force):

  * ``scripts/check_table_scroll_wrap.py`` (W199) owns CONTAINMENT: wide table
    vs ``overflow-x:auto`` ancestor (W1), wrapper focusable (A1), declaration
    on the table itself (A2). Its ``OVERFLOW_DECL_RE`` is exactly
    ``overflow(-x|-inline): auto|scroll`` — horizontal-only; it never reads
    ``overflow-y``, ``position``, or any offset property.
  * ``tools/check_table_overflow_wrap.py`` (W367) owns CELL-REFLOW:
    nowrap-without-container (E1), ellipsis-without-title (E2), unbreakable
    runs (A1/A2). Its ``SCROLL_DECL_RE`` is W199's, horizontal only.
  * ``tools/portfolio_table_width_cli.py`` (W377) owns width-borne overflow +
    flex traps; ``tools/check_scroll_region_naming.py`` owns labelling.
  * ``grep 'sticky'`` across all four auditors -> 0 hits; ``grep 'overflow-y'``
    in the three table auditors -> 0 hits. Nothing in the lane judges a
    ``position:sticky`` header against the scroll axis it actually needs, even
    though the live site already ships sticky ``th`` rules (playground.css
    ``.pg-scroll th{position:sticky;top:0;background:var(--panel2)}`` inside
    ``.pg-scroll{max-height:340px;overflow-y:auto}``, and style.css
    ``.ar-trace-table th`` inside ``.ar-trace-scroll{overflow-y:auto;
    max-height:420px}``). This tool is the regression lock for that correct
    pattern plus the axis logic that today has no home.

The bug class (why a green W199 is not a green header):

  A sticky offset is measured against the element's NEAREST SCROLLING
  ANCESTOR for that axis — MDN css/position: an offset "relative to its
  nearest scrolling ancestor and containing block". A wrapper written
  ``.tablewrap { overflow-x: auto }`` with no ``overflow-y`` becomes, by the
  overflow pairing rule (MDN css/overflow-x: "if overflow-y is hidden, scroll,
  or auto, and the overflow-x property is visible (default), the value will be
  implicitly computed as auto", symmetric for the other direction), a scroll
  container on BOTH axes: ``overflow-y`` computes to ``auto``. A
  ``th { position: sticky; top: 0 }`` inside it is then captured by the
  wrapper instead of the page — and because the wrapper's HEIGHT is
  unconstrained it never scrolls vertically, so the stick range is zero and
  the header silently never pins. The narrow fix is a constrained vertical
  scrollport on the same box: ``max-height`` + ``overflow-y:auto`` — exactly
  what the two live sites above already do.

  ``overflow-x: clip`` deliberately does NOT create a scroll container on the
  other axis (that is one reason ``clip`` exists — the pairing rule skips
  ``visible``/``clip``). The site ships 118 ``overflow-x: clip`` declarations;
  treating them as scrollers would be a mass false-positive, and the W199
  ``auto|scroll`` shortcut cannot even see them.

  A sticky cell with no scroll container on an axis sticks to the VIEWPORT.
  That is legitimate page-level behaviour, never an error here; it is censused
  (``sticky_viewport_vertical``/``_horizontal``).

Grounding (live URLs, verified 2026-12-28):
  https://developer.mozilla.org/en-US/docs/Web/CSS/overflow-x
      pairing rule, quoted above; overflow-y mirrors it.
  https://developer.mozilla.org/en-US/docs/Web/CSS/position
      sticky offset "relative to its nearest scrolling ancestor and
      containing block"; with no offset set the element participates in layout
      but never sticks.
  https://developer.mozilla.org/en-US/docs/Web/CSS/overflow
      overflow is NOT inherited; keyword set visible|hidden|clip|scroll|auto
      (two-value shorthand allowed); an unparseable value drops the whole
      declaration. (Checked against the live site: the feared
      ``overflow:ellipsis`` corpus does NOT exist — all 10 ``ellipsis`` hits
      are ``text-overflow``, which W367 E2 already owns. E2 here is a
      regression lock, currently 0 live hits.)

Laws (schema ``l3-portfolio/table-sticky-scrollaxis/v1``):

Errors (rc 1):

 E1 sticky_captured_zero_range
                              a cell of a WIDE table (W199's definition: max
                              colspan sum >= --min-cols, or inline
                              width/min-width px >= --min-width-px) resolves
                              to ``position:sticky`` with an offset on an
                              axis, and the nearest ANCESTOR scroll container
                              on that axis (computed with the pairing rule;
                              ``hidden`` counts — it is a scroll container
                              that scrolls programmatically) declares no size
                              constraint on that axis (no height/max-height
                              for vertical, no width/max-width for horizontal)
                              -> zero stick range: the sticky header can never
                              pin. Declaring ``overflow-x:auto`` and expecting
                              the page to keep vertical scrolling while a
                              ``top``-sticky header pins to the VIEWPORT is
                              the exact mistake: the wrapper captured it.
                              W563: a size written as ``min()``, ``max()`` or
                              ``clamp()`` with at least one concrete length
                              argument (``max-height:min(70vh,520px)`` — the
                              form site/style.css ships) counts as declared;
                              sizes that resolve only through custom
                              properties (``min(var(--a),var(--b))``) stay
                              invisible and keep warning.
 E2 invalid_overflow_keyword  an explicit ``overflow``/``overflow-x``/
                              ``overflow-y``/``overflow-inline``/
                              ``overflow-block`` declaration whose value is
                              one or two tokens with a token outside
                              ``visible|hidden|clip|scroll|auto|overlay`` (CSS-wide
                              keywords allowed) -> the whole declaration is
                              dropped by the browser, so the author's belief
                              that a scroll/clip box exists is false.
                              ``var()``/``env()``/``calc()``/``attr()`` values
                              are unknown -> never flagged (fail-open).
                              Page-level (line 0), rule source order.

Advisories (rc-neutral; --strict-advisories promotes to rc 1):

 A1 sticky_cell_transparent_background
                              a sticky cell captured by a LIVE-range
                              scrollport declares no background/background-color
                              (or literally ``transparent``) -> table rows
                              scroll visibly underneath the pinned header.
                              ``var(...)`` values are unknown -> silent
                              (the live ``var(--panel2)`` headers pass this
                              way, by design).
 A2 overflow_pairing_visible_trap
                              an ancestor of a wide table explicitly declares
                              BOTH a scrollable/hidden value on the horizontal
                              axis AND ``overflow-y: visible`` (via the
                              longhand or a two-token ``overflow`` shorthand)
                              -> per the pairing rule ``visible`` computes to
                              ``auto``: the box becomes a vertical scroll
                              container and clips/contains what the author
                              expected to overflow.
 A3 sticky_offset_unset       ``position:sticky`` with NONE of
                              top/right/bottom/left set: occupies space,
                              never sticks (MDN position).

Deliberately NOT owned, with the owner named: wrapper PRESENCE and
keyboard/label quality (W199 W1/A1/A2), cell reflow causes (W367 E1/E2/A1/A2),
width-borne overflow + flex traps (W377), region naming
(check_scroll_region_naming), caption/scope semantics (W341, W267, W285).

CSS model — inherited from W367 (same documented limits): rules from
``<style>`` blocks plus relative linked stylesheets resolving under
``--root``, document order; remote CSS never fetched and never exempting;
only the last simple selector of a rule is the subject, ancestors matched
loosely against the parent chain; pseudo-classes ignored;
``@media``/``@supports`` bodies apply unconditionally (deliberate FN axis);
inline ``style`` beats rules, last declaration wins, ``!important`` stripped
not ranked. NONE of the properties this tool reads (``position``, the four
offsets, ``overflow*``, ``height``/``max-height``/``width``/``max-width``,
``background``/``background-color``) is inherited, so W367's
``effective_style`` resolves them "own declaration only" and is reused
directly — no second cascade copy. The rule FILTER is re-copied (INTEREST2)
because W367's ``rules_from_css`` pre-drops every property this tool needs;
the two tools' property vocabularies stay disjoint on purpose: W367 owns
text-reflow props, this file owns geometry/scroll props.

Input law (rc 2, fail-closed, nothing written): the W199/W367/SRCSET siblings
missing (no silent second parser); ``--root`` missing or not a directory;
zero ``*.html`` under root; ``--min-cols``/``--min-width-px`` < 1; an HTML
file that cannot be read.

SFW law (rc 3, fail-closed, aborts BEFORE any artifact is written): every page
path and every judged detail string is tokenized against
``BANNED_SFW_TOKENS`` imported from ``scripts/check_srcset_width_audit.py`` —
no second copy in the lane.

Usage:
    table_sticky_scroll_axis_cli.py [--root DIR] [--exclude GLOB]...
        [--min-cols N] [--min-width-px N] [--strict-advisories]
        [--json] [--md-out FILE] [--json-out FILE] [--quiet]

Verification (W337):
    python3 scripts/table_sticky_scroll_axis_cli.py --root site --json
    python3 -m pytest tests/test_wave337_table_sticky_scroll_axis.py -q --noconftest
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

HERE = Path(__file__).resolve().parent
REPO = HERE.parent                                  # ai-eval-portfolio/
SCRIPTS = REPO / "scripts"
SCHEMA = "l3-portfolio/table-sticky-scrollaxis/v1"


def _load(name: str, path: Path):
    if not path.is_file():
        raise SystemExit(f"InputLaw: missing sibling {path}")
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:  # pragma: no cover
        raise SystemExit(f"InputLaw: cannot load sibling {path.name}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


try:  # one parser (W199), one selector engine (W367), one SFW vocabulary
    W199 = _load("w337_scroll_wrap_sibling", SCRIPTS / "check_table_scroll_wrap.py")
    W367 = _load("w337_cell_reflow_sibling", REPO / "tools" / "check_table_overflow_wrap.py")
    SRCSET = _load("w337_srcset_sibling", SCRIPTS / "check_srcset_width_audit.py")
except SystemExit as exc:                            # pragma: no cover
    print(str(exc), file=sys.stderr)
    raise SystemExit(2)

Node = W199.Node
InputLaw = W199.InputLaw
SfwViolation = W199.SfwViolation
BANNED_SFW_TOKENS = SRCSET.BANNED_SFW_TOKENS

# ------------------------------------------------------------- vocabularies

DECL_SPLIT_RE = re.compile(r";")
PROP_VAL_RE = W367.PROP_VAL_RE
RULE_BODY_RE = W367.RULE_BODY_RE
CSS_COMMENT_RE = W199.CSS_COMMENT_RE

V_PROPS = ("overflow-y", "overflow-block")
H_PROPS = ("overflow-x", "overflow-inline")
ALL_OV = V_PROPS + H_PROPS + ("overflow",)
SIZE_V = ("height", "max-height")
SIZE_H = ("width", "max-width")
STICKY_PROPS = ("position", "top", "right", "bottom", "left")
BG_PROPS = ("background", "background-color")
AXIS_PROPS = STICKY_PROPS + ALL_OV + SIZE_V + SIZE_H
INTEREST2 = frozenset(AXIS_PROPS + BG_PROPS)

SCROLLABLE = frozenset(("auto", "scroll", "hidden"))   # create a scrollport
NONCONTAINER = frozenset(("visible", "clip"))          # clip does NOT pair
VALID_OV = SCROLLABLE | NONCONTAINER | frozenset(("overlay",))
GLOBAL_KEYWORDS = frozenset(("inherit", "initial", "unset", "revert",
                             "revert-layer"))
FUNC_VALUE_RE = re.compile(r"(?:var|env|calc|attr)\s*\(", re.I)
# min()/max()/clamp() ARE size answers when an argument is a real length
# (site/style.css ships max-width:min(210px,42vw) and min-width:min(560px,
# 100%)): axis_size_constrained must read them, unlike the var()/calc()
# values that stay invisible. A length token MUST appear inside the parens,
# so min(var(--a),var(--b)) remains an unknown and keeps warning.
SIZE_VALUE_RE = re.compile(
    r"^(?:(?:min|max|clamp)\s*\([^)]*"
    r"(?:\d+(?:\.\d+)?(?:px|%|em|rem|vh|vw|vmin|vmax|ch|ex|pt|pc|in|cm|mm|q)"
    r"|\b0\b)[^)]*\)"
    r"|[+-]?(?:\d+(?:\.\d+)?|\.\d+)"
    r"(?:px|%|em|rem|vh|vw|vmin|vmax|ch|ex|pt|pc|in|cm|mm|q)"
    r"|0|fit-content|max-content|min-content)(?![\w-])", re.I)
STICKY_VALUES = ("sticky", "-webkit-sticky")


def first_token(val: str) -> str:
    toks = val.split()
    return toks[0] if toks else ""


def axis_scrollable(styles: Dict[str, str], props: Sequence[str],
                    other_props: Sequence[str]) -> bool:
    """True when an element with `styles` is a scroll container on `props`.

    Implements the pairing rule (MDN overflow-x, quoted in the header): an
    axis whose own first token is absent or ``visible`` computes to ``auto``
    when the OTHER axis declares ``auto|scroll|hidden``; ``clip`` breaks the
    pairing by design. The ``overflow`` shorthand's tokens are (x, y).
    """
    own = next((styles[p] for p in props if styles.get(p)), "")
    t = first_token(own)
    if t in SCROLLABLE:
        return True
    if t == "clip":
        return False
    return _pairs(styles, other_props)


def _pairs(styles: Dict[str, str], other_props: Sequence[str]) -> bool:
    """Pairing contribution from the other logical prop or the shorthand."""
    for p in other_props:
        if first_token(styles.get(p, "")) in SCROLLABLE:
            return True
    ov = styles.get("overflow", "")
    if not ov or FUNC_VALUE_RE.search(ov):
        return False
    toks = ov.split()
    if len(toks) == 1:
        return toks[0] in SCROLLABLE
    if len(toks) == 2:
        return True     # <x> <y>: either scrollable half pairs the other axis
    return False


def axis_size_constrained(styles: Dict[str, str],
                          props: Sequence[str]) -> bool:
    """Declared px/%/viewport-ish size answers the zero-range condition.

    Documented limit: constraints expressed through layout (grid tracks,
    flex basis, aspect-ratio) are invisible to a static parser — same FN
    family as W367's @media rule.
    """
    for p in props:
        val = styles.get(p, "")
        if not val or FUNC_VALUE_RE.search(val):
            continue
        if SIZE_VALUE_RE.match(val.strip()):
            return True
    return False


# --------------------------------------------------------- rule extraction

def rules_from_css2(css_text: str) -> List[Tuple[List[str], Dict[str, str]]]:
    """(selector-list, {prop: lower value}) pairs, source order.

    Copy of W367's ``rules_from_css`` with INTEREST2 (geometry/scroll props);
    the two tools' property vocabularies stay disjoint by design.
    """
    css_text = CSS_COMMENT_RE.sub(" ", css_text)
    out: List[Tuple[List[str], Dict[str, str]]] = []
    for selector, decls in RULE_BODY_RE.findall(css_text):
        selector = selector.strip()
        if selector.startswith("@") or not decls.strip():
            continue
        props: Dict[str, str] = {}
        for piece in DECL_SPLIT_RE.split(decls):
            m = PROP_VAL_RE.match(piece)
            if not m:
                continue
            prop = m.group(1).lower()
            if prop not in INTEREST2:
                continue
            val = re.sub(r"\s*!important\b", "", m.group(2).strip(),
                         flags=re.I).lower().strip()
            props[prop] = val
        if props:
            out.append(([s.strip() for s in selector.split(",") if s.strip()],
                        props))
    return out


def page_css_rules2(page: Path, html_text: str, root: Path,
                    cache: Dict[Path, List[Tuple[List[str], Dict[str, str]]]]
                    ) -> List[Tuple[List[str], Dict[str, str]]]:
    """Relative linked sheets, then inline <style> blocks (document order)."""
    rules: List[Tuple[List[str], Dict[str, str]]] = []
    root_abs = root.resolve()
    for lm in re.finditer(r"<link\b[^>]*>", html_text, re.I):
        tag = lm.group(0)
        if not re.search(r"\brel\s*=\s*[\"']?stylesheet", tag, re.I):
            continue
        href = re.search(r"""\bhref\s*=\s*["']([^"']+)["']""", tag, re.I)
        if not href:
            continue
        url = href.group(1)
        if url.startswith(("http://", "https://", "//", "mailto:", "data:")):
            continue          # offline: remote CSS cannot be read, never frees
        target = (page.parent / url).resolve()
        if target not in cache:
            text = ""
            try:
                inside = target == root_abs or root_abs in target.parents
            except OSError:
                inside = False
            if inside and target.is_file():
                text = target.read_text(encoding="utf-8", errors="replace")
            cache[target] = rules_from_css2(text)
        rules.extend(cache[target])
    for sm in re.finditer(r"<style\b[^>]*>(.*?)</style\s*>", html_text,
                          re.I | re.S):
        rules.extend(rules_from_css2(sm.group(1)))
    return rules


def resolved(node: Node, chain: Sequence[Node],
             rules: Sequence[Tuple[List[str], Dict[str, str]]],
             props: Sequence[str]) -> Dict[str, str]:
    """Cascade for non-inherited props (W367 engine; inline beats rules)."""
    return dict(W367.effective_style(node, chain, rules, props))


# --------------------------------------------------------------------- laws

def find_sticky_offset_axes(styles: Dict[str, str]) -> Tuple[bool, bool]:
    """(vertical stick, horizontal stick) once position is sticky."""
    if styles.get("position", "") not in STICKY_VALUES:
        return False, False
    vert = bool(styles.get("top", "") or styles.get("bottom", ""))
    horiz = bool(styles.get("left", "") or styles.get("right", ""))
    return vert, horiz


def label_of(node: Node) -> str:
    return node.tag + "".join("." + c for c in sorted(node.classes())[:2])


def judge_cell(cell: Node, page: Path, rules, census: dict,
               wide: bool) -> List[dict]:
    chain = W367.node_chain(cell)
    styles = resolved(cell, chain, rules, AXIS_PROPS)
    if styles.get("position", "") not in STICKY_VALUES:
        return []
    census["sticky_cells"] += 1
    if wide:
        census["sticky_cells_wide_table"] += 1
    vert, horiz = find_sticky_offset_axes(styles)
    if not vert and not horiz:
        census["sticky_no_offset"] += 1
        return [{
            "law": "A3", "page": str(page), "line": cell.line,
            "detail": ("position:sticky with none of top/right/bottom/left "
                       "set: the cell never sticks (MDN position: the offsets "
                       "define the sticky constraint rectangle)"),
        }]
    findings: List[dict] = []
    captured_live = False
    for vertical in (True, False):
        if not (vert if vertical else horiz):
            continue
        axis = "vertical" if vertical else "horizontal"
        census["sticky_axis_" + axis] += 1
        props = V_PROPS if vertical else H_PROPS
        other = H_PROPS if vertical else V_PROPS
        size_props = SIZE_V if vertical else SIZE_H
        container: Optional[Node] = None
        for anc in reversed(chain[:-1]):
            anc_chain = chain[:chain.index(anc) + 1]
            astyles = resolved(anc, anc_chain, rules, AXIS_PROPS)
            if not axis_scrollable(astyles, props, other):
                continue
            container = anc
            if axis_size_constrained(astyles, size_props):
                captured_live = True
            else:
                findings.append({
                    "law": "E1", "page": str(page), "line": cell.line,
                    "detail": (f"sticky {axis} offset captured by "
                               f"<{label_of(anc)}> which never scrolls that "
                               f"axis: no {size_props[0]}/{size_props[1]} "
                               f"declared, so the box grows with its content, "
                               f"has zero stick range and the header never "
                               f"pins (pairing rule: overflow-x on the "
                               f"wrapper computed overflow-y to auto — MDN "
                               f"overflow-x)"),
            })
            break
        if container is None:
            census["sticky_viewport_" + axis] += 1
    if captured_live:
        bg = resolved(cell, chain, rules, BG_PROPS)
        bval = (bg.get("background-color", "") or
                bg.get("background", "")).strip()
        if (not bval or "transparent" in bval.split()) \
                and not FUNC_VALUE_RE.search(bval):
            census["sticky_transparent_bg"] += 1
            findings.append({
                "law": "A1", "page": str(page), "line": cell.line,
                "detail": ("sticky cell in a live scrollport declares no "
                           "opaque background: table rows scroll visibly "
                           "underneath the pinned header"),
            })
    return findings


def judge_pairing(cell: Node, chain: Sequence[Node], page: Path,
                  rules, seen: set) -> List[dict]:
    """A2: scrollable horizontal axis + EXPLICIT overflow-y:visible."""
    findings: List[dict] = []
    for anc in chain[:-1]:
        anc_chain = chain[:chain.index(anc) + 1]
        styles = resolved(anc, anc_chain, rules, ALL_OV)
        xval = (styles.get("overflow-x", "") or
                styles.get("overflow-inline", ""))
        yval = (styles.get("overflow-y", "") or
                styles.get("overflow-block", ""))
        ov = styles.get("overflow", "").split()
        if len(ov) == 2:
            xval = xval or ov[0]
            yval = yval or ov[1]
        if first_token(xval) in SCROLLABLE and first_token(yval) == "visible":
            key = (str(page), id(anc))
            if key in seen:
                continue
            seen.add(key)
            findings.append({
                "law": "A2", "page": str(page), "line": anc.line,
                "detail": (f"<{label_of(anc)}> declares a scrollable "
                           f"overflow-x with an explicit overflow-y:visible: "
                           f"per the pairing rule visible computes to auto, "
                           f"so this box becomes a vertical scroll container "
                           f"and clips/contains what the author expected to "
                           f"overflow (MDN overflow-x)"),
            })
    return findings


def judge_invalid_overflow(page: Path,
                           rules: Sequence[Tuple[List[str], Dict[str, str]]]
                           ) -> List[dict]:
    """E2: an overflow keyword the browser drops (page-level, rule order)."""
    findings: List[dict] = []
    for idx, (sels, props) in enumerate(rules):
        for prop in ALL_OV:
            val = props.get(prop, "")
            if not val or FUNC_VALUE_RE.search(val):
                continue
            toks = val.split()
            if len(toks) not in (1, 2) or any(
                    t not in VALID_OV and t not in GLOBAL_KEYWORDS
                    for t in toks):
                findings.append({
                    "law": "E2", "page": str(page), "line": 0, "_order": idx,
                    "detail": (f"'{prop}:{val}' in rule "
                               f"'{', '.join(sels)[:40]}' is not a valid "
                               f"overflow value (valid: visible|hidden|clip|"
                               f"scroll|auto, one or two tokens): the whole "
                               f"declaration is dropped, so no scroll/clip "
                               f"box exists here; ellipsis belongs to "
                               f"text-overflow, not overflow"),
                })
    return findings


# ----------------------------------------------------------------------- run

def sfw_guard(text: str) -> None:
    W199.sfw_guard(text, BANNED_SFW_TOKENS)


def run(root: Path, min_cols: int, min_width_px: int,
        excludes: List[str]) -> dict:
    files = W199.walk_html(root, excludes)
    if not files:
        raise InputLaw(f"no *.html under {root}")
    cache: Dict[Path, List[Tuple[List[str], Dict[str, str]]]] = {}
    findings: List[dict] = []
    seen_pair: set = set()
    census = {"files_scanned": 0, "tables_total": 0, "tables_wide": 0,
              "tables_exempt_presentation": 0, "sticky_cells": 0,
              "sticky_cells_wide_table": 0,
              "sticky_axis_vertical": 0, "sticky_axis_horizontal": 0,
              "sticky_viewport_vertical": 0, "sticky_viewport_horizontal": 0,
              "sticky_no_offset": 0, "sticky_transparent_bg": 0,
              "by_law": {}}
    for page in files:
        try:
            html_text = page.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            raise InputLaw(f"unreadable {page}: {exc}") from exc
        census["files_scanned"] += 1
        sfw_guard(str(page.relative_to(root)))
        rules = page_css_rules2(page, html_text, root, cache)
        for f in judge_invalid_overflow(page, rules):
            sfw_guard(f["detail"])
            findings.append(f)
        _, tables = W199.build_tree(html_text)
        for table in tables:
            census["tables_total"] += 1
            if table.attrs.get("role", "").lower() in ("presentation", "none"):
                census["tables_exempt_presentation"] += 1
                continue
            wide = (W199.column_count(table) >= min_cols
                    or W199.declared_px(table) >= min_width_px)
            if wide:
                census["tables_wide"] += 1
            # sticky laws key on sticky CELLS, not on table width: the
            # zero-range capture is identical in a narrow table, and W199's
            # wide-table gate is a different axis (censused above, not needed)
            for cell in W199.collect_cells(table):
                for f in judge_cell(cell, page, rules, census, wide):
                    sfw_guard(f["detail"])
                    findings.append(f)
                for f in judge_pairing(cell, W367.node_chain(cell), page,
                                       rules, seen_pair):
                    sfw_guard(f["detail"])
                    findings.append(f)
    order = {id(f): f.pop("_order", 0) for f in findings}
    for law in ("E1", "E2", "A1", "A2", "A3"):
        n = sum(1 for f in findings if f["law"] == law)
        if n:
            census["by_law"][law] = n
    findings.sort(key=lambda f: (f["page"], f["line"], f["law"],
                                 order[id(f)], f["detail"]))
    return {"schema": SCHEMA, "root": root.as_posix(),
            "knobs": {"min_cols": min_cols, "min_width_px": min_width_px,
                      "excludes": sorted(excludes)},
            "census": census, "findings": findings}


def to_md(report: dict) -> str:
    c = report["census"]
    k = report["knobs"]
    lines = [
        "# Table sticky / scroll-axis audit "
        "(`l3-portfolio/table-sticky-scrollaxis/v1`)",
        "",
        f"root `{report['root']}` | knobs min_cols={k['min_cols']} "
        f"min_width_px={k['min_width_px']}",
        f"files {c['files_scanned']} | tables {c['tables_total']} (wide "
        f"{c['tables_wide']}, presentation-exempt "
        f"{c['tables_exempt_presentation']}) | sticky cells "
        f"{c['sticky_cells']} (v-offset {c['sticky_axis_vertical']}, "
        f"h-offset {c['sticky_axis_horizontal']}, viewport-stuck v/h "
        f"{c['sticky_viewport_vertical']}/{c['sticky_viewport_horizontal']}, "
        f"no-offset {c['sticky_no_offset']}, transparent-bg "
        f"{c['sticky_transparent_bg']})",
        "",
    ]
    if not report["findings"]:
        lines.append("No findings: every sticky cell resolves to a scrollport "
                     "with a real stick range or to the viewport, and every "
                     "overflow declaration is a valid keyword.")
    else:
        lines.append("| law | page | line | detail |")
        lines.append("|---|---|---|---|")
        for f in report["findings"]:
            lines.append(f"| {f['law']} | {f['page']} | {f['line']} "
                         f"| {f['detail'].replace('|', chr(92) + '|')} |")
        lines.append("")
        lines.append("E1/E2 are errors (sticky captured by a zero-range "
                     "scroll container; invalid overflow keyword dropped by "
                     "the browser). A1/A2/A3 are advisories (transparent "
                     "sticky background; explicit overflow-y:visible pairing "
                     "trap; sticky with no offsets). Wrapper presence/quality "
                     "is W199's axis, cell reflow is W367's; site/page.html "
                     "is never read.")
    lines.append("")
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="table sticky / scroll-axis correctness gate")
    ap.add_argument("--root", default="site")
    ap.add_argument("--exclude", action="append", default=[])
    ap.add_argument("--min-cols", type=int, default=6)
    ap.add_argument("--min-width-px", type=int, default=640)
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--md-out")
    ap.add_argument("--json-out")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    if args.min_cols < 1 or args.min_width_px < 1:
        print("InputLaw: --min-cols and --min-width-px must be >= 1",
              file=sys.stderr)
        return 2
    root = Path(args.root)
    if not root.is_dir():
        print(f"InputLaw: --root {root} is not a directory", file=sys.stderr)
        return 2
    try:
        report = run(root, args.min_cols, args.min_width_px, args.exclude)
    except InputLaw as exc:
        print(f"InputLaw: {exc}", file=sys.stderr)
        return 2
    except SfwViolation as tok:
        print(f"SfwViolation: banned token '{tok}' - no artifact written",
              file=sys.stderr)
        return 3

    payload = json.dumps(report, indent=1, sort_keys=True) + "\n"
    md = to_md(report)
    errors = sum(1 for f in report["findings"] if f["law"] in ("E1", "E2"))
    advisories = sum(1 for f in report["findings"] if f["law"] in
                     ("A1", "A2", "A3"))
    if args.md_out:
        Path(args.md_out).write_text(md, encoding="utf-8")
    if args.json_out:
        Path(args.json_out).write_text(payload, encoding="utf-8")
    if args.json:
        sys.stdout.write(payload)
    elif not args.quiet:
        sys.stdout.write(md)
    if errors:
        return 1
    if advisories and args.strict_advisories:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
