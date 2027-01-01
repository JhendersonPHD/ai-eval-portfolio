#!/usr/bin/env python3
"""Eval delta sparkline: baseline-vs-candidate score JSON -> accessible inline SVG bars.

Pure Python, stdlib only. Input is a JSON object with ``metrics`` (or a
bare list): each metric needs ``name`` plus numeric ``before`` and
``after`` (``baseline``/``candidate`` aliases accepted), optional
``higher_is_better`` (default true) and ``unit``. Renders diverging
delta bars from a zero centerline, colored by improvement (green) or
regression (red) respecting higher_is_better, with role="img", <title>,
<desc> and per-bar text labels. --out writes the SVG; without --out the
SVG goes to stdout. Exit 0 rendered, 2 bad input.
"""
import argparse
import html
import json
import sys
from pathlib import Path

BAR_HEIGHT = 18
ROW_GAP = 12
HEADER_HEIGHT = 44
LABEL_WIDTH = 220
VALUE_WIDTH = 150
MIN_WIDTH = 320


def _number(entry, keys):
    for key in keys:
        value = entry.get(key)
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            return float(value)
    return None


def extract_metrics(data):
    if isinstance(data, list):
        rows = data
    elif isinstance(data, dict) and isinstance(data.get("metrics"), list):
        rows = data["metrics"]
    else:
        return None, "expected a JSON list or an object with metrics"
    if not rows:
        return None, "no metrics"
    metrics = []
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            return None, f"metric[{index}] is not an object"
        name = row.get("name") or row.get("metric") or row.get("id")
        before = _number(row, ("before", "baseline", "base", "from"))
        after = _number(row, ("after", "candidate", "to"))
        if not isinstance(name, str) or not name.strip():
            return None, f"metric[{index}] missing name"
        if before is None or after is None:
            return None, f"metric[{index}] needs numeric before/after"
        metrics.append({
            "name": name.strip(),
            "before": before,
            "after": after,
            "delta": after - before,
            "higher_is_better": bool(row.get("higher_is_better", True)),
            "unit": str(row.get("unit") or ""),
        })
    return metrics, None


def _format_number(value, unit):
    text = f"{value:.4g}"
    return f"{text} {unit}".strip()


def render_svg(metrics, title="Eval delta", width=640):
    width = max(width, MIN_WIDTH)
    chart_width = width - LABEL_WIDTH - VALUE_WIDTH
    max_abs = max((abs(m["delta"]) for m in metrics), default=0.0) or 1.0
    height = HEADER_HEIGHT + len(metrics) * (BAR_HEIGHT + ROW_GAP) + 8
    center = LABEL_WIDTH + chart_width / 2.0
    def x_for(delta):
        return center + (delta / max_abs) * (chart_width / 2.0 - 4)
    summary = "; ".join(
        f"{m['name']} {_format_number(m['delta'], m['unit'])}"
        for m in metrics)
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" '
        f'aria-label="{html.escape(title)}: {html.escape(summary)}">',
        f"  <title>{html.escape(title)}</title>",
        f"  <desc>{html.escape(summary)}</desc>",
        f'  <text x="{LABEL_WIDTH}" y="24" font-family="sans-serif" font-size="14" '
        f'fill="#111">{html.escape(title)}</text>',
        f'  <line x1="{center:.1f}" y1="36" x2="{center:.1f}" y2="{height - 8}" '
        'stroke="#999" stroke-width="1"/>',
    ]
    for index, metric in enumerate(metrics):
        y = HEADER_HEIGHT + index * (BAR_HEIGHT + ROW_GAP)
        improved = (metric["delta"] > 0) == metric["higher_is_better"] and metric["delta"] != 0
        color = "#1a7f37" if improved else ("#cf222e" if metric["delta"] != 0 else "#8c959e")
        x0, x1 = sorted((center, x_for(metric["delta"])))
        bar_width = max(x1 - x0, 1.0)
        lines.append(
            f'  <text x="8" y="{y + BAR_HEIGHT - 4}" font-family="sans-serif" font-size="12" '
            f'fill="#111">{html.escape(metric["name"])}</text>')
        lines.append(
            f'  <rect x="{x0:.1f}" y="{y}" width="{bar_width:.1f}" height="{BAR_HEIGHT}" '
            f'fill="{color}"><title>{html.escape(metric["name"])}: '
            f'{_format_number(metric["before"], metric["unit"])} -> '
            f'{_format_number(metric["after"], metric["unit"])} '
            f'(delta {_format_number(metric["delta"], metric["unit"])})</title></rect>')
        sign = "+" if metric["delta"] > 0 else ""
        lines.append(
            f'  <text x="{LABEL_WIDTH + chart_width + 8}" y="{y + BAR_HEIGHT - 4}" '
            f'font-family="sans-serif" font-size="12" fill="#111">'
            f'{sign}{_format_number(metric["delta"], metric["unit"])}</text>')
    lines.append("</svg>")
    return "\n".join(lines) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="baseline-vs-candidate score JSON file")
    ap.add_argument("--out", help="write the SVG here (default: stdout)")
    ap.add_argument("--title", default="Eval delta")
    ap.add_argument("--width", type=int, default=640)
    args = ap.parse_args(argv)
    try:
        data = json.loads(Path(args.input).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    metrics, error = extract_metrics(data)
    if error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    title = args.title or (data.get("title") if isinstance(data, dict) else None) or "Eval delta"
    svg = render_svg(metrics, title=title, width=args.width)
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(svg, encoding="utf-8")
    else:
        sys.stdout.write(svg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
