"""Typography scale checker — heading-to-body size ratios and leading bounds
from extracted computed-style dicts.

Pure Python, stdlib only (``re`` + ``statistics``). No CLI wrapper, no browser,
no CSS parser, no clock, no network. The caller supplies style dicts that were
already extracted (typically ``getComputedStyle`` per selector, per viewport);
this module resolves the lengths, normalises every size to a ratio against the
body baseline, and grades the hierarchy.

The input axis is what makes this module non-overlapping: it reads COMPUTED
STYLES, not declarations. Every incumbent on this tree parses ``.css``/``.html``
text or a design-token JSON export, so none of them can see what a browser
actually resolved at a viewport — a media query, a ``clamp()``, a cascade
override, or an inherited unitless leading all land in the computed value and
invisible to a declaration audit.

Ownership split (one fact, one owner — W237 header law)
-------------------------------------------------------
* ``scripts/typography_scale_lineheight_sc_cli.py`` (W343, T1-T5/A1) — the
  declared CSS ladder against a fitted modular ratio, and the per-rule 1.5
  leading floor. Reads ``.css``/``.html`` only (its ``CSS_EXT``/``HTML_EXT``).
* ``scripts/type_scale_heading_ladder_cli.py`` (W365, H1-H5/B1-B2) — binds a
  declared size to a heading LEVEL and grades rung order/distinctness. It has
  zero ``line-height`` handling.
* ``scripts/typography_ratio_monotonic_cli.py`` (W375, M1-M4/U1) — monotone
  size + leading-ratio direction over a token JSON ladder. Sequence-only: it
  grades rungs against each other, never against the BODY.
* ``scripts/ui_contrast_fontsize_audit.py`` (W112/W306) — token JSON, one 14px
  floor plus contrast pairs.
* ``scripts/typography_measure_audit_cli.py`` (W648) — measure (max-width/ch).
* THIS module — the rendered ratio to BODY at a viewport: is each heading
  actually larger than the body it heads, by enough to read as a hierarchy, in
  the right level order, with leading inside the band for its role, and does
  any of that collapse at a narrower viewport.

IS THIS WCAG? NO — AND THE MODULE SAYS SO.
  WCAG 2.2 SC 1.4.12 Text Spacing is a USER-OVERRIDE test (line height 1.5x the
  font size, letter/word/paragraph spacing), not a declaration audit, and SC
  1.4.4 Resize Text sets no minimum px size and no scale rule. MDN's
  ``line-height`` reference states only "use a minimum value of 1.5 for main
  paragraph content" and recommends a unitless value so leading survives
  inheritance and zoom. So no finding code here claims an SC number, and only
  ``body_leading_below_min`` is tied to a standard at all — at the default 1.5,
  read as a static-default proxy for the SC 1.4.12 bar (text already below the
  override floor is where the text-spacing test starts clipping).

Where the defaults come from (retrieved 2027-01-01)
---------------------------------------------------
  https://developerux.com/2026/08/18/typographic-hierarchies-checklist/
  "Typographic Hierarchy Checklist" (DeveloperUX, 2026-08-18) — role table
  Display/H1 1.1-1.2, H2 1.2-1.3, H3 1.2-1.3, Body 1.4-1.7, Caption 1.3-1.4;
  "Once you go past 1.3, large headings can start to feel loose and
  disconnected"; modular scale table 1.25 major third / 1.333 perfect fourth /
  1.5 perfect fifth / 1.618 golden from a 16px base; "Adjacent heading levels
  should differ by at least 20%-25%".
  * ``max_heading_leading`` = 1.3 — that stated 1.3 heading ceiling. The 1.0
    floor is a physical claim (a line box shorter than the em box overlaps
    glyphs), not a taste claim.
  * ``min_heading_ratio`` = 1.25 — the first rung a major-third scale puts
    above a 16px body, i.e. the smallest step that is still a rung rather than
    a rounding wobble. The cited 20-25% figure is ADJACENT-LEVEL guidance, not a
    body-ratio rule, so this default is a house convention: adjust it per site.
  * ``min_body_leading`` = 1.5 — inside the cited 1.4-1.7 body band and equal to
    the SC 1.4.12 override bar.
  Every threshold is an argument; none is a law of typography.

Why these numbers matter here (measured on the live tree 2027-01-01)
-------------------------------------------------------------------
``site/index.html`` at 1440x900 resolves h1 62px, h2 38px, h3 16.8px, h4 14.5px
against a 16px body (p 15.12px, li 16px, body 16px); at 390x844 the same page
resolves h1 32px, h2 25px, h3 16.8px, h4 14.5px. The h3/h4 rungs are therefore
1.05x and 0.91x the body — the hierarchy visually disappears below h2 — which is
exactly the defect a ratio-to-body law exists to catch and a rung-order law
cannot see (h1 > h2 > h3 > h4 is perfectly ordered). Leading on the live page is
1.06-1.08 for h1/h2 (inside the heading band) and 1.62 for h3/h4, which inherit
the body leading and read loose — the reason heading leading is a BAND rather
than a floor.

Report schema ``l3-portfolio/typography-scale-chk/v1``.
"""
from __future__ import annotations

import re
import statistics

SCHEMA = "l3-portfolio/typography-scale-chk/v1"

DEFAULT_MIN_HEADING_RATIO = 1.25
DEFAULT_MIN_BODY_LEADING = 1.5
DEFAULT_MIN_HEADING_LEADING = 1.0
DEFAULT_MAX_HEADING_LEADING = 1.3
DEFAULT_TIE_EPS = 0.005
DEFAULT_ROOT_PX = 16.0

VIOLATION = "violation"
ADVISORY = "advisory"

_HEADING_RE = re.compile(r"^h([1-6])$")
_BODY_SELECTORS = frozenset({"p", "li", "body", "td", "th", "dd", "dt", "figcaption"})

# Strict L3 air-gap: an L2 lane word or a raw private LAN IP in a selector means
# the extraction came from the wrong tree. Refuse to grade it.
_AIRGAP_RE = re.compile(
    r"(?i)\b(?:l2|glassthorn|probate|explicit|nsfw|uncensored)\b")
_LAN_IP_RE = re.compile(
    r"(?<![\d.])(?:10(?:\.\d{1,3}){3}|192\.168(?:\.\d{1,3}){2}"
    r"|172\.(?:1[6-9]|2\d|3[01])(?:\.\d{1,3}){2})(?![\d.])")

_LENGTH_RE = re.compile(r"^\s*([+-]?\d+(?:\.\d+)?)\s*(px|rem|em|%)?\s*$")


class TypographyError(ValueError):
    """Raised for a malformed style dict or an air-gap violation, never for a
    finding: bad typography is reported, a bad call is refused."""


def _check_airgap(text, what):
    if _AIRGAP_RE.search(text):
        raise TypographyError(f"air-gap word in {what}: {text!r}")
    if _LAN_IP_RE.search(text):
        raise TypographyError(f"raw LAN IP in {what}: {text!r}")


# ------------------------------------------------------------------ resolving

def resolve_px(value, *, root_px=DEFAULT_ROOT_PX, font_size_px=None):
    """Resolve a CSS length to px, or ``None`` when it cannot be resolved.

    A number is always an absolute px count: a bare ``1.5`` as a line-height is
    ambiguous (1.5x or 1.5px?), so a multiplier MUST arrive as a string
    (``"1.5"``), which is what ``getComputedStyle`` and CSS declarations give.
    Strings resolve as ``"62px"``, ``"1.05rem"`` against ``root_px``, ``"1.05em"``
    / ``"120%"`` against ``font_size_px`` (an em or percentage on ``line-height``
    is relative to the element's own font size), and a unitless ``"1.5"`` as a
    multiplier of ``font_size_px``. ``normal``, ``calc(...)``, ``var(...)`` and
    anything else return ``None`` — the caller reports it rather than guessing.
    """
    if value is None:
        return None
    if isinstance(value, bool):
        raise TypographyError("length must not be a bool")
    if isinstance(value, (int, float)):
        return float(value)
    if not isinstance(value, str):
        raise TypographyError(f"length must be a number or a string, got {type(value).__name__}")
    m = _LENGTH_RE.match(value)
    if not m:
        return None
    num, unit = float(m.group(1)), m.group(2)
    if unit == "px":
        return num
    if unit == "rem":
        return num * root_px
    if unit in ("em", "%"):
        # em and % are relative to the element's own font size on line-height;
        # without it there is nothing to resolve against.
        if font_size_px is None:
            return None
        return num * font_size_px / 100.0 if unit == "%" else num * font_size_px
    # Unitless: a multiplier of the element's own font size (line-height).
    return None if font_size_px is None else num * font_size_px


def _infer_role(selector):
    sel = selector.strip().lower()
    m = _HEADING_RE.match(sel)
    if m:
        return "heading", int(m.group(1))
    if sel in _BODY_SELECTORS:
        return "body", None
    return "body", None


def _check_args(styles, root_px, tie_eps, body_px):
    if not isinstance(styles, (list, tuple)) or not styles:
        raise TypographyError("styles must be a non-empty sequence of dicts")
    if not isinstance(root_px, (int, float)) or isinstance(root_px, bool) or root_px <= 0:
        raise TypographyError("root_px must be a positive number")
    if not isinstance(tie_eps, (int, float)) or isinstance(tie_eps, bool) or tie_eps < 0:
        raise TypographyError("tie_eps must be a non-negative number")
    if body_px is not None and (
            not isinstance(body_px, (int, float)) or isinstance(body_px, bool) or body_px <= 0):
        raise TypographyError("body_px must be a positive number or None")
    for st in styles:
        if not isinstance(st, dict):
            raise TypographyError("each style must be a dict")
        if not isinstance(st.get("selector"), str) or not st["selector"].strip():
            raise TypographyError("each style needs a non-empty string selector")
        if "font_size" not in st:
            raise TypographyError(f"style {st['selector']!r} has no font_size")
        role, level = st.get("role"), st.get("level")
        if role is not None and role not in ("heading", "body"):
            raise TypographyError(f"style {st['selector']!r} has unknown role {role!r}")
        if level is not None and (not isinstance(level, int) or isinstance(level, bool)
                                  or not 1 <= level <= 6):
            raise TypographyError(f"style {st['selector']!r} has a level outside 1..6")
        if role == "heading" and level is None:
            raise TypographyError(f"style {st['selector']!r} is a heading with no level")
        if role == "body" and level is not None:
            raise TypographyError(f"style {st['selector']!r} is body text with a heading level")
        vp = st.get("viewport")
        if vp is not None and not isinstance(vp, str):
            raise TypographyError(f"style {st['selector']!r} has a non-string viewport")


# ------------------------------------------------------------------- checking

def check_scale(styles, *, min_heading_ratio=DEFAULT_MIN_HEADING_RATIO,
                min_body_leading=DEFAULT_MIN_BODY_LEADING,
                min_heading_leading=DEFAULT_MIN_HEADING_LEADING,
                max_heading_leading=DEFAULT_MAX_HEADING_LEADING,
                tie_eps=DEFAULT_TIE_EPS, body_px=None, root_px=DEFAULT_ROOT_PX):
    """Grade heading-to-body size ratios and leading bounds over style dicts.

    Each dict needs ``selector`` and ``font_size``; ``line_height``, ``role``,
    ``level`` and ``viewport`` are optional (``role``/``level`` are inferred
    from an ``h1``..``h6`` selector when absent). Dicts with different
    ``viewport`` values are graded separately and then compared, which is how a
    hierarchy that collapses at a narrow viewport is caught.

    Returns a report dict (schema :data:`SCHEMA`). Findings never raise; only a
    malformed dict or an air-gap violation raises :class:`TypographyError`.
    """
    _check_args(styles, root_px, tie_eps, body_px)
    for name, val in (("min_heading_ratio", min_heading_ratio),
                      ("min_body_leading", min_body_leading),
                      ("min_heading_leading", min_heading_leading),
                      ("max_heading_leading", max_heading_leading)):
        if not isinstance(val, (int, float)) or isinstance(val, bool) or val <= 0:
            raise TypographyError(f"{name} must be a positive number")
    if max_heading_leading < min_heading_leading:
        raise TypographyError("max_heading_leading must not be below min_heading_leading")

    findings = []
    by_viewport = {}
    for st in styles:
        selector = st["selector"]
        _check_airgap(selector, "selector")
        role, level = st.get("role"), st.get("level")
        if role is None:
            role, inferred_level = _infer_role(selector)
            level = level if level is not None else inferred_level
        viewport = st.get("viewport") or "default"
        size_px = resolve_px(st["font_size"], root_px=root_px)
        leading_px = resolve_px(st.get("line_height"), root_px=root_px, font_size_px=size_px)
        entry = {"selector": selector, "role": role, "level": level, "viewport": viewport,
                 "font_size": st["font_size"], "line_height": st.get("line_height"),
                 "size_px": size_px, "leading_px": leading_px, "ratio": None,
                 "leading_ratio": None, "font_weight": st.get("font_weight")}
        if size_px is None:
            findings.append(_finding("size_unresolvable", ADVISORY, viewport, selector,
                                     f"font_size {st['font_size']!r} does not resolve to px"))
        elif leading_px is None and st.get("line_height") is not None:
            findings.append(_finding("leading_unresolvable", ADVISORY, viewport, selector,
                                     f"line_height {st['line_height']!r} does not resolve to px"))
        if size_px is not None and leading_px is not None:
            entry["leading_ratio"] = leading_px / size_px
        by_viewport.setdefault(viewport, []).append(entry)

    viewports = []
    for name in sorted(by_viewport):
        entries = by_viewport[name]
        baseline = body_px
        if baseline is None:
            body_sizes = [e["size_px"] for e in entries
                          if e["role"] == "body" and e["size_px"] is not None]
            if not body_sizes:
                raise TypographyError(
                    f"viewport {name!r} has no resolvable body text to measure against; "
                    "pass body_px explicitly")
            # Median, not min or max: one small caption or one large pull-quote
            # must not move the baseline that every heading ratio is judged on.
            baseline = statistics.median(body_sizes)
        for e in entries:
            if e["size_px"] is not None:
                e["ratio"] = e["size_px"] / baseline
        viewports.append({"viewport": name, "body_px": baseline, "entries": entries,
                          "heading_ratios": {e["level"]: e["ratio"] for e in entries
                                             if e["role"] == "heading" and e["ratio"] is not None}})
        findings.extend(_viewport_findings(viewports[-1], min_heading_ratio,
                                           min_body_leading, min_heading_leading,
                                           max_heading_leading, tie_eps))
    findings.extend(_cross_viewport_findings(viewports, min_heading_ratio))

    findings.sort(key=lambda f: (f["viewport"], f["code"], f["selector"]))
    violations = sum(1 for f in findings if f["severity"] == VIOLATION)
    return {
        "schema": SCHEMA,
        "thresholds": {"min_heading_ratio": min_heading_ratio,
                       "min_body_leading": min_body_leading,
                       "min_heading_leading": min_heading_leading,
                       "max_heading_leading": max_heading_leading,
                       "tie_eps": tie_eps, "root_px": root_px},
        "viewports": viewports,
        "findings": findings,
        "totals": {"styles": len(styles), "viewports": len(viewports),
                   "headings": sum(1 for e in sum((v["entries"] for v in viewports), [])
                                   if e["role"] == "heading"),
                   "findings": len(findings), "violations": violations,
                   "advisories": len(findings) - violations},
    }


def _finding(code, severity, viewport, selector, detail):
    return {"code": code, "severity": severity, "viewport": viewport,
            "selector": selector, "detail": detail}


def _viewport_findings(vp, min_heading_ratio, min_body_leading,
                       min_heading_leading, max_heading_leading, tie_eps):
    name, out = vp["viewport"], []
    headings = [e for e in vp["entries"] if e["role"] == "heading" and e["ratio"] is not None]
    for e in vp["entries"]:
        sel = e["selector"]
        if e["ratio"] is not None and e["role"] == "heading":
            if e["ratio"] <= 1.0 + tie_eps:
                out.append(_finding("heading_not_larger_than_body", VIOLATION, name, sel,
                                    f"h{e['level']} is {e['size_px']:g}px against a "
                                    f"{vp['body_px']:g}px body ({e['ratio']:.2f}x): the "
                                    "heading does not stand out from the text it heads"))
            elif e["ratio"] < min_heading_ratio:
                out.append(_finding("heading_ratio_below_min", VIOLATION, name, sel,
                                    f"h{e['level']} is {e['ratio']:.2f}x the body "
                                    f"({e['size_px']:g}px vs {vp['body_px']:g}px); a heading "
                                    f"needs at least {min_heading_ratio:g}x to read as a rung"))
        if e["leading_ratio"] is None:
            continue
        if e["role"] == "body" and e["leading_ratio"] < min_body_leading - tie_eps:
            out.append(_finding("body_leading_below_min", VIOLATION, name, sel,
                                f"body leading is {e['leading_ratio']:.2f}x its own font size; "
                                f"the floor is {min_body_leading:g}x"))
        if e["role"] == "heading":
            if e["leading_ratio"] < min_heading_leading - tie_eps:
                out.append(_finding("heading_leading_below_em", VIOLATION, name, sel,
                                    f"heading leading is {e['leading_ratio']:.2f}x its own font "
                                    f"size; below {min_heading_leading:g}x the line box is "
                                    "shorter than the em box and lines overlap"))
            elif e["leading_ratio"] > max_heading_leading + tie_eps:
                out.append(_finding("heading_leading_above_max", ADVISORY, name, sel,
                                    f"heading leading is {e['leading_ratio']:.2f}x its own font "
                                    f"size; above {max_heading_leading:g}x a multi-line heading "
                                    "reads loose"))
    # Level order, judged on the ratio to body rather than on raw px: two levels
    # can be ordered in px and still cross once a viewport changes the body.
    ordered = sorted(headings, key=lambda e: e["level"])
    for shallow, deep in zip(ordered, ordered[1:]):
        if deep["level"] - shallow["level"] != 1:
            continue  # only adjacent declared levels; a gap is not an inversion
        if deep["ratio"] > shallow["ratio"] + tie_eps:
            out.append(_finding("level_ratio_inversion", VIOLATION, name, deep["selector"],
                                f"h{deep['level']} is {deep['ratio']:.2f}x the body but "
                                f"h{shallow['level']} is only {shallow['ratio']:.2f}x: the "
                                "deeper level renders larger than the level above it"))
    return out


def _cross_viewport_findings(viewports, min_heading_ratio):
    """A hierarchy that passes at one viewport and collapses at another."""
    out = []
    if len(viewports) < 2:
        return out
    levels = sorted({lvl for v in viewports for lvl in v["heading_ratios"]})
    for lvl in levels:
        present = [(v["viewport"], v["heading_ratios"][lvl]) for v in viewports
                   if lvl in v["heading_ratios"]]
        if len(present) < 2:
            continue
        passing = [n for n, r in present if r >= min_heading_ratio]
        failing = [n for n, r in present if r < min_heading_ratio]
        if passing and failing:
            worst = min(present, key=lambda item: item[1])
            out.append(_finding("ratio_collapse", VIOLATION, failing[0], f"h{lvl}",
                                f"h{lvl} clears {min_heading_ratio:g}x the body at "
                                f"{', '.join(passing)} but falls to {worst[1]:.2f}x at "
                                f"{worst[0]}: the hierarchy collapses at that viewport"))
    baselines = {v["viewport"]: v["body_px"] for v in viewports}
    if max(baselines.values()) - min(baselines.values()) > 1.0:
        out.append(_finding("baseline_shift", ADVISORY, "all", "body",
                            "body baselines differ by more than 1px across viewports ("
                            + ", ".join(f"{n} {b:g}px" for n, b in sorted(baselines.items()))
                            + "); every heading ratio is relative to its own viewport"))
    return out


# ------------------------------------------------------------------ reporting

def summarise(report):
    """One-line digest of a report: counts plus the finding codes present."""
    codes = sorted({f["code"] for f in report["findings"]})
    t = report["totals"]
    return {"styles": t["styles"], "viewports": t["viewports"], "headings": t["headings"],
            "violations": t["violations"], "advisories": t["advisories"], "codes": codes}


def render_markdown(report):
    """Render a report as a deterministic Markdown table plus findings list."""
    lines = ["# Typography scale check", "",
             f"Schema `{report['schema']}` · min heading ratio "
             f"{report['thresholds']['min_heading_ratio']:g}x · body leading "
             f"≥{report['thresholds']['min_body_leading']:g}x · heading leading "
             f"{report['thresholds']['min_heading_leading']:g}-"
             f"{report['thresholds']['max_heading_leading']:g}x", ""]
    for vp in report["viewports"]:
        lines += [f"## {vp['viewport']} — body baseline {vp['body_px']:g}px", "",
                  "| selector | role | size | ratio to body | leading | leading ratio |",
                  "|---|---|---|---|---|---|"]
        for e in vp["entries"]:
            size = "unresolved" if e["size_px"] is None else f"{e['size_px']:g}px"
            ratio = "-" if e["ratio"] is None else f"{e['ratio']:.2f}x"
            lead = "unresolved" if e["leading_px"] is None else f"{e['leading_px']:g}px"
            lratio = "-" if e["leading_ratio"] is None else f"{e['leading_ratio']:.2f}x"
            role = f"h{e['level']}" if e["role"] == "heading" else "body"
            lines.append(f"| `{e['selector']}` | {role} | {size} | {ratio} | {lead} | {lratio} |")
        lines.append("")
    t = report["totals"]
    lines += [f"Styles: {t['styles']} · viewports: {t['viewports']} · headings: {t['headings']} · "
              f"violations: {t['violations']} · advisories: {t['advisories']}", ""]
    if report["findings"]:
        lines += ["| severity | code | viewport | selector | detail |", "|---|---|---|---|---|"]
        for f in report["findings"]:
            lines.append(f"| {f['severity']} | {f['code']} | {f['viewport']} | "
                         f"`{f['selector']}` | {f['detail']} |")
    else:
        lines.append("No findings.")
    return "\n".join(lines) + "\n"
