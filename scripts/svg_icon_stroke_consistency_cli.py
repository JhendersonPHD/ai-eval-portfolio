#!/usr/bin/env python3
"""svg_icon_stroke_consistency_cli.py — W350 inline-SVG ICON STROKE-WIDTH and
SIZE-consistency gate. Read-only, pure stdlib, offline, byte-deterministic.

WHY THIS AXIS IS UNOWNED (collision disclosed, not implied)
-----------------------------------------------------------
Six SVG auditors ship in this repo; none grades the STROKE — only the box,
the bytes, the geometry count or the a11y label:

  * ``check_svg_viewbox_budget.py`` (W103), ``portfolio_svg_viewbox_audit_cli.py``
    (W128), ``check_svg_viewbox_aspect_cli.py`` (W213),
    ``svg_viewport_box_consistency_cli.py`` (W339), ``port_svg_viewbox_clip_cli.py``
    — the viewBox BOX: presence, ratio, resolved CSS box, clipping.
  * ``svg_path_complexity_cli.py`` (W319), ``svg_node_precision_budget_cli.py``
    (W333) — path COMMAND counts, node counts, decimal precision. W333 parses
    ``stroke-width`` only as an attribute NAME in a census; it never compares
    values or scales them into a shared grid.
  * ``check_inline_svg_a11y.py``, ``svg_aria_label_audit_cli.py``,
    ``svg_role_title_conformance_cli.py``, ``check_svg_title_a11y.py`` — labels.
  * ``check_icon_manifest_parity.py`` (W106) — favicon/MANIFEST icon FILES,
    not inline icon strokes.

The unowned surface, exactly: an icon set is visually coherent only when every
icon draws its strokes at ONE width on ONE grid. Feather/Lucide publish the
convention — a 24x24 grid, ``stroke-width="2"``, round caps/joins, stroke
scaled when the viewBox changes (live-verified 2026-12-28 via
github.com/lucide-icons/lucide CONTRIBUTING -> ICON_GUIDELINES, lucide.dev
vanilla package guide: width/height + stroke-width as the two styling axes).
One 1.5 among twelve 2s reads as a hairline at 16 px rendering; a 48x48 icon
carrying literal ``stroke-width="2"`` draws a HALF-weight line next to its
24x24 siblings because the stroke lives in user units. No existing tool
catches either failure.

LAWS (schema ``l3-portfolio/svg-icon-stroke-consistency/v1``)
-------------------------------------------------------------
  S1 ``mixed_stroke_rungs``        ERROR — one icon (one ``<svg>``) resolves to
      >1 distinct STROKE-RUNG: a stroke element's *effective* stroke-width
      scaled into the canonical grid (rung = width * grid / viewBox-width, or
      the raw width under ``vector-effect="non-scaling-stroke"``). Intra-icon
      mixing is the classic paste-from-two-sets bug.
  S2 ``off_rung_width``            ADVISORY — a declared stroke-width that is
      not a multiple of the rung quantum (default 0.5; 0 excluded — it means
      "no stroke"). 1.7 / 0.9 sit between the weights the set uses and
      anti-alias to mush at icon sizes.
  S3 ``unscaled_grid_mismatch``    ERROR — an icon whose viewBox width is NOT
      the reference grid carries a rung different from its group's modal rung:
      a foreign-grid icon pasted without rescaling its stroke. Same-grid icons
      are exempt (S1 already covers their mixing). ``vector-effect=
      non-scaling-stroke`` elements are exempt by construction (rung = raw).
  S4 ``strokeless_linecap``        ADVISORY — ``stroke-linecap``/``stroke-linejoin``
      declared on an element that never gets a stroke (no effective width in
      effect, or width 0): dead rendering hint, pure diff noise.

Group axis: icons group by their own ``class`` token-set within a file
(``--group-by class``), by tag of their first stroke child, or per file —
the modal rung for S3 is computed per group.

Resolution model (SVG 2 / CSS cascade, MDN "Presentation attributes"): a
presentation attribute is parsed as the FIRST rule of the author sheet with
specificity 0, so ANY author CSS rule beats it. The static order used here:
inline ``style=`` > highest-specificity matching CSS rule > presentation
attribute > inherited effective value from the nearest ancestor that
resolves one. ``stroke-width`` IS inherited; ``vector-effect`` is NOT (per
spec). CSS rules match a simple class/id/tag chain (combinators tolerated,
pseudo parts dropped — the match degrades to subset, under-convicting only).

EXIT CODES
----------
  0 clean (advisory-only) | 1 any S1/S3 error (any finding under --strict)
  2 input law: no --root, root not a directory, no HTML in scope (vacuous is
    never green), css file missing, bad knob (grid/quantum <= 0, top < 1)
  3 boundary: protected tree refused (path NEVER echoed), raw RFC1918 in an
    argument, banned explicit token in scanned content — checked BEFORE any
    read or output write.

USAGE
-----
  python3 scripts/svg_icon_stroke_consistency_cli.py --root site \
      --json-out /tmp/w350.json --md-out reports/W350-ICON-STROKE.md
  knobs: --group-by class|tag|file  --grid 24  --quantum 0.5  --max-vb 128
         --css <file.css>...  --strict  --top N  --json
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

VERSION = "1.0.0"
SCHEMA = "l3-portfolio/svg-icon-stroke-consistency/v1"
TOOL = "svg_icon_stroke_consistency_cli.py"
LAW_ORDER = ("S1", "S2", "S3", "S4")
LAW_CODE = {"S1": "mixed_stroke_rungs", "S2": "off_rung_width",
            "S3": "unscaled_grid_mismatch", "S4": "strokeless_linecap"}
SEVERITY = {"S1": "error", "S2": "advisory", "S3": "error", "S4": "advisory"}

PROTECTED_PREFIXES = (Path("/home/jonathon/ZWork"),
                      Path("/home/jonathon/Probate"),
                      Path("/mnt/backup"))
BANNED_SFW_TOKENS = frozenset({
    "erotic", "porn", "porno", "pornographic", "nudity", "nude", "nudes",
    "naked", "orgasm", "orgasms", "masturbation", "masturbating",
    "intercourse", "genitalia", "penis", "vulva", "vagina", "breasts",
    "nipple", "nipples", "anal", "fetish", "bondage", "succubus", "lewd",
})
_WORD_RE = re.compile(r"[a-z]+")
_LAN_RE = re.compile(
    r"(?<![\d.])(?:"
    r"10(?:\.\d{1,3}){3}"
    r"|192\.168(?:\.\d{1,3}){2}"
    r"|172\.(?:1[6-9]|2\d|3[01])(?:\.\d{1,3}){2}"
    r")(?![\d.])")

STROKE_PROPS = frozenset({"stroke-width", "stroke-linecap", "stroke-linejoin"})


class InputLaw(Exception):
    """rc 2 — invocation or input problem."""


class BoundaryLaw(Exception):
    """rc 3 — protected tree / LAN literal / banned vocabulary."""


def check_boundary_arg(raw: str) -> None:
    for pre in PROTECTED_PREFIXES:
        if str(raw).startswith(str(pre)):
            raise BoundaryLaw("protected tree refused")
    if _LAN_RE.search(raw):
        raise BoundaryLaw("raw LAN address in argument")


def scan_banned_text(text: str) -> None:
    for w in _WORD_RE.findall(text.lower()):
        if w in BANNED_SFW_TOKENS:
            raise BoundaryLaw("banned vocabulary in scanned content")


# ------------------------------------------------------------------ CSS pool

_DECL_RE = re.compile(r"([A-Za-z-]+)\s*:\s*([^;}]+)")
_RULE_RE = re.compile(r"([^{}]+)\{([^{}]*)\}")


def css_stroke_rules(css_text: str) -> List[Tuple[List[Tuple[str, str]], int,
                                                   Dict[str, str]]]:
    """Flatten CSS to (selector-parts, specificity, stroke props).

    Comments stripped; ``@media`` wrappers unwrapped (inner rules kept, the
    media condition is not evaluated — a stroke rule inside a media query
    still tells us the set's intended width); other at-rules dropped.
    Specificity = count of class/attr/pseudo parts (element parts = 0), the
    tie-breaker used when two rules set the same stroke property.
    """
    css_text = re.sub(r"/\*.*?\*/", " ", css_text, flags=re.S)
    css_text = re.sub(r"@media[^{}]*\{", "{", css_text)
    out = []
    for m in _RULE_RE.finditer(css_text):
        group, body = m.group(1).strip(), m.group(2)
        if group.startswith("@"):
            continue
        props: Dict[str, str] = {}
        for dm in _DECL_RE.finditer(body):
            key = dm.group(1).strip().lower()
            if key in STROKE_PROPS:
                props[key] = dm.group(2).strip()
        if not props:
            continue
        for sel in group.split(","):
            sel = sel.strip()
            if not sel or sel == "*":
                continue
            parts: List[Tuple[str, str]] = []
            spec = 0
            for tok in re.split(r"[\s>+~]+", sel):
                if not tok:
                    continue
                if tok.startswith("."):
                    parts.append(("class", tok[1:].split("[")[0].split(":")[0]))
                    spec += 1
                elif tok.startswith("#"):
                    parts.append(("id", tok[1:]))
                    spec += 100
                elif tok.startswith(":"):
                    continue                      # pseudo: chain-tolerant skip
                elif "[" in tok:
                    cm = re.match(r"([A-Za-z-]*)\[class.*?=?[\"']?([\w-]+)", tok)
                    if cm:
                        parts.append(("class", cm.group(2)))
                        spec += 1
                else:
                    parts.append(("tag", tok.lower()))
            if parts:
                out.append((parts, spec, props))
    return out


def rule_matches(parts: List[Tuple[str, str]],
                 chain: List[Tuple[str, set, Optional[str]]]) -> bool:
    """Every class/id/tag part must appear somewhere in the ancestor chain,
    in order (last selector part nearest the element). Pseudo parts were
    dropped at parse time, so a pseudo-anchored rule degrades to its
    remaining parts — it can under-convict, never over-convict on id/tag."""
    ci = len(chain) - 1
    for kind, val in reversed(parts):
        found = False
        while ci >= 0:
            tag, classes, elem_id = chain[ci]
            ci -= 1
            if (kind == "tag" and tag == val) or \
               (kind == "class" and val in classes) or \
               (kind == "id" and val == elem_id):
                found = True
                break
        if not found:
            return False
    return True


# ------------------------------------------------------------------ SVG tree

class SvgNode:
    __slots__ = ("tag", "attrs", "classes", "id", "children", "line")

    def __init__(self, tag: str, attrs: Dict[str, str], line: int):
        self.tag = tag
        self.attrs = attrs
        self.classes = set((attrs.get("class") or "").split())
        self.id = attrs.get("id") or None
        self.children: List[SvgNode] = []
        self.line = line


# html void + svg leaf elements: never push onto the stack
VOID = frozenset({"area", "base", "br", "col", "embed", "hr", "img", "input",
                  "link", "meta", "param", "source", "track", "wbr",
                  "path", "circle", "ellipse", "line", "polyline", "polygon",
                  "rect", "use", "stop", "feturbulence", "feblend",
                  "fecolormatrix", "fecomposite", "feconvolvematrix",
                  "fedisplacementmap", "fedropshadow", "feflood", "fefunca",
                  "fefuncg", "fefuncr", "fegaussianblur", "feimage",
                  "femerge", "femergenode", "fefuncb", "fespecularlighting",
                  "fetile", "feoffset", "fefuncgaussian", "image", "animate",
                  "animatetransform", "animatemotion"})


class DocGrab(HTMLParser):
    """Collect every inline ``<svg>`` subtree (real nesting, so inheritance
    and non-scaling vector-effect resolve correctly) plus every ``<style>``
    text block of one HTML file."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.svgs: List[SvgNode] = []
        self.styles: List[str] = []
        self._stack: List[SvgNode] = []       # empty outside svg
        self._style_depth = 0

    def handle_starttag(self, tag: str, attrs) -> None:
        t = tag.lower()
        ad = {k.lower(): (v or "") for k, v in attrs}
        if self._stack:
            node = SvgNode(t, ad, self.getpos()[0])
            self._stack[-1].children.append(node)
            if t not in VOID:
                self._stack.append(node)
            return
        if t == "svg":
            node = SvgNode("svg", ad, self.getpos()[0])
            self.svgs.append(node)
            self._stack.append(node)
        elif t == "style":
            self._style_depth += 1

    def handle_startendtag(self, tag, attrs) -> None:
        t = tag.lower()
        ad = {k.lower(): (v or "") for k, v in attrs}
        if self._stack:
            self._stack[-1].children.append(SvgNode(t, ad, self.getpos()[0]))
            return
        if t == "svg":                       # self-closed <svg/>: empty icon
            self.svgs.append(SvgNode("svg", ad, self.getpos()[0]))

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if self._stack:
            for i in range(len(self._stack) - 1, 0, -1):
                if self._stack[i].tag == t:
                    del self._stack[i:]
                    return
            if self._stack[0].tag == t:       # closing the root <svg>
                self._stack = []
            return
        if t == "style" and self._style_depth:
            self._style_depth -= 1

    def handle_data(self, data: str) -> None:
        if self._style_depth and not self._stack:
            self.styles.append(data)


def inline_stroke_props(node: SvgNode) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for m in _DECL_RE.finditer(node.attrs.get("style") or ""):
        k = m.group(1).strip().lower()
        if k in STROKE_PROPS:
            out[k] = m.group(2).strip()
    return out


def _as_float(raw: Optional[str]) -> Optional[float]:
    if raw is None:
        return None
    try:
        return float(raw.strip())
    except ValueError:
        return None            # keywords (thin/bold/xx-small), %/px units:
                               # not comparable rungs — treated as unresolved


class CssPool:
    def __init__(self, rules) -> None:
        self.rules = rules

    def lookup(self, prop: str, chain) -> Optional[str]:
        """Highest-specificity matching declaration's value; ties resolved by
        source order (rules are pooled in file order, so >= keeps the later
        one, which is what the cascade does)."""
        best_spec = -1
        best: Optional[str] = None
        for parts, spec, props in self.rules:
            v = props.get(prop)
            if v is not None and spec >= best_spec and rule_matches(parts, chain):
                best_spec, best = spec, v
        return best

def viewbox_width(root: SvgNode) -> Optional[float]:
    vb = (root.attrs.get("viewbox") or "").replace(",", " ").split()
    if len(vb) == 4:
        w = _as_float(vb[2])
        if w is not None and w > 0:
            return w
    return None


def audit_icon(root: SvgNode, pool: CssPool, grid: float,
               quantum: float) -> Dict[str, Any]:
    """One pass over one <svg>: resolve effective stroke-width per element
    (inline style > CSS rule > presentation attr > inherited; vector-effect
    per element), scale into grid rungs, collect law inputs."""
    vbw = viewbox_width(root)
    scale = grid / vbw if vbw else 1.0
    rungs: List[Tuple[float, int, str]] = []          # rung, line, tag
    off_rung: List[Tuple[float, int, str]] = []       # declared raw width
    dead_caps: List[Tuple[int, str]] = []

    def rec(node: SvgNode, chain, inherited: Optional[float],
            inherited_paint: str):
        chain = chain + [(node.tag, node.classes, node.id)]
        ist = inline_stroke_props(node)
        raw = ist.get("stroke-width")
        css_raw = pool.lookup("stroke-width", chain) if raw is None else None
        # cascade: inline style wins; then ANY author CSS rule (a
        # presentation attribute sits at author specificity 0 and LOSES to
        # it); then the presentation attribute; then inheritance.
        chosen = raw if raw is not None else (
            css_raw if css_raw is not None else node.attrs.get("stroke-width"))
        width = _as_float(chosen)
        if width is None:
            width = inherited
        ve = (node.attrs.get("vector-effect") or "").strip().lower()
        if width is not None:
            if width > 0:
                rung = width if ve == "non-scaling-stroke" else width * scale
                rungs.append((round(rung, 6), node.line, node.tag))
                if quantum > 0 and abs(width / quantum -
                                       round(width / quantum)) > 1e-9:
                    off_rung.append((width, node.line, node.tag))
        has_cap = ("stroke-linecap" in node.attrs or
                   "stroke-linejoin" in node.attrs or
                   "stroke-linecap" in ist or "stroke-linejoin" in ist)
        if not has_cap:
            cap_css = (pool.lookup("stroke-linecap", chain) is not None or
                       pool.lookup("stroke-linejoin", chain) is not None)
            has_cap = cap_css
        # A cap hint is DEAD only when nothing paints: SVG's initial
        # stroke paint is `none`, but its initial stroke-width is 1 — an
        # element carrying stroke="currentColor" with no width still draws
        # at 1, so its linecap is live.
        paint = (ist.get("stroke")
                 or (pool.lookup("stroke", chain) if "stroke" not in ist
                     and "stroke" not in node.attrs else None)
                 or node.attrs.get("stroke")
                 or inherited_paint or "none")
        paint = paint.strip().lower()
        if paint == "none":
            paint = "none"
        dead = paint == "none" or width == 0.0
        if has_cap and dead:
            dead_caps.append((node.line, node.tag))
        if node.tag in VOID:
            return
        for ch in node.children:
            rec(ch, chain, width, paint)

    rec(root, [], None, "none")
    return {"vbw": vbw, "rungs": rungs, "off_rung": off_rung,
            "dead_caps": dead_caps,
            "classes": " ".join(sorted(root.classes)), "line": root.line}


def group_of(info: Dict[str, Any], mode: str, file_rel: str) -> str:
    if mode == "file":
        return file_rel
    if mode == "tag":
        return info["rungs"][0][2] if info["rungs"] else "<none>"
    return info["classes"] or "<noclass>"


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=TOOL)
    ap.add_argument("--root", action="append", default=[])
    ap.add_argument("--css", action="append", default=[])
    ap.add_argument("--group-by", choices=("class", "tag", "file"),
                    default="class")
    ap.add_argument("--grid", type=float, default=24.0)
    ap.add_argument("--quantum", type=float, default=0.5)
    ap.add_argument("--max-vb", type=float, default=128.0, dest="max_vb",
                    help="icons drawn on a wider viewBox are charts/diagrams, "
                         "not icon-grid work (sets use 16-48; charts 100+); "
                         "0 disables the scope filter")
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--top", type=int, default=40)
    ap.add_argument("--json", action="store_true",
                    help="print the JSON payload to stdout instead of Markdown")
    ap.add_argument("--json-out")
    ap.add_argument("--md-out")
    args = ap.parse_args(argv)
    try:
        return run(args)
    except InputLaw as e:
        print(f"input law: {e}", file=sys.stderr)
        return 2
    except BoundaryLaw as e:
        print(f"boundary: {e}", file=sys.stderr)
        return 3


def run(args) -> int:
    if args.grid <= 0:
        raise InputLaw("--grid must be > 0")
    if args.quantum <= 0:
        raise InputLaw("--quantum must be > 0")
    if args.max_vb < 0:
        raise InputLaw("--max-vb must be >= 0")
    if args.top < 1:
        raise InputLaw("--top must be >= 1")
    if not args.root:
        raise InputLaw("at least one --root required")
    roots: List[Path] = []
    for r in args.root:
        check_boundary_arg(r)
        p = Path(r)
        if not p.is_dir():
            raise InputLaw("root is not a directory")
        roots.append(p)
    for c in list(args.css) + [args.json_out or "", args.md_out or ""]:
        if c:
            check_boundary_arg(c)
    if args.json_out:
        _guard_out(args.json_out, roots)
    if args.md_out:
        _guard_out(args.md_out, roots)

    files: List[Path] = []
    for root in roots:
        files.extend(sorted(root.rglob("*.html")))
    if not files:
        raise InputLaw("no HTML in scope (vacuous run is never green)")

    # phase 1: parse every file ONCE — SVG trees + style text + banned scan
    rule_pool = []
    parsed: List[Tuple[str, List[SvgNode]]] = []
    for f in files:
        text = f.read_text(encoding="utf-8", errors="replace")
        scan_banned_text(text)
        grab = DocGrab()
        grab.feed(text)
        for s in grab.styles:
            rule_pool.extend(css_stroke_rules(s))
        parsed.append((str(f), grab.svgs))
    for c in args.css:
        cp = Path(c)
        if not cp.is_file():
            raise InputLaw("css file not found")
        t = cp.read_text(encoding="utf-8", errors="replace")
        scan_banned_text(t)
        rule_pool.extend(css_stroke_rules(t))
    pool = CssPool(rule_pool)
    n_stroke_rules = sum(1 for r in rule_pool
                         if "stroke-width" in r[2])

    # phase 2: audit
    findings: List[Dict[str, Any]] = []
    icons = 0
    groups_seen: Dict[Tuple[str, str], List[Dict[str, Any]]] = {}
    files_hit = set()
    charts_skipped = 0
    for rel, svgs in parsed:
        infos = []
        for root in svgs:
            info = audit_icon(root, pool, args.grid, args.quantum)
            vbw = info["vbw"]
            if (args.max_vb and vbw is not None and vbw > args.max_vb
                    and (info["rungs"] or info["dead_caps"])):
                charts_skipped += 1      # chart/diagram canvas, not an icon
                continue
            infos.append(info)
        infos = [i for i in infos if i["rungs"] or i["dead_caps"]]
        if not infos:
            continue
        icons += len(infos)
        files_hit.add(rel)
        for info in infos:
            gk = (rel, group_of(info, args.group_by, rel))
            groups_seen.setdefault(gk, []).append(info)

    # S1 within icon; S3 per group modal rung
    for (rel, gkey), members in sorted(groups_seen.items()):
        for info in members:
            u = sorted({r for r, _, _ in info["rungs"]})
            if len(u) > 1:
                findings.append({
                    "law": "S1", "severity": SEVERITY["S1"], "file": rel,
                    "line": info["line"], "group": gkey,
                    "detail": f"icon mixes stroke rungs {u} "
                              f"(viewBox width {info['vbw'] if info['vbw'] is not None else 'unset'})",
                    "rungs": u})
            for wv, ln, tag in info["off_rung"]:
                findings.append({
                    "law": "S2", "severity": SEVERITY["S2"], "file": rel,
                    "line": ln, "group": gkey,
                    "detail": f"stroke-width {wv:g} off {args.quantum:g}-rung ({tag})"})
            for ln, tag in info["dead_caps"]:
                findings.append({
                    "law": "S4", "severity": SEVERITY["S4"], "file": rel,
                    "line": ln, "group": gkey,
                    "detail": f"linecap/linejoin hint on strokeless {tag}"})
        modal = _modal_rung(members)
        if modal is None:
            continue
        for info in members:
            own = sorted({r for r, _, _ in info["rungs"]})
            if not own:
                continue
            if info["vbw"] is not None and abs(info["vbw"] - args.grid) > 1e-9:
                if all(abs(r - modal) > 1e-6 for r in own):
                    findings.append({
                        "law": "S3", "severity": SEVERITY["S3"], "file": rel,
                        "line": info["line"], "group": gkey,
                        "detail": (f"grid {info['vbw']:g} != reference "
                                   f"{args.grid:g}; rungs {own} vs group modal "
                                   f"{modal:g} — stroke not rescaled"),
                        "rungs": own, "modal": modal})

    by_law = {law: sum(1 for f_ in findings if f_["law"] == law)
              for law in LAW_ORDER}
    errors = by_law["S1"] + by_law["S3"]
    advs = by_law["S2"] + by_law["S4"]
    rc = 1 if (errors or (args.strict and advs)) else 0
    top = sorted(findings, key=lambda d: (LAW_ORDER.index(d["law"]),
                                          d["file"], d["line"], d["detail"]))
    payload = {
        "schema": SCHEMA, "version": VERSION, "tool": TOOL, "rc": rc,
        "knobs": {"grid": args.grid, "quantum": args.quantum,
                  "max_vb": args.max_vb,
                  "group_by": args.group_by, "strict": args.strict,
                  "roots": sorted(str(r) for r in roots),
                  "css_files": list(args.css)},
        "census": {"html_files": len(files), "files_with_stroke_icons":
                   len(files_hit), "stroke_icons": icons,
                   "chart_svgs_skipped": charts_skipped,
                   "icon_groups": len(groups_seen),
                   "css_stroke_width_rules": n_stroke_rules},
        "counts": {"errors": errors, "advisories": advs},
        "by_law": by_law,
        "findings": top[: args.top * 20],
    }
    if args.json_out:
        _write(args.json_out, json.dumps(payload, sort_keys=True, indent=1) + "\n")
    if args.md_out:
        _write(args.md_out, render_md(payload, top))
    if args.json:
        print(json.dumps(payload, sort_keys=True, indent=1))
    if not args.json_out and not args.md_out and not args.json:
        print(render_md(payload, top))
    return rc


def _guard_out(path: str, roots: List[Path]) -> None:
    p = Path(path).resolve()
    for r in roots:
        try:
            p.relative_to(r.resolve())
            raise InputLaw("output path inside a scanned root")
        except ValueError:
            pass


def _modal_rung(members: List[Dict[str, Any]]) -> Optional[float]:
    tally: Dict[float, int] = {}
    for info in members:
        for r, _, _ in info["rungs"]:
            tally[r] = tally.get(r, 0) + 1
    if not tally:
        return None
    return max(sorted(tally), key=lambda k: (tally[k], -k))


def _write(path: str, text: str) -> None:
    p = Path(path)
    if p.parent != Path(""):
        p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def render_md(payload: Dict[str, Any], findings: List[Dict[str, Any]]) -> str:
    c, n = payload["census"], payload["knobs"]
    lines = [f"# {TOOL} — inline SVG icon stroke consistency",
             "",
             f"schema `{payload['schema']}` v{payload['version']}  |  "
             f"grid **{n['grid']:g}**, quantum **{n['quantum']:g}**, "
             f"max viewBox **{n['max_vb']:g}**, "
             f"group-by **{n['group_by']}**, strict **{n['strict']}**",
             "",
             f"- HTML files **{c['html_files']}**, files with stroke icons "
             f"**{c['files_with_stroke_icons']}**, stroke icons **{c['stroke_icons']}**, "
             f"chart SVGs skipped **{c['chart_svgs_skipped']}**, groups "
             f"**{c['icon_groups']}**, CSS stroke-width rules pooled "
             f"**{c['css_stroke_width_rules']}**",
             f"- **errors {payload['counts']['errors']}**, advisories "
             f"**{payload['counts']['advisories']}** → rc **{payload['rc']}**",
             "",
             "| law | code | severity | count |",
             "|---|---|---|---|"]
    for law in LAW_ORDER:
        lines.append(f"| {law} | `{LAW_CODE[law]}` | {SEVERITY[law]} | "
                     f"{payload['by_law'][law]} |")
    lines.append("")
    for f_ in findings[:40]:
        lines.append(f"- **{f_['law']}** `{f_['file']}:{f_['line']}` "
                     f"[{f_['group']}] — {f_['detail']}")
    if len(findings) > 40:
        lines.append(f"- … {len(findings) - 40} more (see JSON)")
    lines.append("")
    return "\n".join(lines)


if __name__ == "__main__":
    sys.exit(main())
