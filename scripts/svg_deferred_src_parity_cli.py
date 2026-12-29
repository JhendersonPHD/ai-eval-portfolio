#!/usr/bin/env python3
"""svg_deferred_src_parity_cli.py — W506 (mm4, 2026-12-29): the DEFERRED SVG
source seam — charts that reach an ``<img>`` only at runtime, through a
``data-*-src`` attribute plus a JavaScript ``el.src = …`` assignment — checked
for reference soundness, box parity, placeholder honesty and name fallback.

Read-only, pure stdlib, offline, no clock, no network, no pixels. Output is
byte-deterministic: findings sort by ``(file, line, law, target)`` and no
timestamp is emitted.

THE GAP THIS CLI OWNS (measured 2026-12-29, not asserted)
----------------------------------------------------------
Every SVG auditor in this lane reads a ``src=`` that is already in the markup
and compares it to something. None asks what happens when the source is NOT in
the markup at all:

  svg_resource_intrinsic_size_cli.py (W351)  R1-R5 on static ``src=``; its
      ``resolve_src`` returns ``None`` for a ``data:`` URI, and it reads neither
      ``data-*`` attributes nor scripts.
  check_image_crop_fit.py (W173)  C1-C3 under an explicit ``object-fit``; it
      decodes ``data:`` URIs but only for the static ``src`` it found in the
      page, and never compares a placeholder to a deferred asset.
  svg_chart_title_aspect_lint_cli.py (W344), svg_viewbox_title_host_cli.py
      (W492), check_svg_viewbox_aspect_cli.py (W213),
      portfolio_svg_viewbox_audit_cli.py (W128), check_svg_charts.py,
      svg_viewport_box_consistency_cli.py (W339)  root/geometry/host laws on
      what is inside the file.

Blindness probe (2026-12-29, tempdir fixture): a page whose only chart
reference is ``<button data-vp-src="media/chart.svg">`` plus
``<img id="lb" src="data:image/svg+xml,…" width="760" height="440">`` with a
``#lb{width:760px;height:440px}`` box; ``media/chart.svg`` is a well-formed
1000x200 (5:1) chart with a title and a valid viewBox. The five file-level
SVG auditors above all returned **rc 0** — the asset is clean, so the defect is
invisible to them. The two near-neighbours fire on other axes and neither
grades the seam: ``check_img_loading_attrs.py`` (W113) reports L4 for a
different ``img`` and explicitly **declines a verdict** on the ``data:``
placeholder (A5, "intrinsic size unknown"), while
``asset_reachability_closure_cli.py`` (W481) only proves the token appears
somewhere in a ``.js``. Nothing in the repo can say that a 5:1 chart is being
swapped into a 1.73:1 box, because no tool looks at the seam at all.


LAWS (schema ``l3-portfolio/svg-deferred-src-parity/v1``)

ERROR (rc 1)
  D1 deferred_ref_unresolved   a ``data-*-src`` naming an ``.svg`` that resolves
      to no file under the page directory or any scanned root. The chart is one
      click away and that click opens nothing.
  D2 deferred_box_letterbox    the swap target reserves a FIXED box (both axes
      absolute — CSS, or presentation attributes where the author CSS is silent)
      whose ratio differs from the deferred asset's intrinsic ratio beyond
      ``--tol``. The consequence depends on the fit the seam inherits: with CSS
      ``object-fit:contain``/``scale-down``, or the default ``fill`` plus an asset
      ``preserveAspectRatio`` that is absent/``meet``, the plot shrinks inside
      dead-space bars; with ``preserveAspectRatio="none"`` the data itself is
      stretched non-uniformly; ``cover`` crops, ``object-fit:none`` clips. The
      mode and the wasted share of the constrained axis are both named.
  D4 deferred_asset_no_ratio   the deferred asset states neither absolute
      ``width``+``height`` nor a 4-value ``viewBox``: nothing in it claims a
      ratio, so no box can be matched to it and the swap can never be graded.
  D5 swap_asset_no_intrinsic_size  the target is auto-sized (CSS
      ``width:auto;height:auto``, no box of its own) and the asset has a
      viewBox but NO absolute width/height: a replaced element with an intrinsic
      ratio and no intrinsic dimensions falls back to the CSS default object
      size 300x150 (2:1), so any asset whose ratio is not 2:1 renders
      letterboxed on open. This is the seam-specific case W351 R1 cannot see:
      the element is never in the markup with this src.

ADVISORY
  D3 placeholder_box_mismatch  the target's INITIAL source (usually a
      ``data:image/svg+xml`` spacer) reserves a ratio that differs from a
      swapped asset's ratio beyond ``--tol``, and the target's box is NOT fixed
      by CSS. Before the click the stage holds the placeholder's shape; after it
      holds the asset's, so the dialog reflows on every chart switch.
  A1 literal_name_fallback     the script feeding the seam falls back to a
      hard-coded literal for the swapped element's name source (``alt``/title
      attribute) when the name attribute is absent, on a tag that also carries
      an svg-valued deferred source. A generic literal announced as a data
      chart's name is worse than silence.
  A2 swap_box_parent_driven    the target's box is percentage/viewport driven
      (``width:100%`` / ``vh`` axes), so parity depends on layout the static
      model cannot resolve. Counted, never guessed.
  A3 deferred_never_swapped    a ``data-*-src`` attribute no script under the
      scanned roots ever reads: the chart is shipped, referenced, never shown.
  A4 swap_source_unenumerable  a ``.src`` assignment in a script that carries an
      svg deferred source, whose own source is a computed value
      (``item.poster``): the set of assets that can enter that box cannot be
      enumerated. Video-poster assignments stay out of scope.

Counted, not gated (owned elsewhere, disclosed): static ``src=`` box parity
(W351 R2 / W173 C3 / W113 L4-L5 — presence of a reservation, never the truth of
a swapped one), viewBox presence and validity (W103 / W128), title and desc
semantics (W344 / W485), the asset's byte budget (W103 V3), dangling static
references (W481), ``<link rel=icon>`` contexts.

STATED LIMITS — the static model, stated rather than guessed
  * CSS matching is a subset: tag / ``.class`` / ``#id`` / ``[attr]`` /
    ``[attr=value]`` compounds joined by descendant or child combinators.
    A rule carrying a pseudo-class, pseudo-element, ``*``, ``~``, ``+``, or
    nested inside ``@media`` / ``@supports`` / ``@layer``, is NOT applied; it is
    counted in ``css_rules_skipped``.
  * Cascade order is sheet order then rule order, inline style last. Specificity
    is not modelled; a later rule wins. Documented approximation.
  * Script linking is by the attribute named in the assignment: ``X.src =
    btn.getAttribute('data-vp-src')``, or ``X.src = v`` where ``v`` is bound in
    the same file to such a call. A source bound to an element by
    ``getElementById``/``querySelector('#id')`` links to that element. Nothing is
    resolved by guessing.
  * ``data:`` placeholders are parsed for width/height/viewBox only; never
    fetched, never rasterised.

rc law: 0 no error findings (advisories move rc only under --strict);
1 >=1 ERROR, or any finding under --strict; 2 input law (no such root, bad
--tol/--top, output inside a scanned root); 3 boundary law — protected tree,
raw RFC1918 literal, or banned token in scanned content — fail-closed, nothing
written.

Usage:
  python3 scripts/svg_deferred_src_parity_cli.py --root site \
      --json-out reports/x.json --md-out reports/x.md
  knobs: --tol 0.02  --strict  --top 25  --json  --exclude GLOB
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple
from urllib.parse import unquote

SCHEMA = "l3-portfolio/svg-deferred-src-parity/v1"
VERSION = "1.0.0"
TOOL = "svg_deferred_src_parity_cli"

PROTECTED_PREFIXES = (
    "/home/jonathon/ZWork", "/home/jonathon/Probate",
    "/mnt/backup", "koopa:/mnt/backup",
)
LAN_RE = re.compile(
    r"\b(?:10(?:\.\d{1,3}){3}|"
    r"192\.168(?:\.\d{1,3}){2}|"
    r"172\.(?:1[6-9]|2\d|3[01])(?:\.\d{1,3}){2})\b")
BANNED_TOKENS = frozenset({
    "erotic", "porn", "porno", "pornographic", "nudity", "nude", "nudes",
    "naked", "orgasm", "orgasms", "masturbation", "masturbating",
    "intercourse", "genitalia", "penis", "vulva", "vagina", "breasts",
    "nipple", "nipples", "anal", "fetish", "bondage", "succubus", "lewd",
})

LAW_ORDER = ("D1", "D2", "D3", "D4", "D5", "A1", "A2", "A3", "A4")
LAW_CODE = {
    "D1": "deferred_ref_unresolved",
    "D2": "deferred_box_letterbox",
    "D3": "placeholder_box_mismatch",
    "D4": "deferred_asset_no_ratio",
    "D5": "swap_asset_no_intrinsic_size",
    "A1": "literal_name_fallback",
    "A2": "swap_box_parent_driven",
    "A3": "deferred_never_swapped",
    "A4": "swap_source_unenumerable",
}
SEVERITY = {law: ("error" if law.startswith("D") and law != "D3" else "advisory")
            for law in LAW_ORDER}

ABS_TO_PX = {"": 1.0, "px": 1.0, "pt": 96.0 / 72.0, "pc": 16.0,
             "in": 96.0, "cm": 96.0 / 2.54, "mm": 96.0 / 25.4, "q": 96.0 / 101.6}
LEN_RE = re.compile(r"^\s*([+-]?\d+(?:\.\d+)?)\s*([a-z%]*)\s*$", re.I)
# CSS 2.1 §10.4 default object size for a replaced element with no intrinsic
# dimensions.
DEFAULT_OBJECT = (300.0, 150.0)
DEFAULT_OBJECT_RATIO = DEFAULT_OBJECT[0] / DEFAULT_OBJECT[1]


class InputLaw(Exception):
    pass


class BoundaryLaw(Exception):
    pass


def _guard_path(p: Path) -> None:
    s = str(p)
    for pref in PROTECTED_PREFIXES:
        if s.startswith(pref):
            raise BoundaryLaw("protected tree")
    if LAN_RE.search(s):
        raise BoundaryLaw("raw LAN literal in path")


def _guard_content(text: str) -> None:
    low = text.lower()
    for tok in BANNED_TOKENS:
        if re.search(r"\b" + re.escape(tok) + r"\b", low):
            raise BoundaryLaw("banned token in scanned content")
    if LAN_RE.search(text):
        raise BoundaryLaw("raw LAN literal in scanned content")


def abs_px(value: Optional[str]) -> Optional[float]:
    """Absolute length in px; None for auto, %, vh/vw, or junk."""
    if value is None:
        return None
    m = LEN_RE.match(value)
    if not m:
        return None
    n, unit = float(m.group(1)), m.group(2).lower()
    return n * ABS_TO_PX[unit] if unit in ABS_TO_PX else None


def line_of(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


# --------------------------------------------------------------- the asset
class Asset:
    """What this tool reads from one SVG file's root element."""

    __slots__ = ("label", "ratio", "ratio_source", "intrinsic", "par")

    def __init__(self, label: str, text: str) -> None:
        self.label = label
        m = re.search(r"<svg\b[^>]*>", text, re.I)
        attrs = dict(re.findall(r"""([\w:-]+)\s*=\s*["']([^"']*)["']""",
                                m.group(0))) if m else {}
        w = abs_px(attrs.get("width"))
        h = abs_px(attrs.get("height"))
        vb = (attrs.get("viewBox") or attrs.get("viewbox") or "").replace(",", " ").split()
        vw = vh = None
        if len(vb) == 4:
            try:
                vw, vh = float(vb[2]), float(vb[3])
            except ValueError:
                vw = vh = None
        self.ratio: Optional[float] = None
        self.ratio_source = "none"
        if vw and vh:
            self.ratio, self.ratio_source = vw / vh, "viewBox"
        elif w and h:
            self.ratio, self.ratio_source = w / h, "width/height"
        self.intrinsic = w is not None and h is not None
        self.par = (attrs.get("preserveAspectRatio")
                    or attrs.get("preserveaspectratio")
                    or "xMidYMid meet").strip()

    @property
    def ok_ratio(self) -> bool:
        return self.ratio is not None


def parse_data_uri_svg(uri: str) -> Optional[Asset]:
    """Box facts from a ``data:image/svg+xml`` placeholder. Never fetched."""
    if not uri.lower().startswith("data:image/svg"):
        return None
    body = unquote(uri.split(",", 1)[1]) if "," in uri else ""
    if "<svg" not in body:
        return None
    return Asset("data: placeholder", body)


# ------------------------------------------------------------- HTML model
class Node:
    __slots__ = ("tag", "attrs", "line", "parent", "children")

    def __init__(self, tag: str, attrs: Dict[str, str], line: int,
                 parent: Optional["Node"]) -> None:
        self.tag = tag
        self.attrs = attrs
        self.line = line
        self.parent = parent
        self.children: List["Node"] = []

    def classes(self) -> List[str]:
        return (self.attrs.get("class") or "").split()


VOID = {"img", "br", "hr", "meta", "link", "input", "source", "track", "wbr",
        "area", "base", "col", "embed", "param"}


class Tree(HTMLParser):
    """Element tree with ids, classes and parent links, plus line numbers."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = Node("#document", {}, 0, None)
        self.stack: List[Node] = [self.root]

    def _add(self, tag: str, raw_attrs, line: int) -> Node:
        node = Node(tag.lower(), {k.lower(): (v or "") for k, v in raw_attrs},
                    line, self.stack[-1])
        self.stack[-1].children.append(node)
        return node

    def handle_starttag(self, tag, attrs):
        node = self._add(tag, attrs, self.getpos()[0])
        if tag.lower() not in VOID:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self._add(tag, attrs, self.getpos()[0])

    def handle_endtag(self, tag):
        tag = tag.lower()
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                return

    def walk(self) -> List[Node]:
        out: List[Node] = []
        stack = list(reversed(self.root.children))
        while stack:
            n = stack.pop()
            out.append(n)
            stack.extend(reversed(n.children))
        return out


DEFERRED_ATTR_RE = re.compile(r"^data-(?:[a-z0-9_-]*-)?src$", re.I)
SVG_VALUE_RE = re.compile(r"\.svg(?:[?#].*)?$", re.I)


class DeferredRef:
    __slots__ = ("page", "line", "attr", "value", "name_attr", "node")

    def __init__(self, page: str, line: int, attr: str, value: str,
                 name_attr: Optional[str], node: Node) -> None:
        self.page = page
        self.line = line
        self.attr = attr
        self.value = value
        self.name_attr = name_attr
        self.node = node


def collect_deferred(page: str, nodes: Sequence[Node]) -> List[DeferredRef]:
    """Every ``data-*-src`` whose value is an .svg path or an svg data URI."""
    refs: List[DeferredRef] = []
    for n in nodes:
        name_attr = next((a for a in n.attrs
                          if a.startswith("data-") and a.endswith("title")), None)
        for attr, val in sorted(n.attrs.items()):
            if not DEFERRED_ATTR_RE.match(attr):
                continue
            if SVG_VALUE_RE.search(val.split("#")[0].split("?")[0]) or \
                    val.lower().startswith("data:image/svg"):
                refs.append(DeferredRef(page, n.line, attr, val, name_attr, n))
    return refs


# ------------------------------------------------------------------- CSS
COMPOUND_RE = re.compile(r"""
      (?P<tag>^[a-zA-Z][\w-]*)
    | \#(?P<id>[\w-]+)
    | \.(?P<cls>[\w-]+)
    | \[(?P<attr>[\w:-]+)(?:=(?P<val>"[^"]*"|'[^']*'|[^\]]*))?\]
""", re.X)


def split_selector(sel: str) -> Optional[List[List[Tuple[str, str]]]]:
    """Compound chain (rightmost last) for a supported selector, else None."""
    if any(ch in sel for ch in ":*+~()|>=") or "\\\"" in sel:
        return None
    chain: List[List[Tuple[str, str]]] = []
    for part in re.split(r"\s+", sel.strip()):
        if part in (">", ""):
            continue
        pos = 0
        compounds: List[Tuple[str, str]] = []
        while pos < len(part):
            m = COMPOUND_RE.match(part, pos)
            if not m:
                return None
            if m.group("tag"):
                compounds.append(("tag", m.group("tag").lower()))
            elif m.group("id"):
                compounds.append(("id", m.group("id")))
            elif m.group("cls"):
                compounds.append(("class", m.group("cls")))
            else:
                val = (m.group("val") or "").strip("\"'")
                compounds.append(("attr", f"{m.group('attr')}={val}"))
            pos = m.end()
        if compounds:
            chain.append(compounds)
    return chain or None


def compound_matches(node: Node, compound: Sequence[Tuple[str, str]]) -> bool:
    for kind, val in compound:
        if kind == "tag":
            if node.tag != val:
                return False
        elif kind == "id":
            if node.attrs.get("id") != val:
                return False
        elif kind == "class":
            if val not in node.classes():
                return False
        else:
            name, _, want = val.partition("=")
            got = node.attrs.get(name)
            if got is None or (want and got != want):
                return False
    return True


def selector_matches(node: Node, chain: Sequence[Sequence[Tuple[str, str]]]) -> bool:
    if not compound_matches(node, chain[-1]):
        return False
    anc = node.parent
    for compound in reversed(chain[:-1]):
        while anc is not None and not compound_matches(anc, compound):
            anc = anc.parent
        if anc is None:
            return False
        anc = anc.parent
    return True


class CssRule:
    __slots__ = ("selector", "decls", "line", "chain")

    def __init__(self, selector: str, decls: Dict[str, str], line: int,
                 chain: Sequence[Sequence[Tuple[str, str]]]) -> None:
        self.selector = selector
        self.decls = decls
        self.line = line
        self.chain = chain


DECL_RE = re.compile(r"([a-zA-Z-]+)\s*:\s*([^;{}]+)")
BLOCK_RE = re.compile(r"([^{}]+)\{([^{}]*)\}")


def parse_css(text: str) -> Tuple[List[CssRule], int]:
    """Flat rule scan. Nested (at-rule) blocks are counted as skipped."""
    rules: List[CssRule] = []
    skipped = 0
    for m in BLOCK_RE.finditer(text):
        head = m.group(1).strip()
        if not head or head.startswith("@"):
            continue
        prefix = text[:m.start(1)]
        nested = prefix.count("{") > prefix.count("}")
        decls: Dict[str, str] = {}
        for d in DECL_RE.finditer(m.group(2)):
            decls[d.group(1).lower()] = d.group(2).strip()
        line = line_of(text, m.start())
        for sel in head.split(","):
            sel = sel.strip()
            if not sel:
                continue
            chain = None if nested else split_selector(sel)
            if chain is None:
                skipped += 1
                continue
            rules.append(CssRule(sel, decls, line, chain))
    return rules, skipped


class RuleIndex:
    """Rules keyed by their rightmost id/class/tag so matching stays linear."""

    def __init__(self, rules: Sequence[CssRule]) -> None:
        self.by_key: Dict[str, List[CssRule]] = {}
        self.total = len(rules)
        for r in rules:
            for kind, val in r.chain[-1]:
                if kind == "attr":
                    continue
                self.by_key.setdefault(f"{kind}:{val}", []).append(r)
                if kind != "tag":
                    break
            else:
                self.by_key.setdefault("*", []).append(r)

    def apply(self, node: Node) -> Dict[str, str]:
        keys = {f"tag:{node.tag}", f"id:{node.attrs.get('id', '')}"}
        keys |= {f"class:{c}" for c in node.classes()}
        keys.add("*")
        merged: Dict[str, str] = {}
        for key in keys:
            for r in self.by_key.get(key, ()):
                if selector_matches(node, r.chain):
                    merged.update(r.decls)
        for d in DECL_RE.finditer(node.attrs.get("style") or ""):
            merged[d.group(1).lower()] = d.group(2).strip()
        return merged


def resolve_box(node: Node, index: RuleIndex) -> Tuple[str, Optional[float], str, Dict[str, str]]:
    """(kind, ratio, source, merged declarations).

    kind: ``fixed``  both axes absolute -> the box is the element's own, and a
                     mismatch with the asset ratio is real dead space/stretch;
          ``parent`` an axis is %/vw/vh/calc -> layout-driven, ungradeable;
          ``asset``  axes are auto (or one auto, one absolute) -> the used box
                     keeps the IMAGE ratio, so there is nothing to be off from;
          ``none``   nothing declares a box at all.

    Author CSS outranks the width/height presentation attributes: an explicit
    ``width:auto`` retires the attribute box, which is exactly what a runtime
    swap relies on and exactly what a fixed box breaks.
    """
    decls = index.apply(node)
    state: Dict[str, Tuple[str, Optional[float]]] = {}
    css_axes = 0
    for axis in ("width", "height"):
        val = decls.get(axis)
        if val is not None:
            css_axes += 1
            v = val.strip().lower()
            px = abs_px(v)
            if px is not None:
                state[axis] = ("abs", px)
            elif v in ("auto", ""):
                state[axis] = ("auto", None)
            elif "%" in v or v.endswith(("vw", "vh", "vmin", "vmax")) or "calc(" in v:
                state[axis] = ("rel", None)
            else:
                state[axis] = ("unknown", None)
            continue
        px = abs_px(node.attrs.get(axis))
        state[axis] = ("abs", px) if px else ("none", None)
    if css_axes == 0:
        w = state["width"][1]
        h = state["height"][1]
        if w and h:
            return ("fixed", w / h, "width/height attributes", decls)
        return ("none", None, "no box declared", decls)
    if state["width"][0] == "abs" and state["height"][0] == "abs":
        return ("fixed", state["width"][1] / state["height"][1],
                "css width+height", decls)
    if "rel" in {s[0] for s in state.values()} or "unknown" in {s[0] for s in state.values()}:
        return ("parent", None, "percentage/viewport-driven axes", decls)
    ar = (decls.get("aspect-ratio") or "").strip().lower()
    if ar and ar != "auto":
        a, _, b = ar.partition("/")
        try:
            num, den = float(a), float(b) if b else 1.0
            if num and den:
                return ("fixed", num / den, "css aspect-ratio", decls)
        except ValueError:
            pass
    if {s[0] for s in state.values()} <= {"auto", "none"}:
        return ("asset", None, "auto axes (box follows the image)", decls)
    return ("asset", None, "one absolute axis, ratio follows the image", decls)


# ------------------------------------------------------------------ JS
BIND_RE = re.compile(
    r"""(?:var|let|const)\s+(\w+)\s*=\s*document\.(?:getElementById\(\s*['"]([^'"]+)['"]\s*\)"""
    r"""|querySelector\(\s*['"]#([\w-]+)['"]\s*\))""")
ASSIGN_RE = re.compile(r"""\b(\w+)\.src\s*=\s*([^;\n]+)""")
GETATTR_RE = re.compile(r"""getAttribute\(\s*['"]([\w-]+)['"]\s*\)""")
FALLBACK_RE = re.compile(
    r"""getAttribute\(\s*['"]([\w-]+)['"]\s*\)\s*\|\|\s*['"]([^'"]+)['"]""")
VAR_GETATTR_RE = re.compile(
    r"""(?:var|let|const)\s+(\w+)\s*=\s*[^;\n]*?getAttribute\(\s*['"]([\w-]+)['"]""")


class SwapSite:
    __slots__ = ("script", "line", "target_id", "target_var", "expr",
                 "source_attrs", "unlinked", "mentions_svg")

    def __init__(self, script: str, line: int, target_id: Optional[str],
                 target_var: str, expr: str, source_attrs: List[str],
                 unlinked: bool, mentions_svg: bool) -> None:
        self.script = script
        self.line = line
        self.target_id = target_id
        self.target_var = target_var
        self.expr = expr
        self.source_attrs = source_attrs
        self.unlinked = unlinked
        self.mentions_svg = mentions_svg


def parse_script(path: str, text: str) -> Tuple[List[SwapSite], List[Tuple[str, str, int]]]:
    binds = {m.group(1): (m.group(2) or m.group(3)) for m in BIND_RE.finditer(text)}
    var_attrs: Dict[str, List[str]] = {}
    for m in VAR_GETATTR_RE.finditer(text):
        if DEFERRED_ATTR_RE.match(m.group(2)):
            var_attrs.setdefault(m.group(1), []).append(m.group(2))
    sites: List[SwapSite] = []
    for m in ASSIGN_RE.finditer(text):
        var, expr = m.group(1), m.group(2).strip()
        attrs = sorted({a for a in GETATTR_RE.findall(expr) if DEFERRED_ATTR_RE.match(a)})
        for name in re.findall(r"\b(\w+)\b", expr):
            attrs.extend(var_attrs.get(name, ()))
        attrs = sorted(set(attrs))
        sites.append(SwapSite(
            path, line_of(text, m.start()), binds.get(var), var, expr, attrs,
            unlinked=not attrs and ".svg" not in expr.lower(),
            mentions_svg=False))
    svg_local = any(s.source_attrs for s in sites)
    for s in sites:
        s.mentions_svg = svg_local or ".svg" in s.expr.lower()
    literals = [(m.group(1), m.group(2), line_of(text, m.start()))
                for m in FALLBACK_RE.finditer(text)
                if m.group(1).endswith(("title", "alt", "name"))]
    return sites, literals


# ------------------------------------------------------------- resolution
def resolve_asset(src: str, page: Path, roots: Sequence[Path]) -> Optional[Path]:
    src = src.split("#", 1)[0].split("?", 1)[0]
    if not src or src.startswith(("http:", "https:", "//", "data:", "mailto:")):
        return None
    cand = Path(src)
    tries: List[Path] = []
    if cand.is_absolute():
        tries.extend(r / src.lstrip("/") for r in roots)
    else:
        tries.append(page.parent / src)
        tries.extend(r / src for r in roots)
    for t in tries:
        try:
            if t.is_file():
                return t
        except OSError:
            continue
    return None


def waste_pct(box: float, art: float) -> float:
    """Share of the constrained axis lost to bars under a meet/contain fit."""
    return (1.0 - min(box, art) / max(box, art)) * 100.0


def fit_mode(asset_par: str, decls: Dict[str, str]) -> str:
    """What a box/asset ratio mismatch does, given CSS object-fit and the SVG's
    own preserveAspectRatio. For an SVG-as-image the intrinsic ratio drives the
    concrete object size, so ``object-fit`` decides first; under the default
    ``fill`` the drawing is handed to the SVG viewport and ``preserveAspectRatio``
    decides: ``meet``/``slice`` letterbox or crop inside the box, ``none``
    stretches the plot itself."""
    of = (decls.get("object-fit") or "fill").strip().lower()
    if of in {"contain", "scale-down"}:
        return "letterbox"
    if of == "cover":
        return "crop"
    if of == "none":
        return "clip"
    if asset_par.lower().endswith("none"):
        return "stretch"
    return "letterbox"


OUTCOME_TEXT = {
    "letterbox": "letterboxed (dead-space bars around the plot)",
    "crop": "cropped (the plot is clipped to the box)",
    "clip": "clipped (intrinsic size placed in a foreign box)",
    "stretch": "stretched (non-uniform scale of the data itself)",
}


def outcome(mode: str) -> str:
    return OUTCOME_TEXT.get(mode, mode)


# --------------------------------------------------------------- scanning
SCANNED = {".html": "html", ".htm": "html", ".js": "js", ".css": "css", ".svg": "svg"}


def iter_files(roots: Sequence[Path], excludes: Sequence[str]) -> List[Tuple[Path, Path, str]]:
    out: List[Tuple[Path, Path, str]] = []
    seen = set()
    for r in roots:
        for p in sorted(r.rglob("*")):
            kind = SCANNED.get(p.suffix.lower())
            if not p.is_file() or kind is None:
                continue
            rel = str(p.relative_to(r))
            if any(fnmatch.fnmatch(rel, pat) or fnmatch.fnmatch(p.name, pat)
                   for pat in excludes):
                continue
            key = str(p)
            if key in seen:
                continue
            seen.add(key)
            out.append((p, r, kind))
    return out


def analyse(roots: Sequence[Path], excludes: Sequence[str], tol: float,
            top: int) -> Dict:
    entries = iter_files(roots, excludes)
    for p, _, _ in entries:
        _guard_path(p)
    by_kind: Dict[str, List[Tuple[Path, Path]]] = {"html": [], "js": [], "css": [], "svg": []}
    for p, r, kind in entries:
        by_kind[kind].append((p, r))

    css_rules: List[CssRule] = []
    css_skipped = 0
    for p, _ in by_kind["css"]:
        text = p.read_text(encoding="utf-8", errors="replace")
        _guard_content(text)
        rules, skipped = parse_css(text)
        css_rules.extend(rules)
        css_skipped += skipped
    index = RuleIndex(css_rules)

    swap_sites: List[SwapSite] = []
    script_literals: Dict[str, List[Tuple[str, str, int]]] = {}
    for p, _ in by_kind["js"]:
        text = p.read_text(encoding="utf-8", errors="replace")
        _guard_content(text)
        sites, literals = parse_script(str(p), text)
        swap_sites.extend(sites)
        if literals:
            script_literals[str(p)] = literals

    linked_attrs = {a for s in swap_sites for a in s.source_attrs}
    asset_cache: Dict[str, Asset] = {}

    def asset_of(path: Path) -> Asset:
        key = str(path)
        if key not in asset_cache:
            text = path.read_text(encoding="utf-8", errors="replace")
            _guard_content(text)
            asset_cache[key] = Asset(key, text)
        return asset_cache[key]

    findings: List[Dict] = []
    census = {
        "pages": len(by_kind["html"]), "scripts": len(by_kind["js"]),
        "stylesheets": len(by_kind["css"]), "svg_files": len(by_kind["svg"]),
        "deferred_refs": 0, "resolved_refs": 0, "unresolved_refs": 0,
        "swap_sites": len(swap_sites), "svg_swap_sites": 0,
        "unenumerable_swap_sites": 0, "consumed_attrs": len(linked_attrs),
        "css_rules_applied": index.total, "css_rules_skipped": css_skipped,
        "targets_fixed": 0, "targets_asset": 0, "targets_parent": 0,
        "placeholders_checked": 0,
    }

    page_cache: List[Tuple[Path, str, List[Node], Dict[str, Node], List[DeferredRef]]] = []
    for p, _root in by_kind["html"]:
        text = p.read_text(encoding="utf-8", errors="replace")
        _guard_content(text)
        tree = Tree()
        tree.feed(text)
        nodes = tree.walk()
        by_id = {n.attrs["id"]: n for n in nodes if n.attrs.get("id")}
        page_cache.append((p, str(p), nodes, by_id, collect_deferred(str(p), nodes)))

    attr_to_sites: Dict[str, List[SwapSite]] = {}
    for s in swap_sites:
        for a in s.source_attrs:
            attr_to_sites.setdefault(a, []).append(s)

    for p, page, _nodes, by_id, refs in page_cache:
        census["deferred_refs"] += len(refs)
        for ref in refs:
            if ref.attr not in linked_attrs:
                findings.append({
                    "law": "A3", "file": page, "line": ref.line,
                    "target": ref.value,
                    "detail": (f"`{ref.attr}` is read by no script under the "
                               f"scanned roots: the chart is never swapped in"),
                })
            path = resolve_asset(ref.value, p, roots)
            if path is None:
                if not ref.value.lower().startswith("data:image/svg"):
                    census["unresolved_refs"] += 1
                    findings.append({
                        "law": "D1", "file": page, "line": ref.line,
                        "target": ref.value,
                        "detail": (f"`{ref.attr}` names an .svg resolving to no "
                                   f"file under the page dir or any scanned root"),
                    })
                    continue
                asset = parse_data_uri_svg(ref.value)
            else:
                census["resolved_refs"] += 1
                asset = asset_of(path)
            if asset is None or not asset.ok_ratio:
                findings.append({
                    "law": "D4", "file": page, "line": ref.line,
                    "target": ref.value,
                    "detail": ("deferred asset states no ratio: no 4-value "
                               "viewBox and no absolute width+height"),
                })
                continue
            sites = attr_to_sites.get(ref.attr, [])
            if sites:
                census["svg_swap_sites"] += len([s for s in sites if not s.unlinked])
            for site in sites:
                node = by_id.get(site.target_id or "")
                if node is None:
                    continue
                kind, box, source, decls = resolve_box(node, index)
                if kind == "parent":
                    census["targets_parent"] += 1
                    findings.append({
                        "law": "A2", "file": page, "line": ref.line,
                        "target": ref.value,
                        "detail": (f"target `#{site.target_id}` box is "
                                   f"{source}: parity depends on layout the "
                                   f"static model cannot resolve"),
                    })
                    continue
                if kind == "fixed":
                    census["targets_fixed"] += 1
                    drift = abs(box - asset.ratio) / asset.ratio
                    if drift > tol:
                        mode = fit_mode(asset.par, decls)
                        findings.append({
                            "law": "D2", "file": page, "line": ref.line,
                            "target": ref.value,
                            "detail": (f"target `#{site.target_id}` box ratio "
                                       f"{box:.4f} ({source}) vs asset ratio "
                                       f"{asset.ratio:.4f} ({asset.ratio_source}) — "
                                       f"{drift * 100:.1f}% off, "
                                       f"{waste_pct(box, asset.ratio):.1f}% of the "
                                       f"constrained axis wasted, {outcome(mode)}"),
                        })
                else:
                    census["targets_asset"] += 1
                    if not asset.intrinsic:
                        drift = abs(DEFAULT_OBJECT_RATIO - asset.ratio) / asset.ratio
                        if drift > tol:
                            findings.append({
                                "law": "D5", "file": page, "line": ref.line,
                                "target": ref.value,
                                "detail": (f"target `#{site.target_id}` is auto-sized "
                                           f"and the asset has no absolute width/height:"
                                           f" box falls back to the CSS default object "
                                           f"size 300x150 (ratio {DEFAULT_OBJECT_RATIO:.4f})"
                                           f" vs asset ratio {asset.ratio:.4f} "
                                           f"({asset.ratio_source}) — "
                                           f"{drift * 100:.1f}% off, "
                                           f"{waste_pct(DEFAULT_OBJECT_RATIO, asset.ratio):.1f}%"
                                           f" wasted, {outcome(fit_mode(asset.par, decls))}"),
                            })
                ph = parse_data_uri_svg(node.attrs.get("src", ""))
                if ph is not None:
                    census["placeholders_checked"] += 1
                    if ph.ok_ratio and kind != "fixed":
                        pdrift = abs(ph.ratio - asset.ratio) / asset.ratio
                        if pdrift > tol:
                            findings.append({
                                "law": "D3", "file": page, "line": ref.line,
                                "target": ref.value,
                                "detail": (f"placeholder src of `#{site.target_id}` "
                                           f"reserves ratio {ph.ratio:.4f} "
                                           f"({ph.ratio_source}); the swapped asset is "
                                           f"{asset.ratio:.4f} — {pdrift * 100:.1f}% off, "
                                           f"and the box is not fixed by CSS, so the "
                                           f"stage reflows on every chart switch"),
                            })
            if sites and all(s.unlinked for s in sites):
                census["unenumerable_swap_sites"] += 1

    for s in swap_sites:
        if s.unlinked and s.mentions_svg:
            census["unenumerable_swap_sites"] += 1
            findings.append({
                "law": "A4", "file": s.script, "line": s.line,
                "target": f"{s.target_var}.src",
                "detail": (f"source `{s.expr[:60]}` is computed, so the assets "
                           f"that can enter this box cannot be enumerated"),
            })

    svg_attr_names: set = set()
    for _p, _page, nodes, _by_id, refs in page_cache:
        svg_attr_names |= {r.attr for r in refs}
        svg_attr_names |= {r.name_attr for r in refs if r.name_attr}
    for script, literals in sorted(script_literals.items()):
        for attr, literal, line in literals:
            if attr not in svg_attr_names:
                continue
            findings.append({
                "law": "A1", "file": script, "line": line, "target": attr,
                "detail": (f"`{attr}` falls back to the literal {literal!r}: a "
                           f"generic name announced for a data chart when the "
                           f"attribute is missing"),
            })

    findings.sort(key=lambda f: (f["file"], f["line"], LAW_ORDER.index(f["law"]),
                                 f["target"]))
    for f in findings:
        f["severity"] = SEVERITY[f["law"]]
        f["code"] = LAW_CODE[f["law"]]
    errors = sum(1 for f in findings if f["severity"] == "error")
    return {
        "schema": SCHEMA, "version": VERSION, "tool": TOOL,
        "roots": [str(r) for r in roots], "tolerance": tol,
        "laws": {law: {"code": LAW_CODE[law], "severity": SEVERITY[law]}
                 for law in LAW_ORDER},
        "census": census,
        "counts": {"findings": len(findings), "errors": errors,
                   "advisories": len(findings) - errors,
                   "by_law": {law: sum(1 for f in findings if f["law"] == law)
                              for law in LAW_ORDER}},
        "findings": findings[:top] if top else findings,
        "findings_total": len(findings),
    }


def render_md(payload: Dict) -> str:
    c, k = payload["census"], payload["counts"]
    lines = [
        f"# SVG deferred-source parity ({payload['schema']})", "",
        f"roots: `{', '.join(payload['roots'])}` · tolerance "
        f"`{payload['tolerance']}` · findings {k['findings']} "
        f"({k['errors']} error / {k['advisories']} advisory)", "",
        "## Census", "", "| metric | n |", "|---|---|",
    ]
    for key in sorted(c):
        lines.append(f"| {key} | {c[key]} |")
    lines += ["", "## Findings by law", "", "| law | code | severity | n |",
              "|---|---|---|---|"]
    for law in LAW_ORDER:
        lines.append(f"| {law} | `{LAW_CODE[law]}` | {SEVERITY[law]} | "
                     f"{k['by_law'][law]} |")
    lines += ["", "## Findings", "",
              "| law | severity | file:line | target | detail |",
              "|---|---|---|---|---|"]
    for f in payload["findings"]:
        lines.append(f"| {f['law']} `{f['code']}` | {f['severity']} | "
                     f"`{Path(f['file']).name}:{f['line']}` | "
                     f"`{f['target']}` | {f['detail']} |")
    if not payload["findings"]:
        lines.append("| — | — | — | — | no findings |")
    lines.append("")
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__.splitlines()[0],
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", action="append", default=[],
                    help="directory to scan (repeatable; default: site)")
    ap.add_argument("--exclude", action="append", default=[],
                    help="glob of relative paths/filenames to skip (repeatable)")
    ap.add_argument("--tol", type=float, default=0.02,
                    help="accepted ratio drift, fraction (default 0.02)")
    ap.add_argument("--strict", action="store_true",
                    help="advisories count toward the exit code")
    ap.add_argument("--top", type=int, default=25,
                    help="findings embedded in the payload/Markdown (0 = all)")
    ap.add_argument("--json", action="store_true", help="print JSON to stdout")
    ap.add_argument("--json-out", help="write the full payload here")
    ap.add_argument("--md-out", help="write the Markdown report here")
    args = ap.parse_args(argv)

    roots = [Path(r) for r in (args.root or ["site"])]
    try:
        if not (0.0 <= args.tol < 1.0):
            raise InputLaw("--tol must be in [0, 1)")
        if args.top < 0:
            raise InputLaw("--top must be >= 0")
        for r in roots:
            _guard_path(r)
            if not r.is_dir():
                raise InputLaw(f"--root is not a directory: {r}")
        for out in (args.json_out, args.md_out):
            if not out:
                continue
            target = Path(out)
            _guard_path(target)
            if any(target.resolve().is_relative_to(r.resolve()) for r in roots):
                raise InputLaw(f"output path must sit outside the scanned root: {out}")
        payload = analyse(roots, args.exclude, args.tol, args.top)
    except InputLaw as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except BoundaryLaw as exc:
        print(f"refused: boundary law ({exc}); nothing written", file=sys.stderr)
        return 3

    if args.json_out:
        Path(args.json_out).write_text(json.dumps(payload, indent=2) + "\n",
                                       encoding="utf-8")
    if args.md_out:
        Path(args.md_out).write_text(render_md(payload), encoding="utf-8")
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        c, k = payload["census"], payload["counts"]
        print(f"pages={c['pages']} scripts={c['scripts']} "
              f"deferred_refs={c['deferred_refs']} swap_sites={c['swap_sites']} "
              f"errors={k['errors']} advisories={k['advisories']}")
        for f in payload["findings"][:12]:
            print(f"  {f['law']} {Path(f['file']).name}:{f['line']} {f['detail'][:110]}")
    if payload["counts"]["errors"]:
        return 1
    if args.strict and payload["counts"]["findings"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
