"""palette_contrast_qa.py — ship-gate for chart palettes: WCAG marks + CVD collapse
+ proven repairs, in one verdict document (pure stdlib, offline, no clock).

Root product module (repo root, ``svg_roc_curve.py`` / ``eval_regression_diff.py``
sibling pattern) — importable API, not a ``tools/*_cli.py`` wrapper.

THE QUESTION THIS ANSWERS (and why no sibling covers it)
    ``tools/cvd_palette_chk.py`` owns series-vs-series SEPARATION (dE under
    Machado 2009 simulation).  ``tools/svg_wcag_palette_cli.py`` owns painted
    SVG colours vs a declared background.  ``tools/chart_contrast_audit.py``
    owns raw pair ratios.  None of them answers the ship question: *given this
    palette and this background, does every series pass WCAG 2.2 SC 1.4.11 as
    a graphical object, does every pair stay distinguishable across the whole
    severity ladder for protan and deutan vision, and if a colour fails, which
    hex ships instead?*  This module joins both axes into ONE verdict
    (``ship`` / ``ship_with_caveats`` / ``block``) plus re-measured repairs —
    and it gates the repo's own shipped chart palettes (``NAMED_PALETTES``).

LAWS
    1. Mark contrast (SC 1.4.11): a graphical object needs contrast >= 3.0
       against its background — CR = (L_hi + 0.05) / (L_lo + 0.05) with
       L = 0.2126R + 0.7152G + 0.0722B over LINEAR sRGB channels
       (https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html).
    2. CVD collapse: a series pair whose simulated CIELAB distance drops below
       the just-noticeable difference (dE*ab 2.3, Machado severity ladder
       10..100) is indistinguishable to some viewer at some severity —
       BLOCKING, regardless of WCAG ratios.  JND ~ 1 dE unit is the
       Wyszecki-Stevens convention the sibling auditor also uses.
       Machado, Oliveira & Fernandes (2009), IEEE TVCG 15(5):1291,
       doi 10.1109/TVCG.2009.113 — matrices reproduced EXACTLY; a test
       cross-checks every embedded row against ``tools.cvd_palette_chk`` so
       the two can never drift.
    3. Repairs must be PROVEN: every suggested hex is re-measured by this
       module and refused if it fails — no shipping an unverified fix
       (same law as ``tools/palette_contrast_repair_svg.py``).
    4. Grayscale dependence is ADVISORY, never blocking: |dL*| < threshold
       says the pair leans on hue alone (print fallback risk); the spec has
       no lightness-number requirement, so this module does not invent one.
    5. Fail closed: an unjudgeable palette raises ``PaletteQAError``;
       borderline (JND <= dE < 2*JND) is a WARNING, never silently shipped.

INPUT SHAPES (auto-detected, like the sibling auditor)
    ["#e69f00", "#56b4e9", ...]
    {"series": [{"name": "A", "color": "#e69f00"}, ...]}
    {"series": ["#e69f00", ...]}
    {"baseline": "#0072b2", "candidate": "#d55e00"}        # name -> hex map

VERDICT ENVELOPE (schema ``l3-portfolio/palette-contrast-qa/v1``)
    {schema, name, background, verdict, thresholds{...},
     series[{name, hex, contrast, mark_pass, l_star}],
     pairs[{a, b, d_e_normal, d_e_worst, worst_at{deficiency, severity},
            first_fail{deficiency, severity}, borderline, gray_delta}],
     findings[{kind, level, subject, detail}],
     repairs[{subject, hex, suggested, ratio_after}]}
    Deterministic: every list is in declaration order; floats are rounded to
    6 dp in the document so the JSON is byte-stable across runs.
"""

import html
import math
import re

SCHEMA = "l3-portfolio/palette-contrast-qa/v1"

JND = 2.3                     # ~1 JND; 2.3 = the repo's separation floor
BORDERLINE = 2.0 * JND        # below this but above JND = warning band
DEFAULT_SEVERITIES = (10, 20, 30, 40, 50, 60, 70, 80, 90, 100)
DEFAULT_DEFICIENCIES = ("protan", "deutan")   # tritan advisory by prevalence
PREVALENCE = {"protan": 2.0, "deutan": 2.3, "tritan": 0.02}
MIN_MARK_CONTRAST = 3.0       # WCAG 2.2 SC 1.4.11 graphical objects
MIN_GRAY_DELTA = 12.0         # advisory-only lightness floor (dL*)
MAX_SERIES = 24

HEX_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
AIRGAP_RE = re.compile(r"\bL2\b|GlassThorn|Probate|\bexplicit\b", re.I)

# The repo's own shipped chart palettes — gateable in CI without a caller file.
NAMED_PALETTES = {
    "svg_default_v1": ("#1d4ed8", "#047857", "#b45309",
                       "#be185d", "#6d28d9", "#0f766e"),
    "okabe_ito": ("#E69F00", "#56B4E9", "#009E73", "#F0E442",
                  "#0072B2", "#D55E00", "#CC79A7", "#000000"),
    "w527_roc_default": ("#1d4ed8", "#047857", "#b45309",
                         "#be185d", "#6d28d9", "#0f766e"),
}

# Machado, Oliveira & Fernandes (2009), IEEE TVCG 15(5):1291,
# doi 10.1109/TVCG.2009.113 — sRGB simulation matrices by severity decile,
# applied to LINEAR RGB. Rows sum to ~1.0 so neutrals map to themselves
# (asserted against tools/cvd_palette_chk.py in the test suite).
MACHADO2009 = {
    "protan": {
          0: ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)),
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
    "deutan": {
          0: ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)),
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
    "tritan": {
          0: ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)),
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

_XYZ_N = (0.95047, 1.0, 1.08883)


class PaletteQAError(ValueError):
    """Malformed palette, colour, threshold, or air-gap content (fail closed)."""


# ---------- colour maths (identical conventions to tools/cvd_palette_chk.py;
# ---------- the test suite pins that equivalence row-for-row) ----------

def parse_hex(value):
    """``#rgb`` / ``#rrggbb`` -> (r, g, b).  Anything else raises."""
    if not isinstance(value, str):
        raise PaletteQAError("colour %r is not a string" % (value,))
    text = value.strip().lower()
    if not HEX_RE.fullmatch(text):
        raise PaletteQAError("colour %r is not #rgb or #rrggbb" % (value,))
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


def relative_luminance(rgb):
    return (0.2126 * _lin(rgb[0]) + 0.7152 * _lin(rgb[1])
            + 0.0722 * _lin(rgb[2]))


def contrast_ratio(rgb1, rgb2):
    """WCAG 2.2 contrast ratio, always >= 1."""
    l1, l2 = relative_luminance(rgb1), relative_luminance(rgb2)
    if l1 < l2:
        l1, l2 = l2, l1
    return (l1 + 0.05) / (l2 + 0.05)


def _f(t):
    return (t ** (1.0 / 3.0) if t > 0.008856451679
            else 7.787037 * t + 16.0 / 116.0)


def srgb_to_lab(rgb):
    """sRGB 8-bit -> CIELAB (D65); same matrices as the sibling auditor."""
    lin = [_lin(rgb[0]), _lin(rgb[1]), _lin(rgb[2])]
    m = ((0.4124564390896926, 0.35757614980130934, 0.18043745193870583),
         (0.21267285140562248, 0.7151521751156259, 0.07217499370676595),
         (0.01933389565095271, 0.1191920327029705, 0.9503040767487394))
    xyz = tuple(sum(m[r][k] * lin[k] for k in range(3)) for r in range(3))
    fx, fy, fz = (_f(xyz[0] / _XYZ_N[0]), _f(xyz[1] / _XYZ_N[1]),
                  _f(xyz[2] / _XYZ_N[2]))
    return (116.0 * fy - 16.0, 500.0 * (fx - fy), 200.0 * (fy - fz))


def delta_e_ab(lab1, lab2):
    """CIE76 dE*ab — Euclidean distance in CIELAB."""
    return math.sqrt(sum((lab1[i] - lab2[i]) ** 2 for i in range(3)))


def machado_matrix(deficiency, severity):
    """Linear interpolation between Machado 2009 deciles; severity in [0, 100]."""
    if deficiency not in MACHADO2009:
        raise PaletteQAError("unknown deficiency %r (known: %s)"
                             % (deficiency, ", ".join(sorted(MACHADO2009))))
    sev = float(severity)
    if not 0.0 <= sev <= 100.0:
        raise PaletteQAError("severity %r outside 0..100" % (severity,))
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
    """The sRGB triple a viewer of that class/severity sees."""
    matrix = machado_matrix(deficiency, severity)
    lin = [_lin(rgb[0]), _lin(rgb[1]), _lin(rgb[2])]
    return tuple(_enc(sum(matrix[r][k] * lin[k] for k in range(3)))
                 for r in range(3))


# ---------- palette input ----------

def _guard_text(value, what):
    if not isinstance(value, str) or not value.strip():
        raise PaletteQAError("%s must be a non-empty string" % what)
    if AIRGAP_RE.search(value):
        raise PaletteQAError("%s %r trips the L3 air-gap guard" % (what, value))
    return value.strip()


def parse_palette(obj):
    """Any accepted input shape -> ordered [(name, hex), ...]."""
    if isinstance(obj, dict) and "series" in obj:
        series = obj["series"]
        if not isinstance(series, list) or not 1 <= len(series) <= MAX_SERIES:
            raise PaletteQAError("series must be a list of 1..%d entries"
                                 % MAX_SERIES)
        out = []
        for i, entry in enumerate(series):
            if isinstance(entry, str):
                out.append(("series_%02d" % (i + 1), entry))
            elif isinstance(entry, dict):
                name = _guard_text(entry.get("name", "series_%02d" % (i + 1)),
                                   "series name")
                color = entry.get("color")
                if not isinstance(color, str):
                    raise PaletteQAError("series %r has no colour string" % name)
                out.append((name, color))
            else:
                raise PaletteQAError("series entry %r is neither string nor "
                                     "object" % (entry,))
    elif isinstance(obj, (list, tuple)):
        if not 1 <= len(obj) <= MAX_SERIES:
            raise PaletteQAError("palette must hold 1..%d colours, got %d"
                                 % (MAX_SERIES, len(obj)))
        out = [("series_%02d" % (i + 1), c) for i, c in enumerate(obj)]
    elif isinstance(obj, dict):
        if not 1 <= len(obj) <= MAX_SERIES:
            raise PaletteQAError("name->hex map must hold 1..%d entries"
                                 % MAX_SERIES)
        out = [(_guard_text(k, "series name"), v) for k, v in obj.items()]
    else:
        raise PaletteQAError("palette must be a list, a name->hex map, or a "
                             "{'series': [...]} document")
    normalised = []
    seen = set()
    for name, color in out:
        rgb = parse_hex(color)
        hex_norm = to_hex(rgb)
        if hex_norm in seen:
            raise PaletteQAError("duplicate colour %s in palette" % hex_norm)
        seen.add(hex_norm)
        normalised.append((name, hex_norm, rgb))
    return normalised


# ---------- the gate ----------

def _r(x):
    return round(x, 6)


def _pair_rows(named, deficiencies, severities, jnd, borderline):
    rows = []
    labs = {name: srgb_to_lab(rgb) for name, _, rgb in named}
    sim_cache = {}
    for di, deficiency in enumerate(deficiencies):
        for sev in severities:
            for name, _, rgb in named:
                sim_cache[(di, sev, name)] = srgb_to_lab(
                    simulate(rgb, deficiency, sev))
    for i in range(len(named)):
        for j in range(i + 1, len(named)):
            a, b = named[i][0], named[j][0]
            d_e_normal = delta_e_ab(labs[a], labs[b])
            worst = None
            first_fail = None
            for di, deficiency in enumerate(deficiencies):
                for sev in severities:
                    d = delta_e_ab(sim_cache[(di, sev, a)],
                                   sim_cache[(di, sev, b)])
                    if worst is None or d < worst[0]:
                        worst = (d, deficiency, sev)
                    if first_fail is None and d < jnd:
                        first_fail = {"deficiency": deficiency, "severity": sev,
                                      "delta_e": _r(d)}
            rows.append({
                "a": a, "b": b,
                "d_e_normal": _r(d_e_normal),
                "d_e_worst": _r(worst[0]) if worst else None,
                "worst_at": ({"deficiency": worst[1], "severity": worst[2]}
                             if worst else None),
                "first_fail": first_fail,
                "borderline": bool(worst and jnd <= worst[0] < borderline),
                "gray_delta": _r(abs(labs[a][0] - labs[b][0])),
            })
    return rows


def repair(color, background, min_ratio=MIN_MARK_CONTRAST):
    """Nearest proven hex (scaled linear light) reaching ``min_ratio``.

    Returns None when the colour already passes.  On a light background the
    search darkens; on a dark one it lightens; contrast is monotone in the
    scale factor, so a bisection finds the boundary.  The suggestion is
    RE-MEASURED before being returned — this module never proposes a hex it
    cannot demonstrate (law 3).
    """
    rgb = parse_hex(color)
    bg = parse_hex(background)
    if contrast_ratio(rgb, bg) >= min_ratio:
        return None
    darken = relative_luminance(bg) > 0.5
    if darken:
        lo, hi = 0.0, 1.0          # t=0 (black) passes on a light bg
    else:
        lo, hi = 1.0, 12.0         # t=12 saturates toward white
    best = None
    for _ in range(60):
        t = (lo + hi) / 2.0
        scaled = tuple(_enc(_lin(c) * t) for c in rgb)
        if contrast_ratio(scaled, bg) >= min_ratio:
            best = scaled
            if darken:
                lo = t             # nearest to original: push back up
            else:
                hi = t
        else:
            if darken:
                hi = t
            else:
                lo = t
    if best is None:
        best = (0, 0, 0) if darken else (255, 255, 255)
    hex_out = to_hex(best)
    after = contrast_ratio(parse_hex(hex_out), bg)
    return {"suggested": hex_out, "ratio_after": _r(after)} if (
        after >= min_ratio) else None


def qa_palette(palette, background="#ffffff", *, name="chart-palette",
               min_mark_contrast=MIN_MARK_CONTRAST, jnd=JND,
               borderline=BORDERLINE, min_gray_delta=MIN_GRAY_DELTA,
               deficiencies=DEFAULT_DEFICIENCIES,
               severities=DEFAULT_SEVERITIES):
    """Full ship-gate verdict for one palette (see module docstring)."""
    name = _guard_text(name, "palette name")
    if not isinstance(background, str):
        raise PaletteQAError("background must be a hex string")
    bg = parse_hex(background)
    if isinstance(palette, str):
        if palette not in NAMED_PALETTES:
            raise PaletteQAError(
                "unknown named palette %r (known: %s)"
                % (palette, ", ".join(sorted(NAMED_PALETTES))))
        palette = list(NAMED_PALETTES[palette])
    named = parse_palette(palette)
    if not 0.0 < float(min_mark_contrast) <= 21.0:
        raise PaletteQAError("min_mark_contrast %r outside (0, 21]"
                             % (min_mark_contrast,))
    if not 0.0 < float(jnd) < 100.0:
        raise PaletteQAError("jnd %r must be in (0, 100)" % (jnd,))
    if not float(jnd) < float(borderline) <= 100.0:
        raise PaletteQAError("borderline %r must exceed jnd" % (borderline,))
    if not 0.0 <= float(min_gray_delta) <= 100.0:
        raise PaletteQAError("min_gray_delta %r outside [0, 100]"
                             % (min_gray_delta,))
    deficiencies = tuple(deficiencies)
    if not deficiencies:
        raise PaletteQAError("deficiencies must be non-empty")
    for d in deficiencies:
        if d not in MACHADO2009 or d not in PREVALENCE:
            raise PaletteQAError("unknown deficiency %r" % (d,))
    severities = tuple(int(s) for s in severities)
    if not severities or any(not 0 <= s <= 100 for s in severities):
        raise PaletteQAError("severities must be ints in 0..100")

    series_rows = []
    findings = []
    repairs = []
    for sname, hex_norm, rgb in named:
        ratio = contrast_ratio(rgb, bg)
        mark_pass = ratio >= float(min_mark_contrast)
        series_rows.append({"name": sname, "hex": hex_norm,
                            "contrast": _r(ratio), "mark_pass": mark_pass,
                            "l_star": _r(srgb_to_lab(rgb)[0])})
        if not mark_pass:
            findings.append({"kind": "mark_contrast", "level": "blocking",
                             "subject": sname,
                             "detail": "%s is %.3f:1 vs %s, needs %.1f:1 "
                                       "(SC 1.4.11)"
                                       % (sname, ratio, to_hex(bg),
                                          min_mark_contrast)})
            rep = repair(hex_norm, to_hex(bg), min_mark_contrast)
            if rep is None:
                findings.append({"kind": "no_proven_repair", "level": "blocking",
                                 "subject": sname,
                                 "detail": "no re-measured lightness shift "
                                           "reaches the floor"})
            else:
                rep = dict(rep, subject=sname, hex=hex_norm)
                repairs.append(rep)

    pair_rows = _pair_rows(named, deficiencies, severities, jnd, borderline)
    for prow in pair_rows:
        subject = "%s/%s" % (prow["a"], prow["b"])
        if prow["first_fail"] is not None:
            ff = prow["first_fail"]
            findings.append({"kind": "cvd_collapse", "level": "blocking",
                             "subject": subject,
                             "detail": "dE %0.2f under %s severity %d "
                                       "(below JND %.1f)"
                                       % (ff["delta_e"], ff["deficiency"],
                                          ff["severity"], jnd)})
        elif prow["borderline"]:
            findings.append({"kind": "cvd_borderline", "level": "warning",
                             "subject": subject,
                             "detail": "worst dE %0.2f < %.1f at %s severity "
                                       "%d" % (prow["d_e_worst"], borderline,
                                               prow["worst_at"]["deficiency"],
                                               prow["worst_at"]["severity"])})
        if prow["gray_delta"] < float(min_gray_delta):
            findings.append({"kind": "grayscale_dependence", "level": "warning",
                             "subject": subject,
                             "detail": "dL* %0.1f < %.1f — pair leans on hue "
                                       "alone (print fallback risk)"
                                       % (prow["gray_delta"], min_gray_delta)})

    blocking = sum(1 for f in findings if f["level"] == "blocking")
    warnings = sum(1 for f in findings if f["level"] == "warning")
    verdict = ("block" if blocking else
               "ship_with_caveats" if warnings else "ship")
    return {
        "schema": SCHEMA,
        "name": name,
        "background": to_hex(bg),
        "verdict": verdict,
        "thresholds": {"min_mark_contrast": _r(min_mark_contrast),
                       "jnd": _r(jnd), "borderline": _r(borderline),
                       "min_gray_delta": _r(min_gray_delta),
                       "deficiencies": list(deficiencies),
                       "severities": list(severities)},
        "series": series_rows,
        "pairs": pair_rows,
        "findings": findings,
        "repairs": repairs,
        "summary": {"series": len(series_rows), "pairs": len(pair_rows),
                    "blocking": blocking, "warnings": warnings},
    }


def summarise(qa):
    return ("%s [%s] %d series, %d pairs, %d blocking, %d warning%s"
            % (qa["name"], qa["verdict"], qa["summary"]["series"],
               qa["summary"]["pairs"], qa["summary"]["blocking"],
               qa["summary"]["warnings"],
               "" if qa["summary"]["warnings"] == 1 else "s"))


def _esc(value):
    """HTML-escape and pipe-escape: names go in headers AND table cells."""
    return html.escape(str(value)).replace("|", "\\|")

def render_markdown(qa):
    """Escape EVERY name/hex — verdicts end up in owner-facing reports."""
    out = ["### %s — `%s` (%s)" % (_esc(qa["name"]), qa["verdict"],
                                   _esc(qa["background"])), ""]
    out.append("| series | hex | contrast | mark |")
    out.append("|---|---|---|---|")
    for s in qa["series"]:
        out.append("| %s | `%s` | %.3f:1 | %s |"
                   % (_esc(s["name"]), s["hex"],
                      s["contrast"], "pass" if s["mark_pass"] else "FAIL"))
    out.append("")
    out.append("| pair | dE normal | worst dE | first collapse | gray dL* |")
    out.append("|---|---|---|---|---|")
    for p in qa["pairs"]:
        ff = ("%s@%d" % (p["first_fail"]["deficiency"],
                         p["first_fail"]["severity"])
              if p["first_fail"] else "—")
        out.append("| %s/%s | %.1f | %.1f | %s | %.1f |"
                   % (_esc(p["a"]), _esc(p["b"]),
                      p["d_e_normal"],
                      p["d_e_worst"] if p["d_e_worst"] is not None else -1,
                      ff, p["gray_delta"]))
    if qa["findings"]:
        out.append("")
        out.append("**Findings**")
        for f in qa["findings"]:
            out.append("- %s [%s] `%s`: %s"
                       % (f["level"], f["kind"], _esc(f["subject"]),
                          _esc(f["detail"])))
    if qa["repairs"]:
        out.append("")
        out.append("**Proven repairs** (each re-measured before printing)")
        for r in qa["repairs"]:
            out.append("- %s `%s` -> `%s` (%.3f:1)"
                       % (html.escape(r["subject"]), r["hex"], r["suggested"],
                          r["ratio_after"]))
    return "\n".join(out) + "\n"
