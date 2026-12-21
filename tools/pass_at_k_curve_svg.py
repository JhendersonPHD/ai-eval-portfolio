#!/usr/bin/env python3
"""pass-at-k decay-curve chart CLI — synthetic eval JSON -> dark-theme SVG.

Wave 310 (et6_l7_repo_hygiene_and_tests). Pure stdlib. Accessible dark-theme
line chart: pass@1 / pass@3 / pass@5 curves per series, zero external assets,
role="img" + <title>/<desc> + aria-labelledby + per-marker <title> tooltips.

Search citation (search_hub --mode web, 2026-12-21, wall 5.19s):
- https://www.joshuahumphrey.co.uk/sparkline-chart/ (tiny-chart legibility
  rules: high-contrast strokes, no clutter, label the endpoints)

Contract (SCHEMA = "l3-portfolio/pass-at-k-curve-svg/v1"):

  compute(payload) -> dict
    payload: {"title"?: str,
              "series": [{"name": str,
                          "points": [{"k": int>=1, "score": float in [0,1]}]}]}
    result: {"series": [{"name", "color", "points" (sorted by k)}],
             "n_series", "n_points", "k_values" (sorted unique),
             "violations": [{"series", "kind", "detail"}]
             sorted by (kind, str(series), str(detail))}

  Violation kinds: series_not_object, name_invalid, points_missing_or_list,
    point_not_object, k_not_positive_int (bools rejected),
    non_numeric_score, out_of_range, duplicate_k (first kept),
    non_monotonic (flagged; curve still rendered).
  Violations NEVER block scoring; skipped entries drop out of the result.

  render_svg(result, title=None) -> str
    title law: --title beats payload title beats "Pass@k decay curves".
    Dark theme: bg #101418, grid #2a3038, axis text #94a3b8,
    labels #e5e7eb. Series palette (cycles by index):
    #4ade80, #60a5fa, #fbbf24, #f472b6.
    Geometry: 640x400, margins L56 R16 T64 B56; plot_w=568, plot_h=280.
    x(k) = evenly spaced over sorted unique k (single k -> centered);
    y(score) = 64 + (1-score)*280. Gridlines at 0/25/50/75/100%.
    Marker titles: "<name> — k=<k> score=<score:g>".
    Zero-external-asset law: no <script>/<image>/<link>/url(/xlink; only
    xmlns is a URL. Bytes deterministic (f"{v:.2f}" coordinates).

  main(argv) -> int: 0 ok, 1 bad shape/unreadable, 2 zero scorable points.
    Flags: --json PATH (payload; default DEFAULT_SERIES), --title STR,
    --out PATH (svg to file; stdout empty), --report (stderr JSON
    {schema, n_series, n_points, k_values, violations, svg_sha256}).
"""
import argparse
import hashlib
import json
import sys

SCHEMA = "l3-portfolio/pass-at-k-curve-svg/v1"
DEFAULT_TITLE = "Pass@k decay curves"

SERIES_PALETTE = ("#4ade80", "#60a5fa", "#fbbf24", "#f472b6")

W, H = 640, 400
ML, MR, MT, MB = 56, 16, 64, 56
PLOT_W = W - ML - MR   # 568
PLOT_H = H - MT - MB   # 280

BG = "#101418"
GRID = "#2a3038"
MUTED = "#94a3b8"
LABEL = "#e5e7eb"

DEFAULT_SERIES = [
    {"name": "baseline",
     "points": [{"k": 1, "score": 0.42}, {"k": 3, "score": 0.61},
                {"k": 5, "score": 0.68}]},
    {"name": "prompt-tuned",
     "points": [{"k": 1, "score": 0.55}, {"k": 3, "score": 0.74},
                {"k": 5, "score": 0.83}]},
    {"name": "fine-tuned",
     "points": [{"k": 1, "score": 0.63}, {"k": 3, "score": 0.86},
                {"k": 5, "score": 0.94}]},
]


def _is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _x_of(i, n_k):
    if n_k <= 1:
        return ML + PLOT_W / 2.0
    return ML + i * (PLOT_W / (n_k - 1))


def _y_of(score):
    return MT + (1.0 - score) * PLOT_H


def compute(payload):
    """Score the payload. Violations collected, never blocking."""
    series_out = []
    violations = []
    raw_series = payload.get("series")
    if not isinstance(raw_series, list):
        raw_series = []
    for idx, entry in enumerate(raw_series):
        if not isinstance(entry, dict):
            violations.append({"series": str(idx),
                               "kind": "series_not_object",
                               "detail": str(entry)})
            continue
        name = entry.get("name")
        if not isinstance(name, str):
            violations.append({"series": str(idx), "kind": "name_invalid",
                               "detail": str(name)})
            continue
        raw_points = entry.get("points")
        if not isinstance(raw_points, list):
            violations.append({"series": name,
                               "kind": "points_missing_or_list",
                               "detail": str(raw_points)})
            continue
        kept = []
        seen_k = set()
        for p in raw_points:
            if not isinstance(p, dict):
                violations.append({"series": name, "kind": "point_not_object",
                                   "detail": str(p)})
                continue
            k = p.get("k")
            if not (isinstance(k, int) and not isinstance(k, bool)) or k < 1:
                violations.append({"series": name,
                                   "kind": "k_not_positive_int",
                                   "detail": f"k={k!r}"})
                continue
            score = p.get("score")
            if not _is_num(score):
                violations.append({"series": name,
                                   "kind": "non_numeric_score",
                                   "detail": f"score {score!r}"})
                continue
            score = float(score)
            if score < 0.0 or score > 1.0:
                violations.append({"series": name, "kind": "out_of_range",
                                   "detail": f"score {score:g} outside [0,1]"})
                continue
            if k in seen_k:
                violations.append({"series": name, "kind": "duplicate_k",
                                   "detail": f"duplicate k={k} (first kept)"})
                continue
            seen_k.add(k)
            kept.append({"k": k, "score": score})
        kept.sort(key=lambda p: p["k"])
        prev = None
        for p in kept:
            if prev is not None and p["score"] < prev["score"]:
                violations.append({
                    "series": name, "kind": "non_monotonic",
                    "detail": (f"k={p['k']} drops from {prev['score']:g} "
                               f"to {p['score']:g}")})
            prev = p
        series_out.append({"name": name,
                           "color": SERIES_PALETTE[len(series_out)
                                                   % len(SERIES_PALETTE)],
                           "points": kept})
    violations.sort(key=lambda v: (v["kind"], str(v["series"]),
                                   str(v["detail"])))
    k_values = sorted({p["k"] for s in series_out for p in s["points"]})
    n_points = sum(len(s["points"]) for s in series_out)
    return {"series": series_out, "n_series": len(series_out),
            "n_points": n_points, "k_values": k_values,
            "violations": violations}


def render_svg(result, title=None):
    """Deterministic dark-theme SVG string."""
    title = title or DEFAULT_TITLE
    n_series = result["n_series"]
    n_points = result["n_points"]
    k_values = result["k_values"]
    lines = []
    lines.append(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
        f'viewBox="0 0 {W} {H}" role="img" '
        f'aria-labelledby="pak-title pak-desc">')
    lines.append(f'<title id="pak-title">{title}</title>')
    ks = ", ".join(str(k) for k in k_values) if k_values else "-"
    lines.append(f'<desc id="pak-desc">{n_series} series, {n_points} points, '
                 f'k = {ks}</desc>')
    lines.append(f'<rect x="0" y="0" width="{W}" height="{H}" fill="{BG}"/>')
    lines.append(f'<text x="{ML}" y="18" fill="{LABEL}" font-size="16">'
                 f'{title}</text>')
    # legend (top margin row, y=30..38)
    for i, s in enumerate(result["series"]):
        lx = ML + i * 160
        lines.append(f'<rect x="{lx}" y="30" width="10" height="10" '
                     f'fill="{s["color"]}"/>')
        lines.append(f'<text x="{lx + 14}" y="38" fill="{LABEL}" '
                     f'font-size="12">{s["name"]}</text>')
    # gridlines + y labels at 0/25/50/75/100%
    for frac in (0.0, 0.25, 0.5, 0.75, 1.0):
        y = MT + int((1.0 - frac) * PLOT_H)
        lines.append(f'<line x1="{ML}" y1="{y}" x2="{W - MR}" y2="{y}" '
                     f'stroke="{GRID}" stroke-width="1"/>')
        lines.append(f'<text x="{ML - 8}" y="{y + 4}" fill="{MUTED}" '
                     f'font-size="11" text-anchor="end">'
                     f'{int(frac * 100)}%</text>')
    # x tick labels
    for i, k in enumerate(k_values):
        x = _x_of(i, len(k_values))
        lines.append(f'<text x="{x:g}" y="{H - MB + 18}" fill="{MUTED}" '
                     f'font-size="11" text-anchor="middle">k={k}</text>')
    if n_points == 0:
        lines.append(f'<text x="{ML + PLOT_W / 2.0:g}" y="{MT + PLOT_H / 2.0:g}"'
                     f' fill="{MUTED}" font-size="13" text-anchor="middle">'
                     f'No scorable points</text>')
        lines.append('</svg>')
        return "\n".join(lines) + "\n"
    n_k = len(k_values)
    for s in result["series"]:
        pts = " ".join(f'{_x_of(k_values.index(p["k"]), n_k):.2f},'
                       f'{_y_of(p["score"]):.2f}' for p in s["points"])
        lines.append(f'<polyline fill="none" stroke="{s["color"]}" '
                     f'stroke-width="2" points="{pts}">'
                     f'<title>{s["name"]} curve</title></polyline>')
        for p in s["points"]:
            x = _x_of(k_values.index(p["k"]), n_k)
            y = _y_of(p["score"])
            lines.append(
                f'<circle cx="{x:.2f}" cy="{y:.2f}" r="4" '
                f'fill="{s["color"]}">'
                f'<title>{s["name"]} — k={p["k"]} '
                f'score={p["score"]:g}</title></circle>')
    lines.append('</svg>')
    return "\n".join(lines) + "\n"

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--json", metavar="PATH",
                    help="eval JSON payload (default: synthetic DEFAULT_SERIES)")
    ap.add_argument("--title", metavar="STR", help="chart title override")
    ap.add_argument("--out", metavar="PATH", help="write SVG to file")
    ap.add_argument("--report", action="store_true",
                    help="stderr JSON {schema, n_series, n_points, k_values, "
                         "violations, svg_sha256}")
    args = ap.parse_args(argv)

    if args.json:
        try:
            with open(args.json, encoding="utf-8") as fh:
                payload = json.load(fh)
        except (OSError, ValueError):
            print("bad input: unreadable or invalid JSON", file=sys.stderr)
            return 1
    else:
        payload = {"series": DEFAULT_SERIES}
    if not isinstance(payload, dict):
        print("bad input: top level is not an object", file=sys.stderr)
        return 1
    raw_series = payload.get("series")
    if not isinstance(raw_series, list):
        print("bad input: 'series' missing or not a list", file=sys.stderr)
        return 1

    result = compute(payload)
    if result["n_points"] == 0:
        print("bad input: zero scorable points", file=sys.stderr)
    payload_title = (payload.get("title")
                     if isinstance(payload.get("title"), str) else None)
    svg = render_svg(result, args.title or payload_title)

    if args.report:
        report = {"schema": SCHEMA,
                  "n_series": result["n_series"],
                  "n_points": result["n_points"],
                  "k_values": result["k_values"],
                  "violations": len(result["violations"]),
                  "svg_sha256": hashlib.sha256(svg.encode("utf-8")).hexdigest()}
        print(json.dumps(report, sort_keys=True), file=sys.stderr)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(svg)
    else:
        sys.stdout.write(svg)
    return 2 if result["n_points"] == 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
