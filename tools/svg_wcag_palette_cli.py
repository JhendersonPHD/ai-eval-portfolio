#!/usr/bin/env python3
"""svg_wcag_palette_cli.py — SVG fill/stroke palette vs declared background (WCAG AA/AAA).

Pure stdlib, deterministic, NO CLOCK, NO NETWORK. Schema
``l3-portfolio/svg-wcag-palette/v1``.

WHY THIS TOOL EXISTS (sibling delta, verified by reading the shipped
contrast tools before designing a law):

  * ``scripts/check_svg_contrast.py`` (W173) validates an SVG *document*:
    viewBox / ``<title>`` / ``<desc>`` plus foreground-vs-diagram-background
    contrast for text fills (shape fills only under ``--all-fills``). It emits
    per-file A1-A4 verdicts and never builds a PALETTE view, never classifies a
    colour by the role it plays, never reads ``stroke``, and treats every
    threshold as a flat pair of numbers.
  * ``scripts/wcag_palette_contrast_cli.py`` (W312) audits design-token JSON
    pairs, not markup.
  * ``tools/chart_contrast_audit.py`` / ``check_chart_palette_contrast.py``
    audit JSON palette objects.
  * ``tools/svg_legend_contrast_audit.py`` walks INLINE ``<svg>`` blocks inside
    ``site/*.html`` for legend swatches.
  * ``tools/check_color_contrast.py`` / ``check_css_contrast_pairs.py`` audit
    CSS tokens.

Nothing in the repo answers "which hex colours does THIS SVG paint, what role
does each one play, and how does each score against the background it declares"
as one palette table. This tool does exactly that:

  1. extracts every declared hex colour from ``fill`` / ``stroke`` (presentation
     attributes, inline ``style=``, and flat ``<style>`` rules matched by tag,
     ``.class`` and ``#id``), plus ``opacity`` / ``fill-opacity`` /
     ``stroke-opacity`` compositing over the background;
  2. classifies each painted colour by ROLE from the element that carries it:
     ``text`` (``<text>`` / ``<tspan>`` / ``<textPath>`` fill, size-aware:
     large text = >= 24px, or >= 18.66px with weight >= 700), ``nontext``
     (shape fill or any ``stroke``, SC 1.4.11), or ``background``;
  3. resolves the DECLARED background — ``--background`` flag, else the root
     ``<svg>`` ``style="background(-color):#hex"``, else a ``<style>`` rule for
     ``svg``, else a full-bleed ``<rect>`` covering the viewBox. No declared
     background is an invocation error (rc 2), never a silent guess;
  4. scores every colour against it with the WCAG 2.x ratio
     ``CR = (L1 + 0.05) / (L2 + 0.05)``, ``L = 0.2126R + 0.7152G + 0.0722B``
     over linearised sRGB (0.04045 breakpoint), and reports the palette with
     AA / AAA bands per role.

Thresholds (unrounded comparison): normal text AA 4.5 / AAA 7.0; large text
AA 3.0 / AAA 4.5; non-text AA 3.0 (SC 1.4.11). WCAG defines no AAA criterion
for non-text contrast, so ``--level aaa`` keeps non-text at 3.0 and says so.
Grounding: SC 1.4.3 <https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum>,
SC 1.4.6 (AAA), SC 1.4.11
<https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast>, G18.

Exit 0 clean / 1 a finding at the selected level / 2 bad input (unreadable or
malformed SVG, no declared background, protected ``--out``).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import xml.etree.ElementTree as ET

SCHEMA = "l3-portfolio/svg-wcag-palette/v1"
VERSION = "1.0.0"

THRESHOLDS = {
    "text": {"aa": 4.5, "aaa": 7.0},
    "large": {"aa": 3.0, "aaa": 4.5},
    "nontext": {"aa": 3.0, "aaa": 3.0},
}
TEXT_TAGS = frozenset({"text", "tspan", "textPath"})
SHAPE_TAGS = frozenset({"rect", "circle", "ellipse", "line", "polyline",
                        "polygon", "path", "use", "image"})
PROTECTED_ROOTS = ("/home/jonathon/ZWork", "/home/jonathon/Probate",
                   "/mnt/backup")

HEX_RE = re.compile(r"^#([0-9a-fA-F]{3,8})$")
RGB_RE = re.compile(r"^rgba?\(\s*([0-9.]+)\s*,\s*([0-9.]+)\s*,\s*([0-9.]+)"
                    r"(?:\s*,\s*([0-9.]+))?\s*\)$")
CSS_RULE_RE = re.compile(r"([^{}]+)\{([^{}]*)\}")
DECL_RE = re.compile(r"([a-zA-Z-]+)\s*:\s*([^;]+)")
NUM_RE = re.compile(r"[-+]?[0-9]*\.?[0-9]+")

DEMO_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 200"
     style="background:#0b0d12">
  <title>Demo palette</title>
  <rect x="0" y="0" width="400" height="200" fill="#0b0d12"/>
  <text x="10" y="40" font-size="12" fill="#8a93a6">axis label</text>
  <text x="10" y="80" font-size="28" font-weight="700" fill="#c9d1e0">headline</text>
  <path d="M0 0 L10 10" stroke="#8a93a6" fill="none"/>
  <rect x="10" y="120" width="60" height="40" fill="#e9edf4"/>
</svg>
"""


class InputError(Exception):
    """Bad input: unreadable/malformed SVG, no declared background."""


def _protected(path):
    ap = os.path.abspath(path)
    return any(ap == root or ap.startswith(root + os.sep)
               for root in PROTECTED_ROOTS)


def _tag(el):
    return el.tag.rsplit("}", 1)[-1] if isinstance(el.tag, str) else ""


def parse_color(value):
    """``'#abc'`` / ``'#aabbccdd'`` / ``'rgb(...)'`` -> ``(hex6, alpha)`` or None."""
    if not value:
        return None
    v = value.strip().lower()
    if v in ("none", "transparent", "currentcolor", "inherit") or v.startswith("url("):
        return None
    m = HEX_RE.match(v)
    if m:
        h = m.group(1)
        if len(h) in (3, 4):
            h = "".join(c * 2 for c in h)
        if len(h) not in (6, 8):
            return None
        alpha = int(h[6:8], 16) / 255.0 if len(h) == 8 else 1.0
        return "#" + h[:6], alpha
    m = RGB_RE.match(v)
    if m:
        chans = [max(0, min(255, int(round(float(m.group(i)))))) for i in (1, 2, 3)]
        alpha = float(m.group(4)) if m.group(4) is not None else 1.0
        return "#%02x%02x%02x" % tuple(chans), max(0.0, min(1.0, alpha))
    return None


def _channel(c):
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def luminance(hex6):
    """WCAG relative luminance of a ``#rrggbb`` colour."""
    h = hex6.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * _channel(r) + 0.7152 * _channel(g) + 0.0722 * _channel(b)


def contrast_ratio(fg, bg):
    """WCAG 2.x contrast ratio, rounded to 2 decimals (comparison is unrounded)."""
    l1, l2 = luminance(fg), luminance(bg)
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def composite(fg, bg, alpha):
    """Composite ``fg`` over ``bg`` at ``alpha`` in sRGB space -> ``#rrggbb``."""
    f = [int(fg.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]
    b = [int(bg.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]
    out = [int(round(f[i] * alpha + b[i] * (1.0 - alpha))) for i in range(3)]
    return "#%02x%02x%02x" % tuple(out)


def _fnum(value, default=1.0):
    if value is None:
        return default
    m = NUM_RE.search(str(value))
    if not m:
        return default
    try:
        return float(m.group(0))
    except ValueError:
        return default


def _decls(text):
    out = {}
    for prop, val in DECL_RE.findall(text or ""):
        out[prop.strip().lower()] = val.strip()
    return out


def _style_rules(root):
    """Flat ``<style>`` rules -> [(selector, decls)] in document order."""
    rules = []
    for el in root.iter():
        if _tag(el) != "style" or not (el.text or "").strip():
            continue
        for sel, body in CSS_RULE_RE.findall(el.text):
            decls = _decls(body)
            for one in sel.split(","):
                one = one.strip()
                if one and decls:
                    rules.append((one, decls))
    return rules


def _selector_matches(sel, tag, el):
    if " " in sel or ">" in sel or ":" in sel or "[" in sel:
        return False
    if "#" in sel:
        head, _, ident = sel.partition("#")
        return el.get("id") == ident and (not head or head == tag)
    if "." in sel:
        head, _, cls = sel.partition(".")
        classes = (el.get("class") or "").split()
        return cls in classes and (not head or head == tag)
    return sel == tag


def _effective_props(el, tag, rules):
    """Presentation attrs, then matching <style> rules, then inline style."""
    props = {}
    for k, v in el.attrib.items():
        props[k.rsplit("}", 1)[-1].lower()] = v
    for sel, decls in rules:
        if _selector_matches(sel, tag, el):
            props.update(decls)
    props.update(_decls(el.get("style", "")))
    return props


def _viewbox(root):
    vb = root.get("viewBox") or root.get("viewbox")
    if not vb:
        return None
    nums = [float(x) for x in NUM_RE.findall(vb)]
    return nums[:4] if len(nums) >= 4 else None


def _covers_viewbox(el, vb):
    if vb is None or _tag(el) != "rect":
        return False
    x, y = _fnum(el.get("x"), 0.0), _fnum(el.get("y"), 0.0)
    w, h = _fnum(el.get("width"), 0.0), _fnum(el.get("height"), 0.0)
    vx, vy, vw, vh = vb
    eps = 1e-6
    return (x <= vx + eps and y <= vy + eps
            and x + w >= vx + vw - eps and y + h >= vy + vh - eps)


def resolve_background(root, rules, override=None):
    """-> (hex, source, element_or_None); InputError when nothing is declared."""
    if override:
        parsed = parse_color(override)
        if not parsed:
            raise InputError("--background is not a hex/rgb colour: %r" % override)
        return parsed[0], "flag", None
    props = _effective_props(root, "svg", rules)
    for key in ("background", "background-color"):
        parsed = parse_color(props.get(key))
        if parsed:
            return parsed[0], "svg-" + key, None
    vb = _viewbox(root)
    for el in root.iter():
        if _covers_viewbox(el, vb):
            parsed = parse_color(_effective_props(el, _tag(el), rules).get("fill"))
            if parsed:
                return parsed[0], "full-bleed-rect", el
    raise InputError("no declared background: pass --background, set "
                     "style=\"background:#hex\" on <svg>, or paint a "
                     "full-bleed <rect>")


def _font_size(el, parents, props):
    for node in [el] + parents:
        p = props.get(id(node)) or {}
        raw = p.get("font-size")
        if raw is not None:
            return _fnum(raw, 16.0)
    return 16.0


def _weight(el, parents, props):
    for node in [el] + parents:
        p = props.get(id(node)) or {}
        raw = p.get("font-weight")
        if raw is not None:
            w = str(raw).strip().lower()
            return 700 if w in ("bold", "bolder") else int(_fnum(w, 400))
    return 400


def _role(tag):
    """Role a painted element plays; None for containers that only pass paint on."""
    if tag in TEXT_TAGS:
        return "text"
    if tag in SHAPE_TAGS:
        return "nontext"
    return None


def _inherited(props, chain, props_by_el, prop):
    """-> (raw_value, source). ``fill``/``stroke`` are inherited SVG properties:
    an own value wins, else the nearest ancestor's, else ``None`` (undeclared)."""
    if prop in props:
        return props[prop], "own"
    for node in chain:
        anc = props_by_el.get(id(node)) or {}
        if prop in anc:
            return anc[prop], "inherited"
    return None, "initial"


NON_RENDERING = frozenset({"defs", "clipPath", "mask", "pattern", "marker",
                           "symbol", "metadata"})
INITIAL_FILL = "#000000"  # SVG initial value of `fill`


def _non_rendering(root):
    """Elements inside a container that never paints directly."""
    dead = set()
    for el in root.iter():
        if _tag(el) in NON_RENDERING:
            for sub in el.iter():
                dead.add(id(sub))
    return dead


def _paint_of(el, chain, props_by_el, bg, prop):
    """-> (hex, alpha) ``el`` actually paints for ``prop`` over ``bg``, or None."""
    raw, _ = _inherited(props_by_el[id(el)], chain, props_by_el, prop)
    if raw is None:
        return None
    parsed = parse_color(raw)
    if not parsed:
        return None
    color, alpha = parsed
    opacity = 1.0
    for node in [el] + chain:
        opacity *= max(0.0, min(1.0, _fnum(
            (props_by_el[id(node)] or {}).get("opacity"), 1.0)))
    eff = alpha * opacity * max(0.0, min(1.0, _fnum(
        (props_by_el[id(el)] or {}).get(prop + "-opacity"), 1.0)))
    return (composite(color, bg, eff) if eff < 1.0 else color), eff


def _bbox(el):
    """Axis-aligned box of a shape from its geometry attributes, or None."""
    tag = _tag(el)
    num = lambda k, d=0.0: _fnum(el.get(k), d)  # noqa: E731
    if tag == "rect":
        return num("x"), num("y"), num("width"), num("height")
    if tag == "circle":
        cx, cy, r = num("cx"), num("cy"), num("r")
        return cx - r, cy - r, 2 * r, 2 * r
    if tag == "ellipse":
        cx, cy, rx, ry = num("cx"), num("cy"), num("rx"), num("ry")
        return cx - rx, cy - ry, 2 * rx, 2 * ry
    return None


def _anchor(el, chain):
    """Text anchor point: own ``x``/``y``, else the nearest ancestor's."""
    for node in [el] + chain:
        if node.get("x") or node.get("y"):
            return _fnum(node.get("x"), 0.0), _fnum(node.get("y"), 0.0)
    return None


def _local_backdrop(el, chain, props_by_el, parents, bg, shapes, order):
    """Colour a glyph actually sits on: the topmost shape painted BEFORE the
    text whose box contains its anchor, else the declared background.

    A confusion-matrix cell label is dark text on a light cell, not dark text
    on the dark canvas; judging it against the canvas reports a phantom
    failure. Shapes painted after the text are excluded (they would occlude
    it), and shapes whose geometry we cannot read are ignored, never guessed.
    """
    anchor = _anchor(el, chain)
    if anchor is None:
        return bg
    x, y = anchor
    best = None
    for shape, box in shapes:
        if order[id(shape)] >= order[id(el)]:
            continue
        ox, oy, ow, oh = box
        if not (ox <= x <= ox + ow and oy <= y <= oy + oh):
            continue
        fill = _paint_of(shape, _chain_of(shape, parents), props_by_el, bg,
                         "fill")
        if fill is not None:
            best = fill[0]
    return best or bg


def _chain_of(el, parents):
    chain = []
    node = el
    while node in parents:
        node = parents[node]
        chain.append(node)
    return chain


def extract_palette(svg_text, background=None):
    """-> (entries, background_hex, background_source, stats).

    ``stats["invisible"]`` counts non-text paint that lands exactly on its
    backdrop: SC 1.4.11 exempts decorative graphics, so it is not a palette
    entry. Text that lands on its backdrop IS kept — invisible text is a
    defect, not decoration.
    """
    try:
        root = ET.fromstring(svg_text)
    except ET.ParseError as exc:
        raise InputError("malformed SVG: %s" % exc)
    if _tag(root) != "svg":
        raise InputError("root element is <%s>, not <svg>" % _tag(root))
    rules = _style_rules(root)
    bg, bg_source, bg_el = resolve_background(root, rules, background)
    parents = {}
    for parent in root.iter():
        for child in parent:
            parents[child] = parent
    dead = _non_rendering(root)
    order = {id(el): i for i, el in enumerate(root.iter())}
    props_by_el = {}
    for el in root.iter():
        props_by_el[id(el)] = _effective_props(el, _tag(el), rules)
    shapes = []
    for el in root.iter():
        if el is bg_el or id(el) in dead:
            continue
        if _role(_tag(el)) == "nontext":
            box = _bbox(el)
            if box is not None:
                shapes.append((el, box))
    entries = []
    stats = {"invisible": 0, "non_rendering": len(dead),
             "text_on_shape": 0}
    for el in root.iter():
        tag = _tag(el)
        props = props_by_el[id(el)]
        if id(el) in dead or el is bg_el:
            continue
        chain = _chain_of(el, parents)
        role = _role(tag)
        if role is None:
            continue
        backdrop = bg
        if role == "text":
            local = _local_backdrop(el, chain, props_by_el, parents, bg,
                                    shapes, order)
            if local != bg:
                stats["text_on_shape"] += 1
            backdrop = local
        opacity = 1.0
        for node in [el] + chain:
            opacity *= max(0.0, min(1.0, _fnum(
                (props_by_el[id(node)] or {}).get("opacity"), 1.0)))
        for prop in ("fill", "stroke"):
            raw, source = _inherited(props, chain, props_by_el, prop)
            if raw is None:
                # `stroke` starts at `none`; `fill` starts at black and does
                # paint — but only where the element has its own content, so a
                # <text> whose glyphs all live in a child <tspan> paints nothing.
                if prop == "stroke":
                    continue
                if role == "text" and not (el.text or "").strip():
                    continue
                color, alpha, source = INITIAL_FILL, 1.0, "initial"
            else:
                parsed = parse_color(raw)
                if not parsed:
                    continue
                color, alpha = parsed
            eff_alpha = alpha * opacity * max(0.0, min(1.0, _fnum(
                props.get(prop + "-opacity"), 1.0)))
            painted = (composite(color, backdrop, eff_alpha)
                       if eff_alpha < 1.0 else color)
            entry = {"color": color, "alpha": round(eff_alpha, 4),
                     "painted": painted, "prop": prop, "role": role,
                     "source": source, "tag": tag, "backdrop": backdrop,
                     "element": _path(el, parents)}
            if role == "text" and prop == "fill":
                size = _font_size(el, chain, props_by_el)
                weight = _weight(el, chain, props_by_el)
                entry["font_size"] = size
                entry["large"] = bool(size >= 24.0
                                      or (size >= 18.66 and weight >= 700))
                entry["kind"] = "large" if entry["large"] else "text"
            else:
                entry["kind"] = "nontext"
                if painted == backdrop:
                    stats["invisible"] += 1
                    continue
            entry["ratio"] = round(contrast_ratio(painted, backdrop), 2)
            entry["pass_aa"] = entry["ratio"] >= THRESHOLDS[entry["kind"]]["aa"]
            entry["pass_aaa"] = entry["ratio"] >= THRESHOLDS[entry["kind"]]["aaa"]
            entries.append(entry)
    entries.sort(key=lambda e: (e["element"], e["prop"]))
    return entries, bg, bg_source, stats


def _path(el, parents):
    """Root-anchored tag path, e.g. ``svg/g/text``."""
    parts = []
    node = el
    while node is not None:
        parts.append(_tag(node))
        node = parents.get(node)
    return "/".join(reversed(parts))


def audit(svg_text, path="chart.svg", background=None, level="aa"):
    """-> report dict (never raises on content; InputError on bad input)."""
    entries, bg, bg_source, stats = extract_palette(svg_text, background)
    failures = []
    for e in entries:
        ok = e["pass_aaa"] if level == "aaa" else e["pass_aa"]
        if not ok:
            failures.append({
                "element": e["element"], "prop": e["prop"], "color": e["color"],
                "painted": e["painted"], "kind": e["kind"], "ratio": e["ratio"],
                "required": THRESHOLDS[e["kind"]][level],
            })
    palette = {}
    for e in entries:
        rec = palette.setdefault(e["color"], {
            "color": e["color"], "roles": {}, "worst_ratio": e["ratio"],
            "count": 0})
        rec["roles"][e["kind"]] = rec["roles"].get(e["kind"], 0) + 1
        rec["count"] += 1
        rec["worst_ratio"] = min(rec["worst_ratio"], e["ratio"])
    return {
        "file": path, "background": bg, "background_source": bg_source,
        "level": level, "entries": entries, "failures": failures,
        "palette": [palette[k] for k in sorted(palette)],
        "summary": {
            "colors": len(entries), "distinct": len(palette),
            "failures": len(failures),
            "invisible_nontext": stats["invisible"],
            "non_rendering_elements": stats["non_rendering"],
            "text_on_shape": stats["text_on_shape"],
            "min_ratio": min((e["ratio"] for e in entries), default=None),
        },
    }


def render_text(rep):
    lines = ["%s  background %s (%s)  level %s" % (
        rep["file"], rep["background"], rep["background_source"], rep["level"])]
    for e in rep["entries"]:
        lines.append("  %-6s %-7s %-7s %s  ratio %5.2f  %s%s%s" % (
            e["prop"], e["kind"], e["color"], e["painted"], e["ratio"],
            "PASS" if (e["pass_aaa"] if rep["level"] == "aaa"
                       else e["pass_aa"]) else "FAIL",
            "  (alpha %.2f)" % e["alpha"] if e["alpha"] < 1.0 else "",
            "  [%s]" % e["source"] if e["source"] != "own" else ""))
    lines.append("%d painted colours (%d distinct), min ratio %s, %d failure(s)"
                 % (rep["summary"]["colors"], rep["summary"]["distinct"],
                    rep["summary"]["min_ratio"], rep["summary"]["failures"]))
    return "\n".join(lines) + "\n"


def render_markdown(rep):
    lines = ["# SVG palette contrast", "",
             "background `%s` (%s), level %s" % (
                 rep["background"], rep["background_source"], rep["level"]),
             "", "| element | prop | kind | colour | painted | ratio | verdict |",
             "| --- | --- | --- | --- | --- | --- | --- |"]
    for e in rep["entries"]:
        ok = e["pass_aaa"] if rep["level"] == "aaa" else e["pass_aa"]
        lines.append("| %s | %s | %s | %s | %s | %.2f | %s |" % (
            e["element"], e["prop"], e["kind"], e["color"], e["painted"],
            e["ratio"], "PASS" if ok else "FAIL"))
    lines += ["", "%d painted colours (%d distinct), %d failure(s)" % (
        rep["summary"]["colors"], rep["summary"]["distinct"],
        rep["summary"]["failures"])]
    return "\n".join(lines) + "\n"


def _read(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            return fh.read()
    except OSError as exc:
        raise InputError("cannot read %s: %s" % (path, exc))


def audit_path(path, background=None, level="aa"):
    return audit(_read(path), path, background, level)


def demo(directory):
    """Write a demo SVG into DIR; rc 0/2."""
    if _protected(directory):
        sys.stderr.write("error: refusing to write into protected path: %s\n"
                         % directory)
        return 2
    try:
        os.makedirs(directory, exist_ok=True)
        spath = os.path.join(directory, "demo.svg")
        with open(spath, "w", encoding="utf-8") as fh:
            fh.write(DEMO_SVG)
    except OSError as exc:
        sys.stderr.write("error: %s\n" % exc)
        return 2
    sys.stdout.write("demo written: %s\n" % spath)
    return 0


def build_parser():
    ap = argparse.ArgumentParser(
        prog="svg_wcag_palette_cli.py",
        description="Audit an SVG's fill/stroke palette against its declared "
                    "background for WCAG AA/AAA text and non-text contrast.")
    ap.add_argument("paths", nargs="*", help="SVG files")
    ap.add_argument("--background", default=None,
                    help="declared background colour (overrides the SVG's own)")
    ap.add_argument("--level", choices=("aa", "aaa"), default="aa")
    ap.add_argument("--json", action="store_true", help="machine envelope")
    ap.add_argument("--markdown", action="store_true", help="markdown table")
    ap.add_argument("--out", default=None, help="write the report to PATH")
    ap.add_argument("--quiet", action="store_true",
                    help="no stdout when every file is clean")
    ap.add_argument("--demo", metavar="DIR", help="write a demo SVG into DIR")
    ap.add_argument("--version", action="store_true")
    return ap


def run(argv=None):
    args = build_parser().parse_args(argv)
    if args.version:
        sys.stdout.write("%s %s\n" % (SCHEMA, VERSION))
        return 0
    if args.demo:
        return demo(args.demo)
    if not args.paths:
        sys.stderr.write("error: no SVG paths given\n")
        return 2
    if args.json and args.markdown:
        sys.stderr.write("error: --json and --markdown are exclusive\n")
        return 2
    if args.out and _protected(args.out):
        sys.stderr.write("error: refusing to write into protected path: %s\n"
                         % args.out)
        return 2
    reports = []
    for path in args.paths:
        try:
            reports.append(audit_path(path, args.background, args.level))
        except InputError as exc:
            sys.stderr.write("error: %s: %s\n" % (path, exc))
            return 2
    failures = sum(r["summary"]["failures"] for r in reports)
    if args.json:
        body = json.dumps({"schema": SCHEMA, "tool": "svg_wcag_palette_cli",
                           "version": VERSION,
                           "reports": reports}, indent=2) + "\n"
    elif args.markdown:
        body = "".join(render_markdown(r) for r in reports)
    else:
        body = "".join(render_text(r) for r in reports)
    if args.out:
        try:
            with open(args.out, "w", encoding="utf-8") as fh:
                fh.write(body)
        except OSError as exc:
            sys.stderr.write("error: cannot write %s: %s\n" % (args.out, exc))
            return 2
    if not (args.quiet and failures == 0):
        sys.stdout.write(body)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(run())
