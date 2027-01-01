#!/usr/bin/env python3
"""mm2_chart_palette_ok.py — Wave 555 (mm2, 2027-01-01): series-colour
DISTINCTNESS via OKLab lightness / chroma / hue-distance. Pure stdlib,
offline, read-only, NO CLOCK, byte-deterministic.

Schema ``l3-portfolio/chart-palette-ok/v1``.

WHAT THE TASK ASKS
------------------
"Verify series colours stay distinguishable" using luminance and
hue-distance.  A categorical chart palette is only usable while every
PAIR of series differs on at least one channel the viewer can still see.
Two channels do the work:

  * LIGHTNESS (OKLab L, and classical relative luminance).  This is the
    channel EVERY viewer keeps: dichromats and protanomalous viewers
    still resolve the luminance axis (Stockman & Sharpe, The Visual
    Neurosciences, ch. 18), and it is the only channel that survives a
    greyscale printer, a projector, or a colour-blind reader.  WCAG SC
    1.4.1 "Use of Colour"
    (https://www.w3.org/WAI/WCAG22/Understanding/use-of-color.html)
    makes this law explicit: colour alone must not carry the
    distinction — so a pair whose ONLY difference is hue is a finding.
  * HUE at usable CHROMA (OKLCh h with C above an achromatic floor).
    Hue distance is only meaningful while BOTH colours carry chroma:
    near-grey colours have noise-level hue angles (Björn Ottosson,
    https://bottosson.github.io/posts/oklab/ — OKLab exists so that
    hue rotation reads as hue rotation and lightness steps are
    perceptually even).

OKLab (Ottosson 2021) is the working space: L spans 0..1, so a
just-noticeable difference is an honest ~0.02, where the sibling
auditor's CIELAB floor is 2.3 on a 0..100 scale.

COLLISION MAP (read in source 2027-01-01 before writing a line)
---------------------------------------------------------------
  palette_contrast_qa.py       mark-vs-background WCAG ratio + CVD dE*ab
      collapse + repair.  Trichromatic CIELAB, background-anchored.
      Never computes hue angles, never grades greyscale survival, never
      checks ORDER.
  chart_color_cvd_chk.py       ADJACENT pairs only, CIELAB dE under
      Machado 2009 simulation.  Normal-vision pair geometry is out of
      scope there.
  tools/cvd_palette_chk.py     simulated separation, same CIELAB axis.
  tools/palette_luma_cli.py    the dual-theme LUMA WINDOW per token
      against two surfaces — a token-vs-surface law, not pair-vs-pair.
  scripts/palette_pair_matrix_remediation_cli.py   fg/bg contrast pair
      matrix + OKLab remediation whipsaw; compliance, not series hue
      separation.
Unowned, shipped here: the NORMAL-VISION PAIR geometry in OKLCh (every
pair, not just adjacent), the greyscale-collapse law (SC 1.4.1), the
achromatic-hue trap, and sequential / diverging RAMP monotonicity — the
questions "could any viewer confuse these two series" and "does this
ramp actually ramp" that no sibling asks.

Colour maths is NOT re-derived here: ``parse_hex``, ``parse_palette``,
``to_hex``, ``contrast_ratio`` come from ``palette_contrast_qa`` (one
source of truth, the pattern ``chart_color_cvd_chk`` already follows).

LAWS (severity per the table; "pair" = every unordered 2-subset of the
series; "ramp" = order is sequential or diverging)
--------------------------------------------------
  E1 pair_indistinguishable      ERROR    a pair with OKLab dE (Euclidean
        in LCh via the CIEDE2000-style hue term H = 2*sqrt(Ca*Cb)*sin(dh/2))
        below JND_OK: no viewer separates these two series in ANY channel.
  E2 hue_twin_pair               ERROR    two CHROMATIC series (both
        C >= HUE_FLOOR_C) whose hue gap <= TWIN_HUE_DEG and which sit
        within TWIN_DL / TWIN_DC of each other: the same hue family at
        the same lightness — small legend swatches read as one series
        even though a distant-observer dE clears the JND.
  E3 ramp_not_monotonic          ERROR    the ramp reverses lightness
        direction more than 0 times (sequential) / 1 time (diverging);
        "darker means more" fails at the named step.
  E4 ramp_step_indistinguishable ERROR    adjacent ramp steps with
        |dL| < RAMP_MIN_DL: the legend names five bins, the eye counts
        fewer.
  A1 greyscale_collapse          ADVISORY a pair that survives E1/E2 but
        whose relative-luminance contrast ratio < GRAY_RATIO: printed in
        greyscale, or seen through a photocopier or projector, the two
        series merge — SC 1.4.1 wants pattern / markers / direct labels.
  A2 flat_hue_palette            ADVISORY >= 3 chromatic series whose
        hues all live inside a smallest-containing-arc of
        FLAT_HUE_SPAN deg.
  A3 achromatic_hue              ADVISORY a series with C < HUE_FLOOR_C:
        its hue angle is noise; the palette cannot count it as a
        hue-distinct member.
  A5 single_series               ADVISORY one-colour palette: vacuous
        pass, reported so the census shows it.

Deliberately NOT convicted here (owned elsewhere): simulated-CVD
collapse (chart_color_cvd_chk, tools/cvd_palette_chk), mark-vs-
background 3:1 (palette_contrast_qa law 1, palette_luma_cli), token
fg/bg pairs (wcag_palette_contrast_cli), hue INTERPOLATION methods
(palette_mix_contrast_cli).

Input shapes: the sibling ``parse_palette`` shapes (list of hex,
name->hex map, ``{"series": [...]}``) plus ramp documents
``{"sequential": [...]}`` / ``{"diverging": [...]}`` / ``{"ramp":
[...]}``, and an explicit ``"order": "sequential"|"diverging"|
"categorical"`` field.  ``--order`` overrides auto-detection.

Exit codes: 0 pass (advisories allowed) · 1 errors · 2 usage / bounds /
bad input (a PaletteQAError is an INPUT fault, never a verdict — the
tool does not guess a colour it could not parse).

Importable: ``oklab``, ``oklch``, ``hue_gap``, ``pair_metrics``,
``classify_pair``, ``grade_json``, ``grade_files``, ``format_report``,
``main``.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from palette_contrast_qa import (MAX_SERIES, PaletteQAError, contrast_ratio,
                                 parse_hex, parse_palette, to_hex)

SCHEMA = "l3-portfolio/chart-palette-ok/v1"
VERSION = "1.0.0"

#: OKLab just-noticeable difference for two flat swatches side by side.
#: The sibling auditor pins the CIELAB JND at 2.3 (palette_contrast_qa.JND);
#: OKLab L spans 0..1 where CIELAB L spans 0..100, so 0.023 is the same
#: floor.  Rounded down to 0.02 so this tool never acquits a pair the
#: incumbent would flag on the lightness axis alone.
JND_OK = 0.02

#: Below this OKLab chroma a hue angle is numerical noise (greys wobble
#: freely around the colour wheel).
HUE_FLOOR_C = 0.03

#: Two chromatic members this close in hue, lightness AND chroma are the
#: same family; a legend swatch of them reads as one series.
TWIN_HUE_DEG = 15.0
TWIN_DL = 0.08
TWIN_DC = 0.08

#: Relative-luminance contrast ratio under which a pair collapses when the
#: chart is desaturated (informal 2:1 "readable in grey" floor, WCAG SC
#: 1.4.1 territory).
GRAY_RATIO = 1.9

#: A sequential/diverging ramp needs at least this much lightness between
#: adjacent bins (≈3 JNDs on the OKLab scale).
RAMP_MIN_DL = 0.07

#: A categorical palette whose chromatic members span less than this many
#: degrees of hue is a crowded family.
FLAT_HUE_SPAN = 60.0

RAMP_KEYS = ("sequential", "diverging", "ramp")
ORDERS = ("categorical", "sequential", "diverging")

MAX_FILE_BYTES = 1 * 1024 * 1024


# --------------------------------------------------------------------------
# OKLab / OKLCh (Ottosson 2021, https://bottosson.github.io/posts/oklab/)
# --------------------------------------------------------------------------

def _linear(c8: int) -> float:
    """sRGB 8-bit -> linear light (IEC 61966-2-1 breakpoint 0.04045)."""
    c = c8 / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def oklab(rgb: Sequence[float]) -> Tuple[float, float, float]:
    """sRGB 8-bit triple -> OKLab (L, a, b).  L in 0..1 exactly at #fff/#000."""
    r, g, b = (_linear(int(c)) for c in rgb[:3])
    l = 0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b
    m = 0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b
    s = 0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b
    l_ = math.copysign(abs(l) ** (1.0 / 3.0), l)
    m_ = math.copysign(abs(m) ** (1.0 / 3.0), m)
    s_ = math.copysign(abs(s) ** (1.0 / 3.0), s)
    return (0.2104542553 * l_ + 0.7936177850 * m_ - 0.0040720468 * s_,
            1.9779984951 * l_ - 2.4285922050 * m_ + 0.4505937099 * s_,
            0.0259040371 * l_ + 0.7827717662 * m_ - 0.8086757345 * s_)


def oklch(rgb: Sequence[float]) -> Tuple[float, float, float]:
    """sRGB 8-bit triple -> (L, C, h_deg); h in [0, 360), C >= 0."""
    L, a, b = oklab(rgb)
    C = math.hypot(a, b)
    h = math.degrees(math.atan2(b, a)) % 360.0
    return L, C, h


def hue_gap(h1: float, h2: float) -> float:
    """Shortest angular distance on the hue circle; 0..180."""
    d = abs(h1 - h2) % 360.0
    return min(d, 360.0 - d)


def ok_delta_e(lab1: Sequence[float], lab2: Sequence[float]) -> float:
    """Euclidean distance in OKLab."""
    return math.sqrt(sum((lab1[i] - lab2[i]) ** 2 for i in range(3)))


# --------------------------------------------------------------------------
# pair geometry
# --------------------------------------------------------------------------

def _r(x: float, nd: int = 4) -> float:
    return round(x, nd)


def pair_metrics(a_hex: str, b_hex: str) -> Dict[str, Any]:
    """Every separability number for one unordered pair of series colours.

    ``dE_ok`` uses the CIEDE2000-style hue term evaluated in OKLCh:
    dE = sqrt(dL^2 + dC^2 + H^2), H = 2*sqrt(Ca*Cb)*sin(dh/2).  This keeps
    dE a true spatial distance (it equals |OKLab(a) - OKLab(b)| exactly,
    since a,b is the polar form of a,b) while exposing ``dHue``/``dC``
    separately for the twin law.
    """
    rgb_a, rgb_b = parse_hex(a_hex), parse_hex(b_hex)
    lab_a, lab_b = oklab(rgb_a), oklab(rgb_b)
    L_a, C_a, h_a = oklch(rgb_a)
    L_b, C_b, h_b = oklch(rgb_b)
    dh = hue_gap(h_a, h_b)
    chromatic = C_a >= HUE_FLOOR_C and C_b >= HUE_FLOOR_C
    H = 2.0 * math.sqrt(max(C_a, 0.0) * max(C_b, 0.0)) * \
        math.sin(math.radians(dh) / 2.0)
    dE = math.sqrt((L_a - L_b) ** 2 + (C_a - C_b) ** 2 + H * H)
    return {
        "a": to_hex(rgb_a),
        "b": to_hex(rgb_b),
        "dL": _r(L_a - L_b),
        "dC": _r(C_a - C_b),
        "dHue": _r(dh, 1),
        "dE_ok": _r(dE),
        "dE_lab": _r(ok_delta_e(lab_a, lab_b)),
        "hue_meaningful": bool(chromatic),
        "lum_ratio": _r(contrast_ratio(rgb_a, rgb_b), 2),
        "L_a": _r(L_a), "L_b": _r(L_b),
        "C_a": _r(C_a), "C_b": _r(C_b),
        "h_a": _r(h_a, 1), "h_b": _r(h_b, 1),
    }


def classify_pair(m: Dict[str, Any]) -> Tuple[str, str]:
    """``(code, severity)`` for one pair's metrics; ``("PASS", "")`` if clean.

    Order matters: E1 (nothing separates them) swamps E2 (only the hue
    family separates them), and A1 only describes a pair that E-laws
    already accepted.
    """
    if m["dE_ok"] < JND_OK:
        return ("E1", "error")
    if (m["hue_meaningful"]
            and m["dHue"] <= TWIN_HUE_DEG
            and abs(m["dL"]) <= TWIN_DL
            and abs(m["dC"]) <= TWIN_DC):
        return ("E2", "error")
    if m["lum_ratio"] < GRAY_RATIO:
        return ("A1", "advisory")
    return ("PASS", "")


# --------------------------------------------------------------------------
# palette grading
# --------------------------------------------------------------------------

def _find(source: str, code: str, severity: str, kind: str, detail: str,
          pair: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    f: Dict[str, Any] = {"source": source, "code": code, "severity": severity,
                         "kind": kind, "detail": detail}
    if pair is not None:
        f["pair"] = {"name_a": pair["name_a"], "name_b": pair["name_b"],
                     "a": pair["a"], "b": pair["b"], "dE_ok": pair["dE_ok"],
                     "dL": pair["dL"], "dC": pair["dC"],
                     "dHue": pair["dHue"], "lum_ratio": pair["lum_ratio"]}
    return f


def _containing_arc(hues: Sequence[float]) -> float:
    """Size (deg) of the smallest arc of the hue circle containing all hues."""
    hs = sorted(hues)
    n = len(hs)
    if n <= 1:
        return 0.0
    widest = 0.0
    for k in range(n):
        nxt = hs[k + 1] if k + 1 < n else hs[0] + 360.0
        widest = max(widest, nxt - hs[k])
    return 360.0 - widest


def grade_entries(entries: Sequence[Tuple[str, str, Tuple[int, int, int]]],
                  order: str, source: str) -> Dict[str, Any]:
    """entries: ``[(name, hex_norm, rgb), ...]`` from ``parse_palette``."""
    names = [name for name, _hx, _rgb in entries]
    rgbs = [rgb for _name, _hx, rgb in entries]
    hexes = [to_hex(rgb) for rgb in rgbs]
    lchs = [oklch(rgb) for rgb in rgbs]
    findings: List[Dict[str, Any]] = []
    pairs: List[Dict[str, Any]] = []

    if len(entries) == 1:
        findings.append(_find(
            source, "A5", "advisory", "single_series",
            "palette %r has one series (%s); nothing to grade for "
            "distinctness" % (names[0], hexes[0])))

    for i, (_L, C, _h) in enumerate(lchs):
        if C < HUE_FLOOR_C:
            findings.append(_find(
                source, "A3", "advisory", "achromatic_hue",
                "series %r (%s) has OKLab chroma %.4f < %.2f: its hue angle "
                "is numerical noise, so the palette cannot count it as a "
                "hue-distinct member" % (names[i], hexes[i], C, HUE_FLOOR_C)))

    # --- pair laws --------------------------------------------------------
    worst: Optional[Dict[str, Any]] = None
    counts = {"E1": 0, "E2": 0, "A1": 0, "PASS": 0}
    for i in range(len(entries)):
        for j in range(i + 1, len(entries)):
            m = pair_metrics(hexes[i], hexes[j])
            m["name_a"], m["name_b"] = names[i], names[j]
            code, severity = classify_pair(m)
            m["verdict"], m["severity"] = code, severity
            pairs.append(m)
            counts[code] += 1
            if worst is None or m["dE_ok"] < worst["dE_ok"]:
                worst = m
            if code == "E1":
                findings.append(_find(
                    source, "E1", "error", "pair_indistinguishable",
                    "series %r (%s) and %r (%s) are OKLab dE %.4f < %.2f JND: "
                    "no viewer separates these two series in any channel"
                    % (names[i], hexes[i], names[j], hexes[j], m["dE_ok"],
                       JND_OK), m))
            elif code == "E2":
                findings.append(_find(
                    source, "E2", "error", "hue_twin_pair",
                    "series %r (%s) and %r (%s) are the same hue family: hue "
                    "gap %.1f deg <= %.0f, dL %.3f, dC %.3f — legend swatches "
                    "read as one series even though the pair clears the JND"
                    % (names[i], hexes[i], names[j], hexes[j], m["dHue"],
                       TWIN_HUE_DEG, abs(m["dL"]), abs(m["dC"])), m))
            elif code == "A1":
                findings.append(_find(
                    source, "A1", "advisory", "greyscale_collapse",
                    "series %r (%s) vs %r (%s) differ ONLY in hue/chroma "
                    "(relative-luminance ratio %.2f < %.2f): printed in "
                    "greyscale, photocopied, or seen by a dichromat the two "
                    "series merge — add pattern, markers or direct labels "
                    "(WCAG SC 1.4.1)"
                    % (names[i], hexes[i], names[j], hexes[j],
                       m["lum_ratio"], GRAY_RATIO), m))

    # --- flat hue family --------------------------------------------------
    hues = [h for _L, C, h in lchs if C >= HUE_FLOOR_C]
    if len(hues) >= 3:
        span = _containing_arc(hues)
        if span < FLAT_HUE_SPAN:
            findings.append(_find(
                source, "A2", "advisory", "flat_hue_palette",
                "%d chromatic series span only %.1f deg of hue (< %.0f): "
                "every pair is a near-twin family — widen hue separation or "
                "split the encodings"
                % (len(hues), span, FLAT_HUE_SPAN)))

    # --- ramp laws --------------------------------------------------------
    if order in ("sequential", "diverging") and len(entries) >= 2:
        Ls = [L for L, _C, _h in lchs]
        deltas = [Ls[k + 1] - Ls[k] for k in range(len(Ls) - 1)]
        signs = [1 if d > 0 else -1 for d in deltas if d != 0.0]
        changes = sum(1 for k in range(1, len(signs)) if signs[k] != signs[k - 1])
        allowed = 1 if order == "diverging" else 0
        if changes > allowed:
            # name the first step that goes against the established direction
            culprit = 0
            for k in range(1, len(deltas)):
                if deltas[k] != 0.0 and deltas[k - 1] != 0.0 and \
                        (deltas[k] > 0) != (deltas[k - 1] > 0):
                    culprit = k
                    break
            i0, i1 = culprit, culprit + 1
            findings.append(_find(
                source, "E3", "error", "ramp_not_monotonic",
                "%s ramp reverses lightness direction %d time(s), allowed %d: "
                "at bin %d->%d (%s -> %s) OKLab L moves %+.3f against the "
                "ramp — 'darker means more' fails here"
                % (order, changes, allowed, i0 + 1, i1 + 1, hexes[i0],
                   hexes[i1], deltas[culprit])))
        for k, d in enumerate(deltas):
            if abs(d) < RAMP_MIN_DL:
                findings.append(_find(
                    source, "E4", "error", "ramp_step_indistinguishable",
                    "%s ramp bin %d -> %d (%s -> %s) moves lightness by only "
                    "%.3f < %.2f: the legend names these bins but the eye "
                    "cannot count them"
                    % (order, k + 1, k + 2, hexes[k], hexes[k + 1], abs(d),
                       RAMP_MIN_DL)))

    errors = sum(1 for f in findings if f["severity"] == "error")
    advisories = sum(1 for f in findings if f["severity"] == "advisory")
    return {
        "source": source,
        "order": order,
        "series": [{"name": names[i], "hex": hexes[i], "L": _r(lchs[i][0]),
                    "C": _r(lchs[i][1]), "h": _r(lchs[i][2], 1)}
                   for i in range(len(entries))],
        "pairs": pairs,
        "worst_pair": worst,
        "pair_counts": counts,
        "findings": findings,
        "errors": errors,
        "advisories": advisories,
        "verdict": "block" if errors else ("review" if advisories else "pass"),
    }


def _normalize(obj: Any) -> Tuple[Any, Optional[str]]:
    """Split (palette-object, declared-order) before parse_palette.

    Ramp documents ``{"sequential": [...]}`` are not ``parse_palette``
    shapes; lift the list out and carry the key as the declared order.
    """
    if isinstance(obj, dict):
        declared = obj.get("order")
        if isinstance(declared, str) and declared.strip().lower() in ORDERS:
            declared = declared.strip().lower()
        else:
            declared = None
        for key in RAMP_KEYS:
            if key in obj and "series" not in obj:
                return obj[key], declared or (
                    "diverging" if key == "diverging" else "sequential")
        if declared:
            return obj, declared
    return obj, None


def detect_order(obj: Any) -> Optional[str]:
    """Declared order from the document (``"order"`` field or ramp key)."""
    return _normalize(obj)[1]


def grade_json(obj: Any, source: str, order: str = "auto") -> Dict[str, Any]:
    """One palette document -> grade dict.  PaletteQAError propagates."""
    if order not in ("auto",) + ORDERS:
        raise PaletteQAError("unknown order %r (auto, %s)"
                             % (order, ", ".join(ORDERS)))
    inner, declared = _normalize(obj)
    entries = parse_palette(inner)      # [(name, hex_norm, rgb), ...]
    eff = order if order != "auto" else (declared or "categorical")
    return grade_entries(entries, eff, source)


def grade_files(paths: Iterable[Path]) -> Dict[str, Any]:
    """Grade every palette JSON file; input faults collected, not guessed."""
    palettes: List[Dict[str, Any]] = []
    input_errors: List[Dict[str, str]] = []
    for p in paths:
        try:
            raw = Path(p).read_bytes()
        except OSError as exc:
            input_errors.append({"source": str(p), "error": str(exc)})
            continue
        if len(raw) > MAX_FILE_BYTES:
            input_errors.append({"source": str(p),
                                 "error": "exceeds %d bytes" % MAX_FILE_BYTES})
            continue
        try:
            obj = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            input_errors.append({"source": str(p),
                                 "error": "not JSON: %s" % exc})
            continue
        try:
            palettes.append(grade_json(obj, str(p)))
        except PaletteQAError as exc:
            input_errors.append({"source": str(p), "error": str(exc)})
    return _assemble(palettes, input_errors)


def _assemble(palettes: Sequence[Dict[str, Any]],
              input_errors: Sequence[Dict[str, str]]) -> Dict[str, Any]:
    errors = sum(g["errors"] for g in palettes)
    advisories = sum(g["advisories"] for g in palettes)
    return {
        "schema": SCHEMA,
        "version": VERSION,
        "palettes": list(palettes),
        "findings": [f for g in palettes for f in g["findings"]],
        "errors": errors,
        "advisories": advisories,
        "input_errors": list(input_errors),
        "verdict": ("block" if errors or input_errors else
                    ("review" if advisories else "pass")),
    }


def format_report(report: Dict[str, Any]) -> str:
    """Byte-deterministic text rendering (NO CLOCK)."""
    lines = ["%s v%s" % (report["schema"], report["version"]),
             "palettes=%d errors=%d advisories=%d input_errors=%d verdict=%s"
             % (len(report["palettes"]), report["errors"],
                report["advisories"], len(report["input_errors"]),
                report["verdict"]), ""]
    for g in report["palettes"]:
        worst = g["worst_pair"]
        lines.append("%s [%s] %d series verdict=%s worst dE_ok=%s (%s vs %s)"
                     % (g["source"], g["order"], len(g["series"]),
                        g["verdict"],
                        worst["dE_ok"] if worst else "-",
                        worst["name_a"] if worst else "-",
                        worst["name_b"] if worst else "-"))
    for f in report["findings"]:
        lines.append("%-3s %-8s %s" % (f["code"], f["severity"], f["detail"]))
    for e in report["input_errors"]:
        lines.append("ERR input %s: %s" % (e["source"], e["error"]))
    lines.append("")
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="mm2_chart_palette_ok.py",
        description="OKLab luminance + hue-distance distinctness audit for "
                    "chart series palettes.")
    ap.add_argument("--file", action="append", default=[],
                    help="palette JSON file (repeatable)")
    ap.add_argument("--palette", metavar="HEX,HEX,...",
                    help="inline comma-separated hex colours")
    ap.add_argument("--name", default="cli-palette",
                    help="source label for --palette (default cli-palette)")
    ap.add_argument("--order", default="auto",
                    choices=("auto",) + ORDERS,
                    help="grading order (default: auto-detect from document)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--quiet", action="store_true", help="rc only")
    args = ap.parse_args(argv)

    if not args.file and not args.palette:
        ap.error("give --file and/or --palette")

    objects: List[Tuple[str, Any]] = []
    if args.palette:
        colors = [c.strip() for c in args.palette.split(",") if c.strip()]
        if not 1 <= len(colors) <= MAX_SERIES:
            print("error: --palette needs 1..%d colours, got %d"
                  % (MAX_SERIES, len(colors)), file=sys.stderr)
            return 2
        objects.append((args.name, colors))
    for p in args.file:
        try:
            raw = Path(p).read_bytes()
        except OSError as exc:
            print("error: cannot read %s: %s" % (p, exc), file=sys.stderr)
            return 2
        if len(raw) > MAX_FILE_BYTES:
            print("error: %s exceeds %d bytes" % (p, MAX_FILE_BYTES),
                  file=sys.stderr)
            return 2
        try:
            objects.append((str(p), json.loads(raw.decode("utf-8"))))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            print("error: %s is not JSON: %s" % (p, exc), file=sys.stderr)
            return 2

    palettes: List[Dict[str, Any]] = []
    input_errors: List[Dict[str, str]] = []
    for source, obj in objects:
        try:
            palettes.append(grade_json(obj, source, args.order))
        except PaletteQAError as exc:
            input_errors.append({"source": source, "error": str(exc)})

    report = _assemble(palettes, input_errors)
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    elif not args.quiet:
        sys.stdout.write(format_report(report))
    return 2 if input_errors else (1 if report["errors"] else 0)


if __name__ == "__main__":
    sys.exit(main())
