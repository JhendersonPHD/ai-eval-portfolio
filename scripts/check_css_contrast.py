#!/usr/bin/env python3
"""Wave 74 (2026-12-21) — WCAG 2.2 AA token-pair contrast verifier for landing.css.

`site/landing.css` declares its palette twice: `:root` (the dark theme) and
`[data-theme=light]`. Every colour in the file is a custom property, and the
*only* thing a stylesheet can guarantee is a TOKEN PAIR — a foreground token
painted on a surface token. This CLI checks exactly those pairs, offline,
without a browser:

  SC 1.4.3 Contrast (Minimum) — text tokens on surface tokens need 4.5:1
    <https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html>
  SC 1.4.11 Non-text Contrast — tokens that identify a control boundary or a
    state need 3:1
    <https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html>

Three laws the pair set encodes (each measured against the shipped file, not
assumed):

  * Translucent tokens are COMPOSITED source-over onto the opaque backdrop the
    way the browser paints them. Every `--l-line*` and `--l-*-soft` value is an
    `rgba(...)`; reading its raw channels as if opaque would report a hairline
    as pure white on white and call it 21:1.
  * Only tokens the stylesheet actually paints as TEXT are held to 4.5:1.
    `--l-ro` is used for `stroke` / `text-decoration-color` only, so it is a
    non-text token and is held to 3:1.
  * `--l-line` is the card/panel hairline. SC 1.4.11 exempts decoration, so a
    failing `--l-line` is reported as an ADVISORY (exit 0) unless `--strict-ui`
    is passed. Control boundaries (`--l-line-2`, `--l-line-3`, which carry the
    `:hover` state) are violations.

Relative luminance follows the SC 1.4.3 note: linearise each sRGB channel with
the 0.04045 breakpoint, then `L = 0.2126 R + 0.7152 G + 0.0722 B`. (The legacy
0.03928 breakpoint used by older harnesses selects the same branch for all 256
8-bit channel values, so the two are equivalent on any colour this file can
declare.) Compositing is done in float and never rounded to 8 bits: the ratio
is then a pure function of the declared tokens and cannot drift between engines.

Exit codes: `0` = no violations, `2` = violations found, `1` = usage / IO /
malformed-stylesheet error (a missing theme block or an unparsable role token
is an ERROR, never a silent pass).

Offline and deterministic: stdlib only, no network, no browser, no writes.
Pure functions (`parse_color`, `composite`, `contrast_ratio`, `check_css`) are
importable for pytest pins (see `test_wave74_check_css_contrast_pins.py`).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

REPO = Path(__file__).resolve().parent.parent
DEFAULT_CSS = REPO / "site" / "landing.css"

# WCAG 2.2 Level AA thresholds.
AA_TEXT = 4.5   # SC 1.4.3, normal-size text
AA_UI = 3.0     # SC 1.4.11, non-text (control boundaries, state indicators)

THEMES: Tuple[Tuple[str, str], ...] = (
    ("dark", ":root"),
    ("light", "[data-theme=light]"),
)

SURFACES = ("--l-bg", "--l-bg-2", "--l-panel", "--l-panel-2", "--l-panel-3")
TEXT_TOKENS = ("--l-fg", "--l-fg-2", "--l-muted", "--l-dim",
               "--l-em", "--l-cy", "--l-am")
UI_TOKENS = ("--l-line-2", "--l-line-3", "--l-ro")
DECORATIVE_TOKENS = ("--l-line",)
UI_SURFACES = ("--l-bg", "--l-panel", "--l-panel-2")
# Accent text painted on its own translucent tint, composited over the panel.
TINT_PAIRS = (("--l-em", "--l-em-soft"),
              ("--l-cy", "--l-cy-soft"),
              ("--l-am", "--l-am-soft"))
TINT_BACKDROP = "--l-panel"

ROLE_TOKENS: Tuple[str, ...] = tuple(dict.fromkeys(
    SURFACES + TEXT_TOKENS + UI_TOKENS + DECORATIVE_TOKENS
    + tuple(tint for _, tint in TINT_PAIRS)
))

RGB = Tuple[float, float, float]
RGBA = Tuple[float, float, float, float]


class ContrastError(ValueError):
    """The stylesheet cannot be audited (missing block / missing / bad token)."""


# ---------------------------------------------------------------- colour ----

_HEX_RE = re.compile(r"#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})")
_FUNC_RE = re.compile(r"rgba?\(\s*([^()]*)\)")


def parse_color(value: object) -> Optional[RGBA]:
    """`#rgb` / `#rrggbb` / `rgb()` / `rgba()` -> (r, g, b, alpha) in 0..255, 0..1.

    Returns ``None`` for anything else (a `var()` reference, a shadow value, a
    length, an empty string) so the caller can decide whether that is an error.
    """
    if not isinstance(value, str):
        return None
    text = value.strip()
    hex_match = _HEX_RE.fullmatch(text)
    if hex_match:
        digits = text[1:]
        if len(digits) == 3:
            digits = "".join(ch * 2 for ch in digits)
        return (float(int(digits[0:2], 16)),
                float(int(digits[2:4], 16)),
                float(int(digits[4:6], 16)),
                1.0)
    func_match = _FUNC_RE.fullmatch(text)
    if func_match:
        parts = [p.strip() for p in re.split(r"[,/]", func_match.group(1)) if p.strip()]
        if len(parts) not in (3, 4):
            return None
        try:
            channels = [float(p) for p in parts[:3]]
            alpha = float(parts[3]) if len(parts) == 4 else 1.0
        except ValueError:
            return None
        if any(not 0.0 <= c <= 255.0 for c in channels) or not 0.0 <= alpha <= 1.0:
            return None
        return (channels[0], channels[1], channels[2], alpha)
    return None


def composite(fg: RGBA, bg: Sequence[float]) -> RGB:
    """Source-over: what the browser paints for `fg` on the opaque `bg`."""
    base = (float(bg[0]), float(bg[1]), float(bg[2]))
    alpha = fg[3]
    if alpha >= 1.0:
        return (float(fg[0]), float(fg[1]), float(fg[2]))
    return tuple(fg[i] * alpha + base[i] * (1.0 - alpha) for i in range(3))  # type: ignore[return-value]


def relative_luminance(rgb: Sequence[float]) -> float:
    """SC 1.4.3 note: linearised sRGB, then 0.2126 R + 0.7152 G + 0.0722 B."""
    linear = []
    for channel in rgb[:3]:
        v = float(channel) / 255.0
        linear.append(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4)
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast_ratio(a: Sequence[float], b: Sequence[float]) -> float:
    """`(L1 + 0.05) / (L2 + 0.05)` with L1 the lighter of the two."""
    la, lb = relative_luminance(a), relative_luminance(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


# ------------------------------------------------------------ stylesheet ----

_DECL_RE = re.compile(r"(--l-[a-z0-9-]+)\s*:\s*([^;]+);")


def _theme_block(text: str, selector: str) -> Dict[str, str]:
    """Declarations of the first `selector { ... }` block that is a token block."""
    pattern = re.compile(r"(?<![\w-])" + re.escape(selector) + r"\s*\{([^}]*)\}")
    match = pattern.search(text)
    if not match:
        raise ContrastError(f"missing theme block: {selector}")
    return {name: value.strip() for name, value in _DECL_RE.findall(match.group(1))}


def theme_tokens(text: str) -> Dict[str, Dict[str, RGBA]]:
    """`{theme: {token: rgba}}` for both themes; raises on a missing/bad role token."""
    out: Dict[str, Dict[str, RGBA]] = {}
    for theme, selector in THEMES:
        block = _theme_block(text, selector)
        parsed: Dict[str, RGBA] = {}
        for token in ROLE_TOKENS:
            if token not in block:
                raise ContrastError(f"{theme}: missing role token {token}")
            colour = parse_color(block[token])
            if colour is None:
                raise ContrastError(
                    f"{theme}: role token {token} is not a colour: {block[token]!r}")
            parsed[token] = colour
        out[theme] = parsed
    return out


# ----------------------------------------------------------------- report ----

@dataclass(frozen=True)
class Pair:
    theme: str
    fg: str
    bg: str            # token name, or "<tint>@<backdrop>" for a composited tint
    criterion: str     # "text" (SC 1.4.3) | "ui" (SC 1.4.11)
    threshold: float
    ratio: float
    passes: bool
    severity: str      # consequence of failing: "violation" | "advisory"
    fg_value: str
    bg_value: str

    def as_dict(self) -> Dict[str, object]:
        return {
            "theme": self.theme,
            "fg": self.fg,
            "bg": self.bg,
            "criterion": self.criterion,
            "threshold": self.threshold,
            "ratio": round(self.ratio, 4),
            "passes": self.passes,
            "severity": self.severity,
            "fg_value": self.fg_value,
            "bg_value": self.bg_value,
        }


@dataclass(frozen=True)
class Report:
    pairs: Tuple[Pair, ...]
    violations: Tuple[Pair, ...]
    advisories: Tuple[Pair, ...]

    def counts(self) -> Dict[str, int]:
        return {"pairs": len(self.pairs),
                "violations": len(self.violations),
                "advisories": len(self.advisories)}


def _pair(theme: str, fg: str, bg_label: str, criterion: str,
          fg_value: str, bg_value: str,
          fg_rgb: Sequence[float], bg_rgb: Sequence[float]) -> Pair:
    threshold = AA_TEXT if criterion == "text" else AA_UI
    ratio = contrast_ratio(fg_rgb, bg_rgb)
    return Pair(
        theme=theme, fg=fg, bg=bg_label, criterion=criterion, threshold=threshold,
        ratio=ratio, passes=ratio >= threshold,
        severity="advisory" if fg in DECORATIVE_TOKENS else "violation",
        fg_value=fg_value, bg_value=bg_value,
    )


def check_css(text: str, strict_ui: bool = False) -> Report:
    """Audit every token pair the stylesheet can paint, in both themes."""
    tokens = theme_tokens(text)
    pairs: List[Pair] = []
    for theme, _selector in THEMES:
        theme_tokens_ = tokens[theme]

        for fg in TEXT_TOKENS:
            for bg in SURFACES:
                pairs.append(_pair(
                    theme, fg, bg, "text",
                    _raw(text, theme, fg), _raw(text, theme, bg),
                    composite(theme_tokens_[fg], theme_tokens_[bg]),
                    theme_tokens_[bg][:3]))

        backdrop = theme_tokens_[TINT_BACKDROP]
        for fg, tint in TINT_PAIRS:
            painted_bg = composite(theme_tokens_[tint], backdrop)
            pairs.append(_pair(
                theme, fg, f"{tint}@{TINT_BACKDROP}", "text",
                _raw(text, theme, fg), _raw(text, theme, tint),
                composite(theme_tokens_[fg], painted_bg),
                painted_bg))

        for fg in UI_TOKENS + DECORATIVE_TOKENS:
            for bg in UI_SURFACES:
                pairs.append(_pair(
                    theme, fg, bg, "ui",
                    _raw(text, theme, fg), _raw(text, theme, bg),
                    composite(theme_tokens_[fg], theme_tokens_[bg]),
                    theme_tokens_[bg][:3]))

    order = lambda p: (p.theme, p.fg, p.bg)  # noqa: E731
    pairs.sort(key=order)
    blocking = [p for p in pairs
                if not p.passes and (strict_ui or p.severity == "violation")]
    advisories = [p for p in pairs if not p.passes and p.severity == "advisory"]
    return Report(tuple(pairs), tuple(blocking), tuple(advisories))


_RAW_CACHE: Dict[Tuple[int, str, str], str] = {}


def _raw(text: str, theme: str, token: str) -> str:
    """The declared value, for the report (so a reader sees the token, not a float)."""
    key = (id(text), theme, token)
    if key not in _RAW_CACHE:
        selector = dict(THEMES)[theme]
        _RAW_CACHE[key] = _theme_block(text, selector).get(token, "")
    return _RAW_CACHE[key]


# -------------------------------------------------------------------- CLI ----

def _render_text(report: Report, css_path: Path, strict_ui: bool) -> str:
    counts = report.counts()
    lines = [f"check_css_contrast: {css_path} — WCAG 2.2 AA "
             f"(text {AA_TEXT}:1, non-text {AA_UI}:1"
             f"{', strict-ui' if strict_ui else ''})",
             f"  pairs checked : {counts['pairs']}",
             f"  violations    : {counts['violations']}",
             f"  advisories    : {counts['advisories']} "
             f"(decorative hairlines, SC 1.4.11 exemption)"]
    for label, group in (("VIOLATIONS", report.violations),
                         ("ADVISORIES", report.advisories)):
        if not group:
            continue
        lines.append(f"  {label}:")
        for p in group:
            lines.append(
                f"    [{p.criterion}] {p.theme} {p.fg} ({p.fg_value}) on {p.bg} "
                f"({p.bg_value}) = {p.ratio:.3f}:1 < {p.threshold}:1")
    if not report.violations:
        lines.append("  VIOLATIONS     : 0 — every audited token pair passes")
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--css", type=Path, default=DEFAULT_CSS,
                    help=f"stylesheet to audit (default: {DEFAULT_CSS})")
    ap.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    ap.add_argument("--strict-ui", action="store_true",
                    help="treat advisory decorative hairlines as violations")
    args = ap.parse_args(argv)

    try:
        text = args.css.read_text(encoding="utf-8")
    except OSError as exc:
        print(f"check_css_contrast: cannot read {args.css}: {exc}", file=sys.stderr)
        return 1
    try:
        report = check_css(text, strict_ui=args.strict_ui)
    except ContrastError as exc:
        print(f"check_css_contrast: {args.css}: {exc}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps({
            "css": str(args.css),
            "standard": "WCAG 2.2 AA",
            "thresholds": {"text": AA_TEXT, "ui": AA_UI},
            "strict_ui": bool(args.strict_ui),
            "counts": report.counts(),
            "violations": [p.as_dict() for p in report.violations],
            "advisories": [p.as_dict() for p in report.advisories],
        }, indent=1, sort_keys=True))
    else:
        print(_render_text(report, args.css, bool(args.strict_ui)))
    return 2 if report.violations else 0


if __name__ == "__main__":
    sys.exit(main())
