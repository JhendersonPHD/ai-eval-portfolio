#!/usr/bin/env python3
"""palette_mix_contrast_cli.py — Wave 359 (mm2): color-mix() palette contrast.

Pure stdlib, fully offline, no clock, byte-deterministic. Walks CSS files and
<style> blocks in HTML, finds every ``color-mix()`` in a painted value
(background/border/fill/color declarations AND custom-property definitions),
EVALUATES each mix, groups results into palette FAMILIES (same operand
anchors, different percentages) and grades the palette that comes out.
Corpus census 2026-12-29: the site has 136 color-mix sites and ZERO of them
sit in a custom-property definition — a token-only walker is vacuous on every
real file, so the walker scans declarations and keeps the selector/property
as context.

Collision map read in source 2026-12-29 (unowned axis):
  W312 wcag_palette_contrast_cli — token-JSON matrix, zero color-mix mentions.
  W471 design_token_contrast_pairs_cli — evaluates color-mix but srgb-only on
    a token-MAP contract: no CSS walk, no families, no wash/canvas axis.
  W108 check_color_token_contrast — REFUSES color-mix.
  W342 css_contrast_rule_site_sc — painted fg-vs-bg rule pairs per SC band;
      never compares a derivation against its OWN base or grades a ladder.
  W358 focus_ring_contrast — focus-ring geometry, zero color-mix mentions.
  tools/check_css_contrast_pairs — markdown pair manifests, no ladders.
Unowned: what a file's color-mix families BECOME — adjacent rungs (and the
base itself) collapsing indistinguishably, transparency washes that paint
nothing on the canvas.

The math: WCAG relative luminance with the May-2021 errata breakpoint 0.04045
(w3.org/WAI/WCAG22/Understanding/relative-luminance.html). color-mix()
semantics per CSS Color 5 (developer.mozilla.org/en-US/docs/Web/CSS/color_value/
color-mix, retrieved 2026-12-29): both percentages omitted -> 50/50; one
omitted -> complement; both zero -> transparent; p1+p2>100 -> renormalise;
p1+p2<100 -> weights stay, missing weight is transparency, so result alpha =
a1*p1 + a2*p2 (premultiplied interpolation, pinned by tests). Only `in srgb`
is evaluated; no `in` clause means oklab default -> A1, never a silent sRGB
approximation. Colour lists, currentColor, unresolved tokens -> A1.

Laws. Errors:
  K1 rung_pair_below_bar   adjacent rungs in one family less than
     --min-distinguish apart: a state repaint with the neighbour paints
     nothing perceptible.
  K2 derivative_collapses_on_base   a family member is less than
     --min-distinguish from the FULL-STRENGTH base of its first operand
     (the 98%-accent "hover" that renders identical to the rest state).
     No incumbent compares a mix against its own progenitor; W342 grades
     pairs against surfaces, not against the token the mix derives from.
  K3 wash_invisible        a transparent wash composited over the canvas
     measures under --min-wash — it paints nothing a human can see.
Advisories:
  A1 mix_unmeasurable      space/list/currentColor/token/depth — no claim,
     reason carried.
  A2 wash_below_min_alpha  composited wash alpha under --min-alpha.
  A3 canvas_assumed        washes graded against --canvas because the file
     declared no single unambiguous canvas colour (once per run).
  A4 family_below_3_rungs  two-rung family; K1 still fires but a pair may be
     a one-off hover, not a palette.

Exit: 0 clean/advisory-only | 1 any K error (any advisory under --strict)
| 2 input law (no paths, bad extension, unreadable, vacuous run, knob out of
domain) | 3 boundary law (protected path arg, raw LAN IP in an arg, banned
explicit vocabulary in an arg path or scanned content — never echoed).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

TOOL = "palette_mix_contrast_cli"
VERSION = "1.0.0"
SCHEMA = "l3-portfolio/palette-mix-contrast/v1"
SOURCES = (
    "w3.org/WAI/WCAG22/Understanding/contrast-minimum.html",
    "w3.org/WAI/WCAG22/Understanding/non-text-contrast.html",
    "w3.org/WAI/WCAG22/Understanding/relative-luminance.html",
    "w3.org/TR/css-color-5/",
    "developer.mozilla.org/en-US/docs/Web/CSS/color_value/color-mix",
)

PROTECTED = ("/home/jonathon/ZWork", "/home/jonathon/Probate", "/mnt/backup")
BANNED_SFW_TOKENS = frozenset({
    "erotic", "porn", "porno", "pornographic", "nudity", "nude", "nudes",
    "naked", "orgasm", "orgasms", "masturbation", "masturbating",
    "intercourse", "genitalia", "penis", "vulva", "vagina", "breasts",
    "nipple", "nipples", "anal", "fetish", "bondage", "lewd",
})
_WORD_RE = re.compile(r"[a-z]+")
_LAN_RE = re.compile(
    r"(?<![\d.])(?:"
    r"10(?:\.\d{1,3}){3}"
    r"|192\.168(?:\.\d{1,3}){2}"
    r"|172\.(?:1[6-9]|2\d|3[01])(?:\.\d{1,3}){2}"
    r")(?!\.?\d)")

COMMENT_RE = re.compile(r"/\*.*?\*/", re.DOTALL)
STYLE_BLOCK_RE = re.compile(r"<style\b[^>]*>(.*?)</style>", re.DOTALL | re.IGNORECASE)
TOKEN_DEF_RE = re.compile(r"(--[A-Za-z0-9_-]+)\s*:\s*([^;{}]+)")
VAR_RE = re.compile(r"^var\(\s*(--[\w-]+)\s*(?:,\s*(.+))?\)$", re.DOTALL)
HEX_RE = re.compile(r"^#([0-9a-fA-F]{3,4}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")
RGB_FN_RE = re.compile(r"^rgba?\((.*)\)$", re.IGNORECASE | re.DOTALL)
MIX_FN_RE = re.compile(r"^color-mix\((.*)\)$", re.IGNORECASE | re.DOTALL)
PCT_RE = re.compile(r"^-?\d*\.?\d+%$")
NUM_RE = re.compile(r"^-?\d*\.?\d+$")

NAMED = {
    "black": "#000000", "white": "#ffffff", "red": "#ff0000", "lime": "#00ff00",
    "blue": "#0000ff", "yellow": "#ffff00", "cyan": "#00ffff",
    "magenta": "#ff00ff", "silver": "#c0c0c0", "gray": "#808080",
    "grey": "#808080", "maroon": "#800000", "olive": "#808000",
    "green": "#008000", "purple": "#800080", "teal": "#008080",
    "navy": "#000080", "orange": "#ffa500", "rebeccapurple": "#663399",
    "transparent": "#00000000",
}
_SURFACEISH = re.compile(
    r"(?:^|-)(?:bg|panel|surface|canvas|base|fill|card|paper|back)(?:$|-)", re.I)

RGBA = Tuple[float, float, float, float]
_MAX_DEPTH = 24


class InputLaw(Exception):
    """rc 2."""


class BoundaryLaw(Exception):
    """rc 3 — protected tree / LAN literal / banned vocabulary."""


class Unmeasurable(Exception):
    """A1 — this mix makes no contrast claim, and says why."""


# ---------------------------------------------------------------- colour math
def hex_to_rgba(h: str) -> RGBA:
    h = h[1:]
    if len(h) in (3, 4):
        h = "".join(c * 2 for c in h)
    r, g, b = (int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    a = int(h[6:8], 16) / 255.0 if len(h) == 8 else 1.0
    return (r, g, b, a)


def linear(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def rel_lum(rgb: Sequence[float]) -> float:
    r, g, b = (linear(max(0.0, min(1.0, c))) for c in rgb[:3])
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: Sequence[float], b: Sequence[float]) -> float:
    la, lb = rel_lum(a), rel_lum(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def over(fg: Sequence[float], bg: Sequence[float]) -> RGBA:
    """Source-over composite of fg onto opaque bg; result alpha 1."""
    a = fg[3]
    return (fg[0] * a + bg[0] * (1.0 - a),
            fg[1] * a + bg[1] * (1.0 - a),
            fg[2] * a + bg[2] * (1.0 - a), 1.0)


def _num(tok: str) -> Optional[float]:
    t = tok.strip()
    m = NUM_RE.match(t)
    return float(m.group(0)) if m else None


def _chan(tok: str) -> Optional[float]:
    t = tok.strip()
    if t.endswith("%"):
        v = _num(t[:-1])
        return None if v is None else max(0.0, min(1.0, v / 100.0))
    v = _num(t)
    return None if v is None else max(0.0, min(1.0, v / 255.0))


def _alpha(tok: str) -> Optional[float]:
    t = tok.strip()
    if t.endswith("%"):
        v = _num(t[:-1])
        return None if v is None else max(0.0, min(1.0, v / 100.0))
    v = _num(t)
    return None if v is None else max(0.0, min(1.0, v))


def parse_plain(text: str) -> Optional[RGBA]:
    """Hex / rgb[a]() / named colour. None when the text is not plain."""
    t = " ".join(text.split()).strip().rstrip(";").strip().lower()
    if HEX_RE.match(t):
        return hex_to_rgba(t)
    if t in NAMED:
        return hex_to_rgba(NAMED[t])
    m = RGB_FN_RE.match(t)
    if m:
        body = m.group(1)
        a = 1.0
        if "/" in body:
            body, _, atok = body.partition("/")
            a = _alpha(atok)  # type: ignore[assignment]
        elif "," in body:
            parts = body.split(",")
            if len(parts) == 4:
                a = _alpha(parts[3])  # type: ignore[assignment]
                body = ",".join(parts[:3])
            elif len(parts) != 3:
                return None
        vals = [x for x in body.replace(",", " ").split()]
        if len(vals) != 3 or a is None:
            return None
        rgb = [_chan(v) for v in vals]
        if any(v is None for v in rgb):
            return None
        return (rgb[0], rgb[1], rgb[2], a)
    return None


# ------------------------------------------------------------ CSS walking
def strip_comments(text: str) -> str:
    """Blank out /* ... */ but keep newlines so line numbers stay true."""
    return COMMENT_RE.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), text)


def css_sources(paths: List[str]) -> List[Tuple[str, str, int]]:
    """(label, css_text, line_base) per stylesheet and per <style> block."""
    out: List[Tuple[str, str, int]] = []
    for p in paths:
        try:
            raw = Path(p).read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            raise InputLaw(f"cannot read {p}: {exc.strerror or exc}")
        if p.lower().endswith((".html", ".htm")):
            scrub = strip_comments(raw)
            for m in STYLE_BLOCK_RE.finditer(scrub):
                base = scrub[:m.start(1)].count("\n") + 1
                out.append((p, m.group(1), base))
        else:
            out.append((p, strip_comments(raw), 1))
    return out


THEME_SEL_RE = re.compile(r"\[data-theme\s*=\s*(['\"]?)([a-z][a-z0-9_-]*)\1\]",
                          re.I)


def token_tables(text: str) -> Dict[str, Dict[str, Optional[str]]]:
    """Custom-property tables keyed by theme. Declarations in a
    ``[data-theme=x]`` selector override the unthemed base for theme x only;
    ``:root``/``html``/``body`` blocks are the base. A name redefined with a
    different value INSIDE one layer becomes ambiguous (None) — picking
    either value would publish a number that exists in neither scope. The
    base theme is keyed ``""``; a file with no theme blocks yields just it.
    This is the whole reason the engine is non-vacuous on the corpus:
    light/dark overrides make every token ambiguous to a flat walker, which
    turned 136 real mix sites into 136 no-claims."""
    layers: Dict[str, Dict[str, Optional[str]]] = {}
    for m in TOKEN_DEF_RE.finditer(text):
        selector, _prop = decl_context(text, m.start())
        tm = THEME_SEL_RE.search(selector)
        theme = tm.group(2).lower() if tm else ""
        layer = layers.setdefault(theme, {})
        name, val = m.group(1), " ".join(m.group(2).split())
        if name in layer and layer[name] != val:
            layer[name] = None
        elif name not in layer:
            layer[name] = val
    base = layers.pop("", {})
    if not layers:
        return {"": base}
    out = {"": base}
    for theme in sorted(layers):
        merged = dict(base)
        for name, val in layers[theme].items():
            if name in merged and merged[name] is not None and \
                    val is not None and merged[name] != val:
                merged[name] = val          # themed override wins for that theme
            else:
                merged[name] = val
        out[theme] = merged
    return out


def file_canvas(toks: Dict[str, Optional[str]]) -> Optional[RGBA]:
    """The file's own canvas colour, conservatively: a token whose NAME looks
    like a surface AND that resolves to exactly one unambiguous opaque value.
    Several matching tokens disagreeing -> no claim (None)."""
    found: List[RGBA] = []
    for name, val in sorted(toks.items()):
        if not val or not _SURFACEISH.search(name):
            continue
        try:
            c = resolve_color(val, toks, 0)
        except (Unmeasurable, InputLaw):
            continue
        if c[3] == 1.0:
            found.append(c)
    if not found:
        return None
    first = found[0]
    if any(contrast(c, first) > 1.001 for c in found[1:]):
        return None
    return first


def split_top_commas(text: str) -> List[str]:
    parts: List[str] = []
    depth, cur = 0, []
    for ch in text:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    parts.append("".join(cur))
    return [p.strip() for p in parts]


def split_side(text: str) -> Tuple[str, Optional[float]]:
    """`var(--x) 12%` -> ('var(--x)', 0.12). The percentage is the last
    top-level token; nested parens keep their commas."""
    toks: List[str] = []
    depth, cur = 0, []
    for ch in text:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch.isspace() and depth == 0:
            if cur:
                toks.append("".join(cur))
                cur = []
        else:
            cur.append(ch)
    if cur:
        toks.append("".join(cur))
    if toks and PCT_RE.match(toks[-1]):
        v = _num(toks[-1][:-1])
        if v is None:
            raise Unmeasurable(f"unreadable percentage {toks[-1]}")
        if v < 0.0 or v > 100.0:
            raise Unmeasurable(f"percentage {toks[-1]} outside 0..100%")
        return " ".join(toks[:-1]), v / 100.0
    return " ".join(toks), None


def normalize_weights(p1: Optional[float], p2: Optional[float]
                      ) -> Tuple[float, float]:
    """CSS Color 5 percentage normalisation (MDN color-mix, retrieved
    2026-12-29): both omitted -> 50/50; one omitted -> complement; caller
    handles the >100% renormalisation and the <100% transparency case."""
    if p1 is None and p2 is None:
        return 0.5, 0.5
    if p1 is None:
        return 1.0 - (p2 or 0.0), (p2 or 0.0)
    if p2 is None:
        return p1, 1.0 - p1
    return p1, p2


# ------------------------------------------------------------- resolution
def anchor_of(text: str, toks: Dict[str, Optional[str]]) -> str:
    """Stable family anchor: the token name for a defined var() side, the
    normalised hex literal for a plain colour, a short tag otherwise."""
    t = " ".join(text.split()).lower()
    m = VAR_RE.match(t)
    if m and (toks.get(m.group(1)) is not None or m.group(2)):
        return m.group(1)
    plain = parse_plain(t)
    if plain is not None:
        return "#%02x%02x%02x%02x" % tuple(round(c * 255) for c in plain)
    if t == "currentcolor":
        return "currentColor"
    if t.startswith("color-mix("):
        return "nested-mix"
    return t[:32] if t else "<empty>"


def resolve_color(text: str, toks: Dict[str, Optional[str]],
                  depth: int) -> RGBA:
    v = " ".join(text.split()).strip().rstrip(";").strip().lower()
    if not v:
        raise Unmeasurable("empty colour")
    if depth > _MAX_DEPTH:
        raise Unmeasurable("var()/color-mix nesting depth guard hit")
    m = VAR_RE.match(v)
    if m:
        name, fb = m.group(1), m.group(2)
        declared = toks.get(name)
        if declared is None:
            # Undeclared or scope-ambiguous: a var() fallback is the value
            # the file paints where the token is not set, which for an
            # ambiguous alias token is the file-wide default. No fallback ->
            # no claim.
            if fb:
                return resolve_color(fb, toks, depth + 1)
            if name not in toks:
                raise Unmeasurable(f"token {name} not declared in this file")
            raise Unmeasurable(f"token {name} is theme-ambiguous")
        return resolve_color(declared, toks, depth + 1)
    if v.startswith("color-mix("):
        return evaluate_mix(v, toks, depth + 1)
    plain = parse_plain(v)
    if plain is not None:
        return plain
    if re.match(r"^(hsl|hwb|lab|lch|oklab|oklch|color|lightness|rgb)\b", v):
        head = re.split(r"[( ]", v, maxsplit=1)[0]
        if head == "rgb":
            raise Unmeasurable("rgb() needs parseable numeric channels")
        raise Unmeasurable(f"{head}() is not evaluated by this engine")
    raise Unmeasurable(f"not a resolvable colour: {v[:32]}")


def evaluate_mix(spec: str, toks: Dict[str, Optional[str]],
                 depth: int) -> RGBA:
    """Evaluate `color-mix(in srgb, A p1, B p2)` with premultiplied alpha.
    Any other space, a missing `in` clause (oklab default), or a colour list
    is Unmeasurable — never silently approximated."""
    m = MIX_FN_RE.match(spec.strip())
    if not m:
        raise Unmeasurable("unbalanced color-mix() parentheses")
    parts = split_top_commas(m.group(1))
    rest = parts
    head = parts[0].strip().lower() if parts else ""
    if head == "in" or head.startswith("in "):
        tail = head[2:].split()
        space = tail[0] if tail else ""
        if space != "srgb":
            raise Unmeasurable(
                f"mix space '{space or '?'}' is not evaluated (only in srgb)")
        if len(tail) > 1:
            if tail[1] in ("longer", "shorter", "increasing", "decreasing"):
                raise Unmeasurable("hue interpolation method is meaningless "
                                   "on srgb and signals a malformed "
                                   "declaration")
            raise Unmeasurable(f"unexpected clause '{tail[1]}' after "
                               "in srgb — not evaluated")
        rest = parts[1:]
    elif head.startswith("in-"):
        raise Unmeasurable("interpolation-rgb clause is not evaluated")
    else:
        raise Unmeasurable("no 'in <space>' clause; CSS defaults to oklab, "
                           "which this engine does not evaluate")
    if len(rest) != 2:
        raise Unmeasurable(f"{len(rest)} colour operands; only exactly 2 "
                           "are evaluated")
    ta, p1 = split_side(rest[0])
    tb, p2 = split_side(rest[1])
    p1, p2 = normalize_weights(p1, p2)
    total = p1 + p2
    if total <= 0.0:
        return (0.0, 0.0, 0.0, 0.0)      # spec: both zero -> transparent
    if total > 1.0:
        p1, p2 = p1 / total, p2 / total  # spec: renormalise
    c1 = resolve_color(ta, toks, depth + 1)
    c2 = resolve_color(tb, toks, depth + 1)
    # CSS Color 5: premultiplied componentwise. The result alpha is the
    # weighted alpha sum, so weights totalling <100% are transparency, not
    # dilution, and a transparent partner washes instead of lightening.
    alpha = c1[3] * p1 + c2[3] * p2
    if alpha <= 0.0:
        return (0.0, 0.0, 0.0, 0.0)
    chans = [(c1[i] * c1[3] * p1 + c2[i] * c2[3] * p2) / alpha
             for i in range(3)]
    return (chans[0], chans[1], chans[2], alpha)


# ------------------------------------------------------------------ audit
LAW_ORDER = {"K1": 0, "K2": 1, "K3": 2, "A1": 3, "A2": 4, "A3": 5, "A4": 6}
ERROR_LAWS = ("K1", "K2", "K3")


def _f(law: str, where: str, detail: dict) -> dict:
    return {"law": law, "where": where, "detail": detail}


def totals(findings: List[dict]) -> dict:
    return {"errors": sum(1 for f in findings if f["law"] in ERROR_LAWS),
            "advisories": sum(1 for f in findings
                              if f["law"] not in ERROR_LAWS)}


# ---------------------------------------------------------------- render
def render_markdown(doc: dict, top: int) -> str:
    t, c = doc["totals"], doc["census"]
    out = [f"# {doc['tool']} {doc['version']} — color-mix() palette contrast",
           "",
           f"- files {c['files']} | color-mix sites {c['mix_sites']} "
           f"(measurable {c['mixes_evaluated']}, A1 no-claim "
           f"{c['mixes_unmeasurable']}) | wash gradings {c['washes']}",
           f"- families {c['families']} | adjacent pairs checked "
           f"{c['family_pairs_checked']} | min rung gap "
           f"{c['rung_min_gap']} ({c['rung_min_gap_where'] or '—'})",
           f"- progenitor pairs {c['progenitor_pairs_checked']} | wash "
           f"contrasts {c['contrasts_measured']} | canvas from file "
           f"{c['canvas_from_file']} / flag {c['canvas_from_flag']}",
           f"- errors {t['errors']} | advisories {t['advisories']} | by law "
           + " ".join(f"{k}={v}" for k, v in sorted(c["by_law"].items())),
           "",
           ]
    shown = doc["findings"][:top] if top >= 0 else doc["findings"]
    if shown:
        out.append("| law | where | token/family | metric | reason |")
        out.append("| --- | --- | --- | --- | --- |")
        for f in shown:
            d = f["detail"]
            who = d.get("token", d.get("family", d.get("reason", "")[:20]))
            metric = d.get("ratio", d.get("alpha", d.get("rungs", "")))
            out.append(f"| {f['law']} | {f['where']} | {who} | {metric} "
                       f"| {d.get('reason', '')} |")
    if top > 0 and len(doc["findings"]) > top:
        out.append(f"\n_… {len(doc['findings']) - top} more_")
    out.append("")
    out.append("Sources: " + " · ".join(doc["sources"]))
    return "\n".join(out) + "\n"


def die(msg: str, rc: int = 2) -> int:
    print(f"{TOOL}: {msg}", file=sys.stderr)
    return rc


def scan_content_guard(blob: str, path: str) -> None:
    for w in _WORD_RE.findall(blob.lower()):
        if w in BANNED_SFW_TOKENS:
            raise BoundaryLaw(f"banned vocabulary in scanned content: {path}")


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    paths = list(args.paths) + list(args.file)
    if not paths:
        return die("no input files; pass .css/.html paths or --file")
    for arg in paths:
        for bad in PROTECTED:
            if bad in arg:
                return die("refusing a protected path argument", 3)
        if _LAN_RE.search(arg):
            return die("refusing an argument carrying a private LAN literal",
                       3)
        for w in _WORD_RE.findall(arg.lower()):
            if w in BANNED_SFW_TOKENS:
                return die("refusing an argument carrying banned vocabulary",
                           3)
        if not arg.lower().endswith((".css", ".html", ".htm")):
            return die("inputs must be .css, .html or .htm")
    if args.min_distinguish <= 1.0:
        return die(f"--min-distinguish must be > 1.0, got "
                   f"{args.min_distinguish}")
    if not 0.0 <= args.min_alpha <= 1.0:
        return die(f"--min-alpha must be in [0,1], got {args.min_alpha}")
    if args.min_wash <= 1.0:
        return die(f"--min-wash must be > 1.0, got {args.min_wash}")
    if args.max_findings < 0:
        return die("--max-findings must be >= 0")
    if args.top < 0:
        return die("--top must be >= 0")
    canvas = parse_plain(args.canvas)
    if canvas is None:
        return die(f"--canvas is not a hex/rgb colour: {args.canvas!r}")
    if canvas[3] < 1.0:
        return die("--canvas must be opaque")
    try:
        sources = css_sources(paths)
    except InputLaw as exc:
        return die(str(exc))
    try:
        for label, text, _base in sources:
            scan_content_guard(text, label)
    except BoundaryLaw as exc:
        return die(str(exc), 3)
    opts = {"min_distinguish": args.min_distinguish,
            "min_alpha": args.min_alpha,
            "min_wash": args.min_wash, "canvas": canvas,
            "canvas_label": args.canvas}
    try:
        findings, census = audit(sources, opts)
    except BoundaryLaw as exc:
        return die(str(exc), 3)
    if census["mix_sites"] == 0:
        return die("vacuous run: zero color-mix() call sites in "
                   f"{census['files']} file(s) — nothing to grade; not "
                   "reporting green")
    t = totals(findings)
    limited = findings
    if 0 < args.max_findings < len(findings):
        limited = findings[:args.max_findings]
        t = totals(limited) | {"errors_all": totals(findings)["errors"],
                               "advisories_all":
                                   totals(findings)["advisories"]}
    doc = {"schema": SCHEMA, "tool": TOOL, "version": VERSION,
           "inputs": sorted({s[0] for s in sources}), "knobs": {
               k: opts[k] for k in sorted(opts) if k != "canvas"},
           "census": census, "totals": t, "findings": limited,
           "sources": list(SOURCES)}
    rc = 0
    if t["errors"] or (args.strict and t["advisories"]):
        rc = 1
    blob = json.dumps(doc, sort_keys=True, separators=(",", ":"))
    if args.json_out:
        Path(args.json_out).write_text(blob + "\n", encoding="utf-8")
    if args.md_out:
        Path(args.md_out).write_text(render_markdown(doc, args.top),
                                     encoding="utf-8")
    if args.json:
        print(blob)
    elif not (args.json_out or args.md_out):
        sys.stdout.write(render_markdown(doc, args.top))
    return rc


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog=TOOL)
    p.add_argument("paths", nargs="*")
    p.add_argument("--file", action="append", default=[])
    p.add_argument("--min-distinguish", dest="min_distinguish", type=float,
                   default=1.2)
    p.add_argument("--min-alpha", dest="min_alpha", type=float, default=0.3)
    p.add_argument("--min-wash", dest="min_wash", type=float, default=1.1)
    p.add_argument("--canvas", default="#ffffff")
    p.add_argument("--top", type=int, default=40)
    p.add_argument("--max-findings", dest="max_findings", type=int, default=0)
    p.add_argument("--strict", action="store_true")
    p.add_argument("--json", action="store_true")
    p.add_argument("--json-out", dest="json_out", default=None)
    p.add_argument("--md-out", dest="md_out", default=None)
    return p




# ------------------------------------------------------------------ audit
def mix_spans(text: str) -> List[Tuple[int, int]]:
    """Balanced (start, end) for every color-mix( call."""
    out: List[Tuple[int, int]] = []
    low = text.lower()
    i = low.find("color-mix(")
    while i != -1:
        depth, j = 0, i + len("color-mix")
        while j < len(text):
            if text[j] == "(":
                depth += 1
            elif text[j] == ")":
                depth -= 1
                if depth == 0:
                    out.append((i, j + 1))
                    break
            j += 1
        i = low.find("color-mix(", i + 1)
    return out


def decl_context(text: str, pos: int) -> Tuple[str, str]:
    """(selector, property) of the declaration containing pos."""
    k = pos
    brace = -1
    while k >= 0:
        if text[k] == "}":
            break
        if text[k] == "{":
            brace = k
            break
        k -= 1
    selector = ""
    if brace != -1:
        frag = text[:brace]
        ob = max(frag.rfind("{"), frag.rfind("}"))
        selector = text[ob + 1:brace].strip()
        selector = " ".join(selector.split())[-90:]
    sc = text.rfind(";", 0, pos)
    oc = text.rfind("{", 0, pos)
    start = max(sc, oc)
    frag = text[start + 1:pos]
    prop = ""
    pm = re.search(r"([a-z-]+)\s*:", frag, re.I)
    if pm:
        prop = pm.group(1).lower()
    return selector, prop




def audit(sources: List[Tuple[str, str, int]], opts: dict
          ) -> Tuple[List[dict], dict]:
    findings: List[dict] = []
    census = {
        "files": len({s[0] for s in sources}),
        "mix_sites": 0,
        "mixes_evaluated": 0,
        "mixes_unmeasurable": 0,
        "washes": 0,
        "families": 0,
        "family_pairs_checked": 0,
        "rung_min_gap": None,
        "rung_min_gap_where": "",
        "progenitor_pairs_checked": 0,
        "contrasts_measured": 0,
        "canvas_from_file": 0,
        "canvas_from_flag": 0,
        "by_law": {k: 0 for k in LAW_ORDER},
    }
    for label, text, base in sorted(sources):
        tables = token_tables(text)
        spans = mix_spans(text)
        census["mix_sites"] += len(spans)
        eval_seen: Dict[str, int] = {}
        first_fail: Dict[str, Tuple[str, str, str]] = {}
        graded: List[Tuple[str, Dict[str, Optional[str]], List[dict]]] = []
        for theme in sorted(tables):
            toks = tables[theme]
            rungs: List[dict] = []
            for (s0, s1) in spans:
                spec = text[s0:s1]
                line = base + text.count("\n", 0, s0)
                where = f"{label}:{line}"
                selector, prop = decl_context(text, s0)
                try:
                    col = evaluate_mix(spec, toks, 0)
                except Unmeasurable as exc:
                    eval_seen.setdefault(where, 0)
                    first_fail.setdefault(where, (str(exc), selector, prop))
                    continue
                eval_seen[where] = eval_seen.get(where, 0) + 1
                m = MIX_FN_RE.match(spec.strip())
                parts = split_top_commas(m.group(1))
                head = parts[0].strip().lower()
                rest = parts[1:] if (head == "in"
                                     or head.startswith("in ")) else parts
                (ta, p1a), (tb, p2a) = split_side(rest[0]), split_side(rest[1])
                w1, w2 = normalize_weights(p1a, p2a)
                tot = w1 + w2
                rel_w = 1.0 if tot <= 0.0 else w1 / tot
                try:
                    progenitor: Optional[RGBA] = resolve_color(ta, toks, 0)
                except (Unmeasurable, InputLaw):
                    progenitor = None
                rungs.append({
                    "where": where, "color": col, "rel_w": rel_w,
                    "anchor_a": anchor_of(ta, toks),
                    "anchor_b": anchor_of(tb, toks), "prop": prop,
                    "progenitor": progenitor, "selector": selector,
                    "theme": theme,
                    "is_wash": (" ".join(tb.split()).lower()
                                == "transparent")})
            graded.append((theme, toks, rungs))
        # A1: no theme in the file can measure this site -> one no-claim row
        for where in sorted(first_fail):
            if eval_seen.get(where):
                continue
            reason, selector, prop = first_fail[where]
            census["mixes_unmeasurable"] += 1
            census["by_law"]["A1"] += 1
            findings.append(_f("A1", where, {"reason": reason,
                                             "selector": selector,
                                             "prop": prop}))
        census["mixes_evaluated"] += sum(1 for w, n in eval_seen.items()
                                         if n > 0)
        for theme, toks, rungs in graded:
            tlabel = theme or "base"
            canvas_file = file_canvas(toks)
            canvas = canvas_file if canvas_file is not None else opts["canvas"]
            if canvas_file is not None:
                census["canvas_from_file"] += 1
            elif any(r["is_wash"] for r in rungs):
                census["canvas_from_flag"] += 1
            # K3 / A2 on washes
            for rung in rungs:
                if not rung["is_wash"]:
                    continue
                census["washes"] += 1
                comp = over(rung["color"], canvas)
                r = contrast(comp, canvas)
                census["contrasts_measured"] += 1
                if r < opts["min_wash"]:
                    census["by_law"]["K3"] += 1
                    findings.append(_f("K3", rung["where"], {
                        "theme": tlabel, "ratio": round(r, 2),
                        "alpha": round(rung["color"][3], 3),
                        "accent": rung["anchor_a"],
                        "reason": f"{rung['anchor_a']} wash over "
                                  f"{opts['canvas_label'] if canvas_file is None else 'file canvas'} "
                                  f"is {r:.2f}:1 in theme {tlabel}, under "
                                  f"--min-wash {opts['min_wash']}"}))
                elif rung["color"][3] < opts["min_alpha"]:
                    census["by_law"]["A2"] += 1
                    findings.append(_f("A2", rung["where"], {
                        "theme": tlabel,
                        "alpha": round(rung["color"][3], 3),
                        "reason": f"wash alpha {rung['color'][3]:.2f} under "
                                  f"--min-alpha {opts['min_alpha']}"}))
            # K1 / A4: family ladders keyed by (anchor_a, anchor_b)
            fam_map: Dict[Tuple[str, str], List[dict]] = {}
            for rung in rungs:
                fam_map.setdefault((rung["anchor_a"], rung["anchor_b"]),
                                   []).append(rung)
            for key in sorted(fam_map):
                members = fam_map[key]
                if len(members) < 2:
                    continue
                census["families"] += 1
                if len(members) < 3:
                    census["by_law"]["A4"] += 1
                    findings.append(_f("A4", members[0]["where"], {
                        "theme": tlabel, "family": " + ".join(key),
                        "rungs": len(members),
                        "reason": "two-rung family; may be a one-off hover "
                                  "pair, not a palette"}))
                ordered = sorted(members, key=lambda d: (round(d["rel_w"], 6),
                                                         d["where"]))
                eff = [(over(d["color"], canvas) if d["is_wash"]
                        else d["color"], d) for d in ordered]
                for (ca, lo), (cb, hi) in zip(eff, eff[1:]):
                    r = contrast(ca, cb)
                    census["family_pairs_checked"] += 1
                    if census["rung_min_gap"] is None or \
                            r < census["rung_min_gap"]:
                        census["rung_min_gap"] = round(r, 3)
                        census["rung_min_gap_where"] = \
                            f"{key[0]} ladder ({tlabel})"
                    if r < opts["min_distinguish"]:
                        census["by_law"]["K1"] += 1
                        findings.append(_f("K1", hi["where"], {
                            "theme": tlabel, "family": " + ".join(key),
                            "rung_a": lo["where"],
                            "w_a": round(lo["rel_w"], 3),
                            "rung_b": hi["where"],
                            "w_b": round(hi["rel_w"], 3),
                            "ratio": round(r, 3),
                            "reason": f"adjacent rungs {lo['rel_w']:.0%} and "
                                      f"{hi['rel_w']:.0%} of {key[0]} are "
                                      f"{r:.2f}:1 apart in theme {tlabel}, "
                                      f"under --min-distinguish "
                                      f"{opts['min_distinguish']}"}))
            # K2: a mix collapsing onto the FULL-STRENGTH colour it derives
            # from — the 98%-accent "hover" that paints the rest state again.
            # Progenitor distance is nobody else's law: W342 grades pairs
            # against surfaces, never against the token the mix came from.
            for rung in sorted(rungs, key=lambda d: d["where"]):
                pcol = rung["progenitor"]
                if pcol is None:
                    continue
                c = rung["color"]
                b_eff = over(pcol, canvas) if pcol[3] < 1.0 else pcol
                m_eff = over(c, canvas) if c[3] < 1.0 else c
                r = contrast(b_eff, m_eff)
                census["progenitor_pairs_checked"] += 1
                if r < opts["min_distinguish"]:
                    census["by_law"]["K2"] += 1
                    findings.append(_f("K2", rung["where"], {
                        "theme": tlabel, "base": rung["anchor_a"],
                        "ratio": round(r, 3),
                        "weight": round(rung["rel_w"], 3),
                        "selector": rung["selector"],
                        "reason": f"{rung['rel_w']:.0%} mix of "
                                  f"{rung['anchor_a']} measures {r:.2f}:1 "
                                  f"from the full strength base in theme "
                                  f"{tlabel} — repainting that state shows "
                                  f"nothing (--min-distinguish "
                                  f"{opts['min_distinguish']})"}))
    if census["canvas_from_flag"] > 0:
        census["by_law"]["A3"] += 1
        findings.append(_f("A3", "run", {
            "reason": f"{census['canvas_from_flag']} file(s) graded washes "
                      f"against --canvas {opts['canvas_label']} (no single "
                      f"unambiguous canvas token declared)"}))
    findings.sort(key=lambda f: (LAW_ORDER[f["law"]], f["where"]))
    return findings, census


if __name__ == "__main__":
    sys.exit(main())
