#!/usr/bin/env python3
"""css_contrast_rule_site_sc_cli.py — W342 (mm2): rule-site contrast, graded
against the SUCCESS CRITERION the painted property actually belongs to.

Schema: l3-portfolio/css-contrast-rule-site-sc/v1. Pure stdlib, offline,
read-only except --json-out/--md-out.

WHY THIS IS NOT ANOTHER COPY (census measured 2026-12-28 before writing)
------------------------------------------------------------------------
  wcag_palette_contrast_cli.py        (W312) token-JSON trees; no theme, no CSS.
  theme_token_contrast_matrix_cli.py  (W323) JSON theme maps, token x token;
      never touches a RULE that paints.
  design_token_contrast_pairs_cli.py  (W471) needs a --pairs MANIFEST.
  check_css_contrast.py               (W74)  landing.css only, hand-declared.
  check_style_dark_contrast.py        (W162) ONE stylesheet, rule-site pairs,
      no var() resolution, no theme dimension, one threshold for everything.
Every incumbent treats every pair as body text. WCAG 2.2 does not: text on
surface is SC 1.4.3 (4.5:1, or 3:1 large — 24px, or 18.66px bold), UI and
graphic colours (border/outline/fill/stroke/caret) are SC 1.4.11 at 3:1, and
AAA text is SC 1.4.6 (7:1, 4.5 large). A 3.2:1 border COMPLIES and a 3.2:1
caption FAILS; a fixed-4.5 auditor gets one of the two wrong. This CLI
derives pairs from rules that PAINT (color/border-color/... + a background —
the rule's own or the resolved page canvas — through var(--token, fallback)
against per-theme token maps from :root / [data-theme=X] /
prefers-color-scheme blocks), composites translucent colours source-over,
routes each pair to its SC by the painted property, and grades every rule
under every theme it can render in.

LAWS
  C1 text_sc143_below_threshold   (error)    text pair under its AA bar
       (4.5 normal / 3.0 large) in some theme.
  C2 nontext_sc1411_below_3       (error)    border/outline/fill/stroke/caret
       on its surface under 3:1 (SC 1.4.11).
  C3 sc146_aaa_miss               (advisory) passes AA, misses AAA
       (7.0 normal / 4.5 large).
  A1 alpha_wash                   (advisory) compositing costs > 1.0 ratio
       point vs the same colour fully opaque.
CENSUS (counted, never convicted): unknown colour syntax, missing var()
targets with no fallback, gradient/image backgrounds, transparent/currentcolor
sites, rules with no declared canvas (white page default assumed per browser
initial value).

SIMPLIFICATIONS (disclosed): [data-theme=X] rule inside a
prefers-color-scheme block is graded in X only; inline style="" attributes
grade in the default theme; a var() chain >4 deep is unresolvable (counted).

Grounding (retrieved 2026-12-28):
  w3.org/WAI/WCAG22/Understanding/contrast-minimum.html  SC 1.4.3 + large
  w3.org/WAI/WCAG21/Understanding/non-text-contrast.html SC 1.4.11 3:1
  a11yflow.dev/blog/color-contrast-wcag-developer-guide  4.5/3/3 practical
  typetweaker.com/guides/wcag-22-contrast-ratios-relative-luminance
  Luminance: linearised sRGB, L=.2126R+.7152G+.0722B; ratio (L1+.05)/(L2+.05).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

VERSION = "1.0.0"
SCHEMA = "l3-portfolio/css-contrast-rule-site-sc/v1"
TOOL = "css_contrast_rule_site_sc_cli.py"

PROTECTED_PREFIXES = (Path("/home/jonathon/ZWork"), Path("/home/jonathon/Probate"),
                      Path("/mnt/backup"))
LAN_RE = re.compile(
    r"(?<![\d.])(?:10(?:\.\d{1,3}){3}|192\.168(?:\.\d{1,3}){2}"
    r"|172\.(?:1[6-9]|2\d|3[01])(?:\.\d{1,3}){2})(?![\d.])")

CSS_EXT = (".css",)
HTML_EXT = (".html", ".htm")
SUPPORTED_EXT = CSS_EXT + HTML_EXT

AA_TEXT_NORMAL = 4.5
AA_TEXT_LARGE = 3.0
AAA_TEXT_NORMAL = 7.0
AAA_TEXT_LARGE = 4.5
NONTEXT_AA = 3.0
LARGE_PX = 24.0
LARGE_BOLD_PX = 18.66
WASH_DELTA = 1.0
WHITE: Tuple[float, float, float, float] = (1.0, 1.0, 1.0, 1.0)

TEXT_PROPS = ("color",)
NONTEXT_PROPS = ("border-color", "outline-color", "fill", "stroke",
                 "caret-color", "column-rule-color", "text-decoration-color")
BG_PROPS = ("background-color", "background")
PAINT_PROPS = TEXT_PROPS + NONTEXT_PROPS + BG_PROPS

# Named subset is deliberately small: unknown names are COUNTED, not guessed.
NAMED = {
    "black": "#000000", "white": "#ffffff", "red": "#ff0000",
    "lime": "#00ff00", "blue": "#0000ff", "yellow": "#ffff00",
    "cyan": "#00ffff", "magenta": "#ff00ff", "silver": "#c0c0c0",
    "gray": "#808080", "grey": "#808080", "maroon": "#800000",
    "olive": "#808000", "green": "#008000", "purple": "#800080",
    "teal": "#008080", "navy": "#000080", "orange": "#ffa500",
    "aliceblue": "#f0f8ff", "dimgray": "#696969", "dimgrey": "#696969",
    "darkgray": "#a9a9a9", "darkgrey": "#a9a9a9", "lightgray": "#d3d3d3",
    "lightgrey": "#d3d3d3", "gainsboro": "#dcdcdc", "whitesmoke": "#f5f5f5",
    "darkslategray": "#2f4f4f", "slategray": "#708090",
    "midnightblue": "#191970", "royalblue": "#4169e1",
    "cornflowerblue": "#6495ed", "crimson": "#dc143c", "coral": "#ff7f50",
    "tomato": "#ff6347", "gold": "#ffd700", "indigo": "#4b0082",
    "salmon": "#fa8072", "khaki": "#f0e68c", "tan": "#d2b48c",
    "chocolate": "#d2691e", "firebrick": "#b22222", "seagreen": "#2e8b57",
    "forestgreen": "#228b22", "darkgreen": "#006400",
    "slateblue": "#6a5acd", "darkorange": "#ff8c00", "orangered": "#ff4500",
}

HEX_RE = re.compile(r"^#([0-9a-fA-F]{3,8})$")
FUNC_RE = re.compile(r"^(rgba?|hsla?)\s*\(([^()]*)\)$")
MIX_RE = re.compile(
    r"^color-mix\(\s*in\s+srgb\s*,\s*(.+?)\s+([\d.]+)%\s*,\s*(.+?)\s*\)$", re.I)
VAR_RE = re.compile(r"\bvar\(\s*(--[\w-]+)\s*(?:,\s*([^()]+(?:\([^()]*\)[^()]*)*))?\s*\)")
CSS_KEYWORDS = {"inherit", "initial", "unset", "revert", "revert-layer",
                "currentcolor", "transparent"}
BLOCK_COMMENT_RE = re.compile(r"/\*.*?\*/", re.S)
HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
STYLE_BLOCK_RE = re.compile(r"<style\b[^>]*>(.*?)</style>", re.I | re.S)
INLINE_STYLE_RE = re.compile(r"\bstyle\s*=\s*([\"'])(.*?)\1", re.I | re.S)
ATK_THEME_RE = re.compile(r"data-theme\s*=\s*[\"']?([\w-]+)", re.I)
PCS_RE = re.compile(r"prefers-color-scheme\s*:\s*(dark|light)", re.I)
ROOTISH = {":root", "html", "body", "html, body", "body, html"}
FONT_KW = {"xx-small": 9.0, "x-small": 10.0, "small": 13.33,
           "medium": 16.0, "large": 18.0, "x-large": 24.0, "xx-large": 32.0}

Color = Tuple[float, float, float, float]


class InputLaw(Exception):
    pass


class BoundaryLaw(Exception):
    pass


def check_boundary(raw: str) -> None:
    s = str(Path(raw))
    for pref in PROTECTED_PREFIXES:
        if s == str(pref) or s.startswith(str(pref) + "/"):
            raise BoundaryLaw("protected tree in args (not echoed)")
    if LAN_RE.search(raw):
        raise BoundaryLaw("raw LAN address in args (not echoed)")


def blank_keep_lines(text: str, pattern: re.Pattern) -> str:
    out: List[str] = []
    last = 0
    for m in pattern.finditer(text):
        out.append(text[last:m.start()])
        out.append("".join("\n" if ch == "\n" else " " for ch in m.group(0)))
        last = m.end()
    out.append(text[last:])
    return "".join(out)


def _num(tok: str) -> Optional[float]:
    tok = tok.strip().lower()
    try:
        if tok.endswith("deg"):
            return float(tok[:-3])
        if tok.endswith("%"):
            return float(tok[:-1]) / 100.0
        return float(tok)
    except ValueError:
        return None


def _hsl2rgb(h: float, s: float, l: float) -> Tuple[float, float, float]:
    s = min(max(s, 0.0), 1.0)
    l = min(max(l, 0.0), 1.0)
    if s == 0.0:
        return (l, l, l)
    t2 = l * (1 + s) if l < 0.5 else l + s - l * s
    t1 = 2 * l - t2
    h = h % 360.0 / 60.0

    def hue(pp: float) -> float:
        p = pp % 6.0
        if p < 1:
            return t1 + (t2 - t1) * p
        if p < 3:
            return t2
        if p < 4:
            return t1 + (t2 - t1) * (4 - p)
        return t1

    return (hue(h + 2), hue(h), hue(h - 2))


def parse_color(value: str, stats: Dict[str, int]) -> Optional[Color]:
    """#hex / rgb[a]() / hsl[a]() / color-mix(in srgb) / named -> (r,g,b,a)
    0..1. None = unresolvable; every skip path increments a census key."""
    v = value.strip().lower()
    if not v or v in CSS_KEYWORDS:
        stats["skipped_keyword"] += 1
        return None
    m = HEX_RE.match(v)
    if m:
        h = m.group(1)
        if len(h) in (3, 4):
            h = "".join(c * 2 for c in h)
        if len(h) == 6:
            return (int(h[0:2], 16) / 255, int(h[2:4], 16) / 255,
                    int(h[4:6], 16) / 255, 1.0)
        if len(h) == 8:
            return (int(h[0:2], 16) / 255, int(h[2:4], 16) / 255,
                    int(h[4:6], 16) / 255, int(h[6:8], 16) / 255)
        stats["skipped_syntax"] += 1
        return None
    if v in NAMED:
        return parse_color(NAMED[v], stats)
    fm = FUNC_RE.match(v)
    if fm:
        fn, inner = fm.group(1), fm.group(2)
        parts = [p for p in re.split(r"[,/ ]+", inner.strip()) if p]
        if len(parts) < 3:
            stats["skipped_syntax"] += 1
            return None
        try:
            if fn.startswith("rgb"):
                chan: List[float] = []
                for p in parts[:3]:
                    x = (float(p[:-1]) / 100) if p.endswith("%") else (
                        min(max(float(p) / 255.0, 0.0), 1.0))
                    chan.append(x)
            else:
                h, s, l = _num(parts[0]), _num(parts[1]), _num(parts[2])
                if h is None or s is None or l is None:
                    stats["skipped_syntax"] += 1
                    return None
                # hue: plain number <=1.5 is a 0..1 fraction (legacy); else deg
                hdeg = h * 360.0 if h <= 1.5 else h
                chan = list(_hsl2rgb(hdeg, s, l))
            a = 1.0
            if len(parts) > 3:
                ap = str(parts[3])
                a = (float(ap[:-1]) / 100) if ap.endswith("%") else float(ap)
            return (chan[0], chan[1], chan[2], min(max(a, 0.0), 1.0))
        except ValueError:
            stats["skipped_syntax"] += 1
            return None
    mm = MIX_RE.match(v)
    if mm:
        ca = parse_color(mm.group(1), stats)
        pb = _num(mm.group(2))
        cb = parse_color(mm.group(3), stats)
        if ca is None or cb is None or pb is None:
            stats["skipped_syntax"] += 1
            return None
        w = min(max(pb, 0.0), 100.0) / 100.0
        out = tuple(ca[i] * w + cb[i] * (1 - w) for i in range(3))
        alpha = ca[3] * w + cb[3] * (1 - w)
        return (out[0], out[1], out[2], alpha)
    stats["skipped_unknown"] += 1
    return None


def composite(src: Color, dst: Color) -> Color:
    """source-over onto an OPAQUE dst; returns an opaque colour."""
    a = src[3]
    if a >= 1.0:
        return (src[0], src[1], src[2], 1.0)
    return (src[0] * a + dst[0] * (1 - a),
            src[1] * a + dst[1] * (1 - a),
            src[2] * a + dst[2] * (1 - a), 1.0)


def lin(c: float) -> float:
    return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4


def luminance(c: Color) -> float:
    return 0.2126 * lin(c[0]) + 0.7152 * lin(c[1]) + 0.0722 * lin(c[2])


def ratio(a: Color, b: Color) -> float:
    la, lb = luminance(a), luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def hexof(c: Color) -> str:
    return "#%02x%02x%02x" % tuple(min(max(round(x * 255), 0), 255)
                                   for x in c[:3])


def resolve_value(value: str, theme: Dict[str, str], stats: Dict[str, int],
                  depth: int = 0) -> Optional[Color]:
    """Resolve var() chains against the theme token map. Missing token with
    no fallback is unresolvable (counted) — never guessed as black."""
    if depth > 4:
        stats["skipped_syntax"] += 1
        return None
    m = VAR_RE.search(value)
    if not m:
        return parse_color(value, stats)
    name, fb = m.group(1), m.group(2)
    if name in theme:
        merged = value[:m.start()] + " " + theme[name] + " " + value[m.end():]
        return resolve_value(merged, theme, stats, depth + 1)
    if fb is not None:
        stats["var_fallback_used"] += 1
        merged = value[:m.start()] + " " + fb + " " + value[m.end():]
        return resolve_value(merged, theme, stats, depth + 1)
    stats["missing_var"] += 1
    return None


def color_from_value(value: str, theme: Dict[str, str], stats: Dict[str, int]
                     ) -> Optional[Color]:
    """First colour a declaration value paints with (shorthand heads and
    lists both handled); gradient/image values are counted, not guessed."""
    v = value.strip()
    if not v:
        return None
    if re.search(r"(?<![-\w])(?:linear|radial|conic)-gradient\b", v, re.I):
        stats["gradient_bg"] += 1
        return None
    if re.search(r"\bimage-set\s*\(|url\s*\(", v, re.I):
        stats["image_bg"] += 1
        return None
    toks: List[str] = []
    buf = ""
    depth = 0
    for ch in v:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch in " ," and depth == 0:
            if buf:
                toks.append(buf)
                buf = ""
            if ch == ",":
                break
            continue
        buf += ch
    if buf:
        toks.append(buf)
    for t in toks:
        if t.startswith("--") or t in ("center", "top", "bottom", "left",
                                       "right", "no-repeat", "repeat",
                                       "repeat-x", "repeat-y", "cover",
                                       "contain", "fixed", "scroll",
                                       "local", "border-box", "padding-box",
                                       "content-box"):
            continue
        out = resolve_value(t, theme, stats)
        if out is not None:
            return out
    return None


def split_decl_body(body: str) -> List[Tuple[str, str]]:
    decls: List[Tuple[str, str]] = []
    depth = 0
    name: List[str] = []
    val: List[str] = []
    in_val = False
    for ch in body:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == ":" and depth == 0 and not in_val:
            in_val = True
            continue
        if ch == ";" and depth == 0:
            if in_val:
                decls.append(("".join(name).strip().lower(),
                              "".join(val).strip()))
            name, val, in_val = [], [], False
            continue
        (val if in_val else name).append(ch)
    if in_val:
        decls.append(("".join(name).strip().lower(), "".join(val).strip()))
    return decls


def match_brace(text: str, open_idx: int) -> Optional[int]:
    depth = 0
    for i in range(open_idx, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return i
    return None


class Rule:
    __slots__ = ("sel", "decls", "line", "media")

    def __init__(self, sel: str, decls: List[Tuple[str, str]], line: int,
                 media: Optional[str]):
        self.sel = sel
        self.decls = decls
        self.line = line
        self.media = media  # None | "dark" | "light" | "other"


def rules_from_css(text: str, line_base: int) -> List[Rule]:
    """Every leaf rule with its 1-based line and media context; @media and
    @supports recurse, at-rules with non-style bodies are skipped."""
    out: List[Rule] = []

    def walk(src: str, offset: int, media: Optional[str]) -> None:
        i = 0
        while True:
            brace = src.find("{", i)
            if brace < 0:
                return
            close = match_brace(src, brace)
            if close is None:
                return
            head = src[i:brace].strip()
            line = line_base + src[:brace].count("\n")
            hm = re.match(r"@([\w-]+)", head)
            if hm and hm.group(1).lower() == "media":
                pm = PCS_RE.search(head)
                ctx = pm.group(1).lower() if pm else "other"
                if media in ("dark", "light") and ctx in ("dark", "light"):
                    ctx = media  # nested keeps the outer preference
                walk(src[brace + 1:close], offset + brace + 1, ctx)
            elif hm and hm.group(1).lower() in ("supports", "scope",
                                               "container"):
                walk(src[brace + 1:close], offset + brace + 1, media)
            elif hm:
                pass  # @keyframes/@font-face/@import: not a paint rule site
            else:
                if head:
                    out.append(Rule(head,
                                    split_decl_body(src[brace + 1:close]),
                                    line, media))
            i = close + 1

    walk(text, 0, None)
    return out




def build_themes(rules: Sequence[Rule]) -> Dict[str, Dict[str, str]]:
    """Token maps per theme name: `default` (:root/html outside media),
    `<attr>` ([data-theme=X] blocks), `media-dark` / `media-light`
    (:root-ish blocks inside prefers-color-scheme). Document order wins."""
    themes: Dict[str, Dict[str, str]] = {"default": {}}
    for r in rules:
        tokens = {k: v for k, v in r.decls if k.startswith("--")}
        if not tokens:
            continue
        low = r.sel.lower()
        m = ATK_THEME_RE.search(low)
        if m and "data-theme" in low:
            key = m.group(1)
            themes.setdefault(key, {})
            themes[key].update(tokens)
        elif r.media in ("dark", "light"):
            if low in ROOTISH:
                key = f"media-{r.media}"
                themes.setdefault(key, {})
                themes[key].update(tokens)
        elif low in ROOTISH and r.media is None:
            themes["default"].update(tokens)
    # attr and media themes inherit default underneath them
    for name in list(themes):
        if name != "default":
            merged = dict(themes["default"])
            merged.update(themes[name])
            themes[name] = merged
    return themes


def themes_for_rule(sel: str, media: Optional[str],
                    themes: Dict[str, Dict[str, str]]) -> List[str]:
    low = sel.lower()
    m = ATK_THEME_RE.search(low)
    if m and "data-theme" in low:
        name = m.group(1)
        return [name] if name in themes else []
    if media in ("dark", "light"):
        key = f"media-{media}"
        return [key] if key in themes else ["default"]
    return list(themes)


def size_px(value: str) -> Optional[float]:
    v = value.strip().lower()
    if v in FONT_KW:
        return FONT_KW[v]
    m = re.fullmatch(r"([\d.]+)\s*(px|rem|pt|em|%)?", v)
    if not m:
        return None
    n = float(m.group(1))
    u = m.group(2) or "px"
    if u in ("rem", "em"):
        return n * 16.0
    if u == "pt":
        return n * 96.0 / 72.0
    if u == "%":
        return n / 100.0 * 16.0
    return n


def weight_of(value: str) -> Optional[float]:
    v = value.strip().lower()
    kw = {"normal": 400, "bold": 700, "lighter": 300, "bolder": 600}
    if v in kw:
        return kw[v]
    try:
        w = float(v)
        return w if 1 <= w <= 1000 else None
    except ValueError:
        return None


def is_large(fpx: Optional[float], fw: Optional[float]) -> bool:
    if fpx is None:
        return False
    return fpx >= LARGE_PX or (fw is not None and fw >= 700
                               and fpx >= LARGE_BOLD_PX)


def collect_files(roots: Sequence[Path], files: Sequence[Path]) -> List[Path]:
    out: List[Path] = []
    for r in roots:
        for p in sorted(r.rglob("*")):
            if p.is_file() and p.suffix.lower() in SUPPORTED_EXT:
                out.append(p)
    for f in files:
        if f.suffix.lower() not in SUPPORTED_EXT:
            raise InputLaw("unsupported --file extension")
        out.append(f)
    seen: Dict[str, Path] = {}
    for p in out:
        seen[str(p.resolve())] = p
    return [seen[k] for k in sorted(seen)]


def file_rules(path: Path) -> Tuple[List[Rule], List[Rule]]:
    """(stylesheet rules, inline-style rules) for one file."""
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        raise InputLaw("unreadable file")
    if path.suffix.lower() in CSS_EXT:
        return rules_from_css(blank_keep_lines(text, BLOCK_COMMENT_RE), 1), []
    cleaned = blank_keep_lines(text, HTML_COMMENT_RE)
    rules: List[Rule] = []
    for m in STYLE_BLOCK_RE.finditer(cleaned):
        base = 1 + cleaned[:m.start(1)].count("\n")
        rules.extend(rules_from_css(m.group(1), base))
    inline: List[Rule] = []
    for m in INLINE_STYLE_RE.finditer(cleaned):
        line = 1 + cleaned[:m.start(2)].count("\n")
        decls = split_decl_body(m.group(2))
        if decls and any(p in PAINT_PROPS for p, _v in decls):
            inline.append(Rule("[inline]", decls, line, None))
    return rules, inline


def analyze(roots: Sequence[Path], files: Sequence[Path],
            opts: argparse.Namespace) -> Dict[str, Any]:
    stats = {"files": 0, "rules": 0, "text_graded": 0, "nontext_graded": 0,
             "skipped_keyword": 0, "skipped_syntax": 0, "skipped_unknown": 0,
             "missing_var": 0, "var_fallback_used": 0, "gradient_bg": 0,
             "image_bg": 0, "white_canvas_default": 0, "unpainted_rules": 0}
    findings: List[Dict[str, Any]] = []
    seen: set = set()
    theme_names: set = set()

    for path in collect_files(roots, files):
        key = str(path)
        stats["files"] += 1
        rules, inline = file_rules(path)
        themes = build_themes(rules)
        if opts.theme:
            themes = {k: v for k, v in themes.items() if k == opts.theme}
            if not themes:
                themes = {opts.theme: {}}
        theme_names.update(themes)
        all_rules = rules + inline

        # per-theme canvas: last rootish/body background-color visible there
        canvases: Dict[str, Optional[Color]] = {}
        for tn, tmap in themes.items():
            cands: List[Color] = []
            for r in rules:
                if r.sel.lower() in ROOTISH and tn in themes_for_rule(
                        r.sel, r.media, themes):
                    for prop, val in r.decls:
                        if prop in BG_PROPS:
                            c = color_from_value(val, tmap, stats)
                            if c is not None:
                                cands.append(composite(c, WHITE))
            canvases[tn] = cands[-1] if cands else None

        for r in all_rules:
            stats["rules"] += 1
            paint = [(p, v) for p, v in r.decls if p in PAINT_PROPS]
            if not any(p in TEXT_PROPS + NONTEXT_PROPS for p, _v in paint):
                stats["unpainted_rules"] += 1
                continue
            for tn in (["default"] if r.sel == "[inline]"
                       else themes_for_rule(r.sel, r.media, themes)):
                tmap = themes[tn]
                rule_bg: Optional[Color] = None
                fpx: Optional[float] = None
                fw: Optional[float] = None
                for prop, val in r.decls:
                    if prop in BG_PROPS and rule_bg is None:
                        rule_bg = color_from_value(val, tmap, stats)
                    elif prop == "font-size":
                        fpx = size_px(val)
                    elif prop == "font-weight":
                        fw = weight_of(val)
                canvas = canvases.get(tn)
                if canvas is None:
                    stats["white_canvas_default"] += 1
                    canvas = WHITE
                surface = composite(rule_bg, canvas) if rule_bg else canvas
                large = is_large(fpx, fw)
                for prop, val in r.decls:
                    if prop not in TEXT_PROPS + NONTEXT_PROPS:
                        continue
                    fg = color_from_value(val, tmap, stats)
                    if fg is None:
                        continue
                    opaque = (fg[0], fg[1], fg[2], 1.0)
                    eff = composite(fg, surface)
                    r_op = ratio(opaque, surface)
                    r_eff = ratio(eff, surface)
                    nontext = prop in NONTEXT_PROPS
                    if nontext:
                        thresh, law, sc = NONTEXT_AA, "C2", "1.4.11"
                        stats["nontext_graded"] += 1
                    else:
                        thresh = AA_TEXT_LARGE if large else AA_TEXT_NORMAL
                        law, sc = "C1", "1.4.3"
                        stats["text_graded"] += 1
                    dedup = (key, r.line, r.sel[:70], prop, tn, hexof(eff),
                             hexof(surface), round(r_eff, 2), large)
                    if dedup in seen:
                        continue
                    seen.add(dedup)
                    washed = fg[3] < 1.0 and (r_op - r_eff) > WASH_DELTA
                    sev = "error" if r_eff < thresh else "advisory"
                    note = ""
                    if r_eff < thresh:
                        if washed:
                            note = (f"alpha {fg[3]:.2f} washed "
                                    f"{r_op:.2f}->{r_eff:.2f}")
                    elif nontext:
                        if not washed:
                            continue  # compliant UI colour, no AAA law
                        law, sev = "A1", "advisory"
                        note = (f"alpha {fg[3]:.2f} washed "
                                f"{r_op:.2f}->{r_eff:.2f} (still >=3)")
                    else:
                        aaa = AAA_TEXT_LARGE if large else AAA_TEXT_NORMAL
                        if r_eff < aaa:
                            law = "C3"
                            note = f"passes AA {thresh}, misses AAA {aaa}"
                        elif washed:
                            law, sev = "A1", "advisory"
                            note = (f"alpha {fg[3]:.2f} washed "
                                    f"{r_op:.2f}->{r_eff:.2f}")
                        else:
                            continue
                    findings.append({
                        "law": law, "sc": sc, "severity": sev, "file": key,
                        "line": r.line, "selector": r.sel[:70],
                        "theme": tn, "property": prop, "fg": hexof(eff),
                        "fg_alpha": round(fg[3], 3), "bg": hexof(surface),
                        "large_text": large and not nontext,
                        "ratio": round(r_eff, 2), "threshold": thresh,
                        "margin": round(r_eff - thresh, 2), "detail": note})

    errors = sum(1 for f in findings if f["severity"] == "error")
    advisories = len(findings) - errors
    graded = stats["text_graded"] + stats["nontext_graded"]
    if graded == 0:
        raise InputLaw("zero gradable pairs (vacuous is never 0)")
    findings.sort(key=lambda f: (f["severity"] != "error", f["law"],
                                 f["file"], f["line"]))
    lawmix: Dict[str, int] = {}
    for f in findings:
        lawmix[f["law"]] = lawmix.get(f["law"], 0) + 1
    return {"schema": SCHEMA, "version": VERSION,
            "counts": {"errors": errors, "advisories": advisories},
            "census": stats, "themes": sorted(theme_names),
            "law_mix": lawmix,
            "findings": findings[:opts.max_examples],
            "findings_total": len(findings)}


def render_md(rep: Dict[str, Any]) -> str:
    c = rep["counts"]
    z = rep["census"]
    lines = [
        "# WCAG rule-site SC contrast audit",
        "",
        f"schema `{rep['schema']}` v{rep['version']} — pairs derived from "
        "rules that paint, routed by painted property to SC 1.4.3 (text) / "
        "1.4.11 (UI+graphic) / SC 1.4.6 (AAA advisory); var() resolved per "
        "theme, alpha composited source-over.",
        "",
        f"**{c['errors']} errors / {c['advisories']} advisories** "
        f"(of {rep['findings_total']}); {z['files']} files, {z['rules']} "
        f"rules, {z['text_graded']} text + {z['nontext_graded']} non-text "
        "pairs graded; themes: " + ", ".join(rep["themes"]) + ".",
        "",
        f"Law mix: {json.dumps(rep['law_mix'], sort_keys=True)}.",
        "",
        f"Counted not convicted: {z['skipped_unknown']} unknown syntax, "
        f"{z['missing_var']} missing var() without fallback, "
        f"{z['gradient_bg']} gradient + {z['image_bg']} image backgrounds, "
        f"{z['skipped_keyword']} keyword sites, "
        f"{z['white_canvas_default']} rules on the white-page default "
        f"canvas, {z['var_fallback_used']} fallbacks used.",
        "",
        "| law | SC | sev | file:line | theme | prop | fg | bg | ratio | "
        "bar | margin | detail |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for f in rep["findings"]:
        lines.append(
            f"| {f['law']} | {f['sc']} | {f['severity']} | "
            f"`{Path(f['file']).name}:{f['line']}` | {f['theme']} | "
            f"{f['property']} | {f['fg']} | {f['bg']} | {f['ratio']:.2f} | "
            f"{f['threshold']} | {f['margin']:+.2f} | {f['detail'][:48]} |")
    lines.append("")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog=TOOL,
        description="rule-site WCAG 2.2 SC-routed contrast audit (W342)")
    ap.add_argument("--root", action="append", default=[],
                    help="directory to scan (.css/.html, recursive)")
    ap.add_argument("--file", action="append", default=[])
    ap.add_argument("--theme", type=str, default=None,
                    help="grade only this theme name")
    ap.add_argument("--max-examples", type=int, default=120)
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--json-out", type=str)
    ap.add_argument("--md-out", type=str)
    return ap


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = build_parser()
    opts = ap.parse_args(argv)
    if not opts.root and not opts.file:
        print(f"{TOOL}: need --root or --file", file=sys.stderr)
        return 2
    if opts.max_examples < 1:
        print(f"{TOOL}: --max-examples must be >= 1", file=sys.stderr)
        return 2
    try:
        for raw in list(opts.root) + list(opts.file):
            check_boundary(raw)
        roots: List[Path] = []
        for raw in opts.root:
            p = Path(raw)
            if not p.is_dir():
                print(f"{TOOL}: --root not a directory: {raw}",
                      file=sys.stderr)
                return 2
            roots.append(p)
        files: List[Path] = []
        for raw in opts.file:
            p = Path(raw)
            if not p.is_file():
                print(f"{TOOL}: --file missing: {raw}", file=sys.stderr)
                return 2
            files.append(p)
        scanned = collect_files(roots, files)
        if not scanned:
            print(f"{TOOL}: no .css/.html files in scope "
                  "(vacuous is never 0)", file=sys.stderr)
            return 2
        for out in (opts.json_out, opts.md_out):
            if out:
                po = Path(out).resolve()
                for r in roots:
                    if str(po).startswith(str(r.resolve())):
                        print(f"{TOOL}: --json-out/--md-out inside "
                              "scanned root", file=sys.stderr)
                        return 2
        rep = analyze(roots, files, opts)
    except BoundaryLaw:
        print(f"{TOOL}: protected/boundary path refused (value not echoed)",
              file=sys.stderr)
        return 3
    except InputLaw as e:
        print(f"{TOOL}: {e}", file=sys.stderr)
        return 2

    if opts.json_out:
        Path(opts.json_out).write_text(
            json.dumps(rep, indent=1, ensure_ascii=False) + "\n",
            encoding="utf-8")
    if opts.md_out:
        Path(opts.md_out).write_text(render_md(rep), encoding="utf-8")

    c = rep["counts"]
    print(f"{TOOL}: {c['errors']} error(s), {c['advisories']} advisories "
          f"(of {rep['findings_total']}), {rep['census']['files']} files, "
          f"{rep['census']['text_graded']}t+"
          f"{rep['census']['nontext_graded']}n pairs graded")
    shown = 0
    for r in rep["findings"]:
        if opts.strict_advisories or r["severity"] == "error":
            print(f"  {r['law']} SC{r['sc']} {Path(r['file']).name}:"
                  f"{r['line']} [{r['theme']}] {r['property']} "
                  f"{r['fg']}/{r['bg']} {r['ratio']:.2f} vs {r['threshold']}")
            shown += 1
            if shown >= opts.max_examples:
                break
    hard = c["errors"] > 0 or (opts.strict_advisories and c["advisories"] > 0)
    return 1 if hard else 0


if __name__ == "__main__":
    sys.exit(main())
