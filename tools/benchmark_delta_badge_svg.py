#!/usr/bin/env python3
"""benchmark_delta_badge_svg.py — synthetic eval-comparison delta badges (JSON -> SVG).

Schema: l3-portfolio/benchmark-delta-badge/v1. Pure stdlib, zero external CDN.

Input spec JSON:
  {"schema": "l3-portfolio/benchmark-delta-badge/v1",
   "title": "...",
   "metrics": [{"name": str, "before": num, "after": num,
                "higher_is_better": bool (OPTIONAL, default true),
                "unit": str (OPTIONAL, default "")}]}

Output: a deterministic, accessible, dark-theme SVG on stdout — one row per
metric: name | before<unit> -> after<unit> | [arrow + delta%] badge.

LAWS
  SCHEMA/TITLE/METRICS/ENTRY  fail-closed kinds (rc 2), first failure wins.
  METRIC-ORDER                input order is rendered order; NEVER sorted.
  BASELINE                    before <= 0 fails closed (zero-baseline /
                              negative-baseline); delta_abs = after - before;
                              delta_pct = 100 * (after - before) / before.
  DIRECTION                   tie iff delta_abs == 0; else improvement iff
                              (higher_is_better and delta > 0) or
                              (not higher_is_better and delta < 0); else
                              regression.
  ARROW-FROM-DELTA            up iff delta > 0, down iff delta < 0, dash iff
                              tie. The arrow shows CHANGE; the COLOR shows
                              GOODNESS. They are independent laws.
  BADGE-COLOR                 improvement #3fb950 / regression #f85149 /
                              tie #8b949e; badge glyph+text #0d1117.
  FORMAT                      pct "%+.1f%%" (signed, one decimal);
                              before/after "%g" + unit.
  A11Y                        svg role="img", aria-labelledby="bd-t bd-d",
                              <title id="bd-t">, <desc id="bd-d">; the desc
                              enumerates every metric:
                              "name: bU -> aU (+x.x%, direction); ...".
  DARK                        canvas #0d1117, title/name #e6edf3,
                              values #8b949e (GitHub-dark family, pinned).
  GEOMETRY                    W=640 ROW_H=44 HEADER_H=64 PAD=16;
                              badge 96x28 rx=8 at x=W-PAD-96, y=row+8.
  DETERMINISM                 no clock, no randomness; byte-identical
                              re-renders for identical specs.

rc: 0 ok; 2 fail-closed kinds: usage, bad-spec-json, bad-schema, bad-title,
bad-metrics, bad-entry, bad-name, bad-number, bad-direction, bad-unit,
zero-baseline, negative-baseline.
"""

from __future__ import annotations

import json
import sys

SCHEMA = "l3-portfolio/benchmark-delta-badge/v1"

# --- geometry (pinned) -----------------------------------------------------
W = 640
ROW_H = 44
HEADER_H = 64
PAD = 16
BADGE_W = 96
BADGE_H = 28
BADGE_RX = 8

# --- palette (pinned, GitHub-dark family) ----------------------------------
C_CANVAS = "#0d1117"
C_TEXT = "#e6edf3"
C_MUTED = "#8b949e"
C_BADGE_TEXT = "#0d1117"
DIRECTIONS = {"improvement": "#3fb950", "regression": "#f85149", "tie": "#8b949e"}

FONT = "system-ui, -apple-system, 'Segoe UI', sans-serif"

# 12x12 arrow glyphs (pinned path data), referenced via <use href>.
ARROWS = {
    "up": "M6 1 L11 9 L1 9 Z",
    "down": "M6 11 L1 3 L11 3 Z",
    "dash": "M1 5 L11 5 L11 7 L1 7 Z",
}


class Fail(Exception):
    """Fail-closed validation error carrying a pinned kind name."""

    def __init__(self, kind: str) -> None:
        super().__init__(kind)
        self.kind = kind


def esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def fmt(v: float) -> str:
    """Shortest deterministic rendering of a before/after value."""
    return "%g" % v


def fpct(v: float) -> str:
    """Signed one-decimal percentage."""
    return "%+.1f%%" % v


def arrow_for_delta(delta: float) -> str:
    if delta > 0:
        return "up"
    if delta < 0:
        return "down"
    return "dash"


def direction_for(before: float, after: float, hib: bool) -> str:
    delta = after - before
    if delta == 0:
        return "tie"
    if hib and delta > 0:
        return "improvement"
    if (not hib) and delta < 0:
        return "improvement"
    return "regression"


def _num(v: object) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise Fail("bad-number")
    f = float(v)
    if f != f or f in (float("inf"), float("-inf")):
        raise Fail("bad-number")
    return f


def validate(spec: object, title_override: str | None) -> list[dict]:
    """Return the validated metric rows, in input order."""
    if not isinstance(spec, dict):
        raise Fail("bad-schema")
    if spec.get("schema") != SCHEMA:
        raise Fail("bad-schema")
    title = title_override if title_override is not None else spec.get("title")
    if not isinstance(title, str) or not title.strip():
        raise Fail("bad-title")
    metrics = spec.get("metrics")
    if not isinstance(metrics, list) or not metrics:
        raise Fail("bad-metrics")
    rows: list[dict] = []
    for m in metrics:
        if not isinstance(m, dict):
            raise Fail("bad-entry")
        name = m.get("name")
        if not isinstance(name, str) or not name.strip():
            raise Fail("bad-name")
        before = _num(m.get("before"))
        after = _num(m.get("after"))
        hib = m.get("higher_is_better", True)
        if not isinstance(hib, bool):
            raise Fail("bad-direction")
        unit = m.get("unit", "")
        if not isinstance(unit, str):
            raise Fail("bad-unit")
        if before == 0:
            raise Fail("zero-baseline")
        if before < 0:
            raise Fail("negative-baseline")
        delta = after - before
        rows.append(
            {
                "name": name,
                "before": before,
                "after": after,
                "unit": unit,
                "higher_is_better": hib,
                "delta_abs": delta,
                "delta_pct": 100.0 * delta / before,
                "direction": direction_for(before, after, hib),
            }
        )
    return rows


def summary_text(rows: list[dict]) -> str:
    parts = []
    for r in rows:
        u = r["unit"]
        parts.append(
            "%s: %s%s \u2192 %s%s (%s, %s)"
            % (
                r["name"],
                fmt(r["before"]),
                u,
                fmt(r["after"]),
                u,
                fpct(r["delta_pct"]),
                r["direction"],
            )
        )
    return "Benchmark delta badges \u2014 " + "; ".join(parts) + "."


def render(spec: object, title_override: str | None = None) -> tuple[str, dict]:
    """Return (svg_text, payload). Raises Fail(kind) on the first violation."""
    rows = validate(spec, title_override)
    title = title_override if title_override is not None else spec.get("title")  # type: ignore[union-attr]
    n = len(rows)
    height = HEADER_H + n * ROW_H + PAD
    badge_x = W - PAD - BADGE_W

    lines: list[str] = []
    lines.append(
        '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" '
        'viewBox="0 0 %d %d" role="img" aria-labelledby="bd-t bd-d" '
        'font-family="%s">' % (W, height, W, height, FONT)
    )
    lines.append("<title id=\"bd-t\">%s</title>" % esc(title))
    lines.append("<desc id=\"bd-d\">%s</desc>" % esc(summary_text(rows)))
    lines.append("<defs>")
    for key in ("up", "down", "dash"):
        lines.append("<path id=\"bd-%s\" d=\"%s\"/>" % (key, ARROWS[key]))
    lines.append("</defs>")
    lines.append(
        "<rect width=\"%d\" height=\"%d\" fill=\"%s\"/>" % (W, height, C_CANVAS)
    )
    lines.append(
        "<text x=\"%d\" y=\"38\" font-size=\"16\" font-weight=\"600\" fill=\"%s\">%s</text>"
        % (PAD, C_TEXT, esc(title))
    )
    for i, r in enumerate(rows):
        row_y = HEADER_H + i * ROW_H
        baseline = row_y + 27
        u = r["unit"]
        lines.append(
            "<text x=\"%d\" y=\"%d\" font-size=\"14\" fill=\"%s\">%s</text>"
            % (PAD, baseline, C_TEXT, esc(r["name"]))
        )
        lines.append(
            "<text x=\"%d\" y=\"%d\" font-size=\"13\" fill=\"%s\">%s \u2192 %s</text>"
            % (PAD + 230, baseline, C_MUTED, fmt(r["before"]) + u, fmt(r["after"]) + u)
        )
        badge_y = row_y + (ROW_H - BADGE_H) // 2
        color = DIRECTIONS[r["direction"]]
        lines.append(
            "<rect x=\"%d\" y=\"%d\" width=\"%d\" height=\"%d\" rx=\"%d\" fill=\"%s\"/>"
            % (badge_x, badge_y, BADGE_W, BADGE_H, BADGE_RX, color)
        )
        key = arrow_for_delta(r["delta_abs"])
        lines.append(
            "<use href=\"#bd-%s\" transform=\"translate(%d,%d)\" fill=\"%s\"/>"
            % (key, badge_x + 12, badge_y + (BADGE_H - 12) // 2, C_BADGE_TEXT)
        )
        lines.append(
            "<text x=\"%d\" y=\"%d\" font-size=\"13\" font-weight=\"600\" fill=\"%s\">%s</text>"
            % (badge_x + 32, badge_y + 19, C_BADGE_TEXT, fpct(r["delta_pct"]))
        )
    lines.append("</svg>")
    svg = "\n".join(lines) + "\n"

    payload = {
        "schema": SCHEMA,
        "title": title,
        "metrics": [
            {
                "name": r["name"],
                "before": r["before"],
                "after": r["after"],
                "unit": r["unit"],
                "higher_is_better": r["higher_is_better"],
                "delta_abs": r["delta_abs"],
                "delta_pct": r["delta_pct"],
                "direction": r["direction"],
            }
            for r in rows
        ],
        "bytes": len(svg.encode("utf-8")),
    }
    return svg, payload


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    title_override: str | None = None
    as_json = False
    pos: list[str] = []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--json":
            as_json = True
            i += 1
        elif a == "--title" and i + 1 < len(argv):
            title_override = argv[i + 1]
            i += 2
        else:
            pos.append(a)
            i += 1
    if len(pos) != 1:
        print("usage: benchmark_delta_badge_svg.py <spec.json> [--json] [--title T]", file=sys.stderr)
        return 2
    try:
        with open(pos[0], encoding="utf-8") as fh:
            spec = json.load(fh)
    except (OSError, json.JSONDecodeError):
        print("benchmark_delta_badge_svg: bad-spec-json", file=sys.stderr)
        return 2
    try:
        svg, payload = render(spec, title_override)
    except Fail as f:
        print("benchmark_delta_badge_svg: %s" % f.kind, file=sys.stderr)
        return 2
    if as_json:
        print(json.dumps(payload, indent=2))
    else:
        sys.stdout.write(svg)
    return 0


if __name__ == "__main__":
    sys.exit(main())