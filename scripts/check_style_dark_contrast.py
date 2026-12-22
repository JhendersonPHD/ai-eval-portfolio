#!/usr/bin/env python3
"""Wave 162 (2026-12-22) — WCAG 2.2 AA contrast audit for the shared
``site/style.css``.

``check_css_contrast.py`` (wave 74) audits ``site/landing.css`` against a
HAND-DECLARED ``--l-*`` token-pair matrix. ``style.css`` is the shared sheet
for every other page and declares no ``--l-*`` roles, so that matrix does not
apply. This CLI derives its pair set from what the stylesheet actually paints:

  * a rule block that sets BOTH a ``background``/``background-color`` and a
    ``color`` is a TEXT pair (SC 1.4.3, 4.5:1);
  * a rule block that sets a ``border*`` over a background is a UI /
    control-boundary pair (SC 1.4.11, 3:1);
  * token values come from the theme block governing the rule — ``:root``
    (dark), ``[data-theme=light]``, and the ``@media print`` ``:root``
    override. A rule written once is audited under every theme that resolves
    it, because ``[data-theme=light]`` re-declares the same token NAMES.

SOUNDNESS RULE — a pair is only measured when its backdrop is knowable. A
``color-mix(in srgb, var(--accent) 8%, transparent)`` background is a
TRANSLUCENT tint painted over an ancestor surface this rule does not
declare; measuring it as if the tint were the opaque ``--accent`` fabricates
a 1.0:1 ratio out of nothing. Such pairs are reported under ``unresolved``
with ``reason="translucent_backdrop"`` and never counted as failures.
Gradients are likewise unresolved. A ``color-mix`` whose partner IS an opaque
token (``color-mix(in srgb, var(--ok) 8%, var(--panel))``) resolves exactly.

Thresholds:
  SC 1.4.3 Contrast (Minimum)  text  4.5:1
    <https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html>
  SC 1.4.11 Non-text Contrast  UI    3:1
    <https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html>

Relative luminance follows the SC 1.4.3 note (0.04045 breakpoint, then
``L = 0.2126 R + 0.7152 G + 0.0722 B``). Translucent FOREGROUNDS are
composited source-over onto the resolved opaque backdrop the way a browser
paints them; the composite is never rounded to 8 bits, so the ratio is a
pure function of the declared values.

Exit codes: ``0`` = every measured pair meets its floor, ``1`` = at least one
pair fails, ``2`` = usage / IO / unparsable-stylesheet error. A missing theme
block is an ERROR, never a silent pass. ``--advisory-ui`` downgrades SC
1.4.11 failures to non-blocking (exit 0) for the decorative-hairline case;
text failures always block.

Offline, deterministic, stdlib only: no network, no browser, no writes.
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
DEFAULT_CSS = REPO / "site" / "style.css"

SCHEMA = "l3-portfolio/style-contrast/v2"

AA_TEXT = 4.5   # SC 1.4.3
AA_UI = 3.0     # SC 1.4.11

THEMES: Tuple[Tuple[str, str], ...] = (
    ("dark", ":root"),
    ("light", "[data-theme=light]"),
    ("print", ":root,[data-theme=dark],[data-theme=light]"),
)

RGB = Tuple[float, float, float]
RGBA = Tuple[float, float, float, float]


class ContrastError(ValueError):
    """The stylesheet cannot be audited (missing block / unbalanced braces)."""


# ---------------------------------------------------------------- colour ----

_HEX_RE = re.compile(r"#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})")
_FUNC_RE = re.compile(r"rgba?\(\s*([^()]*)\)")
_VAR_RE = re.compile(r"var\(\s*(--[A-Za-z0-9_-]+)\s*(?:,\s*([^()]*))?\)")
_MIX_RE = re.compile(r"color-mix\(\s*in\s+srgb\s*,(.+)\)\s*$", re.I)


def parse_color(value: object) -> Optional[RGBA]:
    """``#rgb`` / ``#rrggbb`` / ``rgb()`` / ``rgba()`` -> (r, g, b, a).

    ``None`` for anything else (a ``var()``, a length, an empty string) so the
    caller decides whether that is an error.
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
        parts = [p.strip() for p in re.split(r"[,/]", func_match.group(1))
                 if p.strip()]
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
    """Source-over: what a browser paints for ``fg`` over an opaque ``bg``."""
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
    """``(L1 + 0.05) / (L2 + 0.05)`` with L1 the lighter of the two."""
    la, lb = relative_luminance(a), relative_luminance(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


# ------------------------------------------------------- value resolution ----

def _split_top(text: str) -> List[str]:
    """Split on commas that are not inside parentheses."""
    parts, depth, buf = [], 0, []
    for ch in text:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append("".join(buf))
            buf = []
        else:
            buf.append(ch)
    parts.append("".join(buf))
    return [p.strip() for p in parts if p.strip()]


def _component(text: str, declared: Dict[str, str],
               seen: frozenset) -> Optional[Tuple[RGBA, Optional[float]]]:
    """``<color> [P%]`` -> (rgba, percent-or-None). ``transparent`` is alpha 0."""
    words = text.split()
    pct: Optional[float] = None
    if words and words[-1].endswith("%"):
        try:
            pct = float(words[-1][:-1])
        except ValueError:
            return None
        words = words[:-1]
    colour = " ".join(words)
    if colour.lower() == "transparent":
        return ((0.0, 0.0, 0.0, 0.0), pct)
    rgba = parse_value(colour, declared, seen)
    return (rgba, pct) if rgba is not None else None


def parse_value(value: str, declared: Dict[str, str],
                seen: frozenset = frozenset()) -> Optional[RGBA]:
    """Resolve a CSS colour expression: literal, ``var()``, or ``color-mix()``.

    ``var()`` chains are followed with cycle detection and the declared
    fallback is honoured. ``color-mix(in srgb, A p1, B p2)`` mixes
    PREMULTIPLIED, per CSS Color 5: percentages default to the complement
    (50/50 when neither is given) and are normalised to sum to 100.
    """
    text = value.strip()
    direct = parse_color(text)
    if direct is not None:
        return direct
    var_match = _VAR_RE.fullmatch(text)
    if var_match:
        token = var_match.group(1)
        if token in seen:
            return None                              # cycle
        raw = declared.get(token)
        if raw is not None:
            inner = parse_value(raw, declared, seen | {token})
            if inner is not None:
                return inner
        fallback = var_match.group(2)
        return parse_value(fallback, declared, seen) if fallback else None
    mix_match = _MIX_RE.fullmatch(text)
    if mix_match:
        parts = _split_top(mix_match.group(1))
        if len(parts) != 2:
            return None
        a = _component(parts[0], declared, seen)
        b = _component(parts[1], declared, seen)
        if a is None or b is None:
            return None
        (c1, p1), (c2, p2) = a, b
        if p1 is None and p2 is None:
            p1 = p2 = 50.0
        elif p1 is None:
            p1 = 100.0 - p2  # type: ignore[operator]
        elif p2 is None:
            p2 = 100.0 - p1
        total = p1 + p2
        if total <= 0.0:
            return None
        w1, w2 = p1 / total, p2 / total
        alpha = c1[3] * w1 + c2[3] * w2
        if alpha <= 0.0:
            return (0.0, 0.0, 0.0, 0.0)
        rgb = tuple((c1[i] * c1[3] * w1 + c2[i] * c2[3] * w2) / alpha
                    for i in range(3))
        return (rgb[0], rgb[1], rgb[2], alpha)
    return None


_IMPORTANT_RE = re.compile(r"\s*!\s*important\s*$", re.I)
_CANDIDATE_RE = re.compile(
    r"color-mix\((?:[^()]|\([^()]*\))*\)"
    r"|var\((?:[^()]|\([^()]*\))*\)"
    r"|rgba?\([^()]*\)"
    r"|#[0-9a-fA-F]{3,6}\b"
    r"|\btransparent\b"
    r"|\bcurrentcolor\b",
    re.I)
_GRADIENT_RE = re.compile(r"(?:linear|radial|conic)-gradient\(", re.I)


def colour_of(value: str, declared: Dict[str, str]) -> Optional[RGBA]:
    """The colour component of a declaration value.

    Handles shorthands (``border: 1px solid var(--line)``) and ``!important``
    by taking the FIRST candidate that resolves to a colour. ``currentColor``
    resolves to nothing — the cascade, not this rule, decides it.
    """
    text = _IMPORTANT_RE.sub("", value).strip()
    direct = parse_value(text, declared)
    if direct is not None:
        return direct
    for candidate in _CANDIDATE_RE.findall(text):
        if candidate.lower() == "currentcolor":
            continue
        rgba = parse_value(candidate, declared)
        if rgba is not None:
            return rgba
    return None


# ------------------------------------------------------------ stylesheet ----

@dataclass(frozen=True)
class Rule:
    """One declaration block, with the at-rule context that scopes it."""
    selector: str
    body: str
    at_context: Tuple[str, ...]

    @property
    def in_print(self) -> bool:
        return any(a.lower().startswith("@media print") for a in self.at_context)

    def themes(self) -> Tuple[str, ...]:
        """Themes under which this block's values resolve."""
        if self.in_print:
            return ("print",)
        sel = self.selector
        if "[data-theme=light]" in sel and "[data-theme=dark]" not in sel:
            return ("light",)
        if "[data-theme=dark]" in sel and "[data-theme=light]" not in sel:
            return ("dark",)
        return ("dark", "light")


def strip_comments(text: str) -> str:
    return re.sub(r"/\*.*?\*/", " ", text, flags=re.S)


def iter_rules(text: str) -> List[Rule]:
    """Every declaration block with its at-rule stack, comments removed."""
    clean = strip_comments(text)
    rules: List[Rule] = []
    stack: List[Tuple[str, str]] = []
    buf: List[str] = []
    for token in re.findall(r"@[\w-]+[^{}]*\{|\{|\}|[^{}]+", clean):
        if token == "{":
            prelude = " ".join("".join(buf).split())
            buf = []
            stack.append(("at" if prelude.startswith("@") else "rule", prelude))
        elif token == "}":
            if not stack:
                raise ContrastError("unbalanced '}' in stylesheet")
            kind, prelude = stack.pop()
            if kind == "rule":
                rules.append(Rule(prelude, "".join(buf),
                                  tuple(p for k, p in stack if k == "at")))
                buf = []
        else:
            buf.append(token)
    if stack:
        raise ContrastError("unbalanced '{' in stylesheet")
    return rules


_DECL_RE = re.compile(r"(--[A-Za-z0-9_-]+)\s*:\s*([^;]+)\s*(?:;|\Z)")


def theme_tokens(rules: Sequence[Rule]) -> Dict[str, Dict[str, str]]:
    """``{theme: {token: declared value}}`` from the theme blocks.

    ``dark`` and ``light`` are always required: an audit that silently skips a
    theme would report a clean sheet it never read. ``print`` is required only
    when the sheet actually has ``@media print`` rules, since a sheet with no
    print block has nothing for that theme to resolve.
    """
    has_print_rules = any(rule.in_print for rule in rules)
    declared: Dict[str, Dict[str, str]] = {}
    for theme, selector in THEMES:
        if theme == "print" and not has_print_rules:
            continue
        found: Optional[Dict[str, str]] = None
        for rule in rules:
            if rule.selector.strip() != selector:
                continue
            if rule.in_print != (theme == "print"):
                continue
            decls = _DECL_RE.findall(rule.body)
            if decls:
                found = {name: value.strip() for name, value in decls}
                break
        if found is None:
            raise ContrastError(f"missing theme block for {theme}: {selector}")
        declared[theme] = found
    return declared


# A declaration whose property is background*, a border*, or exactly `color`.
# `(?<![\w-])` keeps `background-color`, `border-color` and `accent-color`
# from being mis-read as the `color` property.
# The final declaration of a block may omit its semicolon (CSS allows it), so
# the terminator is `;` or end-of-body — never `[^;{}]+;` alone, which silently
# drops every such declaration.
_PROP_RE = re.compile(
    r"(?<![\w-])(background(?:-color)?|border(?:-(?:top|right|bottom|left))?"
    r"(?:-color)?|color)\s*:\s*([^;{}]+?)\s*(?:;|\Z)")


@dataclass(frozen=True)
class Declaration:
    prop: str
    value: str

    @property
    def kind(self) -> str:
        if self.prop.startswith("background"):
            return "bg"
        if self.prop.startswith("border"):
            return "ui"
        return "text"


def declarations(body: str) -> List[Declaration]:
    return [Declaration(p, " ".join(v.split()))
            for p, v in _PROP_RE.findall(body)]


# ----------------------------------------------------------------- report ----

def _css_hex(rgb: Sequence[float]) -> str:
    """Render a resolved colour as ``#rrggbb`` (display only; never re-parsed)."""
    return "#" + "".join(f"{max(0, min(255, round(c))):02x}" for c in rgb[:3])


@dataclass(frozen=True)
class Pair:
    theme: str
    selector: str
    fg: str
    bg: str
    criterion: str          # "text" (SC 1.4.3) | "ui" (SC 1.4.11)
    threshold: float
    ratio: float
    passes: bool
    fg_value: str
    bg_value: str

    def as_dict(self) -> Dict[str, object]:
        return {
            "theme": self.theme,
            "selector": self.selector,
            "fg": self.fg,
            "bg": self.bg,
            "criterion": self.criterion,
            "threshold": self.threshold,
            "ratio": round(self.ratio, 4),
            "passes": self.passes,
            "fg_value": self.fg_value,
            "bg_value": self.bg_value,
        }


def _measure(theme: str, selector: str, fg_decl: Declaration,
             bg_decl: Declaration, criterion: str,
             declared: Dict[str, str]) -> Optional[Pair]:
    bg_rgba = colour_of(bg_decl.value, declared)
    if bg_rgba is None or bg_rgba[3] < 1.0:
        return None                     # backdrop not knowable here
    fg_rgba = colour_of(fg_decl.value, declared)
    if fg_rgba is None:
        return None
    bg_rgb = (bg_rgba[0], bg_rgba[1], bg_rgba[2])
    ratio = contrast_ratio(composite(fg_rgba, bg_rgb), bg_rgb)
    threshold = AA_TEXT if criterion == "text" else AA_UI
    return Pair(theme, selector, fg_decl.value, bg_decl.value, criterion,
                threshold, ratio, ratio >= threshold,
                _css_hex(composite(fg_rgba, bg_rgb)), _css_hex(bg_rgb))


_THEME_SCOPE_RE = re.compile(r"^\[data-theme=(light|dark)\]\s*(.+)$")


def _selector_parts(selector: str) -> List[str]:
    return [" ".join(p.split()) for p in selector.split(",") if p.strip()]


def theme_overrides(rules: Sequence[Rule]) -> Dict[Tuple[str, str], Dict[str, Declaration]]:
    """``{(theme, subject selector): {kind: winning declaration}}``.

    A theme-scoped block (``[data-theme=light] .skip-link { color:#fff }``)
    re-declares a property for a subject selector the base sheet already
    styles. Pairing the base block's literal with the light theme's token
    value reports a failure the cascade never paints, so the override wins
    here — matching CSS, where the attribute selector is more specific and
    later in the sheet. Only single-subject theme-scoped blocks are treated as
    overrides; anything more exotic stays a plain block and is audited as
    written.
    """
    out: Dict[Tuple[str, str], Dict[str, Declaration]] = {}
    for rule in rules:
        if rule.in_print:
            continue
        match = _THEME_SCOPE_RE.fullmatch(rule.selector.strip())
        if match is None:
            continue
        theme, subject = match.group(1), " ".join(match.group(2).split())
        if "," in subject or subject in ("*", ":root"):
            continue
        slot = out.setdefault((theme, subject), {})
        for decl in declarations(rule.body):
            slot[decl.kind] = decl          # last declaration wins
    return out


def _effective(decls: Sequence[Declaration],
               override: Dict[str, Declaration]) -> Dict[str, Declaration]:
    """Last declaration per kind, then the theme-scoped override on top."""
    effective: Dict[str, Declaration] = {}
    for decl in decls:
        effective[decl.kind] = decl
    effective.update(override)
    return effective


def check_css(text: str) -> Dict[str, object]:
    """Audit a stylesheet's rule-derived colour pairs. Pure function."""
    rules = iter_rules(text)
    declared = theme_tokens(rules)
    overrides = theme_overrides(rules)
    pairs: List[Pair] = []
    advisories: List[Dict[str, str]] = []
    unresolved: List[Dict[str, str]] = []
    for rule in rules:
        if rule.in_print:
            base = [d for d in declarations(rule.body) if d.kind == "bg"]
            if not base:
                continue
            subject_parts: List[str] = []
        else:
            subject_parts = _selector_parts(rule.selector)
        for theme in rule.themes():
            decl = declared[theme]
            override: Dict[str, Declaration] = {}
            for subject in subject_parts:
                override.update(overrides.get((theme, subject), {}))
            effective = _effective(declarations(rule.body), override)
            bg = effective.get("bg")
            if bg is None:
                continue
            if _GRADIENT_RE.search(bg.value):
                unresolved.append({"theme": theme, "selector": rule.selector,
                                   "prop": bg.prop, "value": bg.value,
                                   "reason": "gradient_backdrop"})
                continue
            bg_rgba = colour_of(bg.value, decl)
            if bg_rgba is None:
                unresolved.append({"theme": theme, "selector": rule.selector,
                                   "prop": bg.prop, "value": bg.value,
                                   "reason": "unresolvable_background"})
                continue
            if bg_rgba[3] < 1.0:
                unresolved.append({"theme": theme, "selector": rule.selector,
                                   "prop": bg.prop, "value": bg.value,
                                   "reason": "translucent_backdrop"})
                continue
            for kind in ("text", "ui"):
                fg = effective.get(kind)
                if fg is None:
                    continue
                pair = _measure(theme, rule.selector, fg, bg, kind, decl)
                if pair is None:
                    unresolved.append({"theme": theme, "selector": rule.selector,
                                       "prop": fg.prop, "value": fg.value,
                                       "reason": "unresolvable_foreground"})
                    continue
                pairs.append(pair)
    pairs.sort(key=lambda p: (p.passes, p.theme, p.criterion, p.selector,
                              p.fg, p.bg))
    failures: List[Pair] = []
    for pair in pairs:
        if pair.passes:
            continue
        if pair.criterion == "ui" and pair.ratio == 1.0:
            # SC 1.4.11: a border that does not interfere with identifying the
            # component is subsumed into the colour closest in luminance. A
            # border painted the same colour as its own background is exactly
            # that, so it is reported, not counted.
            advisories.append({
                "theme": pair.theme, "selector": pair.selector,
                "fg": pair.fg, "bg": pair.bg, "ratio": "1.0",
                "reason": "border_subsumed_by_own_background",
            })
            continue
        failures.append(pair)
    return {
        "schema": SCHEMA,
        "pairs": pairs,
        "failures": failures,
        "advisories": advisories,
        "unresolved": unresolved,
        "themes": {theme: sorted(declared[theme]) for theme in declared},
        "counts": {
            "pairs": len(pairs),
            "failures": len(failures),
            "text_failures": sum(1 for p in failures if p.criterion == "text"),
            "ui_failures": sum(1 for p in failures if p.criterion == "ui"),
            "text_pairs": sum(1 for p in pairs if p.criterion == "text"),
            "ui_pairs": sum(1 for p in pairs if p.criterion == "ui"),
            "advisories": len(advisories),
            "unresolved": len(unresolved),
        },
    }


def render_md(payload: Dict[str, object], blocking: bool = True) -> str:
    counts: Dict[str, int] = payload["counts"]      # type: ignore[assignment]
    failures: Sequence[Pair] = payload["failures"]   # type: ignore[assignment]
    lines = [
        "# style.css contrast audit (WCAG 2.2 AA)",
        "",
        f"- pairs measured: {counts['pairs']} "
        f"({counts['text_pairs']} text @ {AA_TEXT}:1, "
        f"{counts['ui_pairs']} UI @ {AA_UI}:1)",
        f"- failures: {counts['failures']} "
        f"({counts['text_failures']} text SC 1.4.3, "
        f"{counts['ui_failures']} UI SC 1.4.11)",
        f"- unresolved declarations: {counts['unresolved']} "
        "(translucent backdrops, gradients, non-colour values — not measured)",
        f"- blocking: {'yes' if blocking else 'text only (--advisory-ui)'}",
        "",
    ]
    if failures:
        lines += ["| theme | criterion | selector | fg | bg | ratio | floor |",
                  "|---|---|---|---|---|---|---|"]
        for p in failures:
            lines.append(
                f"| {p.theme} | {p.criterion} | `{p.selector}` | `{p.fg}` | "
                f"`{p.bg}` | {p.ratio:.2f} | {p.threshold} |")
        lines += ["",
                  "SC 1.4.11 exempts decoration: a failing hairline is only a "
                  "violation when it identifies a control boundary or state. "
                  "Use `--advisory-ui` to block on text failures alone."]
    else:
        lines.append("Every measured pair meets its SC 1.4.3 / SC 1.4.11 floor.")
    advisories: Sequence[Dict[str, str]] = payload["advisories"]  # type: ignore[assignment]
    if advisories:
        lines += ["", f"## Advisories ({len(advisories)}) — subsumed borders",
                  "",
                  "SC 1.4.11 ignores a border that does not interfere with "
                  "identifying the component; these are painted the same "
                  "colour as their own background and are reported, not "
                  "counted.", "",
                  "| theme | selector | border | background |",
                  "|---|---|---|---|"]
        for a in advisories:
            lines.append(f"| {a['theme']} | `{a['selector']}` | `{a['fg']}` | "
                         f"`{a['bg']}` |")
    lines.append("")
    return "\n".join(lines)


def _json_payload(payload: Dict[str, object], css: Path,
                  blocking: bool) -> Dict[str, object]:
    return {
        "schema": payload["schema"],
        "css": str(css),
        "thresholds": {"text": AA_TEXT, "ui": AA_UI},
        "counts": payload["counts"],
        "themes": payload["themes"],
        "pairs": [p.as_dict() for p in payload["pairs"]],        # type: ignore[union-attr]
        "failures": [p.as_dict() for p in payload["failures"]],  # type: ignore[union-attr]
        "advisories": payload["advisories"],
        "unresolved": payload["unresolved"],
        "blocking": blocking,
        "clean": not payload["failures"],
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--css", type=Path, default=DEFAULT_CSS,
                    help="stylesheet to audit (default: site/style.css)")
    ap.add_argument("--advisory-ui", action="store_true",
                    help="SC 1.4.11 failures are reported but do not set exit 1")
    ap.add_argument("--json", action="store_true", help="emit JSON on stdout")
    ap.add_argument("--md-out", type=Path, help="write the Markdown report here")
    ap.add_argument("--json-out", type=Path, help="write the JSON report here")
    args = ap.parse_args(argv)

    try:
        text = args.css.read_text(encoding="utf-8")
    except OSError as exc:
        print(f"IO error: {exc}", file=sys.stderr)
        return 2
    try:
        payload = check_css(text)
    except ContrastError as exc:
        print(f"stylesheet error: {exc}", file=sys.stderr)
        return 2

    failures: Sequence[Pair] = payload["failures"]   # type: ignore[assignment]
    blocking = [p for p in failures
                if p.criterion == "text" or not args.advisory_ui]
    document = _json_payload(payload, args.css, bool(blocking))
    if args.json_out:
        args.json_out.write_text(json.dumps(document, indent=2) + "\n",
                                 encoding="utf-8")
    if args.md_out:
        args.md_out.write_text(render_md(payload, bool(blocking)),
                               encoding="utf-8")
    if args.json:
        print(json.dumps(document, indent=2))
    else:
        print(render_md(payload, bool(blocking)), end="")
    return 1 if blocking else 0


if __name__ == "__main__":
    raise SystemExit(main())
