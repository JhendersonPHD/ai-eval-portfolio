#!/usr/bin/env python3
"""pixel_diff_threshold_sweep.py — screenshot pixel-diff threshold sweep (CSV -> HTML/SVG).

Pure stdlib. Reads synthetic per-case screenshot comparison rows

    case,category,diff_ratio,is_regression

(diff_ratio in [0,1] = fraction of differing pixels; is_regression 1/0 =
ground-truth regression flag) and sweeps diff thresholds 0.00..1.00 step
0.05, plotting an accessible dark-theme inline-SVG ROC-like curve:

  - false-positive rate (FPR)(t) = #(negatives with diff_ratio > t) / #negatives
  - missed-regression rate(t)   = #(regressions with diff_ratio <= t) / #regressions

plus the best-tradeoff threshold (minimum FPR + missed sum, first wins ties).

Sibling: ops/evals/grounding_balance_card.py (CSV->HTML balance card) —
same zero-external-CDN law; this tool adds the sweep + SVG curve.

LAWS:
- SWEEP LAW: thresholds are exactly 0.00, 0.05, ..., 1.00 (21 points).
- FPR LAW: strict > comparison against negatives; MISS LAW: <= comparison
  against regressions; rates are percentages rounded to 1 decimal.
- GUARD LAW: zero negatives -> FPR series all null (curve omitted);
  zero regressions -> missed series all null.
- BEST-TRADEOFF LAW: argmin(fpr + missed) over indices where both series
  are non-null; first index wins ties; null when either series is null.
- SVG LAW: single inline <svg> with role="img", <title>/<desc>, axis and
  grid lines, tick labels, legend swatches, one <polyline> per non-null
  series with 21 points each, best-tradeoff marker circle.
- ZERO-CDN LAW: no ``http`` substring anywhere in the HTML (inline styles
  only).
- DARK-THEME LAW: fixed palette — bg #0d1117, panel #161b22, text #e6edf3,
  FPR #58a6ff, missed #f0883e, best #3fb950.
- CSV LAW: exact header, 4 fields, unique cases, diff_ratio float in
  [0,1], is_regression in {0,1} (codes ``bad_header`` / ``empty`` /
  ``bad_field_count_line_N`` / ``bad_row_line_N`` / ``dup_case_line_N`` /
  ``bad_ratio_line_N`` / ``bad_flag_line_N``, 1-based lines, header = 1
  -> rc 3, ``pds:`` prefix).
- DETERMINISM LAW: byte-identical HTML; ``html_sha256`` in envelope.

CLI:

    python3 pixel_diff_threshold_sweep.py cases.csv \
        [--title TITLE] [--out FILE] [--json] [--quiet]

Exit codes: 0 success, 3 validation failure (messages prefixed ``pds:``).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys

SCHEMA = "l3-portfolio/pixel-diff-threshold-sweep/v1"
HEADER = "case,category,diff_ratio,is_regression"
DEFAULT_TITLE = "Synthetic screenshot pixel-diff sweep"
STEP = 0.05
N_POINTS = 21
BG = "#0d1117"
PANEL = "#161b22"
TEXT = "#e6edf3"
FPR_COLOR = "#58a6ff"
MISS_COLOR = "#f0883e"
BEST_COLOR = "#3fb950"
W, H = 720, 420
PAD_L, PAD_R, PAD_T, PAD_B = 56, 16, 40, 44


def _fail(code: str) -> None:
    print(f"pds: {code}", file=sys.stderr)
    raise SystemExit(3)


def parse(text: str) -> list[dict]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != HEADER:
        _fail("bad_header")
    rows: list[dict] = []
    seen: set[str] = set()
    for i, raw in enumerate(lines[1:], start=2):
        if not raw.strip():
            _fail("empty")
        fields = [f.strip() for f in raw.split(",")]
        if len(fields) != 4:
            _fail(f"bad_field_count_line_{i}")
        case, category, ratio_s, flag_s = fields
        if not case or not category:
            _fail(f"bad_row_line_{i}")
        if case in seen:
            _fail(f"dup_case_line_{i}")
        seen.add(case)
        try:
            ratio = float(ratio_s)
        except ValueError:
            _fail(f"bad_ratio_line_{i}")
        if not (0.0 <= ratio <= 1.0):
            _fail(f"bad_ratio_line_{i}")
        if flag_s not in ("0", "1"):
            _fail(f"bad_flag_line_{i}")
        rows.append({
            "case": case, "category": category,
            "diff_ratio": ratio, "is_regression": int(flag_s),
        })
    if not rows:
        _fail("empty")
    return rows


def sweep(rows: list[dict]) -> dict:
    thresholds = [round(i * STEP, 2) for i in range(N_POINTS)]
    negs = [r["diff_ratio"] for r in rows if r["is_regression"] == 0]
    regs = [r["diff_ratio"] for r in rows if r["is_regression"] == 1]
    fpr, miss = [], []
    for t in thresholds:
        fpr.append(
            round(sum(1 for x in negs if x > t) / len(negs) * 100, 1)
            if negs else None
        )
        miss.append(
            round(sum(1 for x in regs if x <= t) / len(regs) * 100, 1)
            if regs else None
        )
    best = None
    if negs and regs:
        best_i = min(
            range(N_POINTS),
            key=lambda i: fpr[i] + miss[i],
        )
        best = {
            "threshold": thresholds[best_i],
            "fpr_pct": fpr[best_i],
            "missed_pct": miss[best_i],
            "total_pct": round(fpr[best_i] + miss[best_i], 1),
        }
    return {
        "thresholds": thresholds,
        "fpr_pct": fpr,
        "missed_pct": miss,
        "best_tradeoff": best,
        "census": {
            "cases": len(rows), "negatives": len(negs),
            "regressions": len(regs),
        },
    }


def _x(t: float) -> float:
    return round(PAD_L + t * (W - PAD_L - PAD_R), 1)


def _y(rate: float) -> float:
    return round(H - PAD_B - rate / 100.0 * (H - PAD_T - PAD_B), 1)


def _polyline(series, thresholds) -> str:
    pts = " ".join(
        f"{_x(t)},{_y(v)}" for t, v in zip(thresholds, series)
        if v is not None
    )
    return pts


def build(rows: list[dict], title: str) -> tuple[dict, str]:
    sw = sweep(rows)
    env = {
        "schema": SCHEMA,
        "title": title,
        **sw,
    }
    html = _render(title, env)
    env["html_sha256"] = hashlib.sha256(html.encode("utf-8")).hexdigest()
    return env, html


def _render(title, env) -> str:
    c = env["census"]
    th = env["thresholds"]
    grid = ""
    for rate in (25, 50, 75, 100):
        y = _y(rate)
        grid += (
            f'<line x1="{PAD_L}" y1="{y}" x2="{W - PAD_R}" y2="{y}" '
            f'stroke="{PANEL}" stroke-width="1"/>\n'
        )
    ylabels = ""
    for rate in (0, 25, 50, 75, 100):
        y = _y(rate)
        ylabels += (
            f'<text x="{PAD_L - 8}" y="{y + 4}" text-anchor="end" '
            f'font-size="11" fill="{TEXT}">{rate}%</text>\n'
        )
    xlabels = ""
    for t in (0.0, 0.25, 0.5, 0.75, 1.0):
        x = _x(t)
        xlabels += (
            f'<text x="{x}" y="{H - PAD_B + 18}" text-anchor="middle" '
            f'font-size="11" fill="{TEXT}">{t:.2f}</text>\n'
        )
    curves = ""
    if any(v is not None for v in env["fpr_pct"]):
        curves += (
            f'<polyline points="{_polyline(env["fpr_pct"], th)}" '
            f'fill="none" stroke="{FPR_COLOR}" stroke-width="2">'
            f"<title>false-positive rate curve</title></polyline>\n"
        )
    else:
        curves += (
            f'<text x="{W // 2}" y="{H // 2}" text-anchor="middle" '
            f'font-size="12" fill="{TEXT}">FPR: no negative cases</text>\n'
        )
    if any(v is not None for v in env["missed_pct"]):
        curves += (
            f'<polyline points="{_polyline(env["missed_pct"], th)}" '
            f'fill="none" stroke="{MISS_COLOR}" stroke-width="2">'
            f"<title>missed-regression rate curve</title></polyline>\n"
        )
    else:
        curves += (
            f'<text x="{W // 2}" y="{H // 2 + 16}" text-anchor="middle" '
            f'font-size="12" fill="{TEXT}">missed: no regression cases</text>\n'
        )
    best_mark = ""
    if env["best_tradeoff"] is not None:
        b = env["best_tradeoff"]
        bx, by = _x(b["threshold"]), _y(
            (b["fpr_pct"] + b["missed_pct"]) / 2
        )
        best_mark = (
            f'<circle cx="{bx}" cy="{by}" r="4" fill="{BEST_COLOR}">'
            f"<title>best tradeoff t={b['threshold']:.2f}</title></circle>\n"
        )
    best_text = ""
    if env["best_tradeoff"] is not None:
        b = env["best_tradeoff"]
        best_text = (
            f'<text x="{PAD_L}" y="{PAD_T - 10}" font-size="11" '
            f'fill="{BEST_COLOR}">best tradeoff t={b["threshold"]:.2f} '
            f"(FPR {b['fpr_pct']}% + missed {b['missed_pct']}% = "
            f"{b['total_pct']}%)</text>\n"
        )
    legend = (
        f'<rect x="{W - 250}" y="8" width="10" height="10" '
        f'fill="{FPR_COLOR}"/>\n'
        f'<text x="{W - 236}" y="17" font-size="11" fill="{TEXT}">'
        f"false-positive rate</text>\n"
        f'<rect x="{W - 250}" y="22" width="10" height="10" '
        f'fill="{MISS_COLOR}"/>\n'
        f'<text x="{W - 236}" y="31" font-size="11" fill="{TEXT}">'
        f"missed-regression rate</text>\n"
    )
    svg = (
        f'<svg width="{W}" height="{H}" '
        f'viewBox="0 0 {W} {H}" role="img" '
        f'aria-label="Threshold sweep chart: false-positive rate and '
        f'missed-regression rate versus diff threshold">'
        f"<title>{title}</title>\n"
        f"<desc>ROC-like curve of {c['cases']} cases "
        f"({c['negatives']} negatives, {c['regressions']} regressions) "
        f"swept over {N_POINTS} thresholds.</desc>\n"
        f'<rect width="{W}" height="{H}" fill="{BG}"/>\n'
        f"{grid}{ylabels}{xlabels}{legend}{best_text}{curves}{best_mark}"
        f'<line x1="{PAD_L}" y1="{PAD_T}" x2="{PAD_L}" y2="{H - PAD_B}" '
        f'stroke="{TEXT}" stroke-width="1"/>\n'
        f'<line x1="{PAD_L}" y1="{H - PAD_B}" x2="{W - PAD_R}" '
        f'y2="{H - PAD_B}" stroke="{TEXT}" stroke-width="1"/>\n'
        f"</svg>"
    )
    return (
        "<!doctype html>\n<html><head><meta charset=\"utf-8\">\n"
        f"<title>{title}</title>\n"
        f"<style>body{{background:{BG};color:{TEXT};font-family:monospace;"
        f"margin:16px}}h1{{font-size:16px}}p{{font-size:12px}}</style>\n"
        "</head><body>\n"
        f"<h1>{title}</h1>\n"
        f"<p>suites: {c['cases']} · negatives: {c['negatives']} · "
        f"regressions: {c['regressions']} · thresholds: 0.00–1.00 step "
        f"{STEP:.2f}</p>\n"
        f"{svg}\n</body></html>\n"
    )


def run(text: str, title: str = DEFAULT_TITLE):
    rows = parse(text)
    return build(rows, title)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="CSV input (case,category,diff_ratio,is_regression)")
    ap.add_argument("--title", default=DEFAULT_TITLE)
    ap.add_argument("--out", help="write the HTML page to this path")
    ap.add_argument("--json", action="store_true", help="print JSON envelope to stdout")
    ap.add_argument("--quiet", action="store_true", help="suppress stdout report")
    args = ap.parse_args(argv)
    try:
        with open(args.input, encoding="utf-8") as fh:
            text = fh.read()
    except OSError as exc:
        print(f"pds: bad_input ({exc})", file=sys.stderr)
        return 3
    try:
        env, html = run(text, args.title)
    except SystemExit as exc:
        return int(exc.code)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(html)
    if args.json:
        print(json.dumps(env, indent=1, sort_keys=True))
    elif not args.quiet:
        print(html, end="")
    if args.out and not args.quiet:
        print(
            f"pds: wrote {args.out} (sha256 {env['html_sha256'][:12]})",
            file=sys.stderr,
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
