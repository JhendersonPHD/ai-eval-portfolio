#!/usr/bin/env python3
"""dark_contrast_remediation_cli.py — WCAG 2.2 AA/AAA foreground-on-background
contrast auditor that EMITS THE FIX.

Schema: ``l3-portfolio/dark-contrast-remediation/v1``.

Pure stdlib, offline, read-only, no clock, byte-deterministic. Input: local
CSS token blocks (``:root`` / ``[data-theme=…]``) plus a ``--pairs`` manifest,
and/or a JSON token-pair export. Output: per pair, per theme, the WCAG 2.2
contrast ratio, the AA/AAA verdict for the pair's role, and — for every
failing pair — the NEAREST foreground hex that reaches the threshold, in
OKLab distance, holding hue and chroma.

WHY THIS IS NOT COPY NUMBER TWENTY-ONE (census 2026-12-29, measured first)
--------------------------------------------------------------------------
This tree carries 20+ contrast CLIs. Every one of them GRADES. Measured, not
assumed:

  check_css_contrast.py               W74   landing.css, hand-declared pairs,
                                            composites translucent tints
  check_color_token_contrast.py       W108  resolves var() through the <link>
                                            cascade; owns composite() math
  check_style_dark_contrast.py        W162  pairs derived from what a RULE
                                            paints; needs a usage site
  check_svg_contrast.py               W173  standalone SVG fills
  portfolio_dark_contrast_tokens_cli.py W226 derives pairs from the token NAME
  wcag_palette_contrast_cli.py        W312  arbitrary token tree, no theme dim
  theme_token_contrast_matrix_cli.py  W323  JSON token map, full Cartesian
                                            matrix graded ACROSS themes
  design_token_contrast_pairs_cli.py  W471  CSS + --pairs manifest, worst theme
  ui_contrast_fontsize_audit.py       W112  token JSON + the 14px font floor

  grep -niE 'nearest|remediat|closest|achiev|suggest|adjust|passing_hex'
    scripts/*contrast*.py scripts/*palette*.py scripts/*token*.py
  -> zero hits that emit a colour. No incumbent searches for a passing value.

So the grading axes are taken. What none of them answers is the question the
owner actually has after a red row: *what do I change it to?* This CLI is the
only one that answers in a hex. Three consequences fall out of the search that
no grader can state:

  * AA is ALWAYS reachable by moving the foreground alone. For any backdrop
    luminance L, max(ratio(white,bg), ratio(black,bg)) >= 4.58:1 (the minimum
    of that maximum sits at L ~= 0.179). Every AA text failure therefore has a
    one-token fix, and this tool prints it.
  * AAA is NOT. A mid-luminance backdrop caps out below 7:1 for every possible
    foreground, so ``backdrop_blocks_aaa`` says the backdrop itself must move.
    No grader can distinguish "this colour is wrong" from "this backdrop makes
    the target unreachable" — that distinction is the whole point.
  * A translucent backdrop makes the ratio a RANGE, not a number. Both ends
    are reported and the worst end is graded, so a token that only passes over
    one unknown page colour cannot read as green.

Threshold table (WCAG 2.2, cited in the report):
  SC 1.4.3 Contrast (Minimum)  AA  — normal text 4.5:1, large text 3:1
  SC 1.4.6 Contrast (Enhanced) AAA — normal text 7:1,   large text 4.5:1
  SC 1.4.11 Non-text Contrast  AA  — 3:1, no AAA level
"""

from __future__ import annotations

import argparse
import json
import re
import sys

SCHEMA = "l3-portfolio/dark-contrast-remediation/v1"
CSS_EXT = (".css",)

# --- WCAG 2.2 threshold table ------------------------------------------------

ROLES = {
    "text": (4.5, 7.0),         # SC 1.4.3 / 1.4.6, normal-size text
    "large-text": (3.0, 4.5),   # SC 1.4.3 / 1.4.6, >=18pt or >=14pt bold
    "non-text": (3.0, None),    # SC 1.4.11, no enhanced level
}
ROLE_ALIASES = {
    "normal": "text", "body": "text", "text": "text",
    "large": "large-text", "large-text": "large-text",
    "large_text": "large-text", "heading": "large-text",
    "ui": "non-text", "nontext": "non-text", "non-text": "non-text",
    "non_text": "non-text", "control": "non-text", "boundary": "non-text",
}
DEFAULT_ROLE = "text"

LAWS = {
    "C1": "ERROR contrast_below_aa — the worst-case ratio misses the pair's AA "
          "threshold for its role",
    "C2": "ADVISORY contrast_below_aaa — the worst-case ratio misses the AAA "
          "threshold (ERROR under --require-aaa)",
    "C3": "ADVISORY backdrop_blocks_aaa — no foreground colour can reach the "
          "AAA threshold against this backdrop; the backdrop must move "
          "(ERROR under --require-aaa)",
    "C4": "ERROR unparseable_color — a declared colour is not a hex or rgb() "
          "value this auditor can judge (var(), color-mix(), named, …)",
    "C5": "ERROR token_unresolved — a pair names a token no theme block in the "
          "file declares, even after :root fallback",
    "A1": "ADVISORY role_unknown — the pair's role is not in the WCAG role "
          "table; graded as normal-size text",
    "A2": "ADVISORY duplicate_pair_id — one pair id appears twice in a theme",
    "A3": "ADVISORY backdrop_translucent — the backdrop has alpha < 1 and the "
          "pair pins no `under` backdrop, so the ratio is a range over unknown "
          "page colours and the worst end is graded",
    "A4": "ADVISORY remediation_blocked_by_sweep — the pair misses its target "
          "and no single foreground reaches it over every page colour in the "
          "sweep; pin the backdrop with `under` to get a fix",
    "A5": "ADVISORY conditional_token_override — a theme token is re-declared "
          "inside @media/@supports/@container; the audit grades the "
          "UNCONDITIONAL value, so the breakpoint paints something else",
}

# --- colour parsing ----------------------------------------------------------

_HEX_RE = re.compile(r"^#([0-9a-fA-F]{3,8})$")
_RGB_RE = re.compile(
    r"^rgba?\(\s*([0-9.]+)\s*[,\s]\s*([0-9.]+)\s*[,\s]\s*([0-9.]+)"
    r"(?:\s*[,/]\s*([0-9.]+%?))?\s*\)$", re.I)


def parse_color(raw):
    """-> (r, g, b, a) floats in [0,1], or None when unjudgeable."""
    if not isinstance(raw, str):
        return None
    s = raw.strip()
    if s.endswith(";"):
        s = s[:-1].strip()
    m = _HEX_RE.match(s)
    if m:
        h = m.group(1)
        if len(h) in (3, 4):
            h = "".join(c * 2 for c in h)
        if len(h) not in (6, 8):
            return None
        try:
            v = [int(h[i:i + 2], 16) / 255.0 for i in range(0, len(h), 2)]
        except ValueError:
            return None
        return (v[0], v[1], v[2], v[3] if len(v) == 4 else 1.0)
    m = _RGB_RE.match(s)
    if m:
        try:
            ch = [float(m.group(i)) for i in (1, 2, 3)]
        except ValueError:
            return None
        if any(c > 255.0 for c in ch):
            return None
        a = m.group(4)
        if a is None:
            alpha = 1.0
        elif a.endswith("%"):
            alpha = float(a[:-1]) / 100.0
        else:
            alpha = float(a)
        if not 0.0 <= alpha <= 1.0:
            return None
        return (ch[0] / 255.0, ch[1] / 255.0, ch[2] / 255.0, alpha)
    return None


def to_hex(rgba):
    """CSS colour text. Alpha is kept: an 8-digit hex is valid CSS and a 6-digit
    one would be a LIE about a translucent token — the hairline strokes in this
    lane's sheet print as ``#96b0d7`` but paint at 10% alpha, which is exactly
    why their ratio is 1.14:1 and not 8.3:1.
    """
    out = "#%02x%02x%02x" % tuple(
        max(0, min(255, int(round(c * 255.0)))) for c in rgba[:3])
    if len(rgba) > 3 and rgba[3] < 1.0:
        out += "%02x" % max(0, min(255, int(round(rgba[3] * 255.0))))
    return out


def composite(fg, bg):
    """Source-over: fg (r,g,b,a) painted on an opaque bg (r,g,b)."""
    a = fg[3]
    return tuple(fg[i] * a + bg[i] * (1.0 - a) for i in range(3))


# --- WCAG 2.2 ratio ----------------------------------------------------------

def _lin(c):
    return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4


def rel_luminance(rgb):
    r, g, b = (_lin(c) for c in rgb[:3])
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(fg, bg):
    a, b = rel_luminance(fg), rel_luminance(bg)
    hi, lo = (a, b) if a >= b else (b, a)
    return (hi + 0.05) / (lo + 0.05)


def max_achievable_ratio(bg, fg_alpha=1.0):
    """Best ratio any foreground can reach against this opaque backdrop."""
    white = composite((1.0, 1.0, 1.0, fg_alpha), bg)
    black = composite((0.0, 0.0, 0.0, fg_alpha), bg)
    return max(contrast_ratio(white, bg), contrast_ratio(black, bg))


# --- OKLab / OKLCH -----------------------------------------------------------

def srgb_to_oklab(rgb):
    r, g, b = (_lin(c) for c in rgb[:3])
    lms_l = 0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b
    lms_m = 0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b
    lms_s = 0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b
    l_, m_, s_ = (max(0.0, v) ** (1.0 / 3.0) for v in (lms_l, lms_m, lms_s))
    return (0.2104542553 * l_ + 0.7936177850 * m_ - 0.0040720468 * s_,
            1.9779984951 * l_ - 2.4285922050 * m_ + 0.4505937099 * s_,
            0.0259040371 * l_ + 0.7827717662 * m_ - 0.8086757660 * s_)


def oklab_to_srgb(lab):
    L, a, b = lab
    l_ = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3
    m_ = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3
    s_ = (L - 0.0894841775 * a - 1.2914855480 * b) ** 3
    r = 4.0767416621 * l_ - 3.3077115913 * m_ + 0.2309699292 * s_
    g = -1.2684380046 * l_ + 2.6097574011 * m_ - 0.3413193965 * s_
    bl = -0.0041960863 * l_ - 0.7034186147 * m_ + 1.7076147010 * s_

    def enc(c):
        c = max(0.0, min(1.0, c))
        return 12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055

    return (enc(r), enc(g), enc(bl))


def _in_gamut(lab, eps=1e-4):
    L, a, b = lab
    l_ = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3
    m_ = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3
    s_ = (L - 0.0894841775 * a - 1.2914855480 * b) ** 3
    ch = (4.0767416621 * l_ - 3.3077115913 * m_ + 0.2309699292 * s_,
          -1.2684380046 * l_ + 2.6097574011 * m_ - 0.3413193965 * s_,
          -0.0041960863 * l_ - 0.7034186147 * m_ + 1.7076147010 * s_)
    return all(-eps <= c <= 1.0 + eps for c in ch)


def gamut_clip(L, a, b):
    """Hold L, shrink chroma toward the grey axis until the colour is in gamut."""
    if _in_gamut((L, a, b)):
        return (L, a, b)
    lo, hi = 0.0, 1.0
    for _ in range(28):
        mid = (lo + hi) / 2.0
        if _in_gamut((L, a * mid, b * mid)):
            lo = mid
        else:
            hi = mid
    return (L, a * lo, b * lo)


def delta_e(lab_a, lab_b):
    return sum((lab_a[i] - lab_b[i]) ** 2 for i in range(3)) ** 0.5


# --- pair evaluation ---------------------------------------------------------

BACKDROPS = ((0.0, 0.0, 0.0), (1.0, 1.0, 1.0))


def backdrops_for(bg, under=None):
    """The page colours the pair's backdrop can end up over.

    An opaque backdrop is its own page. A translucent one is swept over the
    extremes unless the pair pins an ``under`` backdrop, which is how the lane's
    manifest declares "this tint sits on that panel".
    """
    if bg[3] >= 1.0:
        return [bg[:3]]
    if under is not None:
        return [under[:3]]
    return list(BACKDROPS)


def _base(bg, bd):
    return composite(bg, bd) if bg[3] < 1.0 else bg[:3]


def ratio_span(fg, bg, under=None):
    """-> (min, max, [per-backdrop ratios]) with fg painted over bg."""
    out = []
    for bd in backdrops_for(bg, under):
        base = _base(bg, bd)
        out.append(contrast_ratio(composite(fg, base), base))
    return (min(out), max(out), out)


def max_reachable(fg_alpha, bg, under=None):
    """Best ratio any foreground of this alpha can reach over every backdrop."""
    return min(max_achievable_ratio(_base(bg, bd), fg_alpha)
               for bd in backdrops_for(bg, under))


def _quantise(rgb):
    """The 8-bit colour a browser actually paints — and the one this CLI emits."""
    return tuple(round(max(0.0, min(1.0, c)) * 255.0) / 255.0 for c in rgb[:3])


def _candidate(fg, bg, L, a, b, under=None):
    """Grade the QUANTISED candidate, never the float one.

    A float candidate can clear the threshold while its 8-bit hex — the value
    actually written to the stylesheet — lands just under it. Searching against
    the emitted colour is what makes the printed fix trustworthy.
    """
    lab = gamut_clip(L, a, b)
    q = _quantise(oklab_to_srgb(lab))
    rgba = (q[0], q[1], q[2], fg[3])
    lo, _hi, _ = ratio_span(rgba, bg, under)
    return lab, rgba, lo


def verify_row(row):
    """Recompute a graded row from its own raw inputs -> [defect, ...].

    A report nobody re-reads is a report that can rot. This re-parses the raw
    colour strings, re-runs the ratio, and — the part that matters — parses each
    printed fix back out of the exact CSS text it is printed as and confirms it
    reaches its target. It is what turns "we emitted a hex" into "the hex works".
    """
    bad = []
    fg, bg = parse_color(row["fg_raw"]), parse_color(row["bg_raw"])
    if not row["judged"]:
        if row["ratio_min"] is not None or row["remediation"] is not None:
            bad.append("%s: unjudged row carries a ratio or a fix" % row["id"])
        return bad
    under = parse_color(row["under_hex"]) if row["under_hex"] else None
    lo, hi, _ = ratio_span(fg, bg, under)
    if abs(lo - row["ratio_min"]) > 1e-9 or abs(hi - row["ratio_max"]) > 1e-9:
        bad.append("%s/%s: ratio does not reproduce (%.6f-%.6f vs reported "
                   "%.6f-%.6f)" % (row["theme"], row["id"], lo, hi,
                                   row["ratio_min"], row["ratio_max"]))
    if row["aa_pass"] is not (lo >= row["aa_target"]):
        bad.append("%s/%s: AA flag contradicts its ratio" % (row["theme"], row["id"]))
    if row["aaa_target"] is not None and \
            row["aaa_pass"] is not (lo >= row["aaa_target"]):
        bad.append("%s/%s: AAA flag contradicts its ratio"
                   % (row["theme"], row["id"]))
    if to_hex(fg) != row["fg_hex"] or to_hex(bg) != row["bg_hex"]:
        bad.append("%s/%s: printed colour is not the parsed one"
                   % (row["theme"], row["id"]))
    if abs(row["slack_aa"] - (lo - row["aa_target"])) > 1e-9:
        bad.append("%s/%s: slack does not match" % (row["theme"], row["id"]))
    reach = max_reachable(fg[3], bg, under)
    if abs(reach - row["max_achievable_ratio"]) > 1e-9:
        bad.append("%s/%s: reachability does not reproduce"
                   % (row["theme"], row["id"]))
    rem = row["remediation"]
    if rem is not None:
        emitted = rem.get("new_fg_rgba") or rem.get("new_fg_hex")
        new = parse_color(emitted)
        if new is None:
            bad.append("%s/%s: fix %r does not parse as CSS"
                       % (row["theme"], row["id"], emitted))
        else:
            got = ratio_span(new, bg, under)[0]
            if got < rem["target"] - 1e-9:
                bad.append("%s/%s: fix %r reaches only %.6f:1 of the %.1f:1 it "
                           "claims" % (row["theme"], row["id"], emitted, got,
                                        rem["target"]))
            if abs(got - rem["new_ratio_min"]) > 1e-6:
                bad.append("%s/%s: fix %r reports %.6f:1, recomputed %.6f:1"
                           % (row["theme"], row["id"], emitted,
                              rem["new_ratio_min"], got))
    return bad


def reach_at_alpha_one(fg, bg, under=None):
    """Best ratio this exact foreground colour reaches once fully opaque."""
    return max_reachable(1.0, bg, under) if fg[3] < 1.0 else None


def _emit_alpha(fg_rgb, alpha):
    """The exact rgba() string emitted, re-parsed — graded as written."""
    return "rgba(%d,%d,%d,%.2f)" % (round(fg_rgb[0] * 255), round(fg_rgb[1] * 255),
                                    round(fg_rgb[2] * 255), alpha)


def find_alpha_remediation(fg, bg, target, under=None):
    """Reach ``target`` by raising the foreground's own alpha, colour held.

    A translucent hairline token cannot be fixed by moving lightness — its alpha
    caps the reachable ratio. This is the fix that works there. The search runs
    on 2-decimal alpha steps, which is the precision the emitted rgba() carries,
    so the printed string is graded as written.
    """
    if fg[3] >= 1.0:
        return None
    q = _quantise(fg[:3])

    def ratio_at(alpha):
        return ratio_span(parse_color(_emit_alpha(q, alpha)), bg, under)[0]

    if ratio_at(1.0) < target:
        return None
    lo_a, hi_a = round(fg[3], 2), 1.0
    best = 1.0
    for _ in range(40):
        mid = round((lo_a + hi_a) / 2.0, 2)
        if mid <= lo_a or mid >= hi_a:
            break
        if ratio_at(mid) >= target:
            best, hi_a = mid, mid
        else:
            lo_a = mid
    if ratio_at(best) < target:
        return None
    return {"new_fg_rgba": _emit_alpha(q, best),
            "new_fg_alpha": best,
            "new_ratio_min": ratio_at(best),
            "delta_e": 0.0,
            "direction": "alpha",
            "oklch_L_from": srgb_to_oklab(fg[:3])[0],
            "oklch_L_to": srgb_to_oklab(fg[:3])[0]}


def find_remediation(fg, bg, target, under=None):
    """Nearest foreground (OKLab distance, hue+chroma held) reaching ``target``
    against EVERY backdrop in the sweep. -> dict or None."""
    L0, a0, b0 = srgb_to_oklab(fg[:3])
    origin = (L0, a0, b0)
    best = None
    if fg[3] < 1.0 and reach_at_alpha_one(fg, bg, under) >= target:
        return find_alpha_remediation(fg, bg, target, under)
    for direction, bound in (("lighter", 1.0), ("darker", 0.0)):
        steps = 96
        prev_fail = None
        for i in range(steps + 1):
            L = L0 + (bound - L0) * (i / steps)
            lab, rgba, lo = _candidate(fg, bg, L, a0, b0, under)
            if lo >= target:
                # tighten between the last failing L and this one
                lo_L = prev_fail if prev_fail is not None else L0
                hi_L = L
                cand = (lab, rgba, lo, L)
                for _ in range(24):
                    mid = (lo_L + hi_L) / 2.0
                    lab2, rgba2, lo2 = _candidate(fg, bg, mid, a0, b0, under)
                    if lo2 >= target:
                        hi_L, cand = mid, (lab2, rgba2, lo2, mid)
                    else:
                        lo_L = mid
                de = delta_e(origin, cand[0])
                if best is None or de < best["delta_e"] - 1e-12:
                    best = {"new_fg_hex": to_hex(cand[1]),
                            "new_ratio_min": cand[2],
                            "delta_e": de,
                            "direction": direction,
                            "oklch_L_from": L0,
                            "oklch_L_to": cand[3]}
                break
            prev_fail = L
    return best


# --- CSS / JSON input --------------------------------------------------------

DEFAULT_THEMES = ("dark", "root", "default")

_DECL_RE = re.compile(r"(--[A-Za-z0-9_-]+)\s*:\s*([^;]+);?")
_COMMENT_RE = re.compile(r"/\*.*?\*/", re.S)
_THEME_RE = re.compile(r"data-theme\s*=\s*['\"]?([A-Za-z0-9_-]+)")


def _blocks(text):
    r"""-> [(selector, at_rule_or_None, body)], braces tracked.

    A naive ``([^{}]*)\{([^{}]*)\}`` scan cannot tell a top-level ``:root`` from
    one nested inside ``@media``: it matches the inner pair and the conditional
    values overwrite the unconditional theme. That is a wrong audit — a colour
    that only paints under a media condition is not the page's colour.
    """
    out, stack, mark, i, n = [], [], 0, 0, len(text)
    while i < n:
        ch = text[i]
        if ch == "{":
            stack.append((text[mark:i].strip(), i + 1))
            mark = i + 1
        elif ch == "}":
            if stack:
                sel, start = stack.pop()
                body = text[start:i]
                if "{" not in body:
                    at = next((s for s, _o in reversed(stack)
                               if s.startswith("@")), None)
                    out.append((sel, at, body))
            mark = i + 1
        elif ch == ";":
            mark = i + 1
        i += 1
    return out


def parse_css_tokens(text):
    """-> (themes, conditional).

    ``themes`` is ``{label: {token: raw}}`` from UNCONDITIONAL blocks only. A bare
    ``:root`` is labelled ``dark`` because that is what it paints in this lane's
    sheets (``[data-theme=light]`` overrides it) — the label the W74 incumbent
    prints. Labels are presentation only; the resolution order (theme over
    ``:root``) is what grades.

    ``conditional`` holds tokens declared inside ``@media`` / ``@supports`` /
    ``@container``. They cannot overwrite the unconditional value (they do not
    paint at every viewport) and they must not be dropped (a breakpoint-only
    contrast regression is still a regression), so they are returned separately
    and reported under A5.
    """
    text = _COMMENT_RE.sub(" ", text)
    themes, conditional = {}, {}
    for sel, at, body in _blocks(text):
        decls = dict(_DECL_RE.findall(body))
        if not decls:
            continue
        sel = " ".join(sel.split())
        m = _THEME_RE.search(sel)
        if m:
            label = m.group(1)
        elif ":root" in sel:
            label = "dark"
        else:
            continue
        bucket = (conditional if at else themes).setdefault(label, {})
        bucket.update({k: v.strip() for k, v in decls.items()})
    return themes, conditional


def resolve(themes, theme, token):
    """Theme block overlaid on the default block — the cascade a browser
    actually applies. The default block is ``dark`` (a bare ``:root``)."""
    if token in themes.get(theme, {}):
        return themes[theme][token], theme
    for base in DEFAULT_THEMES:
        if base in themes and token in themes[base]:
            return themes[base][token], base
    return None, None


def normalise_role(raw):
    """-> (role, known?)"""
    if raw is None:
        return DEFAULT_ROLE, True
    key = str(raw).strip().lower()
    if key in ROLE_ALIASES:
        return ROLE_ALIASES[key], True
    return DEFAULT_ROLE, False


class InputLaw(Exception):
    """The input cannot be audited at all (rc 2)."""


def load_pairs(path):
    with open(path, encoding="utf-8") as fh:
        doc = json.load(fh)
    if not isinstance(doc, dict):
        raise InputLaw("%s: pair export must be a JSON object" % path)
    rows = doc.get("tokens")
    if rows is None:
        rows = doc.get("pairs")
    if not isinstance(rows, list):
        raise InputLaw("%s: no 'tokens' or 'pairs' array" % path)
    out = []
    for i, r in enumerate(rows):
        if not isinstance(r, dict):
            raise InputLaw("%s: pair %d is not an object" % (path, i))
        pid = r.get("id") or r.get("name") or "pair-%d" % i
        out.append({"id": str(pid), "fg": r.get("fg"), "bg": r.get("bg"),
                    "role": r.get("role"), "under": r.get("under")})
    return out


def analyse(path, pairs_path=None):
    if path.endswith(CSS_EXT):
        if pairs_path is None:
            raise InputLaw(
                "%s: CSS input needs --pairs; deriving pairs from token names "
                "is portfolio_dark_contrast_tokens_cli.py's axis (W226)"
                % path)
        try:
            with open(path, encoding="utf-8") as fh:
                text = fh.read()
        except OSError as exc:
            raise InputLaw("%s: %s" % (path, exc))
        themes, conditional = parse_css_tokens(text)
        if not themes and conditional:
            raise InputLaw("%s: theme tokens appear only inside an at-rule, so "
                           "nothing paints unconditionally — this auditor grades "
                           "the unconditional cascade" % path)
        if not themes:
            raise InputLaw("%s: no :root or [data-theme] token block" % path)
        pairs = load_pairs(pairs_path)
        literal = False
    else:
        try:
            pairs = load_pairs(path)
        except OSError as exc:
            raise InputLaw("%s: %s" % (path, exc))
        except ValueError as exc:
            raise InputLaw("%s: %s" % (path, exc))
        themes, conditional = {"default": {}}, {}
        literal = True
    if not pairs:
        raise InputLaw("%s: zero pairs" % path)

    findings, rows = [], []
    for theme in sorted(themes):
        seen = {}
        for p in pairs:
            pid = p["id"]
            if literal:
                fg_raw, bg_raw = p["fg"], p["bg"]
                src = ("literal", "literal")
            else:
                fg_raw, src_fg = resolve(themes, theme, p["fg"])
                bg_raw, src_bg = resolve(themes, theme, p["bg"])
                src = (src_fg, src_bg)
            role, role_known = normalise_role(p.get("role"))
            aa, aaa = ROLES[role]

            # A repeated id is either an exact duplicate row (audited once) or
            # the same name carrying DIFFERENT colours (ambiguous, must not
            # silently overwrite). Disambiguate the latter, report both.
            sig = (pid, fg_raw, bg_raw, p.get("role"))
            if sig in seen:
                findings.append({
                    "file": path, "theme": theme, "id": pid, "law": "A2",
                    "grade": "ADVISORY",
                    "detail": "pair id %r repeats the identical row (fg %r on bg "
                              "%r); audited once" % (pid, fg_raw, bg_raw)})
                continue
            n = seen.get(pid, 0) + 1
            seen[pid] = n
            seen[sig] = True
            if n > 1:
                findings.append({
                    "file": path, "theme": theme, "id": pid, "law": "A2",
                    "grade": "ADVISORY",
                    "detail": "pair id %r appears %d times with differing "
                              "colours; this row is disambiguated as %r"
                              % (pid, n, "%s#%d" % (pid, n))})
                pid = "%s#%d" % (pid, n)
            row = {"file": path, "theme": theme, "id": pid,
                   "fg_token": p["fg"] if not literal else None,
                   "bg_token": p["bg"] if not literal else None,
                   "fg_source": src[0], "bg_source": src[1],
                   "role": role, "aa_target": aa, "aaa_target": aaa,
                   "fg_raw": fg_raw, "bg_raw": bg_raw}

            def add(law, detail):
                findings.append({"file": path, "theme": theme, "id": pid,
                                 "law": law, "grade": "ERROR" if law.startswith("C")
                                 and law != "C2" and law != "C3" else "ADVISORY",
                                 "detail": detail})

            if not role_known:
                add("A1", "role %r is not in the WCAG role table; graded as "
                          "normal-size text" % (p.get("role"),))

            fg = parse_color(fg_raw)
            bg = parse_color(bg_raw)
            under = None
            if p.get("under") is not None:
                if literal:
                    under_raw, under_src = p["under"], "literal"
                else:
                    under_raw, under_src = resolve(themes, theme, p["under"])
                under = parse_color(under_raw)
                if under_src is None:
                    add("C5", "under backdrop token %r is not declared in theme "
                              "%r or :root" % (p["under"], theme))
                elif under is None:
                    add("C4", "under backdrop %r is not a hex or rgb() colour"
                        % (under_raw,))
                elif under[3] < 1.0:
                    add("C4", "under backdrop %r is itself translucent; a tint "
                              "cannot be pinned over a translucent page colour"
                        % (under_raw,))
                    under = None
            # An unresolved token and an unparseable colour are different defects:
            # the first means the manifest names something the sheet never
            # declares, the second that it declared it in a form this auditor
            # cannot read. Reporting C4 for a missing token sends the owner to
            # the wrong file.
            unresolved = []
            if not literal:
                for side, token, s in (("foreground", p["fg"], src[0]),
                                        ("background", p["bg"], src[1])):
                    if s is None:
                        unresolved.append("%s token %r" % (side, token))
            if unresolved:
                add("C5", "pair names a token the file does not declare in theme "
                          "%r or :root: %s" % (theme, ", ".join(unresolved)))
            else:
                if fg is None:
                    add("C4", "foreground %r is not a hex or rgb() colour"
                        % (fg_raw,))
                if bg is None:
                    add("C4", "background %r is not a hex or rgb() colour"
                        % (bg_raw,))
            if fg is None or bg is None:
                row.update({"judged": False, "ratio_min": None, "ratio_max": None,
                            "aa_pass": None, "aaa_pass": None,
                            "remediation": None})
                rows.append(row)
                continue

            lo, hi, _ = ratio_span(fg, bg, under)
            reach = max_reachable(fg[3], bg, under)
            row.update({"judged": True, "fg_hex": to_hex(fg), "bg_hex": to_hex(bg),
                        "fg_alpha": fg[3], "bg_alpha": bg[3],
                        "under_token": p.get("under"),
                        "under_hex": None if under is None else to_hex(under),
                        "ratio_min": lo, "ratio_max": hi,
                        "aa_pass": lo >= aa,
                        "aaa_pass": None if aaa is None else lo >= aaa,
                        "slack_aa": lo - aa,
                        "max_achievable_ratio": reach})

            if bg[3] < 1.0 and under is None:
                add("A3", "backdrop alpha %.3f and no pinned `under` backdrop "
                          "make the ratio a range %.3f-%.3f over unknown page "
                          "colours; the worst end is graded" % (bg[3], lo, hi))
            if lo < aa:
                add("C1", "ratio %.3f:1 misses the AA %s threshold %.1f:1 by "
                          "%.3f" % (lo, role, aa, aa - lo))
            if aaa is not None and lo < aaa:
                add("C2", "ratio %.3f:1 misses the AAA %s threshold %.1f:1 by "
                          "%.3f" % (lo, role, aaa, aaa - lo))
            if aaa is not None and reach < aaa:
                add("C3", "no foreground reaches AAA %.1f:1 on this backdrop — "
                          "the best possible is %.3f:1, so the backdrop itself "
                          "must move" % (aaa, reach))

            target = aa if lo < aa else (aaa if aaa is not None and lo < aaa
                                         else None)
            if target is None:
                row["remediation"] = None
            else:
                rem = find_remediation(fg, bg, target, under)
                row["remediation"] = rem
                if rem is not None:
                    rem["target"] = target
                    rem["target_level"] = "AA" if target == aa else "AAA"
                else:
                    blocker = ("the foreground's own alpha %.2f caps the ratio"
                               % fg[3]) if fg[3] < 1.0 else \
                              "no single foreground reaches it over every page " \
                              "colour in the sweep (best possible %.3f:1)" % reach
                    add("A4", "no fix found for target %.1f:1 — %s"
                        % (target, blocker))
            rows.append(row)

    # A token re-declared under an at-rule paints only when that condition
    # holds. Grading the unconditional value is the right call for a static
    # audit, but the difference has to be named: it means the sheet can pass
    # here and fail on a phone.
    for label, decls in sorted(conditional.items()):
        base = themes.get(label, {})
        for token, raw in sorted(decls.items()):
            if token not in base:
                continue
            if base[token] == raw:
                continue
            findings.append({
                "file": path, "theme": label, "id": token, "law": "A5",
                "grade": "ADVISORY",
                "detail": "declared %s unconditionally but %s under an at-rule; "
                          "graded as %s" % (base[token], raw, base[token])})

    conditional_labels = sorted(conditional)
    errors = sum(1 for f in findings if f["grade"] == "ERROR")
    advisories = len(findings) - errors
    return {"file": path, "pairs": len(pairs), "themes": sorted(themes),
            "conditional_themes": conditional_labels,
            "rows": rows, "findings": findings,
            "errors": errors, "advisories": advisories}


def merge(docs, require_aaa=False):
    findings = [f for d in docs for f in d["findings"]]
    if require_aaa:
        for f in findings:
            if f["law"] in ("C2", "C3"):
                f["grade"] = "ERROR"
    findings.sort(key=lambda f: (f["file"], f["theme"], f["id"], f["law"],
                                 f["detail"]))
    rows = [r for d in docs for r in d["rows"]]
    rows.sort(key=lambda r: (r["file"], r["theme"], r["id"]))
    judged = [r for r in rows if r["judged"]]
    errors = sum(1 for f in findings if f["grade"] == "ERROR")
    advisories = len(findings) - errors
    ratios = [r["ratio_min"] for r in judged]
    census = {
        "pairs_audited": len(rows),
        "pairs_judged": len(judged),
        "themes": len({(r["file"], r["theme"]) for r in rows}),
        "below_aa": sum(1 for r in judged if not r["aa_pass"]),
        "below_aaa": sum(1 for r in judged if r["aaa_pass"] is False),
        "remediated": sum(1 for r in judged if r["remediation"]),
        "backdrop_blocked_aaa": sum(1 for f in findings if f["law"] == "C3"),
        "translucent_backdrops": sum(1 for f in findings if f["law"] == "A3"),
        "conditional_token_overrides": sum(1 for f in findings if f["law"] == "A5"),
        "ratio_min": min(ratios) if ratios else None,
        "ratio_max": max(ratios) if ratios else None,
        "errors": errors,
        "advisories": advisories,
    }
    return {"schema": SCHEMA,
            "files": sorted(d["file"] for d in docs),
            "thresholds": {"roles": {k: {"aa": v[0], "aaa": v[1]}
                                     for k, v in ROLES.items()},
                           "require_aaa": require_aaa},
            "laws": LAWS,
            "census": census,
            "rows": rows,
            "findings": findings,
            "rc": 1 if errors else 0}


def render_md(doc):
    c = doc["census"]
    out = ["# WCAG AA/AAA contrast audit + nearest passing hex — `%s`" % SCHEMA,
           "",
           "Files: %s" % ", ".join("`%s`" % f for f in doc["files"]),
           "",
           "rc: %d · require AAA: %s" % (doc["rc"], doc["thresholds"]["require_aaa"]),
           "",
           "Thresholds: text AA 4.5 / AAA 7.0 · large-text AA 3.0 / AAA 4.5 · "
           "non-text AA 3.0 (SC 1.4.3, 1.4.6, 1.4.11)",
           "",
           "|census|value|", "|---|---:|"]
    for k in sorted(c):
        v = c[k]
        out.append("|%s|%s|" % (k, "-" if v is None else
                                ("%.3f" % v if isinstance(v, float) else v)))
    out += ["", "## Pairs", "",
            "|id|theme|role|fg|bg|ratio|AA|AAA|fix|ΔE|",
            "|---|---|---|---|---|---:|---|---|---|---:|"]
    for r in doc["rows"]:
        if not r["judged"]:
            out.append("|%s|%s|%s|%s|%s|—|—|—|unparseable|—|"
                       % (r["id"], r["theme"], r["role"], r["fg_raw"], r["bg_raw"]))
            continue
        rem = r["remediation"]
        if rem is None:
            fix, de = "—", "—"
        elif rem["direction"] == "alpha":
            fix = "%s → %.2f:1 (%s, alpha)" % (rem["new_fg_rgba"],
                                               rem["new_ratio_min"],
                                               rem["target_level"])
            de = "0.0000"
        else:
            fix = "%s → %.2f:1 (%s)" % (rem["new_fg_hex"], rem["new_ratio_min"],
                                         rem["target_level"])
            de = "%.4f" % rem["delta_e"]
        ratio = ("%.3f" % r["ratio_min"] if r["ratio_min"] == r["ratio_max"]
                 else "%.3f–%.3f" % (r["ratio_min"], r["ratio_max"]))
        out.append("|%s|%s|%s|%s|%s|%s|%s|%s|%s|%s|" % (
            r["id"], r["theme"], r["role"], r["fg_hex"], r["bg_hex"], ratio,
            "pass" if r["aa_pass"] else "FAIL",
            "—" if r["aaa_pass"] is None else ("pass" if r["aaa_pass"] else "fail"),
            fix, de))
    for grade, title in (("ERROR", "Errors"), ("ADVISORY", "Advisories")):
        rows = [f for f in doc["findings"] if f["grade"] == grade]
        out += ["", "## %s (%d)" % (title, len(rows)), "",
                "|id|law|detail|", "|---|---|---|"]
        if not rows:
            out.append("| — | — | none |")
        for f in rows:
            out.append("|%s|%s|%s|" % (f["id"], f["law"], f["detail"]))
    return "\n".join(out) + "\n"


def verify(doc):
    """Self-check every row; returns the defect list (empty means sound)."""
    bad = []
    for r in doc["rows"]:
        bad.extend(verify_row(r))
    counts = {k: sum(1 for f in doc["findings"] if f["law"] == k)
              for k in doc["laws"]}
    for k, v in counts.items():
        if v and k not in {f["law"] for f in doc["findings"]}:
            bad.append("law %s counted %d but absent from findings" % (k, v))
    if doc["census"]["errors"] != sum(1 for f in doc["findings"]
                                      if f["grade"] == "ERROR"):
        bad.append("census error count does not match findings")
    if (doc["rc"] == 1) != bool(
            [f for f in doc["findings"] if f["grade"] == "ERROR"]):
        bad.append("rc does not match the error findings")
    return bad


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="dark_contrast_remediation_cli.py",
        description="WCAG 2.2 AA/AAA contrast auditor that emits the nearest "
                    "passing foreground hex.")
    ap.add_argument("files", nargs="+")
    ap.add_argument("--pairs", dest="pairs", default=None,
                    help="pair manifest (required for CSS inputs)")
    ap.add_argument("--require-aaa", action="store_true",
                    help="grade C2/C3 as ERROR instead of ADVISORY")
    ap.add_argument("--strict-advisories", action="store_true")
    ap.add_argument("--self-check", action="store_true",
                    help="recompute every ratio and re-parse every emitted fix; "
                         "exit 3 if the report does not reproduce")
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--md-out", default=None)
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args(argv)

    docs = []
    for path in a.files:
        try:
            docs.append(analyse(path, a.pairs))
        except InputLaw as exc:
            sys.stderr.write("input law: %s\n" % exc)
            return 2
        except ValueError as exc:
            sys.stderr.write("input law: %s: %s\n" % (path, exc))
            return 2
    doc = merge(docs, require_aaa=a.require_aaa)
    if a.strict_advisories and doc["census"]["advisories"]:
        doc["rc"] = 1
    if a.self_check:
        defects = verify(doc)
        if defects:
            sys.stderr.write("self-check FAILED (%d):\n" % len(defects))
            for d in defects[:40]:
                sys.stderr.write("  %s\n" % d)
            return 3
        sys.stderr.write("self-check: %d rows reproduce\n" % len(doc["rows"]))
    if a.json_out:
        with open(a.json_out, "w", encoding="utf-8") as fh:
            json.dump(doc, fh, indent=2, sort_keys=True, ensure_ascii=False)
            fh.write("\n")
    if a.md_out:
        with open(a.md_out, "w", encoding="utf-8") as fh:
            fh.write(render_md(doc))
    if not a.quiet:
        sys.stdout.write(render_md(doc))
    return doc["rc"]

if __name__ == "__main__":
    sys.exit(main())
