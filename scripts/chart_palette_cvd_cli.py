#!/usr/bin/env python3
r"""chart_palette_cvd_cli.py — mm2 W329: does a categorical chart palette
survive deuteranopia and protanopia?

Pure stdlib, offline, read-only except --json-out/--md-out. Reads chart
palette JSON (hex colours), simulates each colour under Machado, Oliveira &
Fernandes (2009) physiologically-based CVD matrices, and convicts pairs that
lose their separation. No network, no clock, no third-party imports, no image
decoding.

COLLISION MAP (incumbents read 2026-12-28 before writing a line)
----------------------------------------------------------------
  tools/check_chart_palette_contrast.py  (repo incumbent) owns the NORMAL-VISION
      legibility of the same palette object: series vs background (C1, SC
      1.4.11 3:1), text roles (C3/C4), duplicate colours, unparseable colours.
      It never simulates a CVD; every ratio it prints is what a trichromat
      sees.
  scripts/wcag_palette_contrast_cli.py   token-pair contrast, no palette
      object, no simulation.
  scripts/check_svg_contrast.py / check_contrast_pairs.py / check_color_contrast.py
      rendered fills, markdown pairs, CSS rule blocks.
Unowned, shipped here: the SIMULATED-PAIR axis. Two colours that clear 3:1
against the background and are not duplicates can still project onto the same
point of a dichromat's gamut, and the incumbent reports them clean because it
only ever computes trichromatic luminance.

NON-OVERLAP RULES
-----------------
  * Background is NEVER audited here. Series-vs-background contrast under
    simulation is the incumbent's law C1 territory; this tool reads
    ``background`` only to count it (`backgrounds_ignored` census) so a
    palette's background coverage is not silently claimed.
  * Duplicate colours are not a separate law: they fall out of D1 with
    delta_e 0.0 (and the incumbent's C4 still owns the trichromatic wording).
  * Only hex is accepted. ``rgba()``/``hsl()``/named colours are X1 errors
    rather than guesses — the incumbent makes the same call, and a simulated
    colour computed from a wrong parse is worse than a refusal.

MODEL
-----
  sRGB 8-bit -> linear RGB (IEC 61966-2-1 piecewise, 0.04045 breakpoint),
  Machado 2009 3x3 applied to LINEAR RGB, result clamped to [0,1], then
      * WCAG 2.2 relative luminance  Y = 0.2126 R + 0.7152 G + 0.0722 B
      * CIELAB (D65, sRGB primaries) -> CIE76 dE*ab
  Matrices: severity 0..100 in steps of 10, linear interpolation between
  steps, transcribed from the Machado et al. 2009 supplementary data as
  vendored by colorspacious (colorspacious/cvd.py, fetched 2026-12-28);
  doi:10.1109/TVCG.2009.113. Severity 0 is the identity, so severity sweeps
  reproduce the trichromatic numbers this tool reports as `delta_e_normal`.

FLOORS (both knobs; defaults and their grounding)
-------------------------------------------------
  --min-delta-e          2.3   CIE76 dE*ab ~= 2.3 is the just-noticeable
                               difference (Wikipedia "Color difference",
                               fetched 2026-12-28, citing the CIE76 JND
                               revision). Below it the pair is not reliably
                               distinguishable at any size, by any viewer.
  --min-luminance-ratio  1.09  DERIVED, not published: the WCAG ratio two
                               neutral greys show at dL* = 2.3, i.e. the
                               lightness separation a JND corresponds to in
                               ratio terms, measured over L* = 10..90 as
                               1.0532 1.0764 1.0875 1.0889 1.0851 1.0794
                               1.0734 1.0676 1.0624 — it peaks at 1.0889
                               (L* = 40), so 1.09 is the strictest value the
                               JND implies anywhere in the range. A pair below
                               it has no reliable LIGHTNESS cue for a
                               dichromat; set 0 to disable the law.

LAWS (one row per root cause; errors move rc; --strict-advisories gates A*)
---------------------------------------------------------------------------
  D1 pair_below_jnd               ERROR simulated dE*ab < --min-delta-e for
        that CVD type/severity: the two series are the same colour to that
        viewer. The report also carries delta_e_normal so the collapse the
        simulation caused is visible.
  D2 pair_below_luminance_floor   ERROR simulated WCAG luminance ratio <
        --min-luminance-ratio: distinguishable only by residual chroma (the
        blue-yellow axis survives red-green loss), which is not a cue a
        categorical encoding may rely on alone.
  X1 colour_unparseable           ERROR not a hex colour (#rgb/#rgba/#rrggbb/
        #rrggbbaa); X1 colour_translucent is the same law for a hex carrying
        alpha < 1, which has no single simulated colour.
  A1 unrequested_severity_trip    ADVISORY the pair clears every floor at the
        requested severities but trips D1/D2 at some other 10% step; the WORST
        such step is reported. Anomalous trichromats (~5% of men,
        deuteranomaly spectrum) outnumber dichromats, and Machado's
        interpolated matrices do not collapse monotonically — severity 0 is
        the trichromatic baseline.
  A2 no_pairs_in_scope            ADVISORY fewer than two parseable colours, so
        no pair exists; never a silent green.

EXIT CODES
----------
  0 clean (advisory-only) | 1 any D*/X1 error, or any advisory under
  --strict-advisories | 2 input law: no --root/--file, path missing, file not
  JSON, palette not an object/array, bad knob | 3 boundary: protected tree
  refused (path never echoed) or raw RFC1918 literal in an argument.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

TOOL = "chart_palette_cvd_cli"
VERSION = "1.0.0"
SCHEMA = "l3-portfolio/chart-palette-cvd/v1"

MIN_DELTA_E_DEFAULT = 2.3
MIN_LUMINANCE_RATIO_DEFAULT = 1.09
DEFAULT_SEVERITIES = (100,)

HEX_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{4}|"
                    r"[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")
LAN_RE = re.compile(
    r"(?<![\d.])(?:"
    r"10(?:\.\d{1,3}){3}"
    r"|192\.168(?:\.\d{1,3}){2}"
    r"|172\.(?:1[6-9]|2\d|3[01])(?:\.\d{1,3}){2}"
    r")(?![\d.])")
PROTECTED_PREFIXES = ("/home/jonathon/ZWork", "/home/jonathon/Probate",
                      "/mnt/backup")

# Machado, Oliveira & Fernandes (2009), severity 0..100 step 10, linear RGB.
_M = {
    "protanopia": (
        ((1.000000, 0.000000, -0.000000), (0.000000, 1.000000, 0.000000),
         (-0.000000, -0.000000, 1.000000)),
        ((0.856167, 0.182038, -0.038205), (0.029342, 0.955115, 0.015544),
         (-0.002880, -0.001563, 1.004443)),
        ((0.734766, 0.334872, -0.069637), (0.051840, 0.919198, 0.028963),
         (-0.004928, -0.004209, 1.009137)),
        ((0.630323, 0.465641, -0.095964), (0.069181, 0.890046, 0.040773),
         (-0.006308, -0.007724, 1.014032)),
        ((0.539009, 0.579343, -0.118352), (0.082546, 0.866121, 0.051332),
         (-0.007136, -0.011959, 1.019095)),
        ((0.458064, 0.679578, -0.137642), (0.092785, 0.846313, 0.060902),
         (-0.007494, -0.016807, 1.024301)),
        ((0.385450, 0.769005, -0.154455), (0.100526, 0.829802, 0.069673),
         (-0.007442, -0.022190, 1.029632)),
        ((0.319627, 0.849633, -0.169261), (0.106241, 0.815969, 0.077790),
         (-0.007025, -0.028051, 1.035076)),
        ((0.259411, 0.923008, -0.182420), (0.110296, 0.804340, 0.085364),
         (-0.006276, -0.034346, 1.040622)),
        ((0.203876, 0.990338, -0.194214), (0.112975, 0.794542, 0.092483),
         (-0.005222, -0.041043, 1.046265)),
        ((0.152286, 1.052583, -0.204868), (0.114503, 0.786281, 0.099216),
         (-0.003882, -0.048116, 1.051998)),
    ),
    "deuteranopia": (
        ((1.000000, 0.000000, -0.000000), (0.000000, 1.000000, 0.000000),
         (-0.000000, -0.000000, 1.000000)),
        ((0.866435, 0.177704, -0.044139), (0.049567, 0.939063, 0.011370),
         (-0.003453, 0.007233, 0.996220)),
        ((0.760729, 0.319078, -0.079807), (0.090568, 0.889315, 0.020117),
         (-0.006027, 0.013325, 0.992702)),
        ((0.675425, 0.433850, -0.109275), (0.125303, 0.847755, 0.026942),
         (-0.007950, 0.018572, 0.989378)),
        ((0.605511, 0.528560, -0.134071), (0.155318, 0.812366, 0.032316),
         (-0.009376, 0.023176, 0.986200)),
        ((0.547494, 0.607765, -0.155259), (0.181692, 0.781742, 0.036566),
         (-0.010410, 0.027275, 0.983136)),
        ((0.498864, 0.674741, -0.173604), (0.205199, 0.754872, 0.039929),
         (-0.011131, 0.030969, 0.980162)),
        ((0.457771, 0.731899, -0.189670), (0.226409, 0.731012, 0.042579),
         (-0.011595, 0.034333, 0.977261)),
        ((0.422823, 0.781057, -0.203881), (0.245752, 0.709602, 0.044646),
         (-0.011843, 0.037423, 0.974421)),
        ((0.392952, 0.823610, -0.216562), (0.263559, 0.690210, 0.046232),
         (-0.011910, 0.040281, 0.971630)),
        ((0.367322, 0.860646, -0.227968), (0.280085, 0.672501, 0.047413),
         (-0.011820, 0.042940, 0.968881)),
    ),
}
CVD_TYPES = tuple(sorted(_M))
SEVERITY_STEPS = tuple(range(0, 101, 10))


class InputLaw(Exception):
    """rc 2 — invocation or input problem."""


class BoundaryLaw(Exception):
    """rc 3 — protected tree or LAN literal."""


# ------------------------------------------------------------------ boundary
def check_boundary_arg(raw: str) -> None:
    for pre in PROTECTED_PREFIXES:
        if str(raw).startswith(pre):
            raise BoundaryLaw("protected tree refused")
    if LAN_RE.search(str(raw)):
        raise BoundaryLaw("raw LAN address in argument")


def atomic_write(path: Path, payload: str) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(payload, encoding="utf-8")
    tmp.replace(path)


# -------------------------------------------------------------------- colour
def parse_hex(value: Any) -> Optional[Tuple[Tuple[int, int, int], float]]:
    """``((r, g, b), alpha)`` for a hex colour, else ``None``."""
    if not isinstance(value, str) or not HEX_RE.match(value):
        return None
    d = value[1:]
    if len(d) in (3, 4):
        d = "".join(ch * 2 for ch in d)
    rgb = tuple(int(d[i:i + 2], 16) for i in (0, 2, 4))
    alpha = int(d[6:8], 16) / 255.0 if len(d) == 8 else 1.0
    return rgb, alpha  # type: ignore[return-value]


def _linearise(c8: int) -> float:
    c = c8 / 255.0
    if c <= 0.04045:
        return c / 12.92
    return ((c + 0.055) / 1.055) ** 2.4


def _delinearise(x: float) -> float:
    if x <= 0.0031308:
        return 12.92 * x
    return 1.055 * (x ** (1.0 / 2.4)) - 0.055


def to_linear(rgb: Sequence[int]) -> Tuple[float, float, float]:
    r, g, b = (_linearise(c) for c in rgb)
    return (r, g, b)


def machado_matrix(cvd_type: str, severity: float) -> Tuple[Tuple[float, ...], ...]:
    """Interpolated 3x3 for ``severity`` in [0, 100] (colorspacious recipe)."""
    if not 0.0 <= severity <= 100.0:
        raise InputLaw("severity must be within [0, 100]")
    table = _M[cvd_type]
    low = int(severity // 10) * 10
    if low >= 100:
        return table[10]
    frac = (severity - low) / 10.0
    lo, hi = table[low // 10], table[low // 10 + 1]
    return tuple(
        tuple((1.0 - frac) * a + frac * b for a, b in zip(row_a, row_b))
        for row_a, row_b in zip(lo, hi)
    )


def simulate(lin: Sequence[float], matrix: Sequence[Sequence[float]]
             ) -> Tuple[float, float, float]:
    """Apply a CVD matrix to linear RGB and clamp the result to [0, 1]."""
    out = []
    for row in matrix:
        v = row[0] * lin[0] + row[1] * lin[1] + row[2] * lin[2]
        out.append(min(1.0, max(0.0, v)))
    return (out[0], out[1], out[2])


def relative_luminance(lin: Sequence[float]) -> float:
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def luminance_ratio(la: float, lb: float) -> float:
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


_WHITE = (0.95047, 1.00000, 1.08883)
_EPS = (6.0 / 29.0) ** 3


def _f(t: float) -> float:
    if t > _EPS:
        return t ** (1.0 / 3.0)
    return t / (3.0 * (6.0 / 29.0) ** 2) + 4.0 / 29.0


def to_lab(lin: Sequence[float]) -> Tuple[float, float, float]:
    r, g, b = lin
    x = 0.4124564 * r + 0.3575761 * g + 0.1804375 * b
    y = 0.2126729 * r + 0.7151522 * g + 0.0721750 * b
    z = 0.0193339 * r + 0.1191920 * g + 0.9503041 * b
    fx, fy, fz = _f(x / _WHITE[0]), _f(y / _WHITE[1]), _f(z / _WHITE[2])
    return (116.0 * fy - 16.0, 500.0 * (fx - fy), 200.0 * (fy - fz))


def delta_e76(lab_a: Sequence[float], lab_b: Sequence[float]) -> float:
    return math.sqrt(sum((a - b) ** 2 for a, b in zip(lab_a, lab_b)))


def to_hex8(lin: Sequence[float]) -> str:
    return "#%02x%02x%02x" % tuple(
        int(round(min(1.0, max(0.0, _delinearise(v))) * 255)) for v in lin)


# ------------------------------------------------------------------- parsing
def extract_entries(data: Any, path: str) -> List[Any]:
    """Colour entries from a palette object or a bare JSON array."""
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for key in ("series", "palette", "colors", "colours"):
            val = data.get(key)
            if isinstance(val, list):
                return val
        raise InputLaw("%s: no series/palette/colors array" % path)
    raise InputLaw("%s: palette is neither an object nor an array" % path)


def entry_name(entry: Any, index: int) -> str:
    if isinstance(entry, dict):
        for key in ("name", "id", "label"):
            if isinstance(entry.get(key), str) and entry[key].strip():
                return entry[key]
    return "series[%d]" % index


def entry_colour(entry: Any) -> Any:
    if isinstance(entry, dict):
        return entry.get("color", entry.get("colour", entry.get("value")))
    return entry


# ------------------------------------------------------------------ auditing
def _row(**kw: Any) -> Dict[str, Any]:
    row = {"file": "", "palette": "", "law": "", "code": "", "cvd": "",
           "severity": None, "a": "", "b": "", "colour_a": "",
           "colour_b": "", "delta_e": None, "delta_e_normal": None,
           "luminance_ratio": None, "limit": None, "detail": ""}
    row.update(kw)
    return row


def audit_palette(data: Any, path: str, min_delta_e: float,
                  min_lum_ratio: float,
                  severities: Sequence[float]) -> Dict[str, Any]:
    """Audit one parsed palette. Pure function of its arguments."""
    findings: List[Dict[str, Any]] = []
    advisories: List[Dict[str, Any]] = []
    raw = extract_entries(data, path)
    palette = path.rsplit("/", 1)[-1]
    backgrounds = 1 if isinstance(data, dict) and "background" in data else 0

    entries: List[Tuple[str, str, Tuple[float, float, float]]] = []
    for idx, entry in enumerate(raw):
        name = entry_name(entry, idx)
        raw_colour = entry_colour(entry)
        parsed = parse_hex(raw_colour)
        if parsed is None:
            findings.append(_row(
                file=path, palette=palette, law="X1", code="colour_unparseable",
                a=name, colour_a=raw_colour if isinstance(raw_colour, str) else "",
                detail="%s: colour %r is not a hex colour (#rgb, #rgba, #rrggbb "
                       "or #rrggbbaa)" % (name, raw_colour)))
            continue
        rgb, alpha = parsed
        if alpha < 1.0:
            findings.append(_row(
                file=path, palette=palette, law="X1", code="colour_translucent",
                a=name, colour_a=raw_colour,
                detail="%s: colour %s carries alpha %.3f; an alpha-blended mark "
                       "has no single simulated colour, so it is refused rather "
                       "than guessed" % (name, raw_colour, alpha)))
            continue
        entries.append((name, raw_colour, to_linear(rgb)))

    pairs = 0
    if len(entries) < 2:
        advisories.append(_row(
            file=path, palette=palette, law="A2", code="no_pairs_in_scope",
            detail="%d parseable colour(s): no pair exists, so no separation "
                   "claim is made" % len(entries)))
    for i in range(len(entries)):
        for j in range(i + 1, len(entries)):
            pairs += 1
            na, ca, la = entries[i]
            nb, cb, lb = entries[j]
            lab_a, lab_b = to_lab(la), to_lab(lb)
            de_normal = delta_e76(lab_a, lab_b)
            for cvd in CVD_TYPES:
                tripped_requested = False
                for sev in severities:
                    mat = machado_matrix(cvd, sev)
                    sa, sb = simulate(la, mat), simulate(lb, mat)
                    de = delta_e76(to_lab(sa), to_lab(sb))
                    ratio = luminance_ratio(relative_luminance(sa),
                                            relative_luminance(sb))
                    base = dict(file=path, palette=palette, cvd=cvd,
                                severity=sev, a=na, b=nb, colour_a=ca,
                                colour_b=cb, delta_e=round(de, 4),
                                delta_e_normal=round(de_normal, 4),
                                luminance_ratio=round(ratio, 4))
                    if de < min_delta_e:
                        tripped_requested = True
                        findings.append(_row(
                            law="D1", code="pair_below_jnd", limit=min_delta_e,
                            detail="%s vs %s: simulated dE*ab %.2f under %s "
                                   "severity %g is below the JND floor %.2f "
                                   "(trichromatic dE*ab %.2f); they are one "
                                   "colour to that viewer"
                                   % (na, nb, de, cvd, sev, min_delta_e,
                                      de_normal), **base))
                    if min_lum_ratio > 0 and ratio < min_lum_ratio:
                        tripped_requested = True
                        findings.append(_row(
                            law="D2", code="pair_below_luminance_floor",
                            limit=min_lum_ratio,
                            detail="%s vs %s: simulated luminance ratio %.3f "
                                   "under %s severity %g is below the floor "
                                   "%.2f; separation survives only on residual "
                                   "chroma" % (na, nb, ratio, cvd, sev,
                                               min_lum_ratio), **base))
                if tripped_requested:
                    continue
                worst: Optional[Dict[str, Any]] = None
                for sev in SEVERITY_STEPS:
                    if any(abs(sev - s) < 1e-9 for s in severities):
                        continue
                    mat = machado_matrix(cvd, float(sev))
                    sa, sb = simulate(la, mat), simulate(lb, mat)
                    de = delta_e76(to_lab(sa), to_lab(sb))
                    ratio = luminance_ratio(relative_luminance(sa),
                                            relative_luminance(sb))
                    tripped = [law for law, bad in (
                        ("D1", de < min_delta_e),
                        ("D2", min_lum_ratio > 0 and ratio < min_lum_ratio))
                        if bad]
                    if not tripped:
                        continue
                    # How far below the violated floors, as a fraction of the
                    # floor: 0.5 = half the floor left. Ranked so a D2-only
                    # trip (large dE) competes fairly with a D1 trip.
                    short = min([de / min_delta_e for law in tripped
                                 if law == "D1" and min_delta_e > 0]
                                + [ratio / min_lum_ratio for law in tripped
                                   if law == "D2"])
                    if worst is None or short < worst["short"]:
                        worst = {"severity": sev, "delta_e": de, "ratio": ratio,
                                 "laws": tripped, "short": short}
                if worst is None:
                    continue
                sev = worst["severity"]
                de, ratio = worst["delta_e"], worst["ratio"]
                limit = (min_delta_e if "D1" in worst["laws"]
                         else min_lum_ratio)
                advisories.append(_row(
                    file=path, palette=palette, law="A1",
                    code="unrequested_severity_trip", cvd=cvd,
                    severity=sev, a=na, b=nb, colour_a=ca,
                    colour_b=cb, delta_e=round(de, 4),
                    delta_e_normal=round(de_normal, 4),
                    luminance_ratio=round(ratio, 4),
                    limit=limit,
                    detail="%s vs %s clears every floor at the requested "
                           "severities but trips %s at the %s severity %d "
                           "(dE*ab %.2f, luminance ratio %.3f), the worst step "
                           "outside the requested set; severity 0 is the "
                           "trichromatic baseline"
                           % (na, nb, "+".join(worst["laws"]), cvd, sev, de,
                              ratio)))
    return {"file": path, "palette": palette, "findings": findings,
            "advisories": advisories, "colours": len(entries),
            "pairs": pairs, "backgrounds_ignored": backgrounds}


def _sort_key(row: Dict[str, Any]) -> Tuple[Any, ...]:
    return (row["file"], row["palette"], row["law"], row["cvd"],
            -1.0 if row["severity"] is None else float(row["severity"]),
            row["a"], row["b"], row["code"])


def build_payload(paths: Sequence[Path], min_delta_e: float,
                  min_lum_ratio: float, severities: Sequence[float],
                  top: int) -> Dict[str, Any]:
    findings: List[Dict[str, Any]] = []
    advisories: List[Dict[str, Any]] = []
    palettes = colours = pairs = backgrounds = 0
    per_file = []
    for path in paths:
        check_boundary_arg(str(path))
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError) as exc:
            raise InputLaw("%s: unreadable (%s)" % (path, exc.__class__.__name__))
        except json.JSONDecodeError as exc:
            raise InputLaw("%s: not JSON (%s at line %d)"
                           % (path, exc.msg, exc.lineno))
        res = audit_palette(data, str(path), min_delta_e, min_lum_ratio,
                            severities)
        palettes += 1
        colours += res["colours"]
        pairs += res["pairs"]
        backgrounds += res["backgrounds_ignored"]
        findings.extend(res["findings"])
        advisories.extend(res["advisories"])
        per_file.append({"file": str(path), "colours": res["colours"],
                         "pairs": res["pairs"]})
    findings.sort(key=_sort_key)
    advisories.sort(key=_sort_key)
    counts = {law: sum(1 for r in findings if r["law"] == law)
              for law in ("D1", "D2", "X1")}
    counts["A1"] = sum(1 for r in advisories if r["law"] == "A1")
    counts["A2"] = sum(1 for r in advisories if r["law"] == "A2")
    payload: Dict[str, Any] = {
        "schema": SCHEMA, "tool": TOOL, "version": VERSION,
        "thresholds": {"min_delta_e": min_delta_e,
                       "min_luminance_ratio": min_lum_ratio,
                       "severities": list(severities)},
        "counts": counts,
        "census": {"files_scanned": len(paths), "palettes": palettes,
                   "colours": colours, "pairs": pairs,
                   "pairs_evaluated": pairs * len(CVD_TYPES) * len(severities),
                   "backgrounds_ignored": backgrounds,
                   "unparseable": counts["X1"]},
        "files": per_file,
        "findings": findings[:top],
        "advisories": advisories[:top],
        "truncated": {"findings": max(0, len(findings) - top),
                      "advisories": max(0, len(advisories) - top)},
        "exit_code": 1 if any(counts[k] for k in ("D1", "D2", "X1")) else 0,
    }
    return payload


def render_md(payload: Dict[str, Any]) -> str:
    c, cen = payload["counts"], payload["census"]
    th = payload["thresholds"]
    out = ["# Chart palette CVD — %s" % SCHEMA, "",
           "tool `%s` v%s · palettes **%d** · colours **%d** · pairs **%d** · "
           "errors **%d** · advisories **%d**" % (
               TOOL, VERSION, cen["palettes"], cen["colours"], cen["pairs"],
               c["D1"] + c["D2"] + c["X1"], c["A1"] + c["A2"]), "",
           "Floors: `dE*ab >= %.2f` (CIE76 JND) · `luminance ratio >= %.2f` · "
           "severities `%s` · CVD types `%s`." % (
               th["min_delta_e"], th["min_luminance_ratio"],
               ", ".join("%g" % s for s in th["severities"]),
               ", ".join(CVD_TYPES)), "",
           "|law|file|cvd|sev|a|b|dE*ab|dE normal|lum ratio|limit|",
           "|-|-|-|-|-|-|-:|-:|-:|-:|"]
    for f in payload["findings"]:
        out.append("|%s %s|`%s`|`%s`|%s|%s|%s|%s|%s|%s|%s|" % (
            f["law"], f["code"], f["palette"], f["cvd"] or "-",
            "-" if f["severity"] is None else "%g" % f["severity"],
            f["a"], f["b"],
            "-" if f["delta_e"] is None else "%.2f" % f["delta_e"],
            "-" if f["delta_e_normal"] is None else "%.2f" % f["delta_e_normal"],
            "-" if f["luminance_ratio"] is None else "%.3f" % f["luminance_ratio"],
            "-" if f["limit"] is None else "%.2f" % f["limit"]))
    if not payload["findings"]:
        out.append("|_(none)_|||||||||||")
    out += ["", "## Advisories", "",
            "|law|file|cvd|sev|a|b|detail|", "|-|-|-|-|-|-|"]
    for a in payload["advisories"]:
        out.append("|%s %s|`%s`|`%s`|%s|%s|%s|%s|" % (
            a["law"], a["code"], a["palette"], a["cvd"] or "-",
            "-" if a["severity"] is None else "%g" % a["severity"],
            a["a"], a["b"], a["detail"].replace("|", "\\|")))
    if not payload["advisories"]:
        out.append("|_(none)_|||||||")
    out += ["", "Census: %d file(s), %d palette(s), %d colour(s), %d pair(s) × "
            "%d CVD type(s) × %d severity value(s) = %d pair evaluations; %d "
            "background(s) read but not audited (incumbent C1 owns "
            "series-vs-background); %d unparseable colour(s)." % (
                cen["files_scanned"], cen["palettes"], cen["colours"],
                cen["pairs"], len(CVD_TYPES), len(th["severities"]),
                cen["pairs_evaluated"], cen["backgrounds_ignored"],
                cen["unparseable"]), ""]
    return "\n".join(out)


def gather_files(roots: Sequence[Path], files: Sequence[Path]) -> List[Path]:
    out: List[Path] = []
    for f in files:
        if not f.is_file():
            raise InputLaw("%s: not a file" % f)
        out.append(f)
    for root in roots:
        if not root.is_dir():
            raise InputLaw("%s: not a directory" % root)
        out.extend(sorted(p for p in root.rglob("*.json") if p.is_file()))
    seen, uniq = set(), []
    for p in out:
        key = str(p)
        if key not in seen:
            seen.add(key)
            uniq.append(p)
    return uniq


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog=TOOL, description=(__doc__ or TOOL).splitlines()[0])
    ap.add_argument("--root", action="append", default=[])
    ap.add_argument("--file", action="append", default=[])
    ap.add_argument("--min-delta-e", type=float, default=MIN_DELTA_E_DEFAULT)
    ap.add_argument("--min-luminance-ratio", type=float,
                    default=MIN_LUMINANCE_RATIO_DEFAULT)
    ap.add_argument("--severities", default=",".join(
        "%g" % s for s in DEFAULT_SEVERITIES))
    ap.add_argument("--top", type=int, default=200)
    ap.add_argument("--json", action="store_true", dest="to_stdout")
    ap.add_argument("--json-out")
    ap.add_argument("--md-out")
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    ns = ap.parse_args(argv)
    try:
        if ns.top < 1:
            raise InputLaw("--top must be >= 1")
        if ns.min_delta_e < 0:
            raise InputLaw("--min-delta-e must be >= 0")
        if ns.min_luminance_ratio < 0:
            raise InputLaw("--min-luminance-ratio must be >= 0")
        if not ns.root and not ns.file:
            raise InputLaw("need at least one --root or --file")
        try:
            severities = [float(tok) for tok in ns.severities.split(",")
                          if tok.strip()]
        except ValueError:
            raise InputLaw("--severities must be comma-separated numbers")
        if not severities or any(not 0.0 <= s <= 100.0 for s in severities):
            raise InputLaw("--severities values must be within [0, 100]")
        for raw in ns.root + ns.file + [ns.json_out or "", ns.md_out or ""]:
            if raw:
                check_boundary_arg(raw)
        paths = gather_files([Path(r).expanduser() for r in ns.root],
                             [Path(f).expanduser() for f in ns.file])
        if not paths:
            raise InputLaw("no *.json palettes in scope (vacuous run)")
        payload = build_payload(paths, ns.min_delta_e, ns.min_luminance_ratio,
                                severities, ns.top)
        rc = payload["exit_code"]
        if ns.strict_advisories and (payload["counts"]["A1"]
                                     or payload["counts"]["A2"]):
            payload["exit_code"] = rc = 1
        blob = json.dumps(payload, sort_keys=True, indent=2,
                          ensure_ascii=False) + "\n"
        if ns.json_out:
            atomic_write(Path(ns.json_out), blob)
        if ns.md_out:
            atomic_write(Path(ns.md_out), render_md(payload))
        if ns.to_stdout or not (ns.json_out or ns.md_out):
            sys.stdout.write(blob)
        elif not ns.quiet:
            sys.stderr.write("%s: %d error(s), %d advisory(ies), %d palette(s)\n"
                             % (TOOL, payload["counts"]["D1"]
                                + payload["counts"]["D2"]
                                + payload["counts"]["X1"],
                                payload["counts"]["A1"]
                                + payload["counts"]["A2"],
                                payload["census"]["palettes"]))
        return rc
    except InputLaw as exc:
        sys.stderr.write("%s: input: %s\n" % (TOOL, exc))
        return 2
    except BoundaryLaw as exc:
        sys.stderr.write("%s: boundary: %s\n" % (TOOL, exc))
        return 3


if __name__ == "__main__":
    sys.exit(main())
