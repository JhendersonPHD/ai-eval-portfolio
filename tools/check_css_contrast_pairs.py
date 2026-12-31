#!/usr/bin/env python3
"""check_css_contrast_pairs.py — WCAG 2.1 contrast of CSS-variable FOREGROUND /
BACKGROUND token pairs (W219). Read-only, pure stdlib, offline.

WHAT THIS LANE ALREADY HAS, AND WHY THIS IS NOT A DUPLICATE
  check_color_contrast.py       (W359) rule-block pairs: a `color` + a
                                  `background-color` inside ONE block. Its own
                                  docstring says the alpha channel is IGNORED.
  check_color_token_contrast.py (W108) var() across co-linked sheets; it DOES
                                  composite a translucent FOREGROUND (A2), but
                                  treats a `color-mix(... transparent)` side as
                                  unresolvable: "Gradients, color-mix(... transparent),
                                  ... are NEVER guessed."
  portfolio_dark_contrast_*.py  (W130) token pairs from :root/theme blocks only;
                                  `color-mix` or `var()` in a value is skipped.
  check_css_custom_properties.py       token HYGIENE (declared vs referenced).
  css_color_token_audit_cli.py  (W119) token hygiene, no ratio.
  css_print_contrast_token_audit_cli.py(W170) print theme vs white paper.
  check_chart_palette_contrast.py      JSON palettes; alpha<1 -> X2 "not composited".
  scripts/check_contrast_pairs.py(W181) Markdown-declared pairs, no CSS.

  The unowned axis: FIVE tools skip a `color-mix()` side as unresolvable, and
  two ignore alpha entirely. But `color-mix(in srgb, X 25%, transparent)` IS
  resolvable — with a backdrop. A translucent background painted over a page
  surface has one definite appearance, and the pair that lands on it is the
  one WCAG measures.

THE MATH (two steps, both spec'd)
  1. COMPOSITE the translucent side source-over its backdrop:
       out_i = fg_i * a + bg_i * (1 - a)
     CSS Color 4, `color-mix()`: "transparent" is a colour of alpha 0, so
     `color-mix(in srgb, X p%, transparent)` is exactly alpha p/100 of X over
     the backdrop. https://www.w3.org/TR/css-color-4/#color-mix
  2. MEASURE WCAG 2.1 relative luminance on the composite:
       c <= 0.04045 ? c/12.92 : ((c + 0.055)/1.055)^2.4
       L = 0.2126 R + 0.7152 G + 0.0722 B;  ratio = (L_hi + 0.05)/(L_lo + 0.05)
     https://www.w3.org/TR/WCAG21/#dfn-relative-luminance

Laws (findings; each bumps the exit code to 1)
  F1 pair_below_aa       computed ratio < 4.5:1 for normal text (SC 1.4.3).
  F2 pair_below_aaa      4.5:1 <= ratio < 7.0:1 — passes AA, fails AAA.
  F3 translucent_bg_measured
                         the BACKGROUND side carried alpha < 1, so its ratio is
                         a composite against `--backdrop`. Reported per pair
                         because a translucent surface is the one case where the
                         answer moves if the page background changes.
  F4 backdrop_undefined   `--backdrop` (or --bg / --surface, first defined wins)
                         is not declared in the audited set: a translucent
                         foreground has no backdrop to composite over, so the
                         ratio is unmeasurable rather than wrong.

Advisory (rc-neutral unless --strict)
  A1 pair_passes_aaa     ratio >= 7.0:1 — AAA for normal text.
  A2 pair_large_text_aa  ratio >= 3.0:1 — clears AA for LARGE text (>= 18.66px
                         bold or >= 24px) even when F1 fires for normal text.
                         Reported as a mitigation, never as a pass: the auditor
                         has no font-size signal.

Census only (never a finding)
  * gradient / keyword / lab|lch|oklab|oklch / named colours — no ratio.
  * `--token` chains are resolved with a depth cap of 16 and a cycle guard.
  * `color-mix()` between two OPAQUE colours (no transparent partner) is
    composited too, but the ratio needs no backdrop, so F3/F4 stay quiet.

Input: one or more CSS files (--file) or every *.css under --root.
Output: Markdown, plus --json for the machine envelope.

Schema: l3-portfolio/css-contrast-pairs/v1.
Exit codes: 0 = clean, 1 = findings present, 2 = usage / IO error.

Searches (tier-1 cached router, 2026-12-26):
  1. w3.org/WAI/WCAG21/Understanding/contrast-minimum.html — SC 1.4.3, 4.5:1.
  2. w3.org/WAI/GL/wiki/Contrast_ratio — (L1 + 0.05)/(L2 + 0.05).
  3. w3.org/TR/css-color-4/#color-mix — transparent is alpha 0.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
REPORTS_DIR = REPO_ROOT / "reports"

SCHEMA = "l3-portfolio/css-contrast-pairs/v1"

_AA_NORMAL = 4.5
_AAA_NORMAL = 7.0
_AA_LARGE = 3.0

#: Exact names first; then ANY `--<prefix>-bg`/`-surface`/`-panel` token, which
#: is how this portfolio actually names a page's surface (--alm-bg, --bp-bg,
#: --abc-panel ...). Own-file declarations are preferred over the shared pool,
#: because a page sheet that ships its own --<prefix>-bg means it.
_BACKDROP_TOKENS = ("--backdrop", "--bg", "--surface", "--page-bg")
_BACKDROP_SUFFIXES = ("-bg", "--bg", "-surface", "-panel", "-page-bg", "-canvas")

_MAX_VAR_DEPTH = 16
_EPS = 1e-9

_COMMENT_RE = re.compile(r"/\*.*?\*/", re.DOTALL)
_BLOCK_RE = re.compile(r"([^{}/]+?)\{([^{}]*)\}")
_DECL_RE = re.compile(r"([-\w]+)\s*:\s*([^;}]*)")
_VAR_RE = re.compile(r"var\(\s*(--[\w-]+)\s*(?:,\s*([^()]*(?:\([^()]*\)[^()]*)*))?\)")
_COLOR_MIX_RE = re.compile(r"color-mix\(\s*([^()]*(?:\([^()]*\)[^()]*)*)\)", re.IGNORECASE)
_HEX_RE = re.compile(r"#([0-9a-fA-F]{3,8})\b")
_RGB_RE = re.compile(r"rgba?\(\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)"
                     r"(?:\s*[,/]\s*([\d.]+%?)\s*)?\)")
_NAME_RE = re.compile(r"\b([a-z]+)\b")

#: CSS named colours this auditor resolves. Deliberately SMALL: a colour whose
#: name is not here is census-only rather than a guess.
_NAMED = {
    "black": (0, 0, 0), "white": (255, 255, 255),
    "red": (255, 0, 0), "green": (0, 128, 0), "blue": (0, 0, 255),
    "gray": (128, 128, 128), "grey": (128, 128, 128),
    "silver": (192, 192, 192), "gold": (255, 215, 0),
}

_FG_PROPS = frozenset({"color"})
_BG_PROPS = frozenset({"background-color", "background", "background-image"})
_SKIP_VALUE_RE = re.compile(
    r"^(linear-gradient|radial-gradient|conic-gradient|repeating-[a-z]+-gradient"
    r"|lab|lch|oklab|oklch|color|hsl|hwb|none|inherit|initial|unset|currentColor"
    r"|transparent)\b", re.IGNORECASE)


class Resolved:
    __slots__ = ("rgb", "alpha", "how", "census")

    def __init__(self, rgb: Optional[Tuple[float, float, float]],
                 alpha: float, how: str, census: str = "") -> None:
        self.rgb = rgb          # 0..255 floats
        self.alpha = alpha      # 0..1
        self.how = how          # hex | rgb-function | named | var-chain | color-mix
        self.census = census    # non-empty => no ratio possible


def _strip_comments(css: str) -> str:
    """Blank /* */ comments, preserving newlines so line numbers stay honest."""
    return _COMMENT_RE.sub(lambda m: "\n" * m.group(0).count("\n"), css)


def _alpha_from_token(tok: str) -> float:
    t = tok.strip()
    if t.endswith("%"):
        try:
            return max(0.0, min(1.0, float(t[:-1]) / 100.0))
        except ValueError:
            return 1.0
    try:
        return max(0.0, min(1.0, float(t)))
    except ValueError:
        return 1.0


def _parse_hex(digits: str) -> Optional[Tuple[float, float, float]]:
    if len(digits) in (3, 4):
        digits = "".join(c * 2 for c in digits[:3])
    if len(digits) not in (6, 8):
        return None
    return (float(int(digits[0:2], 16)),
            float(int(digits[2:4], 16)),
            float(int(digits[4:6], 16)))


def _parse_color(tok: str) -> Optional[Resolved]:
    """Parse one colour token. Returns None when it is not a plain colour."""
    low = tok.strip().lower()
    if not low:
        return None
    m = _HEX_RE.search(tok)
    if m:
        rgb = _parse_hex(m.group(1))
        alpha = 1.0
        if len(m.group(1)) in (4, 8):
            alpha = int(m.group(1)[6:8], 16) / 255 if len(m.group(1)) == 8 \
                else int(m.group(1)[3], 16) / 15
        if rgb is None:
            return None
        return Resolved(rgb, alpha, "hex")
    m = _RGB_RE.search(tok)
    if m:
        rgb = (float(m.group(1)), float(m.group(2)), float(m.group(3)))
        a = _alpha_from_token(m.group(4)) if m.group(4) is not None else 1.0
        return Resolved(rgb, a, "rgb-function")
    m = _NAME_RE.search(low)
    if m and m.group(1) in _NAMED:
        return Resolved(tuple(float(c) for c in _NAMED[m.group(1)]), 1.0, "named")
    return None


def _relative_luminance(rgb: Sequence[float]) -> float:
    """WCAG 2.1 relative luminance. Channels are 0..255 and are NORMALISED
    first — the sRGB transfer function is defined on 0..1, so mixing the two
    scales is the classic way to get a nonsense ratio."""
    lin = []
    for c in rgb:
        u = c / 255.0
        lin.append(u / 12.92 if u <= 0.04045 else ((u + 0.055) / 1.055) ** 2.4)
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contrast_ratio(a: Sequence[float], b: Sequence[float]) -> float:
    la, lb = _relative_luminance(a), _relative_luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def composite(fg: Tuple[float, float, float], a: float,
              bg: Tuple[float, float, float]) -> Tuple[float, float, float]:
    """source-over. Never rounded: the ratio is a pure function of the inputs."""
    if a >= 1.0:
        return fg
    return tuple(fg[i] * a + bg[i] * (1.0 - a) for i in range(3))  # type: ignore[return-value]


def _resolve_value(value: str, tokens: Dict[str, Tuple[str, int]],
                   depth: int = 0) -> Resolved:
    """Resolve one declared value to a colour. Census-only when it cannot be."""
    v = value.strip()
    if depth > _MAX_VAR_DEPTH:
        return Resolved(None, 1.0, "", "var-depth>%d" % _MAX_VAR_DEPTH)

    m = _COLOR_MIX_RE.search(v)
    if m:
        return _resolve_color_mix(m.group(1), tokens, depth)

    # var(--x) with an inline fallback: the fallback is the whole value.
    vm = _VAR_RE.search(v)
    if vm:
        name = vm.group(1)
        if vm.group(2) is not None and vm.group(2).strip():
            return _resolve_value(vm.group(2), tokens, depth + 1)
        rec = tokens.get(name)
        if rec is None:
            return Resolved(None, 1.0, "", "undefined-var:%s" % name)
        if rec[1] >= _MAX_VAR_DEPTH:
            return Resolved(None, 1.0, "", "var-cycle:%s" % name)
        return _resolve_value(rec[0], tokens, depth + 1)

    # A value that carries a gradient/keyword we do not model -> census only.
    if _SKIP_VALUE_RE.match(v):
        return Resolved(None, 1.0, "", _SKIP_VALUE_RE.match(v).group(1))  # type: ignore[union-attr]

    r = _parse_color(v)
    if r is not None:
        return r
    return Resolved(None, 1.0, "", v[:40])


def _resolve_color_mix(args: str, tokens: Dict[str, Tuple[str, int]],
                       depth: int) -> Resolved:
    """color-mix(in <space>, <A> <p>%, <B> <q>%|transparent).

    CSS Color 4: `transparent` is a colour with alpha 0, so mixing against it
    yields a translucent colour rather than an opaque one.
    """
    head, _, tail = args.partition(",")
    if head.strip().lower().startswith("in"):
        # "in <space>" is the interpolation space, not a colour side: drop the
        # whole head; the colour list is what follows the comma.
        rest = tail
    else:
        rest = args
    sides: List[Tuple[str, float]] = []
    # Re-split properly: each side looks like "<color> <pct>%".
    tokens_list = [t.strip() for t in re.split(r",\s*", rest)]
    for t in tokens_list:
        pm = re.search(r"([\d.]+)%\s*$", t)
        pct = float(pm.group(1)) / 100.0 if pm else 1.0
        colour = t[: pm.start()].strip() if pm else t
        r = _resolve_value(colour, tokens, depth + 1)
        if r.rgb is None and r.census:
            # `transparent` is alpha 0 by definition, not an unknown colour.
            if colour.lower() == "transparent":
                sides.append(((0.0, 0.0, 0.0), 0.0))
                continue
            return Resolved(None, 1.0, "", "color-mix-side:" + colour[:24])
        sides.append((r.rgb, r.alpha * pct))  # type: ignore[arg-type]
    if len(sides) != 2:
        return Resolved(None, 1.0, "", "color-mix-sides")

    # Weighted average of channel * alpha (CSS Color 4 srgb mixing).
    wsum = sides[0][1] + sides[1][1]
    if wsum <= _EPS:
        return Resolved((0.0, 0.0, 0.0), 0.0, "color-mix")
    rgb = tuple((sides[0][0][i] * sides[0][1] + sides[1][0][i] * sides[1][1]) / wsum
                for i in range(3))  # type: ignore[assignment]
    return Resolved(rgb, wsum, "color-mix")


def _collect_tokens(text: str) -> Dict[str, Tuple[str, int]]:
    """--name: <value> declarations in source order. Later wins (CSS cascade)."""
    out: Dict[str, Tuple[str, int]] = {}
    for dm in _DECL_RE.finditer(text):
        name = dm.group(1)
        if name.startswith("--"):
            out[name] = (dm.group(2).strip(), 0)
    # Depth stamping: walk each value's var chain so the cycle guard can fire.
    for name in list(out):
        out[name] = (out[name][0], _chain_depth(out[name][0], out, {}))
    return out


def _chain_depth(value: str, tokens: Dict[str, Tuple[str, int]],
                 seen: Dict[str, int]) -> int:
    vm = _VAR_RE.search(value)
    if vm is None:
        return 0
    nxt = vm.group(1)
    if nxt in seen or seen.get(nxt, 0) > _MAX_VAR_DEPTH:
        return _MAX_VAR_DEPTH + 1
    nxt_seen = dict(seen)
    nxt_seen[nxt] = 1
    rec = tokens.get(nxt)
    if rec is None:
        return 1
    return 1 + _chain_depth(rec[0], tokens, nxt_seen)


def _pick_backdrop(tokens: Dict[str, Tuple[str, int]]) -> Optional[str]:
    """First usable OPAQUE surface token: exact names, then the -bg family."""
    cands = list(_BACKDROP_TOKENS)
    cands += sorted(n for n in tokens if any(n.endswith(s) for s in _BACKDROP_SUFFIXES))
    for cand in cands:
        if cand not in tokens:
            continue
        r = _resolve_value(tokens[cand][0], tokens)
        if r.rgb is not None and r.alpha >= 1.0:
            return cand
    return None


def audit_css(text: str, name: str, backdrop_override: Optional[str] = None,
              tokens_override: Optional[Dict[str, Tuple[str, int]]] = None,
              backdrop: Optional[str] = None,
              shared_tokens: Optional[Dict[str, Tuple[str, int]]] = None) -> Dict[str, object]:
    """Audit one stylesheet's fg/bg variable pairs. Read-only.

    ``shared_tokens`` is PLUMBING for this file's own axis, not a second copy of
    W108's: a page sheet co-links the site's base sheet, so a backdrop or a
    colour token declared in the base sheet is part of the same cascade. It is
    consulted only when the audited file's OWN declarations come up empty, so a
    file that defines its own tokens never borrows.
    """
    src = _strip_comments(text)
    tokens = dict(tokens_override or {})
    if not tokens_override:
        for bm in _BLOCK_RE.finditer(src):
            selector = bm.group(1).strip()
            if not (selector.startswith(":root") or "root" in selector or
                    selector.startswith(":host") or selector.startswith("*") or
                    "theme" in selector.lower()):
                continue
            tokens.update(_collect_tokens(bm.group(2)))
        tokens.update(_collect_tokens(src))  # brace-depth-0 declarations too
    own_count = len(tokens)

    pairs: List[Dict[str, object]] = []
    laws: Dict[str, int] = {}
    advisories: Dict[str, int] = {}
    census: Dict[str, int] = {}

    def _bump(bag: Dict[str, int], key: str) -> None:
        bag[key] = bag.get(key, 0) + 1

    # Borrow the base sheet's tokens only for what this file does NOT define.
    own = dict(tokens)
    own_keys = set(tokens)
    if shared_tokens:
        for k, v in shared_tokens.items():
            tokens.setdefault(k, v)

    chosen = backdrop_override or backdrop
    if chosen is None:
        # OWN declarations first: a page sheet that ships --alm-bg means it,
        # even though the shared pool also has a --bg.
        chosen = _pick_backdrop(own)
        if chosen is None and shared_tokens:
            chosen = _pick_backdrop({k: v for k, v in shared_tokens.items()
                                     if k not in own_keys})
    backdrop_res: Optional[Resolved] = None
    if chosen:
        rec = tokens.get(chosen)
        if rec:
            backdrop_res = _resolve_value(rec[0], tokens)
            if backdrop_res.rgb is None or backdrop_res.alpha < 1.0:
                backdrop_res = None
    if chosen is None:
        backdrop_source = "none"
    elif chosen not in own_keys:
        backdrop_source = "shared"
    else:
        backdrop_source = "own"
    for bm in _BLOCK_RE.finditer(src):
        selector = bm.group(1).strip()
        body = bm.group(2)
        fg_decl = bg_decl = None
        for dm in _DECL_RE.finditer(body):
            prop = dm.group(1).strip().lower()
            if prop in _FG_PROPS:
                fg_decl = dm.group(2)
            elif prop in _BG_PROPS:
                bg_decl = dm.group(2)
        if fg_decl is None or bg_decl is None:
            continue

        fg = _resolve_value(fg_decl, tokens)
        bg = _resolve_value(bg_decl, tokens)
        if fg.rgb is None:
            _bump(census, "fg_unresolved:" + fg.census)
            continue
        if bg.rgb is None:
            _bump(census, "bg_unresolved:" + bg.census)
            continue

        bg_translucent = bg.alpha < 1.0
        measured_bg = bg.rgb
        if bg_translucent:
            if backdrop_res is None:
                _bump(laws, "F4_backdrop_undefined")
                pairs.append({
                    "selector": selector, "fg": fg_decl.strip()[:60],
                    "bg": bg_decl.strip()[:60], "ratio": None,
                    "law": "F4_backdrop_undefined",
                })
                continue
            measured_bg = composite(bg.rgb, bg.alpha, backdrop_res.rgb)
            _bump(laws, "F3_translucent_bg_measured")
        # A translucent foreground composites over the (possibly already
        # composited) background; source-over of fg over bg.
        fg_measured = composite(fg.rgb, fg.alpha, measured_bg)

        ratio = contrast_ratio(fg_measured, measured_bg)
        law = None
        if ratio + _EPS < _AA_NORMAL:
            law = "F1_pair_below_aa"
            _bump(laws, law)
        elif ratio + _EPS < _AAA_NORMAL:
            law = "F2_pair_below_aaa"
            _bump(laws, law)
        else:
            _bump(advisories, "A1_pair_passes_aaa")
        if ratio + _EPS < _AA_NORMAL and ratio + _EPS >= _AA_LARGE:
            _bump(advisories, "A2_pair_large_text_aa")

        pairs.append({
            "selector": selector,
            "fg": fg_decl.strip()[:60],
            "bg": bg_decl.strip()[:60],
            "ratio": round(ratio, 3),
            "law": law,
            "bg_composited": bg_translucent,
            "fg_composited": fg.alpha < 1.0,
        })

    return {
        "file": str(name),
        "pairs": pairs,
        "laws": laws,
        "advisories": advisories,
        "census": census,
        "backdrop": chosen,
        "backdrop_source": backdrop_source,
        "backdrop_rgb": (None if backdrop_res is None else
                         [round(c, 1) for c in backdrop_res.rgb]),
        "tokens_audited": len(tokens),
        "pairs_audited": len(pairs),
    }


def _md(report: Dict[str, object], tol: float) -> str:
    lines = ["# CSS contrast token pairs — WCAG 2.1", ""]
    lines.append("File: `%s`" % report["file"])
    lines.append("Backdrop token: `%s` (source: %s)%s" % (
        report["backdrop"], report.get("backdrop_source", "?"),
        "" if report["backdrop"] else " — none declared; translucent bgs are F4"))
    if report["backdrop_rgb"]:
        lines.append("Backdrop RGB: `%s`" % report["backdrop_rgb"])
    lines.append("Tokens: %d · pairs audited: %d" % (
        report["tokens_audited"], report["pairs_audited"]))
    lines.append("")
    laws = report["laws"]
    adv = report["advisories"]
    cen = report["census"]
    lines.append("## Findings")
    if not laws:
        lines.append("")
        lines.append("_No findings._")
    else:
        lines.append("")
        lines.append("| law | count |")
        lines.append("| --- | --- |")
        for k in sorted(laws):
            lines.append("| `%s` | %d |" % (k, laws[k]))
    lines.append("")
    lines.append("## Pairs")
    pairs = report["pairs"]
    if not pairs:
        lines.append("")
        lines.append("_No fg+bg pair declares both sides._")
    else:
        lines.append("")
        lines.append("| selector | fg | bg | ratio | law |")
        lines.append("| --- | --- | --- | --- | --- |")
        for p in pairs:
            lines.append("| `%s` | `%s` | `%s` | %s | %s |" % (
                p["selector"], p["fg"], p["bg"],
                "—" if p["ratio"] is None else "%.2f:1" % p["ratio"],
                p["law"] or "pass"))
    lines.append("")
    lines.append("## Advisories (rc-neutral)")
    lines.append("")
    if adv:
        for k in sorted(adv):
            lines.append("- `%s` x %d" % (k, adv[k]))
    else:
        lines.append("_None._")
    lines.append("")
    lines.append("## Census (no ratio possible)")
    lines.append("")
    if cen:
        for k in sorted(cen):
            lines.append("- `%s` x %d" % (k, cen[k]))
    else:
        lines.append("_Nothing skipped._")
    lines.append("")
    lines.append("## Sources")
    lines.append("")
    lines.append("- https://www.w3.org/TR/WCAG21/#dfn-relative-luminance")
    lines.append("- https://www.w3.org/TR/css-color-4/#color-mix")
    lines.append("- https://www.w3.org/WAI/WCAG21/Understanding/contrast-minimum.html")
    lines.append("")
    return "\n".join(lines)


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--file", action="append", type=Path, default=[],
                    help="a CSS file (repeatable)")
    ap.add_argument("--root", type=Path, default=None,
                    help="every *.css under this directory")
    ap.add_argument("--backdrop", default=None,
                    help="force the backdrop token name (default: first defined "
                         "of --backdrop/--bg/--surface/--page-bg)")
    ap.add_argument("--json-out", type=Path, default=None)
    ap.add_argument("--md-out", type=Path, default=None)
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--strict", action="store_true",
                    help="advisories also move the exit code")
    args = ap.parse_args(argv)

    files: List[Path] = list(args.file)
    if args.root is not None:
        if not args.root.is_dir():
            print("root is not a directory: %s" % args.root, file=sys.stderr)
            return 2
        files.extend(sorted(args.root.rglob("*.css")))
    files = [f for f in files if f.suffix == ".css"]
    if not files:
        print("no CSS files: pass --file or --root", file=sys.stderr)
        return 2

    texts: Dict[str, str] = {}
    for f in files:
        try:
            texts[str(f)] = f.read_text(encoding="utf-8")
        except OSError as exc:
            print("unreadable: %s (%s)" % (f, exc), file=sys.stderr)
            return 2

    # The audited set forms one cascade: a base sheet's --bg is a page sheet's
    # backdrop too. Shared pool = the union, in the same file order.
    shared: Dict[str, Tuple[str, int]] = {}
    for key in texts:
        shared.update(_collect_tokens(_strip_comments(texts[key])))

    reports: List[Dict[str, object]] = []
    for f in files:
        reports.append(audit_css(texts[str(f)], str(f),
                                 backdrop_override=args.backdrop,
                                 shared_tokens=shared))

    total_laws: Dict[str, int] = {}
    total_adv: Dict[str, int] = {}
    for r in reports:
        for k, v in r["laws"].items():
            total_laws[k] = total_laws.get(k, 0) + v
        for k, v in r["advisories"].items():
            total_adv[k] = total_adv.get(k, 0) + v

    payload = {
        "schema": SCHEMA,
        "files_audited": len(reports),
        "pairs_audited": sum(len(r["pairs"]) for r in reports),
        "law_counts": total_laws,
        "advisory_counts": total_adv,
        "reports": reports,
    }
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(payload, indent=1) + "\n",
                                 encoding="utf-8")
    if args.md_out:
        args.md_out.parent.mkdir(parents=True, exist_ok=True)
        args.md_out.write_text("\n\n".join(_md(r, 0) for r in reports),
                               encoding="utf-8")
    if not args.quiet:
        for r in reports:
            print(_md(r, 0), end="\n")
        print("== %d files, %d pairs, %d findings ==" % (
            len(reports), payload["pairs_audited"], sum(total_laws.values())))
    rc = 1 if (total_laws or (args.strict and total_adv)) else 0
    return rc


if __name__ == "__main__":
    sys.exit(main())