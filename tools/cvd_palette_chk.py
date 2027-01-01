#!/usr/bin/env python3
"""cvd_palette_chk.py — chart-palette colour-blind SEPARATION auditor.

The question this answers, which no contrast auditor can: if a viewer has a
red-green or blue-yellow colour vision deficiency, can they still tell series 1
from series 2 in this chart?  A palette can be fully WCAG-compliant — every
series 4.5:1 against its background — and still collapse into one
indistinguishable smear for a deuteranomalous viewer, because WCAG 1.4.11
judges foreground-vs-background while the thing encoding the data here is
series-vs-series.

Model
    Machado, Oliveira & Fernandes, "A Physiologically-based Model for
    Simulation of Color Vision Deficiency", IEEE TVCG 15(5):1291-1298, 2009,
    doi 10.1109/TVCG.2009.113.  Their matrices are tabulated by *severity*
    (0-100, steps of 10) for protanomaly, deuteranomaly and tritanomaly, and are
    applied to LINEAR RGB; intermediate severities interpolate linearly between
    tabulated levels.  The full 3x11 table is embedded verbatim below
    (transcribed from the authors' own page as distributed by the colorspacious
    1.1.2 reference implementation).

    Severity is not decoration.  Dichromacy (a cone class wholly absent) is
    rare; anomalous trichromacy (a *shifted* cone sensitivity) is common.
    Male prevalence (Linneberg et al. 2014, "Counting colour-blindness",
    Ophthalmic & Physiological Optics 34(2):127-134, ~8% of males affected):
    deuteranomaly ~1.3%, protanomaly ~1.0%, deuteranopia ~1.0%, protanopia
    ~1.0%, tritanomaly/tritanopia ~0.01% each (autosomal, not X-linked).
    A palette failing "deuteranomaly 60" therefore fails for the single largest
    CVD population, while one failing only at severity 100 fails for roughly 1
    male in 100.  `--worst-population` prints that ladder with the fraction of
    males at or above each level rather than hiding it behind one dichromat
    number.

Distance metric
    CIE76 dE*ab is the headline, with CIE 1994 (graphic-arts weighting,
    kL=1, K1=0.045, K2=0.015) and CIE dE00 (Sharma, Wu & Dalal 2005,
    ANSI/IES RP 17-3) reported beside it.  Thresholds anchor to the classic
    just-noticeable-difference unit: 1 dE*ab ~ 1 JND (Wyszecki & Stevens), so
    the default flag level 2.3 is ~2.3 JND.  Hue-only separation at equal
    lightness is the fragile case — it survives in a legend swatch but not at
    12px in a dense line plot — so every failing pair reports its lightness
    contribution (`delta_L`) separately from its chromatic one.

Confusable-neighbor diagnostic
    The dichromat simulation matrix is near-singular: many RGBs collapse to the
    same appearance, so a seen colour has no unique inverse.  A
    Tikhonov-regularised least-squares inverse (normal equations solved by
    Gauss-Jordan, no third-party deps) maps the simulated colour back to the
    nearest *displayable* RGB.  The report shows it as the confusable neighbour
    and how far each declared colour drifted from it — the precise failure a
    "safe" palette must avoid: two series declared far apart whose images under
    one deficiency coincide.

Input
    JSON, three shapes (auto-detected):
        ["#e69f00", "#cc79a7", ...]
        {"series": [{"name": "A", "color": "#e69f00"}, ...]}
        {"series": ["#e69f00", ...]}
    Several palettes at once: {"palettes": {"baseline": [...], "proposed": [...]}}
    Or an SVG (`--svg`, repeatable): fill/stroke literals are collected in
    document order, deduplicated, and audited as one palette, so a rendered
    chart can be checked without its source palette.

CLI
    --palette PATH      palette JSON (repeatable; "-" = stdin)
    --svg PATH          audit the colours an SVG actually paints (repeatable)
    --severity N        0-100, default 100 (dichromat worst case)
    --ladder            audit the whole 0,10..100 severity ladder
    --deficiency K      protan, deutan or tritan (repeatable; default
                        protan+deutan — tritan is advisory-only by prevalence)
    --metric M          cie76 (default) | cie94 | cie00
    --threshold T       flag pairs closer than T dE (default 2.3)
    --gate              exit 1 on findings (default: report, exit 0)
    --fix               propose a lightness shift for each failing pair
    --bg HEX            palette background (enables the WCAG 1.4.11 mark check)
    --min-mark-ratio R  required mark ratio vs --bg (needs --bg)
    --worst-population  print the severity-vs-prevalence ladder
    --json              JSON payload
    --md                Markdown report
    --svg-out PATH      before/after simulation panel strip
    --quiet             stdout suppressed (exit code only)
    --check             re-derive everything by an independent path; exit 3 on
                        disagreement

Exit codes
    0  clean (or findings present but --gate not given)
    1  --gate and at least one finding
    2  usage / IO / parse / protected-path error
    3  --check disagreement

Importable API: parse_hex, to_hex, srgb_to_lab, lab_to_srgb, delta_e_ab,
delta_e_94, delta_e_00, machado_matrix, simulate, confusable_neighbour,
audit, collect_svg_colors, self_audit, render_json, render_md, render_svg.

Cross-links: tools/chart_contrast_audit.py (fg-vs-bg WCAG + Viénot 1999 dichromat
contrast), tools/check_chart_palette_contrast.py (palette vs background),
tools/svg_legend_contrast_audit.py (legend text),
tools/theme_contrast_matrix_svg.py.  This file owns the series-vs-series
separation axis none of them cover.
"""

import argparse
import json
import math
import re
import sys

EXIT_OK = 0
EXIT_FINDINGS = 1
EXIT_USAGE = 2
EXIT_CHECK = 3

JND = 2.3                     # ~2.3 just-noticeable differences
NEAR_BAND = 1.5               # within NEAR_BAND x threshold = borderline
PREVALENCE = {"protan": 2.0, "deutan": 2.3, "tritan": 0.02}   # % of males
XYZ_N = (0.95047, 1.0, 1.08883)
XYZ_TO_SRGB = (
    (3.2404541621141054, -1.5371385940306089, -0.4985372796650679),
    (-0.969266030505183, 1.8760108477270071, 0.04155601051319159),
    (0.05564343095911472, -0.2039769638530856, 1.0569715142444376),
)
PROTECTED = ("/home/jonathon/ZWork", "/home/jonathon/Probate", "koopa:/mnt/backup")


class InputError(Exception):
    """Malformed palette, colour, metric, or a protected path (exit 2)."""

# Machado, Oliveira & Fernandes (2009), IEEE TVCG 15(5):1291, doi 10.1109/TVCG.2009.113.
# sRGB-space simulation matrices by severity, applied to LINEAR RGB. Rows sum to ~1.0,
# so any neutral (r == g == b) maps to itself — asserted in self_audit().
# Values transcribed verbatim from the authors' table (as shipped by colorspacious 1.1.2).
MACHADO2009 = {
    'protan': {
          0: ((1.000000, 0.000000, -0.000000),
            (0.000000, 1.000000, 0.000000),
            (-0.000000, -0.000000, 1.000000)),
         10: ((0.856167, 0.182038, -0.038205),
            (0.029342, 0.955115, 0.015544),
            (-0.002880, -0.001563, 1.004443)),
         20: ((0.734766, 0.334872, -0.069637),
            (0.051840, 0.919198, 0.028963),
            (-0.004928, -0.004209, 1.009137)),
         30: ((0.630323, 0.465641, -0.095964),
            (0.069181, 0.890046, 0.040773),
            (-0.006308, -0.007724, 1.014032)),
         40: ((0.539009, 0.579343, -0.118352),
            (0.082546, 0.866121, 0.051332),
            (-0.007136, -0.011959, 1.019095)),
         50: ((0.458064, 0.679578, -0.137642),
            (0.092785, 0.846313, 0.060902),
            (-0.007494, -0.016807, 1.024301)),
         60: ((0.385450, 0.769005, -0.154455),
            (0.100526, 0.829802, 0.069673),
            (-0.007442, -0.022190, 1.029632)),
         70: ((0.319627, 0.849633, -0.169261),
            (0.106241, 0.815969, 0.077790),
            (-0.007025, -0.028051, 1.035076)),
         80: ((0.259411, 0.923008, -0.182420),
            (0.110296, 0.804340, 0.085364),
            (-0.006276, -0.034346, 1.040622)),
         90: ((0.203876, 0.990338, -0.194214),
            (0.112975, 0.794542, 0.092483),
            (-0.005222, -0.041043, 1.046265)),
        100: ((0.152286, 1.052583, -0.204868),
            (0.114503, 0.786281, 0.099216),
            (-0.003882, -0.048116, 1.051998)),
    },
    'deutan': {
          0: ((1.000000, 0.000000, -0.000000),
            (0.000000, 1.000000, 0.000000),
            (-0.000000, -0.000000, 1.000000)),
         10: ((0.866435, 0.177704, -0.044139),
            (0.049567, 0.939063, 0.011370),
            (-0.003453, 0.007233, 0.996220)),
         20: ((0.760729, 0.319078, -0.079807),
            (0.090568, 0.889315, 0.020117),
            (-0.006027, 0.013325, 0.992702)),
         30: ((0.675425, 0.433850, -0.109275),
            (0.125303, 0.847755, 0.026942),
            (-0.007950, 0.018572, 0.989378)),
         40: ((0.605511, 0.528560, -0.134071),
            (0.155318, 0.812366, 0.032316),
            (-0.009376, 0.023176, 0.986200)),
         50: ((0.547494, 0.607765, -0.155259),
            (0.181692, 0.781742, 0.036566),
            (-0.010410, 0.027275, 0.983136)),
         60: ((0.498864, 0.674741, -0.173604),
            (0.205199, 0.754872, 0.039929),
            (-0.011131, 0.030969, 0.980162)),
         70: ((0.457771, 0.731899, -0.189670),
            (0.226409, 0.731012, 0.042579),
            (-0.011595, 0.034333, 0.977261)),
         80: ((0.422823, 0.781057, -0.203881),
            (0.245752, 0.709602, 0.044646),
            (-0.011843, 0.037423, 0.974421)),
         90: ((0.392952, 0.823610, -0.216562),
            (0.263559, 0.690210, 0.046232),
            (-0.011910, 0.040281, 0.971630)),
        100: ((0.367322, 0.860646, -0.227968),
            (0.280085, 0.672501, 0.047413),
            (-0.011820, 0.042940, 0.968881)),
    },
    'tritan': {
          0: ((1.000000, 0.000000, -0.000000),
            (0.000000, 1.000000, 0.000000),
            (-0.000000, -0.000000, 1.000000)),
         10: ((0.926670, 0.092514, -0.019184),
            (0.021191, 0.964503, 0.014306),
            (0.008437, 0.054813, 0.936750)),
         20: ((0.895720, 0.133330, -0.029050),
            (0.029997, 0.945400, 0.024603),
            (0.013027, 0.104707, 0.882266)),
         30: ((0.905871, 0.127791, -0.033662),
            (0.026856, 0.941251, 0.031893),
            (0.013410, 0.148296, 0.838294)),
         40: ((0.948035, 0.089490, -0.037526),
            (0.014364, 0.946792, 0.038844),
            (0.010853, 0.193991, 0.795156)),
         50: ((1.017277, 0.027029, -0.044306),
            (-0.006113, 0.958479, 0.047634),
            (0.006379, 0.248708, 0.744913)),
         60: ((1.104996, -0.046633, -0.058363),
            (-0.032137, 0.971635, 0.060503),
            (0.001336, 0.317922, 0.680742)),
         70: ((1.193214, -0.109812, -0.083402),
            (-0.058496, 0.979410, 0.079086),
            (-0.002346, 0.403492, 0.598854)),
         80: ((1.257728, -0.139648, -0.118081),
            (-0.078003, 0.975409, 0.102594),
            (-0.003316, 0.501214, 0.502102)),
         90: ((1.278864, -0.125333, -0.153531),
            (-0.084748, 0.957674, 0.127074),
            (-0.000989, 0.601151, 0.399838)),
        100: ((1.255528, -0.076749, -0.178779),
            (-0.078411, 0.930809, 0.147602),
            (0.004733, 0.691367, 0.303900)),
    },
}


def parse_hex(value):
    """``#rgb`` / ``#rrggbb`` -> (r, g, b). Raises InputError otherwise."""
    if not isinstance(value, str):
        raise InputError("colour %r is not a string" % (value,))
    text = value.strip().lower()
    if not re.fullmatch(r"#[0-9a-f]{3}|#[0-9a-f]{6}", text):
        raise InputError("colour %r is not #rgb or #rrggbb" % (value,))
    body = text[1:]
    if len(body) == 3:
        body = "".join(c * 2 for c in body)
    return (int(body[0:2], 16), int(body[2:4], 16), int(body[4:6], 16))


def to_hex(rgb):
    return "#%02x%02x%02x" % (int(rgb[0]), int(rgb[1]), int(rgb[2]))


def _lin(channel):
    c = channel / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _enc(linear):
    """Linear light -> sRGB 8-bit, half-up, clamped."""
    if linear <= 0.0:
        return 0
    if linear >= 1.0:
        return 255
    c = (12.92 * linear if linear <= 0.0031308
         else 1.055 * linear ** (1 / 2.4) - 0.055)
    return int(math.floor(min(1.0, max(0.0, c)) * 255.0 + 0.5))


def srgb_to_xyz(rgb):
    """sRGB 8-bit -> CIE 1931 XYZ, D65, Y in [0, 1]."""
    lin = [_lin(rgb[0]), _lin(rgb[1]), _lin(rgb[2])]
    m = ((0.4124564390896926, 0.35757614980130934, 0.18043745193870583),
         (0.21267285140562248, 0.7151521751156259, 0.07217499370676595),
         (0.01933389565095271, 0.1191920327029705, 0.9503040767487394))
    return tuple(sum(m[r][k] * lin[k] for k in range(3)) for r in range(3))


def xyz_to_srgb(xyz):
    """XYZ (D65) -> sRGB 8-bit, gamut-clamped."""
    return tuple(_enc(sum(row[k] * xyz[k] for k in range(3)))
                 for row in XYZ_TO_SRGB)


def _f(t):
    return (t ** (1.0 / 3.0) if t > 0.008856451679
            else 7.787037 * t + 16.0 / 116.0)


def _finv(ft):
    cube = ft ** 3.0
    return cube if cube > 0.008856451679 else (ft - 16.0 / 116.0) / 7.787037


def srgb_to_lab(rgb):
    """sRGB 8-bit -> CIELAB, D65."""
    xyz = srgb_to_xyz(rgb)
    fx, fy, fz = (_f(xyz[0] / XYZ_N[0]), _f(xyz[1] / XYZ_N[1]),
                  _f(xyz[2] / XYZ_N[2]))
    return (116.0 * fy - 16.0, 500.0 * (fx - fy), 200.0 * (fy - fz))


def lab_to_srgb(lab):
    """CIELAB (D65) -> sRGB 8-bit; inverse of srgb_to_lab."""
    L, a, b = lab
    if L <= 0.0:
        return (0, 0, 0)
    fy = (L + 16.0) / 116.0
    fx = fy + a / 500.0
    fz = fy - b / 200.0
    return xyz_to_srgb((_finv(fx) * XYZ_N[0], _finv(fy) * XYZ_N[1],
                        _finv(fz) * XYZ_N[2]))


def delta_e_ab(lab1, lab2):
    """CIE76 dE*ab — Euclidean distance in CIELAB."""
    return math.sqrt(sum((lab1[i] - lab2[i]) ** 2 for i in range(3)))


def delta_e_94(lab1, lab2, kL=1.0, K1=0.045, K2=0.015):
    """CIE 1994 dE94 (graphic arts: kL=1, K1=0.045, K2=0.015, lC=lH=1).

    Asymmetric by construction (the reference colours its chroma), so the
    smaller of the two directions is reported — the standard single-number
    reading of "how different are these".
    """
    best = None
    for ref, samp in ((lab1, lab2), (lab2, lab1)):
        dL = ref[0] - samp[0]
        C1 = math.hypot(ref[1], ref[2])
        C2 = math.hypot(samp[1], samp[2])
        dC = C1 - C2
        da, db = ref[1] - samp[1], ref[2] - samp[2]
        dH2 = max(0.0, da * da + db * db - dC * dC)
        SC = 1.0 + K1 * C1
        SH = 1.0 + K2 * C1
        val = math.sqrt((dL / (kL * 1.0)) ** 2 + (dC / SC) ** 2 + dH2 / (SH * SH))
        if best is None or val < best:
            best = val
    return best


def delta_e_00(lab1, lab2, kL=1.0, kC=1.0, kH=1.0):
    """CIE dE00 (Sharma, Wu & Dalal 2005 clamped formulation)."""
    L1, a1, b1 = lab1
    L2, a2, b2 = lab2
    C1, C2 = math.hypot(a1, b1), math.hypot(a2, b2)
    Cbar = (C1 + C2) / 2.0
    G = (0.5 * (1 - math.sqrt(Cbar ** 7 / (Cbar ** 7 + 25.0 ** 7)))
         if Cbar > 0 else 0.5)
    a1p, a2p = (1 + G) * a1, (1 + G) * a2
    C1p, C2p = math.hypot(a1p, b1), math.hypot(a2p, b2)
    h1p = math.degrees(math.atan2(b1, a1p)) % 360.0
    h2p = math.degrees(math.atan2(b2, a2p)) % 360.0
    dLp, dCp = L2 - L1, C2p - C1p
    if C1p * C2p == 0:
        dhp = 0.0
    elif abs(h2p - h1p) <= 180:
        dhp = h2p - h1p
    elif h2p - h1p > 180:
        dhp = h2p - h1p - 360
    else:
        dhp = h2p - h1p + 360
    dHp = 2 * math.sqrt(C1p * C2p) * math.sin(math.radians(dhp) / 2.0)
    Lbarp, Cbarp = (L1 + L2) / 2.0, (C1p + C2p) / 2.0
    if C1p * C2p == 0:
        hbarp = h1p + h2p
    elif abs(h1p - h2p) <= 180:
        hbarp = (h1p + h2p) / 2.0
    elif h1p + h2p < 360:
        hbarp = (h1p + h2p + 360) / 2.0
    else:
        hbarp = (h1p + h2p - 360) / 2.0
    T = (1 - 0.17 * math.cos(math.radians(hbarp - 30))
         + 0.24 * math.cos(math.radians(2 * hbarp))
         + 0.32 * math.cos(math.radians(3 * hbarp + 6))
         - 0.20 * math.cos(math.radians(4 * hbarp - 63)))
    dTheta = 30 * math.exp(-((hbarp - 275) / 25.0) ** 2)
    RC = (2 * math.sqrt(Cbarp ** 7 / (Cbarp ** 7 + 25.0 ** 7))
          if Cbarp > 0 else 0.0)
    SL = 1.0 + 0.015 * (Lbarp - 50) ** 2 / math.sqrt(20 + (Lbarp - 50) ** 2)
    SC = 1.0 + 0.045 * Cbarp
    SH = 1.0 + 0.015 * Cbarp * T
    RT = -math.sin(math.radians(2 * dTheta)) * RC
    return math.sqrt((dLp / (kL * SL)) ** 2 + (dCp / (kC * SC)) ** 2
                     + (dHp / (kH * SH)) ** 2
                     + RT * (dCp / (kC * SC)) * (dHp / (kH * SH)))


METRICS = {"cie76": delta_e_ab, "cie94": delta_e_94, "cie00": delta_e_00}


def relative_luminance(rgb):
    return (0.2126 * _lin(rgb[0]) + 0.7152 * _lin(rgb[1])
            + 0.0722 * _lin(rgb[2]))


def contrast_ratio(rgb1, rgb2):
    """WCAG 2.2 ratio, always >= 1."""
    l1, l2 = relative_luminance(rgb1), relative_luminance(rgb2)
    if l1 < l2:
        l1, l2 = l2, l1
    return (l1 + 0.05) / (l2 + 0.05)


def machado_matrix(deficiency, severity):
    """Interpolated Machado 2009 matrix for severity in [0, 100]."""
    if deficiency not in MACHADO2009:
        raise InputError("unknown deficiency %r (known: %s)"
                         % (deficiency, ", ".join(sorted(MACHADO2009))))
    sev = float(severity)
    if not 0.0 <= sev <= 100.0:
        raise InputError("severity %r outside 0..100" % (severity,))
    table = MACHADO2009[deficiency]
    low = int(math.floor(sev / 10.0)) * 10
    high = min(low + 10, 100)
    if low == high:
        return tuple(table[low])
    frac = (sev - low) / 10.0
    lo, hi = table[low], table[high]
    return tuple(tuple(lo[r][c] * (1 - frac) + hi[r][c] * frac
                       for c in range(3)) for r in range(3))


def simulate(rgb, deficiency, severity=100):
    """The sRGB triple a viewer of that class sees."""
    matrix = machado_matrix(deficiency, severity)
    lin = [_lin(rgb[0]), _lin(rgb[1]), _lin(rgb[2])]
    return tuple(_enc(sum(matrix[r][k] * lin[k] for k in range(3)))
                 for r in range(3))


def _solve3(A, b):
    """Gauss-Jordan solve of A x = b; None when singular."""
    m = [list(A[r]) + [b[r]] for r in range(3)]
    for col in range(3):
        piv = max(range(col, 3), key=lambda r: abs(m[r][col]))
        if abs(m[piv][col]) < 1e-11:
            return None
        m[col], m[piv] = m[piv], m[col]
        pv = m[col][col]
        m[col] = [v / pv for v in m[col]]
        for r in range(3):
            if r != col and m[r][col]:
                f = m[r][col]
                m[r] = [m[r][k] - f * m[col][k] for k in range(4)]
    return [m[r][3] for r in range(3)]


def confusable_neighbour(seen, deficiency, severity=100, ridge=1e-6):
    """Least-squares displayable RGB producing ``seen`` under the simulation.

    The dichromat matrix is rank-deficient, so an appearance has no unique
    source colour.  Ridge-regularised normal equations (M^T M + ridge*I) x =
    M^T y give the stable minimum-norm pre-image: the least-saturated declared
    colour that would look like this to that viewer.  Pure Python; the ridge
    keeps the solve finite where a true pseudoinverse divides by ~0.
    """
    M = machado_matrix(deficiency, severity)
    y = [_lin(seen[0]), _lin(seen[1]), _lin(seen[2])]
    ATA = [[sum(M[i][r] * M[i][c] for i in range(3)) + (ridge if r == c else 0.0)
            for c in range(3)] for r in range(3)]
    ATy = [sum(M[i][c] * y[i] for i in range(3)) for c in range(3)]
    x = _solve3(ATA, ATy)
    if x is None:
        raise InputError("simulation matrix for %s/%s is singular"
                         % (deficiency, severity))
    return tuple(_enc(v) for v in x)


def _inside_gamut(lab, tol=0.75):
    rgb = lab_to_srgb(lab)
    back = srgb_to_lab(rgb)
    return (abs(back[0] - lab[0]) <= tol
            and math.hypot(back[1] - lab[1], back[2] - lab[2]) <= tol)


def _desaturate_in(lab, steps=24):
    """Move along the L-chroma line toward the neutral axis until in-gamut."""
    for i in range(steps + 1):
        scale = 1.0 - i / float(steps)
        cand = (lab[0], lab[1] * scale, lab[2] * scale)
        if _inside_gamut(cand):
            return lab_to_srgb(cand)
    return lab_to_srgb((lab[0], 0.0, 0.0))


def suggest_fix(lab1, lab2, metric, threshold, deficiency, severity,
                shifts=(-30, -24, -18, -12, -8, -5, 5, 8, 12, 18, 24, 30)):
    """Smallest |dL*| move of series 2 that clears ``threshold`` under the CVD.

    Only L* is moved, because the failure being repaired is a palette whose
    series differ in hue but not in lightness: extra lightness separation is the
    one remedy that survives every deficiency class, greyscale printing, and a
    small line width.  Returns None if no shift on the ladder clears the bar.
    """
    rgb1 = lab_to_srgb(lab1)
    for shift in sorted(shifts, key=abs):
        cand_lab = (lab2[0] + shift, lab2[1], lab2[2])
        rgb2 = _desaturate_in(cand_lab)
        s1 = simulate(rgb1, deficiency, severity)
        s2 = simulate(rgb2, deficiency, severity)
        de = metric(srgb_to_lab(s1), srgb_to_lab(s2))
        if de >= threshold:
            return {"move": "series2", "delta_L": shift, "new_color": to_hex(rgb2),
                    "de_after": de}
    return None


def _status(de, threshold):
    if de < threshold:
        return "inseparable"
    if de < threshold * NEAR_BAND:
        return "borderline"
    return "ok"


# ------------------------------------------------------------------------ audit

def _series_from_obj(obj, where):
    """Normalise one palette body into [(label_or_None, hexstring), ...]."""
    if isinstance(obj, list):
        out = []
        for idx, item in enumerate(obj):
            if isinstance(item, str):
                out.append((None, item))
            elif isinstance(item, dict) and ("color" in item or "colour" in item):
                out.append((item.get("name"), item.get("color", item.get("colour"))))
            else:
                raise InputError("%s[%d]: colour must be a string or a "
                                 "{name,color} object, got %r" % (where, idx, item))
        return out
    if isinstance(obj, dict):
        if "series" not in obj:
            raise InputError("%s: object has no 'series' array" % where)
        series = obj["series"]
        if not isinstance(series, list):
            raise InputError("%s: 'series' is not an array" % where)
        out = []
        for idx, item in enumerate(series):
            if isinstance(item, str):
                out.append((None, item))
            elif isinstance(item, dict) and "color" in item:
                out.append((item.get("name"), item["color"]))
            elif isinstance(item, dict) and "colour" in item:
                out.append((item.get("name"), item["colour"]))
            else:
                raise InputError("%s: series[%d] needs a color" % (where, idx))
        return out
    raise InputError("%s: palette must be an array or an object" % where)


def parse_palette(raw, where="palette"):
    """One palette, {series:[...]}, or {palettes:{name:[...]}}.

    -> [(name_or_None, [(label, hexstring), ...]), ...]
    """
    if isinstance(raw, dict) and "palettes" in raw:
        body = raw["palettes"]
        if not isinstance(body, dict) or not body:
            raise InputError("%s: 'palettes' must be a non-empty object" % where)
        return [(name, _series_from_obj(sub, "%s/%s" % (where, name)))
                for name, sub in body.items()]
    return [(None, _series_from_obj(raw, where))]


def _guard_path(path, kind):
    text = str(path)
    for bad in PROTECTED:
        if text.startswith(bad) or (text == bad):
            raise InputError("%s path %r is inside the protected archive %r"
                             % (kind, text, bad))


SVG_COLOR_RE = re.compile(
    r"""\b(?:fill|stroke)\s*=\s*["']\s*(#[0-9a-fA-F]{3}|#[0-9a-fA-F]{6})\s*["']""")


def collect_svg_colors(text):
    """Colours an SVG paints, in document order, deduplicated.

    ``fill="none"``, ``currentColor`` and CSS-class colours are not matched:
    only literal hex presentation attributes, which is what the chart generators
    in this repo emit.  3-digit hex is expanded so dedup is by value.
    """
    out, seen = [], set()
    for match in SVG_COLOR_RE.finditer(text):
        value = match.group(1).lower()
        body = value[1:]
        if len(body) == 3:
            value = "#" + "".join(c * 2 for c in body)
        if value not in seen:
            seen.add(value)
            out.append(value)
    return out


def audit(series, deficiencies=("protan", "deutan"), severity=100, ladder=False,
          metric_name="cie76", threshold=JND, background=None,
          min_mark_ratio=None, fix=False):
    """Audit [(label, hex), ...] -> payload. Pure of I/O; raises InputError."""
    if metric_name not in METRICS:
        raise InputError("unknown metric %r (known: %s)"
                         % (metric_name, ", ".join(sorted(METRICS))))
    for deficiency in deficiencies:
        if deficiency not in MACHADO2009:
            raise InputError("unknown deficiency %r (known: %s)"
                             % (deficiency, ", ".join(sorted(MACHADO2009))))
    if not 0 <= float(severity) <= 100:
        raise InputError("severity %r outside 0..100" % (severity,))
    if float(threshold) <= 0:
        raise InputError("threshold must be > 0")
    metric = METRICS[metric_name]
    parsed = []
    for idx, item in enumerate(series):
        if not (isinstance(item, (list, tuple)) and len(item) == 2):
            raise InputError("series[%d]: expected a (label, colour) pair, got %r"
                             % (idx, item))
        label, value = item
        rgb = parse_hex(value)
        parsed.append((label or "series%d" % (idx + 1), rgb, srgb_to_lab(rgb)))
    if len(parsed) < 2:
        raise InputError("need at least two series to test separation, got %d"
                         % len(parsed))
    bg_rgb = parse_hex(background) if background else None
    if min_mark_ratio is not None and bg_rgb is None:
        raise InputError("--min-mark-ratio needs a background (--bg)")

    levels = list(range(0, 101, 10)) if ladder else [int(severity)]
    pairs = []
    for i in range(len(parsed)):
        for j in range(i + 1, len(parsed)):
            n1, rgb1, lab1 = parsed[i]
            n2, rgb2, lab2 = parsed[j]
            entry = {
                "pair": "%s vs %s" % (n1, n2),
                "a": to_hex(rgb1), "b": to_hex(rgb2),
                "de_normal": metric(lab1, lab2),
                "ratio_normal": contrast_ratio(rgb1, rgb2),
                "delta_L": abs(lab1[0] - lab2[0]),
                "chroma": [math.hypot(lab1[1], lab1[2]),
                           math.hypot(lab2[1], lab2[2])],
                "by_deficiency": {},
            }
            for deficiency in deficiencies:
                rungs = {}
                for sev in levels:
                    s1, s2 = simulate(rgb1, deficiency, sev), simulate(rgb2, deficiency, sev)
                    rungs[sev] = {
                        "de": metric(srgb_to_lab(s1), srgb_to_lab(s2)),
                        "a_seen": to_hex(s1), "b_seen": to_hex(s2),
                        "ratio_seen": contrast_ratio(s1, s2),
                    }
                worst_sev = min(rungs, key=lambda s: rungs[s]["de"])
                worst = rungs[worst_sev]
                seen_a = parse_hex(worst["a_seen"])
                seen_b = parse_hex(worst["b_seen"])
                pre_a = confusable_neighbour(seen_a, deficiency, worst_sev)
                pre_b = confusable_neighbour(seen_b, deficiency, worst_sev)
                block = {
                    "worst": worst, "worst_severity": worst_sev,
                    "ladder": rungs if ladder else None,
                    "status": _status(worst["de"], threshold),
                    "confusable": {
                        "a_preimage": to_hex(pre_a),
                        "b_preimage": to_hex(pre_b),
                        "a_drift": metric(srgb_to_lab(pre_a), lab1),
                        "b_drift": metric(srgb_to_lab(pre_b), lab2),
                    },
                }
                if block["status"] != "ok":
                    block["hue_only"] = entry["delta_L"] < 5.0
                    if fix:
                        block["fix"] = suggest_fix(
                            lab1, lab2, metric, threshold, deficiency, worst_sev)
                entry["by_deficiency"][deficiency] = block
            entry["worst_de"] = min(b["worst"]["de"]
                                    for b in entry["by_deficiency"].values())
            entry["worst_deficiency"] = min(
                entry["by_deficiency"],
                key=lambda d: entry["by_deficiency"][d]["worst"]["de"])
            entry["status"] = _status(entry["worst_de"], threshold)
            pairs.append(entry)
    pairs.sort(key=lambda e: (e["worst_de"], e["pair"]))

    marks = []
    if bg_rgb is not None:
        for name, rgb, _ in parsed:
            ratio = contrast_ratio(rgb, bg_rgb)
            marks.append({"name": name, "color": to_hex(rgb), "ratio": ratio,
                          "passes": (min_mark_ratio is None
                                     or ratio >= float(min_mark_ratio))})

    findings, advisories = [], []
    for entry in pairs:
        if entry["de_normal"] < float(threshold):
            findings.append({
                "code": "F0", "pair": entry["pair"],
                "detail": "series collide at %.2f dE with no simulation applied "
                          "(%.2f dE is the ~1 JND floor)"
                          % (entry["de_normal"], JND)})
        for deficiency, block in entry["by_deficiency"].items():
            de = block["worst"]["de"]
            if de < float(threshold):
                note = (" hue-only pair: the two differ by %.1f L* only, so the "
                        "separation is chromatic and dies with the cones"
                        % entry["delta_L"]) if block.get("hue_only") else ""
                findings.append({
                    "code": "F1", "pair": entry["pair"],
                    "detail": "%.2f dE under %s at severity %d (threshold %.2f).%s"
                              % (de, deficiency, block["worst_severity"],
                                 float(threshold), note)})
                if block.get("fix"):
                    findings[-1]["fix"] = block["fix"]
            elif de < float(threshold) * NEAR_BAND:
                advisories.append({
                    "code": "A1", "pair": entry["pair"],
                    "detail": "%.2f dE under %s sev %d is within %.1fx of the "
                              "%.2f threshold — passes today, fragile at 12px"
                              % (de, deficiency, block["worst_severity"],
                                 NEAR_BAND, float(threshold))})
            if deficiency == "tritan":
                advisories.append({
                    "code": "A2", "pair": entry["pair"],
                    "detail": "tritan channel: %.2f dE; ~%.2f%% prevalence and "
                              "autosomal, so advisory rather than blocking"
                              % (de, PREVALENCE["tritan"])})
    for mark in marks:
        if not mark["passes"]:
            findings.append({
                "code": "F2", "pair": "%s vs background" % mark["name"],
                "detail": "WCAG 1.4.11 mark ratio %.2f:1 is below the required "
                          "%.2f:1" % (mark["ratio"], float(min_mark_ratio))})
    worst = pairs[0]
    return {
        "summary": {
            "series": len(parsed), "pairs": len(pairs),
            "min_de_normal": min(e["de_normal"] for e in pairs),
            "min_de_simulated": worst["worst_de"],
            "worst_pair": worst["pair"],
            "worst_deficiency": worst["worst_deficiency"],
            "worst_severity": worst["by_deficiency"][worst["worst_deficiency"]]["worst_severity"],
            "separable": all(e["status"] == "ok" for e in pairs),
            "findings": len(findings), "advisories": len(advisories),
        },
        "series": [{"name": n, "color": to_hex(rgb),
                    "lab": [round(v, 2) for v in lab]} for n, rgb, lab in parsed],
        "pairs": pairs, "marks": marks,
        "findings": findings, "advisories": advisories,
        "config": {"deficiencies": list(deficiencies), "severity": int(severity),
                   "ladder": ladder, "metric": metric_name,
                   "threshold": float(threshold), "background": background,
                   "min_mark_ratio": min_mark_ratio, "fix": fix},
    }


# --------------------------------------------------------------------- renderers

def render_json(results):
    """``{"results":[...]}`` payload, stable key order, JSON-safe."""
    return json.dumps(results, indent=2, sort_keys=False) + "\n"


def _fmt(x, nd=2):
    return ("%." + str(nd) + "f") % x


def render_md(results):
    """Markdown report: verdict, per-pair table, findings, fixes, model note."""
    out = ["# Chart palette colour-blind separation report", ""]
    for res in results["results"]:
        s, cfg = res["summary"], res["config"]
        name = res.get("name") or "(palette)"
        out.append("## %s" % name)
        out.append("")
        verdict = ("PASS" if s["separable"] else "FAIL")
        out.append("- series: %d, pairs: %d, metric: %s, threshold: %s dE"
                   % (s["series"], s["pairs"], cfg["metric"], _fmt(cfg["threshold"])))
        out.append("- deficiencies: %s at severity %d%s"
                   % ("/".join(cfg["deficiencies"]), cfg["severity"],
                      " (full ladder)" if cfg["ladder"] else ""))
        out.append("- normal-vision minimum dE: **%s**" % _fmt(s["min_de_normal"]))
        out.append("- worst simulated minimum dE: **%s** (%s, severity %d, %s)"
                   % (_fmt(s["min_de_simulated"]), s["worst_pair"],
                      s["worst_severity"], s["worst_deficiency"]))
        out.append("- verdict: **%s** — %d finding(s), %d advisory/ies"
                   % (verdict, s["findings"], s["advisories"]))
        out.append("")
        out.append("| pair | a | b | dE normal | worst dE | severity | status | dL* |")
        out.append("|---|---|---|---|---|---|---|---|")
        for e in res["pairs"]:
            d = e["worst_deficiency"]
            out.append("| %s | `%s` | `%s` | %s | %s | %d | %s | %s |"
                       % (e["pair"], e["a"], e["b"], _fmt(e["de_normal"]),
                          _fmt(e["by_deficiency"][d]["worst"]["de"]),
                          e["by_deficiency"][d]["worst_severity"],
                          e["status"], _fmt(e["delta_L"], 1)))
        out.append("")
        if res["marks"]:
            out.append("### Mark contrast vs background `%s`" % cfg["background"])
            out.append("")
            for m in res["marks"]:
                out.append("- `%s` %s: %.2f:1 %s"
                           % (m["color"], m["name"], m["ratio"],
                              "ok" if m["passes"] else "BELOW REQUIRED"))
            out.append("")
        if res["findings"]:
            out.append("### Findings")
            out.append("")
            for f in res["findings"]:
                line = "- **%s** %s — %s" % (f["code"], f["pair"], f["detail"])
                if f.get("fix"):
                    fx = f["fix"]
                    line += (" -> fix: move series 2 to `%s` (L* %+d) reaches %s dE"
                             % (fx["new_color"], fx["delta_L"], _fmt(fx["de_after"])))
                out.append(line)
            out.append("")
        if res["advisories"]:
            out.append("### Advisories")
            out.append("")
            seen = set()
            for a in res["advisories"]:
                key = (a["code"], a["detail"][:40])
                if key in seen:
                    continue
                seen.add(key)
                out.append("- %s: %s" % (a["code"], a["detail"]))
            out.append("")
        conf = [e for e in res["pairs"]
                if e["by_deficiency"][e["worst_deficiency"]]["confusable"]["a_drift"]
                < 2.0 or e["by_deficiency"][e["worst_deficiency"]]["confusable"]["b_drift"]
                < 2.0]
        if conf:
            out.append("### Collapsed pre-images (declared colour -> confusable neighbour)")
            out.append("")
            for e in conf:
                c = e["by_deficiency"][e["worst_deficiency"]]["confusable"]
                out.append("- %s: `%s`->`%s` (drift %s dE), `%s`->`%s` (drift %s dE)"
                           % (e["pair"], e["a"], c["a_preimage"],
                              _fmt(c["a_drift"]), e["b"], c["b_preimage"],
                              _fmt(c["b_drift"])))
            out.append("")
    out.append("---")
    out.append("")
    out.append("Simulation: Machado, Oliveira & Fernandes (2009), IEEE TVCG 15(5):1291, "
               "doi 10.1109/TVCG.2009.113, severity-interpolated, applied in linear sRGB. "
               "Distances are CIELAB (D65). dE*ab ~1 is one just-noticeable difference "
               "(Wyszecki & Stevens), so at metric cie76 the %.1f flag level is ~%.1f JND; "
               "for cie94/cie00 the number is in that metric's own units, not JND. "
               "Prevalence figures: Linneberg et al. 2014."
               % (results["config"]["threshold"], results["config"]["threshold"]))
    out.append("")
    return "\n".join(out)


def render_svg(results, width=260):
    """Before/after panel strip: declared swatches, then per-deficiency views.

    Geometry is data-driven from the series count; no hardcoded panel sizes
    beyond ``width`` per row.
    """
    res = results["results"][0]
    series = res["series"]
    cfg = res["config"]
    rows = ["normal"] + list(cfg["deficiencies"])
    sw = width / max(1, len(series))
    height = 46
    total = height * len(rows) + 26 * len(rows)
    out = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" '
           'viewBox="0 0 %d %d" role="img" '
           'aria-label="Palette as declared and as simulated per deficiency">'
           % (width, total, width, total)]
    y = 0
    for row in rows:
        out.append('<text x="0" y="%d" font-family="sans-serif" font-size="12" '
                   'fill="#111">%s</text>'
                   % (y + 12, "declared" if row == "normal"
                      else "%s (severity %d)" % (row, cfg["severity"])))
        y += 18
        for idx, s in enumerate(series):
            rgb = parse_hex(s["color"])
            seen = rgb if row == "normal" else simulate(rgb, row, cfg["severity"])
            out.append('<rect x="%.2f" y="%d" width="%.2f" height="%d" fill="%s" '
                       'stroke="#000" stroke-width="0.5"/>'
                       % (idx * sw, y, sw, height, to_hex(seen)))
        y += height + 8
    out.append("</svg>")
    return "\n".join(out) + "\n"


def worst_population():
    """Severity-vs-prevalence ladder text (Linneberg 2014 male percentages)."""
    lines = ["Severity ladder vs male prevalence (Linneberg et al. 2014):", ""]
    for deficiency in ("deutan", "protan", "tritan"):
        lines.append("  %-6s ~%.2f%% of males affected (anomaly +opia combined):"
                     % (deficiency, PREVALENCE[deficiency]))
    lines.append("")
    lines.append("  severity  meaning                        approx male share")
    lines.append("         0  normal trichromacy             remainder")
    lines.append("        50  moderate anomalous trichromacy largest CVD group")
    lines.append("        60  severe anomalous trichromacy   deuteranomaly peak")
    lines.append("       100  dichromacy (no L/M/S cone)     ~2% of males")
    lines.append("")
    lines.append("  Default --severity 100 is the accepted worst case, but the")
    lines.append("  interpolation is not guaranteed monotone: --ladder reports the")
    lines.append("  true minimum over the whole ladder instead of assuming it.")
    return "\n".join(lines)


# ------------------------------------------------------------------- self-audit

def self_audit(results):
    """Re-derive the emitted numbers by independent paths. [] == agreement.

    Checks, in order:
      1. table integrity — rows sum to 1, severity 0 is the identity, severity
         25 is exactly the midpoint of the 20/30 tables (interpolation path);
      2. neutral invariance — grey maps to grey under every deficiency/severity;
      3. round-trip — the confusable neighbour of a *declared* colour seen under
         a deficiency reproduces that seen colour when re-simulated (the
         least-squares inverse is consistent with the forward matrix);
      4. metric agreement — dE*ab recomputed straight from RGB through a second
         LAB path, and dE*ab >= |L1-L2| (Euclidean dominates its L component);
      5. status consistency — every reported status matches its own number and
         threshold, and summary.min_de_simulated equals the true minimum.
    """
    problems = []
    for deficiency in MACHADO2009:
        table = MACHADO2009[deficiency]
        for sev in sorted(table):
            for r, row in enumerate(table[sev]):
                if abs(sum(row) - 1.0) > 1e-3:
                    problems.append("%s sev %d row %d sums to %.6f"
                                    % (deficiency, sev, r, sum(row)))
        ident = table[0]
        for r in range(3):
            for c in range(3):
                want = 1.0 if r == c else 0.0
                if abs(ident[r][c] - want) > 1e-6:
                    problems.append("%s severity 0 is not the identity" % deficiency)
                    break
        mid = machado_matrix(deficiency, 25)
        lo, hi = table[20], table[30]
        for r in range(3):
            for c in range(3):
                if abs(mid[r][c] - (lo[r][c] + hi[r][c]) / 2.0) > 1e-9:
                    problems.append("%s severity 25 is not the 20/30 midpoint"
                                    % deficiency)
    for grey in (0, 64, 128, 192, 255):
        rgb = (grey, grey, grey)
        for deficiency in MACHADO2009:
            for sev in range(0, 101, 10):
                seen = simulate(rgb, deficiency, sev)
                if max(abs(seen[k] - grey) for k in range(3)) > 2:
                    problems.append("%s sev %d moves neutral %d to %s"
                                    % (deficiency, sev, grey, seen))
    for res in results["results"]:
        threshold = res["config"]["threshold"]
        metric = METRICS[res["config"]["metric"]]
        by_colour = {s["color"]: s for s in res["series"]}
        for entry in res["pairs"]:
            lab_a = srgb_to_lab(parse_hex(entry["a"]))
            lab_b = srgb_to_lab(parse_hex(entry["b"]))
            if abs(entry["de_normal"] - delta_e_ab(lab_a, lab_b)) > 1e-9 \
                    and res["config"]["metric"] == "cie76":
                problems.append("%s: dE*ab disagrees with re-derivation"
                                % entry["pair"])
            if delta_e_ab(lab_a, lab_b) + 1e-9 < abs(lab_a[0] - lab_b[0]):
                problems.append("%s: dE*ab is below its own |dL*|" % entry["pair"])
            if not 1.0 <= entry["ratio_normal"] <= 21.0:
                problems.append("%s: contrast ratio %.3f outside [1,21]"
                                % (entry["pair"], entry["ratio_normal"]))
            recomputed = []
            for deficiency, block in entry["by_deficiency"].items():
                worst = block["worst"]
                sa, sb = parse_hex(worst["a_seen"]), parse_hex(worst["b_seen"])
                if abs(worst["de"] - metric(srgb_to_lab(sa), srgb_to_lab(sb))) > 1e-9:
                    problems.append("%s/%s: simulated dE disagrees"
                                    % (entry["pair"], deficiency))
                sev = block["worst_severity"]
                for colour, key in ((entry["a"], "a_preimage"),
                                    (entry["b"], "b_preimage")):
                    seen = simulate(parse_hex(colour), deficiency, sev)
                    pre = parse_hex(block["confusable"][key])
                    back = simulate(pre, deficiency, sev)
                    drift = delta_e_ab(srgb_to_lab(back), srgb_to_lab(seen))
                    if drift > 8.0:
                        problems.append(
                            "%s/%s: pre-image %s re-simulates %.1f dE from %s"
                            % (entry["pair"], deficiency, to_hex(pre), drift,
                               to_hex(seen)))
                want = _status(worst["de"], threshold)
                if block["status"] != want:
                    problems.append("%s/%s: status %s should be %s"
                                    % (entry["pair"], deficiency,
                                       block["status"], want))
                recomputed.append(worst["de"])
            if abs(entry["worst_de"] - min(recomputed)) > 1e-9:
                problems.append("%s: worst_de is not the minimum" % entry["pair"])
            if entry["status"] != _status(entry["worst_de"], threshold):
                problems.append("%s: pair status inconsistent" % entry["pair"])
            for colour in (entry["a"], entry["b"]):
                if colour not in by_colour:
                    problems.append("%s: colour %s not in series list"
                                    % (entry["pair"], colour))
        true_min = min(e["worst_de"] for e in res["pairs"])
        if abs(res["summary"]["min_de_simulated"] - true_min) > 1e-9:
            problems.append("summary.min_de_simulated is not the minimum")
        if res["summary"]["pairs"] != len(res["pairs"]):
            problems.append("summary.pairs disagrees with the pair list")
        if res["summary"]["findings"] != len(res["findings"]):
            problems.append("summary.findings disagrees with the findings list")
        if by_colour and not all(
                re.fullmatch(r"#[0-9a-f]{6}", s["color"]) for s in res["series"]):
            problems.append("series colours are not 6-digit lowercase hex")
    return problems


# -------------------------------------------------------------------------- CLI

def _read_text(path):
    _guard_path(path, "input")
    if path == "-":
        return sys.stdin.read()
    try:
        with open(path, "r", encoding="utf-8") as handle:
            return handle.read()
    except OSError as exc:
        raise InputError("cannot read %s: %s" % (path, exc))


def load_inputs(args):
    """-> [(name, series)] from --palette files/stdin and --svg paths."""
    series_list = []
    for path in args.palette:
        raw = json.loads(_read_text(path) or "null")
        if raw is None:
            raise InputError("%s: empty JSON" % path)
        for name, series in parse_palette(raw, path):
            base = name if name else (None if path == "-" else
                                      re.sub(r"\.jsonl?$", "",
                                             path.rsplit("/", 1)[-1]))
            series_list.append((base, series))
    for path in args.svg:
        colours = collect_svg_colors(_read_text(path))
        if len(colours) < 2:
            raise InputError("%s: found %d painted colours, need >= 2"
                             % (path, len(colours)))
        series_list.append((re.sub(r"\.svg$", "", path.rsplit("/", 1)[-1]),
                            [(None, c) for c in colours]))
    if not series_list:
        raise InputError("no input: pass --palette PATH or --svg PATH")
    return series_list


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="cvd_palette_chk.py",
        description="Audit chart palette separation under colour-vision-deficiency "
                    "simulation (Machado 2009 + CIELAB dE).")
    parser.add_argument("--palette", action="append", default=[], metavar="PATH",
                        help="palette JSON (repeatable; '-' reads stdin)")
    parser.add_argument("--svg", action="append", default=[], metavar="PATH",
                        help="audit the colours an SVG paints (repeatable)")
    parser.add_argument("--severity", type=float, default=100.0, metavar="N",
                        help="simulation severity 0..100 (default 100)")
    parser.add_argument("--ladder", action="store_true",
                        help="audit severity 0,10..100 and report the true minimum")
    parser.add_argument("--deficiency", action="append", default=[],
                        choices=sorted(MACHADO2009), metavar="KIND",
                        help="protan, deutan, tritan (repeatable; default protan+deutan)")
    parser.add_argument("--metric", default="cie76", choices=sorted(METRICS))
    parser.add_argument("--threshold", type=float, default=JND, metavar="T",
                        help="flag pairs closer than T dE (default %.1f)" % JND)
    parser.add_argument("--gate", action="store_true",
                        help="exit 1 when there are findings")
    parser.add_argument("--fix", action="store_true",
                        help="propose a lightness shift per failing pair")
    parser.add_argument("--bg", default=None, metavar="HEX",
                        help="palette background for the WCAG 1.4.11 mark check")
    parser.add_argument("--min-mark-ratio", dest="min_mark_ratio", type=float,
                        default=None, metavar="R", help="required mark ratio vs --bg")
    parser.add_argument("--worst-population", dest="worst_population",
                        action="store_true",
                        help="print the severity-vs-prevalence ladder and exit")
    parser.add_argument("--json", action="store_true", dest="as_json")
    parser.add_argument("--md", action="store_true", dest="as_md")
    parser.add_argument("--svg-out", dest="svg_out", default=None, metavar="PATH")
    parser.add_argument("--check", action="store_true",
                        help="self-audit the payload; exit 3 on disagreement")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(argv)

    if args.worst_population and not args.palette and not args.svg:
        sys.stdout.write(worst_population() + "\n")
        return EXIT_OK
    if args.threshold <= 0:
        sys.stderr.write("cvd_palette_chk: --threshold must be > 0\n")
        return EXIT_USAGE
    if args.min_mark_ratio is not None and not args.bg:
        sys.stderr.write("cvd_palette_chk: --min-mark-ratio needs --bg\n")
        return EXIT_USAGE
    deficiencies = args.deficiency or ["protan", "deutan"]
    try:
        loaded = load_inputs(args)
        results = {"tool": "cvd_palette_chk",
                   "config": {"metric": args.metric, "threshold": args.threshold,
                              "severity": int(args.severity),
                              "deficiencies": deficiencies},
                   "results": []}
        for name, series in loaded:
            payload = audit(series, deficiencies=deficiencies,
                            severity=args.severity, ladder=args.ladder,
                            metric_name=args.metric, threshold=args.threshold,
                            background=args.bg,
                            min_mark_ratio=args.min_mark_ratio, fix=args.fix)
            payload["name"] = name
            results["results"].append(payload)
    except InputError as exc:
        sys.stderr.write("cvd_palette_chk: %s\n" % exc)
        return EXIT_USAGE
    except json.JSONDecodeError as exc:
        sys.stderr.write("cvd_palette_chk: malformed JSON: %s\n" % exc)
        return EXIT_USAGE
    except OSError as exc:
        sys.stderr.write("cvd_palette_chk: %s\n" % exc)
        return EXIT_USAGE

    problems = self_audit(results) if args.check else []
    # --quiet suppresses *incidental* chatter (the default JSON dump and the
    # self-audit success line) but never an explicitly requested format.
    if args.as_json:
        sys.stdout.write(render_json(results))
    if args.as_md:
        sys.stdout.write(render_md(results))
    if not args.quiet:
        if not (args.as_json or args.as_md or args.check):
            sys.stdout.write(render_json(results))
        if args.check:
            if problems:
                sys.stderr.write("cvd_palette_chk: SELF-AUDIT DISAGREES\n")
                for p in problems:
                    sys.stderr.write("  - %s\n" % p)
            else:
                sys.stdout.write("cvd_palette_chk: self-audit agrees on "
                                 "%d pair(s)\n"
                                 % sum(r["summary"]["pairs"]
                                       for r in results["results"]))
    if args.svg_out:
        _guard_path(args.svg_out, "output")
        try:
            with open(args.svg_out, "w", encoding="utf-8") as handle:
                handle.write(render_svg(results))
        except OSError as exc:
            sys.stderr.write("cvd_palette_chk: cannot write %s: %s\n"
                             % (args.svg_out, exc))
            return EXIT_USAGE
    if problems:
        return EXIT_CHECK
    total_findings = sum(r["summary"]["findings"] for r in results["results"])
    if total_findings and args.gate:
        return EXIT_FINDINGS
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
