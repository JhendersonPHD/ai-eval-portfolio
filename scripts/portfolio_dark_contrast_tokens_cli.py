#!/usr/bin/env python3
"""Wave 130 (2026-12-25) — dark-mode WCAG contrast audit of CSS CUSTOM-PROPERTY
TOKEN PAIRS, computed from the token declarations alone, into Markdown.

WHAT THIS LANE ALREADY HAS, AND WHY THIS IS NOT A DUPLICATE
  check_css_contrast.py         (W74)  landing.css only, against a HAND-DECLARED
                                       `--l-*` token-pair matrix.
  check_style_dark_contrast.py  (W162) ONE stylesheet; pairs derived from what a
                                       RULE paints (color + background in the
                                       same block) — needs a usage site.
  check_color_token_contrast.py (W108) resolves var() across co-linked sheets,
                                       again driven by rule-level usage.
  check_contrast_pairs.py       (W181) Markdown-declared pairs, no CSS parsing.
  css_color_token_audit_cli.py  (W119) token HYGIENE (raw hex, spelling,
                                       fallbacks) — measures no ratio.
  Measured gap: none of them answers the palette-layer question "is this TOKEN
  pair doomed wherever it is used?" A text token under AA on EVERY surface of
  its theme can never be painted legibly, no matter which rule consumes it.
  That property is checkable from `:root`/theme blocks with no HTML at all, and
  it is the failure class dark-mode launches ship with: accent-on-panel and
  muted-on-inset pass on the page background and fail on the elevated card.

THE MODEL (documented approximation, never a silent one)
  * Per stylesheet: the DARK registry is `:root` plus `[data-theme=dark]` plus
    `@media (prefers-color-scheme: dark)` blocks, applied in document order —
    the real equal-specificity custom-property cascade. A bare `:root` IS the
    dark theme on this tree (site/style.css: `--bg:#0b0d12`). The LIGHT
    registry starts as a copy of dark and is overridden by `[data-theme=light]`
    / `prefers-color-scheme: light` blocks in order, so a token the light theme
    does not redeclare is audited at its dark value on light surfaces — which is
    exactly the W164 bug class style.css records in its own comment.
  * `@media print` blocks are counted and skipped: print ink is not a screen
    contrast surface.
  * Roles come from the token NAME (suffix law) — text / surface / ui / accent.
  * A text, accent or ui token is paired against EVERY OPAQUE surface token of
    its theme and the WORST ratio is the verdict. This is deliberately stricter
    than a usage-site audit and is the only sound token-level claim, because at
    palette level the consuming rule is unknown.
  * Soundness: a token whose value never resolves to a colour (undefined var(),
    reference cycle, gradient, `color-mix`, named colour, length) lands in
    `unresolved` with a reason and is NEVER counted as a pass. A translucent
    SURFACE is not a backdrop — it is skipped as a pairing target, and a theme
    with no opaque surface resolves to nothing measured.
  * Translucent FOREGROUNDS are composited source-over onto the surface before
    measuring, the way a browser paints them. No 8-bit rounding, so the ratio is
    a pure function of the declared values.

LAWS
  E1  text_pair_below_aa    dark-theme text-role token under 4.5:1 on every
                            declared surface (SC 1.4.3) — error.
  E2  ui_pair_below_31      ui-role token under 3:1 (SC 1.4.11) — error only
                            with --strict-ui, else A3 advisory: a hairline may
                            legitimately be decorative.
  E3  cross_theme_drift     the same token clears its floor in one theme and
                            fails it in the other — one shipped palette is
                            accessible, its twin is not. Error.
  A1  aa_not_aaa            text token meets AA but not AAA (7:1) on its worst
                            surface.
  A2  accent_below_aa       accent-role token under 4.5:1 on every surface —
                            frequently intentional (borders, badges), advisory.
  A4  pure_black_surface    a dark opaque surface at #000000: halation on OLED,
                            and 21:1 against mid-greys masks real failures.

WCAG grounding (fetched live 2026-12-25, cited):
  ratio = (L1 + 0.05) / (L2 + 0.05), L = 0.2126R + 0.7152G + 0.0722B on
  linearised sRGB (0.04045 breakpoint); text 4.5:1, AAA 7:1:
  <https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html>
  non-text contrast 3:1:
  <https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html>
  custom properties / IACVT: <https://www.w3.org/TR/css-variables-1/>
  dark-mode 2026 practice — avoid pure black, desaturate accents per theme:
  <https://www.adaguard.io/dark-mode-accessibility-wcag-contrast>,
  <https://accessi-scan.com/blog/dark-mode-wcag-contrast-2026>

Exit codes: 0 clean, 1 errors, 2 usage/IO/unparsable stylesheet, 3 SFW
fail-closed (NOTHING written). Offline, deterministic, stdlib only, read-only.
"""

from __future__ import annotations

import argparse
import colorsys
import json
import math
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

SCHEMA = "l3-portfolio/dark-contrast-tokens/v1"

AA_TEXT = 4.5    # SC 1.4.3 normal text
AAA_TEXT = 7.0   # SC 1.4.6
AA_UI = 3.0      # SC 1.4.11

BANNED_SFW_TOKENS = frozenset({
    "erotic", "porn", "porno", "pornographic", "nudity", "nude", "nudes",
    "naked", "orgasm", "orgasms", "masturbation", "masturbating",
    "intercourse", "genitalia", "penis", "vulva", "vagina", "breasts",
    "nipple", "nipples", "anal", "fetish", "bondage", "succubus", "lewd",
})
WORD_RE = re.compile(r"[a-z]+")
SKIP_DIRS = frozenset({".git", "node_modules", "__pycache__", ".venv", "dist"})

RGB = Tuple[float, float, float]
RGBA = Tuple[float, float, float, float]


class InputLaw(Exception):
    """Bad invocation: missing root, not a directory, no stylesheets, IO."""


class ParseLaw(Exception):
    """A stylesheet cannot be tokenised (unbalanced braces)."""


class SfwLaw(Exception):
    """L2/L3 air-gap token hit: fail closed, write nothing."""


# ---------------------------------------------------------------- colour ----

_HEX_RE = re.compile(r"#([0-9a-fA-F]{3,4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")
_FUNC_RE = re.compile(r"^(rgba?|hsla?)\(([^()]*)\)$", re.I)


def _channel(part: str, scale: float) -> Optional[float]:
    """A number, or a percentage of `scale`. Returns None on junk."""
    is_pct = part.endswith("%")
    try:
        v = float(part[:-1] if is_pct else part)
    except ValueError:
        return None
    return v / 100.0 * scale if is_pct else v


def _alpha(part: str) -> Optional[float]:
    """0..1 either bare or as a percentage."""
    v = _channel(part, 1.0)
    return None if v is None or not 0.0 <= v <= 1.0 else v


def parse_color(value: str) -> Optional[RGBA]:
    """`#rgb/#rgba/#rrggbb/#rrggbbaa`, `rgb()/rgba()`, `hsl()/hsla()` -> RGBA.

    None for anything else (a var(), a gradient, a named colour, a length) so
    the caller records an unresolved reason instead of inventing a colour.
    """
    text = value.strip()
    m = _HEX_RE.fullmatch(text)
    if m:
        digits = m.group(1)
        if len(digits) in (3, 4):
            digits = "".join(ch * 2 for ch in digits)
        alpha = 1.0 if len(digits) == 6 else int(digits[6:8], 16) / 255.0
        return (float(int(digits[0:2], 16)), float(int(digits[2:4], 16)),
                float(int(digits[4:6], 16)), alpha)
    m = _FUNC_RE.fullmatch(text)
    if m:
        kind = m.group(1).lower()
        parts = [p.strip() for p in re.split(r"[,/]", m.group(2)) if p.strip()]
        if len(parts) not in (3, 4):
            return None
        alpha = 1.0
        if len(parts) == 4:
            alpha = _alpha(parts[3])
            if alpha is None:
                return None
        chans = [_channel(p, 255.0) for p in parts[:3]]
        if kind.startswith("rgb"):
            r, g, b = chans
            if r is None or g is None or b is None:
                return None
            if not all(0.0 <= c <= 255.0 for c in (r, g, b)):
                return None
            return (r, g, b, alpha)
        hue_part = parts[0]
        scale = 1.0
        for suffix, factor in (("turn", 360.0), ("rad", 180.0 / math.pi),
                               ("deg", 1.0)):
            if hue_part.endswith(suffix):
                hue_part = hue_part[: -len(suffix)]
                scale = factor
                break
        try:
            h = float(hue_part) * scale
        except ValueError:
            return None
        s, li = _channel(parts[1], 100.0), _channel(parts[2], 100.0)
        if s is None or li is None:
            return None
        if not (0.0 <= s <= 100.0 and 0.0 <= li <= 100.0):
            return None
        r, g, b = colorsys.hls_to_rgb((h % 360.0) / 360.0, li / 100.0, s / 100.0)
        return (r * 255.0, g * 255.0, b * 255.0, alpha)
    return None


def relative_luminance(rgb: Sequence[float]) -> float:
    """SC 1.4.3 note: linearise sRGB, then 0.2126R + 0.7152G + 0.0722B."""
    lin = []
    for ch in rgb[:3]:
        v = float(ch) / 255.0
        lin.append(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4)
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contrast_ratio(a: Sequence[float], b: Sequence[float]) -> float:
    """(L1 + 0.05) / (L2 + 0.05), L1 the lighter of the two."""
    la, lb = relative_luminance(a), relative_luminance(b)
    hi, lo = (la, lb) if la >= lb else (lb, la)
    return (hi + 0.05) / (lo + 0.05)


def composite(fg: RGBA, bg: Sequence[float]) -> RGB:
    """Source-over: what a browser paints for `fg` over an OPAQUE `bg`."""
    a = fg[3]
    if a >= 1.0:
        return (float(fg[0]), float(fg[1]), float(fg[2]))
    return (fg[0] * a + bg[0] * (1.0 - a),
            fg[1] * a + bg[1] * (1.0 - a),
            fg[2] * a + bg[2] * (1.0 - a))


# ----------------------------------------------------------------- roles ----

TEXT_RE = re.compile(
    r"(?:^|-)(?:fg|text|ink|muted|dim|link|body|copy|heading|label)"
    r"(?:-[\dx])?$", re.I)
SURF_RE = re.compile(
    r"(?:^|-)(?:bg|panel|surface|card|inset|fill|canvas|well|shell|backdrop|"
    r"ground)(?:-[\dx])?$", re.I)
UI_RE = re.compile(
    r"(?:^|-)(?:line|border|divider|hairline|outline|ring|stroke|edge|sep|"
    r"rule|track)(?:-(?:strong|soft|[\dx]))?$", re.I)
ACCENT_RE = re.compile(
    r"(?:^|-)(?:accent|ok|warn|crit|danger|error|success|info|em|am|cy|hl|"
    r"brand|good|bad|primary|secondary)(?:-(?:soft|strong|[\dx]))?$", re.I)


def classify_role(name: str) -> Optional[str]:
    """Suffix law on the token name. None = not a colour-role token."""
    bare = name[2:] if name.startswith("--") else name
    if TEXT_RE.search(bare):
        return "text"
    if UI_RE.search(bare):
        return "ui"
    if SURF_RE.search(bare):
        return "surface"
    if ACCENT_RE.search(bare):
        return "accent"
    return None


# ---------------------------------------------------------- stylesheets ----

_COMMENT_RE = re.compile(r"/\*.*?\*/", re.S)
_DECL_RE = re.compile(r"(--[A-Za-z0-9_-]+)\s*:\s*([^;{}]+)")
_VAR_RE = re.compile(r"^var\(\s*(--[A-Za-z0-9_-]+)\s*(?:,\s*(.+))?\)$", re.S)
_GRADIENT_RE = re.compile(r"(?:linear|radial|conic)-gradient\(", re.I)
_SCHEME_RE = re.compile(r"prefers-color-scheme:\s*(dark|light)", re.I)
_BLOCK_RE = re.compile(r"@[\w-]+[^{}]*\{|\{|\}|[^{}]+")


@dataclass
class ThemeMaps:
    """Token registries for the two themes, plus where each was declared."""
    dark: Dict[str, str]
    light: Dict[str, str]
    has_light: bool
    dark_lines: Dict[str, int]
    light_lines: Dict[str, int]
    print_skipped: int


def iter_blocks(text: str) -> List[Tuple[str, str, Tuple[str, ...], int]]:
    """(selector, body, at-rule stack, selector line) per declaration block.

    Comments are blanked first so a `/* [data-theme=light] */` in prose cannot
    create a theme. Nested at-rules keep their prelude in the stack.
    """
    clean = _COMMENT_RE.sub(" ", text)
    out: List[Tuple[str, str, Tuple[str, ...], int]] = []
    stack: List[Tuple[str, str]] = []
    buf: List[str] = []
    sel_line = 1
    for m in _BLOCK_RE.finditer(clean):
        span = m.group(0)
        if span == "{":
            prelude = " ".join("".join(buf).split())
            buf = []
            stack.append(("at" if prelude.startswith("@") else "rule", prelude))
        elif span == "}":
            if not stack:
                raise ParseLaw("unbalanced '}'")
            kind, prelude = stack.pop()
            if kind == "rule":
                out.append((prelude, "".join(buf),
                            tuple(p for k, p in stack if k == "at"), sel_line))
            buf = []
        else:
            if not stack:
                sel_line = clean.count("\n", 0, m.start()) + 1
            buf.append(span)
    if stack:
        raise ParseLaw("unbalanced '{'")
    return out


def build_theme_maps(text: str) -> ThemeMaps:
    """Cascade the theme blocks into a dark map and a light map."""
    dark: Dict[str, str] = {}
    light_over: Dict[str, str] = {}
    dark_lines: Dict[str, int] = {}
    light_lines: Dict[str, int] = {}
    print_skipped = 0
    for selector, body, at_stack, sel_line in iter_blocks(text):
        at_joined = " ".join(at_stack)
        if "print" in at_joined.lower():
            print_skipped += 1
            continue
        scheme = _SCHEME_RE.search(at_joined)
        scheme = scheme.group(1).lower() if scheme else None
        sel = selector.lower()
        targets: List[str] = []
        if ":root" in sel or sel.strip() in ("html", "*"):
            targets.append(scheme or "dark")
        if "[data-theme=dark]" in sel:
            targets.append("dark")
        if "[data-theme=light]" in sel:
            targets.append("light")
        if not targets:
            continue
        for m in _DECL_RE.finditer(body):
            name = m.group(1)
            value = m.group(2).strip()
            line = sel_line + body.count("\n", 0, m.start(1))
            for target in targets:
                if target == "dark":
                    dark[name] = value
                    dark_lines[name] = line
                else:
                    light_over[name] = value
                    light_lines[name] = line
    light = dict(dark)
    light.update(light_over)
    return ThemeMaps(dark, light, bool(light_over), dark_lines, light_lines,
                     print_skipped)


def resolve(name: str, values: Dict[str, str]) -> Tuple[Optional[RGBA], str]:
    """(rgba, reason); reason == 'ok'/'ok_via_fallback' when a colour parsed."""
    seen: List[str] = []
    cursor = name
    for _ in range(32):
        value = values.get(cursor)
        if value is None:
            return (None, "token_not_declared" if not seen else "var_undefined")
        color = parse_color(value)
        if color is not None:
            return (color, "ok")
        m = _VAR_RE.match(value)
        if m:
            if cursor in seen:
                return (None, "cyclic_var_reference")
            seen.append(cursor)
            inner, fallback = m.group(1), m.group(2)
            if fallback is not None:
                fb = parse_color(fallback.strip())
                if fb is not None:
                    return (fb, "ok_via_fallback")
            cursor = inner
            continue
        if _GRADIENT_RE.search(value):
            return (None, "gradient")
        if "color-mix" in value.lower() or "var(" in value:
            return (None, "composite_or_nested_var")
        return (None, "not_a_color")
    return (None, "cyclic_var_reference")


def opaque_surfaces(values: Dict[str, str]) -> List[Tuple[str, RGBA]]:
    """Surface-role tokens that resolve to an OPAQUE colour, name-sorted."""
    out: List[Tuple[str, RGBA]] = []
    for name in sorted(values):
        if classify_role(name) != "surface":
            continue
        color = resolve(name, values)[0]
        if color is not None and color[3] >= 1.0:
            out.append((name, color))
    return out


def worst_against(token: RGBA,
                  surfaces: Sequence[Tuple[str, RGBA]]
                  ) -> Tuple[float, str, int]:
    """(worst ratio, worst surface, pairs compared) over opaque surfaces."""
    best: Optional[Tuple[float, str]] = None
    n = 0
    for name, surf in surfaces:
        n += 1
        r = contrast_ratio(composite(token, surf), surf)
        if best is None or r < best[0]:
            best = (r, name)
    if best is None:
        return (float("nan"), "", 0)
    return (best[0], best[1], n)


# ---------------------------------------------------------------- audit ----

@dataclass
class Finding:
    code: str
    level: str          # error | advisory
    theme: str
    file: str
    line: int
    token: str
    role: str
    surface: str
    ratio: float
    floor: float
    note: str = ""

    def as_dict(self) -> dict:
        return {"code": self.code, "level": self.level, "theme": self.theme,
                "file": self.file, "line": self.line, "token": self.token,
                "role": self.role, "surface": self.surface,
                "ratio": round(self.ratio, 2), "floor": self.floor,
                "note": self.note}


@dataclass
class SheetResult:
    file: str
    has_light: bool
    surfaces_dark: int = 0
    surfaces_light: int = 0
    measured: int = 0
    pairs: int = 0
    rows: List[dict] = field(default_factory=list)
    findings: List[Finding] = field(default_factory=list)
    unresolved: List[dict] = field(default_factory=list)


def _floor_for(role: str) -> float:
    return AA_UI if role == "ui" else AA_TEXT


def audit_sheet(path: Path, text: str, strict_ui: bool) -> SheetResult:
    """Token-pair audit of one stylesheet: dark verdicts, then drift vs light."""
    tm = build_theme_maps(text)
    res = SheetResult(str(path), tm.has_light)
    worst: Dict[str, Dict[str, Tuple[float, str, str]]] = {"dark": {},
                                                           "light": {}}
    for theme, values in (("dark", tm.dark), ("light", tm.light)):
        if theme == "light" and not tm.has_light:
            break
        sfc = opaque_surfaces(values)
        if theme == "dark":
            res.surfaces_dark = len(sfc)
        else:
            res.surfaces_light = len(sfc)
        for name, raw in sorted(values.items()):
            role = classify_role(name)
            if role is None or role == "surface":
                continue
            color, reason = resolve(name, values)
            if color is None:
                if theme == "dark":
                    res.unresolved.append({"file": res.file, "theme": theme,
                                          "token": name, "role": role,
                                          "reason": reason, "value": raw})
                continue
            if not sfc:
                if theme == "dark":
                    res.unresolved.append({"file": res.file, "theme": theme,
                                          "token": name, "role": role,
                                          "reason": "no_opaque_surface",
                                          "value": raw})
                continue
            ratio, surf, n = worst_against(color, sfc)
            res.pairs += n if theme == "dark" else 0
            worst[theme][name] = (ratio, surf, role)
            if theme == "light":
                continue
            res.measured += 1
            floor = _floor_for(role)
            ok = ratio >= floor
            if role == "text":
                verdict = "fail" if not ok else (
                    "aa_not_aaa" if ratio < AAA_TEXT else "pass")
            else:
                verdict = "pass" if ok else "fail"
            res.rows.append({"token": name, "role": role, "surface": surf,
                            "ratio": round(ratio, 2), "floor": floor,
                            "verdict": verdict})
            if ok:
                if role == "text" and ratio < AAA_TEXT:
                    res.findings.append(Finding(
                        "A1_aa_not_aaa", "advisory", "dark", res.file,
                        tm.dark_lines.get(name, 0), name, role, surf, ratio,
                        AAA_TEXT))
                continue
            if role == "text":
                res.findings.append(Finding(
                    "E1_text_pair_below_aa", "error", "dark", res.file,
                    tm.dark_lines.get(name, 0), name, role, surf, ratio,
                    AA_TEXT))
            elif role == "accent":
                res.findings.append(Finding(
                    "A2_accent_below_aa", "advisory", "dark", res.file,
                    tm.dark_lines.get(name, 0), name, role, surf, ratio,
                    AA_TEXT))
            else:
                res.findings.append(Finding(
                    "E2_ui_pair_below_31" if strict_ui
                    else "A3_ui_pair_below_31",
                    "error" if strict_ui else "advisory", "dark", res.file,
                    tm.dark_lines.get(name, 0), name, role, surf, ratio, AA_UI))
    for sname, scol in opaque_surfaces(tm.dark):
        if scol[0] < 0.5 and scol[1] < 0.5 and scol[2] < 0.5:
            res.findings.append(Finding(
                "A4_pure_black_surface", "advisory", "dark", res.file,
                tm.dark_lines.get(sname, 0), sname, "surface", sname,
                float("nan"), 0.0, note="surface value #000000"))
    if tm.has_light:
        for r in res.rows:
            lw = worst["light"].get(r["token"])
            if lw is not None:
                r["light"] = round(lw[0], 2)
        for name, (dratio, dsurf, role) in sorted(worst["dark"].items()):
            lw = worst["light"].get(name)
            if lw is None:
                continue
            lratio, lsurf = lw[0], lw[1]
            floor = _floor_for(role)
            dark_ok, light_ok = dratio >= floor, lratio >= floor
            if dark_ok == light_ok:
                continue
            fail_theme = "dark" if not dark_ok else "light"
            res.findings.append(Finding(
                "E3_cross_theme_drift", "error", fail_theme, res.file,
                tm.light_lines.get(name, tm.dark_lines.get(name, 0)), name,
                role, dsurf if fail_theme == "dark" else lsurf,
                dratio if fail_theme == "dark" else lratio, floor,
                note=f"dark {dratio:.2f}:1 vs light {lratio:.2f}:1"))
    return res


# ---------------------------------------------------------------- output ----

def sfw_hit(text: str) -> Optional[str]:
    """First banned token appearing as a WHOLE word (lower-cased)."""
    for tok in WORD_RE.findall(text.lower()):
        if tok in BANNED_SFW_TOKENS:
            return tok
    return None


def collect_css(root: Path, exclude: Sequence[str]) -> List[Path]:
    """Every .css under root, deterministic order, skips + --exclude applied."""
    out: List[Path] = []
    for p in sorted(root.rglob("*.css")):
        if SKIP_DIRS & set(p.parts):
            continue
        rel = p.as_posix()
        if any(x and x in rel for x in exclude):
            continue
        out.append(p)
    return out


def render_md(payload: dict) -> str:
    """Markdown receipt. Pure function of the payload; byte-deterministic."""
    c = payload["census"]
    out = [
        "# Dark-mode CSS token-pair contrast audit (W130)",
        "",
        f"Schema `{payload['schema']}` · root `{payload['root']}` · "
        f"strict_ui `{str(payload['strict_ui']).lower()}`",
        "",
        f"{c['files']} stylesheets scanned · {c['sheets_measured']} with dark "
        f"colour-role tokens · {c['sheets_with_light']} carrying a light twin · "
        f"{c['tokens_measured']} tokens measured over "
        f"{c['pairs']} token×surface pairs · {c['unresolved']} unresolved · "
        f"**{c['errors']} errors, {c['advisories']} advisories**",
        "",
        "Laws: `E1_text_pair_below_aa` (SC 1.4.3, 4.5:1) · "
        "`E2_ui_pair_below_31` (SC 1.4.11, 3:1; advisory `A3` unless "
        "`--strict-ui`) · `E3_cross_theme_drift` · `A1_aa_not_aaa` (7:1) · "
        "`A2_accent_below_aa` · `A4_pure_black_surface`. Each token is paired "
        "against EVERY opaque surface of its theme and the worst ratio is the "
        "verdict; unresolved values are never counted as passes. "
        "`ratio = (L1+0.05)/(L2+0.05)` on linearised sRGB — "
        "<https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html> · "
        "non-text 3:1 "
        "<https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html>.",
        "",
    ]
    findings = payload["findings"]
    if findings:
        out += ["## Findings", "",
                "| code | level | theme | file | line | token | role "
                "| worst surface | ratio | floor | note |",
                "|---|---|---|---|---|---|---|---|---|---|---|"]
        for f in findings:
            ratio = "n/a" if math.isnan(f["ratio"]) else f"{f['ratio']:.2f}:1"
            out.append(f"| `{f['code']}` | {f['level']} | {f['theme']} "
                       f"| {f['file']} | {f['line']} | `{f['token']}` "
                       f"| {f['role']} | `{f['surface']}` | {ratio} "
                       f"| {f['floor']}:1 | {f['note']} |")
        out.append("")
    for sheet in payload["sheets"]:
        if not sheet["rows"]:
            continue
        out += [f"## {sheet['file']}", "",
                f"opaque surfaces: dark {sheet['surfaces_dark']} · light "
                f"{sheet['surfaces_light']} · tokens measured "
                f"{sheet['measured']}", "",
                "| token | role | worst surface | worst ratio | light ratio "
                "| floor | verdict |", "|---|---|---|---|---|---|---|"]
        for r in sheet["rows"]:
            light = r.get("light")
            out.append(f"| `{r['token']}` | {r['role']} | `{r['surface']}` "
                       f"| {r['ratio']:.2f}:1 "
                       f"| {'—' if light is None else f'{light:.2f}:1'} "
                       f"| {r['floor']}:1 | {r['verdict']} |")
        out.append("")
    if payload["unresolved"]:
        out += ["## Unresolved (never counted as a pass)", "",
                "| file | theme | token | role | reason | declared value |",
                "|---|---|---|---|---|---|"]
        for u in payload["unresolved"]:
            val = u["value"].replace("|", "\\|").replace("\n", " ")[:60]
            out.append(f"| {u['file']} | {u['theme']} | `{u['token']}` "
                       f"| {u['role']} | {u['reason']} | `{val}` |")
        out.append("")
    return "\n".join(out) + "\n"


def build_payload(root: Path, sheets: Sequence[SheetResult],
                  strict_ui: bool) -> dict:
    findings = [f.as_dict() for s in sheets for f in s.findings]
    findings.sort(key=lambda f: (f["file"], f["line"], f["token"], f["code"]))
    unresolved = [u for s in sheets for u in s.unresolved]
    errors = sum(1 for f in findings if f["level"] == "error")
    advisories = sum(1 for f in findings if f["level"] == "advisory")
    return {
        "schema": SCHEMA,
        "root": str(root),
        "strict_ui": strict_ui,
        "census": {
            "files": len(sheets),
            "sheets_measured": sum(1 for s in sheets if s.measured),
            "sheets_with_light": sum(1 for s in sheets if s.has_light),
            "tokens_measured": sum(s.measured for s in sheets),
            "pairs": sum(s.pairs for s in sheets),
            "unresolved": len(unresolved),
            "errors": errors,
            "advisories": advisories,
        },
        "sheets": [{"file": s.file, "has_light": s.has_light,
                    "surfaces_dark": s.surfaces_dark,
                    "surfaces_light": s.surfaces_light,
                    "measured": s.measured, "pairs": s.pairs, "rows": s.rows}
                   for s in sheets],
        "findings": findings,
        "unresolved": unresolved,
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="portfolio_dark_contrast_tokens_cli",
        description="dark-mode CSS custom-property token-pair WCAG audit")
    ap.add_argument("--root", required=True,
                    help="directory to scan for *.css")
    ap.add_argument("--exclude", action="append", default=[],
                    help="substring filter on the css path (repeatable)")
    ap.add_argument("--strict-ui", action="store_true",
                    help="promote SC 1.4.11 UI findings to blocking errors")
    ap.add_argument("--json", action="store_true", help="payload to stdout")
    ap.add_argument("--json-out", help="write the JSON payload here")
    ap.add_argument("--md-out", help="write the Markdown receipt here")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    try:
        root = Path(args.root)
        if not root.exists():
            raise InputLaw(f"root does not exist: {root}")
        if not root.is_dir():
            raise InputLaw(f"root is not a directory: {root}")
        files = collect_css(root, args.exclude)
        if not files:
            raise InputLaw(f"no stylesheets under {root}")
        sheets: List[SheetResult] = []
        for p in files:
            try:
                text = p.read_text(encoding="utf-8", errors="replace")
            except OSError as exc:
                raise InputLaw(f"unreadable {p}: {exc}")
            hit = sfw_hit(text)
            if hit:
                raise SfwLaw(f"{hit!r} in {p}")
            sheets.append(audit_sheet(p, text, args.strict_ui))
    except InputLaw as exc:
        print(f"input law: {exc}", file=sys.stderr)
        return 2
    except SfwLaw as exc:
        print(f"SFW fail-closed: {exc}. Nothing written.", file=sys.stderr)
        return 3
    except ParseLaw as exc:
        print(f"parse law: {exc}", file=sys.stderr)
        return 2

    payload = build_payload(root, sheets, args.strict_ui)
    blob = json.dumps(payload, indent=1, sort_keys=True) + "\n"
    md = render_md(payload)
    gate = sfw_hit(md) or sfw_hit(blob)
    if gate:
        print(f"SFW fail-closed: banned token {gate!r} in report text. "
              "Nothing written.", file=sys.stderr)
        return 3
    rc = 1 if payload["census"]["errors"] else 0
    try:
        if args.json_out:
            Path(args.json_out).parent.mkdir(parents=True, exist_ok=True)
            Path(args.json_out).write_text(blob, encoding="utf-8")
        if args.md_out:
            Path(args.md_out).parent.mkdir(parents=True, exist_ok=True)
            Path(args.md_out).write_text(md, encoding="utf-8")
    except OSError as exc:
        print(f"io fault: {exc}", file=sys.stderr)
        return 2
    if args.json:
        sys.stdout.write(blob)
    elif not args.quiet:
        c = payload["census"]
        print(f"dark-contrast-tokens: {c['files']} sheets, "
              f"{c['tokens_measured']} tokens over {c['pairs']} pairs, "
              f"{c['unresolved']} unresolved, {c['errors']} errors, "
              f"{c['advisories']} advisories, rc {rc}")
    return rc


if __name__ == "__main__":
    sys.exit(main())
