#!/usr/bin/env python3
r"""mm2_gal_asp_q38.py — gallery aspect grid-fit checker.

Answers the question a gallery owner actually has, which no incumbent in
this repo answers: **if every showcase card sits in ONE grid box of
``bw x bh`` CSS px, does every thumbnail in the set survive inside the
crop / distortion budget — and if not, what box shape would?**

WHY THIS IS NOT A SECOND COPY OF A STANDING LAW
-----------------------------------------------
Two neighbours sit on either side of this axis and both stay silent
about the set:

* ``mm2_aspect_crop_ok.py`` (W571) plans the crop rectangle of a SINGLE
  thumbnail: one box, one bitmap, one ``object-position``. It never
  compares cards to each other and never proposes a box. A gallery of
  24 thumbnails through it is 24 unrelated reports.
* ``tools/img_grid_chk.py`` (W514) checks grid COHERENCE: every card in
  a row declares a ratio close to the row's target aspect (E4), rows
  align, byte budgets hold. It compares RATIOS to a declared target; it
  never computes how many pixels the box actually discards under
  ``object-fit``, nor what the worst card in the whole set does to the
  gallery's look.

The unowned axis is the **gallery-set crop budget**: given the aspect
range of the asset set and one box, the worst single-axis crop across
all cards, the spread of crop between the luckiest and unluckiest card
(uneven survival is what the eye reads as jitter), and the one box
aspect that provably minimises the worst card.

THE MODEL (MDN object-fit, https://developer.mozilla.org/en-US/docs/Web/CSS/object-fit ,
verified live 2027-01-02 by the sibling mm2_aspect_crop_ok.py)
---------------------------------------------------------------
With ``A = w/h`` (exact ``Fraction``), ``B = bw/bh``:

* ``cover``  preserves aspect and clips. If ``A > B`` the width is
  clipped: ``crop_x = 1 - B/A`` (``crop_y = 0``); if ``A < B`` the
  height is clipped: ``crop_y = 1 - A/B``. The **worse single axis**
  is the law — a reviewer sees what survives, not an area average.
* ``contain`` preserves aspect and pads: the unpainted share of the box
  is ``1 - max/min`` mirrored onto the other axis.
* ``fill`` (the CSS initial value) stretches: the two axes scale by
  ``sx = bw/w``, ``sy = bh/h``; the distortion factor is
  ``max(sx/sy, sy/sx) >= 1``, and ``distortion = factor - 1``.

THE OPTIMUM (why ``recommendation`` is provable, not a heuristic)
-----------------------------------------------------------------
For a set whose aspects span ``[a, b]`` under ``cover``, the worst card
crop of box aspect ``B >= 1-ish`` is ``f(B) = 1 - min(B/a, b/B)``
(clipped-flat cards vs clipped-tall cards). ``min(B/a, b/B)`` is
maximised exactly where the two terms are equal: ``B/a = b/B`` gives
``B* = sqrt(a*b)`` — the **geometric mean** of the extremes — with
worst-case ``1 - sqrt(a/b)``. Any other box is strictly worse for some
card. This module reports ``B*`` and that bound.

All arithmetic is exact ``fractions.Fraction``; values are rounded to
six decimal places only at the display/JSON boundary. Deterministic: no
clock, no RNG, no network, no writes. Air-gap: reads one manifest plus
the image headers it references under ``--root`` (default: the
manifest's directory) and refuses paths that escape it or touch the
protected L2 roots.

LAWS
----
ERROR (rc 1)
  AG01_asset_unreadable   a card has no usable intrinsic size: ``src``
                          missing/unreadable/not a known header, and no
                          ``w``/``h`` or ``dims`` declared fallback.
  AG02_cover_crop_over    card ``fit=cover``: the worse-axis crop
                          exceeds ``--max-crop`` (default 1/4).
  AG03_fill_distortion    card ``fit=fill``: axis-ratio distortion
                          exceeds ``--tol`` (default 1/50). fill is the
                          CSS initial value; declaring it for a
                          mixed-aspect gallery lies about the shape of
                          the content.
WARNING (rc 0 unless --strict)
  AG04_letterbox_over     card ``fit=contain``: the box is left more
                          than ``--max-blank`` (default 1/4) unpainted.
  AG05_crop_spread_over   the readable set's worst-axis cover crops
                          span more than ``--max-spread`` (default 1/5):
                          the grid breathes unevenly even when every
                          card is individually inside budget.
  AG06_box_out_of_range   the box aspect lies outside ``[min, max]`` of
                          the readable set: every card crops or pads on
                          at least one axis; see ``recommendation``.

CLI
---
    mm2_gal_asp_q38.py MANIFEST [--box 320x180] [--fit cover]
        [--max-crop 1/4] [--max-blank 1/4] [--tol 0.02] [--max-spread 1/5]
        [--root DIR] [--no-recommend] [--json] [--quiet] [--strict]
    exit: 0 clean | 1 law violations (warnings with --strict) | 2 bad input

Manifest (``l3-portfolio/mm2-gal-asp/v1``; a plain list of cards is also
accepted)::

    {"schema": "l3-portfolio/mm2-gal-asp/v1",
     "box": [320, 180],
     "defaults": {"fit": "cover"},
     "cards": [{"id": "rl-eval", "src": "media/charts/x.png"},
               {"id": "poster", "w": 1200, "h": 630},
               {"id": "hero", "dims": "1600x900", "fit": "contain"}]}

``--box`` overrides the manifest ``box``; one of them is required.
``src`` is resolved under ``--root`` and air-gap-checked. Declared
``w``/``h`` (or ``dims``) are trusted when the header cannot be read;
when the header IS readable it wins (same precedence as W514 E5).
"""
from __future__ import annotations

import argparse
import json
import math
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

SCHEMA = "l3-portfolio/mm2-gal-asp/v1"
VERSION = "1.0.0"
TOOL_NAME = "mm2_gal_asp_q38"

ERROR_LAWS = ("AG01_asset_unreadable", "AG02_cover_crop_over",
              "AG03_fill_distortion")
WARNING_LAWS = ("AG04_letterbox_over", "AG05_crop_spread_over",
                "AG06_box_out_of_range")
ALL_LAWS = ERROR_LAWS + WARNING_LAWS

FITS = ("cover", "contain", "fill")
DEFAULT_MAX_CROP = Fraction(1, 4)
DEFAULT_MAX_BLANK = Fraction(1, 4)
DEFAULT_TOL = Fraction(1, 50)
DEFAULT_MAX_SPREAD = Fraction(1, 5)

_BANNED_ROOTS = ("/home/jonathon/ZWork", "/home/jonathon/Probate")
_PAIR_RE = re.compile(r"^\s*(\d+)\s*[xX,]\s*(\d+)\s*$")


class GalError(ValueError):
    """Input is invalid: bad box, bad manifest, path escape. rc 2."""


# ------------------------------------------------------------ geometry ---
def parse_pair(text: Any, what: str) -> Tuple[int, int]:
    """``320x180`` / ``[320,180]`` / ``"320,180"`` -> positive ints."""
    if isinstance(text, (list, tuple)) and len(text) == 2:
        a, b = text
    elif isinstance(text, str):
        m = _PAIR_RE.match(text)
        if not m:
            raise GalError(f"{what} {text!r} is not 'WxH' with positive ints")
        a, b = m.group(1), m.group(2)
    else:
        raise GalError(f"{what} must be 'WxH' or [w, h], got {text!r}")
    try:
        w, h = int(a), int(b)
    except (TypeError, ValueError):
        raise GalError(f"{what} {text!r} has non-integer parts") from None
    if w <= 0 or h <= 0:
        raise GalError(f"{what} {text!r} must be positive")
    return w, h


def cover_crops(box: Tuple[int, int], img: Tuple[int, int]
                ) -> Tuple[Fraction, Fraction]:
    """(crop_x, crop_y): intrinsic fraction discarded per axis, cover."""
    a = Fraction(img[0], img[1])
    b = Fraction(box[0], box[1])
    if a > b:
        return 1 - b / a, Fraction(0)
    if a < b:
        return Fraction(0), 1 - a / b
    return Fraction(0), Fraction(0)


def contain_blank(box: Tuple[int, int], img: Tuple[int, int]
                  ) -> Tuple[Fraction, Fraction]:
    """(blank_x, blank_y): fraction of the BOX left unpainted, contain."""
    a = Fraction(img[0], img[1])
    b = Fraction(box[0], box[1])
    if a > b:
        return Fraction(0), 1 - b / a
    if a < b:
        return 1 - a / b, Fraction(0)
    return Fraction(0), Fraction(0)


def fill_distortion(box: Tuple[int, int], img: Tuple[int, int]) -> Fraction:
    """How much ``fill`` stretches one axis against the other (>= 0)."""
    sx = Fraction(box[0], img[0])
    sy = Fraction(box[1], img[1])
    r = sx / sy if sx >= sy else sy / sx
    return r - 1


def worst_crop(box: Tuple[int, int], img: Tuple[int, int]) -> Fraction:
    """Worse single-axis cover crop of one image in one box."""
    cx, cy = cover_crops(box, img)
    return max(cx, cy)


def _int_sqrt(n: int) -> int:
    if n < 0:
        raise ValueError(n)
    if n == 0:
        return 0
    x = 1 << ((n.bit_length() + 1) // 2)
    while True:
        y = (x + n // x) // 2
        if y >= x:
            return x
        x = y


def best_box_aspect(imgs: Sequence[Tuple[int, int]]
                    ) -> Optional[Tuple[Fraction, float]]:
    """``(B*, worst)`` minimising the worst cover crop over the set.

    ``B* = sqrt(a*b)`` (geometric mean of the extreme aspects) and the
    worst crop at that box is ``1 - sqrt(a/b)``. ``B*`` is returned as
    the integer-sqrt rational floor ``isqrt(n*d*S*S)/(d*S)`` with
    ``S = 10**6`` — six exact decimal places, never a float in the
    answer; ``worst`` is a float bound (the root is irrational except
    for ratio-perfect sets).
    """
    if not imgs:
        return None
    aspects = [Fraction(w, h) for w, h in imgs]
    lo, hi = min(aspects), max(aspects)
    prod = lo * hi  # Fraction n/d
    scale = 10 ** 6
    b_star = Fraction(_int_sqrt(prod.numerator * prod.denominator
                                * scale * scale),
                      prod.denominator * scale)
    worst = 0.0 if lo == hi else 1.0 - math.sqrt(float(lo / hi))
    return b_star, worst


# --------------------------------------------------------------- model ---
@dataclass
class Card:
    card_id: str
    dims: Optional[Tuple[int, int]]
    fit: str
    source: str  # "header" | "declared" | "none"


@dataclass
class Finding:
    code: str
    severity: str
    card_id: str
    message: str
    detail: Dict[str, Any] = field(default_factory=dict)


@dataclass
class Report:
    box: Tuple[int, int]
    fit: str
    cards: List[Card]
    findings: List[Finding]
    census: Dict[str, Any]
    recommendation: Optional[Dict[str, Any]]

    def counts(self) -> Dict[str, int]:
        out: Dict[str, int] = {}
        for f in self.findings:
            out[f.code] = out.get(f.code, 0) + 1
        return out

    @property
    def errors(self) -> int:
        return sum(1 for f in self.findings if f.severity == "error")

    @property
    def warnings(self) -> int:
        return sum(1 for f in self.findings if f.severity == "warning")

    @property
    def ok(self) -> bool:
        return self.errors == 0


# ------------------------------------------------------------- manifest ---
def _resolve(rel: str, root: str, what: str) -> str:
    if os.path.isabs(rel):
        raise GalError(f"{what} {rel!r} must be relative to --root")
    cand = os.path.normpath(os.path.join(root, rel))
    if cand != root and not cand.startswith(root + os.sep):
        raise GalError(f"{what} {rel!r} escapes --root")
    real = os.path.realpath(cand)
    for ban in _BANNED_ROOTS:
        if real == ban or real.startswith(ban + os.sep):
            raise GalError(f"{what} {rel!r} touches the protected path {ban}")
    return real


def _threshold(value: Any, what: str) -> Fraction:
    try:
        f = Fraction(str(value))
    except (ValueError, ZeroDivisionError):
        raise GalError(f"{what} {value!r} is not a number") from None
    if not (Fraction(0) <= f <= Fraction(1)):
        raise GalError(f"{what} {value!r} must be in [0, 1]")
    return f


def _card_from_record(rec: Any, root: str, default_fit: str,
                      index: int) -> Card:
    if not isinstance(rec, dict):
        raise GalError(f"card #{index} is {type(rec).__name__}, not an object")
    card_id = str(rec.get("id") or rec.get("label") or f"card-{index}")
    fit_raw = rec.get("fit", default_fit)
    if fit_raw not in FITS:
        raise GalError(f"card {card_id!r} fit {fit_raw!r} not in {FITS}")
    declared: Optional[Tuple[int, int]] = None
    if "w" in rec or "h" in rec:
        if "w" not in rec or "h" not in rec:
            raise GalError(f"card {card_id!r} declares only one of w/h")
        declared = parse_pair((rec["w"], rec["h"]), f"card {card_id!r} w/h")
    elif "dims" in rec:
        declared = parse_pair(rec["dims"], f"card {card_id!r} dims")
    src = rec.get("src") or rec.get("asset")
    header: Optional[Tuple[int, int]] = None
    if src:
        path = _resolve(str(src), root, f"card {card_id!r} src")
        header = poster_dims(Path(path))
        if header is not None:
            return Card(card_id, (int(header[0]), int(header[1])), fit_raw,
                        "header")
    if declared is not None:
        return Card(card_id, declared, fit_raw, "declared")
    return Card(card_id, None, fit_raw, "none")


# ---------------------------------------------------------------- audit ---
def readable_dims(cards: Sequence[Card]) -> List[Tuple[int, int]]:
    return [c.dims for c in cards if c.dims is not None]


def _median(values: Sequence[Fraction]) -> Fraction:
    s = sorted(values)
    n = len(s)
    if n % 2:
        return s[n // 2]
    return (s[n // 2 - 1] + s[n // 2]) / 2


def _dec(f: Optional[Fraction]) -> Optional[str]:
    """Display boundary: exact Fraction -> decimal string, <=6 places."""
    if f is None:
        return None
    text = ("%.6f" % float(f)).rstrip("0").rstrip(".")
    return text if text else "0"


def audit_manifest(path: str, *, box: Optional[Any] = None,
                   fit: Optional[str] = None,
                   max_crop: Any = DEFAULT_MAX_CROP,
                   max_blank: Any = DEFAULT_MAX_BLANK,
                   tol: Any = DEFAULT_TOL,
                   max_spread: Any = DEFAULT_MAX_SPREAD,
                   root: Optional[str] = None,
                   recommend: bool = True) -> Report:
    """Audit a gallery manifest against one grid box. Raises GalError -> rc 2."""
    if not os.path.isfile(path):
        raise GalError(f"manifest not found: {path!r}")
    try:
        with open(path, "r", encoding="utf-8") as fh:
            raw = json.load(fh)
    except json.JSONDecodeError as exc:
        raise GalError(f"manifest is not valid JSON: {exc}") from None
    if isinstance(raw, list):
        recs: List[Any] = raw
        defaults: Dict[str, Any] = {}
        manifest_box = None
    elif isinstance(raw, dict) and isinstance(raw.get("cards"), list):
        recs = raw["cards"]
        defaults = raw.get("defaults") or {}
        manifest_box = raw.get("box")
    else:
        raise GalError("manifest must be a list of cards or an object "
                       "with a 'cards' list")
    root_dir = os.path.realpath(root if root is not None
                                else os.path.dirname(os.path.abspath(path)))
    default_fit = str(defaults.get("fit", "cover"))
    if fit is not None:
        if fit not in FITS:
            raise GalError(f"--fit {fit!r} not in {FITS}")
        default_fit = fit
    if default_fit not in FITS:
        raise GalError(f"defaults.fit {default_fit!r} not in {FITS}")
    box_src = box if box is not None else manifest_box
    if box_src is None:
        raise GalError("a grid box is required: --box or manifest 'box'")
    box_wh = parse_pair(box_src, "box")
    mc = _threshold(defaults.get("max_crop", max_crop), "max_crop")
    mb = _threshold(defaults.get("max_blank", max_blank), "max_blank")
    t = _threshold(defaults.get("tol", tol), "tol")
    ms = _threshold(defaults.get("max_spread", max_spread), "max_spread")

    cards = [_card_from_record(r, root_dir, default_fit, i)
             for i, r in enumerate(recs)]
    findings: List[Finding] = []
    readable = [c for c in cards if c.dims is not None]
    for c in cards:
        if c.dims is None:
            findings.append(Finding(
                "AG01_asset_unreadable", "error", c.card_id,
                "card has no usable intrinsic size: src unreadable or "
                "absent and nothing declared", {"fit": c.fit}))
    per_worst: List[Fraction] = []
    for c in readable:
        cx, cy = cover_crops(box_wh, c.dims)
        w_axis = max(cx, cy)
        per_worst.append(w_axis)
        if c.fit == "cover" and w_axis > mc:
            findings.append(Finding(
                "AG02_cover_crop_over", "error", c.card_id,
                "cover discards %s of the %s axis (budget %s)"
                % (_dec(w_axis), "x" if cx >= cy else "y", _dec(mc)),
                {"crop": _dec(w_axis), "dims": list(c.dims)}))
        if c.fit == "fill":
            d = fill_distortion(box_wh, c.dims)
            if d > t:
                findings.append(Finding(
                    "AG03_fill_distortion", "error", c.card_id,
                    "fill stretches the thumbnail by %s beyond the box "
                    "shape (tol %s)" % (_dec(d), _dec(t)),
                    {"distortion": _dec(d), "dims": list(c.dims)}))
        if c.fit == "contain":
            bx, by = contain_blank(box_wh, c.dims)
            blank = max(bx, by)
            if blank > mb:
                findings.append(Finding(
                    "AG04_letterbox_over", "warning", c.card_id,
                    "contain leaves %s of the box unpainted (budget %s)"
                    % (_dec(blank), _dec(mb)),
                    {"blank": _dec(blank), "dims": list(c.dims)}))
    if per_worst:
        spread = max(per_worst) - min(per_worst)
        if spread > ms:
            findings.append(Finding(
                "AG05_crop_spread_over", "warning", "gallery",
                "crop between cards varies by %s (budget %s): the grid "
                "breathes unevenly" % (_dec(spread), _dec(ms)),
                {"spread": _dec(spread),
                 "min": _dec(min(per_worst)), "max": _dec(max(per_worst))}))
        aspects = [Fraction(w, h) for w, h in readable_dims(readable)]
        b = Fraction(box_wh[0], box_wh[1])
        if not (min(aspects) <= b <= max(aspects)):
            findings.append(Finding(
                "AG06_box_out_of_range", "warning", "gallery",
                "box aspect %s is outside the set's aspect range [%s, %s]"
                % (_dec(b), _dec(min(aspects)), _dec(max(aspects))),
                {"box_aspect": _dec(b)}))
    census = {
        "cards": len(cards),
        "readable": len(readable),
        "worst_crop": _dec(max(per_worst)) if per_worst else None,
        "median_crop": _dec(_median(per_worst)) if per_worst else None,
        "box_aspect": _dec(Fraction(box_wh[0], box_wh[1])),
    }
    recommendation = None
    if recommend and readable:
        pair = best_box_aspect(readable_dims(readable))
        if pair is not None:
            b_star, worst = pair
            recommendation = {"box_aspect": _dec(b_star),
                              "worst_crop": "%.4f" % worst}
    return Report(box_wh, default_fit, cards, findings, census,
                  recommendation)


# ----------------------------------------------------------------- json ---
def to_json(report: Report, strict: bool = False) -> str:
    payload = {
        "schema": SCHEMA,
        "version": VERSION,
        "tool": TOOL_NAME,
        "box": list(report.box),
        "fit": report.fit,
        "census": report.census,
        "recommendation": report.recommendation,
        "findings": [
            {"code": f.code, "severity": f.severity, "card": f.card_id,
             "message": f.message, "detail": f.detail}
            for f in sorted(report.findings,
                            key=lambda f: (f.code, f.card_id))
        ],
        "summary": {"errors": report.errors, "warnings": report.warnings,
                    "strict_errors": (report.errors + report.warnings
                                       if strict else report.errors)},
    }
    return json.dumps(payload, indent=2, sort_keys=True) + "\n"


def format_report(report: Report, quiet: bool = False) -> str:
    lines = []
    if not quiet:
        lines.append(
            "%s v%s — box %dx%d (aspect %s), default fit %s"
            % (TOOL_NAME, VERSION, report.box[0], report.box[1],
               report.census["box_aspect"], report.fit))
        if report.recommendation:
            lines.append("  best box aspect: %s (worst card crop then %s)"
                         % (report.recommendation["box_aspect"],
                            report.recommendation["worst_crop"]))
        lines.append("  cards: %d readable / %d, worst crop %s, median %s"
                     % (report.census["readable"], report.census["cards"],
                        report.census["worst_crop"],
                        report.census["median_crop"]))
    for f in sorted(report.findings, key=lambda f: (f.code, f.card_id)):
        lines.append("  %-7s %s %s: %s" % (f.severity.upper(), f.code,
                                           f.card_id, f.message))
    lines.append("%s: %d error(s) %d warning(s)"
                 % (SCHEMA, report.errors, report.warnings))
    return "\n".join(lines)


# ------------------------------------------------------------------ cli ---
def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog=TOOL_NAME, description="Gallery aspect grid-fit checker")
    ap.add_argument("manifest")
    ap.add_argument("--box", help="grid box 'WxH' CSS px (overrides manifest)")
    ap.add_argument("--fit", choices=FITS)
    ap.add_argument("--max-crop", default=str(DEFAULT_MAX_CROP))
    ap.add_argument("--max-blank", default=str(DEFAULT_MAX_BLANK))
    ap.add_argument("--tol", default=str(DEFAULT_TOL))
    ap.add_argument("--max-spread", default=str(DEFAULT_MAX_SPREAD))
    ap.add_argument("--root", help="asset root (default: manifest dir)")
    ap.add_argument("--no-recommend", action="store_true",
                    help="skip the best-box recommendation")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--strict", action="store_true",
                    help="warnings also fail")
    args = ap.parse_args(argv)
    try:
        report = audit_manifest(
            args.manifest, box=args.box, fit=args.fit,
            max_crop=Fraction(args.max_crop),
            max_blank=Fraction(args.max_blank),
            tol=Fraction(args.tol),
            max_spread=Fraction(args.max_spread),
            root=args.root, recommend=not args.no_recommend)
    except (GalError, ValueError, ArithmeticError) as exc:
        print("%s: %s" % (TOOL_NAME, exc), file=sys.stderr)
        return 2
    if args.json:
        sys.stdout.write(to_json(report, strict=args.strict))
    else:
        print(format_report(report, quiet=args.quiet))
    failed = report.errors or (args.strict and report.warnings)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
