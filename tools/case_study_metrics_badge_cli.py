#!/usr/bin/env python3
"""Case-study metric badges: JSON metrics -> crisp two-tone SVG badge strip.

Input: {"metrics": [{"label": "accuracy", "value": "94%", "color": "#007ec6"}]}
or a bare list of metric objects. Value may be a number (rendered plain) or
a string. Each badge has a dark label segment and a colored value segment
(shields.io style), with <title>/aria-label for accessibility. --json emits
the normalized metrics. Exit 0 ok, 2 bad input. Stdlib only.
"""
import argparse, json, sys
from html import escape
from pathlib import Path

SCHEMA = "l3-portfolio/case-study-badges/v1"
DEFAULT_COLOR = "#007ec6"
LABEL_BG = "#555555"
CHAR_W = 6.6  # px per char at 11px monospace-ish font, conservative
PAD = 10


class InputError(ValueError):
    pass


def _fmt(value):
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        raise InputError(f"value must be a number or string, got {value!r}")
    s = str(value)
    if not s.strip():
        raise InputError("value must be non-empty")
    return s


def load_metrics(data):
    rows = data["metrics"] if isinstance(data, dict) and isinstance(data.get("metrics"), list) else data
    if not isinstance(rows, list) or not rows:
        raise InputError("input must be a non-empty list of metrics or {metrics: [...]}")
    out = []
    for n, r in enumerate(rows, 1):
        if not isinstance(r, dict):
            raise InputError(f"metric {n}: object required")
        label = r.get("label")
        if not isinstance(label, str) or not label.strip():
            raise InputError(f"metric {n}: non-empty label required")
        color = r.get("color", DEFAULT_COLOR)
        if not isinstance(color, str) or not color.startswith("#"):
            raise InputError(f"{label}: color must be a hex string like #007ec6")
        out.append({"label": label.strip(), "value": _fmt(r.get("value")), "color": color})
    return out


def _w(text):
    return int(len(text) * CHAR_W) + PAD


def render_svg(metrics, title=None):
    badges, x = [], 0
    for m in metrics:
        lw, vw = _w(m["label"]), _w(m["value"])
        badges.append(
            f'<g transform="translate({x},0)">'
            f'<rect width="{lw}" height="20" fill="{LABEL_BG}"/>'
            f'<rect x="{lw}" width="{vw}" height="20" fill="{m["color"]}"/>'
            f'<text x="{lw // 2}" y="14" text-anchor="middle" font-family="Verdana, monospace" '
            f'font-size="11" fill="#fff">{escape(m["label"])}</text>'
            f'<text x="{lw + vw // 2}" y="14" text-anchor="middle" font-family="Verdana, monospace" '
            f'font-size="11" fill="#fff">{escape(m["value"])}</text></g>')
        x += lw + vw + 8
    width = max(x - 8, 1)
    aria = "; ".join(f"{m['label']}: {m['value']}" for m in metrics)
    return "\n".join([
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="20" '
        f'viewBox="0 0 {width} 20" role="img" aria-label="{escape(aria)}">',
        f'<title>{escape(title or aria)}</title>',
        '<rect width="100%" height="100" fill="none"/>',
        *badges, "</svg>"])


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="JSON metrics file, or - for stdin")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--out", help="write SVG to this path instead of stdout")
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        text = sys.stdin.read() if args.input == "-" else Path(args.input).read_text()
        metrics = load_metrics(json.loads(text))
    except (InputError, OSError, json.JSONDecodeError) as e:
        print(f"case_study_metrics_badge: {e}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps({"schema": SCHEMA, "n": len(metrics), "metrics": metrics}, indent=2))
    else:
        svg = render_svg(metrics)
        if args.out:
            Path(args.out).write_text(svg)
        else:
            print(svg)
    return 0


if __name__ == "__main__":
    sys.exit(main())
