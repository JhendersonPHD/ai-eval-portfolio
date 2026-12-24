#!/usr/bin/env python3
"""css_color_token_audit_cli.py — Wave 119 (mm2): raw colour-literal auditor.

Read-only stdlib CLI. Walks every stylesheet and every inline style surface in
the corpus, decides whether each colour literal sits **inside a CSS custom
property** (the sanctioned token home) or **outside it** (a hard-coded value
that bypasses the design-token layer), and emits Markdown plus a deterministic
JSON payload. No network, no clock, no third-party imports; the only writes are
the explicit --md-out / --json-out paths, so the L2/L3 air-gap holds by
construction.

WHY THIS IS NOT ANOTHER COPY OF AN EXISTING LAW
-----------------------------------------------
Six standing tools touch CSS in this portfolio, and none of them reads a *value*:

  * `check_css_custom_props.py` (W176) judges custom-property **names** only
    (`U1 custom_prop_unused`, `A1 custom_prop_cross_file_duplicate`). It parses
    `--x:` and `var(--x)` and never inspects what a token is set to.
  * `check_css_dupes.py` adds `D2 duplicate_selector_block` — selector text and
    normalised block bodies, still no value semantics.
  * `check_color_token_contrast.py` (W108) and `check_css_contrast.py` (W74)
    resolve contrast from TOKENS. A literal that never entered a token has no
    token to pair against, so it is invisible to both — that is exactly the
    population this CLI names.
  * `check_style_dark_contrast.py` (W162) takes ONE stylesheet path.
  * `css_breakpoint_summary_cli.py` (W115) reads `@media` width conditions only.

Measured gap on this tree (grep-level census, 2026-12-24): 24 stylesheets under
`site/` carry 609 hex literals of 222 distinct values; 448 of them sit on a
`--token:` declaration and roughly 161 do not, plus 143 `rgba(` and 2 `rgb(`
sites. The token layer exists and is used — this CLI reports where it is
bypassed, which nothing else does.

THE FALSE-POSITIVE PROBLEM, AND HOW IT IS SOLVED
------------------------------------------------
A naive `#[0-9a-f]{3,8}` sweep is wrong on real CSS in four ways. Each is
neutralised by construction and pinned by a test:

  1. `#abc { … }` is an ID selector and is byte-identical to the colour `#abc`.
     Only **values** are judged: a block walker splits the document at top-level
     `{` / `}` / `;` (ignoring parenthesis interiors) and throws away any segment
     ending in `{`, because that segment is a selector or an at-rule prelude.
  2. `url(#gaussian)` and `url(data:image/svg+xml,…)` are fragment/data URIs.
     The whole `url(…)` span is blanked before scanning.
  3. `/* #fff was the old brand */` is a comment and `content: "red"` is a
     string. Both are blanked to spaces **of equal length**, so every character
     keeps its index and therefore its line number.
  4. `{ filter: "#123" }` inside a `<script>` is JSON, not CSS. Script regions
     are blanked and counted in the census rather than judged. Documented
     limitation: CSS-in-JS literals inside script text are NOT audited.

Custom-property values are verbatim token streams that need not be colours at
all (`--anchor: #nav`, `--icon: #chevron-down`), so `E2` never fires on a `--x:`
declaration; those values only reach the canonical-spelling advisory `A3`.

LAWS
----
Errors (move rc to 1):
  E1 raw_hex_outside_token    a valid `#RGB/#RGBA/#RRGGBB/#RRGGBBAA` used as a
                              declaration value whose property is not a custom
                              property and which is not a `var()` fallback. The
                              task's named target: a hex that bypasses the token
                              layer, so a theme or brand change must hunt
                              literals across files.
  E2 invalid_hex_literal      a `#`-token in value position that is not 3, 4, 6
                              or 8 hex digits (`#ffgg`, `#abc-def`,
                              `#ff0099aa77`). Graver than a valid literal: the
                              declaration is dropped by CSS error recovery, so
                              the style loss is silent at render time.
                              stylelint's `color-no-hex` likewise treats invalid
                              hex (`#foobar`, `#0000000000000000`) as a problem.

Advisories (rc-neutral unless --strict-advisories):
  A1 raw_color_in_var_fallback   `var(--x, #fff)` / `var(--x, rgba(0,0,0,.5))`.
                              A tolerated escape hatch — stylelint ships an
                              `ignoreFunctions` option precisely to let it pass —
                              that still duplicates palette truth outside the
                              token, so it is advisory, not an error.
  A2 named_color_literal      a CSS colour keyword as the whole value of a
                              colour-valued property (`color: crimson`). Gated on
                              COLOR_PROPS on purpose: `grid-area: red` and
                              `font-weight: bold` are not palette statements.
                              `transparent` / `currentColor` / `inherit` are
                              semantic keywords and are never flagged.
  A3 token_hex_non_canonical  a valid hex on a `--token:` declaration that is not
                              canonically spelled — uppercase, or a long form
                              whose digit pairs duplicate and could be short
                              (`#ff0099` where `#f09` renders identically). The
                              token is that colour's canonical home, so only its
                              SPELLING drifts; no error is warranted.
  A4 functional_color_outside_token  `rgb/rgba/hsl/hsla/hwb/lab/lch/oklab/oklch/
                              color/color-mix()` used directly. Advisory rather
                              than error: alpha scrims and gradient stops
                              (`rgba(0,0,0,.55)`) are legitimate raw composites
                              with no single token to point at.
  A5 raw_color_in_inline_style  a non-hex literal in an HTML `style=""` attribute
                              or an SVG presentation attribute (`fill`, `stroke`,
                              `stop-color`, `flood-color`, `lighting-color`) —
                              the colour surface a CSS-file-only linter can never
                              see. Hex in those surfaces is reported by `E1`, so
                              `A5` deliberately excludes hex and the two laws
                              never double-count one literal.

Grounding (search_hub.py --fetch-url, fetched live 2026-12-24, per fleet rule):
  https://stylelint.io/user-guide/rules/color-no-hex — "Disallow hex colors";
    valid forms are exactly 3/4/6/8 digits, invalid hex is also a problem,
    named colours and rgb()/rgba() are explicitly NOT problems, and
    `ignoreFunctions` makes `var(--foo, #fff)` pass. Basis for A1 being advisory
    and for E2 existing at all.
  https://developer.mozilla.org/en-US/docs/Web/CSS/hex-color — `#RGB #RGBA
    #RRGGBB #RRGGBBAA`, case-insensitive, single digits duplicated (`#f09` ==
    `#ff0099`). Basis for the A3 canonical-form comparison.
  https://www.w3.org/TR/css-syntax-3/ — tokenisation, and the HTML `style`
    attribute uses the same grammar as a stylesheet, so inline styles are judged
    with the same declaration model (`_split_semicolons`), as a declaration list
    with no prelude.
  https://pycolors.io/docs/design-system/tokens — tokens as the single source of
    truth that a raw literal bypasses.

Exit codes (lane convention, as in W115/W118): 0 clean / 1 findings (or any
advisory under --strict-advisories) / 2 bad invocation or IO fault / 3 SFW law
violation, fail-closed with nothing written.

Schema: l3-portfolio/css-color-token-audit/v1
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from bisect import bisect_right
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

SCHEMA = "l3-portfolio/css-color-token-audit/v1"

LAWS: Dict[str, str] = {
    "E1": "raw_hex_outside_token",
    "E2": "invalid_hex_literal",
    "A1": "raw_color_in_var_fallback",
    "A2": "named_color_literal",
    "A3": "token_hex_non_canonical",
    "A4": "functional_color_outside_token",
    "A5": "raw_color_in_inline_style",
}
ERROR_LAWS = ("E1", "E2")

BANNED_SFW_TOKENS = frozenset({
    "erotic", "porn", "porno", "pornographic", "nudity", "nude", "nudes",
    "naked", "orgasm", "orgasms", "masturbation", "masturbating",
    "intercourse", "genitalia", "penis", "vulva", "vagina", "breasts",
    "nipple", "nipples", "anal", "fetish", "bondage", "succubus", "lewd",
})

_HEX_BODY_RE = re.compile(r"#([0-9a-zA-Z_-]+)")
_FUNC_NAME_RE = re.compile(r"([a-zA-Z-]+)\s*\(")
_WORD_RE = re.compile(r"[a-z]+")
_CUSTOM_PROP_RE = re.compile(r"^--")

COLOR_FUNCTIONS = frozenset({
    "rgb", "rgba", "hsl", "hsla", "hwb", "lab", "lch", "oklab", "oklch",
    "color", "color-mix",
})

# Properties whose value space includes <color>. A2 keys off this list so that
# colour-words which are also layout keywords never become palette findings.
COLOR_PROPS = frozenset({
    "color", "background", "background-color", "caret-color",
    "column-rule-color", "fill", "stroke", "stop-color", "flood-color",
    "lighting-color", "outline", "outline-color", "text-decoration-color",
    "text-emphasis-color", "text-shadow", "box-shadow", "border",
    "border-top", "border-right", "border-bottom", "border-left",
    "border-color", "border-top-color", "border-right-color",
    "border-bottom-color", "border-left-color", "border-block",
    "border-block-end", "border-block-start", "border-block-color",
    "border-inline", "border-inline-end", "border-inline-start",
    "border-inline-color", "columns", "scrollbar-color", "accent-color",
    "filter", "-webkit-tap-highlight-color", "-webkit-text-fill-color",
    "-webkit-text-stroke", "-webkit-text-stroke-color",
})

NAMED_COLORS = frozenset("""
aliceblue antiquewhite aqua aquamarine azure beige bisque black blanchedalmond
blue blueviolet brown burlywood cadetblue chartreuse chocolate coral
cornflowerblue cornsilk crimson cyan darkblue darkcyan darkgoldenrod darkgray
darkgreen darkgrey darkkhaki darkmagenta darkolivegreen darkorange darkorchid
darkred darksalmon darkseagreen darkslateblue darkslategray darkslategrey
darkturquoise darkviolet deeppink deepskyblue dimgray dimgrey dodgerblue
firebrick floralwhite forestgreen fuchsia gainsboro ghostwhite gold goldenrod
gray green greenyellow grey honeydew hotpink indianred indigo ivory khaki
lavender lavenderblush lawngreen lemonchiffon lightblue lightcoral lightcyan
lightgoldenrodyellow lightgray lightgreen lightgrey lightpink lightsalmon
lightseagreen lightskyblue lightslategray lightslategrey lightsteelblue
lightyellow lime limegreen linen magenta maroon mediumaquamarine mediumblue
mediumorchid mediumpurple mediumseagreen mediumslateblue mediumspringgreen
mediumturquoise mediumvioletred midnightblue mintcream mistyrose moccasin
navajowhite navy oldlace olive olivedrab orange orangered orchid palegoldenrod
palegreen paleturquoise palevioletred papayawhip peachpuff peru pink plum
powderblue purple rebeccapurple red rosybrown royalblue saddlebrown salmon
sandybrown seagreen seashell sienna silver skyblue slateblue slategray slategrey
snow springgreen steelblue tan teal thistle tomato turquoise violet wheat white
whitesmoke yellow yellowgreen
""".split())

_COMMENT_RE = re.compile(r"/\*.*?\*/", re.S)
_HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
_STYLE_BLOCK_RE = re.compile(r"<style\b[^>]*>(.*?)</style>", re.S | re.I)
_SCRIPT_TAG_RE = re.compile(r"(?i)<script\b[^>]*>|</script\s*>")
_ATTR_RE = re.compile(
    r"""\s(style|fill|stroke|stop-color|flood-color|lighting-color)"""
    r"""\s*=\s*(?:"([^"]*)"|'([^']*)')""", re.I)

SKIP_DIRS = frozenset({".git", "node_modules", "__pycache__", ".venv",
                       "dist", "build", "_vendor", ".next"})


class SfwViolation(Exception):
    """Raised before any report is produced when a banned token is found."""


class InputLaw(Exception):
    """Raised for a bad invocation or an unreadable corpus root."""


def sfw_scan(text: str) -> Optional[str]:
    for tok in _WORD_RE.findall(text.lower()):
        if tok in BANNED_SFW_TOKENS:
            return tok
    return None


# --------------------------------------------------------------------------
# masking: length-preserving, so offsets and line numbers survive parsing
# --------------------------------------------------------------------------
def _blank(out: List[str], lo: int, hi: int) -> None:
    for k in range(lo, min(hi, len(out))):
        if out[k] != "\n":
            out[k] = " "


def mask_css_noise(text: str) -> str:
    """Blank comments, quoted strings and `url(…)` bodies; keep every index."""
    out = list(text)
    n = len(text)
    i = 0
    while i < n:
        c = text[i]
        if c == "/" and text.startswith("/*", i):
            end = text.find("*/", i + 2)
            end = n if end < 0 else end + 2
            _blank(out, i, end)
            i = end
            continue
        if c in "\"'":
            j = i + 1
            while j < n and text[j] != c and text[j] != "\n":
                if text[j] == "\\":
                    j += 1
                j += 1
            _blank(out, i + 1, min(j, n))
            i = min(j + 1, n)
            continue
        i += 1
    staged = "".join(out)
    out = list(staged)
    for m in re.finditer(r"(?i)url\s*\(", staged):
        depth = 1
        j = m.end()
        while j < n and depth:
            if staged[j] == "(":
                depth += 1
            elif staged[j] == ")":
                depth -= 1
            j += 1
        _blank(out, m.start(), j)
    return "".join(out)


class LineMap:
    """Offset -> 1-based line, computed once per document."""

    def __init__(self, text: str) -> None:
        self._starts = [0]
        for i, c in enumerate(text):
            if c == "\n":
                self._starts.append(i + 1)

    def line(self, pos: int) -> int:
        return bisect_right(self._starts, max(0, pos))


# --------------------------------------------------------------------------
# declaration walking
# --------------------------------------------------------------------------
def split_declaration_segments(text: str, base: int = 0
                               ) -> List[Tuple[str, int]]:
    """Segments that lie inside a rule block, as (segment, absolute offset).

    A segment ending at `{` is a prelude (selector / at-rule) and is discarded —
    that is what keeps `#abc { … }` from reading as the colour `#abc`.
    Parenthesis interiors never split a segment, so `rgba(0,0,0,.5)` and
    `:is(#a,#b)` stay intact.
    """
    segs: List[Tuple[str, int]] = []
    depth = 0
    paren = 0
    start = 0
    for i, c in enumerate(text):
        if c == "(":
            paren += 1
        elif c == ")":
            paren = max(0, paren - 1)
        elif paren:
            continue
        if c == "{":
            depth += 1
            start = i + 1
        elif c in "};":
            if depth and c == "}" and not text[start:i].strip():
                pass
            elif depth:
                segs.append((text[start:i], base + start))
            if c == "}":
                depth = max(0, depth - 1)
            start = i + 1
    return segs


def split_inline_declarations(text: str, base: int = 0
                              ) -> List[Tuple[str, int]]:
    """A `style=""` value is a declaration list with no prelude at all."""
    segs: List[Tuple[str, int]] = []
    paren = 0
    start = 0
    for i, c in enumerate(text):
        if c == "(":
            paren += 1
        elif c == ")":
            paren = max(0, paren - 1)
        elif c == ";" and not paren:
            segs.append((text[start:i], base + start))
            start = i + 1
    if text[start:].strip():
        segs.append((text[start:], base + start))
    return segs


def prop_and_value(seg: str) -> Optional[Tuple[str, str, int]]:
    """(property, value, value offset inside `seg`) or None."""
    colon = -1
    paren = 0
    for i, c in enumerate(seg):
        if c == "(":
            paren += 1
        elif c == ")":
            paren = max(0, paren - 1)
        elif c == ":" and not paren:
            colon = i
            break
    if colon < 0:
        return None
    prop = seg[:colon].strip().lower()
    if not prop or prop.endswith(("{", "}")) or " " in prop and not prop.startswith("--"):
        return None
    value = seg[colon + 1:]
    lead = len(value) - len(value.lstrip())
    return prop, value, lead


def func_spans(value: str, names: Iterable[str]) -> List[Tuple[int, int]]:
    """Bracketed spans of the named function calls within a value."""
    spans: List[Tuple[int, int]] = []
    wanted = set(names)
    for m in _FUNC_NAME_RE.finditer(value):
        if m.group(1).lower() not in wanted:
            continue
        depth = 1
        j = m.end()
        while j < len(value) and depth:
            if value[j] == "(":
                depth += 1
            elif value[j] == ")":
                depth -= 1
            j += 1
        spans.append((m.start(), j))
    return spans


def _covers(spans: Sequence[Tuple[int, int]], pos: int) -> bool:
    return any(lo <= pos < hi for lo, hi in spans)


def _inside(spans: Sequence[Tuple[int, int]], pos: int, length: int) -> bool:
    return any(lo < pos and pos + length <= hi for lo, hi in spans)


def hex_validity(body: str) -> bool:
    """True iff `body` is exactly 3, 4, 6 or 8 hex digits (MDN hex-colour)."""
    return len(body) in (3, 4, 6, 8) and all(c in "0123456789abcdefABCDEF"
                                            for c in body)


def canonical_defect(body: str) -> Optional[str]:
    """Why a VALID hex is not canonically spelled, or None."""
    if body != body.lower():
        return "uppercase"
    if len(body) == 6 and body[0] == body[1] and body[2] == body[3] \
            and body[4] == body[5]:
        return "short-formable"
    if len(body) == 8 and all(body[k] == body[k + 1] for k in (0, 2, 4, 6)):
        return "short-formable"
    return None


# --------------------------------------------------------------------------
# findings
# --------------------------------------------------------------------------
class Finding:
    __slots__ = ("law", "source", "line", "prop", "detail")

    def __init__(self, law: str, source: str, line: int, prop: str,
                 detail: str) -> None:
        self.law = law
        self.source = source
        self.line = line
        self.prop = prop
        self.detail = detail

    def as_dict(self) -> Dict[str, object]:
        return {"law": self.law, "name": LAWS[self.law], "source": self.source,
                "line": self.line, "property": self.prop,
                "detail": self.detail}


class Literal:
    __slots__ = ("kind", "text", "func", "pos")

    def __init__(self, kind: str, text: str, pos: int,
                 func: str = "") -> None:
        self.kind = kind      # hex | invalid_hex | functional | named
        self.text = text
        self.pos = pos
        self.func = func


def find_literals(value: str) -> List[Literal]:
    """Every colour literal in one declaration value, in document order."""
    lits: List[Literal] = []
    for m in _HEX_BODY_RE.finditer(value):
        body = m.group(1)
        if hex_validity(body):
            lits.append(Literal("hex", m.group(0), m.start()))
        else:
            lits.append(Literal("invalid_hex", m.group(0), m.start()))
    func_spans_all = func_spans(value, COLOR_FUNCTIONS)
    for lo, hi in func_spans_all:
        name = value[lo:hi].split("(", 1)[0].strip().lower()
        lits.append(Literal("functional", value[lo:hi], lo, name))
    low = value.lower()
    for m in _WORD_RE.finditer(low):
        w = m.group(0)
        if w in NAMED_COLORS and not _covers(func_spans_all, m.start()):
            lits.append(Literal("named", w, m.start()))
    lits.sort(key=lambda x: (x.pos, x.kind))
    return lits


class Report:
    def __init__(self) -> None:
        self.findings: List[Finding] = []
        self.census: Dict[str, int] = {
            "css_files": 0, "html_files": 0, "style_blocks": 0,
            "script_regions_skipped": 0, "inline_attrs": 0,
            "declarations_judged": 0, "custom_prop_declarations": 0,
            "hex_total": 0, "hex_valid": 0, "hex_invalid": 0,
            "hex_inside_token": 0, "hex_in_var_fallback": 0,
            "hex_outside_token": 0, "functional_notations": 0,
            "named_color_words": 0,
        }
        self.raw_hex: Dict[str, int] = {}
        self.token_hex: Dict[str, int] = {}

    def add(self, law: str, source: str, line: int, prop: str,
            detail: str) -> None:
        self.findings.append(Finding(law, source, line, prop, detail))


def judge_value(value: str, voff: int, prop: str, lm: LineMap, source: str,
                rep: Report, *, custom: bool, is_inline: bool,
                surface: str) -> None:
    """Apply every law to one declaration value at absolute offset `voff`."""
    fallback_spans = func_spans(value, {"var"})
    for lit in find_literals(value):
        abs_pos = voff + lit.pos
        line = lm.line(abs_pos)
        if lit.kind in ("hex", "invalid_hex"):
            rep.census["hex_total"] += 1
            if lit.kind == "invalid_hex":
                rep.census["hex_invalid"] += 1
                if not custom:
                    rep.add("E2", source, line, prop,
                            f"'{lit.text}' is not 3/4/6/8 hex digits; the "
                            f"declaration is dropped by CSS error recovery, so "
                            f"the intended style silently never renders")
                else:
                    rep.census["hex_inside_token"] += 1
                continue
            rep.census["hex_valid"] += 1
            body = lit.text[1:]
            if custom:
                rep.census["hex_inside_token"] += 1
                rep.token_hex[body.lower()] = \
                    rep.token_hex.get(body.lower(), 0) + 1
                defect = canonical_defect(body)
                if defect:
                    rep.add("A3", source, line, prop,
                            f"{lit.text} on a custom property ({defect}); "
                            f"canonicalise so token spelling stays greppable")
                continue
            if _inside(fallback_spans, lit.pos, len(lit.text)):
                rep.census["hex_in_var_fallback"] += 1
                rep.add("A1", source, line, prop,
                        f"{lit.text} is a var() fallback — the palette value is "
                        f"duplicated outside the token it defends")
                continue
            rep.census["hex_outside_token"] += 1
            rep.raw_hex[body.lower()] = rep.raw_hex.get(body.lower(), 0) + 1
            detail = f"{lit.text} on `{prop}` outside any custom property"
            if is_inline:
                detail += f" (inline {surface} attribute)"
            rep.add("E1", source, line, prop, detail)
            continue
        if lit.kind == "functional":
            rep.census["functional_notations"] += 1
            if custom:
                continue
            shown = lit.func + "()"
            if _inside(fallback_spans, lit.pos, len(lit.text)):
                rep.add("A1", source, line, prop,
                        f"{shown} is a var() fallback")
                continue
            if is_inline:
                rep.add("A5", source, line, prop,
                        f"{shown} in an inline {surface} attribute (invisible to "
                        f"CSS-file-only linters)")
            else:
                rep.add("A4", source, line, prop,
                        f"{shown} literal outside any custom property")
            continue
        # named keyword
        rep.census["named_color_words"] += 1
        if custom or prop not in COLOR_PROPS:
            continue
        if _inside(fallback_spans, lit.pos, len(lit.text)):
            rep.add("A1", source, line, prop,
                    f"'{lit.text}' is a var() fallback")
            continue
        if is_inline:
            rep.add("A5", source, line, prop,
                    f"named colour '{lit.text}' in an inline {surface} attribute")
        else:
            rep.add("A2", source, line, prop,
                    f"named colour '{lit.text}' instead of a token")


def audit_css_doc(text: str, source: str, rep: Report) -> None:
    """Judge a full stylesheet (or a `<style>` body) offset from 0."""
    rep.census["css_files"] += 1
    masked = mask_css_noise(text)
    lm = LineMap(masked)
    for seg, off in split_declaration_segments(masked):
        pv = prop_and_value(seg)
        if not pv:
            continue
        prop, value, lead = pv
        rep.census["declarations_judged"] += 1
        custom = bool(_CUSTOM_PROP_RE.match(prop))
        if custom:
            rep.census["custom_prop_declarations"] += 1
        judge_value(value, off + lead, prop, lm, source, rep,
                    custom=custom, is_inline=False, surface="")


def audit_style_blocks(source: str, rep: Report, masked_doc: str,
                       lm: LineMap) -> None:
    """Judge each `<style>` element body of an HTML document in place."""
    for m in _STYLE_BLOCK_RE.finditer(masked_doc):
        rep.census["style_blocks"] += 1
        inner = masked_doc[m.start(1):m.end(1)]
        for seg, off in split_declaration_segments(inner):
            pv = prop_and_value(seg)
            if not pv:
                continue
            prop, value, lead = pv
            rep.census["declarations_judged"] += 1
            custom = bool(_CUSTOM_PROP_RE.match(prop))
            if custom:
                rep.census["custom_prop_declarations"] += 1
            judge_value(value, m.start(1) + off + lead, prop, lm, source, rep,
                        custom=custom, is_inline=False, surface="")


def audit_inline_attrs(masked_doc: str, source: str, rep: Report,
                       lm: LineMap) -> None:
    """Judge `style=""` and SVG colour presentation attributes in markup."""
    for m in _ATTR_RE.finditer(masked_doc):
        attr = m.group(1).lower()
        raw = m.group(2) if m.group(2) is not None else m.group(3)
        if raw is None or not raw.strip():
            continue
        voff = m.start(2) if m.group(2) is not None else m.start(3)
        rep.census["inline_attrs"] += 1
        if attr == "style":
            for seg, off in split_inline_declarations(raw):
                pv = prop_and_value(seg)
                if not pv:
                    continue
                prop, value, lead = pv
                rep.census["declarations_judged"] += 1
                judge_value(value, voff + off + lead, prop, lm, source, rep,
                            custom=False, is_inline=True, surface="style")
        else:
            rep.census["declarations_judged"] += 1
            judge_value(mask_css_noise(raw), voff, attr, lm, source, rep,
                        custom=False, is_inline=True, surface=attr)


def prepare_html(text: str, rep: Report) -> str:
    """Blank HTML comments and `<script>` regions; length is preserved."""
    out = list(text)
    for m in _HTML_COMMENT_RE.finditer(text):
        _blank(out, m.start(), m.end())
    staged = "".join(out)
    out = list(staged)
    n = 0
    depth = 0
    open_at = -1
    for m in _SCRIPT_TAG_RE.finditer(staged):
        if m.group(0).lstrip("<").lower().startswith("script"):
            if depth == 0:
                open_at = m.start()
            depth += 1
            continue
        if depth:
            depth -= 1
            if depth == 0 and open_at >= 0:
                _blank(out, open_at, m.end())
                n += 1
                open_at = -1
    if depth and open_at >= 0:
        # An unclosed <script> swallows the rest of the file, exactly as a
        # browser does, so nothing after it is stylesheet content.
        _blank(out, open_at, len(staged))
        n += 1
    rep.census["script_regions_skipped"] += n
    return "".join(out)


def audit_html_doc(text: str, source: str, rep: Report) -> None:
    rep.census["html_files"] += 1
    masked = prepare_html(text, rep)
    lm = LineMap(masked)
    audit_style_blocks(source, rep, masked, lm)
    audit_inline_attrs(masked, source, rep, lm)


# --------------------------------------------------------------------------
# corpus walk
# --------------------------------------------------------------------------
def iter_files(root: Path, pattern: str, excludes: Sequence[str]
               ) -> List[Path]:
    hits: List[Path] = []
    for p in sorted(root.glob(pattern)):
        if not p.is_file():
            continue
        rel_parts = set(p.relative_to(root).parts[:-1])
        if rel_parts & SKIP_DIRS:
            continue
        s = str(p)
        if any(x and x in s for x in excludes):
            continue
        hits.append(p)
    return hits


def build_report(root: Path, css_glob: str, html_glob: str,
                 single: Optional[str], excludes: Sequence[str]) -> Report:
    if not root.exists():
        raise InputLaw(f"root does not exist: {root}")
    if not root.is_dir():
        raise InputLaw(f"root is not a directory: {root}")
    rep = Report()
    sources: List[Tuple[Path, str]] = []
    for pattern, kind in ((css_glob, "css"), (html_glob, "html")):
        for p in iter_files(root, pattern, excludes):
            sources.append((p, kind))
    seen: List[str] = []
    for p, kind in sources:
        rel = str(p.relative_to(root))
        sfw = sfw_scan(rel) or sfw_scan(p.suffix)
        if sfw:
            raise SfwViolation(f"{sfw} in path {rel}")
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            raise InputLaw(f"unreadable {rel}: {exc}") from exc
        if single and single not in rel and single not in str(p):
            continue
        seen.append(rel)
        if kind == "css":
            audit_css_doc(text, rel, rep)
        else:
            audit_html_doc(text, rel, rep)
    if not seen:
        raise InputLaw(f"no stylesheets or markup under {root} "
                       f"(check --css-glob / --html-glob / --exclude)")
    rep.findings.sort(key=lambda f: (f.source, f.line, f.law, f.detail))
    return rep


# --------------------------------------------------------------------------
# rendering
# --------------------------------------------------------------------------
def _law_summary(findings: List[Dict[str, object]]) -> Dict[str, int]:
    out: Dict[str, int] = {}
    for f in findings:
        out[f["law"]] = out.get(f["law"], 0) + 1  # type: ignore[index]
    return out


def render_md(census: Dict[str, int], errors: List[Dict[str, object]],
              advisories: List[Dict[str, object]],
              raw_hex: Dict[str, int], limit: int,
              strict: bool) -> str:
    L: List[str] = []
    L.append("# CSS Colour-Token Audit "
             f"({SCHEMA})")
    L.append("")
    L.append(f"- stylesheets: {census['css_files']}  |  documents: "
             f"{census['html_files']}  |  `<style>` blocks: "
             f"{census['style_blocks']}  |  declarations judged: "
             f"{census['declarations_judged']} (custom-property: "
             f"{census['custom_prop_declarations']})")
    L.append(f"- hex literals: {census['hex_total']} valid "
             f"{census['hex_valid']} / invalid {census['hex_invalid']}  |  inside "
             f"a `--token`: {census['hex_inside_token']}  |  `var()` fallback: "
             f"{census['hex_in_var_fallback']}  |  **raw outside tokens: "
             f"{census['hex_outside_token']}**")
    L.append(f"- functional colour notations: {census['functional_notations']}  | "
             f" named-colour words: {census['named_color_words']}  |  inline "
             f"attributes: {census['inline_attrs']}  |  script regions skipped: "
             f"{census['script_regions_skipped']}")
    L.append("")
    L.append(f"**Errors: {len(errors)}**  |  **Advisories: {len(advisories)}**"
             + ("  (advisories fail the gate: --strict-advisories)" if strict
                else ""))
    L.append("")
    if errors:
        L.append("## Errors")
        L.append("")
        L.append("| law | source | line | property | literal |")
        L.append("|---|---|---|---|---|")
        for f in errors[:limit]:
            L.append(f"| `{f['law']} {f['name']}` | `{f['source']}` | "
                     f"{f['line']} | `{f['property']}` | {f['detail']} |")
        if len(errors) > limit:
            L.append(f"| … | *{len(errors) - limit} more* | | | |")
        L.append("")
        L.append("Top raw hex values to promote into tokens:")
        L.append("")
        top = sorted(raw_hex.items(), key=lambda kv: (-kv[1], kv[0]))[:10]
        for body, count in top:
            L.append(f"- `#{body}` × {count}")
        L.append("")
    else:
        L.append("## Errors")
        L.append("")
        L.append("None — every hex literal lives inside a custom property.")
        L.append("")
    if advisories:
        L.append("## Advisories")
        L.append("")
        L.append("| law | source | line | property | note |")
        L.append("|---|---|---|---|---|")
        for f in advisories[:limit]:
            L.append(f"| `{f['law']} {f['name']}` | `{f['source']}` | "
                     f"{f['line']} | `{f['property']}` | {f['detail']} |")
        if len(advisories) > limit:
            L.append(f"| … | *{len(advisories) - limit} more* | | | |")
        L.append("")
    L.append("## Read the numbers")
    L.append("")
    L.append("`hex_inside_token` is the sanctioned population: a literal on a "
             "`--x:` declaration is a token *definition*, which is where a colour "
             "belongs. `hex_outside_token` (errors `E1`) is the drift: the same "
             "colour written again in a rule body, so a brand change has to find "
             "it by hand. `var()` fallbacks are counted apart (`A1`) because "
             "stylelint treats them as a tolerated escape hatch. `E2` is worse "
             "than `E1`: an invalid hex means the declaration never applied, so "
             "the design intent was already lost silently.")
    L.append("")
    L.append("Deliberately out of scope: literals inside `<script>` regions "
             "(CSS-in-JS), SCSS/Less `@color` variables (this corpus is plain "
             "CSS), and whether a colour is accessible — contrast belongs to "
             "`check_color_token_contrast.py` (W108), which pairs tokens only.")
    L.append("")
    return "\n".join(L)


class Body:
    """Typed render payload; the JSON dict is derived from it, never mutated."""

    __slots__ = ("census", "errors", "advisories", "raw_hex", "token_hex",
                 "exit_code")

    def __init__(self, census: Dict[str, int], errors: List[Dict[str, object]],
                 advisories: List[Dict[str, object]], raw_hex: Dict[str, int],
                 token_hex: Dict[str, int], exit_code: int) -> None:
        self.census = census
        self.errors = errors
        self.advisories = advisories
        self.raw_hex = raw_hex
        self.token_hex = token_hex
        self.exit_code = exit_code


def build_body(rep: Report, strict: bool) -> Body:
    dicts = [f.as_dict() for f in rep.findings]
    errors = [f for f in dicts if f["law"] in ERROR_LAWS]
    advisories = [f for f in dicts if f["law"] not in ERROR_LAWS]
    return Body(dict(rep.census), errors, advisories,
                dict(sorted(rep.raw_hex.items())),
                dict(sorted(rep.token_hex.items())),
                1 if (errors or (strict and advisories)) else 0)


def as_json(body: Body, root: Path, strict: bool) -> Dict[str, object]:
    return {
        "schema": SCHEMA,
        "root": str(root),
        "census": body.census,
        "law_names": dict(LAWS),
        "error_laws": list(ERROR_LAWS),
        "errors_by_law": _law_summary(body.errors),
        "advisories_by_law": _law_summary(body.advisories),
        "errors": body.errors,
        "advisories": body.advisories,
        "raw_hex_values": body.raw_hex,
        "token_hex_values": body.token_hex,
        "counts": {"errors": len(body.errors),
                   "advisories": len(body.advisories)},
        "strict_advisories": strict,
        "exit_code": body.exit_code,
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="css_color_token_audit_cli.py",
        description="Find raw colour literals outside CSS custom properties.")
    ap.add_argument("--root", default="site", help="directory to scan")
    ap.add_argument("--css-glob", default="**/*.css")
    ap.add_argument("--html-glob", default="**/*.html")
    ap.add_argument("--file", default=None, help="substring source filter")
    ap.add_argument("--exclude", action="append", default=[],
                    help="substring path filter (repeatable)")
    ap.add_argument("--limit", type=int, default=40,
                    help="rows per table in the Markdown report")
    ap.add_argument("--strict-advisories", action="store_true",
                    help="advisories fail the gate like errors")
    ap.add_argument("--json", action="store_true", dest="json_stdout",
                    help="print the JSON payload instead of Markdown")
    ap.add_argument("--json-out", default=None, help="write JSON payload here")
    ap.add_argument("--md-out", default=None, help="write Markdown report here")
    ap.add_argument("--quiet", action="store_true", help="suppress stdout")
    try:
        args = ap.parse_args(argv)
    except SystemExit:
        return 2
    if args.limit < 0:
        print("usage: --limit must be >= 0", file=sys.stderr)
        return 2
    root = Path(args.root)
    try:
        rep = build_report(root, args.css_glob, args.html_glob, args.file,
                           args.exclude)
    except InputLaw as exc:
        print(f"InputLaw: {exc}", file=sys.stderr)
        return 2
    except SfwViolation as exc:
        print(f"SFW fail-closed: {exc}. No report written.", file=sys.stderr)
        return 3
    body = build_body(rep, args.strict_advisories)
    md = render_md(body.census, body.errors, body.advisories, body.raw_hex,
                   args.limit, args.strict_advisories)
    blob = json.dumps(as_json(body, root, args.strict_advisories), indent=1,
                      sort_keys=True)
    if sfw_scan(md) or sfw_scan(blob):
        print("SFW fail-closed: banned token in report. No report written.",
              file=sys.stderr)
        return 3
    if args.md_out:
        try:
            Path(args.md_out).write_text(md, encoding="utf-8")
        except OSError as exc:
            print(f"IO fault: {exc}", file=sys.stderr)
            return 2
    if args.json_out:
        try:
            Path(args.json_out).write_text(blob + "\n", encoding="utf-8")
        except OSError as exc:
            print(f"IO fault: {exc}", file=sys.stderr)
            return 2
    if not args.quiet:
        print(md if not args.json_stdout else blob)
    return body.exit_code


if __name__ == "__main__":
    raise SystemExit(main())
