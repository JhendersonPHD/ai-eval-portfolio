#!/usr/bin/env python3
"""leaderboard_badge_strip.py — synthetic ranking KPI badge strip (JSON -> HTML).

Schema: l3-portfolio/leaderboard-badges/v1. Pure stdlib, zero external CDN.

Input spec JSON:
  {"schema": "l3-portfolio/leaderboard-badges/v1",
   "title": "...",
   "badges": [{"label": str, "value": str,
               "rank": int (OPTIONAL, >=1, never re-sorts),
               "tone": "good"|"warn"|"bad"|"neutral" (OPTIONAL, default "neutral")}]}

Output: a deterministic, accessible, dark-theme HTML SNIPPET on stdout —
  <figure class="lbs-wrap">
    <figcaption>title — N ranking KPIs, ...</figcaption>
    <svg role="img" aria-labelledby="lbs-t lbs-d" xmlns="...">
      <title id="lbs-t">…</title><desc id="lbs-d">…</desc>
      <rect class="lbs-canvas" …/>
      <clipPath id="lbs-clip-N">…</clipPath>
      <g class="lbs-pill"><title>…</title><rect …/><rect …/><text …/><text …/></g>
    </svg>
  </figure>

LAWS
  SCHEMA/TITLE/BADGES/ENTRY  fail-closed kinds (rc 2), FIRST failure wins:
                             the report names one cause, never a pile of them.
  BADGE-ORDER                input order is rendered order; NEVER sorted by
                             rank. `rank` is DISPLAY text ("#N ") inside the
                             label segment, not a sort key — a leaderboard that
                             re-sorts under the reader's feet is not
                             deterministic, and the reader already knows the
                             document's order carries meaning.
  BLAME                      structural failures (bad json, a non-dict
                             payload, a blank/non-string title, absent or
                             empty badges) blame "-"; a wrong schema blames the
                             value that arrived ("-" when the key is absent);
                             every per-badge failure blames "b<N>" or
                             "b<N>:<field>", and the FIRST failure only.
  WIDTH                      segment width = PAD_X*2 + len(text)*CHAR_W, where
                             the label text INCLUDES the "#N " rank prefix;
                             pill width = label_w + value_w; pills are laid out
                             left to right with GAP between them. This is an
                             ESTIMATED monospace advance, so a real font may
                             render slightly wider or narrower — disclosed here
                             and in the caption rather than hidden.
                             The first pill starts at x = PAD, so the 2*PAD
                             svg padding is real on BOTH sides.
  FIT                        svg width > MAX_W fails closed as `too_wide`;
                             a label or value longer than MAX_TEXT characters
                             fails closed as `text_too_long` (per badge, first
                             offender blamed as "b<N>:<field>").
  TONE                       good #3fb950 / warn #d29922 / bad #f85149 /
                             neutral #8b949e on the value segment; an unknown
                             tone is a VIOLATION, never a silent default.
                             Value-segment text is #0d1117 on all four tones;
                             the >=4.5:1 contrast ratio for every pair is
                             pinned by test, not by eye.
  PILL-GEOMETRY              one clipPath per pill (id lbs-clip-<N>, N =
                             1-based input index) clips a rounded rect, then
                             the label and value segments are drawn as plain
                             rects inside it: rounded OUTER corners, square
                             seam, a true pill (RX = H/2) rather than two
                             touching lozenges.
  A11Y                       svg role="img", aria-labelledby="lbs-t lbs-d",
                             <title id="lbs-t">, <desc id="lbs-d">; the desc
                             enumerates EVERY badge with its tone as a WORD
                             ("#1 judge accuracy: 94.6% (good); …") so tone is
                             never encoded by colour alone; each pill also
                             carries a <title> tooltip naming itself.
  ESCAPE                     & < > " escaped in every text node and attribute.
  DARK                       canvas #0d1117, label segment #30363d, label text
                             #e6edf3, caption #8b949e (GitHub-dark family).
  ZERO-EXTERNAL              the only `http` in the document is the SVG
                             xmlns; every `url(` target is a local `#fragment`
                             (the clipPaths). No CDN, no <link>, no <script>.
  DETERMINISM                no clock, no randomness; byte-identical
                             re-renders for identical specs.
  FINDINGS (rc 1)            single_badge (a "strip" of one pill is not a
                             strip), unranked_badge, duplicate_label — the
                             artifact renders and discloses the weakness.

CLI: leaderboard_badge_strip.py [INPUT] [--out DIR] [--title T] [--json]
  INPUT defaults to tools/leaderboard_badge_strip_example.json; --out defaults
  to runs/leaderboard-badge-strip/ and writes strip.html + results.json there.
  stdout carries the SNIPPET, or the envelope JSON with --json. results.json
  records the input path AS INVOKED, so a byte-compare harness must run from
  the nested repo ROOT (the wave-106 law).

rc: 0 ok; 1 findings; 2 fail-closed: usage, bad-input-json, bad-schema,
    bad-title, bad-badges, bad-entry, bad-label, bad-value, bad-rank,
    bad-tone, text-too-long, too-wide.

Research anchors (live, via ops/research/search_hub.py --mode web):
- https://shields.io/ and https://shields.io/badges — the canonical two-tone
  badge model this strip follows: a LABEL segment and a VALUE segment sharing
  one rounded outline, static (no JavaScript, no remote asset). The estimated
  character-advance width law is this repo's own, disclosed as such.
- https://github.com/mgifford/ACCESSIBILITY.md/blob/main/examples/
  SVG_ACCESSIBILITY_BEST_PRACTICES.md — an SVG that carries meaning needs
  role="img" plus <title>/<desc> and an aria-labelledby pointing at them, which
  is the A11Y law above and the house law already pinned in
  benchmark_delta_badge_svg.py (the sibling delta-badge tool).
- https://www.htmhell.dev/adventcalendar/2026/13/ ("Accessible interactive
  SVG maps") and
  https://www.adacompliancepros.com/wcag-guides/aria-tooltip-accessible-name
  ("ARIA tooltip needs an accessible name") — a `<title>` inside a `<g>` IS
  that group's accessible name, so every pill tooltip names the metric, its
  value and its tone instead of repeating the visible label.
"""

from __future__ import annotations

import argparse
import json
import sys
from html import escape
from pathlib import Path
from typing import Any

SCHEMA = "l3-portfolio/leaderboard-badges/v1"
TOOL_NAME = "leaderboard_badge_strip"
_TOOLS = Path(__file__).resolve().parent
DEFAULT_INPUT = _TOOLS / "leaderboard_badge_strip_example.json"
DEFAULT_OUT = _TOOLS.parent / "runs" / "leaderboard-badge-strip"

# --- geometry (pinned) ------------------------------------------------------
FONT_SIZE = 11
CHAR_W = 6.6          # estimated advance per character at FONT_SIZE
PAD_X = 10.0          # horizontal padding inside each segment
GAP = 6.0             # between pills
H = 22.0              # pill height
RX = H / 2            # pill radius -> a true pill, not a lozenge
PAD = 12.0            # svg outer padding
BASELINE = H / 2 + 4  # text baseline offset (cap-height centre)
MAX_W = 1200.0        # svg width ceiling
MAX_TEXT = 48         # characters per label / value

# --- palette (pinned, GitHub-dark family) -----------------------------------
C_CANVAS = "#0d1117"
C_LABEL_BG = "#30363d"
C_LABEL_TEXT = "#e6edf3"
C_VALUE_TEXT = "#0d1117"
TONES = {"good": "#3fb950", "warn": "#d29922", "bad": "#f85149",
         "neutral": "#8b949e"}
FONT = "system-ui, -apple-system, 'Segoe UI', sans-serif"

FAIL_KINDS = ("bad_input_json", "bad_schema", "bad_title", "bad_badges",
              "bad_entry", "bad_label", "bad_value", "bad_rank", "bad_tone",
              "text_too_long", "too_wide")
FINDING_KINDS = ("single_badge", "unranked_badge", "duplicate_label")


# ---------------------------------------------------------------------- parse
def parse_input(text: str) -> tuple[dict[str, Any] | None, list[tuple[str, str]],
                                    list[str]]:
    """-> (spec | None, violations, findings). Violations are fail-closed and
    report the FIRST failure only; findings are collected for rc 1."""
    violations: list[tuple[str, str]] = []
    findings: list[str] = []
    try:
        doc = json.loads(text)
    except (json.JSONDecodeError, ValueError):
        return None, [("bad_input_json", "-")], findings
    if not isinstance(doc, dict):
        return None, [("bad_schema", "-")], findings
    if doc.get("schema") != SCHEMA:
        blame = "-" if "schema" not in doc else str(doc["schema"])
        return None, [("bad_schema", blame)], findings
    title = doc.get("title")
    if not isinstance(title, str) or not title.strip():
        return None, [("bad_title", "-")], findings
    badges = doc.get("badges")
    if not isinstance(badges, list) or not badges:
        return None, [("bad_badges", "-")], findings

    rows: list[dict[str, Any]] = []
    for i, entry in enumerate(badges):
        here = "b%d" % (i + 1)
        if not isinstance(entry, dict):
            violations.append(("bad_entry", here))
            break
        label = entry.get("label")
        if not isinstance(label, str) or not label.strip():
            violations.append(("bad_label", here))
            break
        value = entry.get("value")
        if not isinstance(value, str) or not value.strip():
            violations.append(("bad_value", here))
            break
        rank = entry.get("rank")
        if rank is None:
            rank_out: int | None = None
        elif isinstance(rank, bool) or not isinstance(rank, int) or rank < 1:
            violations.append(("bad_rank", here))
            break
        else:
            rank_out = rank
        tone = entry.get("tone", "neutral")
        if not isinstance(tone, str) or tone not in TONES:
            violations.append(("bad_tone", "%s:%s" % (here, tone)))
            break
        if len(label.strip()) > MAX_TEXT or len(value.strip()) > MAX_TEXT:
            field = "label" if len(label.strip()) > MAX_TEXT else "value"
            violations.append(("text_too_long", "%s:%s" % (here, field)))
            break
        rows.append({"label": label.strip(), "value": value.strip(),
                     "rank": rank_out, "tone": tone})

    if violations:
        return None, violations, findings

    if len(rows) < 2:
        findings.append("single_badge")
    if any(r["rank"] is None for r in rows):
        findings.append("unranked_badge")
    labels = [r["label"] for r in rows]
    if len(set(labels)) != len(labels):
        findings.append("duplicate_label")
    return {"title": title.strip(), "badges": rows}, [], findings


# --------------------------------------------------------------------- layout
def seg_width(text: str) -> float:
    """Estimated segment width: horizontal padding + one CHAR_W per character."""
    return PAD_X * 2 + len(text) * CHAR_W


def label_text(row: dict[str, Any]) -> str:
    """The label segment's visible text, rank prefix included."""
    if row["rank"] is None:
        return row["label"]
    return "#%d %s" % (row["rank"], row["label"])


def layout(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Left-to-right pill geometry. Pure: no clock, no randomness."""
    pills: list[dict[str, Any]] = []
    x = PAD
    for row in rows:
        lt = label_text(row)
        lw = seg_width(lt)
        vw = seg_width(row["value"])
        pills.append({"label_text": lt, "value_text": row["value"],
                      "label_w": lw, "value_w": vw, "x": x,
                      "w": lw + vw, "tone": row["tone"]})
        x += lw + vw + GAP
    total = (x - GAP - PAD) if rows else 0.0
    return {"pills": pills, "strip_w": total,
            "svg_w": total + PAD * 2, "svg_h": H + PAD * 2}


def fit_violation(lay: dict[str, Any]) -> list[tuple[str, str]]:
    """The FIT law: an over-wide strip fails closed (rc 2, nothing rendered),
    blaming the MEASURED svg width so the caller can see how far over it is."""
    if lay["svg_w"] > MAX_W:
        return [("too_wide", "%.1f" % lay["svg_w"])]
    return []


def desc_text(spec: dict[str, Any]) -> str:
    """The <desc> enumeration: every badge, its value and its tone AS A WORD."""
    parts = []
    for row in spec["badges"]:
        prefix = "#%d " % row["rank"] if row["rank"] is not None else ""
        parts.append("%s%s: %s (%s)" % (prefix, row["label"], row["value"],
                                        row["tone"]))
    return "; ".join(parts)


def pill_title(row: dict[str, Any]) -> str:
    prefix = "#%d " % row["rank"] if row["rank"] is not None else ""
    return "%s%s — %s (%s)" % (prefix, row["label"], row["value"], row["tone"])


def caption_text(spec: dict[str, Any], lay: dict[str, Any]) -> str:
    n = len(spec["badges"])
    return ("%s — %d ranking KPI%s, rendered left to right in INPUT order "
            "(rank is display text and never re-sorts); pill widths are "
            "estimated at %.1fpx per character, so a real font may render "
            "slightly wider or narrower; strip %.1fpx wide."
            % (spec["title"], n, "" if n == 1 else "s", CHAR_W, lay["strip_w"]))


# --------------------------------------------------------------------- render
def esc(value: Any) -> str:
    return escape(str(value), quote=True)


def render_html(spec: dict[str, Any], lay: dict[str, Any]) -> str:
    """The document snippet. Deterministic: every value comes from the spec."""
    svg_w = round(lay["svg_w"])
    svg_h = round(lay["svg_h"])
    out: list[str] = []
    out.append('<figure class="lbs-wrap">')
    out.append("<figcaption>" + esc(caption_text(spec, lay)) + "</figcaption>")
    out.append('<svg class="lbs-svg" width="%d" height="%d" viewBox="0 0 %d %d"'
               ' role="img" aria-labelledby="lbs-t lbs-d" font-family="%s"'
               ' xmlns="http://www.w3.org/2000/svg">'
               % (svg_w, svg_h, svg_w, svg_h, FONT))
    out.append('<title id="lbs-t">' + esc(spec["title"]) + "</title>")
    out.append('<desc id="lbs-d">' + esc(desc_text(spec)) + "</desc>")
    out.append('<rect class="lbs-canvas" x="0" y="0" width="%d" height="%d"'
               ' rx="8" fill="%s"/>' % (svg_w, svg_h, C_CANVAS))
    for i, (row, pill) in enumerate(zip(spec["badges"], lay["pills"]), start=1):
        clip = "lbs-clip-%d" % i
        out.append('<clipPath id="%s"><rect x="%.1f" y="%.1f" width="%.1f"'
                   ' height="%.1f" rx="%.1f"/></clipPath>'
                   % (clip, pill["x"], 0.0, pill["w"], H, RX))
        out.append('<g class="lbs-pill" clip-path="url(#%s)">' % clip)
        out.append("<title>" + esc(pill_title(row)) + "</title>")
        out.append('<rect class="lbs-seg lbs-label" x="%.1f" y="%.1f"'
                   ' width="%.1f" height="%.1f" fill="%s"/>'
                   % (pill["x"], 0.0, pill["label_w"], H, C_LABEL_BG))
        out.append('<rect class="lbs-seg lbs-value" x="%.1f" y="%.1f"'
                   ' width="%.1f" height="%.1f" fill="%s"/>'
                   % (pill["x"] + pill["label_w"], 0.0, pill["value_w"], H,
                      TONES[row["tone"]]))
        out.append('<text class="lbs-text lbs-label-text" x="%.1f" y="%.1f"'
                   ' text-anchor="middle" font-size="%d" fill="%s">%s</text>'
                   % (pill["x"] + pill["label_w"] / 2, BASELINE, FONT_SIZE,
                      C_LABEL_TEXT, esc(pill["label_text"])))
        out.append('<text class="lbs-text lbs-value-text" x="%.1f" y="%.1f"'
                   ' text-anchor="middle" font-size="%d" fill="%s">%s</text>'
                   % (pill["x"] + pill["label_w"] + pill["value_w"] / 2,
                      BASELINE, FONT_SIZE, C_VALUE_TEXT, esc(pill["value_text"])))
        out.append("</g>")
    out.append("</svg>")
    out.append("</figure>")
    return "\n".join(out) + "\n"


def envelope(spec: dict[str, Any] | None, lay: dict[str, Any] | None,
             violations: list[tuple[str, str]], findings: list[str],
             input_path: str) -> dict[str, Any]:
    """The results.json payload. Records the input path AS INVOKED."""
    env: dict[str, Any] = {
        "tool": TOOL_NAME + ".py",
        "schema": SCHEMA,
        "title": spec["title"] if spec else None,
        "badges": spec["badges"] if spec else [],
        "violations": [{"kind": k, "blame": b} for k, b in violations],
        "findings": findings,
        "input": input_path,
    }
    if lay is not None:
        env["layout"] = {"strip_w": lay["strip_w"], "svg_w": lay["svg_w"],
                         "svg_h": lay["svg_h"], "char_w": CHAR_W,
                         "max_w": MAX_W,
                         "pill_widths": [round(p["w"], 1)
                                         for p in lay["pills"]]}
    else:
        env["layout"] = None
    return env


# ------------------------------------------------------------------------ CLI


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Render synthetic ranking KPIs into an accessible "
                    "dark-theme inline-SVG badge strip (JSON -> HTML, zero CDN).")
    ap.add_argument("input", nargs="?", type=Path, default=DEFAULT_INPUT,
                    help="the badge-strip document (default: the committed "
                         "example)")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT,
                    help="directory to write strip.html + results.json into")
    ap.add_argument("--title", help="override the document title")
    ap.add_argument("--json", action="store_true",
                    help="print the envelope JSON to stdout instead of the HTML")
    args = ap.parse_args(argv)

    try:
        text = args.input.read_text(encoding="utf-8")
    except OSError as exc:
        print("%s: usage: %s: %s" % (TOOL_NAME, args.input, exc), file=sys.stderr)
        return 2

    spec, violations, findings = parse_input(text)
    if args.title is not None and spec is not None:
        spec["title"] = args.title.strip() or spec["title"]

    lay = layout(spec["badges"]) if spec is not None else None
    if lay is not None:
        violations = fit_violation(lay)

    if violations:
        for kind, blame in violations:
            print("%s: violation %s %s" % (TOOL_NAME, kind, blame),
                  file=sys.stderr)
        env = envelope(spec, lay, violations, findings, str(args.input))
        if args.out is not None:
            args.out.mkdir(parents=True, exist_ok=True)
            (args.out / "results.json").write_text(
                json.dumps(env, indent=1) + "\n", encoding="utf-8")
        return 2

    html = render_html(spec, lay)
    env = envelope(spec, lay, violations, findings, str(args.input))
    if args.json:
        sys.stdout.write(json.dumps(env, indent=1) + "\n")
    else:
        sys.stdout.write(html)
    for finding in findings:
        print("%s: finding %s" % (TOOL_NAME, finding), file=sys.stderr)
    if args.out is not None:
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / "strip.html").write_text(html, encoding="utf-8")
        (args.out / "results.json").write_text(
            json.dumps(env, indent=1) + "\n", encoding="utf-8")
    return 1 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())