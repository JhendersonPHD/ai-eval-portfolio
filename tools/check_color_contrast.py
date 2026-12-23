#!/usr/bin/env python3
"""FT5 W359 — portfolio color-contrast CSS token audit CLI (CSS -> MD).

Audits foreground/background token pairs of a stylesheet and computes the
WCAG 2.x contrast ratio for every rule block that declares BOTH a
`color` (foreground) and a `background-color` / `background`
(background).  Pure stdlib (regex), deterministic: no clock, no network,
no dogfood paths — the example fixture is a synthetic dark theme on
example.com colors only.

Scope: flat rule blocks only (no @media nesting); colors are `#rgb`,
`#rrggbb`, `#rrggbbaa`/`#rgba` (alpha channel ignored) or `var(--token)`
tokens resolved through the file's own `--name: <value>` map (chains
supported, depth-capped at 8 with a cycle guard).  Keyword / function
colors (currentColor, rgb(), named) are not colorized here — a pair
whose side resolves to neither hex nor var-chain-to-hex is skipped.

Laws (findings; each bumps the exit code to 1):
  C1 pair_below_aa
     Computed ratio < 4.5:1 — fails WCAG AA for normal text.
     Sources: https://ui-color-palette.com/glossary/wcag-contrast-ratio
     and https://www.accessitool.com/blog/wcag-color-contrast-requirements-explained-ratios-guide-2026
  C2 pair_below_aaa
     4.5:1 <= ratio < 7.0:1 — passes AA but fails AAA for normal text.
     Same sources as C1.
  C3 pair_undefined_var
     A pair side references a `var(--token)` that the file never defines
     (or a var chain deeper than 8 — cycle guard).  The ratio cannot be
     computed; one finding per unresolved side.
     Source: https://quorumlanguage.com/tutorials/accessibility/luminanceandcolorcontrast.html

Advisory (rc-neutral):
  A1 pair_passes_aaa
     Computed ratio >= 7.0:1 — the pair passes AAA for normal text.
     Informational; does not affect the exit code.

Formula (WCAG 2.x relative luminance): channel c/255 -> c <= 0.03928 ?
c/12.92 : ((c+0.055)/1.055)^2.4; L = 0.2126R + 0.7152G + 0.0722B;
ratio = (L_lighter + 0.05) / (L_darker + 0.05).
Source: https://www.w3.org/WAI/standards-guidelines/wcag/

Schema: l3-portfolio/color-contrast/v1.
Exit codes: 0 = clean, 1 = findings present, 2 = usage / IO error.

Searches (tier-1 cached router, 2026-12-23T05:4x):
  1. ui-color-palette.com/glossary/wcag-contrast-ratio — 4.5:1 (AA), 3:1 (large), 7:1 (AAA) explained.
  2. accessitool.com/blog/wcag-color-contrast-requirements-explained-ratios-guide-2026 — ratio requirements guide.
  3. quorumlanguage.com/tutorials/accessibility/luminanceandcolorcontrast.html — luminance + contrast math.
  4. w3.org/WAI/standards-guidelines/wcag/ — WCAG 2 overview (normative thresholds).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
REPORTS_DIR = REPO_ROOT / "reports"

SCHEMA = "l3-portfolio/color-contrast/v1"

_AA_NORMAL = 4.5
_AAA_NORMAL = 7.0
_MAX_VAR_DEPTH = 8

_VAR_RE = re.compile(r"var\(\s*(--[\w-]+)")
_HEX_RE = re.compile(r"#([0-9a-fA-F]{3,8})\b")
_TOKEN_RE = re.compile(r"(--[\w-]+)\s*:\s*([^;}]+)")
_BLOCK_RE = re.compile(r"([^{}/]+?)\{([^{}]*)\}")
_DECL_RE = re.compile(r"([-\w]+)\s*:\s*([^;}]*)")

_FG_PROPS = frozenset({"color"})
_BG_PROPS = frozenset({"background-color", "background"})


def _strip_comments(css: str) -> str:
    """Blank out /* */ comments, preserving every newline (line numbers)."""
    out = []
    i = 0
    n = len(css)
    while i < n:
        if css.startswith("/*", i):
            j = css.find("*/", i + 2)
            j = n if j == -1 else j + 2
            out.append("".join(ch if ch == "\n" else " " for ch in css[i:j]))
            i = j
        else:
            out.append(css[i])
            i += 1
    return "".join(out)


def hex_to_rgb(h: str) -> tuple:
    """#rgb / #rgba / #rrggbb / #rrggbbaa -> (r, g, b); alpha ignored."""
    h = h.lstrip("#")
    if len(h) in (3, 4):
        h = "".join(c * 2 for c in h[:3])
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def _lin(c: int) -> float:
    c /= 255.0
    return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4


def luminance(rgb: tuple) -> float:
    r, g, b = (_lin(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(fg: tuple, bg: tuple) -> float:
    l1 = luminance(fg)
    l2 = luminance(bg)
    if l1 < l2:
        l1, l2 = l2, l1
    return (l1 + 0.05) / (l2 + 0.05)


def _parse_tokens(css: str) -> dict:
    """--name -> raw value string (any value; chains resolved lazily)."""
    tokens = {}
    for m in _TOKEN_RE.finditer(css):
        tokens.setdefault(m.group(1), m.group(2).strip())
    return tokens


def _resolve_side(value: str, tokens: dict, depth: int = 0):
    """Declaration value -> (rgb | None, undefined_var | None).

    (rgb, None)   = resolved color.
    (None, name)  = var references an undefined token (or cycle guard).
    (None, None)  = neither hex nor var — not colorized here.
    """
    m = _VAR_RE.search(value)
    if m:
        name = m.group(1)
        if name not in tokens:
            return None, name
        if depth >= _MAX_VAR_DEPTH:
            return None, "%s (var chain depth/cycle)" % name
        return _resolve_side(tokens[name], tokens, depth + 1)
    hm = _HEX_RE.search(value)
    if hm:
        return hex_to_rgb(hm.group(1)), None
    return None, None


def _dedup_sorted(items):
    seen = set()
    out = []
    for it in items:
        k = (it["law"], it["line"], it["detail"])
        if k not in seen:
            seen.add(k)
            out.append(it)
    out.sort(key=lambda it: (it["law"], it["line"], it["detail"]))
    return out


def check(css: str) -> dict:
    cleaned = _strip_comments(css)
    tokens = _parse_tokens(cleaned)

    findings = []
    advisories = []
    tokens_seen = len(tokens)
    pairs_seen = 0
    pairs_computed = 0
    aa_pass = 0
    aaa_pass = 0

    for m in _BLOCK_RE.finditer(cleaned):
        selector = m.group(1).strip()
        body = m.group(2)
        fg = bg = None  # (prop, value, line)
        body_start = m.start(2)
        for dm in _DECL_RE.finditer(body):
            prop = dm.group(1).lower()
            value = dm.group(2).strip()
            if not value:
                continue
            line = 1 + cleaned[:body_start + dm.start()].count("\n")
            if prop in _FG_PROPS and fg is None:
                fg = (prop, value, line)
            elif prop in _BG_PROPS and bg is None:
                bg = (prop, value, line)
        if fg is None or bg is None:
            continue
        pairs_seen += 1

        fg_rgb, fg_undef = _resolve_side(fg[1], tokens)
        bg_rgb, bg_undef = _resolve_side(bg[1], tokens)

        for (prop, value, line), undef in ((fg, fg_undef), (bg, bg_undef)):
            if undef:
                findings.append({
                    "law": "pair_undefined_var",
                    "line": line,
                    "detail": "%s: %s %s references %s; the contrast ratio "
                              "cannot be computed" % (selector, prop, value,
                                                      undef),
                })

        if fg_undef or bg_undef or fg_rgb is None or bg_rgb is None:
            continue
        pairs_computed += 1
        ratio = contrast_ratio(fg_rgb, bg_rgb)
        if ratio >= _AAA_NORMAL:
            aaa_pass += 1
            aa_pass += 1
            advisories.append({
                "law": "pair_passes_aaa",
                "line": bg[2],
                "detail": "%s: %s on %s => %.2f:1, passes AAA (>= 7.0:1) "
                          "for normal text" % (selector, fg[1], bg[1], ratio),
            })
        elif ratio >= _AA_NORMAL:
            aa_pass += 1
            findings.append({
                "law": "pair_below_aaa",
                "line": bg[2],
                "detail": "%s: %s on %s => %.2f:1, passes AA but is below "
                          "AAA (7.0:1) for normal text"
                          % (selector, fg[1], bg[1], ratio),
            })
        else:
            findings.append({
                "law": "pair_below_aa",
                "line": bg[2],
                "detail": "%s: %s on %s => %.2f:1, below AA (4.5:1) for "
                          "normal text" % (selector, fg[1], bg[1], ratio),
            })

    findings = _dedup_sorted(findings)
    advisories = _dedup_sorted(advisories)

    by_law = {}
    for f in findings:
        by_law[f["law"]] = by_law.get(f["law"], 0) + 1
    by_code = {}
    for a in advisories:
        by_code[a["law"]] = by_code.get(a["law"], 0) + 1

    return {
        "schema": SCHEMA,
        "census": {
            "tokens_seen": tokens_seen,
            "pairs_seen": pairs_seen,
            "pairs_computed": pairs_computed,
            "aa_pass": aa_pass,
            "aaa_pass": aaa_pass,
        },
        "findings": findings,
        "advisories": advisories,
        "by_law": by_law,
        "by_code": by_code,
        "rc": 1 if findings else 0,
    }


def render_md(result: dict, source: str) -> str:
    c = result["census"]
    out = [
        "# Color contrast audit",
        "",
        "- Source: %s" % source,
        "- Schema: %s" % result["schema"],
        "- Census: tokens_seen=%d, pairs_seen=%d, pairs_computed=%d, "
        "aa_pass=%d, aaa_pass=%d" % (c["tokens_seen"], c["pairs_seen"],
                                     c["pairs_computed"], c["aa_pass"],
                                     c["aaa_pass"]),
        "",
        "## Findings (laws)",
        "",
    ]
    if result["findings"]:
        out.extend("- %s @ L%d: %s" % (f["law"], f["line"], f["detail"])
                   for f in result["findings"])
    else:
        out.append("- none")
    out.extend(["", "## Advisories (rc-neutral)", ""])
    if result["advisories"]:
        out.extend("- %s @ L%d: %s" % (a["law"], a["line"], a["detail"])
                   for a in result["advisories"])
    else:
        out.append("- none")
    out.append("")
    out.append("Verdict: %d finding(s), %d advisory(ies) - rc %d"
               % (len(result["findings"]), len(result["advisories"]),
                  result["rc"]))
    out.append("")
    return "\n".join(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        prog="check_color_contrast.py",
        description="Audit WCAG AA/AAA contrast ratios across CSS "
                    "foreground/background token pairs (CSS -> MD).")
    ap.add_argument("css", help="CSS file to audit")
    ap.add_argument("--json", action="store_true",
                    help="print the full result as JSON on stdout")
    ap.add_argument("--md", action="store_true",
                    help="write reports/color-contrast-audit.{md,json}")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress the human summary on stdout")
    args = ap.parse_args(argv)

    try:
        css = Path(args.css).read_text(encoding="utf-8")
    except OSError as exc:
        print("check_color_contrast: %s" % exc, file=sys.stderr)
        return 2

    result = check(css)

    if args.md:
        REPORTS_DIR.mkdir(parents=True, exist_ok=True)
        (REPORTS_DIR / "color-contrast-audit.md").write_text(
            render_md(result, args.css), encoding="utf-8")
        (REPORTS_DIR / "color-contrast-audit.json").write_text(
            json.dumps(result, indent=2) + "\n", encoding="utf-8")

    if args.json:
        print(json.dumps(result, indent=2))
    elif not args.quiet:
        c = result["census"]
        print("tokens=%d pairs=%d computed=%d aa_pass=%d aaa_pass=%d "
              "findings=%d advisories=%d"
              % (c["tokens_seen"], c["pairs_seen"], c["pairs_computed"],
                 c["aa_pass"], c["aaa_pass"],
                 len(result["findings"]), len(result["advisories"])))
        for f in result["findings"][:40]:
            print("  %s @ L%d: %s" % (f["law"], f["line"], f["detail"]))
        for a in result["advisories"][:40]:
            print("  (advisory) %s @ L%d: %s" % (a["law"], a["line"],
                                                 a["detail"]))

    return result["rc"]


if __name__ == "__main__":
    raise SystemExit(main())