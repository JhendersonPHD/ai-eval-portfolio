#!/usr/bin/env python3
"""typography_scale_lineheight_sc_cli.py — W343 (mm2): the site's own
font-size ladder against a modular ratio, and leading against SC 1.4.12.

Schema: l3-portfolio/css-typography-scale-lineheight/v1. Pure stdlib,
offline, read-only except --json-out/--md-out.

WHY THIS IS NOT ANOTHER COPY (census measured 2026-12-28 before writing)
------------------------------------------------------------------------
  css_var_typo_pair_cli.py       (W328) joins a dead custom property to the
      misspelled var() that killed it; never computes a size or a ratio.
  ui_contrast_fontsize_audit.py  (W112) reads EXPORTED TOKEN JSON with one
      14px floor; never touches a CSS rule, never sees a ladder.
  mobile_card_clamp_budget_cli.py (W228) budgets -webkit-line-clamp 2-line
      card text — line-clamp, not fluid font-size clamp().
  check_mobile_390.py / css_button_touch_size_cli.py — viewport/touch, not
      type scale.
Nothing on this tree answers: does the site actually HAVE a modular scale,
at what ratio, and which declared size sits off-grid? Nothing grades a
declared line-height against the 1.5 leading that SC 1.4.12's text-spacing
override tests demand, nor flags a clamp() whose minimum is locked to px
(user bumps their font size, the floor does not move — the SC 1.4.4
resize-lock), nor a vw-only font-size that ignores user settings entirely.
This CLI parses rules that TYPE (font-size / line-height, through
var(--token, fallback) against per-theme token maps from :root /
[data-theme=X] / prefers-color-scheme blocks), normalises every unit to px
(rem/em honour the theme's own root font-size), fits the ladder to the
nearest classical ratio and reports the off-grid steps, per theme.

LAWS
  T1 scale_step_off_ratio     (error)    consecutive ladder steps whose
       ratio deviates from the fitted (or --ratio given) common ratio by
       more than --tolerance.
  T2 body_leading_below_1_5   (error)    a rule's own line-height < 1.5x its
       own font-size at body scale (<24px) — SC 1.4.12 leading bar as a
       static-default read: text below the override floor is where the
       text-spacing bookmarklet test starts clipping.
  T4 resize_lock_clamp_min    (error)    font-size clamp() whose MINIMUM is
       px/vw, not rem/em — 200% user resize (SC 1.4.4) cannot lift the
       floor.
  T5 resize_lock_vw_only      (error)    font-size in vw with no rem/em
       anywhere — size tracks viewport, ignores user font settings.
  T3 display_leading_loose    (advisory) >=24px display type with leading
       >1.5 (multi-line headings read tight: 1.0-1.3 practice).
  A1 absolute_line_height     (advisory) line-height in px/em rather than
       unitless/% — px/em computes once per rule and inherits the fixed
       value; children with different sizes mis-space (MDN unitless).
CENSUS (counted, never convicted): calc() sizes, unresolved var(),
keyword sizes mapped to px, fluid clamps graded at their minimum bound,
rules without own font-size so px leading cannot be normalised, root
font-size source (theme-declared vs 16px browser default).

SIMPLIFICATIONS (disclosed): em/% font-size resolves against the theme's
root size, not the true parent chain; clamp() participates in the ladder
at its MINIMUM bound; the ladder is per-theme, not per-component;
font shorthand is read for a leading size token only.

Grounding (retrieved 2026-12-28):
  w3.org/WAI/WCAG21/Understanding/text-spacing.html  SC 1.4.12 override:
      line height >=1.5x font-size, paragraph spacing >=2x.
  w3.org/TR/WCAG22  SC 1.4.4 resize text to 200% without loss.
  accessibility.build/wcag/1-4-12  four spacing metrics; fixed-height
      containers are what clip when spacing grows.
  developer.mozilla.org line-height  unitless vs px/em inheritance.
  typographymaster.com/tools/type-scale; davemi.com modular scale
      1.25 major third / 1.333 perfect fourth / 1.618 golden.
  peterfreedman.com/universal-web/line-height  headings 1.1-1.25.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

VERSION = "1.0.0"
SCHEMA = "l3-portfolio/css-typography-scale-lineheight/v1"
TOOL = "typography_scale_lineheight_sc_cli.py"

PROTECTED_PREFIXES = (Path("/home/jonathon/ZWork"), Path("/home/jonathon/Probate"),
                      Path("/mnt/backup"))
LAN_RE = re.compile(
    r"(?<![\d.])(?:10(?:\.\d{1,3}){3}|192\.168(?:\.\d{1,3}){2}"
    r"|172\.(?:1[6-9]|2\d|3[01])(?:\.\d{1,3}){2})(?![\d.])")

CSS_EXT = (".css",)
HTML_EXT = (".html", ".htm")
SUPPORTED_EXT = CSS_EXT + HTML_EXT

LEAD_MIN = 1.5
DISPLAY_PX = 24.0
DEFAULT_RATIO_TOL = 0.06
CLASSICAL = [1.125, 1.2, 1.25, 1.333, 1.414, 1.5, 1.618, 1.75, 2.0]
ROOT_DEFAULT = 16.0

FONT_KW = {"xx-small": 9.0, "x-small": 10.0, "small": 13.33,
           "medium": 16.0, "large": 18.0, "x-large": 24.0, "xx-large": 32.0,
           "smaller": None, "larger": None}

BLOCK_COMMENT_RE = re.compile(r"/\*.*?\*/", re.S)
HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
STYLE_BLOCK_RE = re.compile(r"<style\b[^>]*>(.*?)</style>", re.I | re.S)
INLINE_STYLE_RE = re.compile(r"\bstyle\s*=\s*([\"'])(.*?)\1", re.I | re.S)
ATK_THEME_RE = re.compile(r"data-theme\s*=\s*[\"']?([\w-]+)", re.I)
PCS_RE = re.compile(r"prefers-color-scheme\s*:\s*(dark|light)", re.I)
ROOTISH = {":root", "html", "body", "html, body", "body, html"}
VAR_RE = re.compile(r"\bvar\(\s*(--[\w-]+)\s*(?:,\s*([^()]+(?:\([^()]*\)[^()]*)*))?\s*\)")
CLAMP_RE = re.compile(r"^clamp\((.*)\)$", re.I)
MINMAX_RE = re.compile(r"^(?:min|max)\((.*)\)$", re.I)
NUM_UNIT_RE = re.compile(r"^([+-]?(?:\d+\.?\d*|\.\d+))\s*(rem|em|px|pt|pc|%|vw|vh|vmin|vmax|ch|ex|lh|cap|rpx)?$", re.I)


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


def split_args(inner: str) -> List[str]:
    """Split at top-level commas (paren-depth aware)."""
    parts: List[str] = []
    depth = 0
    buf = ""
    for ch in inner:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append(buf.strip())
            buf = ""
            continue
        buf += ch
    if buf.strip():
        parts.append(buf.strip())
    return parts


class Rule:
    __slots__ = ("sel", "decls", "line", "media")

    def __init__(self, sel: str, decls: List[Tuple[str, str]], line: int,
                 media: Optional[str]):
        self.sel = sel
        self.decls = decls
        self.line = line
        self.media = media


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


def rules_from_css(text: str, line_base: int) -> List[Rule]:
    out: List[Rule] = []

    def walk(src: str, media: Optional[str], off: int = 0) -> None:
        i = 0
        while True:
            brace = src.find("{", i)
            if brace < 0:
                return
            close = match_brace(src, brace)
            if close is None:
                return
            head = src[i:brace].strip()
            line = line_base + off + src[:brace].count("\n")
            hm = re.match(r"@([\w-]+)", head)
            if hm and hm.group(1).lower() == "media":
                pm = PCS_RE.search(head)
                ctx = pm.group(1).lower() if pm else "other"
                if media in ("dark", "light") and ctx in ("dark", "light"):
                    ctx = media
                walk(src[brace + 1:close], ctx, line - line_base)
            elif hm and hm.group(1).lower() in ("supports", "scope",
                                               "container"):
                walk(src[brace + 1:close], media, line - line_base)
            elif hm:
                pass  # at-rule with non-style body: not a type rule site
            else:
                if head:
                    out.append(Rule(head,
                                    split_decl_body(src[brace + 1:close]),
                                    line, media))
            i = close + 1

    walk(text, None)
    return out


def build_themes(rules: Sequence[Rule]) -> Dict[str, Dict[str, str]]:
    themes: Dict[str, Dict[str, str]] = {"default": {}}
    for r in rules:
        tokens = {k: v for k, v in r.decls if k.startswith("--")}
        if not tokens:
            continue
        low = r.sel.lower()
        m = ATK_THEME_RE.search(low)
        if m and "data-theme" in low:
            themes.setdefault(m.group(1), {}).update(tokens)
        elif r.media in ("dark", "light") and low in ROOTISH:
            themes.setdefault(f"media-{r.media}", {}).update(tokens)
        elif low in ROOTISH and r.media is None:
            themes["default"].update(tokens)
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
        return [m.group(1)] if m.group(1) in themes else []
    if media in ("dark", "light"):
        return [f"media-{media}"]
    return list(themes)


def resolve_value(value: str, theme: Dict[str, str],
                  stats: Dict[str, int], depth: int = 0) -> Optional[str]:
    if depth > 4:
        stats["var_unresolved"] += 1
        return None
    m = VAR_RE.search(value)
    if not m:
        return value
    name, fb = m.group(1), m.group(2)
    if name in theme:
        merged = value[:m.start()] + " " + theme[name] + " " + value[m.end():]
        return resolve_value(merged, theme, stats, depth + 1)
    if fb is not None:
        stats["var_fallback_used"] += 1
        merged = value[:m.start()] + " " + fb + " " + value[m.end():]
        return resolve_value(merged, theme, stats, depth + 1)
    stats["var_unresolved"] += 1
    return None


# ---- length -> px --------------------------------------------------------

class PxEval:
    """px value plus the unit facts the resize laws need."""
    __slots__ = ("px", "rel_units", "vw_units", "fluid")

    def __init__(self, px: float, rel: bool, vw: bool, fluid: bool):
        self.px = px
        self.rel_units = rel      # rem/em anywhere in the value
        self.vw_units = vw        # vw/vh/vmin/vmax anywhere
        self.fluid = fluid        # clamp/min/max participated


def length_px(tok: str, root_px: float,
              own_px: Optional[float]) -> Optional[PxEval]:
    tok = tok.strip()
    m = NUM_UNIT_RE.match(tok)
    if not m:
        return None
    n = float(m.group(1))
    u = (m.group(2) or "px").lower()
    rel = False
    vw = False
    if u == "rem":
        rel = True
        px = n * root_px
    elif u == "em":
        rel = True
        px = n * (own_px if own_px is not None else root_px)
    elif u == "lh":
        px = n * (own_px if own_px is not None else root_px)
    elif u in ("vw", "vh", "vmin", "vmax"):
        vw = True
        px = n / 100.0 * 1366.0  # nominal desktop viewport for px estimate
    elif u == "pt":
        px = n * 96.0 / 72.0
    elif u == "pc":
        px = n * 16.0
    elif u == "%":
        px = n / 100.0 * (own_px if own_px is not None else root_px)
    elif u == "ch":
        px = n * 8.0
    elif u == "ex":
        px = n * 8.0
    else:
        px = n
    return PxEval(px, rel, vw, False)


def size_px(value: str, root_px: float, own_px: Optional[float],
            stats: Dict[str, int]) -> Optional[PxEval]:
    """font-size value -> PxEval; clamp() grades at its MINIMUM bound."""
    v = value.strip().lower()
    if v in FONT_KW:
        kwv = FONT_KW[v]
        if kwv is None:
            stats["kw_relative_skipped"] += 1
            return None
        stats["keyword_sizes"] += 1
        return PxEval(kwv, False, False, False)
    cm = CLAMP_RE.match(v) or MINMAX_RE.match(v)
    if cm:
        args = split_args(cm.group(1))
        subs = [size_px(a, root_px, own_px, stats) for a in args]
        subs = [s for s in subs if s is not None]
        if not subs:
            stats["calc_skipped"] += 1
            return None
        base = min(subs, key=lambda s: s.px)
        return PxEval(base.px, any(s.rel_units for s in subs),
                      any(s.vw_units for s in subs), True)
    if v.startswith("calc(") or "calc(" in v:
        stats["calc_skipped"] += 1
        return None
    out = length_px(v, root_px, own_px)
    if out is None:
        stats["size_unparsed"] += 1
    return out


def line_height(value: str, own_px: Optional[float], root_px: float,
                stats: Dict[str, int]) -> Optional[float]:
    """line-height -> ratio. None when unnormalisable (no own size to
    divide a px leading by) — counted, never guessed."""
    v = value.strip().lower()
    if v in ("normal", "inherit", "unset", "initial", "revert"):
        stats["lineheight_normal"] += 1
        return None
    m = NUM_UNIT_RE.match(v)
    if not m:
        stats["lineheight_unparsed"] += 1
        return None
    n = float(m.group(1))
    u = (m.group(2) or "").lower()
    if u == "":
        return n
    if u == "%":
        return n / 100.0
    if u == "lh":
        return 1.0
    px = length_px(v, root_px, own_px)
    if px is None:
        stats["lineheight_unparsed"] += 1
        return None
    if own_px is None:
        stats["lineheight_no_own_size"] += 1
        return None
    return px.px / own_px


def absolute_leading(value: str) -> bool:
    m = NUM_UNIT_RE.match(value.strip().lower())
    if not m:
        return False
    return (m.group(2) or "").lower() in ("px", "em", "rem", "pt", "pc")


# ---- ladder fit ----------------------------------------------------------

def fit_ratio(sizes: Sequence[float], override: Optional[float],
              tol: float) -> Tuple[float, List[Tuple[float, float]]]:
    """Return (ratio, off_grid pairs) where each off-grid pair is
    (smaller_px, larger_px). Fits by minimising max |log-step - log(r)|."""
    pairs = list(zip(sizes, sizes[1:]))
    if override is not None:
        r = override
    else:
        cands = CLASSICAL + [
            math.exp(sum(math.log(hi / lo) for lo, hi in pairs) / len(pairs))]
        r = min(cands,
                key=lambda c: max(abs(math.log(hi / lo) - math.log(c))
                                  for lo, hi in pairs))
    off = [(lo, hi) for lo, hi in pairs
           if abs(math.log(hi / lo) - math.log(r)) > tol]
    return r, off


# ---- scanning ------------------------------------------------------------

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
        if any(p in ("font-size", "line-height") for p, _ in decls):
            inline.append(Rule("[inline]", decls, line, None))
    return rules, inline


TYPE_PROPS = ("font-size", "line-height", "font")

FONT_PAIR_RE = re.compile(
    r"(?<![\w.+-])([+-]?(?:\d+\.?\d*|\.\d+)(?:rem|em|px|pt|pc|%))\s*/\s*"
    r"([+-]?(?:\d+\.?\d*|\.\d+)(?:rem|em|px|pt|pc|%)?)")
FONT_LEN_RE = re.compile(
    r"(?<![\w.+-])([+-]?(?:\d+\.?\d*|\.\d+)(?:rem|em|px|pt|pc))")


def type_decls(r: Rule) -> Dict[str, str]:
    """font-size / line-height / font shorthand -> property map. The
    shorthand is read for BOTH size and its /leading (only when the
    property-level line-height is absent), never the family list."""
    out: Dict[str, str] = {}
    for p, v in r.decls:
        if p == "font":
            pm = FONT_PAIR_RE.search(v)
            if pm and "font-size" not in out:
                out["font-size"] = pm.group(1)
                out.setdefault("line-height", pm.group(2))
            else:
                lm = FONT_LEN_RE.search(v)
                if lm and "font-size" not in out:
                    out["font-size"] = lm.group(1)
        elif p in TYPE_PROPS:
            out.setdefault(p, v)
    return out


def analyze(roots: Sequence[Path], files: Sequence[Path],
            opts: argparse.Namespace) -> Dict[str, Any]:
    stats = {"files": 0, "rules": 0, "type_rules": 0, "sizes_graded": 0,
             "lineheights_graded": 0, "clamp_sizes": 0, "vw_only": 0,
             "calc_skipped": 0, "size_unparsed": 0, "keyword_sizes": 0,
             "kw_relative_skipped": 0, "var_unresolved": 0,
             "var_fallback_used": 0, "lineheight_normal": 0,
             "lineheight_unparsed": 0, "lineheight_no_own_size": 0,
             "root_from_theme": 0, "root_default_16": 0}
    findings: List[Dict[str, Any]] = []
    seen: set = set()
    theme_names: set = set()
    ladders: Dict[str, Dict[str, Any]] = {}

    def add(f: Dict[str, Any]) -> None:
        k = (f["law"], f["file"], f["line"], f["theme"], f.get("value", ""))
        if k in seen:
            return
        seen.add(k)
        findings.append(f)

    all_file_rules: List[Tuple[Path, Dict[str, Dict[str, str]], List[Rule],
                              List[Rule]]] = []
    for path in collect_files(roots, files):
        stats["files"] += 1
        rules, inline = file_rules(path)
        themes = build_themes(rules)
        if opts.theme:
            themes = ({k: v for k, v in themes.items() if k == opts.theme}
                      or {opts.theme: {}})
        theme_names.update(themes)
        all_file_rules.append((path, themes, rules, inline))
        # root font-size per theme: last html/:root font-size visible there
        for tn, tmap in themes.items():
            root = None
            for r in rules:
                if r.sel.lower() in ROOTISH and "font-size" in type_decls(r):
                    if tn in themes_for_rule(r.sel, r.media, themes):
                        ev = size_px(
                            resolve_value(type_decls(r)["font-size"],
                                          tmap, stats) or "",
                            ROOT_DEFAULT, None, stats)
                        if ev:
                            root = ev.px
            if root is None:
                stats["root_default_16"] += 1
                root = ROOT_DEFAULT
            else:
                stats["root_from_theme"] += 1
            tmap["__root_px__"] = str(root)

    for path, themes, rules, inline in all_file_rules:
        key = str(path)
        ladder_px: Dict[str, set] = {tn: set() for tn in themes}
        for r in rules + inline:
            stats["rules"] += 1
            td = type_decls(r)
            if "font-size" not in td and "line-height" not in td:
                continue
            stats["type_rules"] += 1
            for tn in (list(themes) if r.sel == "[inline]"
                       else themes_for_rule(r.sel, r.media, themes)):
                if tn not in themes:
                    continue
                tmap = themes[tn]
                root_px = float(tmap.get("__root_px__", ROOT_DEFAULT))
                own_px: Optional[float] = None
                fs_raw = td.get("font-size")
                if fs_raw:
                    resolved = resolve_value(fs_raw, tmap, stats)
                    if resolved:
                        ev = size_px(resolved, root_px, None, stats)
                        if ev:
                            own_px = ev.px
                            stats["sizes_graded"] += 1
                            ladder_px[tn].add(round(ev.px, 1))
                            if ev.fluid:
                                stats["clamp_sizes"] += 1
                                if not ev.rel_units:
                                    add({"law": "T4", "sc": "1.4.4",
                                         "severity": "error", "file": key,
                                         "line": r.line,
                                         "selector": r.sel[:70], "theme": tn,
                                         "value": fs_raw[:60],
                                         "detail": (f"clamp floor is "
                                                    f"{'vw' if ev.vw_units else 'px'}"
                                                    " — user resize cannot "
                                                    "lift the minimum")})
                            elif ev.vw_units:
                                stats["vw_only"] += 1
                                add({"law": "T5", "sc": "1.4.4",
                                     "severity": "error", "file": key,
                                     "line": r.line,
                                     "selector": r.sel[:70], "theme": tn,
                                     "value": fs_raw[:60],
                                     "detail": "font-size tracks viewport "
                                               "only; ignores user font "
                                               "settings"})
                lh_raw = td.get("line-height")
                if lh_raw:
                    resolved_l = resolve_value(lh_raw, tmap, stats)
                    if resolved_l:
                        ratio = line_height(resolved_l, own_px, root_px,
                                            stats)
                        if ratio is not None:
                            stats["lineheights_graded"] += 1
                            if own_px is not None and own_px < DISPLAY_PX \
                                    and ratio < LEAD_MIN:
                                add({"law": "T2", "sc": "1.4.12",
                                     "severity": "error", "file": key,
                                     "line": r.line,
                                     "selector": r.sel[:70], "theme": tn,
                                     "value": f"lh {ratio:.2f} @ {own_px:.1f}px",
                                     "detail": f"leading {ratio:.2f} below "
                                               f"1.5 override floor"})
                            if own_px is not None and own_px >= DISPLAY_PX \
                                    and ratio > LEAD_MIN:
                                add({"law": "T3", "sc": "practice",
                                     "severity": "advisory", "file": key,
                                     "line": r.line,
                                     "selector": r.sel[:70], "theme": tn,
                                     "value": f"lh {ratio:.2f} @ {own_px:.1f}px",
                                     "detail": "display type reads tight "
                                               "(1.0-1.3); leading loose"})
                            if absolute_leading(resolved_l):
                                add({"law": "A1", "sc": "MDN",
                                     "severity": "advisory", "file": key,
                                     "line": r.line,
                                     "selector": r.sel[:70], "theme": tn,
                                     "value": lh_raw[:60],
                                     "detail": "absolute line-height "
                                               "inherits a fixed value — "
                                               "unitless scales per child"})
        for tn, vals in ladder_px.items():
            sizes = sorted(vals)
            if len(sizes) < 3:
                continue
            r_fit, off = fit_ratio(sizes, opts.ratio, opts.tolerance)
            ladders[tn] = ladders.get(tn, {})
            ladders[tn] = {"ratio": round(r_fit, 4),
                           "steps": len(sizes),
                           "sizes": [round(s, 1) for s in sizes][:24],
                           "off_grid": len(off)}
            for lo, hi in off:
                add({"law": "T1", "sc": "scale", "severity": "error",
                     "file": key, "line": 0, "selector":
                     f"ladder {lo}px -> {hi}px", "theme": tn,
                     "value": f"{hi / lo:.3f}",
                     "detail": f"step off fitted ratio {r_fit:.3f} "
                               f"(tol {opts.tolerance})"})

    errors = sum(1 for f in findings if f["severity"] == "error")
    advisories = len(findings) - errors
    graded = stats["sizes_graded"] + stats["lineheights_graded"]
    if graded == 0:
        raise InputLaw("zero gradable sizes or leadings (vacuous is never 0)")
    findings.sort(key=lambda f: (f["severity"] != "error", f["law"],
                                 f["file"], f["line"]))
    lawmix: Dict[str, int] = {}
    for f in findings:
        lawmix[f["law"]] = lawmix.get(f["law"], 0) + 1
    return {"schema": SCHEMA, "version": VERSION,
            "counts": {"errors": errors, "advisories": advisories},
            "census": stats, "themes": sorted(theme_names),
            "ladders": ladders, "law_mix": lawmix,
            "findings": findings[:opts.max_examples],
            "findings_total": len(findings)}


def render_md(rep: Dict[str, Any]) -> str:
    c = rep["counts"]
    z = rep["census"]
    lines = [
        "# Typography modular-scale + line-height audit",
        "",
        f"schema `{rep['schema']}` v{rep['version']} — font-size ladders "
        "fitted to a modular ratio per theme; leading graded against the "
        "SC 1.4.12 1.5 floor; clamp() floors and vw-only sizes graded "
        "against SC 1.4.4 user-resize.",
        "",
        f"**{c['errors']} errors / {c['advisories']} advisories** "
        f"(of {rep['findings_total']}); {z['files']} files, "
        f"{z['type_rules']} type rules, {z['sizes_graded']} sizes + "
        f"{z['lineheights_graded']} leadings graded.",
        "",
    ]
    for tn, lad in sorted(rep["ladders"].items()):
        lines.append(f"- ladder **{tn}**: ratio {lad['ratio']} over "
                     f"{lad['steps']} steps, {lad['off_grid']} off-grid; "
                     f"sizes {lad['sizes'][:12]}")
    lines += [
        "",
        f"Law mix: {json.dumps(rep['law_mix'], sort_keys=True)}.",
        "",
        f"Counted not convicted: {z['calc_skipped']} calc(), "
        f"{z['size_unparsed']} unparsed sizes, {z['var_unresolved']} "
        f"unresolved var(), {z['lineheight_no_own_size']} leadings without "
        f"an own font-size, {z['lineheight_normal']} explicit normal.",
        "",
        "| law | SC | sev | file:line | theme | where | value | detail |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for f in rep["findings"]:
        lines.append(
            f"| {f['law']} | {f['sc']} | {f['severity']} | "
            f"`{Path(f['file']).name}:{f['line']}` | {f['theme']} | "
            f"{f['selector'][:40]} | `{f['value'][:40]}` | "
            f"{f['detail'][:56]} |")
    lines.append("")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog=TOOL,
        description="modular-scale + line-height rule-site audit (W343)")
    ap.add_argument("--root", action="append", default=[],
                    help="directory to scan (.css/.html, recursive)")
    ap.add_argument("--file", action="append", default=[])
    ap.add_argument("--theme", type=str, default=None,
                    help="grade only this theme name")
    ap.add_argument("--ratio", type=float, default=None,
                    help="force the common ratio instead of fitting")
    ap.add_argument("--tolerance", type=float, default=DEFAULT_RATIO_TOL,
                    help="max |log(step)-log(ratio)| before off-grid")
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
    if opts.tolerance <= 0 or opts.tolerance >= 1:
        print(f"{TOOL}: --tolerance must be in (0,1)", file=sys.stderr)
        return 2
    if opts.ratio is not None and not (1.01 <= opts.ratio <= 3.0):
        print(f"{TOOL}: --ratio must be in [1.01, 3.0]", file=sys.stderr)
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
          f"{rep['census']['sizes_graded']} sizes + "
          f"{rep['census']['lineheights_graded']} leadings graded")
    shown = 0
    for r in rep["findings"]:
        if opts.strict_advisories or r["severity"] == "error":
            print(f"  {r['law']} SC{r['sc']} {Path(r['file']).name}:"
                  f"{r['line']} [{r['theme']}] {r['selector'][:44]} "
                  f"{r['value'][:36]}")
            shown += 1
            if shown >= opts.max_examples:
                break
    hard = c["errors"] > 0 or (opts.strict_advisories and c["advisories"] > 0)
    return 1 if hard else 0


if __name__ == "__main__":
    sys.exit(main())
