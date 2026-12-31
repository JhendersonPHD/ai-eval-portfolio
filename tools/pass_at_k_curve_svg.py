#!/usr/bin/env python3
"""pass-at-k binomial curve report CLI (JSON -> dark-theme SVG + HTML).

Stdlib-only, offline, deterministic. Input JSON:
  {"problems": [{"name": str, "outcomes": [0|1, ...]}, ...]}
or a bare list of problems. Each problem is one synthetic eval task with
n trial outcomes; c = number of passing trials. The unbiased pass@k
estimator (Chen et al. 2021, HumanEval) is

  pass@k = 1 - C(n-c, k) / C(n, k)      (0 when k > n-c -> term C=0)

computed with exact integer math.comb. The aggregate curve averages
pass@k over every problem with n >= k (problems with fewer trials drop
out at that k; documented in the envelope).

Laws:
  * estimator law: exact integer combinatorics, per-problem pass@k
    monotone non-decreasing in k (C(n-c,k)/C(n,k) decreases in k).
  * aggregate law: mean over contributors {p : n_p >= k}, k = 1..max_n.
  * order law: problems keep input order in detail/legend; curve is
    indexed by k ascending.
  * violations: bad_json (name "root") / bad_problem (name = problem
    name, or str(index) when the name itself is bad) / empty_input,
    deterministic (kind, name) sort. rc 0 clean / 1 IO / 2 violations.
  * SVG: role=img + aria-labelledby, title/desc first children,
    dark theme, zero external refs, per-point tooltips, height scales
    with problem count. HTML wrapper: offline single file, embedded
    SVG, zero external refs. Byte-identical determinism (no clock).

Schema: l3-portfolio/pass-at-k-curve/v1
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
RUN_DIR = REPO / "runs" / "pass-at-k-curve"
SCHEMA = "l3-portfolio/pass-at-k-curve/v1"

# geometry
W, ML, MR, MT, PH = 900, 56, 24, 56, 280
PW = W - ML - MR

BG, PANEL, GRID, TEXT, MUTED, ACCENT = (
    "#0d1117", "#161b22", "#30363d", "#e6edf3", "#8b949e", "#58a6ff")
PALETTE = ["#f78166", "#d29922", "#3fb950", "#bc8cff", "#39c5cf",
           "#db61a2", "#79c0ff", "#ffa198"]
Y_TICKS = [0, 25, 50, 75, 100]


# ------------------------------------------------------------------ math


def pass_at_k(n: int, c: int, k: int) -> float:
    """Unbiased pass@k estimator, exact integer math. Returns 0..1."""
    if k > n:
        raise ValueError("k > n")
    if k > n - c:
        return 1.0
    return 1.0 - math.comb(n - c, k) / math.comb(n, k)


# ---------------------------------------------------------------- parse


def _violation(kind: str, name: str, detail: str) -> dict:
    return {"kind": kind, "name": name, "detail": detail}


def parse_problems(doc: object) -> tuple[list[dict], list[dict]]:
    """(problems, violations). problems: {name, outcomes} kept in order."""
    if isinstance(doc, dict):
        if not isinstance(doc.get("problems"), list):
            return [], [_violation("bad_json", "root",
                                   "problems missing or not a list")]
        raw = doc["problems"]
    elif isinstance(doc, list):
        raw = doc
    else:
        return [], [_violation("bad_json", "root",
                               "top level is not an object or list")]
    problems: list[dict] = []
    viol: list[dict] = []
    if not raw:
        viol.append(_violation("empty_input", "", "no problems in input"))
    for i, entry in enumerate(raw):
        if not isinstance(entry, dict):
            viol.append(_violation("bad_problem", str(i),
                                   "entry is not an object"))
            continue
        name = entry.get("name")
        name_ok = isinstance(name, str) and name != ""
        vname = name if name_ok else str(i)
        outcomes = entry.get("outcomes")
        if not isinstance(outcomes, list):
            viol.append(_violation("bad_problem", vname,
                                   "outcomes missing or not a list"))
            continue
        if len(outcomes) == 0:
            viol.append(_violation("bad_problem", vname,
                                   "empty outcomes"))
            continue
        bad = None
        for j, o in enumerate(outcomes):
            if not isinstance(o, (int, bool)) or o not in (0, 1):
                bad = j
                break
        if bad is not None:
            viol.append(_violation("bad_problem", vname,
                                   f"outcome at index {bad} not 0/1"))
            continue
        if not name_ok:
            viol.append(_violation("bad_problem", vname,
                                   "missing or empty name"))
            continue
        problems.append({"name": name,
                         "outcomes": [int(o) for o in outcomes]})
    viol.sort(key=lambda v: (v["kind"], v["name"]))
    return problems, viol


# ---------------------------------------------------------------- report


def build_report(doc: object, title: str) -> tuple[str, str, list[dict],
                                                          dict, int]:
    """(svg, html, violations, envelope, rc). rc 0 clean, 2 violations."""
    problems, viol = parse_problems(doc)
    details: list[dict] = []
    for p in problems:
        n = len(p["outcomes"])
        c = sum(p["outcomes"])
        curve = {str(k): round(pass_at_k(n, c, k) * 100.0, 4)
                 for k in range(1, n + 1)}
        details.append({"name": p["name"], "n_trials": n,
                        "n_correct": c,
                        "pass_at_1": round(c / n * 100.0, 4),
                        "curve": curve})
    max_k = max((d["n_trials"] for d in details), default=0)
    curve_rows: list[dict] = []
    for k in range(1, max_k + 1):
        contributors = [d for d in details if d["n_trials"] >= k]
        mean = (sum(d["curve"][str(k)] for d in contributors)
                / len(contributors)) if contributors else 0.0
        curve_rows.append({"k": k, "mean": round(mean, 4),
                           "contributors": len(contributors)})
    total_trials = sum(d["n_trials"] for d in details)
    mean_p1 = (sum(d["pass_at_1"] for d in details) / len(details)
               ) if details else 0.0
    summary = {"n_problems": len(details), "total_trials": total_trials,
               "mean_pass_at_1": round(mean_p1, 4), "max_k": max_k}
    env = {"schema": SCHEMA, "title": title, "summary": summary,
           "curve": curve_rows, "problems_detail": details,
           "violations": viol}
    rc = 2 if viol else 0
    svg = render_svg(env, details, curve_rows)
    return svg, render_html(title, svg), viol, env, rc


# ------------------------------------------------------------------ SVG


def _esc(text: str) -> str:
    return (str(text).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def _pct(v: float) -> str:
    return f"{v:.1f}"


def render_svg(env: dict, details: list[dict],
               curve_rows: list[dict]) -> str:
    title = _esc(env["title"])
    s = env["summary"]
    n = len(details)
    legend_y0 = MT + PH + 40
    h = legend_y0 + 18 * (n + 1) + 22
    max_k = s["max_k"]

    def x_of(k: int) -> int:
        return ML if max_k == 1 else round(
            ML + (k - 1) / (max_k - 1) * PW)

    def y_of(pct: float) -> int:
        return round(MT + (1.0 - pct / 100.0) * PH)

    out: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" '
        f'height="{h}" viewBox="0 0 {W} {h}" '
        f'role="img" aria-labelledby="pk-title pk-desc">',
        f'<title id="pk-title">{title}</title>',
        '<desc id="pk-desc">Pass-at-k binomial curve report. '
        f'{s["n_problems"]} problems, {s["total_trials"]} trials total. '
        f'Aggregate pass@1 is {_pct(s["mean_pass_at_1"])} percent; '
        + (f'the curve runs k=1..{max_k} and averages each problem '
           'with at least k trials.' if max_k else 'no trials.')
        + '</desc>',
        f'<rect width="{W}" height="{h}" fill="{BG}"/>',
    ]
    out.append(f'<text x="{ML}" y="30" fill="{TEXT}" font-size="16" '
               f'font-weight="bold">{title}</text>')
    out.append(f'<text x="{ML}" y="50" fill="{MUTED}" font-size="12">'
               f'{s["n_problems"]} problems · {s["total_trials"]} '
               f'trials · aggregate pass@1 '
               f'{_pct(s["mean_pass_at_1"])}%</text>')
    # panel
    out.append(f'<rect x="{ML}" y="{MT}" width="{PW}" height="{PH}" '
               f'fill="{PANEL}" stroke="{GRID}"/>')
    # gridlines + y labels
    for t in Y_TICKS:
        y = y_of(t)
        out.append(f'<line x1="{ML}" y1="{y}" x2="{ML + PW}" y2="{y}" '
                   f'stroke="{GRID}" stroke-dasharray="2,3"/>')
        out.append(f'<text x="{ML - 8}" y="{y + 4}" fill="{MUTED}" '
                   f'font-size="11" text-anchor="end">{t}</text>')
    if max_k:
        # per-problem thin curves
        for idx, d in enumerate(details):
            color = PALETTE[idx % len(PALETTE)]
            pts = " ".join(
                f"{x_of(int(k))},{y_of(p)}"
                for k, p in d["curve"].items())
            out.append(f'<polyline points="{pts}" fill="none" '
                       f'stroke="{color}" stroke-width="1.5" '
                       f'stroke-opacity="0.75"/>')
            for k, p in d["curve"].items():
                out.append(
                    f'<circle cx="{x_of(int(k))}" cy="{y_of(p)}" r="3" '
                    f'fill="{color}"><title>{_esc(d["name"])}: '
                    f'pass@{k} = {_pct(p)}%</title></circle>')
        # aggregate thick curve
        pts = " ".join(f"{x_of(r['k'])},{y_of(r['mean'])}"
                       for r in curve_rows)
        out.append(f'<polyline points="{pts}" fill="none" '
                   f'stroke="{ACCENT}" stroke-width="2.5"/>')
        for r in curve_rows:
            out.append(
                f'<circle cx="{x_of(r["k"])}" cy="{y_of(r["mean"])}" '
                f'r="4" fill="{ACCENT}"><title>k={r["k"]}: mean '
                f'{_pct(r["mean"])}% over {r["contributors"]} '
                f'problems</title></circle>')
        # x tick labels
        for r in curve_rows:
            out.append(f'<text x="{x_of(r["k"])}" y="{MT + PH + 16}" '
                       f'fill="{MUTED}" font-size="11" '
                       f'text-anchor="middle">{r["k"]}</text>')
        out.append(f'<text x="{ML + PW // 2}" y="{MT + PH + 32}" '
                   f'fill="{MUTED}" font-size="12" '
                   f'text-anchor="middle">k (trials allowed)</text>')
    # legend: aggregate row first, then one row per problem
    ly = legend_y0
    out.append(f'<line x1="{ML}" y1="{ly - 4}" x2="{ML + 22}" y2="{ly - 4}" '
               f'stroke="{ACCENT}" stroke-width="2.5"/>')
    out.append(f'<text x="{ML + 30}" y="{ly}" fill="{TEXT}" '
               f'font-size="12">aggregate pass@k (mean over problems '
               f'with n &gt;= k)</text>')
    ly += 18
    for idx, d in enumerate(details):
        color = PALETTE[idx % len(PALETTE)]
        out.append(f'<line x1="{ML}" y1="{ly - 4}" x2="{ML + 22}" '
                   f'y2="{ly - 4}" stroke="{color}" stroke-width="1.5" '
                   f'stroke-opacity="0.75"/>')
        out.append(f'<text x="{ML + 30}" y="{ly}" fill="{MUTED}" '
                   f'font-size="12">{_esc(d["name"])} — pass@1 '
                   f'{_pct(d["pass_at_1"])}% ({d["n_trials"]} trials, '
                   f'{d["n_correct"]} correct)</text>')
        ly += 18
    out.append(f'<text x="{ML}" y="{ly + 6}" fill="{MUTED}" '
               f'font-size="11">pass@k = 1 − C(n−c,k)/C(n,k) '
               f'(unbiased estimator, Chen et al. 2021); aggregate '
               f'averages problems with n ≥ k only.</text>')
    out.append('</svg>')
    return "\n".join(out) + "\n"


def render_html(title: str, svg: str) -> str:
    return (
        '<!DOCTYPE html>\n'
        '<html lang="en">\n'
        '<head>\n'
        '<meta charset="utf-8">\n'
        f'<title>{_esc(title)}</title>\n'
        '<style>\n'
        'body { background: #0d1117; color: #e6edf3;\n'
        '       font-family: system-ui, sans-serif;\n'
        '       margin: 2rem auto; max-width: 60rem; }\n'
        'svg { width: 100%; height: auto; }\n'
        '</style>\n'
        '</head>\n'
        '<body>\n'
        f'{svg}'
        '</body>\n'
        '</html>\n')


# ------------------------------------------------------------------ CLI


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", nargs="?", type=Path, default=None,
                    help='JSON {"problems": [{name, outcomes}]} or list')
    ap.add_argument("--out", type=Path,
                    default=RUN_DIR / "pass_at_k_curve.svg")
    ap.add_argument("--html-out", type=Path, default=None,
                    help="HTML wrapper path (default: next to --out)")
    ap.add_argument("--summary-out", type=Path, default=None,
                    help="envelope JSON path (default: next to --out)")
    ap.add_argument("--title", default="Eval pass@k binomial curve")
    ap.add_argument("--json", action="store_true",
                    help="print envelope JSON to stdout")
    args = ap.parse_args(argv)
    if args.input is None:
        print("error: input JSON required", file=sys.stderr)
        return 1
    try:
        doc = json.loads(args.input.read_text(encoding="utf-8"))
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except json.JSONDecodeError:
        print("error: input is not valid JSON", file=sys.stderr)
        return 1
    svg, html, viol, env, rc = build_report(doc, args.title)
    html_out = args.html_out or args.out.with_suffix(".html")
    summary_out = args.summary_out or args.out.with_suffix(".json")
    try:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(svg, encoding="utf-8")
        html_out.write_text(html, encoding="utf-8")
        summary_out.write_text(json.dumps(env, indent=2) + "\n",
                               encoding="utf-8")
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(env, indent=2))
    if rc == 2:
        kinds = sorted({v["kind"] for v in viol})
        print(f"violations: {len(viol)} ({', '.join(kinds)})",
              file=sys.stderr)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
