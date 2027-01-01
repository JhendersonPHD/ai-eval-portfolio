#!/usr/bin/env python3
"""Capability slice bars: eval scores per difficulty slice -> horizontal SVG.

Input: {"slices": [{"slice": "easy", "score": 0.92, "n": 100}, ...]} or a bare
list. Scores must be in [0, 1]. Bars are sorted descending by score, drawn
against a 0-1 axis with tick marks, labelled with score (and n when given),
with <title>/aria-label for accessibility. --json emits the normalized,
sorted slices. Exit 0 ok, 2 bad input. Stdlib only.
"""
import argparse, json, sys
from html import escape
from pathlib import Path

SCHEMA = "l3-portfolio/capability-slices/v1"
LABEL_W, BAR_X, BAR_W, ROW_H = 220, 230, 520, 34


class InputError(ValueError):
    pass


def load_slices(data):
    rows = data["slices"] if isinstance(data, dict) and isinstance(data.get("slices"), list) else data
    if not isinstance(rows, list) or not rows:
        raise InputError("input must be a non-empty list of slices or {slices: [...]}")
    out = []
    for n, r in enumerate(rows, 1):
        if not isinstance(r, dict):
            raise InputError(f"slice {n}: object required")
        name = r.get("slice") or r.get("name")
        if not isinstance(name, str) or not name.strip():
            raise InputError(f"slice {n}: non-empty slice required")
        score = r.get("score")
        if isinstance(score, bool) or not isinstance(score, (int, float)) or not 0 <= score <= 1:
            raise InputError(f"{name}: score must be a number in [0, 1], got {score!r}")
        entry = {"slice": name.strip(), "score": float(score)}
        if "n" in r:
            if isinstance(r["n"], bool) or not isinstance(r["n"], int) or r["n"] < 0:
                raise InputError(f"{name}: n must be a non-negative integer")
            entry["n"] = r["n"]
        out.append(entry)
    return sorted(out, key=lambda s: -s["score"])


def render_svg(slices, title="Eval scores by capability slice"):
    height = 60 + ROW_H * len(slices) + 40
    width = BAR_X + BAR_W + 110
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
             f'viewBox="0 0 {width} {height}" role="img" '
             f'aria-label="{escape(title)}: ' + "; ".join(f"{s["slice"]} {s["score"]:.3f}" for s in slices) + '">',
             f'<title id="slice-title">{escape(title)}</title>',
             '<rect width="100%" height="100%" fill="#0d1117"/>']
    for tick in (0.0, 0.25, 0.5, 0.75, 1.0):
        x = BAR_X + int(tick * BAR_W)
        parts.append(f'<line x1="{x}" y1="40" x2="{x}" y2="{40 + ROW_H * len(slices)}" '
                     f'stroke="#30363d" stroke-width="1"/>')
        parts.append(f'<text x="{x}" y="{40 + ROW_H * len(slices) + 16}" text-anchor="middle" '
                     f'font-family="monospace" font-size="11" fill="#8b949e">{tick:g}</text>')
    for i, s in enumerate(slices):
        y = 40 + i * ROW_H
        label = s["slice"] + (f" (n={s['n']})" if "n" in s else "")
        parts.append(f'<text x="{LABEL_W - 10}" y="{y + 18}" text-anchor="end" '
                     f'font-family="monospace" font-size="12" fill="#c9d1d9">{escape(label)}</text>')
        parts.append(f'<rect x="{BAR_X}" y="{y + 4}" width="{int(s["score"] * BAR_W)}" height="18" '
                     f'fill="#58a6ff"/>')
        parts.append(f'<text x="{BAR_X + int(s["score"] * BAR_W) + 8}" y="{y + 18}" '
                     f'font-family="monospace" font-size="12" fill="#ffffff">{s["score"]:.3f}</text>')
    parts.append(f'<text x="{BAR_X + BAR_W // 2}" y="{height - 8}" text-anchor="middle" '
                 f'font-family="monospace" font-size="12" fill="#8b949e">Score (0-1)</text>')
    parts.append("</svg>")
    return "\n".join(parts)


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="JSON slices file, or - for stdin")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--out", help="write SVG to this path instead of stdout")
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        text = sys.stdin.read() if args.input == "-" else Path(args.input).read_text()
        slices = load_slices(json.loads(text))
    except (InputError, OSError, json.JSONDecodeError) as e:
        print(f"slice_radar: {e}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps({"schema": SCHEMA, "n": len(slices), "slices": slices}, indent=2))
    else:
        svg = render_svg(slices)
        if args.out:
            Path(args.out).write_text(svg)
        else:
            print(svg)
    return 0


if __name__ == "__main__":
    sys.exit(main())
