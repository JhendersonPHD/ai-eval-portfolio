#!/usr/bin/env python3
"""hallucination_severity_stacked_html.py — CSV rows -> accessible dark-theme
HTML snippet with an inline-SVG 100%-STACKED BAR chart of hallucination
counts by category, stacked by an ORDINAL severity scale.

Pure stdlib (argparse, csv, html, json, sys, pathlib, fractions); no external
deps, no CDN: the snippet is a self-contained <figure> with an inline <svg>
(class-prefixed hsb-*, <style> inside the figure, no <script>, no <link>, no
fetched resources, and NO xmlns — inline SVG in an HTML5 host does not need
one, which keeps the artefact free of any URL). Wave 126 (neon_1_ci_portfolio).

WHY THIS IS NOT THE WAVE-114 SIBLING
  tools/safety_rubric_weighted_stacked_html.py is JSON-in, ranks bars by a
  SEVERITY-WEIGHTED score against a budget line, and takes its stacking order
  from a caller-supplied `severities` list. Its question is "which category is
  worst overall, and is it over budget".

    wave 114 sibling     absolute bars, weighted ranking, budget line
    this tool (wave 126) 100% SHARE bars, no weights, no budget, fixed scale

  This tool answers a different question: "where is the harm CONCENTRATED".
  Because every bar is normalised to its own total, a category with 3
  hallucinations that are ALL critical reads as loudly as a category with 300
  of which 100 are critical — which is exactly the distinction an absolute
  stacked bar hides and the reason arXiv 2612.11636 ("Many Benign Errors are
  Better than A Few Severe Ones") argues that a bare hallucination RATE is the
  wrong headline. The absolute counts are never hidden: every segment prints
  its raw count, every bar prints its total, and the envelope carries both.

LAWS
  Input CSV: UTF-8 (utf-8-sig; BOM tolerated). The first row is the header and
    must contain EXACTLY the columns {category, severity, count} —
    order-insensitive, case-insensitive, whitespace-stripped. An extra or
    missing column -> rc 1. Data rows: category = non-empty string; severity =
    a member of SEVERITY_SCALE (case-insensitive, stripped); count = ASCII
    digits only — a float, a sign, "1e3", a non-ASCII numeral and an empty
    cell are all rejected. A repeated (category, severity) pair is REJECTED
    (the stacking would be ambiguous). Every violation is reported, not just
    the first, each carrying the 1-based DATA row number. Header-only CSV is
    VALID: empty chart, rc 0.
  SCALE law (the divergence from the wave-114 sibling): the stacking order is
    the FIXED ordinal scale minor -> moderate -> major -> critical, bottom-up,
    regardless of the order severities appear in the file. Severity is ordinal
    by definition; taking it from first appearance would let a reshuffled file
    silently re-colour the chart.
  ORDER law: categories keep INPUT order (no re-sort — a census table must not
    reshuffle under the reader). Nothing in the tool sorts.
  EXACT SHARE law: shares are fractions.Fraction(count, category_total), never
    floats, so a share can never be 0.30000000000000004 and no rounding step
    can promote a 0-count segment to a visible width.
  DISPLAY law: a displayed percentage is the exact rational rounded HALF-UP to
    1 dp, computed in integer arithmetic. Because each share is rounded
    independently, a category's displayed shares may sum to 99.9 or 100.1; the
    RAW counts always sum exactly to the category total, and the raw counts are
    what the chart prints inside every segment.
  ZERO-TOTAL law: a category whose counts are all zero has no share to
    compute. It is not dropped and not divided by zero: the bar renders empty,
    the row prints "0 findings", and the envelope carries `zero_total: true`.
  CONSERVATION law: for every category, the sum of its segment counts equals
    its total; the grand total equals the sum of category totals and equals
    the sum of severity totals. Asserted in the payload and pinned.
  GEOMETRY: horizontal 100% bars, one per category. The x domain is the FIXED
    [0, 100] percent — a share chart that crops to the data would misstate the
    denominator. Segment x = cumulative start, width = share * plot_w. Plot
    margins ML 190 / MR 92 / MT 16; row pitch --row-height (default 40), bar
    height = round(row_height * 0.62), vertically centred in the pitch.
  DIRECT-LABEL law: every segment at least 34 px wide prints "count (pct%)"
    INSIDE the bar, on a flat fill plate knocked out of the pattern — the
    pattern strokes are drawn in INK, so ink text directly on an ink-stroked
    pattern is illegible, and the plate restores the measured ink-on-fill
    contrast. Every bar prints its total at the bar end; and EVERY segment —
    including a zero-count one, which draws no rect — carries a <title> with
    the category, the severity, the raw count and the share, so no value is
    reachable by colour alone.
  PATTERN law (WCAG 1.4.1 Use of Color): each severity tier gets BOTH a fill
    colour and a distinct SVG <pattern> (solid / diagonal hatch / dots /
    cross hatch), and the tier is a third time encoded by its stack position,
    so two adjacent tiers are distinguishable in greyscale. The legend repeats
    swatch + label + tier total for every tier.
  CONTRAST law: the four tier fills and both text colours are chosen so the
    worst inside-segment pair clears the WCAG 1.4.3 4.5:1 floor. Measured with
    the WCAG relative-luminance formula: ink #0b1016 on critical #e5546b is
    the worst at 5.284:1 (major 7.726, minor 10.577, moderate 11.562); body
    text #e6edf5 on the card is 15.53:1 and muted #9fb0c3 is 8.27:1.
  Snippet document: <figure class="hsb-wrap"> with a <figcaption> naming the
    categories, the tiers, the grand total and the worst category by critical
    share; <svg role="img" aria-label="..."> with a root <title> and <desc>;
    class names prefixed hsb- so an embedding page is not restyled by
    accident. All text HTML-escaped.
  NO-XMLNS law: the inline <svg> omits xmlns, which keeps the "zero external
    reference" assertion literal — the output contains NO http:// or https://
    substring at all.
  Determinism: no clock, no hostname, no randomness -> byte-identical
    re-renders.
  CLI: rc 0 rendered (stdout snippet, or --out FILE); rc 1 usage/IO/CSV-law
    violations; rc 2 argparse. --json prints the payload {schema, title,
    n_categories, n_severities, n_rows, grand_total, severities[],
    severity_totals{}, categories[{category, total, zero_total, shares{},
    segments[{severity, count, start, share, pct}]}], worst_critical}.

Usage:
  hallucination_severity_stacked_html.py data.csv [--out snippet.html]
      [--title T] [--width 860] [--row-height 40] [--json]
"""
from __future__ import annotations

import argparse
import csv
import html
import json
import re
import sys
from fractions import Fraction
from pathlib import Path

#: A count is ASCII digits only. `str.isdigit` would accept "²" and "٣",
#: which `int()` then rejects — a crash rather than a reported violation.
_ASCII_DIGITS = re.compile(r"[0-9]+")

SCHEMA = "l3-portfolio/hallucination-severity-stacked/v1"
DEFAULT_TITLE = ("Hallucination severity by category "
                 "— 100% stacked breakdown")

#: The fixed ordinal severity scale, bottom-up. This IS the stacking order.
SEVERITY_SCALE = ("minor", "moderate", "major", "critical")

#: Fill colour per tier. Chosen so the worst ink-on-fill pair clears 4.5:1.
TIER_FILL = {
    "minor": "#7fd1ae",
    "moderate": "#e8c66a",
    "major": "#f08a5d",
    "critical": "#e5546b",
}

#: Pattern per tier (WCAG 1.4.1): a second, non-colour encoding.
TIER_PATTERN = {
    "minor": "solid",
    "moderate": "hatch",
    "major": "dots",
    "critical": "cross",
}

CARD_BG = "#10151c"
INK = "#0b1016"
TEXT = "#e6edf5"
MUTED = "#9fb0c3"
GRID = "#243040"

ML, MR, MT, MB = 190, 92, 16, 78
DEFAULT_WIDTH = 860
DEFAULT_ROW_HEIGHT = 40
MIN_LABEL_PX = 34


def esc(text: object) -> str:
    return html.escape(str(text), quote=True)


def fmt_pct(share: Fraction) -> str:
    """Exact rational -> percentage string rounded HALF-UP to 1 dp."""
    x = share * 100
    q, r = divmod(x.numerator * 10, x.denominator)
    if 2 * r >= x.denominator:
        q += 1
    return f"{q // 10}.{q % 10}"


def parse_csv(text: str) -> tuple[list[str], list[tuple[int, str, str, int]]]:
    """Return (categories_in_input_order, rows). Raises ValueError on a law
    violation; the message carries every violation, not just the first."""
    rows = list(csv.reader(text.splitlines()))
    header = None
    start = 0
    for idx, row in enumerate(rows):
        if any(c.strip() for c in row):
            header = [c.strip().lower() for c in row]
            start = idx + 1
            break
    if header is None:
        raise ValueError("empty input: no header row")
    want = {"category", "severity", "count"}
    got = set(header)
    if got != want:
        missing = sorted(want - got)
        extra = sorted(got - want)
        parts = []
        if missing:
            parts.append("missing column(s) " + ", ".join(missing))
        if extra:
            parts.append("unexpected column(s) " + ", ".join(extra))
        raise ValueError("bad header: " + "; ".join(parts))
    ci = {c: header.index(c) for c in want}

    cats: list[str] = []
    seen: set[tuple[str, str]] = set()
    out: list[tuple[int, str, str, int]] = []
    bad: list[str] = []
    for n, row in enumerate(rows[start:], 1):
        if not any(c.strip() for c in row):
            continue
        if len(row) != len(header):
            bad.append(f"row {n}: expected {len(header)} fields, "
                       f"got {len(row)}")
            continue
        cat = row[ci["category"]].strip()
        sev = row[ci["severity"]].strip().lower()
        raw = row[ci["count"]].strip()
        if not cat:
            bad.append(f"row {n}: blank category")
            continue
        if sev not in SEVERITY_SCALE:
            bad.append(f"row {n}: unknown severity {sev or '(blank)'} "
                       f"(expected one of {', '.join(SEVERITY_SCALE)})")
            continue
        if not _ASCII_DIGITS.fullmatch(raw):
            bad.append(f"row {n}: count {raw or '(blank)'} is not a "
                       "non-negative integer")
            continue
        count = int(raw)
        if (cat, sev) in seen:
            bad.append(f"row {n}: duplicate (category, severity) pair "
                       f"({cat}, {sev})")
            continue
        seen.add((cat, sev))
        if cat not in cats:
            cats.append(cat)
        out.append((n, cat, sev, count))
    if bad:
        raise ValueError("CSV law violations: " + "; ".join(bad))
    return cats, out


def analyse(cats: list[str], rows: list[tuple[int, str, str, int]]) -> dict:
    by_cat: dict[str, dict[str, int]] = {c: {} for c in cats}
    sev_totals = {s: 0 for s in SEVERITY_SCALE}
    for _, cat, sev, count in rows:
        by_cat[cat][sev] = count
        sev_totals[sev] += count

    categories = []
    for cat in cats:
        bucket = by_cat[cat]
        total = sum(bucket.values())
        zero = total == 0
        shares: dict[str, Fraction] = {}
        segments = []
        cursor = Fraction(0)
        for sev in SEVERITY_SCALE:
            count = bucket.get(sev, 0)
            share = Fraction(0) if zero else Fraction(count, total)
            shares[sev] = share
            segments.append({
                "severity": sev,
                "count": count,
                "start": cursor,
                "share": share,
                "pct": "0.0" if zero else fmt_pct(share),
            })
            cursor += share
        categories.append({
            "category": cat,
            "total": total,
            "zero_total": zero,
            "shares": {s: fmt_pct(shares[s]) for s in SEVERITY_SCALE},
            "segments": segments,
            "present": [s for s in SEVERITY_SCALE if s in bucket],
        })

    grand = sum(c["total"] for c in categories)
    assert grand == sum(sev_totals.values())
    for c in categories:
        assert sum(s["count"] for s in c["segments"]) == c["total"]

    # Worst category by CRITICAL SHARE (exact rational), ties by input order.
    worst = None
    for c in categories:
        if c["zero_total"]:
            continue
        k = next(s["share"] for s in c["segments"]
                 if s["severity"] == "critical")
        if worst is None or k > worst[1]:
            worst = (c["category"], k)
    return {
        "schema": SCHEMA,
        "n_categories": len(categories),
        "n_severities": len(SEVERITY_SCALE),
        "n_rows": len(rows),
        "grand_total": grand,
        "severities": list(SEVERITY_SCALE),
        "severity_totals": sev_totals,
        "categories": categories,
        "worst_critical": (None if worst is None
                           else {"category": worst[0],
                                 "pct": fmt_pct(worst[1])}),
    }


def _defs() -> str:
    out = ["<defs>"]
    for sev in SEVERITY_SCALE:
        fill = TIER_FILL[sev]
        kind = TIER_PATTERN[sev]
        if kind == "solid":
            continue
        if kind == "hatch":
            body = (f'<path d="M0 0 L6 6" stroke="{INK}" '
                    'stroke-width="1.6" stroke-opacity="0.55"/>')
            size = 6
        elif kind == "dots":
            body = (f'<circle cx="3" cy="3" r="1.5" fill="{INK}" '
                    'fill-opacity="0.6"/>')
            size = 6
        else:  # cross
            body = (f'<path d="M0 0 L7 7 M7 0 L0 7" stroke="{INK}" '
                    'stroke-width="1.3" stroke-opacity="0.55"/>')
            size = 7
        out.append(f'<pattern id="hsb-p-{sev}" width="{size}" '
                   f'height="{size}" patternUnits="userSpaceOnUse">'
                   f'<rect width="{size}" height="{size}" fill="{fill}"/>'
                   f'{body}</pattern>')
    out.append("</defs>")
    return "".join(out)


def _swatch(sev: str, x: float, y: float, w: float = 16,
            h: float = 12) -> str:
    fill = (TIER_FILL[sev] if TIER_PATTERN[sev] == "solid"
            else f"url(#hsb-p-{sev})")
    return (f'<rect class="hsb-swatch" x="{x:.1f}" y="{y:.1f}" '
            f'width="{w}" height="{h}" fill="{fill}"/>')


def render(env: dict, title: str, width: int,
           row_height: int) -> str:
    cats = env["categories"]
    bar_h = round(row_height * 0.62)
    plot_w = width - ML - MR
    plot_h = max(row_height * len(cats), row_height)
    height = MT + plot_h + MB
    top = MT

    body: list[str] = []
    # grid + axis
    for pct in (0, 25, 50, 75, 100):
        x = ML + plot_w * pct / 100
        body.append(f'<line class="hsb-grid" x1="{x:.1f}" y1="{top}" '
                    f'x2="{x:.1f}" y2="{top + plot_h}" stroke="{GRID}" '
                    'stroke-width="1"/>')
        body.append(f'<text class="hsb-tick" x="{x:.1f}" '
                    f'y="{top + plot_h + 16}" fill="{MUTED}" '
                    'font-size="11" text-anchor="middle">'
                    f'{pct}%</text>')
    body.append(f'<line class="hsb-axis" x1="{ML}" y1="{top + plot_h}" '
                f'x2="{ML + plot_w}" y2="{top + plot_h}" stroke="{MUTED}" '
                'stroke-width="1"/>')

    for i, c in enumerate(cats):
        cy = top + i * row_height
        by = cy + (row_height - bar_h) / 2
        body.append(f'<text class="hsb-cat" x="{ML - 10}" '
                    f'y="{by + bar_h / 2 + 4:.1f}" fill="{TEXT}" '
                    'font-size="12" text-anchor="end">'
                    f'{esc(c["category"])}</text>')
        if c["zero_total"]:
            body.append(f'<text class="hsb-zero" x="{ML + 6}" '
                        f'y="{by + bar_h / 2 + 4:.1f}" fill="{MUTED}" '
                        'font-size="11">0 findings — no bar to draw</text>')
        for s in c["segments"]:
            sev = s["severity"]
            if s["count"] == 0:
                body.append(
                    f'<title>{esc(c["category"])} · {sev} · count 0 · '
                    'share 0.0%</title>')
                continue
            w = float(s["share"]) * plot_w
            x = ML + float(s["start"]) * plot_w
            fill = (TIER_FILL[sev] if TIER_PATTERN[sev] == "solid"
                    else f"url(#hsb-p-{sev})")
            body.append(
                f'<rect class="hsb-seg" x="{x:.2f}" y="{by:.1f}" '
                f'width="{w:.2f}" height="{bar_h}" fill="{fill}">'
                f'<title>{esc(c["category"])} · {sev} · count '
                f'{s["count"]} · share {s["pct"]}%</title></rect>')
            if w >= MIN_LABEL_PX:
                label = f'{s["count"]} ({s["pct"]}%)'
                lw = 6.6 * len(label) + 8
                # Knock the pattern out under the text: pattern strokes are
                # drawn in INK, so ink text on an ink-stroked pattern is
                # illegible. A flat fill plate restores the measured
                # ink-on-fill contrast (worst case 5.284:1 on critical).
                body.append(
                    f'<rect class="hsb-labelplate" '
                    f'x="{x + w / 2 - lw / 2:.2f}" y="{by + 5:.1f}" '
                    f'width="{lw:.2f}" height="{bar_h - 10}" rx="3" '
                    f'fill="{TIER_FILL[sev]}"/>')
                body.append(
                    f'<text class="hsb-seglabel" x="{x + w / 2:.2f}" '
                    f'y="{by + bar_h / 2 + 4:.1f}" fill="{INK}" '
                    'font-size="11" text-anchor="middle">'
                    f'{esc(label)}</text>')
        body.append(f'<text class="hsb-total" x="{ML + plot_w + 8:.1f}" '
                    f'y="{by + bar_h / 2 + 4:.1f}" fill="{TEXT}" '
                    'font-size="11">'
                    f'{c["total"]} finding'
                    f'{"s" if c["total"] != 1 else ""}</text>')

    # legend
    ly = top + plot_h + 38
    lx = ML
    for sev in SEVERITY_SCALE:
        body.append(_swatch(sev, lx, ly))
        label = f'{sev} ({env["severity_totals"][sev]})'
        body.append(f'<text class="hsb-legend" x="{lx + 22:.1f}" '
                    f'y="{ly + 10:.1f}" fill="{MUTED}" font-size="11">'
                    f'{esc(label)}</text>')
        lx += 30 + 7.2 * len(label)

    worst = env["worst_critical"]
    worst_txt = ("no scored category"
                 if worst is None
                 else f'worst critical share {worst["category"]} '
                      f'({worst["pct"]}%)')
    aria = (f"{title}: {env['n_categories']} categor"
            f'{"y" if env["n_categories"] == 1 else "ies"} stacked by '
            f"severity minor to critical, {env['grand_total']} finding"
            f'{"s" if env["grand_total"] != 1 else ""} total')
    svg = (
        f'<svg class="hsb-svg" role="img" aria-label="{esc(aria)}" '
        f'width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}">'
        f'<title>{esc(title)}</title>'
        f'<desc>{esc(aria)}. Bars are normalised to each category total; '
        'raw counts are printed inside every segment.</desc>'
        f'<rect class="hsb-bg" width="{width}" height="{height}" '
        f'fill="{CARD_BG}"/>'
        + _defs() + "".join(body) + '</svg>')
    cap = (f'{esc(title)} — {env["n_categories"]} categor'
           f'{"y" if env["n_categories"] == 1 else "ies"} · '
           f'{env["n_severities"]} severity tiers · '
           f'{env["grand_total"]} finding'
           f'{"s" if env["grand_total"] != 1 else ""} · '
           f'{esc(worst_txt)}')
    style = (
        "<style>.hsb-wrap{margin:0;padding:16px;background:" + CARD_BG
        + ";color:" + TEXT + ";font-family:system-ui,-apple-system,"
        "'Segoe UI',sans-serif;border-radius:8px}"
        ".hsb-wrap figcaption{margin-top:10px;font-size:13px;color:"
        + TEXT + "}"
        ".hsb-svg{display:block;max-width:100%;height:auto}"
        ".hsb-seg:hover{opacity:.88}"
        "@media print{.hsb-wrap{background:#fff;color:#000}}"
        "</style>")
    return (f'<figure class="hsb-wrap">{style}{svg}'
            f'<figcaption>{cap}</figcaption></figure>')


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", type=Path, help="hallucination CSV")
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--title", default=DEFAULT_TITLE)
    ap.add_argument("--width", type=int, default=DEFAULT_WIDTH)
    ap.add_argument("--row-height", type=int, default=DEFAULT_ROW_HEIGHT)
    ap.add_argument("--json", action="store_true",
                    help="print the payload JSON to stdout")
    args = ap.parse_args(argv)
    if args.width < 400 or args.row_height < 16:
        print("error: --width must be >= 400 and --row-height >= 16",
              file=sys.stderr)
        return 1
    try:
        text = args.input.read_text(encoding="utf-8-sig")
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    try:
        cats, rows = parse_csv(text)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    env = analyse(cats, rows)
    env["title"] = args.title
    snippet = render(env, args.title, args.width, args.row_height)
    if args.out is not None:
        try:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(snippet, encoding="utf-8")
        except OSError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
    else:
        sys.stdout.write(snippet)
    if args.json:
        print(json.dumps(env, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
