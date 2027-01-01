#!/usr/bin/env python3
"""colorblind_pair_cli.py — which CHANNEL carries a series pair, and how many fit.

Sibling `tools/cvd_palette_chk.py` owns the separation axis: it simulates Machado
2009, reports every series pair closer than a dE threshold, walks a severity ladder,
names the confusable neighbour, proposes a lightness shift. This tool does none of
that. It answers the question a dE number cannot: a palette with ZERO flagged pairs
can still be unreadable, because one scalar collapses two independent channels.

  chromatic separation  far apart in hue at equal lightness -> clears any dE
                        threshold for a trichromat, DESTROYED by dichromacy.
  luminance separation  different lightness -> survives dichromacy, a monochrome
                        projector, greyscale print, a photocopied figure.

Okabe & Ito's guidance for their palette is specifically a luminance-variation
argument, not a hue argument (<https://jfly.uni-koeln.de/color/>; K. Wong,
"Points of view: Colour codes", Nature Methods 14:333, 2017,
<https://doi.org/10.1038/nmeth.4241>). A hue-only palette passes a dE audit and
fails the reader.

Per pair this tool reports de_normal (identity), de_seen (min over the selected
deficiencies), de_grey (chroma -> 0, BT.709 luminance only) and lum_ratio, then
grades:

  identical  de_normal  < threshold   nobody can tell them apart
  collapses  both channels dead       CVD AND print lose it
  fragile    exactly one channel dead survives, but only on one channel
  robust     both channels alive

and the operational number a benchmark chart needs: capacity_robust, the largest
mutually-robust subset of series (Bron-Kerbosch with pivot), plus capacity_usable.
Six arms with capacity_robust = 3 needs dash patterns or facets, not a bigger palette.

Greyscale is not a fourth deficiency — it is the strictly harsher case, and the
Machado table has no achromatopsia row (cone-opponent, not cone-absent), so the
print case is derived from BT.709 / WCAG relative luminance
(<https://www.w3.org/TR/WCAG22/#dfn-relative-luminance>) instead of inventing one.

Model: Machado, Oliveira & Fernandes, "A Physiologically-based Model for Simulation
of Color Vision Deficiency", IEEE TVCG 15(5):1291-1298, 2009, doi
10.1109/TVCG.2009.113 (<https://www.inf.ufrgs.br/~oliveira/pubs_files/CVD_Simulation/CVD_Simulation.html>).
Matrices apply to LINEAR RGB, tabulated per severity in steps of 10, interpolated
linearly between. The table is embedded verbatim; self_audit() asserts row sums
(-> every neutral maps to itself) and the test suite asserts byte equality against
cvd_palette_chk.MACHADO2009, so a transcription slip fails loudly.

Input: ["#e69f00", ...] | {"series":[{"name":"gpt","color":"#0072b2"}]} |
{"series":["#.."]} | {"palettes":{"baseline":[...]}} | --hex 0072b2,d55e00 |
--svg PATH (the colours a chart actually paints).

Exit: 0 clean | 1 --gate with findings | 2 usage/IO/parse/protected | 3 --check
disagreement. Options: --deficiency protan|deutan|tritan (repeatable, default
protan+deutan) --severity 0-100 (100) --metric cie76|cie94|cie00 --threshold
(2.3 JND, same anchor as cvd_palette_chk) --min-lum-ratio (1.5, a STATED
convention: WCAG 1.4.11's 3:1 is foreground-vs-background, not series-vs-series)
--adjacent (line charts: only consecutive series touch) --gate --check --json
--out --quiet --demo.

Importable: parse_hex to_hex machado_matrix simulate relative_luminance
contrast_ratio greyscale srgb_to_lab lab_to_srgb delta_e_ab delta_e_94 delta_e_00
pair_eval classify adjacency all_pairs max_clique longest_run parse_palette
collect_svg_colors load_palettes audit_palette audit self_audit render_text
render_json write_demo main.

Related: cvd_palette_chk.py (dE findings, the separation axis),
chart_contrast_audit.py (fg-vs-bg WCAG), svg_legend_contrast_audit.py (legend
text), scripts/palette_pair_matrix_remediation_cli.py (WCAG token matrix). None
grades a pair by channel or a palette by capacity; this file owns that.
"""

import argparse
import itertools
import json
import math
import os
import re
import sys

SCHEMA = "l3-portfolio/colorblind-pair/v1"
VERSION = "1.0.0"

EXIT_OK = 0
EXIT_FINDINGS = 1
EXIT_USAGE = 2
EXIT_CHECK = 3

JND = 2.3                 # ~2.3 just-noticeable differences (Wyszecki & Stevens)
MIN_LUM_RATIO = 1.5       # reported convention, NOT a WCAG rule (see docstring)
DEFICIENCIES = ("protan", "deutan")
PROTECTED = ("/home/jonathon/ZWork", "/home/jonathon/Probate", "koopa:/mnt/backup")
XYZ_N = (0.95047, 1.0, 1.08883)
LUM_COEF = (0.2126, 0.7152, 0.0722)   # ITU-R BT.709-6 s.2.4 / WCAG luminance

# Machado et al. 2009 sRGB simulation matrices, rows sum to ~1.0 (neutral
# invariance). Verbatim; tests cross-check against cvd_palette_chk.MACHADO2009.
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


class InputError(Exception):
    """Malformed palette, colour, metric, or a protected path (exit 2)."""


def parse_hex(value):
    """``#rgb`` / ``#rrggbb`` (bare hex accepted) -> (r, g, b) in 0..255."""
    if not isinstance(value, str):
        raise InputError("colour %r is not a string" % (value,))
    text = value.strip().lower()
    if not text.startswith("#"):
        text = "#" + text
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
    return int(math.floor(max(0.0, min(1.0, c)) * 255.0 + 0.5))


def relative_luminance(rgb):
    return sum(k * _lin(c) for k, c in zip(LUM_COEF, rgb))


def contrast_ratio(rgb1, rgb2):
    """WCAG 2.2 ratio, always >= 1."""
    l1, l2 = relative_luminance(rgb1), relative_luminance(rgb2)
    if l1 < l2:
        l1, l2 = l2, l1
    return (l1 + 0.05) / (l2 + 0.05)


def greyscale(rgb):
    """Chroma -> 0, lightness kept: the print / monochrome-projector case."""
    y = relative_luminance(rgb)
    return (_enc(y), _enc(y), _enc(y))


def _mat_vec(matrix, vec):
    return tuple(sum(matrix[r][k] * vec[k] for k in range(3)) for r in range(3))


def srgb_to_xyz(rgb):
    lin = [_lin(c) for c in rgb]
    return (
        0.4124564 * lin[0] + 0.3575761 * lin[1] + 0.1804375 * lin[2],
        0.2126729 * lin[0] + 0.7151522 * lin[1] + 0.0721750 * lin[2],
        0.0193339 * lin[0] + 0.1191920 * lin[1] + 0.9503041 * lin[2],
    )


def xyz_to_srgb(xyz):
    return (
        3.2404541621141054 * xyz[0] - 1.5371385940306089 * xyz[1]
        - 0.4985372796650679 * xyz[2],
        -0.9692660305051830 * xyz[0] + 1.8760108477270071 * xyz[1]
        + 0.0415560105131916 * xyz[2],
        0.0556434309591147 * xyz[0] - 0.2039769638530856 * xyz[1]
        + 1.0569715142444376 * xyz[2],
    )

def _f(t):
    return t ** (1 / 3.0) if t > 0.008856 else (7.787 * t) + (16 / 116.0)


def _finv(ft):
    return ft ** 3.0 if ft > 0.206893 else (ft - 16 / 116.0) / 7.787


def srgb_to_lab(rgb):
    xyz = srgb_to_xyz(rgb)
    fx, fy, fz = (_f(v / n) for v, n in zip(xyz, XYZ_N))
    return (116.0 * fy - 16.0, 500.0 * (fx - fy), 200.0 * (fy - fz))


def lab_to_srgb(lab):
    fy = (lab[0] + 16.0) / 116.0
    fx = fy + lab[1] / 500.0
    fz = fy - lab[2] / 200.0
    xyz = (XYZ_N[0] * _finv(fx), XYZ_N[1] * _finv(fy), XYZ_N[2] * _finv(fz))
    return tuple(_enc(v) for v in xyz_to_srgb(xyz))


def delta_e_ab(lab1, lab2):
    return math.sqrt(sum((a - b) ** 2 for a, b in zip(lab1, lab2)))


def delta_e_94(lab1, lab2, kL=1.0, K1=0.045, K2=0.015):
    """CIE 1994 graphic-arts weighting (kL=1, K1=0.045, K2=0.015, lC=lH=1).

    Asymmetric by construction (the reference colours its SC/SH terms), so
    the smaller of the two directions is reported — the standard
    single-number reading, matching ``cvd_palette_chk.delta_e_94``.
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
        val = math.sqrt((dL / kL) ** 2 + (dC / SC) ** 2 + dH2 / (SH * SH))
        if best is None or val < best:
            best = val
    return best


def delta_e_00(lab1, lab2, kL=1.0, kC=1.0, kH=1.0):
    """CIEDE2000 (Sharma, Wu & Dalal 2005, ANSI/IES RP 17-3)."""
    L1, a1, b1 = lab1
    L2, a2, b2 = lab2
    C1 = math.hypot(a1, b1)
    C2 = math.hypot(a2, b2)
    Cb = (C1 + C2) / 2.0
    G = 0.5 * (1 - math.sqrt(Cb ** 7 / (Cb ** 7 + 25.0 ** 7)))
    a1p, a2p = (1 + G) * a1, (1 + G) * a2
    C1p, C2p = math.hypot(a1p, b1), math.hypot(a2p, b2)
    h1p = math.degrees(math.atan2(b1, a1p)) % 360
    h2p = math.degrees(math.atan2(b2, a2p)) % 360
    dLp = L2 - L1
    dCp = C2p - C1p
    if C1p * C2p == 0:
        dhp = 0.0
    elif abs(h2p - h1p) <= 180:
        dhp = h2p - h1p
    elif h2p - h1p > 180:
        dhp = h2p - h1p - 360
    else:
        dhp = h2p - h1p + 360
    dHp = 2 * math.sqrt(C1p * C2p) * math.sin(math.radians(dhp / 2.0))
    Lbp = (L1 + L2) / 2.0
    Cbp = (C1p + C2p) / 2.0
    if C1p * C2p == 0:
        hbp = h1p + h2p
    elif abs(h1p - h2p) <= 180:
        hbp = (h1p + h2p) / 2.0
    elif h1p + h2p < 360:
        hbp = (h1p + h2p + 360) / 2.0
    else:
        hbp = (h1p + h2p - 360) / 2.0
    T = (1 - 0.17 * math.cos(math.radians(hbp - 30))
         + 0.24 * math.cos(math.radians(2 * hbp))
         + 0.32 * math.cos(math.radians(3 * hbp + 6))
         - 0.20 * math.cos(math.radians(4 * hbp - 63)))
    d_th = 30 * math.exp(-(((hbp - 275) / 25.0) ** 2))
    Rc = 2 * math.sqrt(Cbp ** 7 / (Cbp ** 7 + 25.0 ** 7))
    Sl = 1 + (0.015 * (Lbp - 50) ** 2) / math.sqrt(20 + (Lbp - 50) ** 2)
    Sc = 1 + 0.045 * Cbp
    Sh = 1 + 0.015 * Cbp * T
    Rt = -math.sin(math.radians(2 * d_th)) * Rc
    return math.sqrt((dLp / (kL * Sl)) ** 2 + (dCp / (kC * Sc)) ** 2
                     + (dHp / (kH * Sh)) ** 2
                     + Rt * (dCp / (kC * Sc)) * (dHp / (kH * Sh)))


METRICS = {"cie76": delta_e_ab, "cie94": delta_e_94, "cie00": delta_e_00}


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
        return table[low]
    frac = (sev - low) / 10.0
    lo, hi = table[low], table[high]
    return tuple(tuple(lo[r][c] * (1 - frac) + hi[r][c] * frac
                       for c in range(3)) for r in range(3))


def simulate(rgb, deficiency, severity=100):
    """The sRGB triple a viewer of that class sees."""
    matrix = machado_matrix(deficiency, severity)
    lin = [_lin(c) for c in rgb]
    return tuple(_enc(v) for v in _mat_vec(matrix, lin))

def pair_eval(rgb1, rgb2, deficiencies=DEFICIENCIES, severity=100,
              metric_name="cie76", threshold=JND, min_lum_ratio=MIN_LUM_RATIO):
    """Grade one series pair on both channels. Pure, no I/O."""
    if metric_name not in METRICS:
        raise InputError("unknown metric %r (known: %s)"
                         % (metric_name, ", ".join(sorted(METRICS))))
    if not deficiencies:
        raise InputError("at least one deficiency must be graded")
    de = METRICS[metric_name]
    for kind in deficiencies:
        if kind not in MACHADO2009:
            raise InputError("unknown deficiency %r (known: %s)"
                             % (kind, ", ".join(sorted(MACHADO2009))))
    lab1, lab2 = srgb_to_lab(rgb1), srgb_to_lab(rgb2)
    de_normal = de(lab1, lab2)
    per_def = {}
    de_seen = math.inf
    worst = None
    for kind in deficiencies:
        seen1 = srgb_to_lab(simulate(rgb1, kind, severity))
        seen2 = srgb_to_lab(simulate(rgb2, kind, severity))
        value = de(seen1, seen2)
        per_def[kind] = round(value, 4)
        if value < de_seen or worst is None:
            de_seen, worst = value, kind
    de_grey = de(srgb_to_lab(greyscale(rgb1)), srgb_to_lab(greyscale(rgb2)))
    lum_ratio = contrast_ratio(rgb1, rgb2)
    chromatic_ok = de_seen >= threshold
    luminance_ok = de_grey >= threshold
    if de_normal < threshold:
        verdict, channel = "identical", "none"
    elif chromatic_ok and luminance_ok:
        verdict, channel = "robust", "both"
    elif chromatic_ok:
        verdict, channel = "fragile", "chromatic"
    elif luminance_ok:
        verdict, channel = "fragile", "luminance"
    else:
        verdict, channel = "collapses", "none"
    return {
        "de_normal": round(de_normal, 4),
        "de_seen": round(de_seen, 4),
        "de_seen_by_deficiency": per_def,
        "worst_deficiency": worst,
        "de_grey": round(de_grey, 4),
        "lum_ratio": round(lum_ratio, 4),
        "chromatic_ok": chromatic_ok,
        "luminance_ok": luminance_ok,
        "verdict": verdict,
        "channel": channel,
        "flag": verdict in ("identical", "collapses"),
        "borderline": verdict == "fragile",
        "lum_below_convention": lum_ratio < min_lum_ratio,
    }


def classify(pairs):
    """Split graded pairs into the four verdict buckets (input order kept)."""
    buckets = {"identical": [], "collapses": [], "fragile": [], "robust": []}
    for entry in pairs:
        buckets[entry["verdict"]].append(entry)
    return buckets


def adjacency(n):
    """Consecutive pairs for a line chart: [(0,1), (1,2), ...]."""
    return [(i, i + 1) for i in range(max(0, n - 1))]


def all_pairs(n):
    return list(itertools.combinations(range(n), 2))


def max_clique(adj, nodes):
    """Largest mutually-connected subset (Bron-Kerbosch with pivot).

    ``adj`` maps node -> set of compatible nodes. Deterministic: candidates are
    visited in index order and equal-size ties pick the lexicographically
    smallest set, so a palette's capacity never flickers between runs.
    """
    order = sorted(nodes)
    best = []

    def expand(r, p, x):
        nonlocal best
        if not p and not x:
            if len(r) > len(best) or (len(r) == len(best) and r < best):
                best = list(r)
            return
        union = p | x
        pivot = max(union, key=lambda v: (len(adj.get(v, frozenset()) & p), -v))
        pn = adj.get(pivot, frozenset())
        for v in sorted(u for u in p if u not in pn):
            nbrs = adj.get(v, frozenset())
            expand(r + [v], {u for u in p if u in nbrs},
                   {u for u in x if u in nbrs})
            p = p - {v}
            x = x | {v}

    expand([], set(order), set())
    return sorted(best)


def longest_run(alive, n):
    """Longest consecutive True stretch of adjacency flags -> series count."""
    if n <= 0:
        return 0
    best = cur = 0
    for flag in alive:
        cur = cur + 1 if flag else 0
        best = max(best, cur)
    return best + 1


def _series_from_obj(obj, where):
    """One palette body -> [(label_or_None, hexstring), ...]."""
    if isinstance(obj, list):
        out = []
        for idx, item in enumerate(obj):
            if isinstance(item, str):
                out.append((None, item))
            elif isinstance(item, dict) and ("color" in item or "colour" in item):
                out.append((item.get("name"),
                           item.get("color", item.get("colour"))))
            else:
                raise InputError("%s[%d]: colour must be a string or a "
                                 "{name,color} object, got %r" % (where, idx, item))
        return out
    if isinstance(obj, dict):
        if "series" not in obj:
            raise InputError("%s: object has no 'series' array" % where)
        return _series_from_obj(obj["series"], "%s/series" % where)
    raise InputError("%s: palette must be an array or an object" % where)


def parse_palette(raw, where="palette"):
    """Palette / {series:[...]} / {palettes:{name:[...]}} -> [(name, series)]."""
    if isinstance(raw, dict) and "palettes" in raw:
        body = raw["palettes"]
        if not isinstance(body, dict) or not body:
            raise InputError("%s: 'palettes' must be a non-empty object" % where)
        return [(name, _series_from_obj(sub, "%s/%s" % (where, name)))
                for name, sub in body.items()]
    return [(None, _series_from_obj(raw, where))]


def guard_path(path, kind):
    text = str(path)
    for bad in PROTECTED:
        if text == bad or text.startswith(bad + "/"):
            raise InputError("%s path %r is inside the protected archive %r"
                             % (kind, text, bad))


SVG_COLOR_RE = re.compile(
    r"""\b(?:fill|stroke)\s*=\s*["']\s*(#[0-9a-fA-F]{3}|#[0-9a-fA-F]{6})\s*["']""")


def collect_svg_colors(text):
    """Literal hex fill/stroke values an SVG paints; document order, deduped."""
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


def load_palettes(paths, hex_list=None):
    """Read file paths (and optional inline --hex) -> [(name, series), ...]."""
    out = []
    for path in paths:
        if path == "-":
            out.extend(parse_palette(json.load(sys.stdin), "stdin"))
            continue
        guard_path(path, "input")
        try:
            with open(path, "r", encoding="utf-8") as handle:
                raw = json.load(handle)
        except OSError as exc:
            raise InputError("cannot read %s: %s" % (path, exc))
        except ValueError as exc:
            raise InputError("%s is not valid JSON: %s" % (path, exc))
        out.extend(parse_palette(raw, path))
    if hex_list:
        out.append(("--hex", [(None, tok) for tok in hex_list]))
    return out


def audit_palette(series, deficiencies=DEFICIENCIES, severity=100,
                  metric_name="cie76", threshold=JND,
                  min_lum_ratio=MIN_LUM_RATIO, adjacent=False):
    """Grade one palette -> series, pairs, buckets, capacity, suggested sets."""
    labels, rgbs = [], []
    for idx, (label, value) in enumerate(series):
        rgbs.append(parse_hex(value))
        labels.append(label or "series%d" % (idx + 1))
    n = len(rgbs)
    if n < 2:
        raise InputError("a palette needs >= 2 series to grade a pair (got %d)" % n)
    index = adjacency(n) if adjacent else all_pairs(n)
    pairs = []
    for i, j in index:
        entry = pair_eval(rgbs[i], rgbs[j], deficiencies, severity,
                          metric_name, threshold, min_lum_ratio)
        entry.update({"a": labels[i], "b": labels[j], "i": i, "j": j,
                      "hex": [to_hex(rgbs[i]), to_hex(rgbs[j])]})
        pairs.append(entry)
    buckets = classify(pairs)

    def clique_with(predicate, pool):
        adj = {i: set() for i in pool}
        for p in pairs:
            if predicate(p) and p["i"] in adj and p["j"] in adj:
                adj[p["i"]].add(p["j"])
                adj[p["j"]].add(p["i"])
        return max_clique(adj, pool) if pool else []

    pool = list(range(n))
    if adjacent:
        usable_clique = []
        robust_clique = []
        capacity_usable = longest_run([p["verdict"] in ("robust", "fragile")
                                       for p in pairs], n)
        capacity_robust = longest_run([p["verdict"] == "robust"
                                       for p in pairs], n)
    else:
        robust_clique = clique_with(lambda p: p["verdict"] == "robust", pool)
        usable_clique = clique_with(
            lambda p: p["verdict"] in ("robust", "fragile"), pool)
        capacity_robust = len(robust_clique)
        capacity_usable = len(usable_clique)
    return {
        "series": [{"label": labels[i], "hex": to_hex(rgbs[i]),
                    "luminance": round(relative_luminance(rgbs[i]), 6),
                    "lab": [round(v, 3) for v in srgb_to_lab(rgbs[i])]}
                   for i in range(n)],
        "n_series": n,
        "mode": "adjacent" if adjacent else "all_pairs",
        "pairs": pairs,
        "counts": {k: len(v) for k, v in buckets.items()},
        "findings": buckets["identical"] + buckets["collapses"],
        "borderline": buckets["fragile"],
        "robust_set": [labels[i] for i in robust_clique],
        "usable_set": [labels[i] for i in usable_clique],
        "capacity_robust": capacity_robust,
        "capacity_usable": capacity_usable,
    }


def audit(palette_list, **kwargs):
    """[(name, series)] -> [audit dict per palette]."""
    return [dict(name=name, **audit_palette(series, **kwargs))
            for name, series in palette_list]

def render_text(results, deficiencies, severity, metric_name, threshold,
                min_lum_ratio, adjacent):
    lines = ["colorblind-pair v%s  metric=%s severity=%s deficiencies=%s "
             "threshold=%.2f min_lum=%.2f%s"
             % (VERSION, metric_name, severity, "+".join(deficiencies),
                threshold, min_lum_ratio,
                "  ADJACENT-only" if adjacent else ""), ""]
    order = {"identical": 0, "collapses": 1, "fragile": 2, "robust": 3}
    mark = {"identical": "!!", "collapses": "!!", "fragile": " ~", "robust": "  ."}
    for res in results:
        lines.append("%s  (%d series)" % (res["name"] or "palette",
                                         res["n_series"]))
        lines.append("  " + "  ".join("%s=%s" % (s["label"], s["hex"])
                                      for s in res["series"]))
        for p in sorted(res["pairs"], key=lambda q: (order[q["verdict"]],
                                                     q["de_seen"], q["a"], q["b"])):
            lines.append("  %s %-14s %-14s n=%6.2f seen=%6.2f grey=%6.2f "
                         "lum=%5.2fx  %s (%s %s)%s"
                         % (mark[p["verdict"]], p["a"], p["b"], p["de_normal"],
                            p["de_seen"], p["de_grey"], p["lum_ratio"],
                            p["verdict"], p["hex"][0], p["hex"][1],
                            "" if p["worst_deficiency"] is None
                            else " via " + p["worst_deficiency"]))
        c = res["counts"]
        lines.append("  capacity: robust=%d usable=%d   pairs: robust=%d "
                     "fragile=%d collapses=%d identical=%d"
                     % (res["capacity_robust"], res["capacity_usable"],
                        c["robust"], c["fragile"], c["collapses"],
                        c["identical"]))
        if res["robust_set"]:
            lines.append("  largest robust set: %s" % ", ".join(res["robust_set"]))
        if res["findings"]:
            lines.append("  %d pair(s) need dash patterns, faceting or a "
                         "re-colour" % len(res["findings"]))
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def render_json(results, options):
    return {
        "schema": SCHEMA,
        "version": VERSION,
        "options": options,
        "summary": {
            "palettes": len(results),
            "pairs": sum(len(r["pairs"]) for r in results),
            "findings": sum(len(r["findings"]) for r in results),
            "borderline": sum(len(r["borderline"]) for r in results),
        },
        "palettes": results,
    }


def self_audit(results, threshold=JND, metric_name="cie76"):
    """Re-derive every claim by an independent path; [] when consistent."""
    problems = []
    for kind, table in MACHADO2009.items():
        for sev in range(0, 101, 10):
            for row in table[sev]:
                if abs(sum(row) - 1.0) > 5e-5:
                    problems.append("%s/%d row sums to %.6f"
                                    % (kind, sev, sum(row)))
        ident = table[0]
        if any(abs(ident[r][c] - (1.0 if r == c else 0.0)) > 1e-9
               for r in range(3) for c in range(3)):
            problems.append("%s/0 is not the identity" % kind)
    for grey in (0, 96, 128, 200, 255):
        rgb = (grey, grey, grey)
        for kind in MACHADO2009:
            if simulate(rgb, kind, 100) != rgb:
                problems.append("neutral %d moved by %s" % (grey, kind))
    if abs(sum(LUM_COEF) - 1.0) > 1e-9:
        problems.append("luminance coefficients do not sum to 1")
    de = METRICS[metric_name]
    for res in results:
        for p in res["pairs"]:
            again = pair_eval(parse_hex(p["hex"][0]), parse_hex(p["hex"][1]),
                              threshold=threshold, metric_name=metric_name)
            for key in ("de_normal", "de_seen", "de_grey", "verdict"):
                if again[key] != p[key]:
                    problems.append("%s vs %s: %s %r != %r"
                                    % (p["a"], p["b"], key, p[key], again[key]))
            if p["verdict"] == "robust" and not (
                    p["de_seen"] >= threshold and p["de_grey"] >= threshold):
                problems.append("%s vs %s robust on a dead channel"
                                % (p["a"], p["b"]))
            if p["verdict"] == "identical" and p["de_normal"] >= threshold:
                problems.append("%s vs %s identical above threshold"
                                % (p["a"], p["b"]))
        if res["capacity_robust"] > res["capacity_usable"]:
            problems.append("%s: robust capacity above usable capacity"
                            % res["name"])
        if res["capacity_robust"] > res["n_series"]:
            problems.append("%s: capacity above palette size" % res["name"])
    lab = [[srgb_to_lab(parse_hex(s["hex"])) for s in r["series"]]
           for r in results]
    for labs in lab:
        if de is delta_e_ab:
            for a, b, cix in itertools.combinations(range(len(labs)), 3):
                if (delta_e_ab(labs[a], labs[cix])
                        > delta_e_ab(labs[a], labs[b])
                        + delta_e_ab(labs[b], labs[cix]) + 1e-9):
                    problems.append("triangle inequality broken")
    return problems

DEMO = [
    ("luminance-fragile", ["#0033cc", "#6600cc", "#cc0066"]),
    ("collapsing", ["#003399", "#333399", "#0000cc"]),
    ("okabe-ito", ["#e69f00", "#56b4e9", "#009e73", "#f0e442", "#0072b2",
                   "#d55e00", "#cc79a7", "#000000"]),
]


def write_demo(dirpath):
    """Write a demo palette JSON into dirpath; return its path."""
    guard_path(dirpath, "output")
    os.makedirs(dirpath, exist_ok=True)
    path = os.path.join(dirpath, "colorblind-pair-demo.json")
    payload = {"palettes": dict(DEMO)}
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2)
        handle.write("\n")
    return path


def build_parser():
    parser = argparse.ArgumentParser(
        prog="colorblind_pair_cli",
        description="Grade chart series palettes on chromatic vs luminance "
                    "separation under Machado 2009 CVD simulation + greyscale.")
    parser.add_argument("paths", nargs="*", metavar="PATH",
                        help="palette JSON file(s); '-' reads stdin")
    parser.add_argument("--palette", action="append", dest="palettes",
                        default=[], metavar="PATH", help="palette JSON file")
    parser.add_argument("--hex", metavar="LIST",
                        help="inline palette: comma/space separated hex colours")
    parser.add_argument("--svg", action="append", dest="svgs", default=[],
                        metavar="PATH", help="audit an SVG's painted hex colours")
    parser.add_argument("--deficiency", action="append", dest="defs", default=[],
                        choices=sorted(MACHADO2009),
                        help="default: protan + deutan")
    parser.add_argument("--severity", type=float, default=100.0)
    parser.add_argument("--metric", default="cie76", choices=sorted(METRICS))
    parser.add_argument("--threshold", type=float, default=JND)
    parser.add_argument("--min-lum-ratio", dest="min_lum_ratio", type=float,
                        default=MIN_LUM_RATIO)
    parser.add_argument("--adjacent", action="store_true",
                        help="line charts: grade consecutive series only")
    parser.add_argument("--gate", action="store_true",
                        help="exit 1 when any palette has a non-robust pair")
    parser.add_argument("--check", action="store_true",
                        help="re-derive independently; exit 3 on disagreement")
    parser.add_argument("--json", action="store_true", dest="as_json")
    parser.add_argument("--out", metavar="PATH")
    parser.add_argument("--quiet", action="store_true")
    parser.add_argument("--demo", nargs="?", const="/tmp/colorblind-pair-demo",
                        metavar="DIR",
                        help="write demo palettes to DIR and audit them")
    parser.add_argument("--version", action="version", version=VERSION)
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    deficiencies = tuple(args.defs) or DEFICIENCIES
    try:
        if not 0.0 <= args.severity <= 100.0:
            raise InputError("--severity must be within 0..100")
        if args.threshold <= 0:
            raise InputError("--threshold must be positive")
        if args.min_lum_ratio < 1.0:
            raise InputError("--min-lum-ratio must be >= 1.0")
        file_paths = list(args.paths) + list(args.palettes)
        inline = []
        if args.demo:
            file_paths.append(write_demo(args.demo))
        if args.hex:
            tokens = [t for t in re.split(r"[,\s]+", args.hex.strip()) if t]
            if len(tokens) < 2:
                raise InputError("--hex needs at least 2 colours")
            inline.append(("--hex", [(None, t) for t in tokens]))
        for path in args.svgs:
            guard_path(path, "input")
            try:
                with open(path, "r", encoding="utf-8",
                          errors="replace") as handle:
                    colors = collect_svg_colors(handle.read())
            except OSError as exc:
                raise InputError("cannot read %s: %s" % (path, exc))
            if len(colors) < 2:
                raise InputError("%s paints fewer than 2 literal hex colours "
                                 "(found %d)" % (path, len(colors)))
            inline.append((path, [(None, c) for c in colors]))
        if not file_paths and not inline:
            raise InputError("no palette given: pass PATH, --palette, --hex, "
                             "--svg or --demo")
        palettes = load_palettes(file_paths, None)
        palettes.extend(inline)
        if not palettes:
            raise InputError("no palette could be read")
        kwargs = {"deficiencies": deficiencies, "severity": args.severity,
                  "metric_name": args.metric, "threshold": args.threshold,
                  "min_lum_ratio": args.min_lum_ratio,
                  "adjacent": args.adjacent}
        results = audit(palettes, **kwargs)
    except InputError as exc:
        sys.stderr.write("error: %s\n" % exc)
        return EXIT_USAGE

    options = {"deficiencies": list(deficiencies), "severity": args.severity,
               "metric": args.metric, "threshold": args.threshold,
               "min_lum_ratio": args.min_lum_ratio,
               "adjacent": bool(args.adjacent)}
    if args.as_json:
        text = json.dumps(render_json(results, options), indent=2) + "\n"
    else:
        text = render_text(results, deficiencies, args.severity, args.metric,
                           args.threshold, args.min_lum_ratio, args.adjacent)
    findings = sum(len(r["findings"]) for r in results)
    problems = self_audit(results, args.threshold, args.metric) \
        if args.check else []
    try:
        if args.out:
            guard_path(args.out, "output")
            with open(args.out, "w", encoding="utf-8") as handle:
                handle.write(text)
        elif not args.quiet:
            sys.stdout.write(text)
    except InputError as exc:
        sys.stderr.write("error: %s\n" % exc)
        return EXIT_USAGE
    except OSError as exc:
        sys.stderr.write("error: cannot write output: %s\n" % exc)
        return EXIT_USAGE
    if args.check and problems:
        sys.stderr.write("check: %d disagreement(s)\n" % len(problems))
        for line in problems[:10]:
            sys.stderr.write("  - %s\n" % line)
        return EXIT_CHECK
    if args.gate and findings:
        return EXIT_FINDINGS
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())

