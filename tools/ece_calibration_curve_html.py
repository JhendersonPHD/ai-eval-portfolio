#!/usr/bin/env python3
"""ece_calibration_curve_html.py -- calibration curve with ECE bin sensitivity.

CSV ``item,confidence,correct`` -> a dark-theme inline-SVG calibration curve
(observed accuracy against mean confidence on the fixed calibration square,
45-degree perfect-calibration diagonal, signed gap connectors, Wilson 95%
intervals per bin) plus an ``ECE by bin count`` panel, an HTML table twin and
a JSON envelope.

Pure stdlib, zero network, zero CDN, zero URLs in the artefact (research
sources live in the envelope only).

NOT the three calibration tools already in this repo: reliability_diagram_svg.py
and judge_calibration_svg.py take raw JSON/JSONL and write a standalone SVG at
ONE fixed bin count; csv_reliability_curve_html.py takes PRE-AGGREGATED bins.
This tool takes raw per-item CSV and reports ECE at a primary bin count AND
across a sweep of bin counts, because ECE is a binning artefact as much as a
measurement -- the axis no other tool in the repo covers.

Laws (each pinned in tools/test_ece_calibration_curve_html.py):

 1. SCHEMA LAW: envelope and artefact carry the schema id.
 2. RC LAW: rc 0 clean, rc 1 violation, rc 3 gate; diagnostics go to stderr
    with the ``ec:`` prefix and stdout stays pure.
 3. ORDER LAW: bins render in ascending bin index, empty bins included and
    marked; the curve joins the non-empty bins in that same order, so the
    leftmost marker is the lowest-confidence bin. No row is ever sorted by
    a statistic, so the worst bin cannot jump to the top of the table.
 4. COUNT LAW: >= 2 items, unique item names.
 5. RANGE LAW: confidence is a fraction in [0, 1]; correct is exactly "0" or
    "1"; both bounds inclusive.
 6. BIN LAW: bin index = min(floor(p * M), M - 1); equal-width bins over
    [0, 1] with the last bin absorbing p == 1.0.
 7. EMPTY LAW: an empty bin is carried with n == 0 and no statistics, and is
    excluded from ECE, MCE, the worst bin and the direction.
 8. GAP LAW: gap = accuracy - mean_confidence per non-empty bin, computed as
    exact rationals; positive = underconfident, negative = overconfident.
 9. ECE LAW: ECE = sum over non-empty bins of (n_b / N) * |gap_b| in exact
    rationals; MCE = max |gap_b|; ECE <= MCE <= 1.
10. BRIER LAW: Brier = mean((p - y)^2) over all items, unweighted and
    binning-independent, in exact rationals.
11. WORST LAW: worst_bin is the largest |gap|; the lowest bin index wins a
    tie.
12. DIRECTION LAW: direction is the sign of sum(n_b * gap_b) over non-empty
    bins, named underconfident / overconfident / calibrated.
13. WILSON LAW: every non-empty bin carries a Wilson 95% interval on its
    accuracy (z = 1.959963984540054) clamped to [0, 1]; n == 0 carries none.
14. COVER LAW: interval_covers_diagonal is true when the Wilson interval
    contains that bin's mean confidence, i.e. the bin is not distinguishable
    from calibrated at 95%.
15. SWEEP LAW: ECE and MCE are recomputed at every bin count in --sweep, in
    command-line order; ece_spread is max - min over that sweep.
16. FINDING LAW: ece_varies_with_bins when ece_spread > 0, and
    all_bins_cover_diagonal when every non-empty bin's interval covers its
    mean confidence; findings are results, not errors.
17. GATE LAW: fewer than 2 non-empty bins at the primary bin count gates at
    rc 3 -- there is no curve to draw.
18. TABLE-TWIN LAW: every bin is mirrored by a table row.
19. OFFLINE LAW: inline SVG + inline CSS, no script, no external reference.
20. ENVELOPE LAW: results.json carries everything; sources never enter HTML.
"""
from __future__ import annotations

import argparse
import csv
import html
import io
import json
import math
import sys
from fractions import Fraction
from pathlib import Path

SCHEMA = "l3-portfolio/ece-calibration-curve/v1"
PREFIX = "ec:"
DEFAULT_TITLE = "Calibration curve — observed accuracy vs confidence"
DEFAULT_BINS = 10
DEFAULT_SWEEP = "5,10,20"
Z95 = 1.959963984540054

BG = "#0b0f14"
FG = "#e6edf3"
MUTED = "#9fb0c0"
GRID = "#30363d"
DIAG = "#6e7681"
UNDER = "#3fb950"
OVER = "#f85149"
EXACT = "#58a6ff"
CI = "#9fb0c0"
BAR = "#58a6ff"

W = 900
L, T = 86, 52
PLOTW = PLOTH = 440
PANEL_GAP = 96

LAWS = [
    "SCHEMA LAW: the envelope and the artefact both carry the schema id.",
    "RC LAW: rc 0 clean, rc 1 violation, rc 3 gate; every diagnostic goes to "
    "stderr with the ec: prefix and stdout stays pure (HTML, or JSON with "
    "--json).",
    "ORDER LAW: bins render in ascending bin index, empty bins included and "
    "marked; the curve joins the non-empty bins in that same order, so the "
    "leftmost marker is the lowest-confidence bin. No row is ever sorted by "
    "a statistic, so the worst bin cannot jump to the top of the table.",
    "COUNT LAW: at least 2 items (ec:item_count, rc 1) with unique names "
    "(ec:duplicate_item).",
    "RANGE LAW: confidence is a fraction in [0, 1] "
    "(ec:confidence_out_of_range) and correct is exactly the string 0 or 1 "
    "(ec:bad_correct); non-numeric confidence is ec:bad_confidence.",
    "BIN LAW: bin index = min(floor(p * M), M - 1): equal-width bins over "
    "[0, 1] with the last bin absorbing p == 1.0.",
    "EMPTY LAW: an empty bin is carried with n == 0 and no statistics, and is "
    "excluded from ECE, MCE, the worst bin and the direction.",
    "GAP LAW: gap = accuracy - mean_confidence per non-empty bin, in exact "
    "rationals; positive is underconfident, negative overconfident.",
    "ECE LAW: ECE = sum over non-empty bins of (n_b / N) * |gap_b| in exact "
    "rationals; MCE = max |gap_b|; ECE <= MCE <= 1.",
    "BRIER LAW: Brier = mean((p - y)^2) over all items, unweighted and "
    "binning-independent, in exact rationals.",
    "WORST LAW: worst_bin is the non-empty bin with the largest |gap|; the "
    "lowest bin index wins a tie.",
    "DIRECTION LAW: direction is the sign of sum(n_b * gap_b) over non-empty "
    "bins, named underconfident / overconfident / calibrated.",
    "WILSON LAW: every non-empty bin carries a Wilson 95% interval on its "
    "accuracy (z = 1.959963984540054) clamped to [0, 1]; a bin with n == 0 "
    "carries none.",
    "COVER LAW: interval_covers_diagonal is true when the Wilson interval "
    "contains that bin's mean confidence, so the bin is not distinguishable "
    "from calibrated at 95%.",
    "SWEEP LAW: ECE and MCE are recomputed at every bin count in --sweep, in "
    "command-line order, and ece_spread is max - min over that sweep.",
    "FINDING LAW: ece_varies_with_bins is reported when ece_spread > 0 and "
    "all_bins_cover_diagonal when every non-empty bin's interval covers its "
    "mean confidence; findings are results, not errors.",
    "GATE LAW: fewer than 2 non-empty bins at the primary bin count gates at "
    "rc 3 (ec:no_curve).",
    "TABLE-TWIN LAW: every bin is mirrored by a table row carrying n, mean "
    "confidence, accuracy, gap, band, the Wilson interval and the cover flag.",
    "OFFLINE LAW: inline SVG and inline CSS only; no script and no external "
    "reference, so the page opens from a local file with the network off.",
    "ENVELOPE LAW: results.json carries schema, counts, per-bin statistics, "
    "ECE, MCE, Brier, worst bin, direction, the bin sweep, findings, laws "
    "and sources; the sources never enter the artefact.",
]

SOURCES = [
    "https://latenteval.ai/tools/eval/judge-calibration-calculator",
    "https://arxiv.org/html/2207.03199v1",
    "https://en.wikipedia.org/wiki/Binomial_proportion_confidence_interval",
    "https://statisticsfundamentals.com/confidence-intervals/wilson-score-interval/",
    "https://pmc.ncbi.nlm.nih.gov/articles/PMC12249208/",
    "https://arxiv.org/html/2610.20634v1",
]

REQUIRED_COLUMNS = ("item", "confidence", "correct")


class Violation(Exception):
    """Input contract broken (rc 1)."""


class Gate(Exception):
    """Nothing to prove (rc 3)."""


# --- colour -------------------------------------------------------------------

def _linear(channel: int) -> float:
    c = channel / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _luminance(colour: str) -> float:
    h = colour.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return (0.2126 * _linear(r) + 0.7152 * _linear(g)
            + 0.0722 * _linear(b))


def contrast_ratio(a: str, b: str) -> float:
    """WCAG 2.x contrast ratio between two #rrggbb colours."""
    la, lb = _luminance(a), _luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


# --- parsing ------------------------------------------------------------------

def _number(text: str, token: str, line: int) -> Fraction:
    raw = text.strip()
    if not raw or "/" in raw:
        raise Violation(f"{token} line {line}: {text!r}")
    try:
        probe = float(raw)
    except ValueError:
        raise Violation(f"{token} line {line}: {text!r}") from None
    if not math.isfinite(probe):
        raise Violation(f"{token} line {line}: {text!r}") from None
    try:
        return Fraction(raw)
    except (ValueError, ZeroDivisionError):
        raise Violation(f"{token} line {line}: {text!r}") from None


def parse_csv(path: str) -> list:
    """Read the CSV and validate the input contract (rc 1 on failure)."""
    try:
        text = Path(path).read_text(encoding="utf-8-sig")
    except OSError as exc:
        raise Violation(f"io {path}: {exc.strerror or exc}") from None
    rows = [r for r in csv.reader(io.StringIO(text, newline=""))
            if any(cell.strip() for cell in r)]
    if not rows:
        raise Violation("header_missing empty file")
    header = [cell.strip().lower() for cell in rows[0]]
    missing = [c for c in REQUIRED_COLUMNS if c not in header]
    if missing:
        raise Violation("header_missing " + ", ".join(missing))
    dupes = [c for c in REQUIRED_COLUMNS if header.count(c) > 1]
    if dupes:
        raise Violation("duplicate_column " + ", ".join(dupes))
    ix = {c: header.index(c) for c in REQUIRED_COLUMNS}
    width = len(header)

    items: list = []
    seen: set = set()
    for line, raw in enumerate(rows[1:], start=2):
        if len(raw) < width:
            raise Violation(
                f"short_row line {line} has {len(raw)} of {width} columns")
        name = raw[ix["item"]].strip()
        if not name:
            raise Violation(f"blank_item line {line}")
        if name in seen:
            raise Violation(f"duplicate_item {name} line {line}")
        seen.add(name)
        confidence = _number(raw[ix["confidence"]], "bad_confidence", line)
        if not 0 <= confidence <= 1:
            raise Violation(
                f"confidence_out_of_range {name}="
                f"{raw[ix['confidence']].strip()} line {line}")
        flag = raw[ix["correct"]].strip()
        if flag not in ("0", "1"):
            raise Violation(f"bad_correct {name}={flag!r} line {line}")
        items.append({"item": name, "confidence": confidence,
                      "correct": int(flag)})
    if len(items) < 2:
        raise Violation(f"item_count {len(items)} (need >= 2)")
    return items


# --- arithmetic ---------------------------------------------------------------

def _round(value: Fraction, digits: int) -> float:
    return float(round(value, digits))


def bin_index(confidence: Fraction, bins: int) -> int:
    """Equal-width bin of a confidence value, in EXACT rationals.

    float arithmetic misbins boundary values (float("0.57") * 100 is
    56.99999999999999, so 0.57 would land in bin 56 of 100); the exact
    product cannot.
    """
    return min(math.floor(confidence * bins), bins - 1)


def wilson(positives: int, n: int) -> tuple:
    """Wilson 95% interval on positives/n, clamped to [0, 1].

    At the boundaries the closed form collapses to exactly 0 (no positives)
    or exactly 1 (all positives), but float round-off leaves a ~1e-17 sliver
    that would put the observed accuracy OUTSIDE its own interval. Those two
    endpoints are therefore set exactly.
    """
    p = positives / n
    z2 = Z95 * Z95
    denom = 1 + z2 / n
    centre = (p + z2 / (2 * n)) / denom
    half = (Z95 / denom) * math.sqrt(p * (1 - p) / n + z2 / (4 * n * n))
    lo = 0.0 if positives == 0 else max(0.0, centre - half)
    hi = 1.0 if positives == n else min(1.0, centre + half)
    return (lo, hi)


def _band(gap: Fraction) -> str:
    return ("underconfident" if gap > 0 else
            "overconfident" if gap < 0 else "calibrated")


def bin_stats(items: list, bins: int) -> list:
    """Per-bin statistics for one bin count (exact rationals)."""
    buckets = [[] for _ in range(bins)]
    for it in items:
        buckets[bin_index(it["confidence"], bins)].append(it)
    out = []
    for index, bucket in enumerate(buckets):
        lo = Fraction(index, bins)
        hi = Fraction(index + 1, bins)
        label = (f"[{float(lo):g}, {float(hi):g})" if index < bins - 1
                 else f"[{float(lo):g}, {float(hi):g}]")
        row = {"bin": index, "range": label, "n": len(bucket)}
        if not bucket:
            row.update({"mean_confidence": None, "accuracy": None,
                        "gap": None, "band": "empty", "wilson_lo": None,
                        "wilson_hi": None, "interval_covers_diagonal": None,
                        "_gap": None})
            out.append(row)
            continue
        n = len(bucket)
        positives = sum(it["correct"] for it in bucket)
        mean_conf = sum((it["confidence"] for it in bucket), Fraction(0)) / n
        accuracy = Fraction(positives, n)
        gap = accuracy - mean_conf
        wlo, whi = wilson(positives, n)
        row.update({
            "mean_confidence": _round(mean_conf, 6),
            "accuracy": _round(accuracy, 6),
            "gap": _round(gap, 6),
            "band": _band(gap),
            "wilson_lo": round(wlo, 6),
            "wilson_hi": round(whi, 6),
            "interval_covers_diagonal": wlo <= float(mean_conf) <= whi,
            "_gap": gap,
            "_n": n,
        })
        out.append(row)
    return out


def summarise(items: list, bins: int) -> dict:
    """ECE, MCE, Brier, worst bin and direction at one bin count."""
    rows = bin_stats(items, bins)
    live = [r for r in rows if r["n"]]
    total = sum(r["_n"] for r in live)
    ece = sum((Fraction(r["_n"], total) * abs(r["_gap"]) for r in live),
              Fraction(0))
    mce = max((abs(r["_gap"]) for r in live), default=Fraction(0))
    worst = None
    for r in live:
        if abs(r["_gap"]) == mce:
            worst = r["bin"]
            break
    signed = sum((r["_n"] * r["_gap"] for r in live), Fraction(0))
    direction = _band(signed)
    brier = sum(((it["confidence"] - it["correct"]) ** 2 for it in items),
                Fraction(0)) / len(items)
    return {"rows": rows, "live": live, "ece": ece, "mce": mce,
            "worst_bin": worst, "direction": direction, "brier": brier}


def compute(items: list, bins: int, sweep: list) -> dict:
    primary = summarise(items, bins)
    if len(primary["live"]) < 2:
        raise Gate(f"no_curve {len(primary['live'])} non-empty bin(s) at "
                   f"bins={bins} (need >= 2)")
    sweep_rows = []
    eces = []
    for count in sweep:
        s = summarise(items, count)
        sweep_rows.append({"bins": count, "ece": _round(s["ece"], 6),
                           "mce": _round(s["mce"], 6),
                           "n_nonempty": len(s["live"])})
        eces.append(s["ece"])
    spread = max(eces) - min(eces)
    findings = []
    if spread > 0:
        findings.append("ece_varies_with_bins")
    if all(r["interval_covers_diagonal"] for r in primary["live"]):
        findings.append("all_bins_cover_diagonal")
    return {"primary": primary, "sweep_rows": sweep_rows, "spread": spread,
            "findings": findings}


def build_envelope(items: list, csv_path: str, bins: int, sweep: list) -> dict:
    result = compute(items, bins, sweep)
    primary = result["primary"]
    rows = [{k: v for k, v in r.items() if not k.startswith("_")}
            for r in primary["rows"]]
    return {
        "schema": SCHEMA,
        "csv": Path(csv_path).name,
        "n_items": len(items),
        "n_positive": sum(it["correct"] for it in items),
        "bins": bins,
        "bin_rows": rows,
        "n_nonempty_bins": len(primary["live"]),
        "ece": _round(primary["ece"], 6),
        "mce": _round(primary["mce"], 6),
        "brier": _round(primary["brier"], 6),
        "worst_bin": primary["worst_bin"],
        "direction": primary["direction"],
        "ece_by_bins": result["sweep_rows"],
        "ece_spread": _round(result["spread"], 6),
        "findings": result["findings"],
        "laws": LAWS,
        "sources": SOURCES,
    }


# --- rendering ----------------------------------------------------------------

def _esc(text) -> str:
    return html.escape(str(text), quote=True)


def x_px(value: float) -> float:
    return L + float(value) * PLOTW


def y_px(value: float) -> float:
    return T + (1 - float(value)) * PLOTH


def _fmt(value: float) -> str:
    return f"{value:.2f}"


def render_svg(env: dict) -> str:
    rows = env["bin_rows"]
    sweep = env["ece_by_bins"]
    panel_top = T + PLOTH + PANEL_GAP
    height = panel_top + 34 * len(sweep) + 46
    out = [
        f'<svg class="chart" viewBox="0 0 {W} {height}" width="{W}" '
        f'height="{height}" role="img" aria-label="calibration curve of '
        f'{env["n_items"]} items in {env["bins"]} bins, ECE '
        f'{env["ece"]:.4f}, with ECE at {len(sweep)} bin counts">',
        f"<title>Calibration curve — {env['n_items']} items, "
        f"{env['bins']} bins, ECE {env['ece']:.4f}</title>",
        "<desc>Each marker is one confidence bin at mean confidence on the "
        "horizontal axis and observed accuracy on the vertical axis, both "
        "fixed 0 to 1. The diagonal is perfect calibration; a vertical "
        "connector is the signed gap; a thin bar is the Wilson 95% "
        "interval. The lower panel is ECE recomputed at each bin count."
        "</desc>",
        f'<rect class="bg" x="0" y="0" width="{W}" height="{height}"/>',
    ]
    for step in range(5):
        value = step / 4
        gx = x_px(value)
        gy = y_px(value)
        out.append(f'<line class="grid" x1="{_fmt(gx)}" y1="{T}" '
                   f'x2="{_fmt(gx)}" y2="{T + PLOTH}"/>')
        out.append(f'<line class="grid" x1="{L}" y1="{_fmt(gy)}" '
                   f'x2="{L + PLOTW}" y2="{_fmt(gy)}"/>')
        out.append(f'<text class="tick" x="{_fmt(gx)}" y="{T + PLOTH + 20}" '
                   f'text-anchor="middle">{value:g}</text>')
        out.append(f'<text class="tick" x="{L - 10}" y="{_fmt(gy + 4)}" '
                   f'text-anchor="end">{value:g}</text>')
    out.append(f'<line class="axis" x1="{L}" y1="{T + PLOTH}" '
               f'x2="{L + PLOTW}" y2="{T + PLOTH}"/>')
    out.append(f'<line class="axis" x1="{L}" y1="{T}" x2="{L}" '
               f'y2="{T + PLOTH}"/>')
    out.append(f'<line class="diag" x1="{L}" y1="{T + PLOTH}" '
               f'x2="{L + PLOTW}" y2="{T}"/>')
    out.append(f'<text class="axis-title" x="{L + PLOTW / 2}" '
               f'y="{T + PLOTH + 44}" text-anchor="middle">mean confidence'
               '</text>')
    out.append(f'<text class="axis-title" x="22" y="{T + PLOTH / 2}" '
               f'text-anchor="middle" transform="rotate(-90 22 '
               f'{T + PLOTH / 2})">observed accuracy</text>')
    live = [r for r in rows if r["n"]]
    for row in live:
        cx = x_px(row["mean_confidence"])
        out.append(f'<line class="gap {row["band"]}" x1="{_fmt(cx)}" '
                   f'y1="{_fmt(y_px(row["mean_confidence"]))}" '
                   f'x2="{_fmt(cx)}" y2="{_fmt(y_px(row["accuracy"]))}"/>')
        out.append(f'<line class="ci" x1="{_fmt(cx)}" '
                   f'y1="{_fmt(y_px(row["wilson_lo"]))}" x2="{_fmt(cx)}" '
                   f'y2="{_fmt(y_px(row["wilson_hi"]))}"/>')
    if len(live) >= 2:
        pts = " ".join(f'{_fmt(x_px(r["mean_confidence"]))},'
                       f'{_fmt(y_px(r["accuracy"]))}' for r in live)
        out.append(f'<polyline class="curve" points="{pts}"/>')
    for row in live:
        cx = x_px(row["mean_confidence"])
        cy = y_px(row["accuracy"])
        out.append(f'<circle class="pt {row["band"]}" cx="{_fmt(cx)}" '
                   f'cy="{_fmt(cy)}" r="5"><title>bin {row["bin"]} '
                   f'{_esc(row["range"])}: n {row["n"]}, confidence '
                   f'{row["mean_confidence"]:.4f}, accuracy '
                   f'{row["accuracy"]:.4f}, gap {row["gap"]:+.4f}, '
                   f'{row["band"]}, Wilson [{row["wilson_lo"]:.4f}, '
                   f'{row["wilson_hi"]:.4f}]</title></circle>')
    out.append(f'<text class="axis-title" x="{L}" y="{panel_top - 18}">'
               f'ECE by bin count — spread {env["ece_spread"]:.4f}</text>')
    for i, entry in enumerate(sweep):
        y = panel_top + 34 * i
        width = entry["ece"] * PLOTW
        out.append(f'<text class="tick" x="{L - 10}" y="{y + 14}" '
                   f'text-anchor="end">{entry["bins"]}</text>')
        out.append(f'<rect class="bar" x="{L}" y="{y}" width='
                   f'"{_fmt(width)}" height="18"/>')
        out.append(f'<text class="bar-label" x="{_fmt(L + width + 8)}" '
                   f'y="{y + 14}">ECE {entry["ece"]:.4f} · MCE '
                   f'{entry["mce"]:.4f}</text>')
    out.append("</svg>")
    return "\n".join(out)


CSS = f"""
:root {{ color-scheme: dark; }}
body {{ background: {BG}; color: {FG}; font-family: system-ui, sans-serif;
       margin: 24px; line-height: 1.45; }}
h1 {{ font-size: 1.25rem; margin: 0 0 4px; }}
p.caption {{ color: {MUTED}; margin: 0 0 16px; max-width: 900px; }}
svg.chart {{ display: block; max-width: 100%; height: auto; }}
svg .bg {{ fill: {BG}; }}
svg .grid {{ stroke: {GRID}; stroke-width: 1; }}
svg .axis {{ stroke: {MUTED}; stroke-width: 1; }}
svg .diag {{ stroke: {DIAG}; stroke-width: 1.5; stroke-dasharray: 5 4; }}
svg .axis-title {{ fill: {FG}; font-size: 13px; font-weight: 600; }}
svg .tick {{ fill: {MUTED}; font-size: 12px; }}
svg .gap {{ stroke-width: 3; }}
svg .ci {{ stroke: {CI}; stroke-width: 1.5; }}
svg .curve {{ fill: none; stroke: {MUTED}; stroke-width: 1.5;
              stroke-linejoin: round; }}
svg .pt {{ stroke: {BG}; stroke-width: 1.5; }}
svg .bar {{ fill: {BAR}; }}
svg .bar-label {{ fill: {FG}; font-size: 12px; }}
.underconfident {{ stroke: {UNDER}; fill: {UNDER}; }}
.overconfident {{ stroke: {OVER}; fill: {OVER}; }}
.calibrated {{ stroke: {EXACT}; fill: {EXACT}; }}
p.legend span {{ margin-right: 18px; font-size: 0.9rem; }}
p.legend .swatch {{ display: inline-block; width: 12px; height: 12px;
                    border-radius: 50%; margin-right: 6px;
                    vertical-align: middle; }}
table {{ border-collapse: collapse; margin: 16px 0; font-size: 0.9rem; }}
caption {{ text-align: left; color: {MUTED}; padding-bottom: 6px; }}
th, td {{ border: 1px solid {MUTED}; padding: 4px 10px; text-align: right; }}
th:first-child, td:first-child {{ text-align: left; }}
td.underconfident, td.overconfident, td.calibrated {{ font-weight: 600; }}
ol.laws li {{ color: {MUTED}; font-size: 0.85rem; margin-bottom: 4px; }}
footer {{ color: {MUTED}; font-size: 0.8rem; margin-top: 16px; }}
"""


def _cell(value, fmt="{:.4f}"):
    return "—" if value is None else fmt.format(value)


def render(env: dict, title: str) -> str:
    parts = [
        "<!DOCTYPE html>",
        '<html lang="en">',
        "<head>",
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        f'<meta name="schema" content="{_esc(SCHEMA)}">',
        f"<title>{_esc(title)}</title>",
        f"<style>{CSS}</style>",
        "</head>",
        "<body>",
        f"<h1>{_esc(title)}</h1>",
        f'<p class="caption">{env["n_items"]} items '
        f'({env["n_positive"]} correct) in {env["bins"]} equal-width bins; '
        f'{env["n_nonempty_bins"]} bins non-empty. ECE {env["ece"]:.4f}, '
        f'MCE {env["mce"]:.4f}, Brier {env["brier"]:.4f}; worst bin '
        f'{env["worst_bin"]}; overall direction {env["direction"]}. ECE '
        f'across bin counts {", ".join(str(e["bins"]) for e in env["ece_by_bins"])}'
        f': spread {env["ece_spread"]:.4f}.</p>',
        render_svg(env),
        '<p class="legend">'
        '<span><span class="swatch underconfident"></span>underconfident'
        ' (gap &gt; 0)</span>'
        '<span><span class="swatch overconfident"></span>overconfident'
        ' (gap &lt; 0)</span>'
        '<span><span class="swatch calibrated"></span>calibrated'
        ' (gap = 0)</span></p>',
        "<table>",
        f"<caption>Table twin of the calibration curve: all {env['bins']} "
        f"bins, empty ones included.</caption>",
        "<thead>",
        "<tr><th>bin</th><th>range</th><th>n</th><th>mean confidence</th>"
        "<th>accuracy</th><th>gap</th><th>band</th><th>Wilson 95%</th>"
        "<th>interval covers diagonal</th></tr>",
        "</thead>",
        "<tbody>",
    ]
    for row in env["bin_rows"]:
        if row["n"]:
            interval = f'[{row["wilson_lo"]:.4f}, {row["wilson_hi"]:.4f}]'
            cover = "yes" if row["interval_covers_diagonal"] else "no"
            gap = f'{row["gap"]:+.4f}'
        else:
            interval, cover, gap = "—", "—", "—"
        parts.append(
            f'<tr><td>{row["bin"]}</td><td>{_esc(row["range"])}</td>'
            f'<td>{row["n"]}</td>'
            f'<td>{_cell(row["mean_confidence"])}</td>'
            f'<td>{_cell(row["accuracy"])}</td>'
            f'<td>{gap}</td>'
            f'<td class="{row["band"]}">{row["band"]}</td>'
            f'<td>{interval}</td><td>{cover}</td></tr>')
    parts.append("</tbody>")
    parts.append("</table>")
    if env["findings"]:
        parts.append('<p class="caption">Findings: '
                     + ", ".join(_esc(f) for f in env["findings"]) + "</p>")
    parts.append('<ol class="laws">')
    for law in env["laws"]:
        parts.append(f"<li>{_esc(law)}</li>")
    parts.append("</ol>")
    parts.append(f'<footer>schema {_esc(env["schema"])} · source '
                 f'{_esc(env["csv"])} · no external reference</footer>')
    parts.append("</body>")
    parts.append("</html>")
    return "\n".join(parts) + "\n"


# --- CLI ----------------------------------------------------------------------

def parse_sweep(text: str) -> list:
    counts = []
    for token in text.split(","):
        raw = token.strip()
        if not raw or not raw.isdigit() or int(raw) < 2:
            raise Violation(f"bad_sweep {token!r} (need integers >= 2)")
        value = int(raw)
        if value in counts:
            raise Violation(f"bad_sweep duplicate bin count {value}")
        counts.append(value)
    if not counts:
        raise Violation("bad_sweep empty")
    return counts


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        prog="ece_calibration_curve_html.py",
        description="Calibration curve with ECE bin sensitivity (CSV -> HTML).")
    ap.add_argument("csv_file")
    ap.add_argument("--out", default=None, help="write the HTML here")
    ap.add_argument("--results", default=None, help="write the envelope here")
    ap.add_argument("--title", default=DEFAULT_TITLE)
    ap.add_argument("--bins", type=int, default=DEFAULT_BINS,
                    help="primary equal-width bin count (default 10)")
    ap.add_argument("--sweep", default=DEFAULT_SWEEP,
                    help="comma-separated bin counts for the ECE sweep")
    ap.add_argument("--check", default=None,
                    help="compare a rendered artefact with a fresh render")
    ap.add_argument("--json", action="store_true",
                    help="print the envelope on stdout")
    args = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    try:
        if args.bins < 2:
            raise Violation(f"bad_bins {args.bins} (need >= 2)")
        sweep = parse_sweep(args.sweep)
        items = parse_csv(args.csv_file)
        env = build_envelope(items, args.csv_file, args.bins, sweep)
        page = render(env, args.title)
    except Violation as exc:
        print(f"{PREFIX}{exc}", file=sys.stderr)
        return 1
    except Gate as exc:
        print(f"{PREFIX}{exc}", file=sys.stderr)
        return 3

    if args.check:
        try:
            current = Path(args.check).read_text(encoding="utf-8")
        except OSError as exc:
            print(f"{PREFIX}io {args.check}: {exc.strerror or exc}",
                  file=sys.stderr)
            return 1
        if current == page:
            print(f"{PREFIX}check_ok {len(page.encode('utf-8'))} bytes",
                  file=sys.stderr)
            return 0
        print(f"{PREFIX}check_drift {args.check} differs from a fresh render",
              file=sys.stderr)
        return 1

    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(page, encoding="utf-8")
    elif not args.json:
        sys.stdout.write(page)
    if args.results:
        Path(args.results).parent.mkdir(parents=True, exist_ok=True)
        Path(args.results).write_text(json.dumps(env, indent=2) + "\n",
                                      encoding="utf-8")
    if args.json:
        print(json.dumps(env, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
