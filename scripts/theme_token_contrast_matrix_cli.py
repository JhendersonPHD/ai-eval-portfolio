#!/usr/bin/env python3
"""theme_token_contrast_matrix_cli.py — Wave 323 (mm2): THEME-MATRIX contrast.

Pure stdlib, fully offline. Reads a JSON map of CSS custom-property token sets
keyed BY THEME (`light` / `dark` / `data-theme=x` …), builds the FULL
foreground x background Cartesian contrast matrix inside every theme, then
grades each pair ACROSS themes — the question a single-theme auditor cannot
answer: is this pair safe in EVERY theme, or only in the one someone eyeballed?

WHY THIS IS NOT ANOTHER COPY (read before extending)
----------------------------------------------------
  scripts/wcag_palette_contrast_cli.py   (W312) takes an arbitrary token tree,
      derives on-X + same-object sibling pairs and grades each pair ONCE. It has
      no theme dimension (grep `data-theme`: 0 hits) and no modern colour syntax
      (grep `oklch`: 0, `hwb(`: 0, `color-mix`: 0 hits), so a `{"light":…,
      "dark":…}` file reads as one merged bag and a token that breaks only in
      dark mode is invisible.
  scripts/check_color_token_contrast.py  (W108) resolves `var()` across linked
      .css files — CSS text, not a JSON token map.
  scripts/ui_contrast_fontsize_audit.py  (W306) refuses flat `--var` maps and
      pairs on-X against itself.
  scripts/portfolio_dark_contrast_tokens_cli.py (W226) dark-mode CSS tokens.
  scripts/css_color_token_audit_cli.py   (W119) decides in/out-of-token for
      literals and never computes a ratio.
Unowned axis: theme-keyed JSON maps + `oklch()`/`oklab()`/`lab()`/`lch()`/
`hwb()` + a full fg x bg matrix per theme + cross-theme verdict flips.

THE MATH (live-verified 2026-12-28 against primary sources, not recall)
-----------------------------------------------------------------------
  Relative luminance follows the WCAG 2.x definition with the NORMATIVE sRGB
  breakpoint 0.04045 (w3.org/WAI/WCAG22/Understanding/relative-luminance.html,
  May-2021 errata) and the literal WCAG coefficients 0.2126 / 0.7152 / 0.0722;
  ratio = (Lhi + 0.05) / (Llo + 0.05). 0.03928 is the legacy boundary and only
  diverges for channels in (0.03928, 0.04045], which no 8-bit channel reaches.
  Modern spaces convert to LINEAR sRGB first:
    oklab / oklch — Ottosson, matrices as updated 2021-01-25, D65:
        l_ = L + 0.3963377774a + 0.2158037573b   (m_, s_ likewise), cubed,
        then [[ 4.0767416621 -3.3077115913  0.2309699292],
              [-1.2684380046  2.6097574011 -0.3413193965],
              [-0.0041960863 -0.7034186147  1.7076147010]]
              (bottosson.github.io/posts/oklab/)
    lab / lch — CIE Lab about D50, eps = 216/24389, kap = 24389/27,
        D50 = [0.3457/0.3585, 1, (1-0.3457-0.3585)/0.3585], Bradford-adapted to
        D65, then XYZ->linear sRGB with the CSS Color 4 rationals
        [[ 12831/3959,      -329/214,       -1974/3959],
         [ -851781/878810,  1648619/878810,  36519/878810],
         [ 705/12673,      -2585/12673,      705/667]]
         (w3.org/TR/css-color-4 §19 sample code)
  A modern-space colour outside the sRGB cube has no 8-bit sRGB equivalent and
  WCAG is defined on sRGB: it is clipped, the token is marked `clipped`, and A4
  reports it — never silently. `color-mix()`, `light-dark()`, `color()` in an
  arbitrary profile and any other function are NOT approximated: the token is
  unjudgeable (A3).

INPUT SHAPES (auto-detected, mixable across files under --root)
--------------------------------------------------------------
  T1 theme-keyed  {"light": {"--ink": "#111", "--paper": "#fff"},
                   "dark":   {"--ink": "#eaeaea", "--paper": "#111"}}
  T2 wrapper      {"name": "brand", "themes": {"light": {…}, "dark": {…}}}
  T3 flat map     {"--ink": "#111"}      -> single theme `--default-theme`
  Leaves are strings or DTCG objects carrying `$value`; other `$`-keys are
  skipped. A later file overriding the same theme/token is disclosed in notes.

PAIRING
-------
  Per theme, every FOREGROUND-role token crosses with every BACKGROUND-role
  token (a token never pairs with itself). Role = a name component in the
  vocabulary below; --fg-re / --bg-re replace the classifier entirely. The
  census line reports how many tokens landed in each role.
    FG  fg foreground text ink on label copy body heading link title caption
        placeholder muted subtle emphasis accent
    BG  bg background surface canvas panel fill card base shell backdrop
        container paper well hover tint

LAWS
----
  E1 matrix_fail_large   ERROR  min ratio over themes < --aa-large (3.0): the
                                pair fails large text / UI components (SC 1.4.3,
                                SC 1.4.11) in at least one theme.
  E2 matrix_fail_normal  ERROR  3.0 <= min ratio < --aa (4.5): normal body text
                                (SC 1.4.3) fails in at least one theme while
                                large text survives.
  A1 below_aaa           ADVISORY every theme clears AA but min < --aaa (7.0):
                                SC 1.4.6 unmet. AAA never gates an AA pass.
  A2 theme_flip          ADVISORY the pair's verdict BAND differs between
                                themes — the matrix axis; needs >= 2 themes.
  A3 unjudgeable         ERROR when a role token is outright unparseable,
                                ADVISORY when it uses an unsupported function or
                                sits on a translucent background. Never a pass.
  A4 gamut_clipped       ADVISORY a modern-space token was clipped into sRGB
                                before luminance; its ratios bound the intent.

OUTPUT / EXIT
-------------
  Markdown report on stdout (schema `l3-portfolio/theme-token-contrast-matrix/
  v1`); --json-out PATH writes the machine payload.
  rc: 0 clean | 1 findings (advisories only under --strict-advisories)
  | 2 invocation/input error, unreadable JSON, or zero role pairs | 3 protected
  tree refused (offending path never echoed).
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

TOOL = "theme_token_contrast_matrix_cli.py"
SCHEMA = "l3-portfolio/theme-token-contrast-matrix/v1"
VERSION = "1.0.0"
PROTECTED = (Path("/home/jonathon/ZWork"), Path("/home/jonathon/Probate"))
SKIP_DIRS = {"node_modules", ".git", "__pycache__", "dist", "build", ".venv"}

RGBA = Tuple[float, float, float, float]          # 0-1 channels + alpha
LINEAR_CUT = 0.04045                              # normative since May-2021
LUM_COEF = (0.2126, 0.7152, 0.0722)               # WCAG literal coefficients
BANDS = ("fail_aa", "fail_normal", "pass_aa", "pass_aaa")
OKLAB_TO_LIN = ((4.0767416621, -3.3077115913, 0.2309699292),
                (-1.2684380046, 2.6097574011, -0.3413193965),
                (-0.0041960863, -0.7034186147, 1.7076147010))
BRADFORD_D50_D65 = ((0.955473421488075, -0.02309845494876471, 0.06325924320057072),
                    (-0.0283697093338637, 1.0099953980813041, 0.021041441191917323),
                    (0.012314014864481998, -0.020507649298898964, 1.330365926242124))
XYZ_TO_LIN_SRGB = ((12831 / 3959, -329 / 214, -1974 / 3959),
                   (-851781 / 878810, 1648619 / 878810, 36519 / 878810),
                   (705 / 12673, -2585 / 12673, 705 / 667))
D50_WP = (0.3457 / 0.3585, 1.0, (1.0 - 0.3457 - 0.3585) / 0.3585)
LAB_EPS = 216 / 24389
LAB_KAP = 24389 / 27
CLIP_TOL = 1e-4                                   # out-of-gamut tolerance

NAMED = {
    "black": "#000", "white": "#fff", "red": "#f00", "lime": "#0f0",
    "green": "#008000", "blue": "#00f", "yellow": "#ff0", "cyan": "#0ff",
    "aqua": "#0ff", "magenta": "#f0f", "fuchsia": "#f0f", "silver": "#c0c0c0",
    "gray": "#808080", "grey": "#808080", "maroon": "#800000",
    "olive": "#808000", "navy": "#000080", "teal": "#008080",
    "purple": "#800080", "orange": "#ffa500", "rebeccapurple": "#663399",
}

FG_WORDS = {"fg", "foreground", "text", "ink", "on", "label", "copy", "body",
            "heading", "link", "title", "caption", "placeholder", "muted",
            "subtle", "emphasis", "accent"}
BG_WORDS = {"bg", "background", "surface", "canvas", "panel", "fill", "card",
            "base", "shell", "backdrop", "container", "paper", "well", "hover",
            "tint"}

ROLE_SPLIT = re.compile(r"[-_/.\\\s]+|(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])")
IPV4 = re.compile(r"\b(?:10|127|172\.(?:1[6-9]|2\d|3[01])|192\.168|169\.254)"
                  r"(?:\.\d{1,3}){2}\.\d{1,3}\b")
HEX = re.compile(r"^#(?:[0-9a-fA-F]{3,4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")
FUNC = re.compile(r"^([a-zA-Z-]+)\((.*)\)$", re.S)
ANGLE = re.compile(r"^(-?(?:\d+\.?\d*|\.\d+)(?:[eE]-?\d+)?)(deg|grad|rad|turn)?$", re.S)
GUESS_FN = ("color-mix", "light-dark", "contrast-color", "device-cmyk", "color")


class ColorError(ValueError):
    """The value is not a colour this tool can trust."""


class Unjudgeable(ColorError):
    """A plausible CSS colour deliberately outside supported scope."""


# ---------------------------------------------------------------- colour parse

def _scalar(tok: str, lo: float, hi: float) -> float:
    t = tok.strip()
    if not t:
        raise ColorError("empty numeric component")
    try:
        v = float(t)
    except ValueError:
        raise ColorError(f"non-numeric component {tok!r}") from None
    if math.isnan(v) or math.isinf(v):
        raise ColorError("non-finite component")
    if v < lo or v > hi:
        raise ColorError(f"component {tok!r} outside [{lo:g}, {hi:g}]")
    return v


def _frac(tok: str) -> float:
    """0-1 channel: percentage, 0-255 number, or 0-1 float."""
    t = tok.strip()
    if t.endswith("%"):
        return _scalar(t[:-1], 0.0, 100.0) / 100.0
    v = _scalar(t, 0.0, 255.0)
    return v / 255.0 if v > 1.0 else v


def _unit(tok: str, hi: float) -> float:
    """Percentage of hi, or a bare number already in hi units."""
    t = tok.strip()
    if t.endswith("%"):
        return _scalar(t[:-1], -1e6, 1e6) / 100.0 * hi
    return _scalar(t, -hi, hi)


def _alpha(tok: str) -> float:
    t = tok.strip()
    if t.endswith("%"):
        return _scalar(t[:-1], 0.0, 100.0) / 100.0
    return _scalar(t, 0.0, 1.0)


def _angle(tok: str) -> float:
    m = ANGLE.match(tok.strip())
    if not m:
        raise ColorError(f"not an angle: {tok!r}")
    v = _scalar(m.group(1), -1e6, 1e6)
    unit = m.group(2) or "deg"
    if unit == "turn":
        v *= 360.0
    elif unit == "grad":
        v *= 0.9
    elif unit == "rad":
        v *= 180.0 / math.pi
    return v % 360.0

def _components(body: str) -> Tuple[List[str], Optional[str]]:
    """Split a function body on top-level spaces/commas; return slash alpha."""
    parts: List[str] = []
    cur: List[str] = []
    depth = 0
    for ch in body:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if depth == 0 and ch in ", \t\r\n":
            if cur:
                parts.append("".join(cur))
                cur = []
            continue
        cur.append(ch)
    if cur:
        parts.append("".join(cur))
    alpha: Optional[str] = None
    if "/" in parts:
        i = parts.index("/")
        alpha = " ".join(parts[i + 1:]).strip()
        parts = parts[:i]
    else:
        for i, p in enumerate(parts):
            if "/" in p:
                head, _, tail = p.partition("/")
                rest = [tail] + parts[i + 1:]
                parts = parts[:i] + ([head] if head else [])
                alpha = " ".join(x for x in rest if x).strip()
                break
        else:
            if len(parts) == 4:
                alpha = parts.pop()
    return parts, alpha


def _matvec(m: Sequence[Sequence[float]], v: Sequence[float]) -> Tuple[float, float, float]:
    return (m[0][0] * v[0] + m[0][1] * v[1] + m[0][2] * v[2],
            m[1][0] * v[0] + m[1][1] * v[1] + m[1][2] * v[2],
            m[2][0] * v[0] + m[2][1] * v[1] + m[2][2] * v[2])


def hsl_rgb(h: float, s: float, l: float) -> Tuple[float, float, float]:
    if s == 0.0:
        return (l, l, l)

    def arc(p: float, q: float, t: float) -> float:
        if t < 0:
            t += 1
        if t > 1:
            t -= 1
        if t < 1 / 6:
            return p + (q - p) * 6 * t
        if t < 1 / 2:
            return q
        if t < 2 / 3:
            return p + (q - p) * (2 / 3 - t) * 6
        return p

    q = l * (1 + s) if l < 0.5 else l + s - l * s
    p = 2 * l - q
    return (arc(p, q, h / 360 + 1 / 3), arc(p, q, h / 360), arc(p, q, h / 360 - 1 / 3))


def oklab_lin(L: float, a: float, b: float) -> Tuple[float, float, float]:
    l_ = L + 0.3963377774 * a + 0.2158037573 * b
    m_ = L - 0.1055613458 * a - 0.0638541728 * b
    s_ = L - 0.0894841775 * a - 1.2914855480 * b
    return _matvec(OKLAB_TO_LIN, (l_ ** 3, m_ ** 3, s_ ** 3))


def cielab_lin(L: float, a: float, b: float) -> Tuple[float, float, float]:
    fy = (L + 16.0) / 116.0
    fx = fy + a / 500.0
    fz = fy - b / 200.0

    def back(f: float) -> float:
        f3 = f ** 3
        return f3 if f3 > LAB_EPS else (116.0 * f - 16.0) / LAB_KAP

    xyz_d50 = (back(fx) * D50_WP[0], back(fy) * D50_WP[1], back(fz) * D50_WP[2])
    return _matvec(XYZ_TO_LIN_SRGB, _matvec(BRADFORD_D50_D65, xyz_d50))


def clamp01(v: Sequence[float]) -> Tuple[float, float, float]:
    return (min(max(v[0], 0.0), 1.0), min(max(v[1], 0.0), 1.0), min(max(v[2], 0.0), 1.0))


def out_of_gamut(lin: Sequence[float]) -> bool:
    return any(c < -CLIP_TOL or c > 1.0 + CLIP_TOL for c in lin)


def encode(lin: Sequence[float]) -> Tuple[float, float, float]:
    """sRGB electro-optical transfer, clamped into 0-1."""
    out = []
    for c in lin:
        c = min(max(c, 0.0), 1.0)
        out.append(c / 12.92 if c <= LINEAR_CUT else ((c + 0.055) / 1.055) ** 2.4)
    return (out[0], out[1], out[2])

def to_srgb(lin: Sequence[float]) -> Tuple[float, float, float]:
    """Linear-light -> gamma-encoded sRGB (1/2.4 direction), clamped 0-1."""
    out = []
    for c in lin:
        c = min(max(c, 0.0), 1.0)
        out.append(c / 12.92 if c <= LINEAR_CUT else 1.055 * c ** (1 / 2.4) - 0.055)
    return (out[0], out[1], out[2])

def parse_color(raw: Any) -> Tuple[RGBA, bool]:
    """Return ((r,g,b,a), clipped). clipped marks a gamut-clipped modern colour."""
    if not isinstance(raw, str):
        raise ColorError(f"token value is {type(raw).__name__}, not a string")
    s = raw.strip()
    if not s:
        raise ColorError("empty token value")
    low = s.lower()
    if low == "transparent":
        return ((0.0, 0.0, 0.0, 0.0), False)
    if low == "currentcolor":
        raise Unjudgeable("currentcolor resolves against inherited text colour")
    if low in NAMED:
        return parse_color(NAMED[low])
    if HEX.match(s):
        d = s[1:]
        if len(d) in (3, 4):
            d = "".join(ch * 2 for ch in d)
        chans = [int(d[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
        alpha = int(d[6:8], 16) / 255.0 if len(d) == 8 else 1.0
        return ((chans[0], chans[1], chans[2], alpha), False)
    m = FUNC.match(s)
    if not m:
        raise ColorError(f"unrecognised colour syntax {s!r}")
    fn, body = m.group(1).lower(), m.group(2).strip()
    if fn in GUESS_FN:
        raise Unjudgeable(f"{fn}() depends on a mix/profile this tool refuses to guess")
    parts, alpha_tok = _components(body)
    alpha = _alpha(alpha_tok) if alpha_tok else 1.0
    if fn in ("rgb", "rgba"):
        if len(parts) != 3:
            raise ColorError(f"{fn}() needs 3 components, got {len(parts)}")
        r, g, b = (_frac(p) for p in parts)
        return ((r, g, b, alpha), False)
    if fn in ("hsl", "hsla"):
        if len(parts) != 3:
            raise ColorError(f"{fn}() needs 3 components, got {len(parts)}")
        rgb = hsl_rgb(_angle(parts[0]), _frac(parts[1]), _frac(parts[2]))
        return ((rgb[0], rgb[1], rgb[2], alpha), False)
    if fn == "hwb":
        if len(parts) != 3:
            raise ColorError("hwb() needs 3 components")
        w, bl = _frac(parts[1]), _frac(parts[2])
        if w + bl >= 1.0:
            g = w / (w + bl)
            return ((g, g, g, alpha), False)
        r, gr, b = hsl_rgb(_angle(parts[0]), 1.0, 0.5)
        rgb = tuple(c * (1.0 - w - bl) + w for c in (r, gr, b))
        return ((rgb[0], rgb[1], rgb[2], alpha), False)
    if fn in ("oklab", "oklch", "lab", "lch"):
        if len(parts) != 3:
            raise ColorError(f"{fn}() needs 3 components, got {len(parts)}")
        if fn == "oklab":
            lin = oklab_lin(_frac(parts[0]), _unit(parts[1], 0.4), _unit(parts[2], 0.4))
        elif fn == "oklch":
            C = _unit(parts[1], 0.4)
            h = math.radians(_angle(parts[2]))
            lin = oklab_lin(_frac(parts[0]), C * math.cos(h), C * math.sin(h))
        elif fn == "lab":
            lin = cielab_lin(_unit(parts[0], 100.0), _unit(parts[1], 125.0),
                             _unit(parts[2], 125.0))
        else:
            C = _unit(parts[1], 150.0)
            h = math.radians(_angle(parts[2]))
            lin = cielab_lin(_unit(parts[0], 100.0), C * math.cos(h), C * math.sin(h))
        return ((to_srgb(lin)[0], to_srgb(lin)[1], to_srgb(lin)[2], alpha),
                out_of_gamut(lin))
    raise Unjudgeable(f"{fn}() is outside supported scope")


def rel_lum(col: RGBA) -> float:
    lin = encode(col[:3])
    return sum(k * c for k, c in zip(LUM_COEF, lin))


def contrast(a: RGBA, b: RGBA) -> float:
    la, lb = rel_lum(a), rel_lum(b)
    hi, lo = (la, lb) if la >= lb else (lb, la)
    return (hi + 0.05) / (lo + 0.05)

def composite(fg: RGBA, bg: RGBA) -> RGBA:
    a = fg[3]
    return tuple(fg[i] * a + bg[i] * (1.0 - a) for i in range(3)) + (1.0,)  # type: ignore


def band(ratio: float, aa: float, aa_large: float, aaa: float) -> str:
    if ratio < aa_large:
        return "fail_aa"
    if ratio < aa:
        return "fail_normal"
    if ratio < aaa:
        return "pass_aa"
    return "pass_aaa"

# ------------------------------------------------------------------ token walk

def classify(name: str, fg_re: Optional[re.Pattern], bg_re: Optional[re.Pattern]) -> Tuple[bool, bool]:
    words = {w.lower() for w in ROLE_SPLIT.split(name) if w}
    if fg_re:
        is_fg = bool(fg_re.search(name))
    else:
        is_fg = bool(words & FG_WORDS) or bool(re.match(r"^\s*-?\s*on[-_]", name.lower()))
    is_bg = bool(bg_re.search(name)) if bg_re else bool(words & BG_WORDS)
    return (is_fg, is_bg)


def flatten(obj: Any, prefix: str = "") -> Dict[str, Any]:
    """dot-path -> leaf value, unwrapping DTCG `$value`."""
    if not isinstance(obj, dict):
        return {prefix: obj} if prefix else {}
    out: Dict[str, Any] = {}
    if "$value" in obj:
        out[prefix or "$value"] = obj["$value"]
        return out
    for k, v in obj.items():
        if str(k).startswith("$"):
            continue
        path = f"{prefix}.{k}" if prefix else str(k)
        out.update(flatten(v, path))
    return out


def leaf_name(path: str) -> str:
    return path.rsplit(".", 1)[-1] if "." in path else path


def load_themes(path: Path, default_theme: str) -> Dict[str, Dict[str, Any]]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise SystemExit(f"{TOOL}: cannot read {path.name}: {exc.strerror}") from None
    except json.JSONDecodeError as exc:
        raise SystemExit(f"{TOOL}: {path.name} is not valid JSON (line {exc.lineno})") from None
    if not isinstance(data, dict) or not data:
        raise SystemExit(f"{TOOL}: {path.name} must be a non-empty JSON object")
    if isinstance(data.get("themes"), dict) and data["themes"]:
        themes = {str(k): flatten(v, "") for k, v in data["themes"].items()}
    elif all(isinstance(v, dict) for v in data.values()) and any(
            flatten(v, "") for v in data.values() if isinstance(v, dict)):
        themes = {str(k): flatten(v, "") for k, v in data.items()}
    else:
        flat = flatten(data, "")
        if not flat:
            raise SystemExit(f"{TOOL}: {path.name} has no colour leaves under {default_theme!r}")
        themes = {default_theme: flat}
    if not themes or not any(themes.values()):
        raise SystemExit(f"{TOOL}: {path.name} declares themes but no colour leaves")
    return themes


class Pair:
    __slots__ = ("fg", "bg", "ratios", "bands", "min_ratio", "worst_theme")

    def __init__(self, fg: str, bg: str) -> None:
        self.fg, self.bg = fg, bg
        self.ratios: Dict[str, float] = {}
        self.bands: Dict[str, str] = {}
        self.min_ratio = float("inf")
        self.worst_theme = ""

    @property
    def distinct_bands(self) -> List[str]:
        return [b for b in BANDS if any(v == b for v in self.bands.values())]


def analyse(themes: Dict[str, Dict[str, Any]], fg_re: Optional[re.Pattern],
            bg_re: Optional[re.Pattern], aa: float, aa_large: float,
            aaa: float) -> Tuple[List[Pair], List[Dict[str, str]], Dict[str, int]]:
    pairs: Dict[Tuple[str, str], Pair] = {}
    unjudgeable: List[Dict[str, str]] = []
    census = {"tokens": 0, "fg": 0, "bg": 0, "both": 0, "neutral": 0}
    for theme, tokens in themes.items():
        fgs: List[Tuple[str, RGBA]] = []
        bgs: List[Tuple[str, RGBA]] = []
        for path, value in sorted(tokens.items()):
            census["tokens"] += 1
            is_fg, is_bg = classify(leaf_name(path), fg_re, bg_re)
            if is_fg and is_bg:
                census["both"] += 1
            elif is_fg:
                census["fg"] += 1
            elif is_bg:
                census["bg"] += 1
            else:
                census["neutral"] += 1
            try:
                col, clipped = parse_color(value)
            except Unjudgeable as exc:
                if is_fg or is_bg:
                    unjudgeable.append({"theme": theme, "token": path, "kind": "unsupported",
                                        "detail": str(exc)})
                continue
            except ColorError as exc:
                if is_fg or is_bg:
                    unjudgeable.append({"theme": theme, "token": path, "kind": "unparseable",
                                        "detail": str(exc)})
                continue
            if clipped and (is_fg or is_bg):
                unjudgeable.append({"theme": theme, "token": path, "kind": "clipped",
                                    "detail": "modern-space colour clipped into sRGB gamut"})
            if col[3] < 1.0 and is_bg:
                unjudgeable.append({"theme": theme, "token": path, "kind": "translucent-bg",
                                    "detail": f"background alpha {col[3]:.3g}: "
                                              "what sits behind it is unknown"})
                continue
            if is_fg:
                fgs.append((path, col))
            if is_bg:
                bgs.append((path, col))
        for fg_name, fg_col in fgs:
            for bg_name, bg_col in bgs:
                if fg_name == bg_name:
                    continue
                pair = pairs.setdefault((fg_name, bg_name), Pair(fg_name, bg_name))
                eff = composite(fg_col, bg_col) if fg_col[3] < 1.0 else fg_col
                ratio = contrast(eff, bg_col)
                pair.ratios[theme] = ratio
                pair.bands[theme] = band(ratio, aa, aa_large, aaa)
    for pair in pairs.values():
        for theme, ratio in sorted(pair.ratios.items()):
            if ratio < pair.min_ratio:
                pair.min_ratio, pair.worst_theme = ratio, theme
    return list(pairs.values()), unjudgeable, census

def grade(pairs: Sequence[Pair], unjudgeable: Sequence[Dict[str, str]],
          aa: float, aa_large: float, aaa: float) -> List[Dict[str, Any]]:
    findings: List[Dict[str, Any]] = []
    for p in sorted(pairs, key=lambda q: (q.min_ratio, q.fg, q.bg)):
        worst = band(p.min_ratio, aa, aa_large, aaa)
        if worst == "fail_aa":
            findings.append({"law": "E1", "severity": "error", "pair": f"{p.fg} on {p.bg}",
                             "theme": p.worst_theme, "ratio": round(p.min_ratio, 3),
                             "detail": f"{p.min_ratio:.3f}:1 < {aa_large}:1 in {p.worst_theme}"})
        elif worst == "fail_normal":
            findings.append({"law": "E2", "severity": "error", "pair": f"{p.fg} on {p.bg}",
                             "theme": p.worst_theme, "ratio": round(p.min_ratio, 3),
                             "detail": f"normal text fails AA ({p.min_ratio:.3f}:1 < {aa}:1) "
                                       f"in {p.worst_theme}"})
        elif worst == "pass_aa":
            findings.append({"law": "A1", "severity": "advisory", "pair": f"{p.fg} on {p.bg}",
                             "theme": p.worst_theme, "ratio": round(p.min_ratio, 3),
                             "detail": f"AA met, AAA ({aaa}:1) not, worst in {p.worst_theme}"})
        if len(p.distinct_bands) > 1 and len(p.bands) > 1:
            spread = max(p.ratios.values()) - min(p.ratios.values())
            findings.append({"law": "A2", "severity": "advisory", "pair": f"{p.fg} on {p.bg}",
                             "theme": ",".join(sorted(p.ratios)), "ratio": round(p.min_ratio, 3),
                             "detail": "verdict band differs across themes: "
                                       + ", ".join(f"{t}={p.bands[t]}" for t in sorted(p.bands))
                                       + f" (spread {spread:.3f})"})
    for u in unjudgeable:
        findings.append({"law": "A3" if u["kind"] != "clipped" else "A4",
                         "severity": "error" if u["kind"] == "unparseable" else "advisory",
                         "pair": u["token"], "theme": u["theme"], "ratio": None,
                         "detail": f"{u['kind']}: {u['detail']} — never counted as a pass"})
    return findings


def md_escape(text: str) -> str:
    return text.replace("|", "\\|")


def render(payload: Dict[str, Any], top: int) -> str:
    out: List[str] = []
    cfg = payload["config"]
    themes = payload["themes"]
    out.append(f"# Theme token contrast matrix (`{TOOL}` {payload['version']})")
    out.append("")
    out.append(f"- Schema: `{payload['schema']}`")
    out.append(f"- Thresholds: AA normal {cfg['aa']}:1, AA large/UI {cfg['aa_large']}:1, "
               f"AAA {cfg['aaa']}:1 (SC 1.4.3 / 1.4.11 / 1.4.6)")
    out.append(f"- Luminance: sRGB linear cut {LINEAR_CUT}, coefficients "
               f"{'/'.join(str(c) for c in LUM_COEF)}")
    out.append(f"- Themes: {', '.join(themes)}")
    out.append(f"- Tokens {payload['census']['tokens']} | fg-only {payload['census']['fg']} | "
               f"bg-only {payload['census']['bg']} | dual-role {payload['census']['both']} | "
               f"neutral {payload['census']['neutral']}")
    out.append(f"- Pairs evaluated: {payload['pair_count']}; matrix cells "
               f"{payload['cell_count']}")
    out.append("")
    out.append("## Findings")
    out.append("")
    out.append("| law | severity | count |")
    out.append("|---|---|---|")
    for law, label in (("E1", "matrix_fail_large"), ("E2", "matrix_fail_normal"),
                       ("A1", "below_aaa"), ("A2", "theme_flip"),
                       ("A3", "unjudgeable"), ("A4", "gamut_clipped")):
        out.append(f"| {law} {label} | {'error' if law.startswith('E') else 'advisory'} "
                   f"| {payload['finding_counts'].get(law, 0)} |")
    out.append("")
    if payload["findings"]:
        out.append(f"### Worst {min(top, len(payload['findings']))} of "
                   f"{len(payload['findings'])} findings")
        out.append("")
        out.append("| law | sev | pair | theme | ratio | detail |")
        out.append("|---|---|---|---|---|---|")
        for f in payload["findings"][:top]:
            ratio = "-" if f["ratio"] is None else f"{f['ratio']:.3f}:1"
            out.append(f"| {f['law']} | {f['severity'][:4]} | {md_escape(f['pair'])} | "
                       f"{md_escape(str(f['theme']))} | {ratio} | {md_escape(f['detail'])} |")
        out.append("")
    matrix = payload["matrix"]
    if matrix:
        out.append(f"### Pair matrix (worst-first, {min(top, len(matrix))} rows)")
        out.append("")
        out.append("| pair | " + " | ".join(themes) + " | min | worst band |")
        out.append("|---" * (len(themes) + 4) + "|")
        for row in matrix[:top]:
            cells = ["-" if row["ratios"].get(t) is None else f"{row['ratios'][t]:.3f}:1"
                     for t in themes]
            out.append(f"| {md_escape(row['pair'])} | " + " | ".join(cells)
                       + f" | {row['min']:.3f}:1 | {row['worst_band']} |")
        out.append("")
    if payload.get("notes"):
        out.append("## Notes")
        out.append("")
        for n in payload["notes"]:
            out.append(f"- {n}")
    out.append("")
    return "\n".join(out)

# --------------------------------------------------------------------------- main

def _under(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root)
        return True
    except ValueError:
        return False


def collect_files(root: Path, patterns: Sequence[str]) -> List[Path]:
    if root.is_file():
        return [root]
    if not root.is_dir():
        raise SystemExit(f"{TOOL}: {root} is not a file or directory")
    found: List[Path] = []
    for path in sorted(root.rglob("*.json")):
        if any(part in SKIP_DIRS for part in path.parts) or not path.is_file():
            continue
        if patterns and not any(path.match(p) for p in patterns):
            continue
        found.append(path)
    return found


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog=TOOL, description="WCAG AA/AAA theme-matrix contrast for JSON token maps",
        epilog="rc 0 clean | 1 findings | 2 invocation/input error | 3 protected tree")
    ap.add_argument("--root", default=".", help="JSON token map file or tree to scan")
    ap.add_argument("--glob", action="append", default=[], metavar="PAT",
                    help="filename pattern filter (repeatable)")
    ap.add_argument("--theme", action="append", default=[], metavar="NAME",
                    help="only judge these themes (repeatable)")
    ap.add_argument("--default-theme", default="default",
                    help="name for a flat single-theme map (default: default)")
    ap.add_argument("--aa", type=float, default=4.5, help="normal-text AA ratio")
    ap.add_argument("--aa-large", dest="aa_large", type=float, default=3.0,
                    help="large-text / UI-component AA ratio")
    ap.add_argument("--aaa", type=float, default=7.0, help="AAA ratio")
    ap.add_argument("--fg-re", default=None, metavar="REGEX", help="foreground name override")
    ap.add_argument("--bg-re", default=None, metavar="REGEX", help="background name override")
    ap.add_argument("--top", type=int, default=25, help="rows shown (default 25)")
    ap.add_argument("--strict-advisories", action="store_true", dest="strict",
                    help="advisories also set the exit code")
    ap.add_argument("--quiet", action="store_true", help="summary line only")
    ap.add_argument("--json-out", type=Path, default=None, help="write machine payload")
    ap.add_argument("--version", action="version", version=f"{TOOL} {VERSION}")
    args = ap.parse_args(argv)

    root = Path(args.root)
    if args.top < 1:
        print(f"{TOOL}: --top must be >= 1", file=sys.stderr)
        return 2
    if args.aa <= 0 or args.aa_large <= 0 or args.aaa <= 0 or args.aa < args.aa_large \
            or args.aaa < args.aa:
        print(f"{TOOL}: thresholds must satisfy aa-large <= aa <= aaa", file=sys.stderr)
        return 2
    try:
        fg_re = re.compile(args.fg_re) if args.fg_re else None
        bg_re = re.compile(args.bg_re) if args.bg_re else None
    except re.error as exc:
        print(f"{TOOL}: bad regex: {exc}", file=sys.stderr)
        return 2
    if any(_under(root, p) for p in PROTECTED):
        print(f"{TOOL}: refusing a protected tree", file=sys.stderr)
        return 3
    files = collect_files(root, args.glob)
    if not files:
        print(f"{TOOL}: no JSON token maps under {root}", file=sys.stderr)
        return 2
    themes: Dict[str, Dict[str, Any]] = {}
    notes: List[str] = []
    for f in files:
        if any(_under(f, p) for p in PROTECTED):
            print(f"{TOOL}: refusing a path inside a protected tree", file=sys.stderr)
            return 3
        if IPV4.search(str(f)):
            print(f"{TOOL}: refusing a raw LAN address in an input path", file=sys.stderr)
            return 3
        try:
            raw = f.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        if IPV4.search(raw):
            notes.append(f"{f.name} skipped: raw LAN address in content")
            continue
        for tname, tmap in load_themes(f, args.default_theme).items():
            dest = themes.setdefault(tname, {})
            for k, v in tmap.items():
                if k in dest and dest[k] != v:
                    notes.append(f"{tname}/{k}: {f.name} overrides {dest[k]!r} with {v!r}")
                dest[k] = v
    if args.theme:
        wanted = set(args.theme)
        unknown = wanted - set(themes)
        if unknown:
            print(f"{TOOL}: unknown theme(s): {', '.join(sorted(unknown))}", file=sys.stderr)
            return 2
        themes = {k: v for k, v in themes.items() if k in wanted}
    if not themes or not any(themes.values()):
        print(f"{TOOL}: no colour tokens found under {root}", file=sys.stderr)
        return 2
    pairs, unjudgeable, census = analyse(themes, fg_re, bg_re, args.aa,
                                         args.aa_large, args.aaa)
    if not pairs:
        print(f"{TOOL}: {census['tokens']} tokens but no fg x bg pair — role names "
              f"matched nothing (try --fg-re/--bg-re)", file=sys.stderr)
        return 2
    findings = grade(pairs, unjudgeable, args.aa, args.aa_large, args.aaa)
    matrix = [{"pair": f"{p.fg} on {p.bg}", "ratios": {t: round(r, 4)
                for t, r in sorted(p.ratios.items())}, "min": round(p.min_ratio, 4),
               "worst_band": band(p.min_ratio, args.aa, args.aa_large, args.aaa),
               "worst_theme": p.worst_theme}
              for p in sorted(pairs, key=lambda q: (q.min_ratio, q.fg, q.bg))]
    counts: Dict[str, int] = {}
    for f in findings:
        counts[f["law"]] = counts.get(f["law"], 0) + 1
    payload: Dict[str, Any] = {
        "schema": SCHEMA, "version": VERSION, "tool": TOOL,
        "config": {"aa": args.aa, "aa_large": args.aa_large, "aaa": args.aaa,
                   "strict_advisories": args.strict},
        "themes": sorted(themes), "census": census,
        "pair_count": len(pairs),
        "cell_count": sum(len(p.ratios) for p in pairs),
        "finding_counts": counts, "findings": findings, "matrix": matrix,
        "notes": notes,
    }
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
                                 encoding="utf-8")
    if args.quiet:
        print(f"{TOOL}: {len(pairs)} pairs, {len(findings)} findings "
              f"({counts.get('E1', 0)} E1, {counts.get('E2', 0)} E2, "
              f"{counts.get('A1', 0)} A1, {counts.get('A2', 0)} A2)")
    else:
        print(render(payload, args.top))
    if any(f["severity"] == "error" for f in findings):
        return 1
    if args.strict and findings:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
