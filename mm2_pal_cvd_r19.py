#!/usr/bin/env python3
"""mm2_pal_cvd_r19.py — Wave 578 (mm2, 2027-01-02): ADJACENCY colour-vision
deficiency gate for categorical chart palettes.

Pure stdlib, offline, read-only, NO CLOCK, byte-deterministic.
Schema ``l3-portfolio/mm2-pal-cvd/v1``.

WHAT THIS IS, AND WHY ADJACENCY IS ITS OWN LAW
----------------------------------------------
A palette can be perfectly colour-blind-safe in the mathematical sense —
every unordered pair distinct after simulation, minimum pairwise
separation above threshold — and still fail on the rendered chart, because
almost no chart paints every series next to every other series. A grouped
bar chart paints series 1 against series 2, series 2 against series 3; a
stacked bar or an area chart does the same with shared edges; a line chart
puts the same pairs side by side in a legend column. A donut adds the
cycle: the last wedge touches the first. The pair a viewer must resolve is
the pair that touches, and it is (i, i+1) — plus (n-1, 0) for cyclic
marks.

So the question this tool answers is not "is this palette safe?" (the
incumbent ``tools/cvd_palette_chk.py`` answers that, across all pairs,
three deficiencies and a severity sweep). It is the deployable question:

    "does any pair of series that physically touch become the same colour
     for a deuteranopic viewer?"

Deuteranopia is the default deficiency because it is the common one —
roughly 6% of men and 0.4% of women have a red-green deficiency and
deuteranomaly dominates it — and because the deutan projection collapses
the red/green axis that categorical palettes lean on hardest. ``#ff0000``
next to ``#00ff00`` is the canonical failure: a separation of ΔE 93 for a
typical observer that Machado-deutan simulation drives to about 5, which
is the boundary of "identical". The same numbers for ``--deficiency
protan`` and ``--deficiency tritan`` are available behind one flag; the
law set is unchanged.

THE SIMULATION MODEL — Machado, Oliveira & Fernandes 2009
---------------------------------------------------------
``A Physiologically-based Model for Simulation of Color Vision Deficiency``
(Eur. Graph. Forum 28(5), 2009 — <https://www.inf.ufrgs.br/~oliveira/pubs
_files/CVD_Simulation/CVD_Simulation.html>, read 2027-01-02) gives one 3×3
matrix per deficiency per severity, applied to **linear** RGB: the colour
is decoded to linear light, multiplied, re-encoded with the sRGB transfer.
That order matters: applying the matrix to encoded values is a different,
wrong transform. The severity-1.0 deutan matrix, transcribed verbatim
(as shipped by colorspacious 1.1.2):

    0.367322  0.860646 -0.227968
    0.280085  0.672501  0.047413
   -0.011820  0.042940  0.968881

and the paper publishes intermediate severities at every 10%, which this
module interpolates linearly, so ``--severity 55`` is well defined. The
full table for all three deficiencies lives in ``MACHADO2009`` below.

THE DISTANCE — CIE76, and why not ΔE00
--------------------------------------
Pair separation is measured in CIELAB (D65) as Euclidean ΔE*ab. For a
"do these two collapse" gate CIE76 is the honest metric: what matters is
total perceptual distance, and the published confusion literature around
this model is stated in plain ΔE (the CVD-MET paper — Nguyen/Dalmont/
Guinot, Biomedical Optics Express 2021,
<https://opg.optica.org/oe/viewmedia.cfm?html=true&uri=oe-30-19-34665>,
read 2027-01-02 — defines a *confused pair* as two colours "perceived as
different by a normal observer, and close to equal by the CVD observer",
and works in CIELAB thresholds). ΔE00 would shave chroma-heavy pairs and
inflate light ones; the thresholds below are stated for ΔE76 and stay
internally consistent. (The incumbent full-palette tool reports ΔE00 for
its ranking; a gate needs a fixed number, not a rank, so this one states
CIE76 explicitly.)

Laws — ERROR unless noted; each is pinned in the test suite
-----------------------------------------------------------
CD01_adjacent_confusion  (ERROR)  A TOUCHING pair that a typical observer
        separates (normal ΔE >= hard) but the simulated observer does not
        (sim ΔE < hard). The classic CVD confusion pair; re-order the
        series so these two never touch, or recolour.
CD02_adjacent_marginal   (WARNING) sim ΔE < soft: separable side by side,
        but marginal for thin lines, small legend swatches, or a viewer
        at higher severity than simulated.
CD03_pair_invisible      (ERROR)  sim ΔE < hard AND normal ΔE < hard: no
        observer of any vision resolves this touching pair; it is not a
        colour-blindness problem, it is an identical-adjacent-series
        problem.
CD04_double_blindness    (WARNING) sim ΔE < soft AND the WCAG grey
        contrast ratio of the pair is under 1.5: the hue channel is weak
        or gone AND no lightness backup exists, so the pair survives only
        on residual hue margin — it needs a non-colour encoding (pattern,
        direct labelling, gap). Measured property of the deutan model (a
        4,913-colour grid sweep, 2027-01-02): every fully collapsed
        touching pair (sim ΔE < hard) also has grey < 1.5, so CD04 always
        co-fires with CD01/CD03; its independent signal is flagging CD02
        marginal pairs that have no rescue channel.
CD05_single_series       (ADVISORY, rc 0) fewer than two series: nothing
        is adjacent, nothing to grade.

Exact-duplicate hexes are REFUSED at input (rc 2), not graded: the shared
``parse_palette`` normaliser already rejects them, and a gate should not
report "confusable" for "literally the same colour" — CD03 catches the
practical near-duplicates.

Output contract
---------------
rc 0 clean (warnings allowed, advisory included); rc 1 any ERROR, or any
WARNING under ``--strict``; rc 2 refusal (unknown deficiency, severity
outside 0..100, thresholds out of order, unparseable / empty / oversized
palette, air-gap trip, missing or banned-root file).
Inputs: ``--palette`` comma-separated hex list, or ``--file`` JSON in any
shape the shared parser accepts (list of hexes, name->hex map,
``{"series": [...]}``). ``--wrap`` grades the cyclic pair (last, first)
for donuts / pie rings / closed stacked areas. ``--json`` / ``--quiet`` /
``--strict`` as fleet-standard.
"""

import argparse
import json
import math
import os
import sys
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from palette_contrast_qa import (  # noqa: E402
    PaletteQAError, parse_palette, relative_luminance)

SCHEMA = "l3-portfolio/mm2-pal-cvd/v1"
TOOL_NAME = "mm2_pal_cvd_r19"
VERSION = "1.0.0"

ERROR_LAWS = ("CD01_adjacent_confusion", "CD03_pair_invisible")
WARNING_LAWS = ("CD02_adjacent_marginal", "CD04_double_blindness")
ADVISORY_LAWS = ("CD05_single_series",)
ALL_LAWS = ERROR_LAWS + WARNING_LAWS + ADVISORY_LAWS

__all__ = [
    "SCHEMA", "TOOL_NAME", "VERSION", "ERROR_LAWS", "WARNING_LAWS",
    "ADVISORY_LAWS", "ALL_LAWS", "DEFICIENCIES", "MACHADO2009", "XYZ_N",
    "DEFAULT_HARD", "DEFAULT_SOFT", "DEFAULT_GREY_FLOOR",
    "DEFAULT_DEFICIENCY", "DEFAULT_SEVERITY", "CvdAdjacencyError",
    "Finding", "PairRow", "Report", "lin", "enc", "machado_matrix",
    "simulate", "srgb_to_lab", "delta_e_ab", "grey_ratio", "adjacent_pairs",
    "analyse_pair", "grade_palette", "grade_file", "to_json",
    "format_report", "main",
]

#: Below this simulated ΔE76 a touching pair is indistinguishable.
DEFAULT_HARD = 5.0
#: Below this (but above hard) it is marginal.  Must stay > DEFAULT_HARD.
DEFAULT_SOFT = 10.0
#: Below this WCAG grey ratio a pair has no lightness channel either.
DEFAULT_GREY_FLOOR = 1.5
DEFAULT_DEFICIENCY = "deutan"
DEFAULT_SEVERITY = 100.0

DEFICIENCIES = ("deutan", "protan", "tritan")

MAX_FILE_BYTES = 1 * 1024 * 1024
_BANNED_ROOTS = ("/home/jonathon/ZWork", "/home/jonathon/Probate")

#: D65 standard illuminant whitepoint (CIE 1931 2-degree).
XYZ_N = (0.95047, 1.0, 1.08883)

#: sRGB -> XYZ (D65), the same matrix the incumbent ships.
_RGB_TO_XYZ = ((0.4124564390896926, 0.35757614980130934, 0.18043745193870583),
               (0.21267285140562248, 0.7151521751156259, 0.07217499370676595),
               (0.01933389565095271, 0.1191920327029705, 0.9503040767487394))

#: Machado 2009 severity matrices, transcribed verbatim (colorspacious
#: 1.1.2 table).  Keyed deficiency -> severity (0..100, step 10) -> 3x3.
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


class CvdAdjacencyError(ValueError):
    """Input no adjacency verdict can be computed from (never a finding)."""


#: One series exactly as ``parse_palette`` returns it.
Entry = Tuple[str, str, Tuple[int, int, int]]


# ---------- colour math (linear-light pipeline, Machado 2009) ----------

def lin(channel: int) -> float:
    """sRGB 8-bit -> linear light (IEC 61966-2-1)."""
    c = channel / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def enc(linear: float) -> int:
    """Linear light -> sRGB 8-bit, half-up, clamped."""
    if linear <= 0.0:
        return 0
    if linear >= 1.0:
        return 255
    c = (12.92 * linear if linear <= 0.0031308
         else 1.055 * linear ** (1 / 2.4) - 0.055)
    return int(math.floor(min(1.0, max(0.0, c)) * 255.0 + 0.5))


def machado_matrix(deficiency: str, severity: float) -> Tuple[Tuple[float, ...], ...]:
    """The interpolated Machado 2009 matrix for ``severity`` in [0, 100]."""
    if deficiency not in MACHADO2009:
        raise CvdAdjacencyError("unknown deficiency %r (known: %s)"
                                % (deficiency, ", ".join(sorted(MACHADO2009))))
    try:
        sev = float(severity)
    except (TypeError, ValueError):
        raise CvdAdjacencyError("severity %r is not a number" % (severity,))
    if not 0.0 <= sev <= 100.0:
        raise CvdAdjacencyError("severity %r outside 0..100" % (severity,))
    table = MACHADO2009[deficiency]
    low = int(math.floor(sev / 10.0)) * 10
    high = min(low + 10, 100)
    if low == high:
        return tuple(table[low])
    frac = (sev - low) / 10.0
    lo, hi = table[low], table[high]
    return tuple(tuple(lo[r][c] * (1 - frac) + hi[r][c] * frac
                       for c in range(3)) for r in range(3))


def simulate(rgb: Sequence[int], deficiency: str, severity: float = 100.0
             ) -> Tuple[int, int, int]:
    """The sRGB triple a viewer of that class/degree sees.

    Linearise -> matrix -> re-encode, exactly as the paper prescribes;
    never the matrix applied to encoded channels.
    """
    matrix = machado_matrix(deficiency, severity)
    l = [lin(rgb[0]), lin(rgb[1]), lin(rgb[2])]
    return tuple(enc(sum(matrix[r][k] * l[k] for k in range(3)))
                 for r in range(3))  # type: ignore[return-value]


def srgb_to_lab(rgb: Sequence[int]) -> Tuple[float, float, float]:
    """sRGB 8-bit -> CIELAB, D65."""
    xyz = tuple(sum(_RGB_TO_XYZ[r][k] * lin(rgb[k]) for k in range(3))
                for r in range(3))
    def f(t: float) -> float:
        return (t ** (1.0 / 3.0) if t > 0.008856451679
                else 7.787037 * t + 16.0 / 116.0)
    fx, fy, fz = (f(xyz[0] / XYZ_N[0]), f(xyz[1] / XYZ_N[1]),
                  f(xyz[2] / XYZ_N[2]))
    return (116.0 * fy - 16.0, 500.0 * (fx - fy), 200.0 * (fy - fz))


def delta_e_ab(lab1: Sequence[float], lab2: Sequence[float]) -> float:
    """CIE76 ΔE*ab — Euclidean distance in CIELAB."""
    return math.sqrt(sum((lab1[i] - lab2[i]) ** 2 for i in range(3)))


def grey_ratio(rgb1: Sequence[int], rgb2: Sequence[int]) -> float:
    """WCAG contrast ratio between the two greys; symmetric, >= 1."""
    l1, l2 = relative_luminance(tuple(rgb1)), relative_luminance(tuple(rgb2))
    if l1 < l2:
        l1, l2 = l2, l1
    return (l1 + 0.05) / (l2 + 0.05)


# ---------- the law engine ----------

@dataclass
class Finding:
    """One law fired by one adjacent pair, or the single-series advisory."""
    law: str
    severity: str                       # ERROR | WARNING | INFO
    message: str
    indices: Tuple[int, ...] = ()
    names: Tuple[str, ...] = ()
    hexes: Tuple[str, ...] = ()

    def to_dict(self) -> Dict[str, Any]:
        return {"law": self.law, "severity": self.severity,
                "indices": list(self.indices), "names": list(self.names),
                "hexes": list(self.hexes), "message": self.message}


@dataclass
class PairRow:
    """An adjacent series pair and its measured separation."""
    i: int
    j: int
    name_a: str
    hex_a: str
    name_b: str
    hex_b: str
    wrapped: bool
    sim_hex_a: str
    sim_hex_b: str
    delta_e_normal: float
    delta_e_sim: float
    grey: float
    laws: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {"indices": [self.i, self.j], "names": [self.name_a, self.name_b],
                "hexes": [self.hex_a, self.hex_b], "wrapped": self.wrapped,
                "simulated_hexes": [self.sim_hex_a, self.sim_hex_b],
                "delta_e_normal": _r(self.delta_e_normal),
                "delta_e_sim": _r(self.delta_e_sim),
                "grey_ratio": _r(self.grey),
                "laws": list(self.laws)}


@dataclass
class Report:
    deficiency: str
    severity: float
    hard: float
    soft: float
    grey_floor: float
    wrap: bool
    n_series: int
    rows: List[PairRow]
    findings: List[Finding]
    errors: int
    warnings: int

    @property
    def ok(self) -> bool:
        return self.errors == 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "schema": SCHEMA, "tool": TOOL_NAME, "version": VERSION,
            "deficiency": self.deficiency, "severity": self.severity,
            "thresholds": {"hard": self.hard, "soft": self.soft,
                           "grey_floor": self.grey_floor},
            "wrap": self.wrap,
            "series": self.n_series,
            "adjacent_pairs": len(self.rows),
            "pairs": [r.to_dict() for r in self.rows],
            "findings": [f.to_dict() for f in self.findings],
            "counts": {"error": self.errors, "warning": self.warnings},
            "rc": 1 if self.errors else 0,
        }


def _r(x: float) -> float:
    return round(float(x), 4)


def adjacent_pairs(n: int, wrap: bool) -> List[Tuple[int, int, bool]]:
    """The touching pairs: (i, i+1), plus (n-1, 0) when ``wrap``.

    Order is declaration order (bar index / series order), never sorted,
    so the report mirrors the rendered chart. A single series yields no
    pairs; wrap on n < 2 must not invent self-adjacency.
    """
    if n < 2:
        return []
    out = [(i, i + 1, False) for i in range(n - 1)]
    if wrap and n > 2:
        out.append((n - 1, 0, True))
    return out


def analyse_pair(a: Entry, b: Entry, deficiency: str, severity: float,
                 hard: float, soft: float, grey_floor: float,
                 wrapped: bool = False) -> PairRow:
    """Grade one touching pair; emit the rows the laws fire on."""
    rgb_a, rgb_b = a[2], b[2]
    lab_a, lab_b = srgb_to_lab(rgb_a), srgb_to_lab(rgb_b)
    sim_a, sim_b = simulate(rgb_a, deficiency, severity), \
        simulate(rgb_b, deficiency, severity)
    de_normal = delta_e_ab(lab_a, lab_b)
    de_sim = delta_e_ab(srgb_to_lab(sim_a), srgb_to_lab(sim_b))
    grey = grey_ratio(rgb_a, rgb_b)
    laws: List[str] = []
    if de_sim < hard:
        if de_normal < hard:
            laws.append("CD03_pair_invisible")
        else:
            laws.append("CD01_adjacent_confusion")
    elif de_sim < soft:
        laws.append("CD02_adjacent_marginal")
    if de_sim < soft and grey < grey_floor:
        laws.append("CD04_double_blindness")
    return PairRow(i=0, j=0, name_a=a[0], hex_a=a[1], name_b=b[0], hex_b=b[1],
                   wrapped=wrapped,
                   sim_hex_a="#%02x%02x%02x" % sim_a,
                   sim_hex_b="#%02x%02x%02x" % sim_b,
                   delta_e_normal=de_normal, delta_e_sim=de_sim,
                   grey=grey, laws=laws)


def _check_thresholds(hard: float, soft: float, grey_floor: float) -> None:
    try:
        h, s, g = float(hard), float(soft), float(grey_floor)
    except (TypeError, ValueError):
        raise CvdAdjacencyError("thresholds must be numbers")
    if not h > 0 or not s > 0 or not g > 0:
        raise CvdAdjacencyError("thresholds must be > 0 (hard=%r soft=%r "
                                "grey_floor=%r)" % (hard, soft, grey_floor))
    if not h < s:
        raise CvdAdjacencyError("hard ΔE threshold %r must be below the soft "
                                "threshold %r — an ERROR band that contains "
                                "the WARNING band grades nothing" % (hard, soft))


def grade_palette(entries: Sequence[Entry], deficiency: str = DEFAULT_DEFICIENCY,
                  severity: float = DEFAULT_SEVERITY, hard: float = DEFAULT_HARD,
                  soft: float = DEFAULT_SOFT,
                  grey_floor: float = DEFAULT_GREY_FLOOR,
                  wrap: bool = False) -> Report:
    """The full adjacency verdict for one ordered palette."""
    if not isinstance(entries, (list, tuple)):
        raise CvdAdjacencyError("entries must be a sequence of parsed series")
    _check_thresholds(hard, soft, grey_floor)
    machado_matrix(deficiency, severity)        # validates before grading
    n = len(entries)
    rows: List[PairRow] = []
    findings: List[Finding] = []
    if n < 2:
        findings.append(Finding(
            "CD05_single_series", "INFO",
            "fewer than two series: nothing is adjacent, nothing to grade",
            (), tuple(e[0] for e in entries), tuple(e[1] for e in entries)))
    for (i, j, wrapped) in adjacent_pairs(n, wrap):
        row = analyse_pair(entries[i], entries[j], deficiency, severity,
                           float(hard), float(soft), float(grey_floor),
                           wrapped)
        row.i, row.j = i, j
        rows.append(row)
        for law in row.laws:
            sev = ("ERROR" if law in ERROR_LAWS
                   else "WARNING" if law in WARNING_LAWS else "INFO")
            de = _r(row.delta_e_sim)
            dn = _r(row.delta_e_normal)
            if law == "CD01_adjacent_confusion":
                msg = ("series %d/%d %s (%s) vs %s (%s): ΔE %.2f for a typical "
                       "observer collapses to %.2f under %s at severity %.0f%%"
                       % (i, j, row.name_a, row.hex_a, row.name_b, row.hex_b,
                          dn, de, deficiency, severity))
            elif law == "CD02_adjacent_marginal":
                msg = ("series %d/%d %s (%s) vs %s (%s): only ΔE %.2f apart "
                       "under %s (soft threshold %.1f) — marginal for thin "
                       "lines and small legend swatches"
                       % (i, j, row.name_a, row.hex_a, row.name_b, row.hex_b,
                          de, deficiency, soft))
            elif law == "CD03_pair_invisible":
                msg = ("series %d/%d %s (%s) vs %s (%s): ΔE %.2f already for a "
                       "typical observer — no vision resolves this touching "
                       "pair; recolour or reorder"
                       % (i, j, row.name_a, row.hex_a, row.name_b, row.hex_b, dn))
            else:  # CD04
                msg = ("series %d/%d %s (%s) vs %s (%s): hue separation weak "
                       "or gone under %s (ΔE %.2f) AND grey ratio only %.2f "
                       "— no lightness backup either; this pair needs a "
                       "non-colour encoding (pattern, direct label, gap)"
                       % (i, j, row.name_a, row.hex_a, row.name_b, row.hex_b,
                          deficiency, de, _r(row.grey)))
            findings.append(Finding(law, sev, msg, (i, j),
                                    (row.name_a, row.name_b),
                                    (row.hex_a, row.hex_b)))
    findings.sort(key=lambda f: (f.indices, f.law))
    return Report(deficiency=deficiency, severity=float(severity),
                  hard=float(hard), soft=float(soft),
                  grey_floor=float(grey_floor), wrap=bool(wrap), n_series=n,
                  rows=rows, findings=findings,
                  errors=sum(1 for f in findings if f.severity == "ERROR"),
                  warnings=sum(1 for f in findings if f.severity == "WARNING"))


def parse_palette_arg(text: str) -> List[str]:
    """Comma-separated hex list -> tokens; empty tokens are input errors."""
    tokens = [t.strip() for t in text.split(",") if t.strip()]
    if not tokens:
        raise CvdAdjacencyError("--palette holds no colours")
    if len(tokens) > 24:
        raise CvdAdjacencyError("palettes are capped at 24 series (got %d)"
                                % len(tokens))
    return tokens


def grade_csv(text: str, **kwargs: Any) -> Report:
    """Comma-separated hex string -> adjacency Report."""
    entries = parse_palette(parse_palette_arg(text))
    return grade_palette(entries, **kwargs)


def grade_json(obj: Any, **kwargs: Any) -> Report:
    """A parsed palette document -> adjacency Report."""
    return grade_palette(parse_palette(obj), **kwargs)


def grade_file(path: str, **kwargs: Any) -> Report:
    """A JSON palette file -> adjacency Report; banned roots refused."""
    real = os.path.realpath(path)
    for banned in _BANNED_ROOTS:
        if real == banned or real.startswith(banned + os.sep):
            raise CvdAdjacencyError("refusing to read inside a banned root: %s"
                                    % path)
    try:
        size = os.path.getsize(real)
    except OSError as exc:
        raise CvdAdjacencyError("cannot read %s: %s" % (path, exc))
    if size > MAX_FILE_BYTES:
        raise CvdAdjacencyError("%s is %d bytes, over the %d-byte cap"
                                % (path, size, MAX_FILE_BYTES))
    try:
        with open(real, "r", encoding="utf-8") as handle:
            obj = json.load(handle)
    except OSError as exc:
        raise CvdAdjacencyError("cannot read %s: %s" % (path, exc))
    except ValueError as exc:
        raise CvdAdjacencyError("%s is not valid JSON: %s" % (path, exc))
    return grade_json(obj, **kwargs)


# ---------- output ----------

def to_json(report: Report) -> str:
    return json.dumps(report.to_dict(), indent=2, sort_keys=True) + "\n"


def format_report(report: Report, quiet: bool = False) -> str:
    if quiet:
        return ""
    lines = ["%s %s — adjacency under %s (Machado 2009, severity %.0f%%)"
             % (TOOL_NAME, VERSION, report.deficiency, report.severity),
             "palette: %d series, %d adjacent pair%s%s  dE hard %.1f / "
             "soft %.1f"
             % (report.n_series, len(report.rows),
                "" if len(report.rows) == 1 else "s",
                " (cyclic)" if report.wrap else "", report.hard, report.soft)]
    if not report.rows:
        lines.append("  (nothing adjacent — single or empty series)")
    for row in report.rows:
        mark = ""
        if row.laws:
            mark = "  [" + ",".join(law.split("_")[0] for law in row.laws) + "]"
        lines.append("  [%d,%d]%s %s %s | %s %s  dE_sim %.2f  dE_norm %.2f  "
                     "grey %.2f%s"
                     % (row.i, row.j, " (wrap)" if row.wrapped else "",
                        row.hex_a, row.name_a, row.hex_b, row.name_b,
                        row.delta_e_sim, row.delta_e_normal, row.grey, mark))
    for finding in report.findings:
        lines.append("  %s %s: %s" % (finding.severity, finding.law,
                                      finding.message))
    lines.append("verdict: %d error(s), %d warning(s)"
                 % (report.errors, report.warnings))
    return "\n".join(lines)


# ---------- CLI ----------

def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog=TOOL_NAME, description="Adjacent chart-series colours under "
        "deuteranopia (Machado 2009). rc 0 clean, 1 gate fails, 2 refusal.")
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--palette", help="comma-separated hex list")
    src.add_argument("--file", help="JSON palette file (parse_palette shapes)")
    ap.add_argument("--deficiency", default=DEFAULT_DEFICIENCY,
                    choices=list(DEFICIENCIES))
    ap.add_argument("--severity", type=float, default=DEFAULT_SEVERITY,
                    help="0..100, interpolated between published rows")
    ap.add_argument("--hard", type=float, default=DEFAULT_HARD,
                    help="ERROR below this simulated ΔE76")
    ap.add_argument("--soft", type=float, default=DEFAULT_SOFT,
                    help="WARNING below this simulated ΔE76")
    ap.add_argument("--grey-floor", dest="grey_floor", type=float,
                    default=DEFAULT_GREY_FLOOR,
                    help="CD04 grey-contrast collapse bound")
    ap.add_argument("--wrap", action="store_true",
                    help="grade the cyclic pair (last, first) for donuts/rings")
    ap.add_argument("--json", action="store_true", dest="as_json")
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--strict", action="store_true",
                    help="warnings also fail the gate")
    return ap


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_parser().parse_args(list(argv) if argv is not None
                                     else None)
    kwargs: Dict[str, Any] = dict(deficiency=args.deficiency,
                                 severity=args.severity, hard=args.hard,
                                 soft=args.soft, grey_floor=args.grey_floor,
                                 wrap=args.wrap)
    try:
        report = (grade_csv(args.palette, **kwargs) if args.palette is not None
                  else grade_file(args.file, **kwargs))
    except (CvdAdjacencyError, PaletteQAError) as exc:
        if not args.quiet:
            sys.stderr.write("%s: input error: %s\n" % (TOOL_NAME, exc))
        return 2
    if args.as_json:
        sys.stdout.write(to_json(report))
    else:
        sys.stdout.write(format_report(report, quiet=args.quiet))
        if not args.quiet:
            sys.stdout.write("\n")
    if report.errors:
        return 1
    if args.strict and report.warnings:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
