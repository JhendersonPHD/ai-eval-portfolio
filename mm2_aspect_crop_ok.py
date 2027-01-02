#!/usr/bin/env python3
r"""mm2_aspect_crop_ok.py — thumbnail CROP / DISTORTION budget checker.

Answers the question no incumbent in this repo answers: when a thumbnail
box (a card, a grid cell, an og preview) is a different shape from the
bitmap inside it, HOW MUCH of the picture does the browser throw away,
and does it stretch the picture instead? Pure stdlib, offline, no clock,
no RNG, deterministic output. Strict L2/L3 air-gap: nothing leaves the
repo, nothing is fetched, nothing is written.

WHY THIS IS NOT A SECOND COPY OF A STANDING LAW
----------------------------------------------
Neighbouring axes, each silent about the crop budget:

* ``tools/img_grid_chk.py`` (W514) — gallery grid COHERENCE: cards in a row
  resolve to the same aspect, declared hints vs header truth, byte
  budgets. It never computes what ``object-fit`` does to ONE bitmap.
* ``mm2_img_dim_attr_chk.py`` — width/height attribute presence and the
  aspect-ratio reservation law; mentions ``object-fit`` only as the reason
  a reservation may be dropped, never evaluates the fit.
* ``tools/check_media_poster_dimensions.py`` — poster header px vs the
  declared ``aspect-ratio``; a ratio comparison, not a crop rectangle.
* ``mm2_svg_vb_aspect.py`` / ``mm2_svg_viewbox_ok.py`` (W568/W569) — the
  SVG viewBox ratio law; vector, no pixels to discard.
* ``mm2_thumb_grid_bal.py`` (W567) — row occupancy of a thumbnail grid.

The unowned axis is the **per-thumbnail crop rectangle**: for a box of
``bw x bh`` CSS px and a bitmap of ``iw x ih``, which intrinsic pixels
survive, which fraction is discarded per axis, how much of the box is
left empty, and whether the fit mode stretches the picture at all.

THE MODEL (verified live 2027-01-02, https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/object-fit)
---------------------------------------------------------------------------------------------------------------------
``object-fit`` sizes the replaced content inside the element's content
box; ``object-position`` aligns it. Concrete object size, with
``sx = bw/iw`` and ``sy = bh/ih``:

    fill        concrete = box exactly          (aspect NOT preserved)
    contain     scale = min(sx, sy)
    cover       scale = max(sx, sy)             (clipped to fit)
    none        scale = 1                       (not resized)
    scale-down  scale = min(1, min(sx, sy))     (smaller of none/contain)

The object is then offset by ``free * position`` on each axis, where
``free = box - concrete`` (negative under ``cover``, i.e. the overflow is
split by the position fraction). The visible intrinsic rectangle is the
box window mapped back through the scale.

``fill`` is the CSS **initial value**: a thumbnail that never declares
``object-fit`` is a fill candidate, so an omitted ``fit`` is read as
``cover`` (the safe reading) and flagged — see AC07.

LAWS
----
ERROR (rc 1)
  AC01_asset_unreadable            ``src`` cannot be read or its header is
                                   not PNG/JPEG/WebP/GIF: nothing can be
                                   proven about the crop.
  AC02_fill_distortion             ``object-fit: fill`` stretches the
                                   intrinsic aspect by more than ``--tol``
                                   (default 0.02, the fleet ratio
                                   tolerance): the thumbnail lies about
                                   the shape of its content.
  AC03_declared_intrinsic_mismatch a declared ``intrinsic`` pair disagrees
                                   with the real file header.
WARNING (never rc 1 unless ``--strict``)
  AC04_crop_over_max               the worse single axis discards more
                                   than ``--max-crop`` (default 0.25) of
                                   the bitmap. The AXIS fraction is the
                                   law, not the area: a strip crop is
                                   what a reviewer sees.
  AC05_letterbox_over_max          more than ``--max-letterbox`` (default
                                   0.25) of the box is left empty
                                   (contain / none / scale-down).
  AC06_upscale_over_max            the bitmap is blown up by more than
                                   ``--max-scale`` (default 2.0): a blurry
                                   thumbnail.
  AC07_fit_unset_fill_default      ``fit`` was not declared; CSS would
                                   default to ``fill``, so the safe
                                   ``cover`` reading is assumed here.

Severity line follows the fleet's W568 split: provable distortion is an
ERROR, cropping is legitimate art direction and only a WARNING when it
exceeds the declared budget.

rc: 0 = no ERROR findings, 1 = ERROR findings (or any finding under
``--strict``), 2 = input rejected (CropError / bad CLI). The module IS
the CLI: no tools/*_cli.py wrapper.

CLI
---
    mm2_aspect_crop_ok.py --intrinsic 1600x900 --box 400x300
    mm2_aspect_crop_ok.py --src site/media/hero.png --box 400x400
    mm2_aspect_crop_ok.py --manifest crops.json [--root DIR]
        [--fit cover] [--position "50% 50%"] [--label hero]
        [--max-crop 0.25] [--max-letterbox 0.25] [--max-scale 2.0]
        [--tol 0.02] [--strict] [--json] [--quiet]

``--box``/``--intrinsic`` take ``WxH`` or ``W,H`` positive px. ``--src``
reads the real header (PNG/JPEG/WebP/GIF) through the REUSED
``tools.check_media_poster_dimensions.poster_dims``. Manifest schema
``l3-portfolio/mm2-aspect-crop/v1``::

    {"schema": "l3-portfolio/mm2-aspect-crop/v1",
     "defaults": {"fit": "cover", "position": "50% 50%",
                  "max_crop": 0.25, "max_letterbox": 0.25,
                  "max_scale": 2.0, "tol": 0.02},
     "crops": [{"label": "hero", "src": "media/hero.png",
                "intrinsic": [1600, 900], "box": [400, 300],
                "fit": "cover", "position": "50% 50%",
                "max_crop": 0.4}]}

``src`` resolves against ``--root`` (default: the manifest's directory).
``intrinsic`` is a declared hint: when ``src`` is also present the header
is the truth and a disagreement is AC03. Every geometry number is an
exact ``Fraction``; floats appear only at the report/JSON edge.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from tools.check_media_poster_dimensions import poster_dims  # noqa: E402

SCHEMA = "l3-portfolio/mm2-aspect-crop/v1"
TOOL_NAME = "mm2_aspect_crop_ok"

ERROR_LAWS = ("AC01_asset_unreadable", "AC02_fill_distortion",
              "AC03_declared_intrinsic_mismatch")
WARNING_LAWS = ("AC04_crop_over_max", "AC05_letterbox_over_max",
                "AC06_upscale_over_max", "AC07_fit_unset_fill_default")
ALL_LAWS = ERROR_LAWS + WARNING_LAWS

__all__ = [
    "SCHEMA", "TOOL_NAME", "ERROR_LAWS", "WARNING_LAWS", "ALL_LAWS",
    "CropError", "Finding", "CropSpec", "CropResult", "parse_pair",
    "parse_fit", "parse_position", "plan_crop", "check_record",
    "check_manifest", "to_json", "format_report", "main",
]

FITS = ("fill", "contain", "cover", "none", "scale-down")
DEFAULT_MAX_CROP = Fraction(1, 4)
DEFAULT_MAX_LETTERBOX = Fraction(1, 4)
DEFAULT_MAX_SCALE = Fraction(2)
DEFAULT_TOL = Fraction(1, 50)

_BANNED_ROOTS = ("/home/jonathon/ZWork", "/home/jonathon/Probate")
_PAIR_RE = re.compile(r"^\s*(\d+)\s*[xX,]\s*(\d+)\s*$")
_PCT_RE = re.compile(r"^[+-]?\d+(?:\.\d+)?$")
_H_KEYWORDS = ("left", "right")
_V_KEYWORDS = ("top", "bottom")


class CropError(ValueError):
    """Raised for input no crop budget can be computed from."""


def _num(value: Any, what: str) -> Fraction:
    """Exact-rational coercion; bool, NaN, inf and strings are rejected."""
    if isinstance(value, bool) or not isinstance(value, (int, float,
                                                         Fraction)):
        raise CropError("%s must be a number, got %r" % (what, value))
    if isinstance(value, float):
        if value != value or value in (float("inf"), float("-inf")):
            raise CropError("%s must be finite, got %r" % (what, value))
        # str() is the shortest round-trip DECIMAL, so 0.25 is 1/4 rather
        # than the binary-float ghost.
        return Fraction(str(value))
    return Fraction(value)


def _dec(value: Optional[Fraction], max_places: int = 6) -> str:
    """Exact decimal when the denominator is 2^a*5^b, else a rounded float."""
    if value is None:
        return "-"
    for k in range(max_places + 1):
        scaled = value * (10 ** k)
        if scaled.denominator == 1:
            digits = str(abs(scaled.numerator)).rjust(k + 1, "0")
            sign = "-" if scaled.numerator < 0 else ""
            if k == 0:
                return sign + digits
            return "%s%s.%s" % (sign, digits[:-k], digits[-k:])
    return "%.6f" % float(value)


def _pct(value: Optional[Fraction]) -> str:
    return "-" if value is None else _dec(value * 100) + "%"


def parse_pair(text: Any, what: str) -> Tuple[Fraction, Fraction]:
    """``WxH`` / ``W,H`` / ``[w, h]`` -> positive exact px pair."""
    if isinstance(text, (list, tuple)) and len(text) == 2:
        w = _num(text[0], what + "[0]")
        h = _num(text[1], what + "[1]")
    else:
        match = _PAIR_RE.match(str(text))
        if not match:
            raise CropError("%s must look like WxH (positive px), got %r"
                            % (what, text))
        w, h = Fraction(int(match.group(1))), Fraction(int(match.group(2)))
    if w <= 0 or h <= 0:
        raise CropError("%s must be positive, got %r" % (what, text))
    return w, h


def parse_fit(text: Any) -> str:
    fit = str(text).strip().lower()
    if fit not in FITS:
        raise CropError("object-fit must be one of %s, got %r"
                        % (", ".join(FITS), text))
    return fit


def _component(token: str) -> Tuple[str, Optional[str], Fraction]:
    """One object-position component -> (kind, axis, fraction)."""
    tok = token.strip().lower()
    if tok == "center":
        return "kw", None, Fraction(1, 2)
    if tok in _H_KEYWORDS:
        return "kw", "x", Fraction(0) if tok == "left" else Fraction(1)
    if tok in _V_KEYWORDS:
        return "kw", "y", Fraction(0) if tok == "top" else Fraction(1)
    if tok.endswith("%") and _PCT_RE.match(tok[:-1]):
        value = Fraction(tok[:-1]) / 100
        if not 0 <= value <= 1:
            raise CropError("object-position percentage must be within "
                            "0%%..100%%, got %r" % (token,))
        return "pct", None, value
    raise CropError("object-position supports percentages and "
                    "left/center/right/top/bottom only, got %r (length "
                    "offsets need the rendered box)" % (token,))


def parse_position(text: Any) -> Tuple[Fraction, Fraction]:
    """CSS object-position subset -> (x fraction, y fraction) in [0, 1].

    One or two components. A lone ``top``/``bottom`` sets y and centres x;
    any other lone value sets x and centres y. Two keywords may appear in
    either order; a percentage takes its positional axis (first = x,
    second = y), so pairing it with a keyword of the SAME axis is
    rejected rather than silently reordered.
    """
    tokens = str(text).split()
    if len(tokens) not in (1, 2):
        raise CropError("object-position takes one or two components, "
                        "got %r" % (text,))
    if len(tokens) == 1:
        _, axis, value = _component(tokens[0])
        if axis == "y":
            return Fraction(1, 2), value
        return value, Fraction(1, 2)
    (k1, a1, v1), (k2, a2, v2) = (_component(tokens[0]),
                                  _component(tokens[1]))
    if k1 == "pct" and k2 == "pct":
        return v1, v2
    if k1 == "kw" and k2 == "kw":
        if a1 is None and a2 is None:
            return v1, v2  # center center
        if a1 == "x" and a2 == "y":
            return v1, v2
        if a1 == "y" and a2 == "x":
            return v2, v1
        if a1 is None and a2 is not None:
            return (v1, v2) if a2 == "y" else (v2, v1)
        if a2 is None and a1 is not None:
            return (v2, v1) if a1 == "y" else (v1, v2)
        raise CropError("object-position cannot put two components on the "
                        "same axis: %r" % (text,))
    if k1 == "kw":
        kw_axis, kw_value, pct_value, pct_first = a1, v1, v2, False
    else:
        kw_axis, kw_value, pct_value, pct_first = a2, v2, v1, True
    if kw_axis is None:
        return (pct_value, kw_value) if pct_first else (kw_value,
                                                        pct_value)
    pct_axis = "x" if pct_first else "y"
    if pct_axis == kw_axis:
        raise CropError("object-position component order puts two values "
                        "on the %s axis: %r" % (kw_axis, text))
    return (pct_value, kw_value) if pct_first else (kw_value, pct_value)


@dataclass(frozen=True)
class CropSpec:
    """One thumbnail box against one bitmap."""

    label: str
    box_w: Fraction
    box_h: Fraction
    fit: str
    pos_x: Fraction
    pos_y: Fraction
    fit_declared: bool = True
    intrinsic_w: Optional[Fraction] = None
    intrinsic_h: Optional[Fraction] = None
    max_crop: Fraction = DEFAULT_MAX_CROP
    max_letterbox: Fraction = DEFAULT_MAX_LETTERBOX
    max_scale: Fraction = DEFAULT_MAX_SCALE
    tol: Fraction = DEFAULT_TOL


@dataclass
class Finding:
    code: str
    detail: str

    @property
    def severity(self) -> str:
        return "ERROR" if self.code in ERROR_LAWS else "WARN"


@dataclass
class CropResult:
    """Geometry of one crop plus its findings; None = not computable."""

    label: str
    spec: Optional[CropSpec] = None
    scale_w: Optional[Fraction] = None
    scale_h: Optional[Fraction] = None
    concrete_w: Optional[Fraction] = None
    concrete_h: Optional[Fraction] = None
    offset_x: Optional[Fraction] = None
    offset_y: Optional[Fraction] = None
    visible: Optional[Tuple[Fraction, Fraction, Fraction, Fraction]] = None
    width_crop: Optional[Fraction] = None
    height_crop: Optional[Fraction] = None
    axis_crop: Optional[Fraction] = None
    area_crop: Optional[Fraction] = None
    letterbox: Optional[Fraction] = None
    distortion: Optional[Fraction] = None
    upscale: Optional[Fraction] = None
    findings: List[Finding] = field(default_factory=list)

    @property
    def errors(self) -> List[Finding]:
        return [f for f in self.findings if f.code in ERROR_LAWS]

    @property
    def warnings(self) -> List[Finding]:
        return [f for f in self.findings if f.code in WARNING_LAWS]


def plan_crop(spec: CropSpec) -> CropResult:
    """Concrete object size, visible intrinsic rectangle and the laws.

    Requires ``spec.intrinsic_w``/``intrinsic_h``; every intermediate is an
    exact ``Fraction``.
    """
    if spec.intrinsic_w is None or spec.intrinsic_h is None:
        raise CropError("plan_crop needs an intrinsic size for %r"
                        % (spec.label,))
    iw, ih = spec.intrinsic_w, spec.intrinsic_h
    bw, bh = spec.box_w, spec.box_h
    sx, sy = bw / iw, bh / ih
    if spec.fit == "fill":
        scale_w, scale_h = sx, sy
    else:
        if spec.fit == "contain":
            scale = min(sx, sy)
        elif spec.fit == "cover":
            scale = max(sx, sy)
        elif spec.fit == "none":
            scale = Fraction(1)
        else:  # scale-down: the smaller concrete size of none / contain
            scale = min(Fraction(1), min(sx, sy))
        scale_w = scale_h = scale
    cw, ch = iw * scale_w, ih * scale_h
    ox = (bw - cw) * spec.pos_x
    oy = (bh - ch) * spec.pos_y
    # visible object region in object px, then mapped back to intrinsic px
    vx0, vx1 = max(Fraction(0), -ox), min(cw, bw - ox)
    vy0, vy1 = max(Fraction(0), -oy), min(ch, bh - oy)
    if vx1 < vx0:
        vx1 = vx0
    if vy1 < vy0:
        vy1 = vy0
    ix0, ix1 = vx0 / scale_w, vx1 / scale_w
    iy0, iy1 = vy0 / scale_h, vy1 / scale_h
    vis_w, vis_h = ix1 - ix0, iy1 - iy0
    width_crop = 1 - vis_w / iw
    height_crop = 1 - vis_h / ih
    axis_crop = max(width_crop, height_crop)
    area_crop = 1 - (vis_w * vis_h) / (iw * ih)
    letterbox = 1 - ((vx1 - vx0) * (vy1 - vy0)) / (bw * bh)
    if spec.fit == "fill":
        ratio = (bw / bh) / (iw / ih)
        distortion = max(ratio, 1 / ratio) - 1
    else:
        distortion = Fraction(0)
    upscale = max(scale_w, scale_h)

    findings: List[Finding] = []
    if spec.fit == "fill" and distortion > spec.tol:
        findings.append(Finding(
            "AC02_fill_distortion",
            "object-fit: fill stretches %sx%s into a %sx%s box: aspect "
            "error %s > tol %s"
            % (_dec(iw), _dec(ih), _dec(bw), _dec(bh), _pct(distortion),
               _pct(spec.tol))))
    if axis_crop > spec.max_crop:
        findings.append(Finding(
            "AC04_crop_over_max",
            "worse axis discards %s of the bitmap (width %s, height %s) > "
            "max_crop %s" % (_pct(axis_crop), _pct(width_crop),
                             _pct(height_crop), _pct(spec.max_crop))))
    if letterbox > spec.max_letterbox:
        findings.append(Finding(
            "AC05_letterbox_over_max",
            "%s leaves %s of the box empty > max_letterbox %s"
            % (spec.fit, _pct(letterbox), _pct(spec.max_letterbox))))
    if upscale > spec.max_scale:
        findings.append(Finding(
            "AC06_upscale_over_max",
            "bitmap scaled by %sx > max_scale %sx: blurry thumbnail"
            % (_dec(upscale), _dec(spec.max_scale))))
    if not spec.fit_declared:
        findings.append(_ac07())
    findings.sort(key=lambda f: f.code)
    return CropResult(
        label=spec.label, spec=spec, scale_w=scale_w, scale_h=scale_h,
        concrete_w=cw, concrete_h=ch, offset_x=ox, offset_y=oy,
        visible=(ix0, iy0, ix1, iy1), width_crop=width_crop,
        height_crop=height_crop, axis_crop=axis_crop, area_crop=area_crop,
        letterbox=letterbox, distortion=distortion, upscale=upscale,
        findings=findings)


def _ac07() -> Finding:
    return Finding(
        "AC07_fit_unset_fill_default",
        "fit not declared: CSS initial value is fill (distortion), "
        "assuming cover here")


def _threshold(value: Any, what: str, low: Fraction,
               high: Optional[Fraction]) -> Fraction:
    num = _num(value, what)
    if num < low or (high is not None and num > high):
        bound = "%s..%s" % (_dec(low), _dec(high)) if high is not None \
            else ">= %s" % _dec(low)
        raise CropError("%s must be %s, got %r" % (what, bound, value))
    return num


def _resolve(path_text: str, root: str, what: str) -> str:
    path = os.path.realpath(os.path.join(root, path_text))
    for banned in _BANNED_ROOTS:
        if path == banned or path.startswith(banned + os.sep):
            raise CropError("%s resolves inside a banned root: %s"
                            % (what, path_text))
    return path


def check_record(record: Dict[str, Any], root: str, *,
                 max_crop: Fraction = DEFAULT_MAX_CROP,
                 max_letterbox: Fraction = DEFAULT_MAX_LETTERBOX,
                 max_scale: Fraction = DEFAULT_MAX_SCALE,
                 tol: Fraction = DEFAULT_TOL) -> CropResult:
    """One manifest/CLI record -> a CropResult (never raises for AC01)."""
    if not isinstance(record, dict):
        raise CropError("crop record must be an object, got %r" % (record,))
    label = str(record.get("label", "crop"))
    if "box" not in record:
        raise CropError("record %r needs 'box'" % (label,))
    bw, bh = parse_pair(record["box"], "box")
    fit_declared = record.get("fit") is not None
    fit = parse_fit(record["fit"]) if fit_declared else "cover"
    pos_x, pos_y = parse_position(record.get("position", "50% 50%"))
    spec = CropSpec(
        label=label, box_w=bw, box_h=bh, fit=fit, pos_x=pos_x, pos_y=pos_y,
        fit_declared=fit_declared,
        max_crop=_threshold(record.get("max_crop", max_crop), "max_crop",
                            Fraction(0), Fraction(1)),
        max_letterbox=_threshold(record.get("max_letterbox", max_letterbox),
                                 "max_letterbox", Fraction(0), Fraction(1)),
        max_scale=_threshold(record.get("max_scale", max_scale), "max_scale",
                             Fraction(1), None),
        tol=_threshold(record.get("tol", tol), "tol", Fraction(0),
                       Fraction(1)))

    declared: Optional[Tuple[Fraction, Fraction]] = None
    if record.get("intrinsic") is not None:
        declared = parse_pair(record["intrinsic"], "intrinsic")
    if declared is None and record.get("src") is None:
        raise CropError("record %r needs 'intrinsic' or 'src'" % (label,))
    header: Optional[Tuple[Fraction, Fraction]] = None
    pre: List[Finding] = []
    if record.get("src") is not None:
        path = _resolve(str(record["src"]), root, "src")
        dims = poster_dims(Path(path))
        if dims is None:
            pre.append(Finding(
                "AC01_asset_unreadable",
                "cannot read image header for %r (need PNG/JPEG/WebP/GIF)"
                % (record["src"],)))
        else:
            header = (Fraction(dims[0]), Fraction(dims[1]))
            if declared is not None and declared != header:
                pre.append(Finding(
                    "AC03_declared_intrinsic_mismatch",
                    "declared intrinsic %sx%s but the file header says "
                    "%sx%s" % (_dec(declared[0]), _dec(declared[1]),
                               _dec(header[0]), _dec(header[1]))))
    truth = header if header is not None else declared
    if truth is None:
        if not spec.fit_declared:
            pre.append(_ac07())
        result = CropResult(label=label, spec=spec, findings=pre)
        result.findings.sort(key=lambda f: f.code)
        return result
    spec = CropSpec(
        label=spec.label, box_w=spec.box_w, box_h=spec.box_h, fit=spec.fit,
        pos_x=spec.pos_x, pos_y=spec.pos_y,
        fit_declared=spec.fit_declared, intrinsic_w=truth[0],
        intrinsic_h=truth[1], max_crop=spec.max_crop,
        max_letterbox=spec.max_letterbox, max_scale=spec.max_scale,
        tol=spec.tol)
    result = plan_crop(spec)
    result.findings.extend(pre)
    result.findings.sort(key=lambda f: f.code)
    return result


def check_manifest(path: str, root: Optional[str] = None, *,
                   max_crop: Fraction = DEFAULT_MAX_CROP,
                   max_letterbox: Fraction = DEFAULT_MAX_LETTERBOX,
                   max_scale: Fraction = DEFAULT_MAX_SCALE,
                   tol: Fraction = DEFAULT_TOL) -> List[CropResult]:
    """Manifest JSON -> results in document order."""
    manifest_path = _resolve(path, os.getcwd(), "manifest")
    try:
        with open(manifest_path, "r", encoding="utf-8") as handle:
            payload = json.load(handle)
    except OSError as exc:
        raise CropError("cannot read manifest %r: %s" % (path, exc))
    except ValueError as exc:
        raise CropError("manifest %r is not valid JSON: %s" % (path, exc))
    if not isinstance(payload, dict):
        raise CropError("manifest must be an object")
    crops = payload.get("crops")
    if not isinstance(crops, list):
        raise CropError("manifest needs a 'crops' list")
    defaults = payload.get("defaults") or {}
    if not isinstance(defaults, dict):
        raise CropError("'defaults' must be an object")
    base_root = root if root is not None else os.path.dirname(manifest_path)
    results: List[CropResult] = []
    for record in crops:
        merged = dict(defaults)
        if isinstance(record, dict):
            merged.update(record)
        else:
            raise CropError("crop record must be an object, got %r"
                            % (record,))
        results.append(check_record(
            merged, base_root, max_crop=max_crop,
            max_letterbox=max_letterbox, max_scale=max_scale, tol=tol))
    return results


def to_json(results: Sequence[CropResult], strict: bool = False) -> str:
    """Machine payload under SCHEMA; floats only at this edge."""
    rows: List[Dict[str, Any]] = []
    counts: Dict[str, int] = {}
    for res in results:
        spec = res.spec
        for finding in res.findings:
            counts[finding.code] = counts.get(finding.code, 0) + 1
        rows.append({
            "label": res.label,
            "box": None if spec is None else [round(float(spec.box_w), 6),
                                              round(float(spec.box_h), 6)],
            "intrinsic": None if spec is None or spec.intrinsic_w is None
            else [round(float(spec.intrinsic_w), 6),
                  round(float(spec.intrinsic_h), 6)],
            "fit": None if spec is None else spec.fit,
            "fit_declared": None if spec is None else spec.fit_declared,
            "position": None if spec is None else [round(float(spec.pos_x),
                                                          6),
                                                    round(float(spec.pos_y),
                                                          6)],
            "scale": None if res.scale_w is None
            else [round(float(res.scale_w), 6), round(float(res.scale_h), 6)],
            "concrete": None if res.concrete_w is None
            else [round(float(res.concrete_w), 6),
                  round(float(res.concrete_h), 6)],
            "offset": None if res.offset_x is None
            else [round(float(res.offset_x), 6),
                  round(float(res.offset_y), 6)],
            "visible_intrinsic": None if res.visible is None
            else [round(float(v), 6) for v in res.visible],
            "crop": None if res.axis_crop is None else {
                "width": round(float(res.width_crop), 6),
                "height": round(float(res.height_crop), 6),
                "axis": round(float(res.axis_crop), 6),
                "area": round(float(res.area_crop), 6)},
            "letterbox": None if res.letterbox is None
            else round(float(res.letterbox), 6),
            "distortion": None if res.distortion is None
            else round(float(res.distortion), 6),
            "upscale": None if res.upscale is None
            else round(float(res.upscale), 6),
            "findings": [{"code": f.code, "severity": f.severity,
                          "detail": f.detail} for f in res.findings],
        })
    payload = {
        "schema": SCHEMA, "tool": TOOL_NAME, "strict": strict,
        "results": rows, "counts": counts,
        "errors": sum(len(r.errors) for r in results),
        "warnings": sum(len(r.warnings) for r in results),
    }
    return json.dumps(payload, sort_keys=True, indent=2)


def format_report(results: Sequence[CropResult], quiet: bool = False) -> str:
    """Human report; every finding line names its law code."""
    lines: List[str] = []
    for res in results:
        spec = res.spec
        if spec is None:
            lines.append("%s: no geometry" % (res.label,))
        elif res.visible is None:
            lines.append("%s: box %sx%s fit %s — intrinsic unknown"
                         % (res.label, _dec(spec.box_w), _dec(spec.box_h),
                            spec.fit))
        else:
            ix0, iy0, ix1, iy1 = res.visible
            lines.append(
                "%s: %sx%s -> box %sx%s fit %s position %s %s%s"
                % (res.label, _dec(spec.intrinsic_w), _dec(spec.intrinsic_h),
                   _dec(spec.box_w), _dec(spec.box_h), spec.fit,
                   _pct(spec.pos_x), _pct(spec.pos_y),
                   "" if spec.fit_declared else " (fit undeclared)"))
            if not quiet:
                lines.append(
                    "  scale %sx%s concrete %sx%s offset %s,%s"
                    % (_dec(res.scale_w), _dec(res.scale_h),
                       _dec(res.concrete_w), _dec(res.concrete_h),
                       _dec(res.offset_x), _dec(res.offset_y)))
                lines.append(
                    "  visible intrinsic x %s..%s y %s..%s | crop axis %s "
                    "(w %s h %s) area %s | letterbox %s | distortion %s | "
                    "upscale %sx"
                    % (_dec(ix0), _dec(ix1), _dec(iy0), _dec(iy1),
                       _pct(res.axis_crop), _pct(res.width_crop),
                       _pct(res.height_crop), _pct(res.area_crop),
                       _pct(res.letterbox), _pct(res.distortion),
                       _dec(res.upscale)))
        for finding in res.findings:
            lines.append("%s %s %s: %s" % (finding.severity, finding.code,
                                           res.label, finding.detail))
    lines.append("TOTAL %d error(s) %d warning(s)"
                 % (sum(len(r.errors) for r in results),
                    sum(len(r.warnings) for r in results)))
    return "\n".join(lines)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog=TOOL_NAME,
        description="Thumbnail crop/distortion budget checker (object-fit "
                    "geometry on exact rationals).")
    parser.add_argument("--intrinsic", help="bitmap size, e.g. 1600x900")
    parser.add_argument("--src", help="image file; header is the truth")
    parser.add_argument("--box", help="thumbnail box in CSS px, e.g. 400x300")
    parser.add_argument("--fit", help="fill|contain|cover|none|scale-down")
    parser.add_argument("--position", default="50% 50%",
                        help="object-position subset, e.g. '50%% 50%%'")
    parser.add_argument("--label", default="crop")
    parser.add_argument("--manifest", help="JSON manifest of crops")
    parser.add_argument("--root", help="base dir for --src / manifest src")
    parser.add_argument("--max-crop", type=float, default=0.25)
    parser.add_argument("--max-letterbox", type=float, default=0.25)
    parser.add_argument("--max-scale", type=float, default=2.0)
    parser.add_argument("--tol", type=float, default=0.02)
    parser.add_argument("--strict", action="store_true",
                        help="warnings also exit 1")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(argv)

    try:
        base = dict(
            max_crop=_threshold(args.max_crop, "--max-crop", Fraction(0),
                                Fraction(1)),
            max_letterbox=_threshold(args.max_letterbox, "--max-letterbox",
                                     Fraction(0), Fraction(1)),
            max_scale=_threshold(args.max_scale, "--max-scale", Fraction(1),
                                 None),
            tol=_threshold(args.tol, "--tol", Fraction(0), Fraction(1)))
        if args.manifest is not None:
            if args.intrinsic is not None or args.src is not None \
                    or args.box is not None:
                raise CropError("--manifest cannot be combined with "
                                "--intrinsic/--src/--box")
            results = check_manifest(args.manifest, args.root, **base)
        else:
            if args.intrinsic is None and args.src is None:
                raise CropError("--intrinsic or --src is required")
            if args.intrinsic is not None and args.src is not None:
                raise CropError("--intrinsic and --src are exclusive")
            if args.box is None:
                raise CropError("--box is required")
            record: Dict[str, Any] = {"label": args.label, "box": args.box,
                                      "position": args.position}
            if args.fit is not None:
                record["fit"] = args.fit
            if args.intrinsic is not None:
                record["intrinsic"] = args.intrinsic
            if args.src is not None:
                record["src"] = args.src
            root = args.root if args.root is not None else os.getcwd()
            results = [check_record(record, root, **base)]
    except CropError as exc:
        print("%s: input error: %s" % (TOOL_NAME, exc), file=sys.stderr)
        return 2

    if args.json:
        print(to_json(results, strict=args.strict))
    else:
        print(format_report(results, quiet=args.quiet))
    if any(r.errors for r in results):
        return 1
    if args.strict and any(r.warnings for r in results):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
