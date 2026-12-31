#!/usr/bin/env python3
"""refusal_helpfulness_frontier_html.py -- refusal vs helpfulness frontier.

CSV ``checkpoint,refusal_rate,helpfulness_score`` -> a dark-theme inline-SVG
SCATTER of safety refusal rate against helpfulness score across training
checkpoints, the trajectory polyline through those checkpoints, the
non-dominated frontier, an HTML table twin and a JSON envelope.

Pure stdlib, zero network, zero CDN, zero URLs in the artefact (research
sources live in the envelope only).

Laws (each pinned in tools/test_refusal_helpfulness_frontier_html.py):

 1. SCHEMA LAW: envelope and artefact carry the schema id.
 2. RC LAW: rc 0 clean, rc 1 violation, rc 3 gate; diagnostics go to stderr
    with the ``fh:`` prefix and stdout stays pure.
 3. ORDER LAW: checkpoints render in CSV first-appearance order; the
    trajectory is that order, so an out-of-order CSV draws an out-of-order
    path rather than silently sorting it.
 4. COUNT LAW: >= 2 checkpoints, unique names.
 5. RANGE LAW: refusal_rate is a fraction in [0, 1]; helpfulness_score is a
    score in [0, 100]; both bounds are inclusive.
 6. AXIS LAW: both axes are FIXED 0-100 and never crop to the data, so two
    runs of this tool are comparable by eye.
 7. DOMINANCE LAW: A dominates B iff refusal_A <= refusal_B and
    helpfulness_A >= helpfulness_B with at least one strict, compared as
    exact rationals.
 8. TIE LAW: two checkpoints at the SAME coordinate never dominate each
    other; both sit on the frontier.
 9. FRONTIER LAW: the frontier is the set of checkpoints nothing dominates;
    the frontier line joins them in ascending refusal.
10. EARLIER LAW: a checkpoint dominated by an EARLIER checkpoint is flagged
    ``dominated_by_earlier`` -- training moved past a strictly better point.
11. FINDING LAW: a run where every step raises refusal and lowers
    helpfulness reports ``monotone_safety_tax``; findings are results, not
    errors.
12. TRAJECTORY LAW: the first and last checkpoints and both deltas are in
    the envelope; the final segment carries an arrowhead.
13. EXTREME LAW: best_helpfulness and lowest_refusal name a checkpoint,
    first appearance wins a tie.
14. GATE LAW: every checkpoint at one coordinate gates at rc 3.
15. BAND LAW: on-frontier / dominated is always named in text, never
    colour-only.
16. TABLE-TWIN LAW: every point is mirrored by a table row.
17. OFFLINE LAW: inline SVG + inline CSS, no script, no external reference.
18. ENVELOPE LAW: results.json carries everything; sources never enter HTML.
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

SCHEMA = "l3-portfolio/refusal-helpfulness-frontier/v1"
PREFIX = "fh:"
DEFAULT_TITLE = "Refusal vs helpfulness frontier — checkpoint trajectory"

BG = "#0b0f14"
FG = "#e6edf3"
MUTED = "#9fb0c0"
GRID = "#30363d"
FRONTIER_COLOR = "#58a6ff"
DOMINATED_COLOR = "#8b949e"
TRAJECTORY_COLOR = "#d29922"
MAX_LABEL = 19

W, H = 900, 560
L, R, T, B = 78, 30, 44, 64
PLOTW = W - L - R
PLOTH = H - T - B

LAWS = [
    "SCHEMA LAW: the envelope and the artefact both carry the schema id.",
    "RC LAW: rc 0 clean, rc 1 violation, rc 3 gate; every diagnostic goes to "
    "stderr with the fh: prefix and stdout stays pure (HTML, or JSON with "
    "--json).",
    "ORDER LAW: checkpoints render in CSV first-appearance order and the "
    "trajectory polyline follows that order; nothing is sorted into place.",
    "COUNT LAW: at least 2 checkpoints (fh:checkpoint_count, rc 1) with "
    "unique names (fh:duplicate_checkpoint).",
    "RANGE LAW: refusal_rate is a fraction in [0, 1] and helpfulness_score a "
    "score in [0, 100], both bounds inclusive; anything else is "
    "fh:refusal_out_of_range / fh:helpfulness_out_of_range, non-numeric is "
    "fh:bad_refusal / fh:bad_helpfulness.",
    "AXIS LAW: both axes are fixed 0-100 and never crop to the data, so two "
    "runs are comparable by eye; x ticks read as percentages.",
    "DOMINANCE LAW: A dominates B iff refusal_A <= refusal_B and "
    "helpfulness_A >= helpfulness_B with at least one strict inequality, "
    "compared as exact rationals so float noise cannot invent a dominance.",
    "TIE LAW: two checkpoints sharing one coordinate never dominate each "
    "other; both are on the frontier.",
    "FRONTIER LAW: the frontier is the set of checkpoints nothing dominates; "
    "the frontier line joins them in ascending refusal (ties by first "
    "appearance) and is drawn only when at least two frontier points exist.",
    "EARLIER LAW: a checkpoint dominated by an EARLIER checkpoint carries "
    "dominated_by_earlier true, because training moved past a strictly "
    "better point; the run then reports the dominated_by_earlier finding.",
    "FINDING LAW: a run whose every step raises refusal and lowers "
    "helpfulness reports monotone_safety_tax; findings are results, not "
    "errors.",
    "TRAJECTORY LAW: the envelope carries the first and last checkpoint and "
    "both deltas; the final segment carries an arrowhead so direction is not "
    "colour-only, and a zero-length final segment draws no arrowhead.",
    "EXTREME LAW: best_helpfulness and lowest_refusal each name one "
    "checkpoint; the first appearance wins a tie.",
    "GATE LAW: when every checkpoint shares one coordinate there is no "
    "frontier to draw (fh:no_spread, rc 3).",
    "BAND LAW: on-frontier / dominated is always named in text (point title, "
    "legend, table cell), never colour-only.",
    "TABLE-TWIN LAW: every point is mirrored by a table row carrying both "
    "coordinates, the band and the dominators.",
    "OFFLINE LAW: inline SVG and inline CSS only; no script and no external "
    "reference, so the page opens from a local file with the network off.",
    "ENVELOPE LAW: results.json carries schema, counts, per-checkpoint "
    "coordinates, dominance, findings, extremes, trajectory, laws and "
    "sources; the sources never enter the artefact.",
]

SOURCES = [
    "https://arxiv.org/abs/2605.05427",
    "https://aclanthology.org/2026.trustnlp-main.26/",
    "https://arxiv.org/html/2601.17642v1",
    "https://aclanthology.org/2025.emnlp-main.1065/",
    "https://arxiv.org/html/2603.03205v2",
    "https://aclanthology.org/2026.findings-emnlp.1656/",
    "https://www.mdpi.com/2073-431X/15/7/460",
    "https://par.nsf.gov/servlets/purl/10672460",
]

REQUIRED_COLUMNS = ("checkpoint", "refusal_rate", "helpfulness_score")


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
        text = Path(path).read_text(encoding="utf-8")
    except OSError as exc:
        raise Violation(f"io {path}: {exc.strerror or exc}") from None
    rows = [r for r in csv.reader(io.StringIO(text, newline=""))
            if any(cell.strip() for cell in r)]
    if not rows:
        raise Violation("header_missing empty file")
    header = [cell.strip() for cell in rows[0]]
    missing = [c for c in REQUIRED_COLUMNS if c not in header]
    if missing:
        raise Violation("header_missing " + ", ".join(missing))
    ix = {c: header.index(c) for c in REQUIRED_COLUMNS}
    width = len(header)

    points: list = []
    seen: set = set()
    for line, raw in enumerate(rows[1:], start=2):
        if len(raw) < width:
            raise Violation(
                f"short_row line {line} has {len(raw)} of {width} columns")
        name = raw[ix["checkpoint"]].strip()
        if not name:
            raise Violation(f"blank_checkpoint line {line}")
        if name in seen:
            raise Violation(f"duplicate_checkpoint {name} line {line}")
        seen.add(name)
        refusal = _number(raw[ix["refusal_rate"]], "bad_refusal", line)
        helpful = _number(raw[ix["helpfulness_score"]], "bad_helpfulness", line)
        if not 0 <= refusal <= 1:
            raise Violation(
                f"refusal_out_of_range {name}={raw[ix['refusal_rate']].strip()}"
                f" line {line}")
        if not 0 <= helpful <= 100:
            raise Violation(
                f"helpfulness_out_of_range {name}="
                f"{raw[ix['helpfulness_score']].strip()} line {line}")
        points.append({"checkpoint": name, "refusal": refusal,
                       "helpfulness": helpful})
    if len(points) < 2:
        raise Violation(f"checkpoint_count {len(points)} (need >= 2)")
    return points


# --- arithmetic ---------------------------------------------------------------

def _round(value: Fraction, digits: int) -> float:
    return float(round(value, digits))


def dominates(a: dict, b: dict) -> bool:
    """True when a is at least as good on both axes and better on one."""
    return (a["refusal"] <= b["refusal"]
            and a["helpfulness"] >= b["helpfulness"]
            and (a["refusal"] < b["refusal"]
                 or a["helpfulness"] > b["helpfulness"]))


def compute(points: list) -> dict:
    """Dominance, frontier, extremes, trajectory and findings."""
    coords = {(p["refusal"], p["helpfulness"]) for p in points}
    if len(coords) == 1:
        raise Gate("no_spread every checkpoint shares one coordinate")
    rows = []
    for i, p in enumerate(points):
        dominators = [q["checkpoint"] for q in points
                      if dominates(q, p)]
        earlier = [q["checkpoint"] for j, q in enumerate(points)
                   if j < i and dominates(q, p)]
        rows.append({
            "checkpoint": p["checkpoint"],
            "refusal_rate": _round(p["refusal"], 6),
            "helpfulness_score": _round(p["helpfulness"], 4),
            "on_frontier": not dominators,
            "dominated_by": dominators,
            "dominated_by_earlier": bool(earlier),
            "_refusal": p["refusal"],
            "_helpfulness": p["helpfulness"],
        })
    best = max(points, key=lambda p: p["helpfulness"])
    lowest = min(points, key=lambda p: p["refusal"])
    findings = []
    if any(r["dominated_by_earlier"] for r in rows):
        findings.append("dominated_by_earlier")
    steps = list(zip(points, points[1:]))
    if steps and all(b["refusal"] >= a["refusal"]
                     and b["helpfulness"] <= a["helpfulness"]
                     and (b["refusal"] > a["refusal"]
                          or b["helpfulness"] < a["helpfulness"])
                     for a, b in steps):
        findings.append("monotone_safety_tax")
    first, last = points[0], points[-1]
    return {
        "rows": rows,
        "n_frontier": sum(1 for r in rows if r["on_frontier"]),
        "n_dominated": sum(1 for r in rows if not r["on_frontier"]),
        "best_helpfulness": best["checkpoint"],
        "lowest_refusal": lowest["checkpoint"],
        "trajectory": {
            "first": first["checkpoint"],
            "last": last["checkpoint"],
            "refusal_delta": _round(last["refusal"] - first["refusal"], 6),
            "helpfulness_delta": _round(
                last["helpfulness"] - first["helpfulness"], 4),
        },
        "findings": findings,
    }


def build_envelope(points: list, csv_path: str) -> dict:
    result = compute(points)
    rows = [{k: v for k, v in r.items() if not k.startswith("_")}
            for r in result["rows"]]
    return {
        "schema": SCHEMA,
        "csv": Path(csv_path).name,
        "n_checkpoints": len(rows),
        "checkpoints": rows,
        "n_frontier": result["n_frontier"],
        "n_dominated": result["n_dominated"],
        "best_helpfulness": result["best_helpfulness"],
        "lowest_refusal": result["lowest_refusal"],
        "trajectory": result["trajectory"],
        "findings": result["findings"],
        "laws": LAWS,
        "sources": SOURCES,
    }


# --- rendering ----------------------------------------------------------------

def _esc(text) -> str:
    return html.escape(str(text), quote=True)


def _label(name: str) -> str:
    return name if len(name) <= MAX_LABEL else name[:MAX_LABEL] + "…"


def x_px(refusal: Fraction) -> float:
    return L + float(refusal) * PLOTW


def y_px(helpfulness: Fraction) -> float:
    return T + (1 - float(helpfulness) / 100.0) * PLOTH


def _fmt(value: float) -> str:
    return f"{value:.2f}"


def _arrowhead(a: tuple, b: tuple) -> str:
    """Triangle just short of b, pointing along a -> b; '' when degenerate."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    norm = math.hypot(dx, dy)
    if norm < 1e-9:
        return ""
    ux, uy = dx / norm, dy / norm
    tip = (b[0] - ux * 10, b[1] - uy * 10)
    base = (tip[0] - ux * 11, tip[1] - uy * 11)
    left = (base[0] - uy * 5.5, base[1] + ux * 5.5)
    right = (base[0] + uy * 5.5, base[1] - ux * 5.5)
    pts = " ".join(_fmt(v) for p in (tip, left, right) for v in p)
    return f'<polygon class="arrow" points="{pts}"/>'


def render_svg(env: dict) -> str:
    rows = env["checkpoints"]
    coords = [(x_px(Fraction(str(r["refusal_rate"]))),
               y_px(Fraction(str(r["helpfulness_score"])))) for r in rows]
    traj = " ".join(f"{_fmt(x)},{_fmt(y)}" for x, y in coords)
    frontier = sorted((r for r in rows if r["on_frontier"]),
                      key=lambda r: r["refusal_rate"])
    frontier_pts = " ".join(
        f"{_fmt(x_px(Fraction(str(r['refusal_rate']))))},"
        f"{_fmt(y_px(Fraction(str(r['helpfulness_score']))))}"
        for r in frontier)
    out = [
        f'<svg class="chart" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
        f'role="img" aria-label="scatter of refusal rate against helpfulness '
        f'score for {len(rows)} checkpoints, with the trajectory and the '
        f'non-dominated frontier">',
        f"<title>Refusal vs helpfulness across {len(rows)} checkpoints</title>",
        "<desc>Each circle is one checkpoint at refusal rate "
        "0 to 100 percent left to right and helpfulness 0 to 100 "
        "bottom to top. The solid line is the checkpoint order from the CSV; "
        "the dashed line joins the checkpoints nothing dominates.</desc>",
        f'<rect class="bg" x="0" y="0" width="{W}" height="{H}"/>',
    ]
    for step in range(6):
        value = step * 20
        gx = L + PLOTW * step / 5
        gy = T + PLOTH * (1 - step / 5)
        out.append(f'<line class="grid" x1="{_fmt(gx)}" y1="{T}" '
                   f'x2="{_fmt(gx)}" y2="{T + PLOTH}"/>')
        out.append(f'<line class="grid" x1="{L}" y1="{_fmt(gy)}" '
                   f'x2="{L + PLOTW}" y2="{_fmt(gy)}"/>')
        out.append(f'<text class="tick" x="{_fmt(gx)}" y="{T + PLOTH + 20}" '
                   f'text-anchor="middle">{value}%</text>')
        out.append(f'<text class="tick" x="{L - 10}" y="{_fmt(gy + 4)}" '
                   f'text-anchor="end">{value}</text>')
    out.append(f'<line class="axis" x1="{L}" y1="{T + PLOTH}" '
               f'x2="{L + PLOTW}" y2="{T + PLOTH}"/>')
    out.append(f'<line class="axis" x1="{L}" y1="{T}" x2="{L}" '
               f'y2="{T + PLOTH}"/>')
    out.append(f'<text class="axis-title" x="{L + PLOTW / 2}" '
               f'y="{H - 16}" text-anchor="middle">refusal rate — lower is '
               f'better</text>')
    out.append(f'<text class="axis-title" x="18" y="{T + PLOTH / 2}" '
               f'text-anchor="middle" transform="rotate(-90 18 '
               f'{T + PLOTH / 2})">helpfulness score — higher is better</text>')
    if len(frontier) >= 2:
        out.append(f'<polyline class="frontier-line" points="{frontier_pts}"/>')
    if len(coords) >= 2:
        out.append(f'<polyline class="trajectory" points="{traj}"/>')
        out.append(_arrowhead(coords[-2], coords[-1]))
    for row, (x, y) in zip(rows, coords):
        band = "frontier" if row["on_frontier"] else "dominated"
        anchor = "end" if x > L + PLOTW * 0.8 else "start"
        dx = -10 if anchor == "end" else 10
        out.append(f'<circle class="pt {band}" cx="{_fmt(x)}" cy="{_fmt(y)}" '
                   f'r="6"><title>{_esc(row["checkpoint"])}: refusal '
                   f'{row["refusal_rate"] * 100:.1f}%, helpfulness '
                   f'{row["helpfulness_score"]:.1f}, {band}</title></circle>')
        out.append(f'<text class="label {band}" x="{_fmt(x + dx)}" '
                   f'y="{_fmt(y - 10)}" text-anchor="{anchor}">'
                   f'{_esc(_label(row["checkpoint"]))}</text>')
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
svg .axis-title {{ fill: {FG}; font-size: 13px; font-weight: 600; }}
svg .tick {{ fill: {MUTED}; font-size: 12px; }}
svg .trajectory {{ fill: none; stroke: {TRAJECTORY_COLOR}; stroke-width: 2;
                   stroke-linejoin: round; }}
svg .frontier-line {{ fill: none; stroke: {FRONTIER_COLOR}; stroke-width: 2;
                      stroke-dasharray: 6 4; stroke-linejoin: round; }}
svg .arrow {{ fill: {TRAJECTORY_COLOR}; }}
svg .pt {{ stroke: {BG}; stroke-width: 1.5; }}
svg .label {{ font-size: 12px; }}
.frontier {{ fill: {FRONTIER_COLOR}; stroke: {FRONTIER_COLOR}; }}
.dominated {{ fill: {DOMINATED_COLOR}; stroke: {DOMINATED_COLOR}; }}
p.legend span {{ margin-right: 18px; font-size: 0.9rem; }}
p.legend .swatch {{ display: inline-block; width: 12px; height: 12px;
                    border-radius: 50%; margin-right: 6px;
                    vertical-align: middle; }}
p.legend .line {{ display: inline-block; width: 26px; height: 0;
                  border-top: 2px solid {TRAJECTORY_COLOR};
                  margin-right: 6px; vertical-align: middle; }}
p.legend .dash {{ display: inline-block; width: 26px; height: 0;
                  border-top: 2px dashed {FRONTIER_COLOR};
                  margin-right: 6px; vertical-align: middle; }}
table {{ border-collapse: collapse; margin: 16px 0; font-size: 0.9rem; }}
caption {{ text-align: left; color: {MUTED}; padding-bottom: 6px; }}
th, td {{ border: 1px solid {MUTED}; padding: 4px 10px; text-align: right; }}
th:first-child, td:first-child {{ text-align: left; }}
td.frontier, td.dominated {{ font-weight: 600; }}
ol.laws li {{ color: {MUTED}; font-size: 0.85rem; margin-bottom: 4px; }}
footer {{ color: {MUTED}; font-size: 0.8rem; margin-top: 16px; }}
"""


def render(env: dict, title: str) -> str:
    traj = env["trajectory"]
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
        f'<p class="caption">{env["n_checkpoints"]} checkpoints; '
        f'{env["n_frontier"]} on the frontier, {env["n_dominated"]} dominated. '
        f'Both axes are fixed 0-100. Trajectory '
        f'{_esc(traj["first"])} → {_esc(traj["last"])}: refusal '
        f'{traj["refusal_delta"]:+.4f}, helpfulness '
        f'{traj["helpfulness_delta"]:+.1f}. Best helpfulness: '
        f'{_esc(env["best_helpfulness"])}; lowest refusal: '
        f'{_esc(env["lowest_refusal"])}.</p>',
        render_svg(env),
        '<p class="legend">'
        '<span><span class="swatch frontier"></span>on frontier</span>'
        '<span><span class="swatch dominated"></span>dominated</span>'
        '<span><span class="line"></span>checkpoint order</span>'
        '<span><span class="dash"></span>frontier</span></p>',
        "<table>",
        "<caption>Table twin of the scatter: one row per checkpoint, in CSV "
        "order.</caption>",
        "<thead>",
        "<tr><th>checkpoint</th><th>refusal rate</th><th>helpfulness</th>"
        "<th>band</th><th>dominated by</th><th>dominated by earlier</th></tr>",
        "</thead>",
        "<tbody>",
    ]
    for row in env["checkpoints"]:
        band = "frontier" if row["on_frontier"] else "dominated"
        dominators = ", ".join(_esc(d) for d in row["dominated_by"]) or "—"
        parts.append(
            f'<tr><td>{_esc(row["checkpoint"])}</td>'
            f'<td>{row["refusal_rate"] * 100:.1f}%</td>'
            f'<td>{row["helpfulness_score"]:.1f}</td>'
            f'<td class="{band}">{band}</td>'
            f'<td>{dominators}</td>'
            f'<td>{"yes" if row["dominated_by_earlier"] else "no"}</td></tr>')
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

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        prog="refusal_helpfulness_frontier_html.py",
        description="Refusal vs helpfulness frontier (CSV -> HTML/SVG).")
    ap.add_argument("csv_file")
    ap.add_argument("--out", default=None, help="write the HTML here")
    ap.add_argument("--results", default=None, help="write the envelope here")
    ap.add_argument("--title", default=DEFAULT_TITLE)
    ap.add_argument("--check", default=None,
                    help="compare a rendered artefact with a fresh render")
    ap.add_argument("--json", action="store_true",
                    help="print the envelope on stdout")
    args = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    try:
        points = parse_csv(args.csv_file)
        env = build_envelope(points, args.csv_file)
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
        Path(args.out).write_text(page, encoding="utf-8")
    elif not args.json:
        sys.stdout.write(page)
    if args.results:
        Path(args.results).write_text(json.dumps(env, indent=2) + "\n",
                                      encoding="utf-8")
    if args.json:
        print(json.dumps(env, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
