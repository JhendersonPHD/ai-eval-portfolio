#!/usr/bin/env python3
"""mm2_svg_view_r19.py - standalone-SVG viewBox validator (wave 577).

Pure stdlib, offline, deterministic, no clock, no pixels. Grades ONE question
the inline-SVG incumbent (mm2_svg_viewbox_chk.py, wave 551) cannot: a
standalone ``.svg`` FILE shipped as a chart asset - does its OUTER root
``<svg>`` element carry an explicit ``viewBox`` whose four numbers are finite
and whose extent is non-zero, and does the drawing's own geometry stay inside
that box (so browsers and OG-image renderers do not clip the chart)?

Why this is not a duplicate of wave 551: that module grades inline ``<svg>``
markup inside HTML for grammar + ratio agreement (VB01-VB09) and has no CLI;
this one is the FILE gate - a directory of chart assets, exit codes for CI,
plus the clipping axis (drawn coordinates escaping the declared box), which
no incumbent measures.

Spec basis (fetched live 2027-01-01 via search_hub, W3C SVG 2):
  * SVG 2 coords - a viewBox is "a list of four numbers"; negative width or
    height "is an error: the viewBox attribute is invalid and must be treated
    as if it had not been specified" (silent no-scale); zero width or height
    "disables rendering of the element". Zero and negative are TWO different
    failures. Python float() maps "1e400"/"inf" to inf and "nan" to nan -
    both non-finite and rejected here; "1e-400" underflows to 0.0, which the
    zero-extent law then catches. A number token with a unit suffix ("100px")
    is not a number and is malformed.
  * SVG 2 rendering - an <svg> with no viewBox has no user-to-viewport scale:
    width/height are honoured literally, and a chart authored at, say,
    960x540 user units renders cropped inside any 760x440 card. The explicit
    viewBox is what makes the asset scale; for a FILE asset there is no
    surrounding CSS to rescue it, so absence is an error, not a warning.

Laws (schema ``l3-portfolio/mm2-svg-view-r19/v1``):

  VR01_missing_viewbox      error   file has no root <svg> at all, or the
                                    root svg declares no viewBox
  VR02_malformed_list       error   viewBox is not exactly four bare number
                                    tokens (units, empty, wrong count)
  VR03_nonfinite            error   any of the four numbers is inf or nan
                                    ("1e400", "inf", "nan" spellings)
  VR04_zero_extent          error   viewBox width or height == 0 (includes
                                    1e-400 underflow): rendering disabled
  VR05_negative_extent      error   viewBox width or height < 0: attribute
                                    invalid, treated as ABSENT - the asset
                                    silently renders unscaled/cropped
  VR06_extreme_extent       error   an extent outside [--min-extent,
                                    --max-extent]: at 1e9 the 16.16-grade
                                    raster pipeline and float32 browser
                                    matrices lose the geometry entirely
  VR07_aspect_out_of_band   warning declared root width/height ATTRIBUTES
                                    disagree with the viewBox aspect beyond
                                    --tol (meet-letterbox / slice-crop either
                                    way; chart axis labels are the usual
                                    first casualty)
  VR08_content_out_of_box   warning a drawable coordinate (rect/circle/
                                    ellipse/line/polygon/polyline/path M-L-
                                    H-V/text/image anchor) lies outside the
                                    viewBox by more than --tol of the extent:
                                    content is clipped by the viewport

Nested ``<svg>`` elements inside the file are graded for VR02-VR06 only
(their own box must also be sane); VR01/VR07 apply to the ROOT element only.

CLI:
    mm2_svg_view_r19.py PATH... [--tol 0.02] [--min-extent 0.001]
                        [--max-extent 10000000] [--json] [--quiet] [--strict]
PATHs are .svg files or directories (walked for ``*.svg``, sorted). Exit 0
no findings, 1 error findings (or warnings under --strict), 2 refusal (bad
flags, banned root, missing path, a PATH that is neither a file nor a dir).
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
from typing import Any, Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/mm2-svg-view-r19/v1"
TOOL = "mm2_svg_view_r19.py"
DEFAULT_TOL = 0.02
DEFAULT_MIN_EXTENT = 0.001
DEFAULT_MAX_EXTENT = 10_000_000.0

VR_MISSING = "VR01_missing_viewbox"
VR_MALFORMED = "VR02_malformed_list"
VR_NONFINITE = "VR03_nonfinite"
VR_ZERO = "VR04_zero_extent"
VR_NEGATIVE = "VR05_negative_extent"
VR_EXTREME = "VR06_extreme_extent"
VR_ASPECT = "VR07_aspect_out_of_band"
VR_CLIP = "VR08_content_out_of_box"

ERROR_LAWS = frozenset({VR_MISSING, VR_MALFORMED, VR_NONFINITE, VR_ZERO,
                        VR_NEGATIVE, VR_EXTREME})

BANNED_ROOTS = frozenset({"/", "/etc", "/usr", "/var", "/boot", "/sys",
                          "/dev", "/proc", "/root", "/home", "/bin", "/sbin",
                          "/lib", "/opt", "/srv", "/tmp"})

_ATTR_RE = re.compile(
    r"""([a-zA-Z_:][-a-zA-Z0-9_:.]*)\s*=\s*("([^"]*)"|'([^']*)')""")
_NUM_RE = re.compile(r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")
_SVG_OPEN_RE = re.compile(r"<svg\b[^>]*>", re.IGNORECASE)
_SVG_CLOSE_RE = re.compile(r"</svg\s*>", re.IGNORECASE)


def _attrs(tag: str) -> Dict[str, str]:
    """Attribute map of one opening tag; lower-cased names, last wins."""
    out: Dict[str, str] = {}
    for m in _ATTR_RE.finditer(tag):
        val = m.group(3) if m.group(3) is not None else (m.group(4) or "")
        out[m.group(1).lower()] = val
    return out


def _line_of(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def _split_numbers(raw: str) -> Optional[List[str]]:
    """Split a viewBox value into number tokens. SVG 2: whitespace and/or
    comma separated. A token that is not a bare number (has a unit suffix or
    junk) makes the whole list malformed. Returns None when malformed."""
    cleaned = raw.replace(",", " ")
    toks = cleaned.split()
    if not toks:
        return None
    for t in toks:
        if not _NUM_RE.fullmatch(t):
            return None
    return toks


def parse_viewbox(raw: str) -> Tuple[Optional[List[float]], Optional[str]]:
    """Return (numbers, None) or (None, reason) for malformed/non-finite.
    reason is 'malformed' | 'nonfinite'."""
    toks = _split_numbers(raw)
    if toks is None or len(toks) != 4:
        return None, "malformed"
    nums = [float(t) for t in toks]
    if not all(math.isfinite(v) for v in nums):
        return None, "nonfinite"
    return nums, None


def root_svg_tags(text: str) -> List[Tuple[int, str]]:
    """Opening tags of ROOT-level <svg> elements in document order. Tracks
    <svg>/</svg> depth so nested svgs are excluded; self-closing root
    (``<svg .../>``) counts as a root with no children."""
    roots: List[Tuple[int, str]] = []
    depth = 0
    pos = 0
    n = len(text)
    while pos < n:
        m_open = _SVG_OPEN_RE.search(text, pos)
        m_close = _SVG_CLOSE_RE.search(text, pos)
        if m_open is None and m_close is None:
            break
        if m_close is not None and (m_open is None or m_close.start() <
                                    m_open.start()):
            depth = max(0, depth - 1)
            pos = m_close.end()
            continue
        assert m_open is not None
        tag = m_open.group(0)
        if depth == 0:
            roots.append((m_open.start(), tag))
        if not tag.rstrip().endswith("/>"):
            depth += 1
        pos = m_open.end()
    return roots


def all_svg_tags(text: str) -> List[Tuple[int, str]]:
    """Every <svg> opening tag with its offset (root and nested)."""
    return [(m.start(), m.group(0)) for m in _SVG_OPEN_RE.finditer(text)]


# ---------- drawable-coordinate scan (VR08) ----------

_ANCHOR_ELEMS = {
    "rect": ("x", "y"),
    "image": ("x", "y"),
    "text": ("x", "y"),
    "tspan": (),          # x on tspan is a list; skip (font metrics guess)
    "use": ("x", "y"),
}


def _elem_points(tag: str, name: str) -> List[Tuple[float, float]]:
    a = _attrs(tag)
    pts: List[Tuple[float, float]] = []
    if name in ("circle", "ellipse"):
        cx = a.get("cx"); cy = a.get("cy")
        if cx is not None and cy is not None:
            try:
                pts.append((float(cx), float(cy)))
            except ValueError:
                pass
        return pts
    if name == "line":
        for pair in (("x1", "y1"), ("x2", "y2")):
            x = a.get(pair[0]); y = a.get(pair[1])
            if x is not None and y is not None:
                try:
                    pts.append((float(x), float(y)))
                except ValueError:
                    pass
        return pts
    if name in ("polygon", "polyline"):
        nums = a.get("points", "")
        toks = _NUM_RE.findall(nums)
        it = iter(toks)
        for x in it:
            y = next(it, None)
            if y is None:
                break
            pts.append((float(x), float(y)))
        return pts
    if name == "path":
        # absolute M/L/H/V only - relative commands and curves need the pen
        # state chain; a chart path's move-to is enough for the clip axis.
        d = a.get("d", "")
        for m in re.finditer(r"([MLHVmlhv])\s*((?:[-+0-9.eE][^MLHVCSQTAZmlhvcsqtaZ]*)*)",
                             d):
            cmd, body = m.group(1), m.group(2)
            toks = [float(t) for t in _NUM_RE.findall(body)]
            if not toks:
                continue
            if cmd == "M" or cmd == "L":
                it = iter(toks)
                for x in it:
                    y = next(it, None)
                    if y is None:
                        break
                    pts.append((x, y))
            elif cmd == "H":
                pts.extend((t, float("nan")) for t in toks)
            elif cmd == "V":
                pts.extend((float("nan"), t) for t in toks)
            # lowercase (relative): cannot anchor without pen state - skip
        return pts
    if name in _ANCHOR_ELEMS:
        keys = _ANCHOR_ELEMS[name]
        if len(keys) == 2:
            x = a.get(keys[0]); y = a.get(keys[1])
            if x is not None and y is not None:
                try:
                    pts.append((float(x), float(y)))
                except ValueError:
                    pass
        return pts
    return pts


_DRAWABLE_RE = re.compile(
    r"<(rect|circle|ellipse|line|polygon|polyline|path|text|image|use)\b"
    r"[^>]*>", re.IGNORECASE)


def drawable_points(text: str) -> List[Tuple[float, float]]:
    """Anchors of drawable elements. Two classes of subtree are cut:
    NESTED <svg> (its child viewport owns those coordinates) and template
    containers defs/symbol/clipPath/mask/marker/pattern (their geometry
    paints only through <use>/references, whose x-y offsets this point
    model does not track - grading raw coordinates would blame a
    translated template for escaping the box; verified live on this
    repo's matplotlib exports, which draw a defs path at y=175299.6
    through <use y=592.1> inside a clip-path group). Root-level drawable
    content stays."""
    pts: List[Tuple[float, float]] = []
    cut_spans: List[Tuple[int, int]] = []
    for tpl in ("defs", "symbol", "clipPath", "mask", "marker", "pattern"):
        pat_open = re.compile(r"<" + tpl + r"\b[^>]*?(/?)>", re.I)
        pat_close = re.compile(r"</" + tpl + r"\s*>", re.I)
        tpl_stack: List[int] = []
        pos = 0
        while pos < len(text):
            mo = pat_open.search(text, pos)
            mc = pat_close.search(text, pos)
            if mo is None and mc is None:
                break
            if mc is not None and (mo is None or mc.start() < mo.start()):
                if tpl_stack:
                    cut_spans.append((tpl_stack.pop(), mc.end()))
                pos = mc.end()
                continue
            assert mo is not None
            if not mo.group(0).rstrip().endswith("/>"):
                tpl_stack.append(mo.start())
            pos = mo.end()
        for s in tpl_stack:            # unclosed template: cut to EOF
            cut_spans.append((s, len(text)))
    # Elements carrying clip-path / mask author-declare that their content
    # is cut on purpose (every matplotlib export runs the plot through
    # <g clip-path="url(#...)"> and lets line vertices run to y=1e5). A
    # coordinate inside a guarded subtree is not a claim about the box.
    guard_re = re.compile(r"<(/?)([a-zA-Z][\w:-]*)([^>]*?)(/?)>", re.I)
    gstack: List[Tuple[str, int, bool]] = []
    for gm in guard_re.finditer(text):
        closing, gname, gattrs, sc = (gm.group(1).lower(),
                                      gm.group(2).lower(), gm.group(3),
                                      gm.group(4))
        low = gattrs.lower()
        guarded = ("clip-path" in low or "mask=" in low or "mask:" in low)
        if closing:
            for gi in range(len(gstack) - 1, -1, -1):
                if gstack[gi][0] == gname:
                    nm, st, gd = gstack.pop(gi)
                    if gd:
                        cut_spans.append((st, gm.end()))
                    break
        else:
            if guarded and sc:
                cut_spans.append((gm.start(), gm.end()))
            elif not sc:
                gstack.append((gname, gm.start(), guarded))
    # spans of nested svg subtrees: open when depth is already >= 1, close
    # when depth drops back to 1 (the root's own open/close never cut)
    open_stack: List[int] = []
    depth = 0
    pos = 0
    n = len(text)
    while pos < n:
        m_open = _SVG_OPEN_RE.search(text, pos)
        m_close = _SVG_CLOSE_RE.search(text, pos)
        if m_open is None and m_close is None:
            break
        if m_close is not None and (m_open is None or
                                    m_close.start() < m_open.start()):
            if depth >= 2 and open_stack:
                start = open_stack.pop()
                cut_spans.append((start, m_close.end()))
            depth = max(0, depth - 1)
            pos = m_close.end()
            continue
        assert m_open is not None
        tag = m_open.group(0)
        if tag.rstrip().endswith("/>"):
            if depth >= 1:                      # nested self-closing
                cut_spans.append((m_open.start(), m_open.end()))
        else:
            depth += 1
            if depth >= 2:
                open_stack.append(m_open.start())
        pos = m_open.end()
    # walk only regions outside nested subtrees
    regions: List[Tuple[int, int]] = []
    cur = 0
    for s, e in sorted(cut_spans):
        if s > cur:
            regions.append((cur, s))
        cur = max(cur, e)
    if cur < n:
        regions.append((cur, n))
    for s, e in regions:
        for m in _DRAWABLE_RE.finditer(text, s, e):
            pts.extend(_elem_points(m.group(0), m.group(1).lower()))
    return pts


# ---------- core grading ----------

class Audit:
    def __init__(self, tol: float, min_extent: float, max_extent: float):
        self.tol = tol
        self.min_extent = min_extent
        self.max_extent = max_extent
        self.findings: List[Dict[str, Any]] = []
        self.files = 0
        self.roots_with_viewbox = 0
        self.nested_checked = 0
        self.points_checked = 0

    def add(self, law: str, path: str, line: int, detail: str) -> None:
        self.findings.append({
            "law": law,
            "severity": "error" if law in ERROR_LAWS else "warning",
            "file": os.path.basename(path),
            "path": path,
            "line": line,
            "detail": detail,
        })


def _grade_box(a: Audit, path: str, line: int, raw: Optional[str],
               who: str) -> Optional[List[float]]:
    """Grade viewBox presence/grammar/extent of one <svg> tag. Returns the
    four numbers when they are usable for geometry, else None."""
    if raw is None:
        a.add(VR_MISSING, path, line,
              f"{who} declares no viewBox: a standalone asset cannot scale "
              "into a card and renders cropped at native size")
        return None
    nums, reason = parse_viewbox(raw)
    if reason == "malformed":
        a.add(VR_MALFORMED, path, line,
              f'{who} viewBox="{raw}" is not four bare number tokens '
              "(SVG 2: whitespace/comma separated, no units)")
        return None
    if reason == "nonfinite":
        a.add(VR_NONFINITE, path, line,
              f'{who} viewBox="{raw}" contains a non-finite number '
              "(inf/nan spelling or overflow like 1e400)")
        return None
    assert nums is not None
    x, y, w, h = nums
    bad = False
    if w == 0.0 or h == 0.0:
        a.add(VR_ZERO, path, line,
              f"{who} viewBox extent zero (w={w:g}, h={h:g}): the element is "
              "not rendered at all (SVG 2: zero disables rendering)")
        bad = True
    if w < 0.0 or h < 0.0:
        a.add(VR_NEGATIVE, path, line,
              f"{who} viewBox extent negative (w={w:g}, h={h:g}): attribute "
              "invalid, treated as absent -> renders unscaled/cropped")
        bad = True
    for name, v in (("width", w), ("height", h)):
        if v > a.max_extent:
            a.add(VR_EXTREME, path, line,
                  f"{who} viewBox {name} {v:g} exceeds --max-extent "
                  f"{a.max_extent:g}: float32 viewport matrices lose the "
                  "geometry")
            bad = True
        elif 0 < v < a.min_extent:
            a.add(VR_EXTREME, path, line,
                  f"{who} viewBox {name} {v:g} below --min-extent "
                  f"{a.min_extent:g}: sub-pixel canvas, nothing renders")
            bad = True
    if bad:
        return None
    return nums


def check_svg_text(text: str, path: str, a: Audit) -> None:
    a.files += 1
    roots = root_svg_tags(text)
    if not roots:
        a.add(VR_MISSING, path, 1,
              "file contains no <svg> root element (not a valid SVG asset)")
        return
    root_pos, root_tag = roots[0]
    line = _line_of(text, root_pos)
    ra = _attrs(root_tag)
    nums = _grade_box(a, path, line, ra.get("viewbox"), "root <svg>")
    if nums is not None:
        a.roots_with_viewbox += 1
    # nested svgs: grammar only
    for pos, tag in all_svg_tags(text):
        if pos == root_pos:
            continue
        attrs = _attrs(tag)
        if "viewbox" not in attrs and "width" not in attrs and \
                "height" not in attrs:
            continue  # nested with nothing declared: parent's viewport wins
        a.nested_checked += 1
        _grade_box(a, path, _line_of(text, pos), attrs.get("viewbox"),
                   "nested <svg>")
    if nums is None:
        return
    _x0, _y0, w, h = nums
    # VR07: declared root attributes vs viewBox aspect
    aw = ra.get("width"); ah = ra.get("height")
    if aw and ah:
        mw = _NUM_RE.match(aw)
        mh = _NUM_RE.match(ah)
        dw = float(mw.group(0)) if mw else float("nan")
        dh = float(mh.group(0)) if mh else float("nan")
        if math.isfinite(dw) and math.isfinite(dh) and dw > 0 and dh > 0:
            declared = dw / dh
            actual = w / h
            if abs(declared - actual) > a.tol * max(actual, 1e-9) * max(
                    1.0, actual):
                a.add(VR_ASPECT, path, line,
                      f"declared {dw:g}x{dh:g} aspect {declared:.4f} "
                      f"disagrees with viewBox {w:g}x{h:g} aspect "
                      f"{actual:.4f} beyond tol {a.tol:g}: meet letterboxes "
                      "or slice crops the chart")
    # VR08: drawing coordinates inside the box
    pad_x = a.tol * w
    pad_y = a.tol * h
    lo_x, hi_x = _x0 - pad_x, _x0 + w + pad_x
    lo_y, hi_y = _y0 - pad_y, _y0 + h + pad_y
    escaped: List[str] = []
    for (px, py) in drawable_points(text):
        if math.isnan(px) and math.isnan(py):
            continue
        a.points_checked += 1
        outx = (not math.isnan(px)) and (px < lo_x or px > hi_x)
        outy = (not math.isnan(py)) and (py < lo_y or py > hi_y)
        if outx or outy:
            escaped.append(f"({px:g},{py:g})")
            if len(escaped) >= 4:
                break
    if escaped:
        a.add(VR_CLIP, path, line,
              f"drawing coordinates outside viewBox [{_x0:g},{_y0:g} "
              f"{w:g}x{h:g}] (+-{a.tol:g} tol): "
              + ", ".join(escaped) + " clipped by the viewport")


def svg_files_in(path: str) -> List[str]:
    if os.path.isfile(path):
        return [path]
    out: List[str] = []
    for dirpath, dirnames, filenames in os.walk(path):
        dirnames.sort()
        for fn in sorted(filenames):
            if fn.lower().endswith(".svg"):
                out.append(os.path.join(dirpath, fn))
    return out


def audit_paths(paths: List[str], tol: float, min_extent: float,
                max_extent: float) -> Tuple[Audit, Optional[str]]:
    a = Audit(tol, min_extent, max_extent)
    for p in paths:
        if os.path.abspath(p) in BANNED_ROOTS:
            return a, f"refusing banned root: {p}"
        if not os.path.exists(p):
            return a, f"path does not exist: {p}"
        if os.path.isdir(p):
            if os.path.abspath(p) in BANNED_ROOTS:
                return a, f"refusing banned root: {p}"
        for f in svg_files_in(p):
            try:
                text = open(f, "r", encoding="utf-8",
                            errors="replace").read()
            except OSError as e:
                return a, f"cannot read {f}: {e}"
            check_svg_text(text, f, a)
    return a, None


def summary(a: Audit, mode: str) -> Dict[str, Any]:
    by_law: Dict[str, int] = {}
    errors = 0
    warnings = 0
    for f in a.findings:
        by_law[f["law"]] = by_law.get(f["law"], 0) + 1
        if f["severity"] == "error":
            errors += 1
        else:
            warnings += 1
    return {
        "schema": SCHEMA,
        "tool": TOOL,
        "mode": mode,
        "tol": a.tol,
        "min_extent": a.min_extent,
        "max_extent": a.max_extent,
        "files": a.files,
        "roots_with_viewbox": a.roots_with_viewbox,
        "nested_checked": a.nested_checked,
        "points_checked": a.points_checked,
        "by_law": by_law,
        "errors": errors,
        "warnings": warnings,
        "clean": errors == 0 and warnings == 0,
    }


def to_json(a: Audit, mode: str) -> str:
    s = summary(a, mode)
    payload = dict(s)
    payload["findings"] = a.findings
    return json.dumps(payload, indent=1, ensure_ascii=True)


def render_md(a: Audit, mode: str) -> str:
    s = summary(a, mode)
    out = [f"# SVG ViewBox Validator ({SCHEMA})", ""]
    out.append(f"- mode `{mode}`, tol `{s['tol']:g}`, extent band "
               f"`[{s['min_extent']:g}, {s['max_extent']:g}]`")
    out.append(f"- files `{s['files']}`, roots with viewBox "
               f"`{s['roots_with_viewbox']}`, nested checked "
               f"`{s['nested_checked']}`, drawable anchors probed "
               f"`{s['points_checked']}`")
    if not a.findings:
        out.append("- findings: **none** (every standalone svg carries an "
                   "explicit finite non-zero viewBox and stays inside it)")
        return "\n".join(out) + "\n"
    out.append(f"- findings: **{s['errors']} error(s), "
               f"{s['warnings']} warning(s)** by law: "
               + ", ".join(f"{k}={v}" for k, v in
                           sorted(s["by_law"].items())))
    out.append("")
    out.append("| file | line | law | detail |")
    out.append("|---|---|---|---|")
    for f in sorted(a.findings,
                    key=lambda r: (r["severity"] != "error", r["file"],
                                   r["line"])):
        out.append(f"| {f['file']} | {f['line']} | {f['law']} "
                   f"| {f['detail']} |")
    return "\n".join(out) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog=TOOL, description="standalone-SVG viewBox validator")
    ap.add_argument("paths", nargs="+",
                    help=".svg files or directories of them")
    ap.add_argument("--tol", type=float, default=DEFAULT_TOL,
                    help=f"aspect/content tolerance (default "
                         f"{DEFAULT_TOL:g})")
    ap.add_argument("--min-extent", type=float, default=DEFAULT_MIN_EXTENT)
    ap.add_argument("--max-extent", type=float, default=DEFAULT_MAX_EXTENT)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--strict", action="store_true",
                    help="warnings also fail the run")
    args = ap.parse_args(argv)
    if not (0.0 < args.tol < 1.0):
        print(f"{TOOL}: --tol must be in (0,1), got {args.tol:g}",
              file=sys.stderr)
        return 2
    if not (0.0 < args.min_extent < args.max_extent):
        print(f"{TOOL}: need 0 < --min-extent < --max-extent",
              file=sys.stderr)
        return 2
    for p in args.paths:
        if os.path.abspath(p) in BANNED_ROOTS:
            print(f"{TOOL}: refusing banned root {p}", file=sys.stderr)
            return 2
        if not os.path.exists(p):
            print(f"{TOOL}: path does not exist: {p}", file=sys.stderr)
            return 2
    mode = "paths" if all(os.path.isfile(p) for p in args.paths) else "root"
    audit, refusal = audit_paths(args.paths, args.tol, args.min_extent,
                                 args.max_extent)
    if refusal:
        print(f"{TOOL}: {refusal}", file=sys.stderr)
        return 2
    if args.json:
        print(to_json(audit, mode))
    elif not args.quiet:
        sys.stdout.write(render_md(audit, mode))
    elif not audit.findings:
        pass
    s = summary(audit, mode)
    if s["errors"]:
        return 1
    if args.strict and s["warnings"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
