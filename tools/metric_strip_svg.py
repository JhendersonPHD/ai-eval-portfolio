#!/usr/bin/env python3
"""metric_strip_svg.py — synthetic headline KPI strip (JSON -> SVG).

Schema: l3-portfolio/metric-strip/v1

    {
      "schema": "l3-portfolio/metric-strip/v1",
      "title": "Portfolio at a glance",
      "subtitle": "optional one-liner",          # optional string
      "metrics": [                                # 3..5 entries, input order
        {"name": "Benchmarks offline", "value": 128, "unit": "tests",
         "tone": "good"}                          # tone: default|good|warn|bad
      ]
    }

Renders ONE dark-theme accessible inline-SVG banner (role="img" +
aria-labelledby title/desc, zero external CDN, zero network). Pure stdlib:
json, sys. Output goes to stdout; --json emits a payload instead.

Laws (all fail-closed with rc 2 and a pinned kind on stderr):

  SCHEMA      spec must be a dict with schema == l3-portfolio/metric-strip/v1.
  TITLE       non-empty string (or --title override); SUBTITLE optional string.
  METRIC-COUNT 3..5 metrics inclusive (boundary-exact: 2 and 6 fail).
  KPI-ORDER  tiles render in INPUT order, never sorted.
  VALUE       finite number (bool rejected); rendered "%g" (shortest form,
              128 -> "128", 0.861 -> "0.861").
  UNIT        optional string; appended after a single space when non-empty,
              omitted entirely when empty (no trailing space artifact).
  TONE        default|good|warn|bad -> pinned accent color; default uses the
              plain value color (no accent). Color shows goodness only.
  ESCAPE      &, <, > escaped in every text node.
  ACCESSIBILITY  <title id="ms-t"> + <desc id="ms-d"> with a per-metric
              summary sentence; svg role="img" aria-labelledby="ms-t ms-d".
  GEOMETRY    width = 2*PAD + n*TILE_W + (n-1)*GAP; height = HEADER_H (+24 if
              subtitle) + TILE_H + PAD; viewBox matches width/height exactly.
  DETERMINISM same input -> byte-identical output (no timestamps, no randomness).
  rc          0 success; 2 usage / bad-spec-json / first fail-closed violation.

Embedded-use note: ids use the fixed "ms-" prefix, so TWO strips inlined on
one page collide (svg duplicate-id law, fuzzbomb.github.io). Render one
banner per page, or namespace ids at the embed site.
"""

from __future__ import annotations

import json
import sys

SCHEMA = "l3-portfolio/metric-strip/v1"

# --- geometry (pinned) ------------------------------------------------------
TILE_W = 200
TILE_H = 96
GAP = 16
PAD = 16
HEADER_H = 56
SUBTITLE_H = 24
TILE_RX = 10

# --- palette (pinned, GitHub-dark family) -----------------------------------
C_CANVAS = "#0d1117"
C_TILE = "#161b22"
C_STROKE = "#30363d"
C_VALUE = "#e6edf3"
C_LABEL = "#8b949e"
TONES = {
    "default": C_VALUE,
    "good": "#3fb950",
    "warn": "#d29922",
    "bad": "#f85149",
}

FONT = "system-ui, -apple-system, 'Segoe UI', sans-serif"

MAX_METRICS = 5
MIN_METRICS = 3


class Fail(Exception):
    """Fail-closed validation error carrying a pinned kind name."""

    def __init__(self, kind: str) -> None:
        super().__init__(kind)
        self.kind = kind


def esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def fmt(v: float) -> str:
    """Shortest deterministic rendering of a KPI value."""
    return "%g" % v


def _num(v: object) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise Fail("bad-value")
    f = float(v)
    if f != f or f in (float("inf"), float("-inf")):
        raise Fail("bad-value")
    return f


def validate(spec: object, title_override: str | None) -> tuple[str, str | None, list[dict]]:
    """Return (title, subtitle, validated KPI rows) in input order."""
    if not isinstance(spec, dict):
        raise Fail("bad-schema")
    if spec.get("schema") != SCHEMA:
        raise Fail("bad-schema")
    title = title_override if title_override is not None else spec.get("title")
    if not isinstance(title, str) or not title.strip():
        raise Fail("bad-title")
    subtitle = spec.get("subtitle")
    if subtitle is not None and not isinstance(subtitle, str):
        raise Fail("bad-subtitle")
    metrics = spec.get("metrics")
    if not isinstance(metrics, list):
        raise Fail("bad-metrics")
    if not (MIN_METRICS <= len(metrics) <= MAX_METRICS):
        raise Fail("metric-count")
    rows: list[dict] = []
    for m in metrics:
        if not isinstance(m, dict):
            raise Fail("bad-entry")
        name = m.get("name")
        if not isinstance(name, str) or not name.strip():
            raise Fail("bad-name")
        value = _num(m.get("value"))
        unit = m.get("unit", "")
        if not isinstance(unit, str):
            raise Fail("bad-unit")
        tone = m.get("tone", "default")
        if tone not in TONES:
            raise Fail("bad-tone")
        rows.append({"name": name, "value": value, "unit": unit, "tone": tone})
    return title, subtitle, rows


def summary_text(title: str, rows: list[dict]) -> str:
    parts = []
    for r in rows:
        u = (" " + r["unit"]) if r["unit"] else ""
        parts.append("%s: %s%s" % (r["name"], fmt(r["value"]), u))
    return "%s — %s." % (title, "; ".join(parts))


def render(spec: object, title_override: str | None = None) -> tuple[str, dict]:
    """Return (svg_text, payload). Raises Fail(kind) on the first violation."""
    title, subtitle, rows = validate(spec, title_override)
    if subtitle is None:
        subtitle = spec.get("subtitle")  # type: ignore[union-attr]
    n = len(rows)
    width = 2 * PAD + n * TILE_W + (n - 1) * GAP
    header = HEADER_H + (SUBTITLE_H if subtitle else 0)
    height = header + TILE_H + PAD

    lines: list[str] = []
    lines.append(
        '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" '
        'viewBox="0 0 %d %d" role="img" aria-labelledby="ms-t ms-d" '
        'font-family="%s">' % (width, height, width, height, FONT)
    )
    lines.append('<title id="ms-t">%s</title>' % esc(title))
    lines.append("<desc id=\"ms-d\">%s</desc>" % esc(summary_text(title, rows)))
    lines.append(
        '<rect width="%d" height="%d" fill="%s"/>' % (width, height, C_CANVAS)
    )
    lines.append(
        '<text x="%d" y="34" font-size="17" font-weight="600" fill="%s">%s</text>'
        % (PAD, C_VALUE, esc(title))
    )
    if subtitle:
        lines.append(
            '<text x="%d" y="50" font-size="12" fill="%s">%s</text>'
            % (PAD, C_LABEL, esc(subtitle))
        )
    for i, r in enumerate(rows):
        tile_x = PAD + i * (TILE_W + GAP)
        tile_y = header
        lines.append(
            '<rect x="%d" y="%d" width="%d" height="%d" rx="%d" fill="%s" '
            'stroke="%s" stroke-width="1"/>'
            % (tile_x, tile_y, TILE_W, TILE_H, TILE_RX, C_TILE, C_STROKE)
        )
        accent = TONES[r["tone"]]
        u = (" " + r["unit"]) if r["unit"] else ""
        lines.append(
            '<text x="%d" y="%d" font-size="28" font-weight="700" fill="%s">%s</text>'
            % (tile_x + 16, tile_y + 46, accent, esc(fmt(r["value"]) + u))
        )
        lines.append(
            '<text x="%d" y="%d" font-size="12" fill="%s">%s</text>'
            % (tile_x + 16, tile_y + 74, C_LABEL, esc(r["name"]))
        )
    lines.append("</svg>")
    svg = "\n".join(lines) + "\n"

    payload = {
        "schema": SCHEMA,
        "title": title,
        "metrics": [
            {"name": r["name"], "value": r["value"], "unit": r["unit"], "tone": r["tone"]}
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
        print("usage: metric_strip_svg.py <spec.json> [--json] [--title T]", file=sys.stderr)
        return 2
    try:
        with open(pos[0], encoding="utf-8") as fh:
            spec = json.load(fh)
    except (OSError, json.JSONDecodeError):
        print("metric_strip_svg: bad-spec-json", file=sys.stderr)
        return 2
    try:
        svg, payload = render(spec, title_override)
    except Fail as f:
        print("metric_strip_svg: %s" % f.kind, file=sys.stderr)
        return 2
    if as_json:
        print(json.dumps(payload, indent=2))
    else:
        sys.stdout.write(svg)
    return 0


if __name__ == "__main__":
    sys.exit(main())