#!/usr/bin/env python3
"""port_svg_viewbox_clip_cli.py -- drawn-geometry vs declared-viewBox validator.

WHY THIS EXISTS (divergence, proven by reading the incumbents).
Eleven SVG tools already ship in scripts/. They split the axis like this:
  check_svg_viewbox_aspect_cli.py   F1/F2/F3/A1/A2 -- viewBox ratio vs the
                                    absolute w/h BOX ratio (letterbox,
                                    distortion, non-positive box). Ratio only.
  portfolio_svg_viewbox_audit_cli.py E1/E2/E3 + A1..A4 -- viewBox PRESENCE and
                                    validity, role/name, aria-hidden conflicts.
  check_svg_title_a11y.py / check_svg_title_accessibility.py /
  portfolio_inline_svg_title_cli.py / svg_role_title_conformance_cli.py /
  check_inline_svg_a11y.py / check_svg_a11y_labels.py /
  svg_aria_label_audit_cli.py       accessible-name axes (title, role, label).
  check_svg_viewbox_budget.py       byte/char budgets.
  svg_path_complexity_cli.py        path node counts.
  svg_asset_fixture_gate_cli.py     fixture sizing.

Every one of them reads the viewBox as a NUMBER and the element as a BOX. None
of them parses a single drawn coordinate, so none can answer the question a
chart author actually gets wrong: does anything I DREW fall outside the
viewBox I declared? A bar taller than the plot, a `<text>` label at y=-4, a
path that runs off the right edge -- all of it is legal markup, renders
without error, and is silently CLIPPED. The clipped content is invisible to
sighted users while remaining in the DOM, so a screen reader still reads the
cropped `<text>` (the W449 axis: what AT exposes vs what is painted). That is
the gap this CLI owns: geometry in user space, compared against the viewport
the same element declares.

WHAT IT CHECKS. Every `<svg>` element in local .html and .svg files (nested
inner `<svg>` elements establish their own viewport and are scanned as their
own root). Primitive geometry -- rect, circle, ellipse, line, polyline,
polygon, text, image, path -- is parsed to a user-space bounding box, the
ancestor `transform` chain (translate/scale/matrix/rotate/skewX/skewY) is
folded in, and the result is compared against the viewBox rectangle. No
network, no clock, no rendering, no pixels.

LAWS (schema ``l3-portfolio/svg-viewbox-clip/v1``).

  C1 geometry_clipped            error. A primitive's endpoint bounding box
                                 crosses the viewBox edge by more than --tol
                                 user units: part of the drawing is cropped.
  C2 text_anchor_outside         error. A `<text>` x/y anchor (after the
                                 transform chain) lies outside the viewBox:
                                 the label is painted nowhere, yet it stays in
                                 the accessibility tree.
  C3 geometry_fully_outside      error. The whole bounding box lies outside
                                 the viewBox: dead markup, renders nothing.
  A1 curve_hull_overshoot        advisory. Curve endpoints are inside but a
                                 control point is outside. The curve is
                                 bounded by its control hull, so it MAY bulge
                                 out; flagged for a human, never gated.
  A2 viewbox_origin_nonzero      advisory. viewBox min-x/min-y is not 0 0
                                 while the drawing is authored in 0-based
                                 coordinates. Legal, and the usual root cause
                                 of the C1/C3 findings above.

Deliberate non-duplication (census'd, never gated):
  viewbox_missing / viewbox_unparseable -- E1/E2's error axis.
  relative-unit lengths (%, em, rem, vw...) -- container dependent.
  `<use>` instances -- the referenced geometry is resolved at paint time by
    the renderer; counted as use_skipped, never guessed.
  `<defs>`, `<symbol>`, `<clipPath>`, `<mask>`, `<pattern>`, `<marker>`,
    `<switch>`, `<foreignObject>` subtrees -- not directly rendered.
  `display="none"` / `visibility="hidden"` elements -- not painted.
  clip-path="url(#id)" on the element or any ancestor -- an AUTHORED crop
    (matplotlib axes clips, art-directed masks). The renderer trims to the
    clip region, so geometry beyond the viewBox is deliberately discarded,
    not silently lost. Counted as clip_path_intentional; this was the single
    largest false-positive class in the first live run (40 of 42 C1 rows were
    matplotlib bars clipped by their own axes patch).
  overflow="visible" on the <svg> root -- per SVG 2 / MDN the viewport does
    not clip at all, so "outside the viewBox" is not a defect. The root is
    counted as overflow_visible and its subtree is not scanned.
  A nested <svg> establishes its OWN viewport (SVG 2 coords.html: "SVG
    viewports can be nested"), so each is scanned against its own viewBox
    rather than the outer one.
  stroke width -- geometry is judged on fill/anchor extents only; a wide
    stroke on a shape that touches the edge can still bleed, which is why C1
    near an edge is worth a human look.

rc: 0 no errors (advisories rc-neutral), 1 >= 1 error, 2 input law.
--strict promotes advisories into rc 1.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from html.parser import HTMLParser

SCHEMA = "l3-portfolio/svg-viewbox-clip/v1"

SKIP_SUBTREE = frozenset({
    "defs", "symbol", "clippath", "mask", "pattern", "marker", "switch",
    "foreignobject",
})
PRIMITIVES = frozenset({
    "rect", "circle", "ellipse", "line", "polyline", "polygon", "text",
    "image", "path",
})
RELATIVE_RE = re.compile(r"%|em|rem|vw|vh|ch|ex")
NUM_RE = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")
PATH_TOK_RE = re.compile(r"([MmZzLlHhVvCcSsQqTtAa])|([-+]?(?:\d+\.?\d*|\.\d+)"
                         r"(?:[eE][-+]?\d+)?)")
TRANSFORM_RE = re.compile(r"([a-zA-Z]+)\s*\(([^)]*)\)")


class Node:
    __slots__ = ("tag", "attrs", "line", "kids", "parent")

    def __init__(self, tag, attrs, line, parent):
        self.tag = tag
        self.attrs = attrs
        self.line = line
        self.kids = []
        self.parent = parent


class TreeBuilder(HTMLParser):
    """Tolerant element tree for HTML and inline-SVG-in-HTML."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("#root", {}, 0, None)
        self.stack = [self.root]

    def handle_starttag(self, tag, attrs):
        node = Node(tag, dict(attrs), self.getpos()[0], self.stack[-1])
        self.stack[-1].kids.append(node)
        self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        node = Node(tag, dict(attrs), self.getpos()[0], self.stack[-1])
        self.stack[-1].kids.append(node)

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                return


def num(value):
    """Absolute user-space number, or None for relative/unparseable."""
    if value is None:
        return None
    text = value.strip()
    if not text or RELATIVE_RE.search(text):
        return None
    text = text.rstrip("px").strip() if text.endswith("px") else text
    match = NUM_RE.fullmatch(text)
    return float(match.group(0)) if match else None


def parse_viewbox(value):
    if not value:
        return None
    parts = [p for p in re.split(r"[\s,]+", value.strip()) if p]
    if len(parts) != 4:
        return None
    try:
        x, y, w, h = (float(p) for p in parts)
    except ValueError:
        return None
    if w <= 0 or h <= 0:
        return None
    return (x, y, w, h)


def identity():
    return ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0))


def mat_apply(mat, pt):
    (a, c, e), (b, d, f) = mat
    x, y = pt
    return (a * x + c * y + e, b * x + d * y + f)


def mat_mul(m1, m2):
    """m1 applied AFTER m2 (i.e. m1(m2(p)))."""
    (a1, c1, e1), (b1, d1, f1) = m1
    (a2, c2, e2), (b2, d2, f2) = m2
    return (
        (a1 * a2 + c1 * b2, a1 * c2 + c1 * d2, a1 * e2 + c1 * f2 + e1),
        (b1 * a2 + d1 * b2, b1 * c2 + d1 * d2, b1 * e2 + d1 * f2 + f1),
    )


def parse_transform(value):
    """List of matrices in paint order (first entry applied first)."""
    if not value:
        return []
    ops = []
    for name, body in TRANSFORM_RE.findall(value):
        name = name.lower()
        nums = [float(n) for n in NUM_RE.findall(body)]
        if name == "translate":
            tx = nums[0] if nums else 0.0
            ty = nums[1] if len(nums) > 1 else 0.0
            ops.append(((1.0, 0.0, tx), (0.0, 1.0, ty)))
        elif name == "scale":
            sx = nums[0] if nums else 1.0
            sy = nums[1] if len(nums) > 1 else sx
            ops.append(((sx, 0.0, 0.0), (0.0, sy, 0.0)))
        elif name == "matrix" and len(nums) >= 6:
            a, b, c, d, e, f = nums[:6]
            ops.append(((a, c, e), (b, d, f)))
        elif name == "rotate" and nums:
            import math
            ang = math.radians(nums[0])
            cos, sin = math.cos(ang), math.sin(ang)
            rot = ((cos, -sin, 0.0), (sin, cos, 0.0))
            if len(nums) >= 3:
                cx, cy = nums[1], nums[2]
                pre = ((1.0, 0.0, cx), (0.0, 1.0, cy))
                post = ((1.0, 0.0, -cx), (0.0, 1.0, -cy))
                ops.append(mat_mul(pre, mat_mul(rot, post)))
            else:
                ops.append(rot)
        elif name == "skewx" and nums:
            ops.append(((1.0, math_tan(nums[0]), 0.0), (0.0, 1.0, 0.0)))
        elif name == "skewy" and nums:
            ops.append(((1.0, 0.0, 0.0), (math_tan(nums[0]), 1.0, 0.0)))
        else:
            return None
    return ops


def math_tan(deg):
    import math
    return math.tan(math.radians(deg))


def chain_apply(ops, pts):
    for mat in ops:
        pts = [mat_apply(mat, p) for p in pts]
    return pts


def path_points(d):
    """(hard_points, soft_points): endpoints vs curve control points."""
    toks = []
    for match in PATH_TOK_RE.finditer(d):
        if match.group(1):
            toks.append(("c", match.group(1)))
        else:
            toks.append(("n", float(match.group(2))))
    hard, soft = [], []
    cur = [0.0, 0.0]
    start = (0.0, 0.0)
    i = 0
    cmd = None
    prev_ctrl = None

    def take(n):
        nonlocal i
        out = []
        while len(out) < n and i < len(toks) and toks[i][0] == "n":
            out.append(toks[i][1])
            i += 1
        return out

    while i < len(toks):
        if toks[i][0] == "c":
            cmd = toks[i][1]
            i += 1
            if cmd in "Zz":
                cur = list(start)
                prev_ctrl = None
                continue
        elif cmd == "M":
            cmd = "L"
        elif cmd == "m":
            cmd = "l"
        if cmd is None:
            break
        rel = cmd.islower()
        up = cmd.upper()
        need = {"M": 2, "L": 2, "H": 1, "V": 1, "C": 6, "S": 4, "Q": 4,
                "T": 2, "A": 7}[up]
        vals = take(need)
        if len(vals) < need:
            return None
        ox, oy = cur
        if up == "M":
            x, y = vals
            if rel:
                x, y = ox + x, oy + y
            cur = [x, y]
            start = (x, y)
            hard.append((x, y))
            prev_ctrl = None
        elif up == "L":
            x, y = vals
            if rel:
                x, y = ox + x, oy + y
            cur = [x, y]
            hard.append((x, y))
            prev_ctrl = None
        elif up == "H":
            x = vals[0] + ox if rel else vals[0]
            cur = [x, oy]
            hard.append(tuple(cur))
            prev_ctrl = None
        elif up == "V":
            y = vals[0] + oy if rel else vals[0]
            cur = [ox, y]
            hard.append(tuple(cur))
            prev_ctrl = None
        elif up == "C":
            x1, y1, x2, y2, x, y = vals
            if rel:
                x1, y1 = ox + x1, oy + y1
                x2, y2 = ox + x2, oy + y2
                x, y = ox + x, oy + y
            soft.extend([(x1, y1), (x2, y2)])
            hard.append((x, y))
            prev_ctrl = (x2, y2)
            cur = [x, y]
        elif up == "S":
            x2, y2, x, y = vals
            if rel:
                x2, y2 = ox + x2, oy + y2
                x, y = ox + x, oy + y
            if prev_ctrl is not None:
                soft.append((2 * ox - prev_ctrl[0], 2 * oy - prev_ctrl[1]))
            soft.append((x2, y2))
            hard.append((x, y))
            prev_ctrl = (x2, y2)
            cur = [x, y]
        elif up == "Q":
            x1, y1, x, y = vals
            if rel:
                x1, y1 = ox + x1, oy + y1
                x, y = ox + x, oy + y
            soft.append((x1, y1))
            hard.append((x, y))
            prev_ctrl = (x1, y1)
            cur = [x, y]
        elif up == "T":
            x, y = vals
            if rel:
                x, y = ox + x, oy + y
            if prev_ctrl is not None:
                soft.append((2 * ox - prev_ctrl[0], 2 * oy - prev_ctrl[1]))
            hard.append((x, y))
            prev_ctrl = (x, y)
            cur = [x, y]
        elif up == "A":
            x, y = vals[5], vals[6]
            if rel:
                x, y = ox + x, oy + y
            hard.append((x, y))
            prev_ctrl = None
            cur = [x, y]
    return hard, soft


def box_of(points):
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    return (min(xs), min(ys), max(xs), max(ys))


def primitive_points(node):
    """(hard, soft, reason) in local user space; reason set when skipped."""
    a = node.attrs
    tag = node.tag

    def pair(xk, yk, default=0.0):
        x, y = num(a.get(xk)), num(a.get(yk))
        if x is None or y is None:
            return None
        return (x, y)

    if tag == "rect":
        x, y = num(a.get("x")) or 0.0, num(a.get("y")) or 0.0
        w, h = num(a.get("width")), num(a.get("height"))
        if w is None or h is None:
            return None, None, "relative_or_unparseable"
        if w < 0 or h < 0:
            return None, None, "negative_extent"
        return ([(x, y), (x + w, y + h)], [], None)
    if tag in ("circle", "ellipse"):
        cx, cy = num(a.get("cx")) or 0.0, num(a.get("cy")) or 0.0
        if tag == "circle":
            rx = ry = num(a.get("r"))
        else:
            rx, ry = num(a.get("rx")), num(a.get("ry"))
        if rx is None or ry is None or rx < 0 or ry < 0:
            return None, None, "relative_or_unparseable"
        return ([(cx - rx, cy - ry), (cx + rx, cy + ry)], [], None)
    if tag == "line":
        p1, p2 = pair("x1", "y1"), pair("x2", "y2")
        if p1 is None or p2 is None:
            return None, None, "relative_or_unparseable"
        return ([p1, p2], [], None)
    if tag in ("polyline", "polygon"):
        raw = a.get("points") or ""
        nums = [float(n) for n in NUM_RE.findall(raw)]
        if len(nums) < 2 or len(nums) % 2:
            return None, None, "unparseable_points"
        pts = [(nums[i], nums[i + 1]) for i in range(0, len(nums), 2)]
        return (pts, [], None)
    if tag == "text":
        x, y = num(a.get("x")) or 0.0, num(a.get("y")) or 0.0
        if num(a.get("x")) is None and num(a.get("y")) is None:
            return None, None, "relative_or_unparseable"
        return ([(x, y)], [], None)
    if tag == "image":
        x, y = num(a.get("x")) or 0.0, num(a.get("y")) or 0.0
        w, h = num(a.get("width")), num(a.get("height"))
        if w is None or h is None:
            return None, None, "relative_or_unparseable"
        return ([(x, y), (x + w, y + h)], [], None)
    if tag == "path":
        d = a.get("d")
        if not d:
            return None, None, "unparseable_path"
        parsed = path_points(d)
        if parsed is None or not parsed[0]:
            return None, None, "unparseable_path"
        return (parsed[0], parsed[1], None)
    return None, None, "not_a_primitive"


def hidden(node):
    if node.attrs.get("display", "").strip() == "none":
        return True
    style = node.attrs.get("style", "") or ""
    if re.search(r"display\s*:\s*none", style, re.I):
        return True
    if node.attrs.get("visibility", "").strip() == "hidden":
        return True
    return False


def scan_viewport(svg, census, findings, rel, tol, max_examples):
    """Scan one <svg> root (its own viewBox = its own viewport)."""
    vb = parse_viewbox(svg.attrs.get("viewbox") or svg.attrs.get("viewBox"))
    census["svg_roots"] += 1
    if vb is None:
        raw = svg.attrs.get("viewbox") or svg.attrs.get("viewBox")
        if raw is None:
            census["viewbox_missing"] += 1
        else:
            census["viewbox_unparseable"] += 1
        return
    vx, vy, vw, vh = vb
    x1, y1, x2, y2 = vx, vy, vx + vw, vy + vh
    if vx or vy:
        census["origin_nonzero"] += 1

    def note(kind, law, node, detail):
        if len(findings) < max_examples or kind == "f":
            findings.append({
                "kind": kind, "law": law, "file": rel, "line": node.line,
                "tag": node.tag, "detail": detail,
            })

    if vx or vy:
        note("a", "A2", svg, f"viewBox origin {vx} {vy} is not 0 0")
    if (svg.attrs.get("overflow") or "").strip().lower() == "visible":
        census["overflow_visible"] += 1
        return

    def walk(node, ops, clipped):
        for kid in node.kids:
            tag = kid.tag
            if tag in SKIP_SUBTREE:
                census["subtree_skipped"] += 1
                continue
            if tag == "svg":
                census["nested_svg"] += 1
                scan_viewport(kid, census, findings, rel, tol, max_examples)
                continue
            if tag == "use":
                census["use_skipped"] += 1
                continue
            if hidden(kid):
                census["hidden_skipped"] += 1
                continue
            own = parse_transform(kid.attrs.get("transform"))
            if own is None:
                census["transform_unparseable"] += 1
                continue
            local = list(reversed(own)) + ops
            # A clip-path on this element or ANY ancestor is an explicit,
            # authored cropping decision (matplotlib axes clip, art-directed
            # masks). The renderer crops to the clip region, so geometry
            # beyond the viewBox is not silently lost -- it is deliberately
            # trimmed. Census'd, never gated.
            cp = kid.attrs.get("clip-path") or ""
            kid_clipped = clipped or bool(re.match(r"\s*url\(", cp))
            if tag in PRIMITIVES:
                census["primitives"] += 1
                hard, soft, reason = primitive_points(kid)
                if reason:
                    census[reason] = census.get(reason, 0) + 1
                else:
                    hp = chain_apply(local, hard)
                    b = box_of(hp)
                    outside = (b[0] < x1 - tol or b[1] < y1 - tol
                               or b[2] > x2 + tol or b[3] > y2 + tol)
                    # fully outside = the box never touches the viewBox
                    fully_outside = (b[2] < x1 - tol or b[3] < y1 - tol
                                     or b[0] > x2 + tol or b[1] > y2 + tol)
                    detail = (f"bbox [{b[0]:.2f},{b[1]:.2f},{b[2]:.2f},"
                              f"{b[3]:.2f}] vs viewBox [{x1},{y1},{x2},{y2}]")
                    if kid_clipped and outside:
                        census["clip_path_intentional"] += 1
                    elif tag == "text" and outside:
                        note("f", "C2", kid, detail)
                    elif fully_outside:
                        note("f", "C3", kid, detail)
                    elif outside:
                        note("f", "C1", kid, detail)
                    elif soft:
                        sp = chain_apply(local, soft)
                        sb = box_of(sp)
                        if (sb[0] < x1 - tol or sb[1] < y1 - tol
                                or sb[2] > x2 + tol or sb[3] > y2 + tol):
                            note("a", "A1", kid,
                                 "curve control hull crosses the viewBox")
            walk(kid, local, kid_clipped)

    walk(svg, [], False)


def scan_file(path, rel, census, findings, tol, max_examples):
    try:
        with open(path, "rb") as fh:
            raw = fh.read()
    except OSError:
        census["unreadable"] += 1
        return
    text = raw.decode("utf-8", "replace")
    census["files"] += 1
    builder = TreeBuilder()
    try:
        builder.feed(text)
        builder.close()
    except Exception:  # malformed markup: report nothing, count it
        census["parse_failed"] += 1
        return

    def walk(node):
        for kid in node.kids:
            if kid.tag == "svg":
                scan_viewport(kid, census, findings, rel, tol, max_examples)
            walk(kid)

    walk(builder.root)


def collect(root, globs, excludes):
    out = []
    for base, _dirs, names in os.walk(root):
        for name in sorted(names):
            if not any(name.endswith(g) for g in globs):
                continue
            full = os.path.join(base, name)
            rel = os.path.relpath(full, root)
            if any(ex and ex in rel for ex in excludes):
                continue
            out.append((full, rel))
    return sorted(out, key=lambda p: p[1])


def render_md(rep):
    lines = ["# SVG viewBox clip audit", "",
             f"schema `{rep['schema']}` · roots {rep['roots']} · "
             f"tol {rep['tol']}", "",
             "| law | kind | count |", "|---|---|---|"]
    for law in ("C1", "C2", "C3", "A1", "A2"):
        n = sum(1 for f in rep["findings"] if f["law"] == law)
        kind = "error" if law.startswith("C") else "advisory"
        lines.append(f"| {law} | {kind} | {n} |")
    lines += ["", "## census", ""]
    for key in sorted(rep["census"]):
        lines.append(f"- `{key}`: {rep['census'][key]}")
    lines += ["", "## findings", ""]
    for f in rep["findings"][:rep["max_examples"]]:
        lines.append(f"- **{f['law']}** `{f['file']}:{f['line']}` "
                     f"<{f['tag']}> — {f['detail']}")
    return "\n".join(lines) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="port_svg_viewbox_clip_cli.py",
        description="Validate drawn SVG geometry against the declared viewBox.")
    ap.add_argument("--root", action="append", default=None)
    ap.add_argument("--glob", action="append", default=None)
    ap.add_argument("--exclude", action="append", default=[])
    ap.add_argument("--tol", type=float, default=0.5)
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--max-examples", type=int, default=200)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--json-out")
    ap.add_argument("--md-out")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    roots = args.root or ["site"]
    globs = args.glob or [".html", ".svg"]
    if args.tol < 0:
        print("input law: --tol must be >= 0", file=sys.stderr)
        return 2
    census = {"files": 0, "svg_roots": 0, "primitives": 0,
              "viewbox_missing": 0, "viewbox_unparseable": 0,
              "origin_nonzero": 0, "subtree_skipped": 0, "nested_svg": 0,
              "use_skipped": 0, "hidden_skipped": 0,
              "transform_unparseable": 0, "relative_or_unparseable": 0,
              "negative_extent": 0, "unparseable_points": 0,
              "unparseable_path": 0, "unreadable": 0, "parse_failed": 0,
              "clip_path_intentional": 0, "overflow_visible": 0}
    findings = []
    for root in roots:
        if not os.path.isdir(root):
            print(f"input law: root not a directory: {root}", file=sys.stderr)
            return 2
        for full, rel in collect(root, globs, args.exclude):
            scan_file(full, rel, census, findings, args.tol,
                      args.max_examples)
    if not census["files"]:
        print("input law: no matching files", file=sys.stderr)
        return 2

    errors = [f for f in findings if f["kind"] == "f"]
    advisories = [f for f in findings if f["kind"] == "a"]
    rep = {
        "schema": SCHEMA, "roots": roots, "tol": args.tol,
        "max_examples": args.max_examples, "census": census,
        "findings": findings, "errors": len(errors),
        "advisories": len(advisories),
    }
    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as fh:
            json.dump(rep, fh, indent=2, sort_keys=True)
            fh.write("\n")
    if args.md_out:
        with open(args.md_out, "w", encoding="utf-8") as fh:
            fh.write(render_md(rep))
    if args.json:
        print(json.dumps(rep, indent=2, sort_keys=True))
    elif not args.quiet:
        totals = {law: sum(1 for f in findings if f["law"] == law)
                  for law in ("C1", "C2", "C3", "A1", "A2")}
        print(f"svg-viewbox-clip: files={census['files']} "
              f"roots={census['svg_roots']} prims={census['primitives']} "
              f"C1={totals['C1']} C2={totals['C2']} C3={totals['C3']} "
              f"A1={totals['A1']} A2={totals['A2']} "
              f"errors={len(errors)} advisories={len(advisories)}")
        for f in findings[:args.max_examples]:
            print(f"  {f['law']} {f['file']}:{f['line']} <{f['tag']}> "
                  f"{f['detail']}")
    rc = 1 if errors else 0
    if args.strict and advisories:
        rc = 1
    return rc


if __name__ == "__main__":
    sys.exit(main())
