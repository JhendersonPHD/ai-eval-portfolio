#!/usr/bin/env python3
"""svg_viewbox_chk_cli.py -- SVG viewBox SCALE, finite-bound and title/desc audit.

Schema ``l3-portfolio/svg-viewbox-scale/v1``. Read-only, stdlib-only, offline,
deterministic: no clock, no network, no pixels, no writes except the report
flags.

WHY THIS AXIS IS UNOWNED (measured by execution 2027-01-01, not asserted)
------------------------------------------------------------------------
Eleven SVG auditors ship in this repo. Every one of them compares RATIOS --
does the viewBox ratio agree with the box ratio, does drawn geometry fit the
viewBox rect, does the resolved CSS box match. None of them asks what the
transform MAGNITUDE does to the content, and none of them rejects a
non-finite bound. Both were proven by running the incumbents against a
13-file probe corpus:

* ``scripts/check_svg_viewbox_budget.py`` -- V1/V2 viewBox validity + byte
  budget. It accepted ``viewBox="0 0 1e400 1e400"`` (both extents parse to
  ``inf``) as a VALID viewBox and exited 0 on it.
* ``tools/check_svg_viewbox_aspect_ratio.py`` -- records the same file under
  the census key ``viewbox_not_comparable`` and exits **rc 0**. A census row
  is not a law.
* ``scripts/portfolio_svg_viewbox_audit_cli.py``, ``scripts/
  port_svg_viewbox_clip_cli.py`` and ``scripts/svg_viewbox_title_host_cli.py``
  -- all rc 0 on it.
* ``tools/svg_a11y_check.py`` is the only incumbent that rejects ``1e400``,
  and it is a 175-line positional-argument helper with no schema id, no
  ``--root``, no JSON envelope and no exit-code contract. It is also WRONG
  about a legal value: it flags ``viewBox="  0,0,600,400  "`` as invalid,
  but MDN states the value is "a list of four numbers separated by whitespace
  and/or a comma" -- the comma form is spec-legal.

The second gap is the whole point of this tool. Every ratio auditor is silent
on ``viewBox="0 0 1000 200" width="240" height="48"`` because 1000/200 and
240/48 are both exactly 5. The transform is clean and the result is
unreadable: the effective scale is 0.24, so a ``font-size="10"`` label paints
at 2.4 px. Ratio agreement is necessary and nowhere near sufficient; the
magnitude is what a reader experiences.

THE SCALE
---------
For a root with a valid viewBox and an absolute width/height box, with
``sx = box_w_px / viewBox_w`` and ``sy = box_h_px / viewBox_h``:

    preserveAspectRatio="meet"  (initial) -> scale = min(sx, sy)
    preserveAspectRatio="slice"           -> scale = max(sx, sy)
    align="none"                          -> axes scale independently; the
                                             painted text size follows sy

per the SVG2 coordinate-system rules
(https://www.w3.org/TR/SVG2/coords.html#PreserveAspectRatioAttribute).
Units convert to CSS px first (``pt`` is 4/3 px, which is why 34 files in
this repo that declare ``width="878.4pt"`` against a matching viewBox render
at 1.3333x and not 1.0x). ``--display-width PX`` replaces the intrinsic box
with a real display width (the honest mode for a file consumed as
``<img src>``); no display height is known, so every PAR mode collapses to
``display_width / viewBox_w`` in that mode.

LAWS
----
ERROR (rc 1)
  S1 viewbox_missing            root has no ``viewBox``.
  S2 viewbox_nonfinite          a component parses to +-inf or NaN
                                (``1e400``, ``-1e400``). Spec-legal grammar,
                                unusable viewport.
  S3 viewbox_zero_extent        width or height is 0, including a value that
                                UNDERFLOWS to 0 (``1e-400``).
  S4 viewbox_negative_extent    width or height < 0. A negative extent is an
                                error per the viewBox definition.
  S5 viewbox_unparsable         not exactly four numbers, or a token outside
                                the SVG number grammar. Comma, space and mixed
                                separators are all ACCEPTED here.
  S6 root_not_svg               the file does not parse, or its root element
                                is not ``<svg>``.
  S7 text_below_legible_floor   smallest rendered text = ``font-size * scale``
                                is under ``--min-font-px`` (default 9.0).
  S8 hairline_stroke            smallest rendered ``stroke-width * scale`` is
                                under ``--min-stroke-px`` (default 0.5): a
                                sub-pixel stroke paints faint or not at all.

ADVISORY (rc 0 unless ``--strict-advisories``)
  A1 non_unit_scale             ``scale`` is not 1.0. The ``pt`` trap: the
                                author sized in user units, the browser
                                renders 4/3 larger.
  A2 box_unjudgeable            width/height is a percentage, ``em``/``rem``,
                                ``auto``, or absent, so no scale exists and
                                S7/S8 are skipped for that file.
  A3 extreme_aspect             ``max(w/h, h/w)`` over ``--max-aspect``
                                (default 100): a 10000x1 viewport is almost
                                always a typo, never a chart.
  A4 title_missing_or_empty     no non-empty ``<title>`` child of the root.
  A5 desc_missing_or_empty      no non-empty ``<desc>`` child of the root.
  A6 namespace_missing          root carries no SVG namespace, so the file
                                will not render when served as
                                ``image/svg+xml``.
  A7 root_title_not_first       the root ``<title>`` is not the first element
                                child, so it is not reliably the accessible
                                name.
  A8 aria_hidden_with_title     ``aria-hidden="true"`` on a root that still
                                ships a ``<title>``: dead accessible text.
  A9 font_size_unresolved       a ``<text>`` element has content but no
                                resolvable ``font-size``, so the S7 floor is
                                computed over the resolvable population only.

OVERLAP, STATED
---------------
``scripts/check_svg_charts.py`` already raises ``missing_desc`` /
``empty_desc`` / ``missing_title`` as ERRORS on standalone files, and
``scripts/svg_chart_a11y_binding_cli.py`` owns duplicate root titles.
A4/A5 are reported here as ADVISORIES so one scale run is self-contained;
they are deliberately not errors, so a repo gate that runs both tools does
not double-fail. ``tools/check_svg_desc_a11y.py`` owns ``<desc>``
reachability (``aria-describedby``) and ``scripts/svg_viewbox_title_host_cli.py``
owns a ``<title>`` inside ``<defs>``/``<clipPath>``; neither is re-judged here.

rc law: 0 clean (advisories allowed) / 1 errors, or advisories under
``--strict-advisories`` / 2 usage, unreadable input, or a banned tree.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

SCHEMA = "l3-portfolio/svg-viewbox-scale/v1"
VERSION = "1.0.0"

# Absolute CSS lengths. A bare number on width/height is user units == px.
UNIT_TO_PX = {
    "": 1.0,
    "px": 1.0,
    "pt": 4.0 / 3.0,
    "pc": 16.0,
    "in": 96.0,
    "cm": 96.0 / 2.54,
    "mm": 96.0 / 25.4,
    "q": 96.0 / 25.4 / 4.0,
}

DEFAULT_MIN_FONT_PX = 9.0
DEFAULT_MIN_STROKE_PX = 0.5
DEFAULT_MAX_ASPECT = 100.0
DEFAULT_TOL = 0.005
DEFAULT_MAX_BYTES = 4_000_000

# Refuse to descend into trees this tool must never read.
BANNED_TREES = ("ZWork", "Probate", "mnt/backup")

E_KINDS = ("S1", "S2", "S3", "S4", "S5", "S6", "S7", "S8")
A_KINDS = ("A1", "A2", "A3", "A4", "A5", "A6", "A7", "A8", "A9")

# SVG <number>: optional sign, digits with optional fraction, optional
# exponent. Deliberately excludes "inf"/"nan"/hex, which are not SVG numbers.
_NUM_RE = re.compile(r"^[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?$")
_LEN_RE = re.compile(
    r"^([+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)"
    r"(px|pt|pc|in|cm|mm|q|em|rem|ex|ch|vw|vh|%)?$",
    re.I,
)
_STYLE_BLOCK_RE = re.compile(r"<style\b[^>]*>(.*?)</style\s*>", re.I | re.S)
_CSS_RULE_RE = re.compile(r"([^{}]{1,200}?)\{([^{}]{0,2000}?)\}")
_DECL_RE = re.compile(r"([a-zA-Z-]+)\s*:\s*([^;]+)")
_COMMENT_RE = re.compile(r"<!--.*?-->", re.S)


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
def local(tag: str) -> str:
    """Namespace-stripped element name (``{ns}svg`` -> ``svg``)."""
    return tag.rsplit("}", 1)[-1]


def text_of(el: Optional[ET.Element]) -> str:
    """All text under an element, whitespace-collapsed."""
    if el is None:
        return ""
    return " ".join("".join(el.itertext()).split())


def split_viewbox(raw: str) -> List[str]:
    """Split on whitespace and/or commas -- both are spec-legal separators."""
    return [t for t in re.split(r"[\s,]+", raw.strip()) if t]


def par_mode(raw: Optional[str]) -> str:
    """Reduce preserveAspectRatio to the scale rule: meet | slice | none.

    Spec (SVG2 coords): with ``meet`` the larger of the two axis scales is
    set to the smaller (uniform fit); ``slice`` does the reverse; the
    ``none`` align stretches so each axis scales independently, and a text
    element's painted size follows the y axis. Absent or unparsable values
    are the initial ``xMidYMid meet``.
    """
    if not raw:
        return "meet"
    toks = raw.strip().lower().split()
    if not toks:
        return "meet"
    if toks[0] == "none":
        return "none"
    if len(toks) > 1 and toks[1] == "slice":
        return "slice"
    return "meet"


def _is_underflow(tok: str) -> bool:
    """True when a spec-legal number collapses to 0.0 (e.g. ``1e-400``).

    A literal zero (mantissa all zeros, any exponent) is not an underflow;
    a nonzero mantissa that rounds to 0.0 is.
    """
    try:
        if float(tok) != 0.0:
            return False
    except ValueError:
        return False
    mant = re.split(r"[eE]", tok, maxsplit=1)[0].lstrip("+-").replace(".", "")
    return any(c != "0" for c in mant)


class ViewBox:
    """Parsed viewBox with the failure reason retained, never raised."""

    __slots__ = ("raw", "nums", "error", "detail")

    def __init__(self, raw: Optional[str]) -> None:
        self.raw = raw
        self.nums: Optional[Tuple[float, float, float, float]] = None
        self.error: Optional[str] = None
        self.detail: str = ""
        if raw is None:
            self.error = "missing"
            self.detail = "root has no viewBox attribute"
            return
        toks = split_viewbox(raw)
        if len(toks) != 4:
            self.error = "unparsable"
            self.detail = f"{len(toks)} token(s) in viewBox={raw!r}, want 4"
            return
        bad = [t for t in toks if not _NUM_RE.match(t)]
        if bad:
            self.error = "unparsable"
            self.detail = f"token {bad[0]!r} is not an SVG number"
            return
        vals = tuple(float(t) for t in toks)
        if any(math.isnan(v) or math.isinf(v) for v in vals):
            which = [
                name
                for name, v in zip(("min-x", "min-y", "width", "height"), vals)
                if math.isnan(v) or math.isinf(v)
            ]
            self.error = "nonfinite"
            self.detail = (
                f"viewBox={raw!r} parses to a non-finite {', '.join(which)}; "
                "a browser cannot map an infinite viewport"
            )
            return
        if vals[2] == 0.0 or vals[3] == 0.0:
            self.error = "zero"
            idx = 2 if vals[2] == 0.0 else 3
            zeroed = "width" if idx == 2 else "height"
            under = " (underflow)" if _is_underflow(toks[idx]) else ""
            self.detail = (
                f"viewBox {zeroed} is 0{under}; a zero-extent viewport has no "
                "area to map"
            )
            return
        if vals[2] < 0 or vals[3] < 0:
            neg = "width" if vals[2] < 0 else "height"
            self.error = "negative"
            self.detail = (
                f"viewBox {neg} is {vals[2] if vals[2] < 0 else vals[3]!r}; "
                "a negative extent is an error"
            )
            return
        self.nums = vals  # type: ignore[assignment]

    @property
    def ok(self) -> bool:
        return self.nums is not None

    @property
    def aspect(self) -> Optional[float]:
        if not self.nums:
            return None
        _, _, w, h = self.nums
        if w <= 0 or h <= 0:
            return None
        return max(w / h, h / w)


def box_px(raw: Optional[str]) -> Tuple[Optional[float], str]:
    """(px value, reason). reason '' when the length is absolute."""
    if raw is None:
        return None, "absent"
    v = raw.strip()
    if not v:
        return None, "empty"
    m = _LEN_RE.match(v)
    if not m:
        return None, f"unrecognised length {raw!r}"
    unit = (m.group(2) or "").lower()
    if unit not in UNIT_TO_PX:
        return None, f"relative unit {unit!r}"
    try:
        num = float(m.group(1))
    except ValueError:  # pragma: no cover - grammar already constrains it
        return None, f"not a number: {raw!r}"
    if math.isnan(num) or math.isinf(num):
        return None, f"non-finite length {raw!r}"
    return num * UNIT_TO_PX[unit], ""


def css_rules(text: str) -> Dict[str, Dict[str, str]]:
    """Tiny deterministic CSS map: bare tag / .class / * selectors only.

    Anything with a combinator, comma, attribute or pseudo selector is
    ignored on purpose -- guessing a cascade is worse than not judging.
    """
    out: Dict[str, Dict[str, str]] = {}
    for block in _STYLE_BLOCK_RE.findall(text):
        body = _COMMENT_RE.sub(" ", block)
        for sel, decls in _CSS_RULE_RE.findall(body):
            sel = sel.strip()
            if not sel or any(c in sel for c in ",>+~[]:()"):
                continue
            props: Dict[str, str] = {}
            for name, val in _DECL_RE.findall(decls):
                props[name.strip().lower()] = val.strip()
            if not props:
                continue
            out.setdefault(sel, {}).update(props)
    return out


def decl_value(el: ET.Element, prop: str,
               rules: Dict[str, Dict[str, str]]) -> Optional[str]:
    """Attribute, then inline style, then a simple class/tag/universal rule."""
    attr = el.get(prop)
    if attr is not None and attr.strip():
        return attr.strip()
    style = el.get("style") or ""
    for name, val in _DECL_RE.findall(style):
        if name.strip().lower() == prop and val.strip():
            return val.strip()
    for cls in (el.get("class") or "").split():
        hit = rules.get("." + cls, {}).get(prop)
        if hit:
            return hit
    hit = rules.get(local(el.tag), {}).get(prop)
    if hit:
        return hit
    return rules.get("*", {}).get(prop)


def numeric_len(raw: Optional[str]) -> Optional[float]:
    """A user-unit length from an attribute/CSS value, or None."""
    if raw is None:
        return None
    m = _LEN_RE.match(raw.strip())
    if not m:
        return None
    unit = (m.group(2) or "").lower()
    if unit not in UNIT_TO_PX:
        return None
    try:
        v = float(m.group(1))
    except ValueError:  # pragma: no cover
        return None
    if math.isnan(v) or math.isinf(v):
        return None
    return v * UNIT_TO_PX[unit]


def collect_lengths(root: ET.Element, text: str,
                    prop: str) -> Tuple[List[float], int]:
    """(resolved user-unit values, count of text elements left unresolved).

    ``font-size`` and ``stroke-width`` both inherit, so the walk carries the
    nearest ancestor declaration rather than reading each element alone.
    """
    rules = css_rules(text)
    values: List[float] = []
    unresolved = 0

    def walk(el: ET.Element, inherited: Optional[float]) -> None:
        nonlocal unresolved
        own = numeric_len(decl_value(el, prop, rules))
        cur = own if own is not None else inherited
        if local(el.tag) == "text" and prop == "font-size":
            if text_of(el):
                if cur is not None:
                    values.append(cur)
                else:
                    unresolved += 1
        elif prop == "stroke-width":
            if cur is not None and el.get("stroke") not in (None, "none"):
                values.append(cur)
        for child in el:
            walk(child, cur)

    walk(root, None)
    return values, unresolved


# --------------------------------------------------------------------------
# the single judge -- every verdict in this tool comes from here
# --------------------------------------------------------------------------
def judge(path: str, root: Optional[ET.Element], text: str,
          min_font_px: float, min_stroke_px: float, max_aspect: float,
          tol: float, display_width: Optional[float]) -> dict:
    findings: List[dict] = []
    advisories: List[dict] = []

    def err(kind: str, detail: str) -> None:
        findings.append({"law": kind, "file": path, "detail": detail})

    def adv(kind: str, detail: str) -> None:
        advisories.append({"law": kind, "file": path, "detail": detail})

    if root is None:
        err("S6", "file does not parse as XML")
        return {"file": path, "findings": findings, "advisories": advisories,
                "scale": None, "census": {"parsed": 0}}

    if local(root.tag) != "svg":
        err("S6", f"root element is <{local(root.tag)}>, want <svg>")
        return {"file": path, "findings": findings, "advisories": advisories,
                "scale": None, "census": {"parsed": 1}}

    census: Dict[str, object] = {"parsed": 1}

    # --- namespace -------------------------------------------------------
    # ElementTree folds xmlns into the tag as "{uri}svg"; a root without the
    # SVG namespace stays the bare tag "svg", so check the URI, not the word.
    if not root.tag.startswith("{http://www.w3.org/2000/svg"):
        adv("A6", "root carries no SVG namespace; the file will not render "
                  "when served as image/svg+xml")
    # --- viewBox bounds --------------------------------------------------
    vb = ViewBox(root.get("viewBox"))
    if vb.error == "missing":
        err("S1", vb.detail)
    elif vb.error == "nonfinite":
        err("S2", vb.detail)
    elif vb.error == "zero":
        err("S3", vb.detail)
    elif vb.error == "negative":
        err("S4", vb.detail)
    elif vb.error == "unparsable":
        err("S5", vb.detail)

    # --- a11y tags -------------------------------------------------------
    kids = list(root)
    titles = [k for k in kids if local(k.tag) == "title"]
    descs = [k for k in kids if local(k.tag) == "desc"]
    named = [t for t in titles if text_of(t)]
    census["root_titles"] = len(titles)
    census["root_descs"] = len(descs)
    if not named:
        adv("A4", "no non-empty <title> child of the root, so the graphic "
                  "has no accessible name from the file itself")
    if not [d for d in descs if text_of(d)]:
        adv("A5", "no non-empty <desc> child of the root")
    if named and local(kids[0].tag) != "title":
        adv("A7", f"root <title> is child #{kids.index(named[0]) + 1} "
                  f"(<{local(kids[0].tag)}> is first), so it is not reliably "
                  "the accessible name")
    if (root.get("aria-hidden") or "").strip().lower() == "true" and named:
        adv("A8", "aria-hidden=\"true\" on a root that still ships a "
                  "<title>: the name is dead text")

    # --- scale -----------------------------------------------------------
    scale: Optional[float] = None
    scale_mode = "none"
    if vb.ok:
        _, _, vw, vh = vb.nums  # type: ignore[misc]
        census["viewbox"] = [vw, vh]
        ratio = vb.aspect
        if ratio is not None and ratio > max_aspect:
            adv("A3", f"viewBox aspect {ratio:.1f}:1 exceeds "
                      f"--max-aspect {max_aspect:g}")
        par = par_mode(root.get("preserveAspectRatio"))
        census["preserve_aspect_ratio"] = par
        if display_width is not None:
            # No display height is known, so the horizontal axis is the only
            # honest answer; meet/slice/none collapse onto sx here.
            scale = display_width / vw
            scale_mode = "display"
        else:
            bw, bwr = box_px(root.get("width"))
            bh, bhr = box_px(root.get("height"))
            if bw is None or bh is None:
                adv("A2", "no absolute width/height box "
                          f"({bwr or bhr}); S7/S8 skipped")
            else:
                sx, sy = bw / vw, bh / vh
                if par == "none":
                    scale = sy
                elif par == "slice":
                    scale = max(sx, sy)
                else:
                    scale = min(sx, sy)
                scale_mode = "intrinsic"
        census["scale_mode"] = scale_mode
        if scale is not None:
            census["scale"] = round(scale, 6)
            if abs(scale - 1.0) > tol:
                adv("A1", f"effective scale {scale:.4f} (box/viewBox), not "
                          "1.0; user-unit sizes render at a different size "
                          "than authored")

    # --- legibility ------------------------------------------------------
    if scale is not None:
        fonts, unresolved = collect_lengths(root, text, "font-size")
        census["font_sizes"] = len(fonts)
        if unresolved:
            adv("A9", f"{unresolved} <text> element(s) have content but no "
                      "resolvable font-size; the S7 floor covers the "
                      f"{len(fonts)} resolvable one(s) only")
        if fonts:
            smallest = min(fonts) * scale
            census["min_font_px"] = round(smallest, 4)
            if smallest < min_font_px:
                err("S7", f"smallest text renders at {smallest:.2f}px "
                          f"(font-size {min(fonts):g} user units x scale "
                          f"{scale:.4f}), under --min-font-px "
                          f"{min_font_px:g}")
        strokes, _ = collect_lengths(root, text, "stroke-width")
        census["stroke_widths"] = len(strokes)
        if strokes:
            thinnest = min(strokes) * scale
            census["min_stroke_px"] = round(thinnest, 4)
            if thinnest < min_stroke_px:
                err("S8", f"thinnest stroke renders at {thinnest:.3f}px "
                          f"(stroke-width {min(strokes):g} user units x "
                          f"scale {scale:.4f}), under --min-stroke-px "
                          f"{min_stroke_px:g}")

    return {"file": path, "findings": findings, "advisories": advisories,
            "scale": scale, "census": census}


# --------------------------------------------------------------------------
# collection
# --------------------------------------------------------------------------
def banned(path: Path) -> Optional[str]:
    """Which BANNED_TREES entry appears in this path, if any.

    Entries may be multi-segment (``mnt/backup``), so compare a sliding
    window of path parts, not a single component.
    """
    parts = path.parts
    for tree in BANNED_TREES:
        segs = tuple(tree.split("/"))
        for i in range(len(parts) - len(segs) + 1):
            if tuple(parts[i:i + len(segs)]) == segs:
                return tree
    return None


def iter_svgs(roots: Sequence[str]) -> List[Path]:
    out: List[Path] = []
    for raw in roots:
        base = Path(raw)
        if base.is_file() and base.suffix.lower() == ".svg":
            out.append(base)
        elif base.is_dir():
            out.extend(
                p for p in sorted(base.rglob("*"))
                if p.is_file() and p.suffix.lower() == ".svg"
                and ".git" not in p.parts and "__pycache__" not in p.parts
            )
    seen: Dict[str, Path] = {}
    for p in out:
        seen.setdefault(str(p), p)
    return list(seen.values())


def audit_file(path: Path, max_bytes: int, **kw) -> dict:
    try:
        size = path.stat().st_size
    except OSError as exc:
        return {"file": str(path), "findings": [
            {"law": "S6", "file": str(path),
             "detail": f"unreadable: {exc}"}], "advisories": [],
            "scale": None, "census": {"parsed": 0}}
    if size > max_bytes:
        return {"file": str(path), "findings": [], "advisories": [
            {"law": "A2", "file": str(path),
             "detail": f"{size} bytes exceeds --max-bytes {max_bytes}; "
                       "not parsed"}],
            "scale": None, "census": {"parsed": 0, "skipped_bytes": size}}
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return {"file": str(path), "findings": [
            {"law": "S6", "file": str(path),
             "detail": f"unreadable: {exc}"}], "advisories": [],
            "scale": None, "census": {"parsed": 0}}
    if "<!ENTITY" in text[:8192]:
        # Entity expansion is an amplification vector, not an SVG feature.
        return {"file": str(path), "findings": [], "advisories": [
            {"law": "A2", "file": str(path),
             "detail": "DTD entity declaration present; not parsed"}],
            "scale": None, "census": {"parsed": 0}}
    try:
        root = ET.fromstring(text)
    except ET.ParseError:
        return judge(str(path), None, text, **kw)
    return judge(str(path), root, text, **kw)


# --------------------------------------------------------------------------
# reporting
# --------------------------------------------------------------------------
def build_report(results: List[dict], args: argparse.Namespace) -> dict:
    by_law = {k: 0 for k in E_KINDS + A_KINDS}
    for res in results:
        for f in res["findings"]:
            by_law[f["law"]] += 1
        for a in res["advisories"]:
            by_law[a["law"]] += 1
    errors = sum(by_law[k] for k in E_KINDS)
    advisories = sum(by_law[k] for k in A_KINDS)
    scales = [r["scale"] for r in results if r["scale"] is not None]
    return {
        "schema": SCHEMA,
        "version": VERSION,
        "config": {
            "min_font_px": args.min_font_px,
            "min_stroke_px": args.min_stroke_px,
            "max_aspect": args.max_aspect,
            "tol": args.tol,
            "display_width": args.display_width,
            "max_bytes": args.max_bytes,
            "strict_advisories": args.strict_advisories,
        },
        "totals": {
            "files": len(results),
            "errors": errors,
            "advisories": advisories,
            "by_law": by_law,
            "scaled_files": len(scales),
            "min_scale": round(min(scales), 6) if scales else None,
            "max_scale": round(max(scales), 6) if scales else None,
        },
        "files": results,
    }


def render(report: dict, max_examples: int) -> str:
    t = report["totals"]
    cfg = report["config"]
    lines = [
        f"# SVG viewBox scale / bounds / a11y audit "
        f"— `{report['schema']}`",
        "",
        f"files={t['files']} errors={t['errors']} "
        f"advisories={t['advisories']} "
        f"scaled={t['scaled_files']} "
        f"scale_range={t['min_scale']}..{t['max_scale']}",
        f"floor: min_font_px={cfg['min_font_px']} "
        f"min_stroke_px={cfg['min_stroke_px']} "
        f"max_aspect={cfg['max_aspect']} "
        f"display_width={cfg['display_width']}",
        "",
        "by_law: " + " ".join(
            f"{k}={v}" for k, v in t["by_law"].items() if v),
    ]
    errs = [f for r in report["files"] for f in r["findings"]]
    advs = [a for r in report["files"] for a in r["advisories"]]
    if errs:
        lines += ["", f"## ERROR ({len(errs)})"]
        lines += [f"- `{f['file']}` **{f['law']}** — {f['detail']}"
                  for f in errs[:max_examples]]
        if len(errs) > max_examples:
            lines.append(f"- … {len(errs) - max_examples} more")
    if advs:
        lines += ["", f"## ADVISORY ({len(advs)})"]
        lines += [f"- `{a['file']}` **{a['law']}** — {a['detail']}"
                  for a in advs[:max_examples]]
        if len(advs) > max_examples:
            lines.append(f"- … {len(advs) - max_examples} more")
    if not errs and not advs:
        lines += ["", "**Clean** — every root has a finite viewBox, an "
                      "absolute box, and text above the legibility floor."]
    return "\n".join(lines) + "\n"


# --------------------------------------------------------------------------
# cli
# --------------------------------------------------------------------------
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="svg_viewbox_chk_cli.py",
        description="SVG viewBox scale, finite-bound and title/desc audit "
                    f"({SCHEMA}).",
    )
    p.add_argument("paths", nargs="*", default=None,
                   help="SVG files or directories (default: .)")
    p.add_argument("--root", action="append", default=[],
                   help="tree to scan (repeatable)")
    p.add_argument("--min-font-px", type=float,
                   default=DEFAULT_MIN_FONT_PX,
                   help="rendered-text floor in CSS px "
                        f"(default {DEFAULT_MIN_FONT_PX})")
    p.add_argument("--min-stroke-px", type=float,
                   default=DEFAULT_MIN_STROKE_PX,
                   help="rendered-stroke floor in CSS px "
                        f"(default {DEFAULT_MIN_STROKE_PX})")
    p.add_argument("--max-aspect", type=float, default=DEFAULT_MAX_ASPECT,
                   help=f"viewBox aspect advisory ceiling "
                        f"(default {DEFAULT_MAX_ASPECT:g})")
    p.add_argument("--tol", type=float, default=DEFAULT_TOL,
                   help=f"A1 scale tolerance (default {DEFAULT_TOL})")
    p.add_argument("--display-width", type=float, default=None,
                   help="judge the scale at this CSS px width instead of the "
                        "file's intrinsic box (the honest mode for a file "
                        "consumed as <img src>)")
    p.add_argument("--max-bytes", type=int, default=DEFAULT_MAX_BYTES,
                   help=f"skip files larger than this (default "
                        f"{DEFAULT_MAX_BYTES})")
    p.add_argument("--json", action="store_true",
                   help="print the JSON envelope to stdout")
    p.add_argument("--json-out", default=None, help="write JSON to FILE")
    p.add_argument("--md-out", default=None, help="write Markdown to FILE")
    p.add_argument("--max-examples", type=int, default=40)
    p.add_argument("--strict-advisories", action="store_true",
                   help="advisories set the exit code too")
    p.add_argument("--quiet", action="store_true",
                   help="no stdout report (still honours --json-out/--md-out)")
    p.add_argument("--version", action="version",
                   version=f"svg_viewbox_chk_cli {VERSION} ({SCHEMA})")
    return p


def run(argv: Optional[Sequence[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    if args.min_font_px <= 0 or args.min_stroke_px <= 0:
        print("svg_viewbox_chk_cli.py: error: floors must be positive",
              file=sys.stderr)
        return 2
    if args.max_aspect <= 1:
        print("svg_viewbox_chk_cli.py: error: --max-aspect must exceed 1",
              file=sys.stderr)
        return 2
    if args.display_width is not None and args.display_width <= 0:
        print("svg_viewbox_chk_cli.py: error: --display-width must be "
              "positive", file=sys.stderr)
        return 2

    roots = list(args.paths or []) + list(args.root) or ["."]
    files = iter_svgs(roots)
    if not files:
        print(f"svg_viewbox_chk_cli.py: error: no .svg under {roots}",
              file=sys.stderr)
        return 2
    hit = next((b for b in (banned(p) for p in files) if b), None)
    if hit:
        print(f"svg_viewbox_chk_cli.py: error: refusing banned tree {hit!r}",
              file=sys.stderr)
        return 2

    kw = dict(min_font_px=args.min_font_px, min_stroke_px=args.min_stroke_px,
              max_aspect=args.max_aspect, tol=args.tol,
              display_width=args.display_width)
    results = [audit_file(p, args.max_bytes, **kw) for p in files]
    report = build_report(results, args)
    body = json.dumps(report, indent=2, sort_keys=False) + "\n"
    md = render(report, args.max_examples)

    if args.json_out:
        Path(args.json_out).write_text(body, encoding="utf-8")
    if args.md_out:
        Path(args.md_out).write_text(md, encoding="utf-8")
    if not args.quiet:
        sys.stdout.write(body if args.json else md)

    t = report["totals"]
    if t["errors"]:
        return 1
    if args.strict_advisories and t["advisories"]:
        return 1
    return 0


def main() -> None:  # pragma: no cover - thin wrapper
    sys.exit(run())


if __name__ == "__main__":  # pragma: no cover
    main()
