#!/usr/bin/env python3
"""svg_chart_a11y_binding_cli.py — W361 (mm2): SVG accessible-name GRAMMAR
binder: do the <title>/<desc> elements and the aria-labelledby /
aria-describedby references actually wire the graphic to its alternative?

THE GAP THIS CLI OWNS
---------------------
Six siblings grade SVG accessibility, each on a different axis, and NONE
grades the BINDING GRAMMAR between a graphic root, its <title>/<desc>
children and its aria reference attributes:

* ``check_svg_charts.py`` (W289) — bare EXISTENCE of title/desc/viewBox on
  standalone .svg files. It never resolves an id, never checks child order.
* ``svg_role_title_conformance_cli.py`` (W195) — declaration CONTRADICTIONS
  (aria-hidden + title, role=img + <use> shadow name) on inline roots.
* ``svg_name_quality_cli.py`` (W485) — whether a RESOLVED name conveys
  purpose (generic/duplicative/prefix laws). It consumes the resolution
  result; it never asks whether the resolution is legal.
* ``svg_chart_title_aspect_lint_cli.py`` (W344) — label text x declared
  GEOMETRY join. ``check_inline_svg_a11y.py`` (W175) / ``svg_aria_label_audit_cli.py``
  — per-element named/decorative rollup, empty-or-dangling only at the
  shallowest level.

Unowned, and owned here — the spec grammar itself:

  (a) ``aria-labelledby``/``aria-describedby`` id REFERENCES: does every
      token resolve in the document, and does it resolve to a <title> (for
      labelledby) or a <desc> (for describedby)? An id pointing at a
      ``<text>`` or ``<rect>`` makes the shape's glyphs the accessible NAME —
      screen readers announce axis ticks as the image label. An id pointing
      into ANOTHER svg's <title> borrows a sibling chart's name. Both pass
      every incumbent (the id EXISTS, the root is NAMED).
  (b) CHILD-ORDER: SVG 1.1/2 expose a graphic's own FIRST-CHILD <title> as
      its accessible name; a <title> that is not the first element child, or
      a SECOND <title>, leaves AT behaviour unspecified — the author wrote a
      name the UA may never read. ``<desc>`` BEFORE ``<title>`` inverts the
      name/description channels.
  (c) DEAD-NAME-ZONES: a name source that exists only inside ``<defs>`` /
      ``<symbol>`` never renders and is not exposed for the referencing
      root; a <title>/<desc> whose stripped text is EMPTY satisfies every
      existence checker and announces nothing.
  (d) CHART-DESC ADEQUACY: a data-bearing chart (>= --min-shapes primitive
      elements) whose ``<desc>`` merely repeats the title, or is shorter
      than --min-desc characters, carries no data narrative — the long
      description WCAG 1.1.1 asks charts for.

Everything is decided by DOCUMENT-LOCAL ids and subtree geometry: no
network, no clock, no browser. Byte-deterministic JSON output.

SPEC BASIS (searched live 2026-12-29, cited in SOURCES):
  - MDN "title — the SVG accessible name element": <title> must be the
    FIRST CHILD of the graphics element to be reliably announced.
  - W3C Accessible SVG Graphics (graphics-aria-1.0): aria-labelledby on a
    graphic pointing at its <title>/<desc> ids is THE recommended pattern
    (Vispero/TPGi write-up of the same); describedby binds the <desc>.
  - SVG 2 struct: getElementById scope is the whole document — dangling ids
    are authoring bugs, not UA fallbacks; <use> instancing does not move
    authorship of the root's name.

LAWS (severity per LAWS table; all graded per <svg> root, outermost roots
plus nested roots counted in census but inner-nested roots only graded for
their own children)
  G1 dangling_referent        error    an aria-labelledby/aria-describedby
       token id does not exist in the document/file.
  G2 referent_not_title       error    labelledby id resolves to a non-<title>
       SVG element (<text>, <rect>, <g>, ...): shape glyphs become the name.
  G3 referent_not_desc        error    describedby id resolves to a non-<desc>
       element (typically the <title> — channels inverted).
  G4 duplicate_title          error    >1 <title> direct child of one root.
  G5 title_not_first_child    error    a <title> child exists but is not the
       first element child (or a <desc> precedes it) — name exposure is
       unspecified.
  G6 dead_name_in_defs        error    the root's ONLY name/description
       source lives inside <defs> or <symbol> (never rendered/exposed).
  G7 empty_name_element       error    the root's title or desc has empty
       stripped text (passes existence audits, announces nothing).
  A1 dual_name_channels       advisory root carries aria-labelledby AND a
       non-empty first-child <title> — two competing authors of one name.
  A2 desc_repeats_title       advisory normalised <desc> text == <title> text.
  A3 over_referenced          advisory aria-labelledby lists > 2 ids.
  A4 chart_desc_thin          advisory data-bearing chart with no <desc>, or
       a <desc> shorter than --min-desc chars.
  A5 cross_graphic_referent   advisory referent resolves to a title/desc
       belonging to a DIFFERENT svg root on the page.
  A6 duplicate_document_ids   advisory an id token is defined twice in the
       file (getElementById returns the first; the second is unreachable).
  A7 html_referent            advisory referent resolves to an HTML element
       (works in AT, is not the SVG title/desc grammar — fragile pairing).

SCOPE EXCLUSIONS (owned elsewhere, never convicted here): accessible-name
TEXT quality (W485), role/aria-hidden contradictions and <use> shadow
names (W195), viewBox/geometry (W344), named-vs-decorative population
(W175). Unnamed roots are NOT convicted for lacking a title (that is
W175's law); they ARE graded for G6/G7 on whatever title/desc they do
declare, and data-bearing unnamed charts fire A4 (no description).

EXIT CODES
  0 clean (no findings)          1 >=1 error, or --strict-advisories + advice
  2 input law: bad path, bad knob, malformed/unreadable file, VACUOUS run
    (zero <svg> anywhere — nothing to grade, never a false green)
  3 boundary law: protected path, private-LAN literal, banned vocabulary in
    an argument or in comment-stripped file text.

USAGE
  python3 scripts/svg_chart_a11y_binding_cli.py --root site --json
  python3 scripts/svg_chart_a11y_binding_cli.py --root tools \
      --min-shapes 8 --min-desc 40 --strict-advisories
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

TOOL = "svg_chart_a11y_binding_cli"
VERSION = "1.0.0"
SCHEMA = "l3-portfolio/svg-a11y-binding/v1"
SUMMARY = "SVG <title>/<desc> + aria-reference BINDING grammar auditor"
SOURCES = (
    "developer.mozilla.org/en-US/docs/Web/SVG/Reference/Element/title",
    "w3.org/TR/graphics-aria-1.0/",
    "w3.org/TR/SVG2/struct.html",
    "kb.daisy.org/publishing/docs/html/svg.html",
)
PROTECTED = ("/home/jonathon/ZWork", "/home/jonathon/Probate", "/mnt/backup")
BANNED_SFW_TOKENS = frozenset({
    "erotic", "porn", "porno", "pornographic", "nudity", "nude", "nudes",
    "naked", "orgasm", "orgasms", "masturbation", "masturbating",
    "intercourse", "genitalia", "penis", "vulva", "vagina", "breasts",
    "nipple", "nipples", "anal", "fetish", "bondage", "lewd",
})
_WORD_RE = re.compile(r"[a-z]+")
_COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
_LAN_RE = re.compile(
    r"(?<![\d.])(?:"
    r"10(?:\.\d{1,3}){3}"
    r"|192\.168(?:\.\d{1,3}){2}"
    r"|172\.(?:1[6-9]|2\d|3[01])(?:\.\d{1,3}){2}"
    r")(?!\.?\d)")

LAWS: Dict[str, Tuple[str, str]] = {
    "G1": ("dangling_referent", "error"),
    "G2": ("referent_not_title", "error"),
    "G3": ("referent_not_desc", "error"),
    "G4": ("duplicate_title", "error"),
    "G5": ("title_not_first_child", "error"),
    "G6": ("dead_name_in_defs", "error"),
    "G7": ("empty_name_element", "error"),
    "A1": ("dual_name_channels", "advisory"),
    "A2": ("desc_repeats_title", "advisory"),
    "A3": ("over_referenced", "advisory"),
    "A4": ("chart_desc_thin", "advisory"),
    "A5": ("cross_graphic_referent", "advisory"),
    "A6": ("duplicate_document_ids", "advisory"),
    "A7": ("html_referent", "advisory"),
}

SVG_NS_TAGS = frozenset({
    "svg", "g", "use", "symbol", "defs", "title", "desc", "text", "tspan",
    "rect", "circle", "ellipse", "line", "polyline", "polygon", "path",
    "image", "clippath", "mask", "marker", "pattern", "filter", "lineargradient",
    "radialgradient", "stop", "foreignobject", "switch", "a", "style", "metadata",
    "textpath", "tref", "view", "animate", "animatetransform", "animatemotion",
    "set", "fedropshadow", "feflood", "fecomposite", "feblend", "fegaussianblur",
    "fecolormatrix", "feoffset", "femerge", "femergenode", "fein1", "fein2",
    "fesourcegraphic", "fegraphic", "feturbulence", "fedisplacementmap",
})
HTML_TAGS = frozenset({
    "html", "head", "body", "div", "span", "p", "a", "ul", "ol", "li", "td",
    "tr", "th", "table", "thead", "tbody", "section", "article", "header",
    "footer", "nav", "main", "aside", "figure", "figcaption", "h1", "h2",
    "h3", "h4", "h5", "h6", "strong", "em", "code", "pre", "blockquote",
    "button", "label", "input", "select", "option", "textarea", "form",
    "img", "source", "video", "audio", "br", "hr", "meta", "link", "title",
    "script", "style", "noscript", "small", "b", "i", "u", "s", "sub", "sup",
    "mark", "time", "abbr", "cite", "dfn", "kbd", "samp", "var", "wbr",
})
SHAPE_TAGS = frozenset({"rect", "path", "circle", "ellipse", "line",
                        "polyline", "polygon", "text", "image"})
DEAD_ZONES = frozenset({"defs", "symbol"})
NAME_TAGS = frozenset({"title", "desc"})
VOID_TAGS = frozenset({"br", "hr", "img", "input", "meta", "link", "source",
                       "area", "base", "col", "embed", "param", "track", "wbr",
                       "stop", "fecolormatrix", "feflood", "fein1", "fein2",
                       "fegaussianblur", "feoffset", "femerge", "femergenode",
                       "feblend", "fecomposite", "fedropshadow", "fein",
                       "feturbulence", "displacementmap"})

_ATTR_RE = re.compile(
    r"""([^\s=/>]+)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'=<>`]+))""")
_TAG_RE = re.compile(
    r"<(/?)([A-Za-z][^\s/>]*)\s*((?:[^>\"']|\"[^\"]*\"|'[^']*')*?)(/?)>", re.S)


class InputLaw(Exception):
    pass


class BoundaryLaw(Exception):
    pass


class Node:
    """One element in the tolerant document tree."""

    __slots__ = ("tag", "attrs", "kids", "parent", "line", "text")

    def __init__(self, tag: str, attrs: Dict[str, str], parent: Optional["Node"],
                 line: int) -> None:
        self.tag = tag
        self.attrs = attrs
        self.kids: List["Node"] = []
        self.parent = parent
        self.line = line
        self.text = ""

    def attr(self, *names: str) -> str:
        for n in names:
            if n in self.attrs:
                return self.attrs[n]
            low = self.attrs.get(n.lower())
            if low is not None:
                return low
        return ""

    def element_kids(self) -> List["Node"]:
        return [k for k in self.kids if k.tag]


def _parse_attrs(raw: str) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for m in _ATTR_RE.finditer(raw):
        key = m.group(1).strip()
        val = m.group(2)
        if val is None:
            val = m.group(3) if m.group(3) is not None else (m.group(4) or "")
        if key and key not in out:
            out[key] = val
    return out


def parse_document(src: str) -> Tuple[List[Node], Dict[str, List[Node]]]:
    """Tolerant HTML/SVG parser: returns top-level element nodes and an
    id -> [nodes] map (more than one node = duplicate document id)."""
    root_kids: List[Node] = []
    stack: List[Node] = []
    id_map: Dict[str, List[Node]] = {}
    i = 0
    line = 1
    n = len(src)
    while i < n:
        lt = src.find("<", i)
        if lt < 0:
            if stack:
                stack[-1].text += src[i:]
            break
        if lt > i and stack:
            stack[-1].text += src[i:lt]
        line += src.count("\n", i, lt)
        if src.startswith("<!--", lt):
            end = src.find("-->", lt + 4)
            end = n if end < 0 else end + 3
            line += src.count("\n", lt, end)
            i = end
            continue
        if src.startswith("<![CDATA[", lt) or src.startswith("<?", lt) \
                or src.startswith("<!", lt):
            end = src.find(">", lt)
            end = n if end < 0 else end + 1
            i = end
            continue
        m = _TAG_RE.match(src, lt)
        if not m:
            i = lt + 1
            continue
        closing, raw_tag, raw_attrs, selfclose = (
            m.group(1), m.group(2), m.group(3), m.group(4))
        tag = raw_tag.lower()
        start_line = line
        line += src.count("\n", lt, m.end())
        i = m.end()
        if closing:
            for depth in range(len(stack) - 1, -1, -1):
                if stack[depth].tag == tag:
                    del stack[depth:]
                    break
            continue
        if tag in VOID_TAGS and not selfclose:
            node = Node(tag, _parse_attrs(raw_attrs), stack[-1] if stack else None,
                        start_line)
            (stack[-1].kids if stack else root_kids).append(node)
            _index(node, id_map)
            continue
        node = Node(tag, _parse_attrs(raw_attrs), stack[-1] if stack else None,
                    start_line)
        (stack[-1].kids if stack else root_kids).append(node)
        _index(node, id_map)
        if not selfclose:
            stack.append(node)
    return root_kids, id_map


def _index(node: Node, id_map: Dict[str, List[Node]]) -> None:
    nid = node.attr("id")
    if nid:
        id_map.setdefault(nid.strip(), []).append(node)


def walk(nodes: List[Node]):
    for nd in nodes:
        yield nd
        yield from walk(nd.element_kids())


def subtree_nodes(root: Node) -> List[Node]:
    return list(walk(root.element_kids()))


def node_text(nd: Node) -> str:
    parts = [nd.text]
    for k in nd.element_kids():
        parts.append(node_text(k))
    return "".join(parts)


def norm_space(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()



def find_svg_roots(nodes: List[Node]) -> List[Node]:
    """All <svg> roots (outermost AND nested; nested flagged by parent)."""
    out: List[Node] = []
    for nd in walk(nodes):
        if nd.tag == "svg":
            out.append(nd)
    return out


def nearest_svg(nd: Optional[Node]) -> Optional[Node]:
    p = nd
    while p is not None:
        if p.tag == "svg":
            return p
        p = p.parent
    return None


def in_dead_zone(nd: Node, limit: Node) -> bool:
    p = nd.parent
    while p is not None and p is not limit:
        if p.tag in DEAD_ZONES:
            return True
        p = p.parent
    return False


def direct_name_children(root: Node, tag: str) -> List[Node]:
    return [k for k in root.element_kids() if k.tag == tag]


def ref_tokens(val: str) -> List[str]:
    return [t for t in re.split(r"[\s,]+", val.strip()) if t]


def audit_svg_root(root: Node, doc_nodes: List[Node],
                   id_map: Dict[str, List[Node]], where: str,
                   min_shapes: int, min_desc: int) -> Tuple[List[dict], dict]:
    findings: List[dict] = []
    sub = {"titles": 0, "descs": 0, "refs": 0, "refs_dangling": 0,
           "refs_html": 0, "chart": 0}

    def add(law: str, detail: dict, line: Optional[int] = None) -> None:
        name, sev = LAWS[law]
        findings.append({"law": law, "law_name": name, "severity": sev,
                         "where": f"{where}:{line if line else root.line}",
                         "detail": detail})

    kids = root.element_kids()
    titles = direct_name_children(root, "title")
    descs = direct_name_children(root, "desc")
    sub["titles"] = len(titles)
    sub["descs"] = len(descs)
    all_sub = subtree_nodes(root)
    sub_titles = [k for k in all_sub if k.tag == "title"]
    sub_descs = [k for k in all_sub if k.tag == "desc"]
    shape_count = sum(1 for k in all_sub if k.tag in SHAPE_TAGS)
    if shape_count >= min_shapes:
        sub["chart"] = 1

    # --- G4 duplicate title children -------------------------------------
    if len(titles) > 1:
        add("G4", {"count": len(titles), "lines": [t.line for t in titles]},
            titles[1].line)

    # --- G5 order: first element child title; desc before title ----------
    first_el = kids[0] if kids else None
    if titles and first_el is not None:
        first_title_pos = kids.index(titles[0])
        desc_first = next((i for i, k in enumerate(kids) if k.tag == "desc"), None)
        if desc_first is not None and desc_first < first_title_pos:
            add("G5", {"reason": "desc_precedes_title",
                       "desc_line": kids[desc_first].line,
                       "title_line": titles[0].line}, kids[desc_first].line)
        elif first_title_pos > 0:
            add("G5", {"reason": "not_first_element_child",
                       "preceding": kids[0].tag,
                       "preceding_line": kids[0].line}, titles[0].line)

    # --- G7 empty name elements (direct children only) --------------------
    for t in titles:
        if not norm_space(node_text(t)):
            add("G7", {"kind": "title", "element_line": t.line}, t.line)
    for d in descs:
        if not norm_space(node_text(d)):
            add("G7", {"kind": "desc", "element_line": d.line}, d.line)

    # --- G6 only name source inside defs/symbol ---------------------------
    has_direct_name = bool(titles or descs) or bool(
        root.attr("aria-labelledby", "aria-label", "aria-describedby"))
    if not has_direct_name:
        pool = sub_titles + sub_descs
        dead = [p for p in pool if p.parent is not root
                and (p.tag in DEAD_ZONES or in_dead_zone(p, root))]
        if pool and len(dead) == len(pool):
            add("G6", {"elements": sorted({f"{p.tag}@{p.line}" for p in pool}),
                       "zone": sorted({p.parent.tag if p.parent else "?"
                                       for p in dead})})

    # --- G1/G2/G3/A3/A5/A7 reference grammar ------------------------------
    labelled = root.attr("aria-labelledby")
    described = root.attr("aria-describedby")
    for attr_name, tokens, want in (("aria-labelledby", ref_tokens(labelled),
                                     "title"),
                                    ("aria-describedby", ref_tokens(described),
                                     "desc")):
        if not tokens:
            continue
        if attr_name == "aria-labelledby" and len(tokens) > 2:
            add("A3", {"attr": attr_name, "ids": tokens})
        for tok in tokens:
            sub["refs"] += 1
            hits = id_map.get(tok, [])
            if not hits:
                sub["refs_dangling"] += 1
                add("G1", {"attr": attr_name, "id": tok})
                continue
            tgt = hits[0]
            tgt_root = nearest_svg(tgt)
            if tgt.tag in HTML_TAGS and tgt.tag not in SVG_NS_TAGS:
                sub["refs_html"] += 1
                add("A7", {"attr": attr_name, "id": tok,
                           "resolves_to": tgt.tag, "line": tgt.line})
                continue
            if tgt.tag != want:
                law = "G2" if attr_name == "aria-labelledby" else "G3"
                add(law, {"attr": attr_name, "id": tok, "resolves_to": tgt.tag,
                          "expected": want, "referent_line": tgt.line},
                    tgt.line)
                continue
            if tgt_root is not None and tgt_root is not root:
                add("A5", {"attr": attr_name, "id": tok,
                           "owner_line": tgt_root.line})

    # --- A1 dual channels: aria-labelledby + a DIFFERENT non-empty own ----
    # title (labelling the root's own first-child title is the canonical
    # graphics-aria recommended pattern and is never convicted).
    if labelled and titles and norm_space(node_text(titles[0])):
        own_ids = {t.attr("id").strip() for t in titles if t.attr("id")}
        toks = set(ref_tokens(labelled))
        if not toks & own_ids:
            add("A1", {"aria_labelledby": labelled,
                       "title_text_preview":
                           norm_space(node_text(titles[0]))[:60]})

    # --- A2 desc repeats title --------------------------------------------
    if titles and descs:
        t_norm = norm_space(node_text(titles[0])).casefold()
        for d in descs:
            if norm_space(node_text(d)).casefold() == t_norm and t_norm:
                add("A2", {"line": d.line, "text_preview": t_norm[:60]}, d.line)
                break

    # --- A4 chart description adequacy -------------------------------------
    if sub["chart"]:
        live_descs = [d for d in sub_descs if not in_dead_zone(d, root)
                      and norm_space(node_text(d))]
        if not live_descs:
            add("A4", {"reason": "no_description", "shapes": shape_count,
                       "min_desc": min_desc})
        else:
            longest = max(len(norm_space(node_text(d))) for d in live_descs)
            if longest < min_desc:
                add("A4", {"reason": "below_min_desc", "chars": longest,
                           "min_desc": min_desc, "shapes": shape_count})
    return findings, sub


def scan_file(path: Path, min_shapes: int, min_desc: int) -> Tuple[List[dict], dict]:
    try:
        raw = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        raise InputLaw(f"cannot read {path}: {exc}")
    if raw.lstrip().startswith("<?xml") or path.suffix.lower() == ".svg":
        # strip xml declaration noise handled by parser; comments remain for
        # boundary law below
        pass
    visible = _COMMENT_RE.sub(" ", raw)
    for w in _WORD_RE.findall(visible.lower()):
        if w in BANNED_SFW_TOKENS:
            raise BoundaryLaw(f"banned vocabulary in {path}")
    try:
        nodes, id_map = parse_document(raw)
    except Exception as exc:  # malformed beyond tolerance
        raise InputLaw(f"cannot parse {path}: {exc}")
    roots = find_svg_roots(nodes)
    rel = path.as_posix()
    findings: List[dict] = []
    cen = {"svg_roots": len(roots), "nested_roots": 0, "titles": 0, "descs": 0,
           "refs": 0, "refs_dangling": 0, "refs_html": 0, "chart_candidates": 0,
           "dup_ids": 0}
    dup_ids = sorted(k for k, v in id_map.items() if len(v) > 1)
    cen["dup_ids"] = len(dup_ids)
    named_by_attr = named_by_title = unnamed = 0
    for root in roots:
        if nearest_svg(root.parent) is not None:
            cen["nested_roots"] += 1
        fs, sub = audit_svg_root(root, nodes, id_map, rel, min_shapes, min_desc)
        findings.extend(fs)
        for k in ("titles", "descs", "refs", "refs_dangling", "refs_html"):
            cen[k] += sub[k]
        cen["chart_candidates"] += sub["chart"]
        has_attr = bool(root.attr("aria-labelledby", "aria-label"))
        has_title = bool(direct_name_children(root, "title"))
        if has_attr:
            named_by_attr += 1
        elif has_title:
            named_by_title += 1
        else:
            unnamed += 1
    for tok in dup_ids:
        first = id_map[tok][0]
        findings.append({"law": "A6", "law_name": LAWS["A6"][0],
                         "severity": LAWS["A6"][1],
                         "where": f"{rel}:{first.line}",
                         "detail": {"id": tok, "count": len(id_map[tok]),
                                    "lines": [nd.line for nd in id_map[tok]]}})
    cen["named_by_aria"] = named_by_attr
    cen["named_by_title"] = named_by_title
    cen["unnamed"] = unnamed
    return findings, cen


def candidate_files(roots: List[str], excludes: List[str]) -> List[Path]:
    out: List[Path] = []
    for r in roots:
        p = Path(r)
        if not p.exists():
            raise InputLaw(f"no such file or directory: {r}")
        if p.is_file():
            if p.suffix.lower() in (".html", ".htm", ".svg"):
                out.append(p)
            continue
        for f in sorted(p.rglob("*")):
            if not f.is_file() or f.suffix.lower() not in (".html", ".htm",
                                                           ".svg"):
                continue
            rel = f.as_posix()
            if any(f.match(e) or e in rel for e in excludes):
                continue
            out.append(f)
    seen, uniq = set(), []
    for f in out:
        key = f.resolve().as_posix() if f.exists() else f.as_posix()
        if key not in seen:
            seen.add(key)
            uniq.append(f)
    return uniq


def totals(findings: List[dict]) -> dict:
    return {"errors": sum(1 for f in findings if f["severity"] == "error"),
            "advisories": sum(1 for f in findings if f["severity"] == "advisory")}


def render_markdown(doc: dict, top: int) -> str:
    lines = [f"# {doc['tool']} {doc['version']} — SVG a11y binding audit", ""]
    c = doc["census"]
    lines.append(f"- files: **{c['files']}** · svg roots: **{c['svg_roots']}** "
                 f"(nested {c['nested_roots']}) · chart candidates: "
                 f"**{c['chart_candidates']}**")
    lines.append(f"- named via aria-*: {c['named_by_aria']} · via first-child "
                 f"<title>: {c['named_by_title']} · unnamed: {c['unnamed']}")
    lines.append(f"- title/desc elements: {c['titles']}/{c['descs']} · "
                 f"aria refs: {c['refs']} (dangling {c['refs_dangling']}, "
                 f"html {c['refs_html']}) · duplicate ids: {c['dup_ids']}")
    t = doc["totals"]
    lines.append(f"- totals: **{t['errors']} errors / {t['advisories']} "
                 "advisories**")
    lines.append("")
    counts: Dict[str, int] = {}
    for f in doc["findings"]:
        counts[f["law"]] = counts.get(f["law"], 0) + 1
    if counts:
        lines.append("|law|name|severity|count|")
        lines.append("|---|---|---|---|")
        for law in sorted(counts):
            name, sev = LAWS[law]
            lines.append(f"|{law}|{name}|{sev}|{counts[law]}|")
        lines.append("")
    rows = doc["findings"] if top < 0 else doc["findings"][:top]
    for f in rows:
        lines.append(f"- **{f['law']}** {f['severity']} `{f['where']}` — "
                     f"{f['law_name']}: "
                     f"{json.dumps(f['detail'], sort_keys=True)[:160]}")
    if t.get("truncated"):
        lines.append(f"- … truncated ({t['shown']['errors']}/"
                     f"{t['shown']['advisories']} shown of "
                     f"{t['errors']}/{t['advisories']})")
    lines.append("")
    lines.append("Sources: " + " · ".join(doc["sources"]))
    return "\n".join(lines) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(prog=TOOL, description=SUMMARY)
    ap.add_argument("--root", action="append", default=None)
    ap.add_argument("--exclude", action="append", default=[])
    ap.add_argument("--min-shapes", type=int, default=8)
    ap.add_argument("--min-desc", type=int, default=40)
    ap.add_argument("--max-findings", type=int, default=-1)
    ap.add_argument("--top", type=int, default=40)
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--md-out", default=None)
    args = ap.parse_args(argv)
    roots = args.root if args.root else ["site"]

    for arg in list(roots) + list(args.exclude):
        for bad in PROTECTED:
            if bad in arg:
                return die("refusing a protected path argument", 3)
        if _LAN_RE.search(arg):
            return die("refusing an argument carrying a private LAN "
                       "literal", 3)
        for w in _WORD_RE.findall(arg.lower()):
            if w in BANNED_SFW_TOKENS:
                return die("refusing an argument carrying banned "
                           "vocabulary", 3)
    if args.min_shapes < 1:
        return die(f"--min-shapes must be >= 1, got {args.min_shapes}")
    if args.min_desc < 1:
        return die(f"--min-desc must be >= 1, got {args.min_desc}")
    if args.max_findings == 0 or args.max_findings < -1:
        return die("--max-findings must be -1 (all) or >= 1")
    if args.top < -1:
        return die("--top must be -1 (all) or >= 0")

    try:
        files = candidate_files(roots, args.exclude)
    except InputLaw as exc:
        return die(str(exc))
    except BoundaryLaw as exc:
        return die(str(exc), 3)

    findings: List[dict] = []
    cen = {"files": len(files), "svg_roots": 0, "nested_roots": 0,
           "titles": 0, "descs": 0, "refs": 0, "refs_dangling": 0,
           "refs_html": 0, "chart_candidates": 0, "dup_ids": 0,
           "named_by_aria": 0, "named_by_title": 0, "unnamed": 0}
    graded_files: List[str] = []
    try:
        for path in files:
            fs, sub = scan_file(path, args.min_shapes, args.min_desc)
            if sub["svg_roots"] == 0 and not fs:
                continue
            graded_files.append(path.as_posix())
            findings.extend(fs)
            for k in cen:
                if k != "files":
                    cen[k] += sub[k]
    except InputLaw as exc:
        return die(str(exc))
    except BoundaryLaw as exc:
        return die(str(exc), 3)
    if cen["svg_roots"] == 0:
        return die(f"vacuous run: zero <svg> roots under "
                   f"{', '.join(map(str, roots))} — nothing to grade; not "
                   "reporting green")
    findings.sort(key=lambda f: (f["where"].rsplit(":", 1)[0],
                                 int(f["where"].rsplit(":", 1)[1]), f["law"]))
    t = totals(findings)
    limited = findings
    if 0 < args.max_findings < len(findings):
        limited = findings[:args.max_findings]
        all_t = totals(findings)
        t = {"errors": all_t["errors"], "advisories": all_t["advisories"],
             "shown": totals(limited), "truncated": True}
    doc = {"schema": SCHEMA, "tool": TOOL, "version": VERSION,
           "inputs": sorted(graded_files),
           "knobs": {"min_shapes": args.min_shapes, "min_desc": args.min_desc,
                     "max_findings": args.max_findings,
                     "strict_advisories": args.strict_advisories,
                     "top": args.top},
           "census": cen, "totals": t, "findings": limited,
           "sources": list(SOURCES)}
    rc = 0
    if t["errors"] or (args.strict_advisories and t["advisories"]):
        rc = 1
    blob = json.dumps(doc, sort_keys=True, separators=(",", ":"))
    if args.json_out:
        Path(args.json_out).write_text(blob + "\n", encoding="utf-8")
    if args.md_out:
        Path(args.md_out).write_text(render_markdown(doc, args.top),
                                     encoding="utf-8")
    if args.json:
        print(blob)
    elif not (args.json_out or args.md_out):
        sys.stdout.write(render_markdown(doc, args.top))
    return rc


def die(msg: str, rc: int = 2) -> int:
    print(f"{TOOL}: {msg}", file=sys.stderr)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
