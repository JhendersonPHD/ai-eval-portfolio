#!/usr/bin/env python3
"""css_font_decl_scan — extract role→size scales from shipped CSS for W544.

``font_scale_ratio_chk.check_scale`` grades a *declared* role→size scale
(body + h1..h6) at every breakpoint, but nothing feeds it the real scales
the portfolio site declares inside inline ``<style>`` blocks and
``@media`` overrides. This scanner parses CSS text, collects bare-element
``font-size`` declarations for the ladder roles (``body``, ``h1``..``h6``),
tracks which ``(min-width, max-width)`` envelope each declaration applies
to, and resolves the effective value of every role at each query breakpoint
so the result can be handed straight to ``check_scale``.

Design laws:

* Cascade order = source order. Later declarations override earlier ones
  for the same role at the same viewport (per CSS 2.1 cascade: same
  specificity, later wins). Media-query blocks only apply inside their
  width envelope; a bare top-level rule is the base and applies anywhere.
* Only *bare element selectors* count as a role declaration: exactly
  ``body`` or ``h1``..``h6`` (or a comma list containing one), with no
  class/attribute/pseudo qualification. ``.h1`` and ``h1 .x`` are layout
  hooks, not the type scale, and are ignored.
* Values are kept as CSS text (``2rem``, ``clamp(1rem, 2vw + 12px, 2rem)``)
  and resolved by ``font_scale_ratio_chk.eval_size`` at each breakpoint, so
  the two modules share one unit/clamp law. Unsupported values (em, %,
  calc(), var()) mark the role *unresolvable* at that breakpoint rather
  than raising: the scan reports them, the gate decides.
* Media envelope grammar (verified against MDN
  developer.mozilla.org/en-US/docs/Web/CSS/@media and W3 CSS Media Queries
  Level 4 w3.org/TR/mediaqueries-4/): ``min-width`` is inclusive of its
  value; ``max-width`` is inclusive too; a range applies iff
  ``min <= bp <= max``. ``width>=N`` range syntax is accepted. Only the
  simple single-feature ``(min|max|)width`` forms gate a rule; compound
  ``and``/``or`` conditions with non-width features (prefers-color-scheme,
  print, orientation) do *not* restrict the width envelope, so their
  width pair is the full (0, inf) domain — with one exception: a
  condition containing ``print`` is dropped entirely (screen scale only).
* Deterministic, pure-stdlib, no clock, no filesystem access in the
  library functions; :func:`scan_site` reads files when given a root.

Distinct from neighbours: ``tools/css_font_step_ratio_cli.py`` compares
successive sizes inside ONE media context; this extracts cross-context
scales for the ladder checker. ``typography_scale_chk.py`` grades
*computed* styles from a rendered page (needs Playwright); this reads
declared CSS text only.
"""
from __future__ import annotations

import re
from pathlib import Path

from font_scale_ratio_chk import (FSR_NEG_SLOPE, FontScaleRatioError,
                                  check_scale, eval_size)

SCHEMA = "l3-portfolio/css-font-decl-scan/v1"

ROLES = ("h1", "h2", "h3", "h4", "h5", "h6", "body")
INF = float("inf")


class ScanError(ValueError):
    """Input contract violation: non-string css, bad breakpoints, etc."""


_MEDIA_PRELUDE_RE = re.compile(r"@media\b\s*([^{}]*)\{", re.I)
_IMPORTANT_RE = re.compile(r"\s*!important\s*$", re.I)
_ROLE_SELECTOR_RE = re.compile(r"^(?:body|h[1-6])$", re.I)
# strip comments and preserve byte offsets by replacing comment chars with
# spaces so positions in the cleaned text still index the same blocks
_COMMENT_RE = re.compile(r"/\*.*?\*/", re.S)


def _blank_comments(css):
    def repl(m):
        return re.sub(r"[^ \n]", " ", m.group(0))
    return _COMMENT_RE.sub(repl, css)


def _split_rules(block_text):
    """Yield (selector_text, declaration_text) for top-level rules in a
    CSS block body, ignoring nested at-rules (their bodies are skipped;
    nested @media inside @media is rare and reported as skipped)."""
    depth = 0
    sel_start = 0
    i = 0
    n = len(block_text)
    while i < n:
        ch = block_text[i]
        if ch == "{":
            if depth == 0:
                selector = block_text[sel_start:i]
                # find matching close
                j = i + 1
                d = 1
                while j < n and d:
                    if block_text[j] == "{":
                        d += 1
                    elif block_text[j] == "}":
                        d -= 1
                    j += 1
                body = block_text[i + 1:j - 1]
                if selector.lstrip().startswith("@"):
                    # nested at-rule: skip its body, mark for caller
                    yield ("@nested", selector.strip())
                else:
                    yield (selector, body)
                i = j
                sel_start = j
                continue
            depth += 1
        elif ch == "}":
            depth = max(0, depth - 1)
        i += 1
    # trailing text after last rule with no declarations is dropped


def _parse_width_condition(prelude):
    """Return (min_w, max_w) for a media prelude, or None if the rules in
    this block must be dropped. None => prelude unparseable as widths; we
    then treat the block as always-applying widthwise (0, INF) UNLESS it
    mentions print, which is a hard drop."""
    low = prelude.lower()
    if "print" in low:
        return None
    min_w, max_w = 0.0, INF
    found = False
    for m in re.finditer(
            r"\(\s*(min-width|max-width|width)\s*(:|>=|<=|<|>)\s*"
            r"([0-9]*\.?[0-9]+)\s*(px|em|rem)?\s*\)", prelude, re.I):
        feat, op, num, unit = m.group(1).lower(), m.group(2), \
            float(m.group(3)), (m.group(4) or "px").lower()
        if unit != "px":
            # em/rem viewport features: convert at root_px=16 (media-query
            # em is root-relative per MQ4); a documented approximation.
            num *= 16.0
        found = True
        if feat == "min-width" or (feat == "width" and op in (">=", ">", ":")):
            min_w = max(min_w, num)
        elif feat == "max-width" or (feat == "width" and op in ("<=", "<", ":")):
            max_w = min(max_w, num)
        # (width: N) exact => both bounds
        if feat == "width" and op == ":":
            min_w = max(min_w, num)
            max_w = min(max_w, num)
    if not found:
        # no width feature at all (e.g. prefers-color-scheme): width
        # envelope unrestricted
        return (0.0, INF)
    return (min_w, max_w)


def _decl_font_size(decl_text):
    """First font-size value (text, stripped of !important) in a declaration
    block, or None."""
    m = re.search(r"font-size\s*:\s*([^;{}]+)", decl_text, re.I)
    if not m:
        return None
    return _IMPORTANT_RE.sub("", m.group(1)).strip()


def _selectors_role(selector_text):
    """Role for a rule selector if any comma part is a bare ladder role."""
    for part in selector_text.split(","):
        token = part.strip()
        # strip trailing/leading combinators noise like "body > p" is not a
        # bare role; only exact 'body'/'h1'..'h6' qualify
        if _ROLE_SELECTOR_RE.match(token):
            return token.lower()
    return None


def scan_css(css):
    """Parse one CSS text; return declarations list.

    Each entry: {role, value, min_width, max_width, order} in source order.
    Raises ScanError on non-string input.
    """
    if not isinstance(css, str):
        raise ScanError(f"css: must be str, got {type(css).__name__}")
    text = _blank_comments(css)
    decls = []
    order = 0

    def consume(selector, body, min_w, max_w):
        nonlocal order
        role = _selectors_role(selector)
        if role is None:
            return
        fs = _decl_font_size(body)
        if fs is None:
            return
        order += 1
        decls.append({"role": role, "value": fs,
                      "min_width": min_w, "max_width": max_w,
                      "order": order})

    # top level: walk rules; if an @media opens a block, consume its inner
    # rules with that envelope (one nesting level; deeper is skipped).
    pos = 0
    for m in _MEDIA_PRELUDE_RE.finditer(text):
        if m.start() < pos:      # inside an already-consumed outer block
            continue
        # rules BEFORE this @media at current level belong to base domain
        chunk = text[pos:m.start(1)]
        _consume_flat(chunk, 0.0, INF, consume)
        body_start = m.end()
        depth = 1
        j = body_start
        while j < len(text) and depth:
            if text[j] == "{":
                depth += 1
            elif text[j] == "}":
                depth -= 1
            j += 1
        body = text[body_start:j - 1]
        env = _parse_width_condition(m.group(1))
        if env is not None:
            lo, hi = env
            _consume_flat(body, lo, hi, consume)
        pos = j
    _consume_flat(text[pos:], 0.0, INF, consume)
    return decls


def _consume_flat(chunk, min_w, max_w, emit):
    """Emit (selector, body) rules from a flat css chunk. Nested at-rules
    inside are skipped (their selectors come back tagged @nested)."""
    for selector, body in _split_rules(chunk):
        if selector == "@nested":
            continue
        emit(selector, body, min_w, max_w)


def resolve_scale(decls, breakpoints, *, root_px=16.0):
    """Fold declarations into {role: css_value} per breakpoint.

    Returns (scale_map, unresolved) where scale_map is
    {breakpoint: {role: value}} using last-wins cascade within the
    breakpoint's envelope, and unresolved is a list of
    {breakpoint, role, value, reason} for values eval_size rejects.
    """
    if isinstance(breakpoints, (str, bytes)) or not breakpoints:
        raise ScanError("breakpoints: need a non-empty sequence")
    bps = list(breakpoints)
    for bp in bps:
        if isinstance(bp, bool) or not isinstance(bp, (int, float)) or bp <= 0:
            raise ScanError(f"breakpoints: widths must be > 0, got {bp!r}")
    if any(bps[i] >= bps[i + 1] for i in range(len(bps) - 1)):
        raise ScanError("breakpoints: must be strictly increasing")
    if not isinstance(root_px, (int, float)) or isinstance(root_px, bool) \
            or root_px <= 0:
        raise ScanError(f"root_px: must be > 0, got {root_px!r}")
    out = {}
    unresolved = []
    for bp in bps:
        winner = {}
        for d in decls:
            if not (d["min_width"] <= bp <= d["max_width"]):
                continue
            winner[d["role"]] = d
        scale = {}
        for role in ROLES:
            d = winner.get(role)
            if d is None:
                continue
            try:
                eval_size(d["value"], bp, root_px=root_px)
            except FontScaleRatioError as exc:
                unresolved.append({"breakpoint": bp, "role": role,
                                   "value": d["value"], "reason": str(exc)})
                continue
            scale[role] = d["value"]
        out[bp] = scale
    return out, unresolved


def build_scales(css_texts, breakpoints, *, root_px=16.0,
                 ladder=("h1", "h2", "h3", "h4"), body_role="body"):
    """Full scan: join css_texts in order, extract decls, resolve scales.

    Returns the per-breakpoint {role: value} maps plus declarations and
    unresolved entries, ready for font_scale_ratio_chk.check_scale.
    """
    if isinstance(css_texts, str):
        css_texts = [css_texts]
    all_decls = []
    for t in css_texts:
        base = len(all_decls)
        for d in scan_css(t):
            d = dict(d)
            d["order"] = base + d["order"]
            all_decls.append(d)
    scales, unresolved = resolve_scale(all_decls, breakpoints,
                                       root_px=root_px)
    # keep only breakpoints with a body role + >=1 ladder heading; the
    # returned map keeps body + the ladder roles present (check_scale's
    # _check_ladder filters unmatched rungs itself)
    complete = {}
    for bp, scale in scales.items():
        roles = set(scale)
        if body_role in roles and roles & set(ladder):
            complete[bp] = {r: scale[r] for r in ladder if r in scale}
            complete[bp][body_role] = scale[body_role]
    return {"schema": SCHEMA, "breakpoints": list(breakpoints),
            "declarations": all_decls, "scales": complete,
            "unresolved": unresolved,
            "counts": {"declarations": len(all_decls),
                       "breakpoints_with_scale": len(complete),
                       "unresolved": len(unresolved)}}


_STYLE_BLOCK_RE = re.compile(r"<style\b[^>]*>(.*?)</style>", re.I | re.S)


def extract_style_blocks(html_text):
    """Inline <style> block bodies of an HTML document, in order."""
    if not isinstance(html_text, str):
        raise ScanError(f"html: must be str, got {type(html_text).__name__}")
    return [m.group(1) for m in _STYLE_BLOCK_RE.finditer(html_text)]


def grade_scales(scales, breakpoints, *, body_role="body",
                 ladder=("h1", "h2", "h3", "h4"), root_px=16.0,
                 min_step_ratio=1.10, min_heading_ratio=1.25,
                 min_body_px=16.0):
    """Grade per-breakpoint resolved scales with check_scale at each width
    (FSR001-004/006 are per-width laws) plus the cross-width FSR005
    negative-slope law computed directly on the resolved px matrix."""
    if not isinstance(scales, dict):
        raise ScanError(f"scales: must be dict, got {type(scales).__name__}")
    per_bp = {}
    for bp in breakpoints:
        scale = scales.get(bp)
        if not scale or body_role not in scale:
            continue
        per_bp[bp] = check_scale(
            scale, [bp], body_role=body_role, ladder=ladder,
            min_step_ratio=min_step_ratio,
            min_heading_ratio=min_heading_ratio,
            min_body_px=min_body_px, root_px=root_px)
    slopes = []
    rungs = [r for r in ladder if r != body_role] + [body_role]
    ordered = sorted(per_bp)
    for role in rungs:
        series = [(bp, per_bp[bp]["matrix"][str(bp)].get(role))
                  for bp in ordered]
        series = [(bp, px) for bp, px in series if px is not None]
        for (lo, lo_px), (hi, hi_px) in zip(series, series[1:]):
            if hi_px < lo_px - 1e-9:
                slopes.append({
                    "code": FSR_NEG_SLOPE, "severity": "error",
                    "role": role, "breakpoint": hi,
                    "message": f"{role} shrinks from {lo:g}px ({lo_px:g}) "
                               f"to {hi:g}px ({hi_px:g}): negative "
                               f"media-override slope"})
    errors = sum(r["counts"]["errors"] for r in per_bp.values()) \
        + len(slopes)
    warnings = sum(r["counts"]["warnings"] for r in per_bp.values())
    return {
        "schema": "l3-portfolio/css-font-decl-grade/v1",
        "ok": errors == 0,
        "breakpoints": list(ordered),
        "per_breakpoint": {str(bp): per_bp[bp] for bp in ordered},
        "slope_findings": slopes,
        "counts": {"graded_breakpoints": len(per_bp), "errors": errors,
                   "warnings": warnings},
    }


def scan_site(root, breakpoints=(360, 768, 1440), *, pattern="**/*.html",
              body_role="body", ladder=("h1", "h2", "h3", "h4"),
              root_px=16.0):
    """Sweep every HTML page under root: inline <style> declarations ->
    per-breakpoint scales -> graded findings. Deterministic path order."""
    root = Path(root)
    if not root.is_dir():
        raise ScanError(f"root: not a directory: {root}")
    bps = list(breakpoints)
    for bp in bps:
        if isinstance(bp, bool) or not isinstance(bp, (int, float)) \
                or bp <= 0:
            raise ScanError(f"breakpoints: widths must be > 0, got {bp!r}")
    if any(bps[i] >= bps[i + 1] for i in range(len(bps) - 1)):
        raise ScanError("breakpoints: must be strictly increasing")
    pages = []
    for path in sorted(root.glob(pattern)):
        html = path.read_text(encoding="utf-8", errors="replace")
        blocks = extract_style_blocks(html)
        if not blocks:
            continue
        page = build_scales(blocks, bps, root_px=root_px, ladder=ladder,
                            body_role=body_role)
        graded = grade_scales(page["scales"], bps, body_role=body_role,
                              ladder=ladder, root_px=root_px)
        pages.append({
            "path": path.relative_to(root).as_posix(),
            "style_blocks": len(blocks),
            "declarations": page["counts"]["declarations"],
            "scales": page["counts"]["breakpoints_with_scale"],
            "unresolved": page["counts"]["unresolved"],
            "grade": graded,
        })
    totals = {
        "pages": len(pages),
        "declarations": sum(p["declarations"] for p in pages),
        "errors": sum(p["grade"]["counts"]["errors"] for p in pages),
        "warnings": sum(p["grade"]["counts"]["warnings"] for p in pages),
        "unresolved": sum(p["unresolved"] for p in pages),
    }
    return {"schema": "l3-portfolio/css-font-decl-scan-site/v1",
            "breakpoints": bps, "pages": pages, "totals": totals}


def format_findings(report):
    """One stable line per site-sweep finding: ``PATH @bp ROLE CODE [sev]``."""
    lines = []
    for page in report["pages"]:
        for bp in page["grade"]["breakpoints"]:
            for f in page["grade"]["per_breakpoint"][str(bp)]["findings"]:
                lines.append(f"{page['path']} @{bp:g}px {f['role']} "
                             f"{f['code']} [{f['severity']}] {f['message']}")
        for f in page["grade"]["slope_findings"]:
            lines.append(f"{page['path']} @{f['breakpoint']:g}px "
                         f"{f['role']} {f['code']} [error] {f['message']}")
    return lines
