#!/usr/bin/env python3
"""design_token_contrast_pairs_cli.py — declared fg/bg token-pair contrast
reporter (W471). Schema: ``l3-portfolio/design-token-contrast-pairs/v1``.

Pure stdlib, offline, read-only. Input: one or more ``.css`` files plus a
``--pairs`` JSON manifest naming foreground/background TOKEN pairs. Output:
per pair, per theme, the WCAG 2.2 contrast ratio, the AA/AAA verdict for the
pair's role, the margin to the threshold, and the worst theme.

WHY THIS IS NOT ANOTHER COPY (census 2026-12-28, measured before writing)
------------------------------------------------------------------------
  scripts/portfolio_dark_contrast_tokens_cli.py (W226) derives pairs from the
      token NAME and refuses every ``color-mix``/``var(`` token value
      (line 377) — a mixed token is unjudgeable there.
  scripts/theme_token_contrast_matrix_cli.py (W323) takes a JSON token map,
      not CSS, and lists ``color-mix``/``light-dark``/``color()`` as
      unjudgeable functions (GUESS_FN, line 157).
  scripts/check_color_token_contrast.py (W108) and
  scripts/check_style_dark_contrast.py (W162) are RULE-driven: a pair needs a
      usage site that paints ``color`` and ``background`` in one block.
  scripts/wcag_palette_contrast_cli.py (W312) grades a JSON tree once, with no
      theme dimension.
Unowned axis: an EXPLICIT pair manifest resolved through the real CSS theme
cascade, with ``color-mix(in srgb, …)`` and translucent tokens composited
rather than refused, and a worst-theme verdict per pair.

THE MATH (WCAG 2.2, REC 2024-12-12, https://www.w3.org/TR/WCAG22/)
-------------------------------------------------------------------
  Relative luminance: each sRGB channel linearised with the 0.04045
  breakpoint (c/12.92 below, ((c+0.055)/1.055)**2.4 above), then
  L = 0.2126 R + 0.7152 G + 0.0722 B. Ratio = (L_hi + 0.05)/(L_lo + 0.05).
  Thresholds are compared against the UNROUNDED ratio (SC 1.4.3: "the
  computed values should not be rounded"); only the display value is
  rounded. Roles: text 4.5/7.0, large-text 3.0/4.5, ui 3.0 (SC 1.4.11; no
  AAA defined for non-text).

THE MODEL (documented approximation, never a silent one)
-------------------------------------------------------
  * Themes come from the CSS cascade of the files given: every declaration
    block contributes to the theme its context names — ``base`` for
    ``:root``/``:host`` and bare blocks, ``dark`` for ``[data-theme=dark]``
    and ``@media (prefers-color-scheme: dark)``, ``light`` for
    ``[data-theme=light]`` and ``@media (prefers-color-scheme: light)``.
    A theme inherits every token of ``base`` and overrides in file order
    (equal-specificity custom-property cascade).
  * ``var()`` chains resolve with fallback support and a cycle guard.
  * ``color-mix(in srgb, A p1, B p2)`` follows CSS Color 5 §3: percentages
    normalize (a missing one is the other's complement; both missing is 50/50;
    a sum above 100% scales both down; a sum below 100% scales ALPHA), the
    mix is premultiplied and unpremultiplied. Non-srgb colour spaces,
    ``light-dark()`` and ``currentColor`` are UNRESOLVED, never guessed.
  * Alpha is composited source-over. A translucent foreground composites over
    the pair's background; a translucent background composites over the pair's
    ``under`` token, and is UNRESOLVED when no ``under`` is declared.

Laws (errors move rc; advisories only with --strict)
----------------------------------------------------
  E1 unresolvable_side    a side resolves to no colour (unknown syntax,
                          unknown colour space, currentColor, cycle, depth).
  E2 undefined_token      a side names a token no theme declares.
  E3 pair_below_aa        worst-theme ratio below the role's AA threshold.
  A1 pair_below_aaa       passes AA, below the role's AAA threshold (no AAA
                          for ``ui`` — never emitted for that role).

rc 0 clean / 1 errors (advisories too with --strict) / 2 input error.
No clock, no network, no writes. Output sorted by (pair id, theme).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

SCHEMA = "l3-portfolio/design-token-contrast-pairs/v1"
VERSION = "1.0.0"

AA = {"text": 4.5, "large-text": 3.0, "ui": 3.0}
AAA = {"text": 7.0, "large-text": 4.5, "ui": None}
ROLES = tuple(AA)

_MAX_DEPTH = 12

LAW_SEVERITY = {"E1": "error", "E2": "error", "E3": "error", "A1": "advisory"}
LAW_NAMES = {
    "E1": "unresolvable_side",
    "E2": "undefined_token",
    "E3": "pair_below_aa",
    "A1": "pair_below_aaa",
}

_COMMENT_RE = re.compile(r"/\*.*?\*/", re.DOTALL)
_TOKEN_RE = re.compile(r"(--[\w-]+)\s*:\s*([^;]+)")
_VAR_RE = re.compile(r"var\(\s*(--[\w-]+)\s*(?:,([^)]*))?\)", re.IGNORECASE)
_HEX_RE = re.compile(r"^#([0-9a-fA-F]{3,8})$")
_FN_RE = re.compile(r"^([a-z-]+)\s*\((.*)\)$", re.IGNORECASE | re.DOTALL)
_MEDIA_SCHEME_RE = re.compile(r"prefers-color-scheme\s*:\s*(dark|light)", re.I)
_DATA_THEME_RE = re.compile(r"data-theme\s*=\s*[\"']?(dark|light)[\"']?", re.I)

NAMED = {
    "transparent": (0.0, 0.0, 0.0, 0.0),
    "black": (0.0, 0.0, 0.0, 1.0),
    "white": (1.0, 1.0, 1.0, 1.0),
}

RGBA = Tuple[float, float, float, float]


class Unresolved(Exception):
    """A side that cannot be turned into a colour. Never guessed."""


# --------------------------------------------------------------------------
# Colour parsing.
# --------------------------------------------------------------------------
def _blank_comments(css: str) -> str:
    return _COMMENT_RE.sub(
        lambda m: "".join(ch if ch == "\n" else " " for ch in m.group(0)), css)


def _num(tok: str, scale: float) -> float:
    tok = tok.strip()
    if tok.endswith("%"):
        return max(0.0, min(scale, float(tok[:-1]) / 100.0 * scale))
    return max(0.0, min(scale, float(tok)))


def _alpha(tok: Optional[str]) -> float:
    if tok is None or not tok.strip():
        return 1.0
    tok = tok.strip()
    if tok.endswith("%"):
        return max(0.0, min(1.0, float(tok[:-1]) / 100.0))
    return max(0.0, min(1.0, float(tok)))


def _split_args(body: str) -> List[str]:
    """Split on top-level commas (paren-aware)."""
    parts, depth, cur = [], 0, []
    for ch in body:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append("".join(cur).strip())
            cur = []
        else:
            cur.append(ch)
    parts.append("".join(cur).strip())
    return [p for p in parts if p != ""]


def _channels(body: str) -> List[str]:
    return [t for t in re.split(r"[,\s/]+", body.strip()) if t]


def _hsl_to_rgb(h: float, s: float, l: float) -> Tuple[float, float, float]:
    h = (h % 360.0) / 360.0
    if s == 0:
        return (l, l, l)

    def hue(p: float, q: float, t: float) -> float:
        t %= 1.0
        if t < 1 / 6:
            return p + (q - p) * 6 * t
        if t < 1 / 2:
            return q
        if t < 2 / 3:
            return p + (q - p) * (2 / 3 - t) * 6
        return p

    q = l * (1 + s) if l < 0.5 else l + s - l * s
    p = 2 * l - q
    return (hue(p, q, h + 1 / 3), hue(p, q, h), hue(p, q, h - 1 / 3))


def parse_color(raw: str) -> RGBA:
    """Parse a literal colour into sRGB 0-1 with alpha. Raises Unresolved."""
    v = " ".join(raw.split()).strip().rstrip(";").strip()
    low = v.lower()
    if low in NAMED:
        return NAMED[low]
    m = _HEX_RE.match(v)
    if m:
        h = m.group(1)
        if len(h) in (3, 4):
            h = "".join(c * 2 for c in h)
        if len(h) not in (6, 8):
            raise Unresolved(f"bad hex length in {v!r}")
        r, g, b = (int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
        a = int(h[6:8], 16) / 255.0 if len(h) == 8 else 1.0
        return (r, g, b, a)
    fm = _FN_RE.match(v)
    if not fm:
        raise Unresolved(f"not a colour: {v!r}")
    fn, body = fm.group(1).lower(), fm.group(2)
    if fn in ("rgb", "rgba"):
        toks = _channels(body)
        if len(toks) < 3:
            raise Unresolved(f"bad {fn}() arity: {v!r}")
        return (_num(toks[0], 255.0) / 255.0, _num(toks[1], 255.0) / 255.0,
                _num(toks[2], 255.0) / 255.0, _alpha(toks[3] if len(toks) > 3 else None))
    if fn in ("hsl", "hsla"):
        toks = _channels(body)
        if len(toks) < 3:
            raise Unresolved(f"bad {fn}() arity: {v!r}")
        h = float(re.sub(r"(deg|grad|rad|turn)$", "", toks[0]))
        s = _num(toks[1], 1.0)
        l = _num(toks[2], 1.0)
        r, g, b = _hsl_to_rgb(h, s, l)
        return (r, g, b, _alpha(toks[3] if len(toks) > 3 else None))
    raise Unresolved(f"unsupported colour function {fn}() in {v!r}")


# --------------------------------------------------------------------------
# WCAG math.
# --------------------------------------------------------------------------
def _lin(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def relative_luminance(rgb: Sequence[float]) -> float:
    r, g, b = (_lin(max(0.0, min(1.0, c))) for c in rgb[:3])
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(a: Sequence[float], b: Sequence[float]) -> float:
    la, lb = relative_luminance(a), relative_luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def composite(fg: RGBA, bg: RGBA) -> RGBA:
    """source-over; never rounded, so the ratio is a pure function of inputs."""
    fa = fg[3]
    out = tuple(fg[i] * fa + bg[i] * (1.0 - fa) for i in range(3))
    return (out[0], out[1], out[2], 1.0)


# --------------------------------------------------------------------------
# CSS cascade -> per-theme token maps.
# --------------------------------------------------------------------------
def _theme_of(selector: str, at_rules: Sequence[str]) -> str:
    """Rendering-context key for a declaration block.

    ``@media print`` is its own context (a print override must not be merged
    into the dark or light palette it happens to also restyle); otherwise the
    scheme media query wins over ``[data-theme=...]``, which wins over ``:root``.
    """
    for at in at_rules:
        if re.search(r"@media[^{]*\bprint\b", at, re.I):
            return "print"
    for at in at_rules:
        m = _MEDIA_SCHEME_RE.search(at)
        if m:
            return m.group(1).lower()
    m = _DATA_THEME_RE.search(selector)
    if m:
        return m.group(1).lower()
    return "base"


def _match_brace(css: str, open_idx: int) -> int:
    """Index of the '}' matching the '{' at open_idx; -1 when unbalanced."""
    depth = 0
    i = open_idx
    n = len(css)
    while i < n:
        ch = css[i]
        if ch in "\"'":
            j = css.find(ch, i + 1)
            i = n if j == -1 else j + 1
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return -1


def _parse_blocks(css: str, start: int, end: int, at_stack: List[str],
                  out: List[Tuple[str, str, List[str]]]) -> None:
    i = seg = start
    while i < end:
        ch = css[i]
        if ch in "\"'":
            j = css.find(ch, i + 1)
            i = end if j == -1 or j >= end else j + 1
            continue
        if ch == "{":
            prelude = " ".join(css[seg:i].split())
            close = _match_brace(css, i)
            if close == -1:
                close = end
            if prelude.startswith("@"):
                _parse_blocks(css, i + 1, close, at_stack + [prelude], out)
            else:
                out.append((prelude, css[i + 1:close], list(at_stack)))
            i = seg = close + 1
            continue
        i += 1


def iter_blocks(css: str) -> List[Tuple[str, str, List[str]]]:
    """(selector, body, enclosing at-rule preludes) for innermost rule blocks.

    At-rule blocks (``@media``, ``@supports``, ``@layer``, ``@container``) are
    descended into and their prelude is carried on the stack, so a
    ``prefers-color-scheme`` context reaches the declarations it wraps.
    """
    out: List[Tuple[str, str, List[str]]] = []
    _parse_blocks(css, 0, len(css), [], out)
    return out


def build_theme_maps(css_texts: Sequence[str]) -> Dict[str, Dict[str, str]]:
    """theme -> token -> raw value, base inherited by every other theme."""
    raw: Dict[str, Dict[str, str]] = {}
    for css in css_texts:
        clean = _blank_comments(css)
        for selector, body, ats in iter_blocks(clean):
            theme = _theme_of(selector, ats)
            bucket = raw.setdefault(theme, {})
            for m in _TOKEN_RE.finditer(body):
                bucket[m.group(1)] = m.group(2).strip()
    themes: Dict[str, Dict[str, str]] = {}
    for theme, toks in raw.items():
        if theme == "base" or not toks:
            continue
        merged = dict(raw.get("base", {}))
        merged.update(toks)
        themes[theme] = merged
    if raw.get("base"):
        themes.setdefault("base", dict(raw["base"]))
    return themes


# --------------------------------------------------------------------------
# Resolution.
# --------------------------------------------------------------------------
def _mix(parts: List[str], tokens: Dict[str, str], depth: int) -> RGBA:
    """CSS Color 5 §3: normalize percentages, premultiply, interpolate in
    sRGB, unpremultiply. Percentages are relative to each other — a missing
    one is the other's complement, both missing is 50/50 — and a sum below
    100% scales ALPHA by that sum (the missing weight is transparency).
    """
    head = parts[0].lower().replace(" ", "")
    if head not in ("insrgb", "srgb"):
        raise Unresolved(f"color-mix colour space {parts[0]!r} not srgb")
    if len(parts) != 3:
        raise Unresolved(f"color-mix needs 2 colours, got {len(parts) - 1}")

    def side(spec: str) -> Tuple[RGBA, Optional[float]]:
        toks = spec.split()
        pct = None
        if toks and toks[-1].endswith("%"):
            try:
                pct = float(toks[-1][:-1]) / 100.0
            except ValueError:
                pct = None
            else:
                if pct < 0:
                    raise Unresolved(f"negative color-mix percentage in {spec!r}")
                toks = toks[:-1]
        return resolve_value(" ".join(toks), tokens, depth + 1), pct

    (c1, p1), (c2, p2) = side(parts[1]), side(parts[2])
    if p1 is None and p2 is None:
        p1 = p2 = 0.5
    elif p1 is None:
        p1 = 1.0 - (p2 or 0.0)
    elif p2 is None:
        p2 = 1.0 - p1
    total = p1 + p2
    if total <= 0:
        # Spec: percentages summing to zero return transparent.
        return (0.0, 0.0, 0.0, 0.0)
    if total > 1.0:
        # Forced normalization: a sum above 100% scales both weights down
        # ("purple 80%, plum 80%" is the 50/50 mix, per CSS Color 5 §3.2).
        p1, p2 = p1 / total, p2 / total
    # Below 100% the weights stay as given: the missing weight is transparency,
    # so alpha comes out as the weighted sum, not a normalized average. Checked
    # against the spec's worked example (0.7/25% + 0.2/75% -> 0.53846 0.46154 0
    # / 0.325) and its 30%/30% alpha-0.6 example in the offline tests.
    alpha = c1[3] * p1 + c2[3] * p2
    if alpha <= 0.0:
        return (0.0, 0.0, 0.0, 0.0)
    channels = tuple((c1[i] * c1[3] * p1 + c2[i] * c2[3] * p2) / alpha
                     for i in range(3))
    return (channels[0], channels[1], channels[2], alpha)


def resolve_value(value: str, tokens: Dict[str, str], depth: int = 0) -> RGBA:
    v = " ".join(value.split()).strip().rstrip(";").strip()
    if depth > _MAX_DEPTH:
        raise Unresolved("var() chain depth/cycle guard")
    low = v.lower()
    if low.startswith("var("):
        m = _VAR_RE.match(v)
        if not m:
            raise Unresolved(f"malformed var(): {v!r}")
        name, fallback = m.group(1), m.group(2)
        if name in tokens:
            return resolve_value(tokens[name], tokens, depth + 1)
        if fallback is not None and fallback.strip():
            return resolve_value(fallback, tokens, depth + 1)
        raise Unresolved(f"undefined token {name}")
    if low.startswith("color-mix("):
        fm = _FN_RE.match(v)
        if not fm:
            raise Unresolved(f"malformed color-mix(): {v!r}")
        return _mix(_split_args(fm.group(2)), tokens, depth)
    if low.startswith("light-dark("):
        raise Unresolved("light-dark() is theme-conditional; declare the pair "
                         "per theme instead")
    if low == "currentcolor":
        raise Unresolved("currentColor is context-dependent")
    return parse_color(v)


def _side(token: str, tokens: Dict[str, str], label: str) -> RGBA:
    if token not in tokens:
        raise KeyError(f"{label} token {token} is declared by no theme")
    return resolve_value(tokens[token], tokens)


# --------------------------------------------------------------------------
# Pair evaluation.
# --------------------------------------------------------------------------
def _flag(row: dict, law: str, detail: str) -> None:
    row["law"], row["name"], row["detail"] = law, LAW_NAMES[law], detail


def _pair_row(pair: dict, theme: str, tokens: Dict[str, str]) -> dict:
    role = pair.get("role", "text")
    if role not in ROLES:
        raise ValueError(f"pair {pair.get('id')!r}: unknown role {role!r} "
                         f"(expected one of {', '.join(ROLES)})")
    row = {"pair": pair.get("id"), "theme": theme, "role": role,
           "fg": pair["fg"], "bg": pair["bg"], "under": pair.get("under"),
           "ratio": None, "law": None, "name": None, "detail": None}
    try:
        fg = _side(pair["fg"], tokens, "fg")
        bg = _side(pair["bg"], tokens, "bg")
        if bg[3] < 1.0:
            under = pair.get("under")
            if not under:
                raise Unresolved(
                    f"bg {pair['bg']} is translucent (alpha {bg[3]:.3f}) and "
                    "the pair declares no 'under' surface to composite over")
            bg = composite(bg, _side(under, tokens, "under"))
        if fg[3] < 1.0:
            fg = composite(fg, bg)
    except KeyError as exc:
        _flag(row, "E2", str(exc).strip("'"))
        return row
    except Unresolved as exc:
        _flag(row, "E1", str(exc))
        return row
    ratio = contrast_ratio(fg, bg)
    aa, aaa = AA[role], AAA[role]
    row["ratio"] = ratio
    row["aa"] = aa
    row["aaa"] = aaa
    row["margin_aa"] = ratio - aa
    if ratio < aa:
        _flag(row, "E3",
              f"{pair['fg']} on {pair['bg']} => {ratio:.2f}:1, below AA "
              f"({aa}:1) for {role}")
    elif aaa is not None and ratio < aaa:
        _flag(row, "A1",
              f"{pair['fg']} on {pair['bg']} => {ratio:.2f}:1, passes AA but "
              f"below AAA ({aaa}:1) for {role}")
    return row


def analyse(pairs: Sequence[dict], themes: Dict[str, Dict[str, str]]) -> dict:
    rows: List[dict] = []
    for pair in pairs:
        for theme in sorted(themes):
            rows.append(_pair_row(pair, theme, themes[theme]))
    rows.sort(key=lambda r: (str(r["pair"]), r["theme"]))

    findings: List[dict] = []
    by_pair: Dict[str, List[dict]] = {}
    for row in rows:
        by_pair.setdefault(str(row["pair"]), []).append(row)
    for pair_id, prows in sorted(by_pair.items()):
        judged = [r for r in prows if r["ratio"] is not None]
        for r in prows:
            if r["law"] in ("E1", "E2"):
                findings.append({"pair": pair_id, "theme": r["theme"],
                                 "law": r["law"], "name": LAW_NAMES[r["law"]],
                                 "severity": LAW_SEVERITY[r["law"]],
                                 "detail": r["detail"]})
        if judged:
            worst = min(judged, key=lambda r: r["ratio"])
            if worst["law"] in ("E3", "A1"):
                findings.append({"pair": pair_id, "theme": worst["theme"],
                                 "law": worst["law"], "name": LAW_NAMES[worst["law"]],
                                 "severity": LAW_SEVERITY[worst["law"]],
                                 "detail": worst["detail"]})
    errors = sum(1 for f in findings if f["severity"] == "error")
    advisories = sum(1 for f in findings if f["severity"] == "advisory")
    return {
        "schema": SCHEMA, "version": VERSION,
        "rows": rows, "findings": findings,
        "totals": {"pairs": len(pairs), "themes": len(themes),
                   "rows": len(rows), "errors": errors,
                   "advisories": advisories},
    }


# --------------------------------------------------------------------------
# Output.
# --------------------------------------------------------------------------
def render_json(report: dict) -> str:
    return json.dumps(report, indent=2, sort_keys=True) + "\n"


def render_md(report: dict, title: str) -> str:
    t = report["totals"]
    lines = [f"# {title}", "",
             f"Schema: `{SCHEMA}` v{VERSION}. Read-only, stdlib, offline. "
             "Errors move rc; advisories only with --strict.", "",
             "| pair | theme | role | fg | bg | ratio | verdict |",
             "|---|---|---|---|---|---|---|"]
    for r in report["rows"]:
        ratio = "—" if r["ratio"] is None else f"{r['ratio']:.2f}:1"
        verdict = "pass" if r["law"] is None else f"{r['law']} {r['name']}"
        lines.append(f"| {r['pair']} | {r['theme']} | {r['role']} | {r['fg']} | "
                     f"{r['bg']} | {ratio} | {verdict} |")
    lines.append("")
    if report["findings"]:
        lines.append("## Findings")
        lines.append("")
        for f in report["findings"]:
            lines.append(f"- {f['law']} ({f['severity']}) {f['pair']} / "
                         f"{f['theme']} — {f['name']}: {f['detail']}")
        lines.append("")
    lines.append(f"TOTAL: {t['pairs']} pair(s) x {t['themes']} theme(s), "
                 f"{t['errors']} error(s), {t['advisories']} advisory(ies).")
    return "\n".join(lines) + "\n"


# --------------------------------------------------------------------------
# CLI.
# --------------------------------------------------------------------------
def load_pairs(path: Path) -> List[dict]:
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read pairs manifest {path}: {exc}") from exc
    pairs = doc.get("pairs") if isinstance(doc, dict) else doc
    if not isinstance(pairs, list) or not pairs:
        raise ValueError(f"{path}: expected a non-empty 'pairs' list")
    for p in pairs:
        if not isinstance(p, dict) or "fg" not in p or "bg" not in p:
            raise ValueError(f"{path}: every pair needs 'fg' and 'bg' tokens")
        for key in ("fg", "bg", "under"):
            if key in p and p[key] is not None and not str(p[key]).startswith("--"):
                raise ValueError(f"{path}: {key} must be a custom property "
                                 f"(--name), got {p[key]!r}")
    return pairs


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="Report WCAG 2.2 contrast for declared fg/bg CSS "
                    "design-token pairs across the theme cascade.")
    ap.add_argument("files", nargs="*", help=".css files supplying tokens.")
    ap.add_argument("--root", action="append", default=[],
                    help="Directory of *.css to read (non-recursive). Repeatable.")
    ap.add_argument("--pairs", required=True,
                    help="JSON manifest: {\"pairs\":[{\"id\",\"fg\",\"bg\","
                         "\"role\",\"under\"}]}")
    ap.add_argument("--json", action="store_true", help="Emit JSON.")
    ap.add_argument("--out", default=None, help="Write output to PATH.")
    ap.add_argument("--strict", action="store_true",
                    help="Advisories also move rc to 1.")
    ap.add_argument("--quiet", action="store_true", help="Suppress stdout.")
    ap.add_argument("--title", default="Design-token pair contrast report",
                    help="Markdown title.")
    args = ap.parse_args(argv)

    targets: List[Path] = []
    for raw in args.files:
        path = Path(raw)
        if not path.is_file():
            print(f"error: not a file: {raw}", file=sys.stderr)
            return 2
        if path.suffix.lower() != ".css":
            print(f"error: expected a .css file: {raw}", file=sys.stderr)
            return 2
        targets.append(path)
    for root in args.root:
        root_path = Path(root)
        if not root_path.is_dir():
            print(f"error: not a directory: {root}", file=sys.stderr)
            return 2
        targets.extend(sorted(p for p in root_path.iterdir()
                              if p.is_file() and p.suffix.lower() == ".css"))
    if not targets:
        print("error: no .css files given (positional or --root)", file=sys.stderr)
        return 2

    try:
        pairs = load_pairs(Path(args.pairs))
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    texts: List[str] = []
    for path in targets:
        try:
            texts.append(path.read_text(encoding="utf-8", errors="replace"))
        except OSError as exc:
            print(f"error: cannot read {path}: {exc}", file=sys.stderr)
            return 2

    themes = build_theme_maps(texts)
    if not themes:
        print("error: no custom properties found in the given CSS", file=sys.stderr)
        return 2
    try:
        report = analyse(pairs, themes)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    text = render_json(report) if args.json else render_md(report, args.title)
    if args.out:
        try:
            Path(args.out).write_text(text, encoding="utf-8")
        except OSError as exc:
            print(f"error: cannot write {args.out}: {exc}", file=sys.stderr)
            return 2
    if not args.quiet:
        print(text, end="")
    if report["totals"]["errors"]:
        return 1
    if args.strict and report["totals"]["advisories"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
