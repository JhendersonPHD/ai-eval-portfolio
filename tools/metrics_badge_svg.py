#!/usr/bin/env python3
"""metrics_badge_svg.py — accessible metric-badge SVG strip generator CLI.

Wave-269 HARD PIVOT deliverable (ft5_l3_jobhunt_outreach_packs): pure-Python
stdlib (json/argparse/math), zero deps, read-only on the input — renders a
crisp, high-contrast row of metric badge SVGs (Obsidian graphite palette,
site/style.css + landing.css house colors) from a JSON metrics doc
(schema `l3-portfolio/metric-badges/v1`) for portfolio project cards.
Research anchor: badge accessibility + WCAG contrast —
usethis.r-lib.org/articles/badge-accessibility.html and
www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html (search_hub
--mode web, 2026-12-21).

Input schema:
  {"title": str (optional),
   "badges": [{"label": str (non-empty, REQUIRED),
               "value": str|number (REQUIRED, bool rejected),
               "variant": "ok"|"accent"|"warn"|"neutral" (optional, default
                          "neutral"),
               "note": str (optional)}]}

Laws (pinned by test_metrics_badge_svg.py):
  * schema law — top level an object; every badge an object with a non-empty
    string `label` and a string|number `value` (bool rejected); `variant` in
    the 4-key set (default "neutral"); `note` a string when present; any
    break -> rc 1 + stderr message.
  * empty law — missing `badges` key or empty list -> rc 2; a placeholder
    badge ("no metrics" / "\u2014") is still emitted so the SVG stays valid.
  * accessibility law — root <svg role="img" aria-label="..."> with <title>
    AND <desc> as the first two children (check_svg_contrast.py A1-A3);
    root title = --title override > doc "title" > "Metric badges: N";
    every badge <g> carries its own <title> "LABEL: VALUE" (note appended
    as " \u2014 NOTE" when present). All text XML-escaped.
  * note law — a badge `note` renders ONLY inside the per-badge <title>;
    never as painted text (keeps the fixed 44px badge height).
  * obsidian palette law — page bg #07090e (--l-bg), badge panel #0e131c
    (--l-panel), border #263042, label text #b9c5d8 (--l-fg-2), value text
    variant-mapped: ok #3ee0a8 (--l-em), accent #3ad6f2 (--l-cy), warn
    #f7b955 (--l-am), neutral #eef2f8 (--l-fg).
  * contrast law — WCAG 2.x ratio (linearised sRGB, 0.04045 breakpoint,
    BT.709 weights) of every painted text color against the badge panel
    >= 4.5 (SC 1.4.3 AA); ratios exposed in the --json payload.
  * crisp law — integer coordinates everywhere; badge rects carry
    shape-rendering="crispEdges"; fixed badge height 44px, 8px outer
    margin, 10px inter-badge gap; viewBox == width == height attributes.
  * width law — deterministic text-width heuristic (0.60 * font-size per
    character, 12px side padding, 64px minimum badge width); badge width
    is monotone in its longest string; layout left-to-right in input order.
  * number law — numeric values render via %g (412 -> "412", 18.4 ->
    "18.4"); strings verbatim.
  * determinism — same input -> byte-identical SVG; no timestamps.
  * rc law — 0 rendered / 1 usage-IO-validation / 2 empty badges.
  * --json payload {input, title, count, badges[{label,value,variant,
    width}], contrast{variant: ratio}, width, height}; --json suppresses
    the SVG-to-stdout dump (SVG goes to --out or nowhere).
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from typing import Any, Dict, List, Optional

# --- Obsidian graphite palette (site/style.css :root + landing.css) -------
BG = "#07090e"          # --l-bg
PANEL = "#0e131c"       # --l-panel
BORDER = "#263042"      # darkened --l-line-2 for solid-hex determinism
LABEL_FG = "#b9c5d8"    # --l-fg-2
VALUE_COLORS = {
    "ok": "#3ee0a8",       # --l-em
    "accent": "#3ad6f2",   # --l-cy
    "warn": "#f7b955",     # --l-am
    "neutral": "#eef2f8",  # --l-fg
}
VARIANTS = ("ok", "accent", "warn", "neutral")

# --- crisp geometry constants (all integer px) -----------------------------
BADGE_H = 44
MARGIN = 8
GAP = 10
PAD_X = 12
MIN_BADGE_W = 64
CHAR_W = 0.60          # deterministic width heuristic, per font-size unit
LABEL_FS = 11
VALUE_FS = 15
MIN_TEXT_W = 24

FONT_STACK = ("system-ui,-apple-system,'Segoe UI',Inter,Roboto,"
              "'Helvetica Neue',Arial,sans-serif")


def _esc(s: str) -> str:
    """XML-escape text content and attribute values."""
    return (s.replace("&", "&amp;").replace("<", "&lt;")
             .replace(">", "&gt;").replace('"', "&quot;").replace("'", "&apos;"))


def _lin(c: float) -> float:
    """Linearise one sRGB channel (0..1), 0.04045 breakpoint (WCAG 2.x)."""
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _rel_lum(hex_color: str) -> float:
    """BT.709 relative luminance of a #rrggbb color."""
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)


def wcag_ratio(fg: str, bg: str) -> float:
    """WCAG 2.x contrast ratio CR = (L_lighter + .05) / (L_darker + .05)."""
    a, b = _rel_lum(fg), _rel_lum(bg)
    lighter, darker = max(a, b), min(a, b)
    return (lighter + 0.05) / (darker + 0.05)


def load_badges(path: str) -> Dict[str, Any]:
    """Read + validate the metrics JSON; ValueError on any law break."""
    with open(path, encoding="utf-8") as fh:
        doc = json.load(fh)
    if not isinstance(doc, dict):
        raise ValueError("top level must be an object")
    title = doc.get("title")
    if title is not None and not isinstance(title, str):
        raise ValueError("top-level 'title' must be a string")
    raw = doc.get("badges", [])
    if not isinstance(raw, list):
        raise ValueError("'badges' must be a list")
    badges: List[Dict[str, Any]] = []
    for i, rec in enumerate(raw):
        if not isinstance(rec, dict):
            raise ValueError("badge %d is not an object" % i)
        label = rec.get("label")
        if not isinstance(label, str) or not label.strip():
            raise ValueError("badge %d missing non-empty string 'label'" % i)
        value = rec.get("value")
        if isinstance(value, bool) or not isinstance(value, (int, float, str)):
            raise ValueError("badge %d 'value' not a string or number" % i)
        variant = rec.get("variant", "neutral")
        if variant not in VARIANTS:
            raise ValueError("badge %d variant %r not in %s"
                             % (i, variant, "/".join(VARIANTS)))
        note = rec.get("note")
        if note is not None and not isinstance(note, str):
            raise ValueError("badge %d 'note' not a string" % i)
        badges.append({"label": label, "value": value,
                       "variant": variant, "note": note})
    return {"title": title, "badges": badges}


def format_value(value: Any) -> str:
    """Numeric values via %g; strings verbatim."""
    if isinstance(value, (int, float)):
        return "%g" % value
    return str(value)


def text_width(s: str, font_size: int) -> int:
    """Deterministic width heuristic: 0.60 * font-size per character."""
    return max(MIN_TEXT_W, int(math.ceil(CHAR_W * font_size * len(s))))


def badge_width(badge: Dict[str, Any]) -> int:
    """Max of label/value heuristic widths + side padding, floor MIN_BADGE_W."""
    w = max(text_width(badge["label"], LABEL_FS),
            text_width(format_value(badge["value"]), VALUE_FS))
    return max(MIN_BADGE_W, w + 2 * PAD_X)


def render_svg(doc: Dict[str, Any], title_override: Optional[str] = None
               ) -> str:
    """Deterministic byte-stable SVG string for a validated doc."""
    badges = doc["badges"] or [
        {"label": "no metrics", "value": "\u2014", "variant": "neutral",
         "note": None}]
    count = len(doc["badges"])
    n = len(badges)
    if title_override is not None:
        root_title = title_override
    elif doc.get("title"):
        root_title = doc["title"]
    else:
        root_title = "Metric badges: %d" % count

    widths = [badge_width(b) for b in badges]
    total_w = MARGIN + sum(widths) + GAP * (n - 1) + MARGIN
    total_h = BADGE_H + 2 * MARGIN

    parts: List[str] = []
    parts.append(
        '<svg xmlns="http://www.w3.org/2000/svg" role="img" '
        'aria-label="%s" viewBox="0 0 %d %d" width="%d" height="%d">'
        % (_esc(root_title), total_w, total_h, total_w, total_h))
    parts.append("<title>%s</title>" % _esc(root_title))
    if n == 1 and doc.get("badges") == []:
        parts.append("<desc>No metric badges provided.</desc>")
    else:
        pairs = "; ".join("%s \u2014 %s" % (b["label"], format_value(b["value"]))
                          for b in badges)
        parts.append("<desc>%d metric badges: %s.</desc>" % (n, _esc(pairs)))

    parts.append('<rect x="0" y="0" width="%d" height="%d" fill="%s"/>'
                 % (total_w, total_h, BG))

    x = MARGIN
    for b, w in zip(badges, widths):
        val = format_value(b["value"])
        color = VALUE_COLORS[b["variant"]]
        badge_title = "%s: %s" % (b["label"], val)
        if b.get("note"):
            badge_title += " \u2014 %s" % b["note"]
        parts.append('<g class="badge" transform="translate(%d,%d)">'
                     % (x, MARGIN))
        parts.append("<title>%s</title>" % _esc(badge_title))
        parts.append(
            '<rect x="0" y="0" width="%d" height="%d" rx="9" fill="%s" '
            'stroke="%s" shape-rendering="crispEdges"/>'
            % (w, BADGE_H, PANEL, BORDER))
        parts.append(
            '<text x="%d" y="16" font-family="%s" font-size="%d" '
            'font-weight="600" fill="%s">%s</text>'
            % (PAD_X, FONT_STACK, LABEL_FS, LABEL_FG, _esc(b["label"])))
        parts.append(
            '<text x="%d" y="36" font-family="%s" font-size="%d" '
            'font-weight="700" fill="%s">%s</text>'
            % (PAD_X, FONT_STACK, VALUE_FS, color, _esc(val)))
        parts.append("</g>")
        x += w + GAP
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def json_payload(path: str, doc: Dict[str, Any],
                 title_override: Optional[str]) -> Dict[str, Any]:
    badges = doc["badges"]
    rendered = badges or [{"label": "no metrics", "value": "\u2014",
                           "variant": "neutral", "note": None}]
    return {
        "input": path,
        "title": title_override or doc.get("title")
        or "Metric badges: %d" % len(badges),
        "count": len(badges),
        "badges": [{"label": b["label"],
                    "value": format_value(b["value"]),
                    "variant": b["variant"],
                    "width": badge_width(b)} for b in badges],
        "contrast": {v: round(wcag_ratio(VALUE_COLORS[v], PANEL), 2)
                     for v in VARIANTS},
        "width": MARGIN * 2 + sum(badge_width(b) for b in rendered)
        + GAP * (len(rendered) - 1),
        "height": BADGE_H + 2 * MARGIN,
    }


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="Render accessible metric badge SVGs from JSON metrics.")
    ap.add_argument("input", help="metrics JSON path, or '-' for stdin")
    ap.add_argument("--out", help="write SVG here (default: stdout)")
    ap.add_argument("--title", help="override the root <title>/aria-label")
    ap.add_argument("--json", action="store_true",
                    help="emit the payload JSON instead of the SVG")
    args = ap.parse_args(argv)

    path = args.input
    try:
        if path == "-":
            doc = json.load(sys.stdin)
            # load_badges validates from disk; reuse by temp round-trip.
            doc = {"title": doc.get("title"), "badges": doc.get("badges", [])}
            if not isinstance(doc["badges"], list):
                raise ValueError("'badges' must be a list")
            for i, rec in enumerate(doc["badges"]):
                if not isinstance(rec, dict):
                    raise ValueError("badge %d is not an object" % i)
                label = rec.get("label")
                if not isinstance(label, str) or not label.strip():
                    raise ValueError("badge %d missing non-empty 'label'" % i)
                value = rec.get("value")
                if isinstance(value, bool) or not isinstance(value, (int, float, str)):
                    raise ValueError("badge %d 'value' not a string or number" % i)
                if rec.get("variant", "neutral") not in VARIANTS:
                    raise ValueError("badge %d bad 'variant'" % i)
                if rec.get("note") is not None and not isinstance(rec["note"], str):
                    raise ValueError("badge %d 'note' not a string" % i)
                rec["variant"] = rec.get("variant", "neutral")
        else:
            doc = load_badges(path)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print("metrics_badge_svg: %s" % exc, file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(json_payload(path, doc, args.title),
                         sort_keys=True, indent=1))
        return 0 if doc["badges"] else 2

    svg = render_svg(doc, args.title)
    if args.out:
        try:
            with open(args.out, "w", encoding="utf-8") as fh:
                fh.write(svg)
        except OSError as exc:
            print("metrics_badge_svg: %s" % exc, file=sys.stderr)
            return 1
        print("wrote %s (%d bytes)" % (args.out, len(svg.encode("utf-8"))))
    else:
        sys.stdout.write(svg)
    return 0 if doc["badges"] else 2


if __name__ == "__main__":
    sys.exit(main())
