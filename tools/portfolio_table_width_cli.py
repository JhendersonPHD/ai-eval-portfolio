#!/usr/bin/env python3
"""portfolio_table_width_cli.py — wide-table WIDTH-BORNE + scroll-affordance
gate (W377, 2026-12-26).

Read-only, stdlib-only, offline, deterministic (no clock, no mtime; findings
sorted by page -> line -> law -> detail; JSON with ``sort_keys=True``). Walks
every ``*.html`` under ``--root``, RE-USES the W199 parser/wide-table gate and
the W367 CSS rule engine instead of a second copy, and audits the two axes
neither incumbent reads: does the scroll box actually FIT the page, and does a
touch user get told the table scrolls.

WHY THIS TOOL EXISTS (incumbents read before writing, all stay in force):

  * ``scripts/check_table_scroll_wrap.py`` (W199) owns CONTAINMENT: is a wide
    table inside an ``overflow-x:auto`` ancestor (W1), is that wrapper
    focusable (A1), is the declaration on the table itself (A2). It stops the
    moment a wrapper exists -- it never asks whether the wrapper is bounded to
    the viewport or whether the affordance is discoverable.
  * ``tools/check_table_overflow_wrap.py`` (W367) owns CELL REFLOW CAUSES:
    nowrap cells (E1), ellipsis without title (E2), unbreakable runs that fix
    min-content width (A1/A2). It reads cell text presentation only.
  * grep ``scrollbar-width|scroll-hint|webkit-scrollbar`` across ``tools/`` +
    ``scripts/``: page builders only, no auditor. Three shipped failure modes
    nobody gates:
      - ``overflow-x:auto`` on an UNBOUNDED wrapper does not scroll. A block
        box with ``width:auto`` inside a shrinking flex/grid parent resolves
        to max-content (the classic ``min-width:auto`` flex-item trap): the
        wrapper grows, the PAGE scrolls, and the mobile table is unreadable
        even though "we added a scroll wrapper". The fix is a viewport-bound
        size on the scroller itself: ``max-width:100%``, an explicit width,
        ``fit-content``, or the flex escape ``min-width:0``.
      - overlay scrollbars (iOS, Android, macOS by default) render NOTHING on
        a non-scrolled table. Every hint the practitioner literature
        recommends -- ``scrollbar-width:thin``, ``::-webkit-scrollbar``
        sizing, a fade/gradient mask, an explicit "swipe" legend, an arrow
        glyph, a ``data-scroll-hint``/``aria-describedby`` hook -- makes the
        scroll discoverable. Zero of them is gated today.
      - ``<meta name="viewport">`` is the precondition for the entire
        responsive-table stack: without it a phone renders at the ~980px
        virtual viewport, ``max-width:100%`` measures against 980, and every
        wrapper audit is moot.

Grounding (live URLs, fetched 2026-12-26 through search_hub; cache-reused):
  https://www.lullabot.com/articles/responsive-html-tables-presenting-data-accessible-way
      practitioner consensus: wrap the table, scroll the wrapper, and make
      the scroll DISCOVERABLE -- an invisible scroll region on touch reads as
      broken layout to the user.
  https://developer.mozilla.org/en-US/docs/Web/CSS/min-width
      flex/grid items default to ``min-width:auto`` -- they refuse to shrink
      below content size, which is exactly why an unbounded "scroll wrapper"
      grows the page instead of scrolling.
  https://developer.mozilla.org/en-US/docs/Web/CSS/scrollbar-width
      ``thin``/``none`` styling exists precisely because overlay scrollbars
      give no affordance; ``::-webkit-scrollbar`` is the parallel lever.
  https://developer.mozilla.org/en-US/docs/Web/HTML/Viewport_meta_tag
      no viewport meta -> mobile browsers pick the ~980px virtual viewport;
      every percentage width in the document resolves against it.

Laws (schema ``l3-portfolio/table-width-affordance/v1``):

Errors (rc 1):

 W1 unbounded_scroll_wrapper  a wide table IS rescued by a scroll wrapper
                              (W199's declaration test) but that wrapper
                              carries NO viewport-bound size: neither an
                              inline/CSS-rule ``max-width``, a positive
                              ``width``/``inline-size``/``flex-basis`` or
                              percent size, ``fit-content``, nor the flex
                              escape ``min-width:0`` -- AND the wrapper sits
                              in a shrinking environment (a flex/grid
                              ancestor, inline or via rule). With no such
                              environment (pure static block flow) auto
                              blocks DO shrink to the viewport, so the case
                              is censused ``scrollers_static_flow_na`` and
                              stays silent: fail toward silence, not noise.

Advisories (rc-neutral; --strict-advisories promotes them to rc 1):

 A1 no_scroll_affordance      the scroller is bounded but publishes ZERO
                              touch hint: no ``scrollbar-width``/``scrollbar-
                              color``, no ``::-webkit-scrollbar`` rule, no
                              fade/gradient or edge-shadow declaration
                              targeting the wrapper, no ``data-scroll-hint``
                              / ``aria-describedby`` hook, no swipe/scroll/
                              drag word in wrapper or caption text, no arrow
                              glyph. Overlay scrollbars render nothing at
                              rest, so on iOS/Android the cut-off column is
                              invisible.
 A2 viewport_missing          the page has wide tables but NO
                              ``<meta name="viewport">``: phones render
                              980px virtual and the W199/W367 stack is moot.
 A3 viewport_zoom_locked      viewport exists but ``user-scalable=no`` or
                              ``maximum-scale`` < 2 blocks pinch-zoom --
                              WCAG 1.4.4 Resize-text intent.
 A4 wrapper_px_pins_table     the wrapper declares an inline px ``width``
                              >= the table's declared px width >= --wide-px
                              and no ``max-width``: the scroller shows the
                              whole table on desktop and the PAGE, not the
                              box, decides overflow (double-scrollbar trap).

Deliberately NOT owned, with owners named: wrapper EXISTENCE and
focusability (W199 W1/A1/A2 -- read here only as the rescue condition), cell
nowrap/ellipsis/unbreakable-run causes (W367 E1/E2/A1/A2), caption/scope/
label semantics (W341, W267), header structure (W285), duplicate ids (W280).
``role="presentation"``/``none`` tables are EXEMPT from every law but
censused. Pages with NO wide table are exempt from A2/A3 (a dedicated
viewport auditor owns the general case; this gate fires where the damage
would actually land).

CSS model: identical documented limits to W367 -- ``<style>`` blocks and
relative linked sheets under ``--root``, last-simple-selector subjects, all
combinators as descendant, pseudo-classes ignored, ``[attr]`` presence only,
remote CSS never fetched and never freeing. At-rule bodies are harvested
(the documented FN axis). ``width``/``max-width`` are NOT inherited: only
the scroller's own inline style or own-subject rules bound it. The
shrinking-environment scan reads ancestors' own-subject rules and inline
styles only.

Input law (rc 2, fail-closed, nothing written): root missing or not a
directory; zero ``*.html`` under root; ``--min-cols < 1``, ``--min-width-px
< 1`` or ``--wide-px < 2``; an HTML file that cannot be read.

SFW law (rc 3, fail-closed, aborts BEFORE any artifact is written): every
page path and every finding detail is checked against
``BANNED_SFW_TOKENS``, imported from ``check_srcset_width_audit.py`` (no
second copy in the lane), same protocol as W199/W367.

Usage:
    portfolio_table_width_cli.py [--root DIR] [--exclude GLOB]...
        [--min-cols N] [--min-width-px N] [--wide-px N]
        [--strict-advisories] [--json] [--md-out FILE] [--json-out FILE]
        [--quiet]

Exit codes: 0 clean, 1 any W-error (any law under --strict-advisories),
2 bad invocation, 3 SFW violation.

Verification (W377):
    python3 tools/portfolio_table_width_cli.py --root site --json
    python3 -m pytest tools/test_portfolio_table_width_cli.py -q
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

TOOLS = Path(__file__).resolve().parent
REPO = TOOLS.parent
SCRIPTS = REPO / "scripts"

SCHEMA = "l3-portfolio/table-width-affordance/v1"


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


try:  # one parser, one CSS engine, one SFW vocabulary (the W367 pattern)
    W199 = _load("w377_scroll_wrap_sibling",
                 SCRIPTS / "check_table_scroll_wrap.py")
    W367 = _load("w377_overflow_wrap_sibling",
                 TOOLS / "check_table_overflow_wrap.py")
    SRCSET = _load("w377_srcset_sibling",
                   SCRIPTS / "check_srcset_width_audit.py")
except SystemExit as exc:                            # pragma: no cover
    print(str(exc), file=sys.stderr)
    raise SystemExit(2)

Node = W199.Node
InputLaw = W199.InputLaw
SfwViolation = W199.SfwViolation
BANNED_SFW_TOKENS = SRCSET.BANNED_SFW_TOKENS

# -------------------------------------------------------------------- vocab

SCROLL_DECL_RE = W199.OVERFLOW_DECL_RE      # overflow(-x|-inline): auto|scroll
PX_DECL_RE = re.compile(r"\bwidth\s*:\s*(\d+(?:\.\d+)?)px", re.I)

# a size declaration on the scroller itself that caps it to its container
BOUND_DECL_RE = re.compile(r"\bmax-(?:width|inline-size)\s*:", re.I)
BOUNDED_VALUE_RE = re.compile(
    r"""(?:^|[;{\s])(?:
          (?:width|inline-size|block-size|flex-basis|flex)\s*:\s*
              (?:\d+(?:\.\d+)?%|fit-content|stretch|min-content|max-content
               |\d+(?:\.\d+)?vw|0)
        | max-(?:width|inline-size)\s*:\s*\S
        | min-width\s*:\s*(?:0|0px)\b
        )""", re.I | re.X)
FLEX_OR_GRID_RE = re.compile(r"\b(?:inline-)?(?:flex|grid)\b", re.I)
CH_SIZING_RE = re.compile(r"\d+ch\b", re.I)
VIEWPORT_META_RE = re.compile(
    r"<meta\b[^>]*\bname\s*=\s*[\"']?viewport[\"']?[^>]*>", re.I)
ZOOM_LOCK_RE = re.compile(
    r"\buser-scalable\s*=\s*(?:no|0)\b|"
    r"\bmaximum-scale\s*=\s*(?:[01](?:\.\d+)?|1\.5|1\.9)\b", re.I)

SCROLLBAR_HINT_RE = re.compile(
    r"\bscrollbar-(?:width|color)\s*:|::-webkit-scrollbar", re.I)
MASK_HINT_RE = re.compile(
    r"(?:background|mask|mask-image)(?:-[a-z]+)*\s*:[^;]*gradient", re.I)
EDGE_SHADOW_RE = re.compile(r"\bbox-shadow\s*:", re.I)
HOOK_ATTR_RE = re.compile(r"data-scroll-hint|aria-describedby|data-scroll\b",
                          re.I)
WORD_HINT_RE = re.compile(
    r"\b(swipe|scroll|drag|horizontally)\b|scroll\s+(?:left|right|sideways)",
    re.I)
ARROW_RE = re.compile(
    r"[\u2190-\u21FF\u2B05-\u2B07\u27A1]|&(?:rarr|rightarrow|#8594|#8596);")
RULE_BODY_RE = W367.RULE_BODY_RE
DECL_SPLIT_RE = W367.DECL_SPLIT_RE
PROP_VAL_RE = W367.PROP_VAL_RE

WIDTH_PROPS = ("max-width", "width", "min-width", "inline-size", "block-size",
               "flex-basis", "flex", "max-inline-size")
ENV_PROPS = ("display", "grid-template-columns", "grid-template",
             "min-width", "max-width")
INTEREST = frozenset(WIDTH_PROPS + ENV_PROPS +
                     ("background-image", "background", "mask-image", "mask",
                      "box-shadow", "overflow", "overflow-x",
                      "overflow-inline", "scrollbar-width", "scrollbar-color",
                      "scrollbar-gutter"))
STYLE_BLOCK_RE = re.compile(r"<style\b[^>]*>(.*?)</style\s*>", re.I | re.S)


# ------------------------------------------------------------- CSS rule view

def harvest_rules(css_text: str) -> List[Tuple[List[str], Dict[str, str]]]:
    """(selector-list, {prop: lower value}) with the W367 parse contract."""
    css_text = W199.CSS_COMMENT_RE.sub(" ", css_text)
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
            if prop not in INTEREST:
                continue
            val = re.sub(r"\s*!important\b", "", m.group(2).strip(),
                         flags=re.I).lower().strip()
            props[prop] = val
        if props:
            out.append(([s.strip() for s in selector.split(",") if s.strip()],
                        props))
    return out


def rules_page_css(page: Path, html_text: str, root: Path,
                   cache: Dict[Path, list]) -> list:
    """Relative linked sheets, then inline <style> blocks (document order).

    Same walk as W367.page_css_rules but with THIS file's vocabulary (W367
    filters width/max-width out at parse time; mutating the sibling would
    change W367's finding set mid-CI, so the harvest is re-run here).
    """
    rules: list = []
    root_abs = root.resolve()
    for m in re.finditer(r"<link\b[^>]*>", html_text, re.I):
        tag = m.group(0)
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
            cache[target] = harvest_rules(text)
        rules.extend(cache[target])
    for m in STYLE_BLOCK_RE.finditer(html_text):
        rules.extend(harvest_rules(m.group(1)))
    return rules


def linked_css_text(page: Path, html_text: str, root: Path,
                    cache: Dict[Path, str]) -> str:
    """Raw text of relative linked stylesheets (coarse flex/grid scan only)."""
    blob: List[str] = []
    root_abs = root.resolve()
    for m in re.finditer(r"<link\b[^>]*>", html_text, re.I):
        tag = m.group(0)
        if not re.search(r"\brel\s*=\s*[\"']?stylesheet", tag, re.I):
            continue
        href = re.search(r"""\bhref\s*=\s*["']([^"']+)["']""", tag, re.I)
        if not href:
            continue
        url = href.group(1)
        if url.startswith(("http://", "https://", "//", "mailto:", "data:")):
            continue
        target = (page.parent / url).resolve()
        if target not in cache:
            text = ""
            try:
                inside = target == root_abs or root_abs in target.parents
            except OSError:
                inside = False
            if inside and target.is_file():
                text = target.read_text(encoding="utf-8", errors="replace")
            cache[target] = text
        blob.append(cache[target])
    return "\n".join(blob)


# -------------------------------------------------------------- tree helpers

def node_chain(node: Node) -> List[Node]:
    return W367.node_chain(node)


def own_rule_decls(node: Node, chain: Sequence[Node], rules
                   ) -> Dict[str, List[str]]:
    """prop -> values, from rules whose SUBJECT is `node` (source order)."""
    got: Dict[str, List[str]] = {}
    for selectors, props in rules:
        if not any(W367.applies(node, chain, s) for s in selectors):
            continue
        for key, val in props.items():
            got.setdefault(key, []).append(val)
    return got


def ancestors_of(node: Node, limit: int = 8) -> List[Node]:
    out: List[Node] = []
    cur = node.parent
    while cur is not None and cur.tag != "#root" and len(out) < limit:
        out.append(cur)
        cur = cur.parent
    return out


def find_scroll_ancestor(table: Node, rules) -> Optional[Node]:
    """Nearest ancestor (or the table itself, W199 A2 case) declaring h-scroll.

    Declaration = inline style hit, or own-subject rule value hit for
    overflow/overflow-x/overflow-inline: auto|scroll.
    """
    cur = table.parent
    while cur is not None and cur.tag != "#root":
        chain = node_chain(cur)
        if SCROLL_DECL_RE.search(cur.style()):
            return cur
        for prop, vals in own_rule_decls(cur, chain, rules).items():
            if prop in ("overflow", "overflow-x", "overflow-inline") and any(
                    SCROLL_DECL_RE.search(prop + ":" + v) for v in vals):
                return cur
        cur = cur.parent
    if SCROLL_DECL_RE.search(table.style()):
        return table
    for prop, vals in own_rule_decls(table, node_chain(table), rules).items():
        if prop in ("overflow", "overflow-x") and any(
                SCROLL_DECL_RE.search(prop + ":" + v) for v in vals):
            return table
    return None


# ------------------------------------------------------- bounding resolution

def style_is_bounded(style_text: str) -> bool:
    return bool(BOUND_DECL_RE.search(style_text)
                or BOUNDED_VALUE_RE.search(style_text))


def width_bounds(node: Node, chain, rules) -> bool:
    """Bounded via inline style or a rule whose subject is `node`."""
    if style_is_bounded(node.style()):
        return True
    for prop, vals in own_rule_decls(node, chain, rules).items():
        if prop in WIDTH_PROPS:
            joined = "".join(";" + prop + ":" + v for v in vals) + ";"
            if style_is_bounded(joined):
                return True
    return False


def env_shrinking(node: Node, chain, rules) -> bool:
    """Is `node` plausibly inside a shrinking (flex/grid) container?

    Ancestors' inline styles and own-subject rules decide precisely; a
    document-level grep decides conservatively (flex/grid anywhere makes the
    min-width:auto trap reachable for SOME ancestor chain; the wrapper here
    shares classes with page CSS, so coarse is honest).
    """
    for anc in ancestors_of(node):
        anc_chain = chain[:chain.index(anc) + 1] if anc in chain else None
        if FLEX_OR_GRID_RE.search(anc.style()):
            return True
        if CH_SIZING_RE.search(anc.style()):
            return True
        if anc_chain is None:
            continue
        for prop, vals in own_rule_decls(anc, anc_chain, rules).items():
            if prop == "display" and any(FLEX_OR_GRID_RE.search(v)
                                          for v in vals):
                return True
            if prop in ("grid-template-columns", "grid-template") and any(vals):
                return True
            if prop in ("min-width", "max-width") and any(CH_SIZING_RE.search(v)
                                                           for v in vals):
                return True
    return False


def doc_has_flex_grid(css_blob: str) -> bool:
    """Coarse scan: any display:flex|grid declaration in page + linked CSS."""
    return bool(re.search(r"\bdisplay\s*:\s*(?:inline-)?(?:flex|grid)\b",
                          css_blob, re.I)
                or re.search(r"\bgrid-template", css_blob, re.I)
                or re.search(r"\bdisplay\s*:\s*flex\b", css_blob, re.I))


# ------------------------------------------------------------- hint coverage

def subtree_text(node: Node) -> str:
    return W199.subtree_text(node)


def caption_text(table: Node) -> str:
    for c in table.children:
        if c.tag == "caption":
            return subtree_text(c)
    return ""


def hint_scopes_text(scroller: Node, table: Node) -> str:
    """Visible text the user reads AT the table: wrapper subtree + caption."""
    return subtree_text(scroller)[:600] + " " + caption_text(table)
def hint_blob(scroller: Node, chain, rules, html_text: str) -> str:
    """All declaration text in hint range for this scroller."""
    blob = scroller.style()
    for prop, vals in own_rule_decls(scroller, chain, rules).items():
        blob += ";" + prop + ":" + ";".join(vals)
    # page-global: webkit/scrollbar theming anywhere implies sized bars
    return blob + ";" + html_text


def affordance_present(scroller: Node, table: Node, chain, rules,
                       html_text: str) -> Tuple[bool, str]:
    blob = hint_blob(scroller, chain, rules, html_text)
    if SCROLLBAR_HINT_RE.search(blob):
        return True, "scrollbar styling"
    if MASK_HINT_RE.search(blob):
        return True, "gradient/fade mask"
    near = hint_scopes_text(scroller, table)
    if WORD_HINT_RE.search(near):
        return True, "hint word"
    if ARROW_RE.search(near):
        return True, "arrow glyph"
    if EDGE_SHADOW_RE.search(blob):
        return True, "edge shadow"
    if any(HOOK_ATTR_RE.search(k) for k in scroller.attrs):
        return True, "data/aria hook"
    return False, ""


# --------------------------------------------------------------------- judge

def judge_table(table: Node, page: Path, rules, html_text: str,
                min_cols: int, min_width_px: int, wide_px: int,
                doc_flexgrid: bool) -> Tuple[List[dict], int, dict]:
    """(findings, wide?, counters). Presentation roles exempt upstream."""
    findings: List[dict] = []
    counters = {"bounded": 0, "unbounded": 0, "static_na": 0,
                "hinted": 0, "no_hint": 0}
    cols = W199.column_count(table)
    px = W199.declared_px(table)
    if cols < min_cols and px < min_width_px:
        return findings, 0, counters
    scroller = find_scroll_ancestor(table, rules)
    if scroller is None:
        return findings, 1, counters      # W199 W1 owns "no wrapper at all"
    schain = node_chain(scroller)
    bounded = width_bounds(scroller, schain, rules)
    if not bounded:
        if doc_flexgrid or env_shrinking(scroller, schain, rules):
            counters["unbounded"] += 1
            label = scroller.attrs.get("class") or f"<{scroller.tag}>"
            findings.append({
                "law": "W1", "page": str(page), "line": scroller.line,
                "detail": (f"scroll wrapper '{label}' (line {scroller.line}) "
                           "declares overflow-x auto/scroll but no max-width, "
                           "width, fit-content or min-width:0, while the page "
                           "uses flex/grid: inside a min-width:auto flex item "
                           "the scroller resolves to max-content and the PAGE "
                           "scrolls instead of the table (MDN min-width; "
                           "WCAG 1.4.10 320px reflow)"),
            })
        else:
            counters["static_na"] += 1     # auto blocks shrink; silent
    else:
        counters["bounded"] += 1
        hinted, why = affordance_present(scroller, table, schain, rules,
                                         html_text)
        if hinted:
            counters["hinted"] += 1
        else:
            counters["no_hint"] += 1
            findings.append({
                "law": "A1", "page": str(page), "line": scroller.line,
                "detail": (f"bounded scroll wrapper (line {scroller.line}) "
                           "publishes no touch affordance: no scrollbar "
                           "styling, fade/mask, edge shadow, data-scroll-hint"
                           "/aria-describedby hook, swipe/scroll word or "
                           "arrow glyph -> overlay scrollbars render nothing "
                           "at rest, the cut-off column is invisible on "
                           "iOS/Android (Lullabot)"),
            })
    sw_px = [int(float(m.group(1))) for m in PX_DECL_RE.finditer(
        scroller.style())]
    if sw_px and px >= wide_px and max(sw_px) >= px \
            and not BOUND_DECL_RE.search(scroller.style()):
        findings.append({
            "law": "A4", "page": str(page), "line": scroller.line,
            "detail": (f"wrapper pins width:{max(sw_px)}px >= table "
                       f"{px}px with no max-width: the scroller never "
                       "scrolls its own box; page-level overflow decides "
                       "(double-scrollbar trap)"),
        })
    return findings, 1, counters


def viewport_judge(html_text: str, wide_here: int, page: Path) -> List[dict]:
    if wide_here == 0:
        return []                    # no wide tables -> not this gate's page
    findings: List[dict] = []
    m = VIEWPORT_META_RE.search(html_text)
    if m is None:
        findings.append({
            "law": "A2", "page": str(page), "line": 1,
            "detail": ("page carries wide <table> content but no "
                       "<meta name=\"viewport\">: phones render at the "
                       "~980px virtual viewport, max-width:100% measures "
                       "against 980 and mobile reflow is moot "
                       "(MDN viewport meta tag)"),
        })
        return findings
    if ZOOM_LOCK_RE.search(m.group(0)):
        line = html_text[:m.start()].count("\n") + 1
        findings.append({
            "law": "A3", "page": str(page), "line": line,
            "detail": ("viewport meta locks pinch-zoom (user-scalable=no or "
                       "maximum-scale < 2): users cannot magnify dense "
                       "benchmark columns; WCAG 1.4.4 Resize-text intent"),
        })
    return findings


def sfw_guard(text: str) -> None:
    W199.sfw_guard(text, BANNED_SFW_TOKENS)


# ----------------------------------------------------------------------- run

def run(root: Path, min_cols: int, min_width_px: int, wide_px: int,
        excludes: List[str]) -> dict:
    files = W367.walk_html(root, excludes)
    if not files:
        raise InputLaw(f"no *.html under {root}")
    rule_cache: Dict[Path, list] = {}
    sheet_cache: Dict[Path, str] = {}
    findings: List[dict] = []
    census = {"files_scanned": 0, "tables_total": 0, "tables_wide": 0,
              "tables_exempt_presentation": 0, "wide_with_scroller": 0,
              "scrollers_bounded": 0, "scrollers_unbounded": 0,
              "scrollers_static_flow_na": 0, "scrollers_hinted": 0,
              "scrollers_no_hint": 0, "viewport_pages": 0,
              "viewport_missing_pages": 0, "viewport_zoom_locked": 0,
              "by_law": {}}
    for page in files:
        try:
            html_text = page.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            raise InputLaw(f"unreadable {page}: {exc}") from exc
        census["files_scanned"] += 1
        sfw_guard(str(page.relative_to(root)))
        rules = rules_page_css(page, html_text, root, rule_cache)
        doc_flexgrid = doc_has_flex_grid(
            html_text + ";" + linked_css_text(page, html_text, root,
                                              sheet_cache))
        _, tables = W199.build_tree(html_text)
        wide_here = 0
        for table in tables:
            census["tables_total"] += 1
            if table.attrs.get("role", "").lower() in ("presentation", "none"):
                census["tables_exempt_presentation"] += 1
                continue
            found, wide, counters = judge_table(
                table, page, rules, html_text, min_cols, min_width_px,
                wide_px, doc_flexgrid)
            census["tables_wide"] += wide
            if wide and find_scroll_ancestor(table, rules) is not None:
                census["wide_with_scroller"] += 1
            census["scrollers_bounded"] += counters["bounded"]
            census["scrollers_unbounded"] += counters["unbounded"]
            census["scrollers_static_flow_na"] += counters["static_na"]
            census["scrollers_hinted"] += counters["hinted"]
            census["scrollers_no_hint"] += counters["no_hint"]
            for f in found:
                sfw_guard(f["detail"])
            findings.extend(found)
            wide_here += wide
        vf = viewport_judge(html_text, wide_here, page)
        if VIEWPORT_META_RE.search(html_text):
            census["viewport_pages"] += 1
        for f in vf:
            sfw_guard(f["detail"])
            if f["law"] == "A2":
                census["viewport_missing_pages"] += 1
            elif f["law"] == "A3":
                census["viewport_zoom_locked"] += 1
        findings.extend(vf)
    for law in ("W1", "A1", "A2", "A3", "A4"):
        n = sum(1 for f in findings if f["law"] == law)
        if n:
            census["by_law"][law] = n
    findings.sort(key=lambda f: (f["page"], f["line"], f["law"], f["detail"]))
    return {"schema": SCHEMA, "root": root.as_posix(),
            "knobs": {"min_cols": min_cols, "min_width_px": min_width_px,
                      "wide_px": wide_px, "excludes": sorted(excludes)},
            "census": census, "findings": findings}


def to_md(report: dict) -> str:
    c = report["census"]
    k = report["knobs"]
    lines = [
        "# Table width-bounds + scroll-affordance audit "
        "(`l3-portfolio/table-width-affordance/v1`)",
        "",
        f"root `{report['root']}` | knobs min_cols={k['min_cols']} "
        f"min_width_px={k['min_width_px']} wide_px={k['wide_px']}",
        f"files {c['files_scanned']} | tables {c['tables_total']} (wide "
        f"{c['tables_wide']}, presentation-exempt "
        f"{c['tables_exempt_presentation']}) | wide-with-scroller "
        f"{c['wide_with_scroller']} (bounded {c['scrollers_bounded']}, "
        f"unbounded {c['scrollers_unbounded']}, static-flow-na "
        f"{c['scrollers_static_flow_na']}) | hinted "
        f"{c['scrollers_hinted']} / no-hint {c['scrollers_no_hint']} | "
        f"viewport pages {c['viewport_pages']} (missing "
        f"{c['viewport_missing_pages']}, zoom-locked "
        f"{c['viewport_zoom_locked']})",
        "",
    ]
    if not report["findings"]:
        lines.append("No findings: every wide-table scroller is bounded and "
                     "advertised; viewport meta present and zoom-unlocked.")
    else:
        lines.append("| law | page | line | detail |")
        lines.append("|---|---|---|---|")
        for f in report["findings"]:
            lines.append(f"| {f['law']} | {f['page']} | {f['line']} "
                         f"| {f['detail'].replace('|', chr(92) + '|')} |")
        lines.append("")
        lines.append("W1 is an error (overflow scroller with no viewport-bound "
                     "size inside a flex/grid page -> the PAGE scrolls). A1 "
                     "(no touch affordance on a bounded scroller), A2 (no "
                     "viewport meta where wide tables live), A3 (zoom-locked "
                     "viewport) and A4 (wrapper px pinned to table px) are "
                     "advisories. Wrapper EXISTENCE/focusability stays W199; "
                     "cell nowrap/unbreakable runs stay W367; site/page.html "
                     "is never read.")
    lines.append("")
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="wide-table width-bounds + scroll-affordance gate")
    ap.add_argument("--root", default="site")
    ap.add_argument("--exclude", action="append", default=[])
    ap.add_argument("--min-cols", type=int, default=6)
    ap.add_argument("--min-width-px", type=int, default=640)
    ap.add_argument("--wide-px", type=int, default=640)
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--md-out")
    ap.add_argument("--json-out")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    if args.min_cols < 1 or args.min_width_px < 1 or args.wide_px < 2:
        print("InputLaw: --min-cols/--min-width-px must be >= 1 and "
              "--wide-px >= 2", file=sys.stderr)
        return 2
    root = Path(args.root)
    if not root.is_dir():
        print(f"InputLaw: --root {root} is not a directory", file=sys.stderr)
        return 2
    try:
        report = run(root, args.min_cols, args.min_width_px, args.wide_px,
                     args.exclude)
    except InputLaw as exc:
        print(f"InputLaw: {exc}", file=sys.stderr)
        return 2
    except SfwViolation as tok:
        print(f"SfwViolation: banned token '{tok}' - no artifact written",
              file=sys.stderr)
        return 3

    errors = [f for f in report["findings"] if f["law"].startswith("W")]
    rc = 1 if (errors or (args.strict_advisories and report["findings"])) \
        else 0
    if not args.quiet:
        if args.json:
            print(json.dumps(report, sort_keys=True, indent=2))
        else:
            print(to_md(report))
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(report, sort_keys=True, indent=2) + "\n",
            encoding="utf-8")
    if args.md_out:
        Path(args.md_out).write_text(to_md(report), encoding="utf-8")
    return rc


if __name__ == "__main__":
    sys.exit(main())
