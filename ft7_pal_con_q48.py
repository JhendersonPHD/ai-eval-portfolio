"""Adjacent SVG series palette contrast (pure Python, stdlib).

Checks *adjacent* series colors only -- the pairs a reader must tell
apart side by side -- using perceptual CIE76 Delta E*ab in CIELAB
(D65). Distinct from ``mm2_chart_palette_ok`` (Oklab, all pairs +
hue gaps) and ``palette_contrast_qa`` (Lab + CVD simulation vs
background): this is a narrow adjacent-pair gate with a single
``min_delta_e`` threshold (default 10 JND).

Public API:
    parse_color(value) -> (r, g, b) ints 0..255
    srgb_to_lab(rgb) -> (L, a, b)
    delta_e_ab(lab1, lab2) -> float
    pair_delta_e(color_a, color_b) -> float
    check_palette(colors, *, min_delta_e=10.0) -> dict
    is_palette_ok(colors, **kwargs) -> bool
    render_markdown(report) -> str
"""
import math
import re

SCHEMA = "l3-portfolio/ft7-pal-con-q48/v1"
DEFAULT_MIN_DELTA_E = 10.0
_HEX_RE = re.compile(r"^#([0-9a-f]{3}|[0-9a-f]{6}|[0-9a-f]{8})$", re.IGNORECASE)
_RGB_RE = re.compile(
    r"^rgba?\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})"
    r"(?:\s*,\s*(?:\d*\.?\d+)\s*)?\)$", re.IGNORECASE)


class PalConError(ValueError):
    """Raised for bad colors, palettes, or thresholds."""


def parse_color(value):
    """Parse ``#rgb`` / ``#rrggbb`` / ``#rrggbbaa`` / ``rgb()`` / ``rgba()``."""
    if not isinstance(value, str):
        raise PalConError(f"color must be a string, got {value!r}")
    text = value.strip()
    match = _HEX_RE.match(text)
    if match:
        digits = match.group(1)
        if len(digits) == 3:
            digits = "".join(ch * 2 for ch in digits)
        return tuple(int(digits[i:i + 2], 16) for i in (0, 2, 4))
    match = _RGB_RE.match(text)
    if match:
        rgb = tuple(int(g) for g in match.groups())
        if any(c > 255 for c in rgb):
            raise PalConError(f"rgb channels must be 0..255, got {value!r}")
        return rgb
    raise PalConError(f"unrecognized color: {value!r}")


def _linearize(channel):
    c = channel / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def srgb_to_lab(rgb):
    """sRGB (r, g, b) 0..255 -> CIELAB (L, a, b), D65 illuminant."""
    if not isinstance(rgb, (tuple, list)) or len(rgb) != 3 \
            or any(isinstance(c, bool) or not isinstance(c, int)
                   or not 0 <= c <= 255 for c in rgb):
        raise PalConError(f"rgb must be three ints 0..255, got {rgb!r}")
    r, g, b = (_linearize(c) for c in rgb)
    x = r * 0.4124 + g * 0.3576 + b * 0.1805
    y = r * 0.2126 + g * 0.7152 + b * 0.0722
    z = r * 0.0193 + g * 0.1192 + b * 0.9505
    x, y, z = x / 0.95047, y / 1.0, z / 1.08883

    def f(t):
        return t ** (1 / 3) if t > 0.008856 else 7.787 * t + 16 / 116

    fx, fy, fz = f(x), f(y), f(z)
    return (116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz))


def delta_e_ab(lab1, lab2):
    """CIE76 Euclidean distance between two Lab tuples."""
    return math.sqrt(sum((a - b) ** 2 for a, b in zip(lab1, lab2)))


def pair_delta_e(color_a, color_b):
    """Perceptual Delta E*ab between two color strings."""
    return delta_e_ab(srgb_to_lab(parse_color(color_a)),
                      srgb_to_lab(parse_color(color_b)))


def check_palette(colors, *, min_delta_e=DEFAULT_MIN_DELTA_E):
    """Check adjacent pairs in ``colors`` against ``min_delta_e``.

    Returns ``{schema, pairs, ok, min_delta_e}``; each pair record is
    ``{index, a, b, delta_e, ok}``. A palette of 0-1 colors has no
    pairs and passes vacuously.
    """
    if isinstance(min_delta_e, bool) or not isinstance(min_delta_e, (int, float)) \
            or not math.isfinite(min_delta_e) or min_delta_e < 0:
        raise PalConError(f"min_delta_e must be a finite number >= 0, got {min_delta_e!r}")
    if isinstance(colors, (str, bytes)) or not isinstance(colors, (list, tuple)):
        raise PalConError(f"colors must be a list or tuple, got {colors!r}")
    pairs = []
    for i, (a, b) in enumerate(zip(colors, colors[1:])):
        delta = pair_delta_e(a, b)
        pairs.append({"index": i, "a": a, "b": b,
                      "delta_e": round(delta, 4), "ok": delta >= min_delta_e})
    return {"schema": SCHEMA, "pairs": pairs,
            "ok": all(p["ok"] for p in pairs),
            "min_delta_e": float(min_delta_e)}


def is_palette_ok(colors, **kwargs):
    """True iff every adjacent pair meets ``min_delta_e``."""
    return check_palette(colors, **kwargs)["ok"]


def render_markdown(report):
    """Render a check_palette report as a Markdown table."""
    lines = ["## Adjacent palette contrast", "",
             f"- min_delta_e: {report['min_delta_e']} | ok: {report['ok']}", "",
             "| pair | a | b | delta_e | ok |", "|---|---|---|---|---|"]
    for pair in report["pairs"]:
        lines.append(f"| {pair['index']} | `{pair['a']}` | `{pair['b']}` | "
                     f"{pair['delta_e']} | {pair['ok']} |")
    return "\n".join(lines) + "\n"
