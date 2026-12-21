#!/usr/bin/env python3
"""case_study_metric_bars_svg.py — case-study metric comparison bars (JSON -> HTML).

Schema `l3-portfolio/case-study-metric-bars/v1`:

    {
      "schema": "l3-portfolio/case-study-metric-bars/v1",
      "title": "H3 overview pipeline - before/after",
      "subtitle": "optional; trimmed",
      "metrics": [
        {"label": "Wrong-answer rate", "before": 9.4, "after": 3.1,
         "unit": "%", "lower_is_better": true},
        ...
      ]
    }

Renders 1..8 synthetic before/after engineering-outcome metrics as ONE
obsidian-dark-theme single-file HTML document whose payload is an INLINE
<svg> bar chart (zero external CDN, zero JS): every metric is a row with a
dim `before` bar and an obsidian `after` bar, normalized per row (width
proportional to value / max(before, after)), each carrying its %g value
text and a text delta badge BETTER / WORSE / FLAT (never color-alone).
Direction law: `lower_is_better` (default false) decides whether a decrease
or an increase is BETTER; equal values are FLAT; before == 0 yields a
verdict without a percentage (no divide-by-zero).

House palette pinned from the obsidian-editorial family (impact_tile_html /
explainer_sheet_html): bg #070b13, card #101828, text #e6edf7, obsidian
#a882ff, pass #38bdf8, warn #fb7185, dim #64748b. Inline <style> only,
@media print + print-color-adjust: exact.

Laws (fail-closed kinds; rc 2 with the kind name on stderr):
  SCHEMA          top-level dict + schema string exact, else bad-schema
  TITLE           required non-empty string (+ --title override), else bad-title
  SUBTITLE        optional string (trimmed); non-string -> bad-subtitle
  METRICS         list, else metrics-not-list
  METRIC-COUNT    1..8 boundary-exact (0 and 9 fail), else metric-count
  METRIC-ORDER    input order, never sorted
  METRIC-ROW      entry dict, else bad-metric-entry
  LABEL           required non-empty string (trimmed), else bad-metric-label
  BEFORE/AFTER    finite >= 0 numbers; bools rejected:
                  bad-before-type / bad-before-finite / bad-before-negative
                  bad-after-type  / bad-after-finite  / bad-after-negative
  UNIT            optional string (trimmed), else bad-unit
  LOWER-IS-BETTER optional bool (default false), else bad-lower-is-better
  DELTA           verdict BETTER/WORSE/FLAT + % change vs before
                  (boundary law: after == before -> FLAT; before == 0 ->
                  verdict with no percentage)
  SCALE           per-row normalization: width = value / max(before, after)
                  * MAX_W, rounded to 0.1 px; max == 0 -> both widths 0
  ESCAPE          HTML + SVG text escaped (& < >)
  PALETTE         pinned hexes present in the output
  NO-CDN          no external src/href/@import/url(http
  NO-JS           no <script>
  A11Y            svg role="img" aria-labelledby + <title>/<desc> ids;
                  per-row <g><title> tooltips; badges are TEXT, not color
  PRINT-CSS       @media print + print-color-adjust: exact
  DETERMINISM     same input -> byte-identical output
  rc              0 on success, 2 on bad-spec-json / usage / any Fail kind

CLI:  case_study_metric_bars_svg.py <spec.json> [--json] [--title T]
      --json prints the payload summary; default prints the HTML document.
"""

from __future__ import annotations

import json
import math
import sys

SCHEMA = "l3-portfolio/case-study-metric-bars/v1"

MIN_METRICS = 1
MAX_METRICS = 8

# --- house palette (pinned, obsidian-editorial family) -----------------------
C_BG = "#070b13"
C_CARD = "#101828"
C_LINE = "rgba(148, 163, 184, 0.16)"
C_TEXT = "#e6edf7"
C_MUTED = "#93a4bc"
C_DIM = "#64748b"
C_OBSIDIAN = "#a882ff"
C_PASS = "#38bdf8"
C_WARN = "#fb7185"

# --- svg geometry ------------------------------------------------------------
W = 760
LEGEND_Y = 20
TOP = 40
ROW_H = 58
BAR_H = 14
BAR_GAP = 4
LABEL_X = 176          # right edge of the label column (text-anchor=end)
BAR_X = 188            # bar origin
MAX_W = 360            # bar width when value == max(before, after)
BADGE_X = 752          # delta badge right edge (text-anchor=end)
NAME_LIMIT = 26        # truncate labels at 25 chars + ellipsis

STYLE = (
    ":root{--bg:%(bg)s;--card:%(card)s;--line:%(line)s;--text:%(text)s;"
    "--muted:%(muted)s;--dim:%(dim)s;--obsidian:%(obsidian)s;"
    "--pass:%(pass)s;--warn:%(warn)s}"
    "*{box-sizing:border-box}"
    "body{margin:0;background:var(--bg);color:var(--text);"
    "font-family:Georgia,'Times New Roman',serif;line-height:1.5}"
    ".cmb{max-width:60rem;margin:2rem auto;background:var(--card);"
    "border:1px solid var(--line);border-radius:12px;padding:2rem 1.5rem}"
    ".cmb h1{font-size:1.3rem;letter-spacing:0.02em;color:var(--obsidian);"
    "margin:0 0 0.3rem}"
    ".cmb-sub{color:var(--muted);font-size:0.85rem;margin:0 0 1.2rem}"
    ".cmb figure{margin:0}"
    ".cmb svg{width:100%%;height:auto;display:block}"
    ".cmb-cap{color:var(--dim);font-size:0.72rem;margin-top:0.6rem;"
    "text-transform:uppercase;letter-spacing:0.08em}"
    "@media print{body{background:#fff;color:#111}.cmb{max-width:100%%;"
    "margin:0;border:none;background:#fff;-webkit-print-color-adjust:exact;"
    "print-color-adjust:exact}.cmb h1{color:#4c1d95}}"
) % {
    "bg": C_BG, "card": C_CARD, "line": C_LINE, "text": C_TEXT,
    "muted": C_MUTED, "dim": C_DIM, "obsidian": C_OBSIDIAN,
    "pass": C_PASS, "warn": C_WARN,
}


class Fail(Exception):
    """Fail-closed validation error carrying a pinned kind name."""
    def __init__(self, kind: str) -> None:
        super().__init__(kind)
        self.kind = kind


def esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _num(row: dict, key: str, bad_type: str, bad_fin: str, bad_neg: str) -> float:
    raw = row.get(key)
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        raise Fail(bad_type)
    v = float(raw)
    if not math.isfinite(v):
        raise Fail(bad_fin)
    if v < 0:
        raise Fail(bad_neg)
    return v


def validate(spec: object, title_override: str | None) -> dict:
    """Return the validated document dict."""
    if not isinstance(spec, dict):
        raise Fail("bad-schema")
    if spec.get("schema") != SCHEMA:
        raise Fail("bad-schema")
    title = title_override if title_override is not None else spec.get("title")
    if not isinstance(title, str) or not title.strip():
        raise Fail("bad-title")
    subtitle = spec.get("subtitle")
    if subtitle is not None:
        if not isinstance(subtitle, str):
            raise Fail("bad-subtitle")
        subtitle = subtitle.strip()
    else:
        subtitle = ""
    metrics_raw = spec.get("metrics")
    if not isinstance(metrics_raw, list):
        raise Fail("metrics-not-list")
    if not (MIN_METRICS <= len(metrics_raw) <= MAX_METRICS):
        raise Fail("metric-count")
    metrics: list[dict] = []
    for m in metrics_raw:
        if not isinstance(m, dict):
            raise Fail("bad-metric-entry")
        label = m.get("label")
        if not isinstance(label, str) or not label.strip():
            raise Fail("bad-metric-label")
        before = _num(m, "before", "bad-before-type",
                      "bad-before-finite", "bad-before-negative")
        after = _num(m, "after", "bad-after-type",
                     "bad-after-finite", "bad-after-negative")
        unit = m.get("unit")
        if unit is not None:
            if not isinstance(unit, str):
                raise Fail("bad-unit")
            unit = unit.strip()
        else:
            unit = ""
        lib = m.get("lower_is_better")
        if lib is not None and not isinstance(lib, bool):
            raise Fail("bad-lower-is-better")
        metrics.append({
            "label": label.strip(),
            "before": before,
            "after": after,
            "unit": unit,
            "lower_is_better": bool(lib),
        })
    return {
        "title": title.strip(),
        "subtitle": subtitle,
        "metrics": metrics,
    }


def delta_of(before: float, after: float, lower_is_better: bool) -> tuple[str, float | None]:
    """Return (verdict, pct_or_None). pct is (after-before)/before*100."""
    if after == before:
        return "FLAT", None
    better = (after < before) if lower_is_better else (after > before)
    verdict = "BETTER" if better else "WORSE"
    if before == 0:
        return verdict, None
    return verdict, (after - before) / before * 100.0


def fmt_val(v: float, unit: str) -> str:
    return ("%g" % v) + ((" " + unit) if unit else "")


def _trunc(label: str) -> str:
    if len(label) > NAME_LIMIT:
        return label[: NAME_LIMIT - 1] + "\u2026"
    return label


def _bar_w(v: float, row_max: float) -> float:
    if row_max <= 0:
        return 0.0
    return round(v / row_max * MAX_W, 1)


def _badge_text(verdict: str, pct: float | None) -> str:
    if pct is None:
        return verdict
    return "%s %+.1f%%" % (verdict, pct)


def render(spec: object, title_override: str | None = None) -> tuple[str, dict]:
    """Return (html_text, payload). Raises Fail(kind) on the first violation."""
    doc = validate(spec, title_override)
    metrics = doc["metrics"]

    rows: list[dict] = []
    counts = {"BETTER": 0, "WORSE": 0, "FLAT": 0}
    for m in metrics:
        verdict, pct = delta_of(m["before"], m["after"], m["lower_is_better"])
        counts[verdict] += 1
        row_max = max(m["before"], m["after"])
        rows.append({
            "label": m["label"],
            "before": m["before"],
            "after": m["after"],
            "unit": m["unit"],
            "wb": _bar_w(m["before"], row_max),
            "wa": _bar_w(m["after"], row_max),
            "verdict": verdict,
            "badge": _badge_text(verdict, pct),
        })

    h = TOP + len(rows) * ROW_H + 8
    lines: list[str] = []
    lines.append("<!doctype html>")
    lines.append('<html lang="en">')
    lines.append("<head>")
    lines.append('<meta charset="utf-8">')
    lines.append('<meta name="viewport" content="width=device-width, initial-scale=1">')
    lines.append("<title>%s</title>" % esc(doc["title"]))
    lines.append("<style>%s</style>" % STYLE)
    lines.append("</head>")
    lines.append("<body>")
    lines.append('<main class="cmb">')
    lines.append("<h1>%s</h1>" % esc(doc["title"]))
    if doc["subtitle"]:
        lines.append('<p class="cmb-sub">%s</p>' % esc(doc["subtitle"]))
    lines.append("<figure>")
    lines.append(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" '
        'role="img" aria-labelledby="cmb-t cmb-d">' % (W, h))
    lines.append('<title id="cmb-t">%s</title>' % esc(doc["title"]))
    desc = "; ".join(
        "%s: %s before to %s after (%s)" % (
            r["label"], fmt_val(r["before"], r["unit"]),
            fmt_val(r["after"], r["unit"]), r["verdict"])
        for r in rows)
    lines.append('<desc id="cmb-d">%s</desc>' % esc(desc))
    lines.append('<rect x="0" y="0" width="%d" height="%d" rx="8" fill="%s"/>'
                 % (W, h, C_BG))
    # legend
    lines.append('<rect x="%d" y="%d" width="12" height="12" rx="2" fill="%s"/>'
                 % (BAR_X, LEGEND_Y - 10, C_DIM))
    lines.append('<text x="%d" y="%d" fill="%s" font-size="11" '
                 'font-family="ui-monospace,monospace">before</text>'
                 % (BAR_X + 18, LEGEND_Y, C_MUTED))
    lines.append('<rect x="%d" y="%d" width="12" height="12" rx="2" fill="%s"/>'
                 % (BAR_X + 90, LEGEND_Y - 10, C_OBSIDIAN))
    lines.append('<text x="%d" y="%d" fill="%s" font-size="11" '
                 'font-family="ui-monospace,monospace">after</text>'
                 % (BAR_X + 108, LEGEND_Y, C_TEXT))
    for i, r in enumerate(rows):
        y0 = TOP + i * ROW_H
        yb = y0 + 10               # before bar top
        ya = yb + BAR_H + BAR_GAP  # after bar top
        row_title = "%s - %s before to %s after - %s" % (
            r["label"], fmt_val(r["before"], r["unit"]),
            fmt_val(r["after"], r["unit"]), r["verdict"])
        lines.append("<g>")
        lines.append("<title>%s</title>" % esc(row_title))
        lines.append('<text x="%d" y="%d" text-anchor="end" fill="%s" '
                     'font-size="12" font-family="ui-monospace,monospace">%s</text>'
                     % (LABEL_X, y0 + 30, C_TEXT, esc(_trunc(r["label"]))))
        lines.append('<rect x="%d" y="%d" width="%s" height="%d" rx="3" fill="%s"/>'
                     % (BAR_X, yb, ("%g" % r["wb"]), BAR_H, C_DIM))
        lines.append('<rect x="%d" y="%d" width="%s" height="%d" rx="3" fill="%s"/>'
                     % (BAR_X, ya, ("%g" % r["wa"]), BAR_H, C_OBSIDIAN))
        lines.append('<text x="%d" y="%d" fill="%s" font-size="11" '
                     'font-family="ui-monospace,monospace">%s</text>'
                     % (BAR_X + r["wb"] + 6, yb + BAR_H - 3, C_MUTED,
                        esc(fmt_val(r["before"], r["unit"]))))
        lines.append('<text x="%d" y="%d" fill="%s" font-size="11" '
                     'font-family="ui-monospace,monospace">%s</text>'
                     % (BAR_X + r["wa"] + 6, ya + BAR_H - 3, C_TEXT,
                        esc(fmt_val(r["after"], r["unit"]))))
        badge_fill = (C_PASS if r["verdict"] == "BETTER"
                      else C_WARN if r["verdict"] == "WORSE" else C_MUTED)
        lines.append('<text x="%d" y="%d" text-anchor="end" fill="%s" '
                     'font-size="11" font-weight="700" '
                     'font-family="ui-monospace,monospace">%s</text>'
                     % (BADGE_X, y0 + 30, badge_fill, esc(r["badge"])))
        lines.append("</g>")
    lines.append("</svg>")
    lines.append('<figcaption class="cmb-cap">before (dim) vs after '
                 '(obsidian) &mdash; delta %% vs before; rows normalized '
                 'per-row (width proportional to value / max(before, '
                 'after))</figcaption>')
    lines.append("</figure>")
    lines.append("</main>")
    lines.append("</body>")
    lines.append("</html>")
    out = "\n".join(lines) + "\n"

    payload = {
        "schema": SCHEMA,
        "title": doc["title"],
        "metrics": len(rows),
        "better": counts["BETTER"],
        "worse": counts["WORSE"],
        "flat": counts["FLAT"],
        "bytes": len(out.encode("utf-8")),
    }
    return out, payload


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
        print("usage: case_study_metric_bars_svg.py <spec.json> [--json] "
              "[--title T]", file=sys.stderr)
        return 2
    try:
        with open(pos[0], encoding="utf-8") as fh:
            spec = json.load(fh)
    except (OSError, json.JSONDecodeError):
        print("case_study_metric_bars_svg: bad-spec-json", file=sys.stderr)
        return 2
    try:
        out, payload = render(spec, title_override)
    except Fail as f:
        print("case_study_metric_bars_svg: %s" % f.kind, file=sys.stderr)
        return 2
    if as_json:
        print(json.dumps(payload, indent=2))
    else:
        sys.stdout.write(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
