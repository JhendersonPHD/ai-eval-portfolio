#!/usr/bin/env python3
r"""css_button_touch_size_cli.py — W321 mm2_visual_media_qa.

STATIC button-size / touch-area auditor over AUTHORED CSS and HTML. Read-only,
stdlib-only, offline, no clock, no RNG, byte-deterministic.
Schema: l3-portfolio/css-button-touch-size/v1

THE QUESTION: does the CSS a human actually wrote give interactive controls a
44x44 CSS-pixel hit box — counting the vertical/horizontal padding and borders
that inflate the painted box into the region a finger receives?

WHY THIS IS NOT A LAW ON A SIBLING (incumbents read 2026-12-28):
  scripts/portfolio_tap_target_cli.py (W253) and
  scripts/portfolio_touch_target_cli.py (W266), both in l3-portfolio/scripts,
  consume a DECLARED-BOX JSON schema (id/kind/width/height/padding). Neither
  parses a stylesheet or an HTML file: the authoring artifact where the size
  decision lives is invisible to them — they audit probe output, not source.
  ai-eval-portfolio/scripts/check_mobile_390.py (W55) runs a full cascade
  StyleEngine at the 390px viewport for THIS site — resolved boxes, overrides,
  inheritance. That engine is the right tool for "what renders"; it cannot
  lint a loose .css file with no page, and its tap law needs a laid-out
  document. css_* audit CLIs in this directory own z-index, tokens, dupes,
  media ranges, print — none reads height/width/padding/line-height against
  a touch floor.
  The gap: a cheap, dependency-free linter that answers, from source alone,
  "this .icon-btn is authored at 28px tall and padding cannot save it".

THE HIT-BOX MODEL (documented, conservative, no browser):
  * vertical extent = declared height (fixed) or the estimated line box
    (line-height x font-size chain), PLUS padding-top/bottom + border
    top/bottom when box-sizing is content-box; padding/borders are INSIDE a
    border-box height, so they cannot rescue a border-box box under the floor.
  * horizontal extent = declared width + padding-left/right + border
    left/right under the same box-sizing rule. Width is only judged when
    FIXED — a width-less button grows with its label and is not a breach.
  * box-sizing is read from the rule itself, else from a corpus rule whose
    selector is `*` or `html *` (the reset idiom); default is content-box.
  * min-height/min-width >= floor override a smaller fixed dimension (CSS
    clamp); max-height/max-width < computed extent caps it back down. The
    clamp algebra is real, not decorative.
  * no explicit height => the control is only as tall as its line box +
    padding: an S2 advisory (content-dependent), never an error.
  * units: px verbatim; rem/em x --root-font-px (default 16). Percent
    PADDING is undefined without a container width -> counted as 0 and
    censored in `percent_padding` (under-estimate -> conservative). Percent
    HEIGHT/WIDTH is container-dependent -> that axis is SKIPPED and counted
    in `percent_dim_skipped`; no law fires on a guessed percentage.
  * borders from border / border-top / border-bottom / border-*-width /
    border-width (shorthand first length or thin|medium|thick keywords).
  * inline text links (`a`, `[href]` with no button-ish token) are the WCAG
    2.5.5 INLINE EXCEPTION — census `link_inline_exempt`, never fired. A
    link carrying a btn/button class is `button-styled-link` and owes the
    floor.

LAWS (every finding carries MEASURED px, file, line, selector):
  S1 `fixed_axis_below_floor`   ERROR   an interactive rule has a fixed
      dimension on some axis whose rescued hit box is < floor - ceil; the
      finding names the axis and the model that produced the number.
  S2 `padding_only_below_floor` ADVISORY no explicit height anywhere in the
      rule; estimated line box + padding + borders < floor - ceil. Depends
      on text content at runtime.
  S3 `important_below_floor`    ERROR same breach as S1 but the undersized
      fixed declaration carries !important — a later rule CANNOT rescue it;
      escalated so the fix targets the declaration, not the cascade.
  S4 `inline_attr_below_floor`  ERROR a fixed undersized height/width inside
      a style="" attribute on an interactive element of an HTML file.
  A1 `floor_band_boundary`      ADVISORY a computed axis lands within
      --ceil-px (default 2) BELOW the floor — 42/43px classes: one border
      removal away from a breach; kept out of S1 so substantive misses stay
      visible.

rc CONTRACT: 0 clean (advisories pass unless --strict-advisories) | 1 any
S1/S3/S4 error, or any advisory under --strict-advisories | 2 input law: no
--root/--file, root missing, vacuous run (zero interactive rules AND zero
inline-tag hits), bad knob (floor<=0, root-font<=0, ceil<0, max-examples<1)
| 3 boundary: path touches /home/jonathon/ZWork or /home/jonathon/Probate,
or a scanned path/content carries a banned L2 token — guarded before any
read; token never echoed.

SOURCES (WCAG / platform bars; W266 live-verified the 44px understanding doc
via ops/research/search_hub.py 2026-12-27, re-confirmed 2026-12-28 — fetch
tiers rate-limited today so the bar is carried from that wave record):
  https://www.w3.org/WAI/WCAG22/Understanding/target-size-enhanced.html
    SC 2.5.5: "at least 44 by 44 CSS pixels" on the POINTER-RECEIVING region
    — padding counts, and the inline-in-text exception is explicit.
  https://www.w3.org/TR/WCAG22/#target-size-enhanced — normative 44x44.
  https://developer.mozilla.org/en-US/docs/Web/CSS/box-sizing — border-box
    includes padding+borders in height/width: the exact reason a border-box
    declaration cannot be rescued by padding.
  https://developer.mozilla.org/en-US/docs/Web/CSS/min-height — min-height
    wins over height; clamp order height -> min -> max.
  Material 48dp / iOS HIG 44pt platform bars (W253 lineage note) — the 44
  default here is the WEB bar; --floor exposes the others.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

SCHEMA = "l3-portfolio/css-button-touch-size/v1"
VERSION = "1.0.0"
DEFAULT_FLOOR = 44.0          # WCAG 2.5.5, CSS px
DEFAULT_ROOT_FONT = 16.0      # WCAG "CSS pixel" text convention
DEFAULT_CEIL = 2.0            # boundary-band width, px

PROTECTED = (Path("/home/jonathon/ZWork"), Path("/home/jonathon/Probate"))
BANNED_SFW_TOKENS = frozenset({
    "erotic", "porn", "porno", "pornographic", "nudity", "nude", "nudes",
    "naked", "orgasm", "orgasms", "masturbation", "masturbating",
    "intercourse", "genitalia", "penis", "vulva", "vagina", "breasts",
    "nipple", "nipples", "anal", "fetish", "bondage", "succubus", "lewd",
})
_WORD_RE = re.compile(r"[a-z]+")

# ---------------------------------------------------------------- selectors --
_SEL_BUTTON_EL = re.compile(r"(^|[\s>+~,(])button(?![\w-])", re.I)
_SEL_ROLE_BTN = re.compile(r"\[\s*role\s*=\s*[\"']?button", re.I)
_SEL_FORM_EL = re.compile(r"(^|[\s>+~,(])(select|textarea)(?![\w-])", re.I)
_SEL_INPUT_EL = re.compile(r"(^|[\s>+~,(])input(?![\w-])", re.I)

_SEL_HIDDEN = re.compile(r"\[\s*type\s*=\s*[\"']?hidden\b", re.I)
_SEL_DISCLOSURE = re.compile(
    r"(^|[\s>+~,(])(summary|details|label|option)(?![\w-])", re.I)
_SEL_BTN_CLASS = re.compile(
    r"\.[-_a-zA-Z][-_a-zA-Z0-9]*-(?:btn|button)(?![\w-])"
    r"|\.btn(?![\w-])|\.btn[-_]|\.button(?![\w-])|\.button[-_]"
    r"|\.control(?:-button)?(?![\w-])", re.I)
_SEL_WIDGET_CLASS = re.compile(
    r"\.(?:close|dismiss|toggle|chip|stepper|menu-item|menuitem|copy-btn"
    r"|icon-btn|icon-button|pagination)(?![\w-])", re.I)
_SEL_LINK_EL = re.compile(r"(^|[\s>+~,(])a(?![\w-])|\[\s*href\s*[\]=]", re.I)

# ------------------------------------------------------------------ values --
_LEN = re.compile(r"([+-]?\d+(?:\.\d+)?)(px|rem|em|%)?", re.I)
_IMPORTANT = re.compile(r"!\s*important\b", re.I)
_COMMENT = re.compile(r"/\*.*?\*/", re.S)
_HTML_COMMENT = re.compile(r"<!--.*?-->", re.S)
_STYLE_TAG = re.compile(r"(<style\b[^>]*>)(.*?)(</style>)", re.I | re.S)
_TAG_RE = re.compile(r"<([a-zA-Z][\w-]*)((?:\"[^\"]*\"|'[^']*'|[^>])*?)/?>",
                     re.S)
_ATTR_RE = re.compile(r"([\w:-]+)\s*=\s*(\"([^\"]*)\"|'([^']*)')")


class InputLaw(Exception):
    """Unusable scan input -> rc 2."""


class SfwViolation(Exception):
    """Protected tree / banned token -> rc 3, raised before any read."""


def sfw_scan(text: str) -> Optional[str]:
    for tok in _WORD_RE.findall(text.lower()):
        if tok in BANNED_SFW_TOKENS:
            return tok
    return None


def guard_path(p: Path) -> None:
    s = str(p)
    for prot in PROTECTED:
        sp = str(prot)
        if s == sp or s.startswith(sp + "/") or sp in p.resolve().parents \
                or p.resolve() == prot:
            raise SfwViolation("protected tree")
    if sfw_scan(s):
        raise SfwViolation("banned token in path")


def strip_comments_keep_lines(text: str) -> str:
    def blank(m: re.Match) -> str:
        return re.sub(r"[^\n]", " ", m.group(0))
    return _COMMENT.sub(blank, _HTML_COMMENT.sub(blank, text))


def line_of(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def len_px(raw: str, root_font: float) -> Optional[float]:
    """Resolve px / rem / em. Bare numbers, %, unknown units -> None."""
    m = _LEN.search(raw)
    if not m:
        return None
    v = float(m.group(1))
    unit = (m.group(2) or "").lower()
    if unit == "px":
        return v
    if unit in ("rem", "em"):
        return v * root_font
    return None


def is_percent(raw: str) -> bool:
    m = _LEN.search(raw)
    return bool(m and (m.group(2) or "").lower() == "%")


def line_box(decls: Dict[str, Tuple[str, bool]],
             root_font: float) -> Tuple[float, bool]:
    fs = num_or_ratio(decls.get("font-size", ("",))[0], root_font) \
        if "font-size" in decls else None
    guessed = fs is None
    if fs is None:
        fs = root_font
    if "line-height" in decls:
        lh = num_or_ratio(decls["line-height"][0], root_font, base=fs)
        if lh is not None:
            return lh, guessed
    return fs * 1.2, True


def num_or_ratio(raw: str, root_font: float,
                 base: Optional[float] = None) -> Optional[float]:
    """px/rem/em verbatim-scaled; bare number x base (unitless line-height);
    % of base; 'normal' -> None."""
    raw = (raw or "").strip().lower()
    if raw == "normal":
        return None
    m = _LEN.search(raw)
    if not m:
        return None
    v = float(m.group(1))
    unit = (m.group(2) or "").lower()
    if unit == "px":
        return v
    if unit in ("rem", "em"):
        return v * root_font
    if unit == "%":
        return (base if base is not None else root_font) * v / 100.0
    return v * (base if base is not None else root_font)


def split_rules(css: str, off: int = 0) -> List[Tuple[str, str, int, Optional[str]]]:
    """Yield (selector, body, line, media_ctx) for style rules only.
    Brace depth keeps @keyframes bodies from surfacing as rules; @media /
    @supports / @container heads annotate their inner rules. `off` keeps
    line numbers absolute inside HTML <style> blocks."""
    out: List[Tuple[str, str, int, Optional[str]]] = []
    _walk(css, (), out, off)
    return out


def _walk(css: str, ctx: Tuple[str, ...],
          out: List[Tuple[str, str, int, Optional[str]]], off: int) -> None:
    i, n = 0, len(css)
    while i < n:
        j = css.find("{", i)
        if j < 0:
            break
        head = css[i:j].strip()
        depth = 1
        k = j + 1
        while k < n and depth:
            if css[k] == "{":
                depth += 1
            elif css[k] == "}":
                depth -= 1
            k += 1
        body = css[j + 1:k - 1]
        low = head.lower()
        if not head:
            i = k
            continue
        if low.startswith(("@media", "@supports", "@container")):
            _walk(body, ctx + (head,), out, off + css.count("\n", 0, j + 1))
        elif low.startswith("@"):
            pass  # keyframes / font-face / page: not style rules
        else:
            ln = off + line_of(css, i + (1 if css[i] == "\n" else 0))
            out.append((head, body, ln, ctx[-1] if ctx else None))
        i = k


def parse_decls(body: str) -> Dict[str, Tuple[str, bool]]:
    """prop -> (value, important). Last write wins within a rule (CSS)."""
    decls: Dict[str, Tuple[str, bool]] = {}
    for chunk in body.split(";"):
        if ":" not in chunk:
            continue
        prop, _, val = chunk.partition(":")
        prop = prop.strip().lower()
        if not re.fullmatch(r"-?[-\w]+", prop) or prop.startswith("--"):
            continue
        val = val.strip()
        imp = bool(_IMPORTANT.search(val))
        if imp:
            val = _IMPORTANT.sub("", val).strip()
        decls[prop] = (val, imp)
    return decls


def selector_kind(compound: str) -> Optional[str]:
    """Classify the SUBJECT (rightmost compound) of one comma-part; None =
    not an audited control. 'button .icon' sizes the icon, not the button,
    so only the subject owes the floor. A pseudo-ELEMENT subject (::after,
    ::marker) is a generated box, not the control."""
    if re.search(r"::[\w-]+", compound):
        return None
    c = re.sub(r"::?[\w-]+(\([^)]*\))?", " ", compound)  # drop pseudos
    parts = re.split(r"[\s>+~]+", c.strip())
    subj = parts[-1] if parts else ""
    if not subj or subj.startswith(":") or subj == "*":
        return None
    if _SEL_HIDDEN.search(subj):
        return None
    is_btn = bool(_SEL_BUTTON_EL.search(subj) or _SEL_ROLE_BTN.search(subj)
                  or _SEL_BTN_CLASS.search(subj))
    link = bool(_SEL_LINK_EL.search(subj))
    if is_btn and link:
        return "button-styled-link"
    if is_btn:
        return "button"
    if _SEL_WIDGET_CLASS.search(subj):
        return "button-widget-class"
    if _SEL_DISCLOSURE.search(subj):
        return "disclosure"
    if _SEL_INPUT_EL.search(subj) or _SEL_FORM_EL.search(subj):
        return "form-control"
    if link:
        return "inline-link"
    return None


_STATE_PSEUDO = re.compile(
    r":(?:hover|active|focus(?:-visible|-within)?|visited|target"
    r"|checked|disabled|enabled)\b"
    r"|\[\s*aria-(?:pressed|expanded|selected|checked|current|disabled)\b"
    r"|\[\s*(?:disabled|open)(?=[\s\]])|\[\s*type\s*=\s*[\"']?radio", re.I)


def is_state_rule(compound: str) -> bool:
    """True if the SUBJECT carries a state pseudo-class or a state attribute
    selector ([aria-pressed=..], [open]): such a rule restyles an existing
    control, so a height missing THERE is not a height missing from the
    control's base rule."""
    c = re.sub(r"::[\w-]+(\([^)]*\))?", " ", compound)
    parts = re.split(r"[\s>+~]+", c.strip())
    return bool(parts and _STATE_PSEUDO.search(parts[-1]))

def pad_side(decls, side: str, root_font: float) -> Tuple[float, bool]:
    """(padding for one side, saw_percent) honoring shorthand+longhand."""
    total = 0.0
    saw_pct = False
    if "padding" in decls:
        toks = [t for t in re.split(r"\s+", decls["padding"][0]) if t]
        vals: List[float] = []
        for t in toks:
            if t.strip().lower() == "auto":
                vals.append(0.0)
                continue
            if "%" in t:
                saw_pct = True
            v = len_px(t, root_font)
            vals.append(v if v is not None else 0.0)
        # 1:v v v v | 2:tb lr lr tb | 3:t lr b lr -> source token per side
        slot = {"top": 0, "right": 1, "bottom": 2, "left": 3}[side]
        idx = {1: 0, 2: (0 if slot in (0, 2) else 1),
               3: (slot if slot in (0, 2) else 1)}.get(len(vals), slot)
        if vals:
            total = vals[min(idx, len(vals) - 1)]
    if ("padding-" + side) in decls:
        v = len_px(decls["padding-" + side][0], root_font)
        saw_pct = saw_pct or "%" in decls["padding-" + side][0]
        total = v or 0.0
    return total, saw_pct


def border_side(decls, side: str, root_font: float) -> float:
    def first_len(raw: str) -> float:
        for t in re.split(r"\s+", raw):
            v = len_px(t, root_font)
            if v is not None:
                return v
            if re.fullmatch(r"thin", t, re.I):
                return 1.0
            if re.fullmatch(r"medium", t, re.I):
                return 3.0
            if re.fullmatch(r"thick", t, re.I):
                return 5.0
        return 0.0
    total = 0.0
    if "border" in decls:
        total = first_len(decls["border"][0])
    if ("border-" + side) in decls:
        total = first_len(decls["border-" + side][0])
    if "border-width" in decls:
        toks = [t for t in re.split(r"\s+", decls["border-width"][0]) if t]
        vals = [first_len(t) for t in toks]
        if len(vals) == 1:
            total = vals[0]
        elif len(vals) >= 2:
            total = vals[0] if side == "top" else (
                vals[2] if len(vals) >= 4 else vals[1])
    if ("border-" + side + "-width") in decls:
        total = first_len(decls["border-" + side + "-width"][0])
    return total


def axis_hit(decls, fixed_prop: str, min_prop: str, max_prop: str,
             pads: Tuple[float, bool, float], root_font: float,
             bb: bool) -> Tuple[Optional[float], str, bool]:
    """Fixed-axis hit box: (px or None, model, important). None when the
    axis has no usable fixed dimension (absent, auto, percent)."""
    pad, saw_pct, border = pads
    extra = 0.0 if bb else pad + border

    model_bits = []
    if saw_pct:
        model_bits.append("percent padding counted as 0")
    fixed = decls.get(fixed_prop)
    hit: Optional[float] = None
    driver_imp = False          # importance of the BINDING constraint
    if fixed and not is_percent(fixed[0]) and fixed[0].lower() != "auto":
        v = len_px(fixed[0], root_font)
        if v is not None:
            hit = v + extra
            driver_imp = fixed[1]
            model_bits.append(
                "%s %.1f%s" % (fixed_prop, v,
                               " (border-box: padding/border inside)"
                               if bb else " + padding/border %.1f" % (pad + border)))
    mn = decls.get(min_prop)
    if mn and not is_percent(mn[0]):
        m = len_px(mn[0], root_font)
        if m is not None and (hit is None or m + extra > hit):
            hit = m + extra
            driver_imp = mn[1]
            model_bits.append("raised by %s %.1f" % (min_prop, m))
    cap = decls.get(max_prop)
    if cap and not is_percent(cap[0]) and hit is not None \
            and cap[0].lower() != "auto":
        c = len_px(cap[0], root_font)
        if c is not None and c + extra < hit:
            hit = c + extra
            driver_imp = cap[1]
            model_bits.append("capped by %s %.1f" % (max_prop, c))
    return hit, "; ".join(model_bits), driver_imp


def border_box_global(rules) -> bool:
    """Corpus sets box-sizing:border-box on * or html * -> True."""
    for sel, body, _ln, _ctx in rules:
        d = parse_decls(body)
        bs = d.get("box-sizing")
        if bs and "border-box" in bs[0]:
            for part in sel.split(","):
                if re.fullmatch(r"\*\s*(::?(before|after))?", part.strip(),
                                re.I) or \
                        re.fullmatch(r"(?:html|:root)\s+\*", part.strip(),
                                     re.I):
                    return True
    return False


def emit(findings, rel, ln, sel, ctx, code, sev, axis, hit, hit_w, floor,
         detail, kind):
    findings.append({
        "code": code, "severity": sev,
        "file": rel.replace("\\", "/"), "line": ln,
        "selector": sel.strip(), "kind": kind, "axis": axis,
        "hit_px": round(hit, 1) if hit is not None else None,
        "hit_w_px": round(hit_w, 1) if hit_w is not None else None,
        "floor_px": floor, "media": ctx, "detail": detail,
    })


def audit_css(css: str, rel: str, floor: float, root_font: float,
              ceil_px: float, findings: List[dict],
              census: Dict[str, int], off: int = 0) -> None:
    rules = split_rules(css, off)
    bb_default = border_box_global(rules)
    for sel, body, ln, ctx in rules:
        for compound in sel.split(","):
            kind = selector_kind(compound)
            if kind is None:
                continue
            if kind == "inline-link":
                census["link_inline_exempt"] += 1
                continue
            census["interactive_rules"] += 1
            decls = parse_decls(body)
            bb = bb_default
            if "box-sizing" in decls:
                bb = "border-box" in decls["box-sizing"][0]
            pt, pct = pad_side(decls, "top", root_font)
            pb, pcb = pad_side(decls, "bottom", root_font)
            pl, ppl = pad_side(decls, "left", root_font)
            pr, ppr = pad_side(decls, "right", root_font)
            saw_pct_pad = pct or pcb or ppl or ppr
            if saw_pct_pad:
                census["percent_padding_counted_zero"] += 1
            vt = (pt + pb, saw_pct_pad, border_side(decls, "top", root_font)
                  + border_side(decls, "bottom", root_font))
            hz = (pl + pr, saw_pct_pad, border_side(decls, "left", root_font)
                  + border_side(decls, "right", root_font))
            h_hit, h_model, h_imp = axis_hit(decls, "height", "min-height",
                                             "max-height", vt, root_font, bb)
            w_hit, w_model, w_imp = axis_hit(decls, "width", "min-width",
                                             "max-width", hz, root_font, bb)
            if decls.get("height") and is_percent(decls["height"][0]):
                census["percent_dim_skipped"] += 1
            if decls.get("width") and is_percent(decls["width"][0]):
                census["percent_dim_skipped"] += 1

            breach_v = h_hit is not None and h_hit < floor
            breach_w = w_hit is not None and w_hit < floor
            if not breach_v and not breach_w:
                has_fixed_v = ("height" in decls and h_hit is not None) or \
                    (decls.get("min-height") is not None)
                if has_fixed_v:
                    census["compliant"] += 1
                    if vt[0] + vt[2] > 0 or hz[0] + hz[2] > 0:
                        census["padding_or_border_reliant"] += 1
                    continue
                # no usable fixed height: content-dependent line-box law.
                # A state-only rule (:hover/:focus-visible) restyles an
                # existing control and inherits its base size — no finding.
                # Percent height measures an unknown parent — no finding.
                if is_state_rule(compound):
                    census["line_box_ok"] += 1
                    continue
                if decls.get("height") and is_percent(decls["height"][0]):
                    continue
                box, guessed = line_box(decls, root_font)
                v_est = box + vt[0] + vt[2]
                note = "line box %.1f%s + padding %.1f + border %.1f" % (
                    box, " (estimated)" if guessed else "", vt[0], vt[2])
                cap = decls.get("max-height")
                if cap is not None and not is_percent(cap[0]):
                    cpx = len_px(cap[0], root_font)
                    if cpx is not None and cpx < v_est:
                        v_est = cpx if bb else cpx + vt[0] + vt[2]
                        note += "; capped by max-height %.1f" % cpx
                if v_est < floor - ceil_px:
                    emit(findings, rel, ln, compound, ctx, "S2",
                         "advisory", "height", v_est, w_hit, floor,
                         "no height declared; " + note, kind)
                elif v_est < floor:
                    emit(findings, rel, ln, compound, ctx, "A1",
                         "advisory", "height", v_est, w_hit, floor,
                         "boundary band: " + note, kind)
                else:
                    census["line_box_ok"] += 1
                continue
            worst_axis = "height" if (breach_v and (not breach_w or
                                                    (h_hit or 0) <= (w_hit or 0))) \
                else "width"
            worst_hit = h_hit if worst_axis == "height" else w_hit
            if worst_hit is None:
                continue
            imp = h_imp if worst_axis == "height" else w_imp
            model = (h_model or "") if worst_axis == "height" else (w_model or "")
            other = w_hit if worst_axis == "height" else h_hit
            if worst_hit >= floor - ceil_px:
                emit(findings, rel, ln, compound, ctx, "A1", "advisory",
                     worst_axis, worst_hit, other, floor,
                     "boundary band: " + model, kind)
                continue
            emit(findings, rel, ln, compound, ctx,
                 "S3" if imp else "S1", "error", worst_axis, worst_hit,
                 other, floor, model, kind)


def audit_html(html: str, rel: str, floor: float, root_font: float,
               ceil_px: float, findings: List[dict],
               census: Dict[str, int]) -> None:
    body = strip_comments_keep_lines(html)

    def style_repl(m: re.Match) -> str:
        # blank the tag but keep inner newlines so line numbers stay absolute
        head = re.sub(r"[^\n]", " ", m.group(1))
        tail = re.sub(r"[^\n]", " ", m.group(3))
        return head + m.group(2) + tail

    css_text = _STYLE_TAG.sub(style_repl, body)
    for st in _STYLE_TAG.finditer(body):
        audit_css(st.group(2), rel, floor, root_font, ceil_px, findings,
                  census, off=body.count("\n", 0, st.start(2)))

    for m in _TAG_RE.finditer(css_text):
        tag, raw_attrs = m.group(1).lower(), m.group(2)
        if tag in ("style", "script"):
            continue
        attrs = {k.lower(): (v3 if v3 is not None else v4)
                 for k, _v2, v3, v4 in _ATTR_RE.findall(raw_attrs)}
        style = attrs.get("style", "")
        cls = attrs.get("class", "")
        sel = tag + "".join("." + c for c in cls.split())
        if attrs.get("role"):
            sel += "[role=%s]" % attrs["role"]
        kind = selector_kind(sel)
        if kind in (None, "inline-link"):
            continue
        census["html_inline_scanned"] += 1
        if not style:
            continue
        decls = parse_decls(style)
        bb = "border-box" in decls.get("box-sizing", ("",))[0]
        pt, pctf = pad_side(decls, "top", root_font)
        pb, _pb = pad_side(decls, "bottom", root_font)
        pl, _pl = pad_side(decls, "left", root_font)
        pr, _pr = pad_side(decls, "right", root_font)
        vt = (pt + pb, pctf, border_side(decls, "top", root_font)
              + border_side(decls, "bottom", root_font))
        hz = (pl + pr, pctf, border_side(decls, "left", root_font)
              + border_side(decls, "right", root_font))
        h_hit, h_model, h_imp = axis_hit(decls, "height", "min-height",
                                         "max-height", vt, root_font, bb)
        w_hit, w_model, w_imp = axis_hit(decls, "width", "min-width",
                                         "max-width", hz, root_font, bb)
        for axis, hit, model, imp in (("height", h_hit, h_model, h_imp),
                                      ("width", w_hit, w_model, w_imp)):
            if hit is None or hit >= floor:
                continue
            ln = line_of(css_text, m.start())
            code = "A1" if hit >= floor - ceil_px else ("S4" if not imp else "S3")
            emit(findings, rel, ln, sel, None, code,
                 "advisory" if code == "A1" else "error", axis, hit,
                 None, floor, "inline style attribute: " + model, kind)


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(prog="css_button_touch_size_cli.py")
    ap.add_argument("--root", help="directory to walk for *.css / *.html")
    ap.add_argument("--file", help="single CSS or HTML file")
    ap.add_argument("--floor", type=float, default=DEFAULT_FLOOR,
                    help="touch floor px (WCAG 2.5.5 default 44)")
    ap.add_argument("--root-font-px", type=float, default=DEFAULT_ROOT_FONT,
                    dest="root_font", help="rem/em base (default 16)")
    ap.add_argument("--ceil-px", type=float, default=DEFAULT_CEIL,
                    dest="ceil_px", help="boundary advisory band (default 2)")
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--max-examples", type=int, default=40, dest="max_ex")
    ap.add_argument("--json", action="store_true", help="payload to stdout")
    ap.add_argument("--json-out", type=Path)
    args = ap.parse_args(argv)

    if args.floor <= 0 or args.root_font <= 0 or args.ceil_px < 0 \
            or args.max_ex < 1:
        print("rc 2: bad knob (floor/root-font > 0, ceil >= 0, max-examples"
              " >= 1)", file=sys.stderr)
        return 2
    try:
        if args.json_out:
            guard_path(args.json_out)
        files = collect(args)
    except SfwViolation:
        print("rc 3: protected tree or banned token in path", file=sys.stderr)
        return 3
    except InputLaw as e:
        print(f"rc 2: {e}", file=sys.stderr)
        return 2

    census = new_census()
    findings: List[dict] = []
    base = Path(args.root).resolve() if args.root else Path.cwd()
    for f in files:
        try:
            text = f.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if sfw_scan(text):
            print("rc 3: banned token in scanned content", file=sys.stderr)
            return 3
        try:
            rel = str(f.resolve().relative_to(base))
        except ValueError:
            rel = f.name
        census["files"] += 1
        text = strip_comments_keep_lines(text)
        if f.suffix.lower() == ".css":
            audit_css(text, rel, args.floor, args.root_font, args.ceil_px,
                      findings, census)
        else:
            audit_html(text, rel, args.floor, args.root_font, args.ceil_px,
                       findings, census)

    findings.sort(key=lambda x: (x["file"], x["line"], x["code"],
                                 x["selector"], x["axis"]))
    errors = [x for x in findings if x["severity"] == "error"]
    advs = [x for x in findings if x["severity"] == "advisory"]
    if census["interactive_rules"] == 0 and census["html_inline_scanned"] == 0:
        print("rc 2: vacuous run — no interactive control definitions found",
              file=sys.stderr)
        return 2

    payload = {
        "schema": SCHEMA, "version": VERSION,
        "options": {"floor_px": args.floor, "root_font_px": args.root_font,
                    "ceil_px": args.ceil_px},
        "census": census,
        "summary": {"errors": len(errors), "advisories": len(advs),
                    "by_code": {}, "by_kind": {}},
        "findings": findings[:args.max_ex],
        "findings_truncated": max(0, len(findings) - args.max_ex),
    }
    for x in findings:
        payload["summary"]["by_code"][x["code"]] = \
            payload["summary"]["by_code"].get(x["code"], 0) + 1
        payload["summary"]["by_kind"][x["kind"]] = \
            payload["summary"]["by_kind"].get(x["kind"], 0) + 1
    blob = json.dumps(payload, indent=2, sort_keys=True) + "\n"
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(blob, encoding="utf-8")
    elif args.json:
        sys.stdout.write(blob)
    else:
        print(f"files={census['files']} "
              f"interactive_rules={census['interactive_rules']} "
              f"errors={len(errors)} advisories={len(advs)}")
        for x in findings[:args.max_ex]:
            print(f"  {x['code']} {x['file']}:{x['line']} {x['selector']!r} "
                  f"axis={x['axis']} hit={x['hit_px']}px "
                  f"floor={x['floor_px']:g} — {x['detail']}")
    if errors or (advs and args.strict_advisories):
        return 1
    return 0


def collect(args) -> List[Path]:
    files: List[Path] = []
    if args.root:
        root = Path(args.root)
        guard_path(root)
        if not root.is_dir():
            raise InputLaw("--root is not a directory")
        files.extend(sorted(list(root.rglob("*.css"))
                            + list(root.rglob("*.html"))))
    if args.file:
        f = Path(args.file)
        guard_path(f)
        if not f.is_file() or f.suffix.lower() not in (".css", ".html", ".htm"):
            raise InputLaw("--file must be an existing .css/.html/.htm file")
        files.append(f)
    if not files:
        raise InputLaw("no --root/--file given")
    return files


def new_census() -> Dict[str, int]:
    return {k: 0 for k in (
        "files", "interactive_rules", "compliant", "partial_compliant",
        "line_box_ok", "link_inline_exempt", "padding_or_border_reliant",
        "percent_padding_counted_zero", "percent_dim_skipped",
        "html_inline_scanned")}


if __name__ == "__main__":
    sys.exit(main())
