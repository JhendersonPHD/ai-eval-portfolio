#!/usr/bin/env python3
"""Eval-cost Pareto frontier chart card (JSONL -> HTML). Wave 265, wt4_cua_grounding_v2.

Pure-stdlib CLI. Reads JSONL where each line is one synthetic eval
run: ``{"run": ..., "model": ..., "accuracy": ..., "cost_per_1k": ...}``
(accuracy in [0,1], cost_per_1k >= 0 USD per 1k tasks). Computes the
Pareto frontier under the dominance law: p dominates q iff
acc_p >= acc_q AND cost_p <= cost_q AND (acc_p > acc_q OR cost_p <
cost_q) — exact Fractions. The frontier (non-dominated set) is drawn
as an inline-SVG polyline over the scatter of all runs, with
frontier points enlarged + labelled and dominated points greyed.
Table twin mirrors the chart (caption, scope=col headers, scope=row
per run, FRONTIER summary row).

Best-run law: max accuracy, tie-break min cost_per_1k then run id.

Findings (advisory): ``single_run`` (1 record), ``all_pareto`` (every
record non-dominated, n > 1), ``flat_accuracy`` (all accuracies equal,
n > 1).

Gate: ``--min-frontier`` (default 5) — frontier smaller than it is a
strict breach.

rc: 0 PASS / 1 advisory (findings only) / 2 structural (bad_* codes) /
3 gate breach / 4 breach + ``--fail-on-verdict``.

Report line:
``pcf: rc=N verdict=PASS|FAIL runs=N frontier=M best=RUN/MODEL acc=X cost=Y``

Determinism: utf-8-sig BOM, no timestamps, record-order invariant
(runs sorted by (cost, accuracy, run) before rendering); the
``html_sha256`` stat pins the card body with the placeholder blanked.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from fractions import Fraction
from pathlib import Path

PREFIX = "pcf"
MAX_RECORDS = 400

SVG_W, SVG_H = 640, 420
ML, MR, MT, MB = 64, 16, 24, 48
PW = SVG_W - ML - MR   # 560 plot width
PH = SVG_H - MT - MB   # 348 plot height
BOTTOM = MT + PH       # 372
RIGHT = ML + PW        # 624
FRONTIER_COLOR = "#059669"
DOMINATED_COLOR = "#94a3b8"


class Structural(Exception):
    """A bad_* structural defect; rc 2."""

    def __init__(self, code: str, detail: str = "") -> None:
        super().__init__(f"{code}: {detail}" if detail else code)
        self.code = code
        self.detail = detail


def _dec(x: Fraction, places: int = 4) -> str:
    """HALF-UP fixed-point display of a non-negative Fraction."""
    q = Fraction(10) ** places
    v = x * q + Fraction(1, 2)
    n = v.numerator // v.denominator  # floor; v >= 0
    s = str(n).rjust(places + 1, "0")
    if places:
        return f"{s[:-places]}.{s[-places:]}"
    return s


def _cost_disp(x: Fraction) -> str:
    return str(x.numerator) if x.denominator == 1 else _dec(x)


def _frac(text: str) -> Fraction:
    return Fraction(text.strip())


def load_runs(path: Path) -> list[dict]:
    try:
        raw = path.read_text(encoding="utf-8-sig")
    except OSError:
        raise Structural("bad_name", str(path))
    runs: list[dict] = []
    seen: set[str] = set()
    for lineno, line in enumerate(raw.splitlines(), start=1):
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            raise Structural("bad_json", f"line {lineno}")
        if not isinstance(rec, dict):
            raise Structural("bad_record", f"line {lineno}")
        run = rec.get("run")
        if not isinstance(run, str) or not run.strip():
            raise Structural("bad_run_id", f"line {lineno}")
        run = run.strip()
        if run in seen:
            raise Structural("bad_run_id", f"line {lineno} duplicate {run}")
        seen.add(run)
        model = rec.get("model")
        if not isinstance(model, str) or not model.strip():
            raise Structural("bad_model", f"line {lineno}")
        try:
            accuracy = _frac(str(rec.get("accuracy")))
        except (ValueError, ZeroDivisionError, TypeError):
            raise Structural("bad_accuracy", f"line {lineno}")
        if not (Fraction(0) <= accuracy <= Fraction(1)):
            raise Structural("bad_accuracy", f"line {lineno}")
        try:
            cost = _frac(str(rec.get("cost_per_1k")))
        except (ValueError, ZeroDivisionError, TypeError):
            raise Structural("bad_cost", f"line {lineno}")
        if cost < 0:
            raise Structural("bad_cost", f"line {lineno}")
        runs.append(
            {
                "run": run,
                "model": model.strip(),
                "accuracy": accuracy,
                "cost_per_1k": cost,
            }
        )
    if not runs:
        raise Structural("bad_rows")
    if len(runs) > MAX_RECORDS:
        raise Structural("bad_max_records", str(len(runs)))
    return runs


def dominates(p: dict, q: dict) -> bool:
    return (
        p["accuracy"] >= q["accuracy"]
        and p["cost_per_1k"] <= q["cost_per_1k"]
        and (p["accuracy"] > q["accuracy"] or p["cost_per_1k"] < q["cost_per_1k"])
    )


def analyze(runs: list[dict]) -> tuple[list[dict], list[str], list[dict], dict]:
    ordered = sorted(runs, key=lambda r: (r["cost_per_1k"], r["accuracy"], r["run"]))
    frontier = [r for r in ordered if not any(dominates(o, r) for o in ordered)]
    findings: list[str] = []
    if len(ordered) == 1:
        findings.append("single_run")
    if len(ordered) > 1 and len(frontier) == len(ordered):
        findings.append("all_pareto")
    if len(ordered) > 1 and len({r["accuracy"] for r in ordered}) == 1:
        findings.append("flat_accuracy")
    best = min(ordered, key=lambda r: (-r["accuracy"], r["cost_per_1k"], r["run"]))
    return ordered, sorted(findings), frontier, dict(best)


def render_svg(ordered: list[dict], frontier: list[dict]) -> str:
    max_cost = max(r["cost_per_1k"] for r in ordered)
    frontier_ids = {r["run"] for r in frontier}

    def px(cost: Fraction) -> float:
        return ML + (PW * cost / max_cost) if max_cost > 0 else ML + PW / 2.0

    def py(acc: Fraction) -> float:
        return BOTTOM - PH * acc

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{SVG_W}" height="{SVG_H}" '
        f'viewBox="0 0 {SVG_W} {SVG_H}" role="img" aria-labelledby="pcf-t pcf-d">',
        '<title id="pcf-t">Accuracy versus cost per 1k tasks by eval run</title>',
        '<desc id="pcf-d">Zero-CDN scatter diagram: accuracy (vertical, 0 to 1) '
        "against USD per 1k tasks (horizontal). Pareto-frontier runs are green "
        "labelled points joined by a frontier line; dominated runs are grey.</desc>",
        f'<line x1="{ML}" y1="{BOTTOM}" x2="{RIGHT}" y2="{BOTTOM}" '
        'stroke="#334155" stroke-width="1"/>',
        f'<line x1="{ML}" y1="{MT}" x2="{ML}" y2="{BOTTOM}" '
        'stroke="#334155" stroke-width="1"/>',
    ]
    for frac, lab in (
        (Fraction(0), "0"),
        (Fraction(1, 4), ".25"),
        (Fraction(1, 2), ".50"),
        (Fraction(3, 4), ".75"),
        (Fraction(1), "1"),
    ):
        y = py(frac)
        parts.append(
            f'<line x1="{ML - 4}" y1="{y:.1f}" x2="{ML}" y2="{y:.1f}" stroke="#334155"/>'
        )
        parts.append(
            f'<text x="{ML - 8}" y="{y + 3:.1f}" text-anchor="end" font-size="9" '
            f'fill="#334155">{lab}</text>'
        )
    for tick in (Fraction(0), max_cost):
        x = px(tick)
        parts.append(
            f'<line x1="{x:.1f}" y1="{BOTTOM}" x2="{x:.1f}" y2="{BOTTOM + 4}" '
            'stroke="#334155"/>'
        )
        parts.append(
            f'<text x="{x:.1f}" y="{BOTTOM + 16}" text-anchor="middle" '
            f'font-size="9" fill="#334155">{_cost_disp(tick)}</text>'
        )
    mid_x = (ML + RIGHT) / 2.0
    mid_y = (MT + BOTTOM) / 2.0
    parts.append(
        f'<text x="{mid_x:.1f}" y="{SVG_H - 8}" text-anchor="middle" font-size="10" '
        'fill="#0f172a">USD per 1k tasks</text>'
    )
    parts.append(
        f'<text x="12" y="{mid_y:.1f}" text-anchor="middle" font-size="10" '
        'fill="#0f172a" transform="rotate(-90 12 '
        f'{mid_y:.1f})">accuracy</text>'
    )
    if len(frontier) > 1:
        poly = " ".join(
            f"{px(r['cost_per_1k']):.1f},{py(r['accuracy']):.1f}" for r in frontier
        )
        parts.append(
            f'<polyline points="{poly}" fill="none" stroke="{FRONTIER_COLOR}" '
            'stroke-width="2"/>'
        )
    for r in ordered:
        x, y = px(r["cost_per_1k"]), py(r["accuracy"])
        if r["run"] in frontier_ids:
            parts.append(
                f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4.5" fill="{FRONTIER_COLOR}"/>'
            )
            parts.append(
                f'<text x="{x + 6:.1f}" y="{y - 6:.1f}" font-size="8" '
                f'fill="#065f46">{r["run"]}</text>'
            )
        else:
            parts.append(
                f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3" fill="{DOMINATED_COLOR}"/>'
            )
    parts.append(
        f'<rect x="{RIGHT - 118}" y="{MT + 4}" width="10" height="10" '
        f'fill="{FRONTIER_COLOR}"/>'
    )
    parts.append(
        f'<text x="{RIGHT - 104}" y="{MT + 12}" font-size="9" '
        'fill="#0f172a">Pareto frontier</text>'
    )
    parts.append(
        f'<circle cx="{RIGHT - 113}" cy="{MT + 26}" r="3" '
        f'fill="{DOMINATED_COLOR}"/>'
    )
    parts.append(
        f'<text x="{RIGHT - 104}" y="{MT + 29}" font-size="9" '
        'fill="#0f172a">dominated</text>'
    )
    parts.append("</svg>")
    return "".join(parts)


def render_table(ordered: list[dict], frontier: list[dict]) -> str:
    frontier_ids = {r["run"] for r in frontier}
    parts = [
        "<table><caption>Accuracy vs cost per 1k tasks by run</caption>",
        "<thead><tr>",
        '<th scope="col">Run</th>',
        '<th scope="col">Model</th>',
        '<th scope="col">Accuracy</th>',
        '<th scope="col">USD per 1k tasks</th>',
        '<th scope="col">On frontier</th>',
        "</tr></thead><tbody>",
    ]
    for r in ordered:
        parts.append(
            f'<tr><th scope="row">{r["run"]}</th>'
            f'<td>{r["model"]}</td>'
            f"<td>{_dec(r['accuracy'])}</td>"
            f"<td>{_cost_disp(r['cost_per_1k'])}</td>"
            f"<td>{'yes' if r['run'] in frontier_ids else 'no'}</td></tr>"
        )
    parts.append(
        f'<tr class="par"><td><strong>FRONTIER</strong></td>'
        f'<td colspan="4">{", ".join(r["run"] for r in frontier)}</td></tr>'
    )
    parts.append("</tbody></table>")
    return "".join(parts)


def render_html(
    ordered: list[dict],
    frontier: list[dict],
    findings: list[str],
    gate_passed: bool,
    min_frontier: int,
    title: str,
) -> str:
    verdict = "PASS" if gate_passed else "FAIL"
    vclass = "pass" if gate_passed else "fail"
    parts = [
        '<!doctype html><html lang="en"><head><meta charset="utf-8">',
        f"<title>{title}</title>",
        "<style>body{font-family:system-ui,sans-serif;margin:24px;color:#0f172a;background:#fff}"
        ".banner{padding:10px 14px;border-radius:8px;font-weight:600}"
        ".pass{background:#dcfce7;color:#166534}.fail{background:#fee2e2;color:#991b1b}"
        "table{border-collapse:collapse;margin-top:16px}"
        "th,td{border:1px solid #cbd5e1;padding:4px 8px;font-size:12px}"
        "td{text-align:left}th{text-align:left}"
        'tr.par td{background:#fef9c3}'
        "caption{caption-side:top;text-align:left;font-weight:600;padding:4px}"
        ".stats{font-size:12px;color:#334155;margin-top:12px}"
        "ul{font-size:12px;color:#334155}</style>",
        "</head><body>",
        f"<h1>{title}</h1>",
        f'<div class="banner {vclass}">{verdict} &mdash; {len(frontier)} of '
        f"{len(ordered)} runs on the Pareto frontier (gate --min-frontier "
        f"{min_frontier}, inclusive)</div>",
        render_svg(ordered, frontier),
        render_table(ordered, frontier),
    ]
    if findings:
        parts.append("<ul>" + "".join(f"<li>{f}</li>" for f in findings) + "</ul>")
    parts.append(
        f'<p class="stats">n_runs: {len(ordered)} | min_frontier: {min_frontier} | '
        f'gate: {"PASS" if gate_passed else "FAIL"} | '
        f"findings: {','.join(findings) or 'none'} | html_sha256: {{SHA}}</p>"
    )
    parts.append("</body></html>")
    text = "\ufeff" + "".join(parts)
    sha = hashlib.sha256(text.replace("{SHA}", "").encode("utf-8")).hexdigest()
    return text.replace("{SHA}", sha)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Eval-cost Pareto frontier chart card (JSONL -> HTML)."
    )
    ap.add_argument("--jsonl", required=True, help="input JSONL of eval runs")
    ap.add_argument("--out", help="write the HTML card here (default: stdout)")
    ap.add_argument(
        "--min-frontier",
        default="5",
        help="gate: frontier size below this fails (default 5)",
    )
    ap.add_argument("--title", default="Eval-cost Pareto frontier")
    ap.add_argument("--fail-on-verdict", action="store_true", help="rc 4 on gate breach")
    args = ap.parse_args(argv)

    try:
        if not args.title.strip():
            raise Structural("bad_title")
        try:
            min_frontier = int(args.min_frontier.strip())
        except ValueError:
            raise Structural("bad_min_frontier", args.min_frontier)
        if min_frontier < 1:
            raise Structural("bad_min_frontier", args.min_frontier)
        runs = load_runs(Path(args.jsonl))
        ordered, findings, frontier, best = analyze(runs)
        gate_passed = len(frontier) >= min_frontier
        html = render_html(
            ordered, frontier, findings, gate_passed, min_frontier, args.title.strip()
        )
    except Structural as exc:
        detail = f" {exc.detail}" if exc.detail else ""
        print(f"{PREFIX}: rc=2 {exc.code}{detail}")
        return 2

    if args.out:
        Path(args.out).write_text(html, encoding="utf-8")
    else:
        sys.stdout.write(html)

    if not gate_passed:
        rc = 4 if args.fail_on_verdict else 3
    elif findings:
        rc = 1
    else:
        rc = 0
    line = (
        f"{PREFIX}: rc={rc} verdict={'PASS' if gate_passed else 'FAIL'} "
        f"runs={len(ordered)} frontier={len(frontier)} "
        f"best={best['run']}/{best['model']} acc={_dec(best['accuracy'])} "
        f"cost={_cost_disp(best['cost_per_1k'])}"
    )
    if findings:
        line += f" findings={','.join(findings)}"
    print(line)
    return rc


if __name__ == "__main__":
    sys.exit(main())
