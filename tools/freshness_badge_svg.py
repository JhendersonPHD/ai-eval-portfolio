#!/usr/bin/env python3
"""Eval benchmark freshness badge (stdlib only).

Renders ONE accessible inline-SVG badge stating how fresh a dataset/run
is: a label, a status word (fresh / stale / old / future), and the
run date. Age is computed against ``--now`` (default: current UTC
date) so output is deterministic in tests. Buckets: age <=
``--fresh-days`` (default 30) -> fresh; <= ``--stale-days`` (default
90) -> stale; older -> old; future timestamps -> future.

Accessibility law (house style, cf. metrics_badge_svg.py): root
``<svg role="img" aria-label>`` with ``<title>`` and ``<desc>`` as the
first two children; all text XML-escaped; status is painted as text,
never colour-alone. Obsidian palette; integer coordinates;
crispEdges; viewBox == width/height attributes.

Usage:
    python3 tools/freshness_badge_svg.py --timestamp 2026-12-01T00:00:00Z
        [--label "CS 27 benchmark"] [--now 2026-12-31]
        [--fresh-days 30] [--stale-days 90] [--out badge.svg] [--json]
Exit 0 rendered, 2 bad input. SVG goes to --out or stdout (--json
suppresses the SVG dump).
"""
import argparse
import html
import json
import sys
from datetime import date, datetime, timezone
from pathlib import Path

PANEL = "#0e131c"
BORDER = "#263042"
LABEL_FG = "#b9c5d8"
VALUE_FG = {"fresh": "#3ee0a8", "stale": "#f7b955", "old": "#eef2f8", "future": "#3ad6f2"}
HEIGHT = 44
FONT_SIZE = 13
PAD = 12


def parse_timestamp(value):
    """Parse an ISO-8601 timestamp or date into a UTC date."""
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        try:
            return date.fromisoformat(value)
        except ValueError as exc:
            raise ValueError(f"bad ISO-8601 timestamp: {value!r}") from exc
    if dt.tzinfo is not None:
        dt = dt.astimezone(timezone.utc)
    return dt.date()


def classify(age_days, fresh_days=30, stale_days=90):
    """Map age in days to a freshness status."""
    if age_days < 0:
        return "future"
    if age_days <= fresh_days:
        return "fresh"
    if age_days <= stale_days:
        return "stale"
    return "old"


def _text_width(text):
    """Deterministic width heuristic: 0.60 * font-size per character."""
    return int(len(text) * FONT_SIZE * 0.60) + 2 * PAD


def render_badge(label, run_date, status, age_days):
    """Return (svg_text, width) for one freshness badge."""
    date_text = run_date.isoformat()
    if age_days < 0:
        age_text = f"{-age_days} day(s) in the future"
    elif age_days == 0:
        age_text = "today"
    elif age_days == 1:
        age_text = "1 day ago"
    else:
        age_text = f"{age_days} days ago"
    title = (f"Benchmark freshness: {label} — {status}, last run {date_text} ({age_text})")
    desc = f"Freshness badge for {label}: status {status}, last run on {date_text}."
    label_text = f"{label}: {status} · {date_text}"
    width = max(64, _text_width(label_text))
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{HEIGHT}" '
        f'viewBox="0 0 {width} {HEIGHT}" role="img" aria-label="{html.escape(title)}">\n'
        f"  <title>{html.escape(title)}</title>\n"
        f"  <desc>{html.escape(desc)}</desc>\n"
        f'  <rect x="0" y="0" width="{width}" height="{HEIGHT}" rx="4" fill="{PANEL}" '
        f'stroke="{BORDER}" shape-rendering="crispEdges"/>\n'
        f'  <text x="{PAD}" y="28" font-family="monospace" font-size="{FONT_SIZE}" '
        f'fill="{LABEL_FG}">{html.escape(label)}: </text>\n'
        f'  <text x="{PAD + _text_width(label + ": ")}" y="28" font-family="monospace" '
        f'font-size="{FONT_SIZE}" fill="{VALUE_FG[status]}">{html.escape(status)} · {date_text}</text>\n'
        f"</svg>\n"
    )
    return svg, width


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--timestamp", required=True, help="ISO-8601 dataset/run timestamp")
    ap.add_argument("--label", default="benchmark", help="badge label (default: benchmark)")
    ap.add_argument("--now", default=None, help="reference date YYYY-MM-DD (default: today UTC)")
    ap.add_argument("--fresh-days", type=int, default=30)
    ap.add_argument("--stale-days", type=int, default=90)
    ap.add_argument("--out", default=None, help="write SVG here instead of stdout")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    if not args.label.strip():
        print("freshness_badge_svg: --label must be non-empty", file=sys.stderr)
        return 2
    if not 0 <= args.fresh_days < args.stale_days:
        print("freshness_badge_svg: need 0 <= --fresh-days < --stale-days", file=sys.stderr)
        return 2
    try:
        run_date = parse_timestamp(args.timestamp)
        now = parse_timestamp(args.now) if args.now else datetime.now(timezone.utc).date()
    except ValueError as exc:
        print(f"freshness_badge_svg: {exc}", file=sys.stderr)
        return 2
    age_days = (now - run_date).days
    status = classify(age_days, args.fresh_days, args.stale_days)
    svg, width = render_badge(args.label, run_date, status, age_days)
    if args.out:
        Path(args.out).write_text(svg, encoding="utf-8")
    if args.json:
        print(json.dumps({"label": args.label, "timestamp": args.timestamp,
                          "run_date": run_date.isoformat(), "status": status,
                          "age_days": age_days, "width": width, "height": HEIGHT}, indent=2))
    elif not args.out:
        sys.stdout.write(svg)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
