#!/usr/bin/env python3
"""action_cost_pareto_card.py — synthetic CUA action-cost Pareto card CLI (CSV -> HTML).

Plots per-configuration step-cost vs success-rate for synthetic CUA task
batches as a single-file dark-theme HTML card with an inline SVG scatter
(zero external CDN), marks the Pareto frontier, and reports dominated
configurations with their dominators.

Grounding (search_hub web 2026-12-22, 15 unique results): cost/performance
Pareto-frontier card literature (plotly.com/blog/pareto-chart-guide,
Wikipedia Pareto principle / Pareto chart, ResearchGate cost-performance
frontier figures, arXiv 2610.05383v1 small-large model collaboration) and
the lane's tools/ siblings: tools/csv_pareto_scatter_html.py (waves 94/106,
"where is the frontier" over PRE-AGGREGATED model rows) and
tools/model_cost_quality_frontier_card_html.py (wave 128, accuracy-floor
card). THIS tool differs: it aggregates RAW PER-TASK rows
(config,task_id,steps,success) into per-config (cost, rate) points and adds
a dominance-findings + verdict law.

CSV input law (header exact):

    config,task_id,steps,success

  * config    free-form action-configuration token (plan-first, ...)
  * task_id   unique per config (dup (config,task_id) -> dup_row_line_N)
  * steps     non-negative integer step count for that task run
  * success   1 | 0   task outcome

Laws:

- STEP-COST LAW: cost(config) = round(sum(steps)/n_tasks, 3).
- SUCCESS LAW: rate(config) = round(sum(success)/n_tasks, 3).
- DOMINANCE LAW: A dominates B iff cost_A <= cost_B AND rate_A >= rate_B
  AND (cost_A < cost_B OR rate_A > rate_B); exact ties never dominate.
- FRONTIER LAW: frontier = non-dominated configs, ordered by ascending
  cost, ties by descending rate, then config name (deterministic).
- VERDICT LAW: PASS iff no config is dominated; findings list each
  dominated config with its dominators (sorted); findings sorted by
  config name.
- VERDICT-GATE LAW: ``--fail-on-verdict`` exits 4 on FAIL (card still
  emitted), rc 0 on PASS, validation errors stay rc 3.
- ZERO-CDN LAW: the HTML card contains no "http" substring, no external
  resource, no clock, no RNG, no hostname.
- MIRROR LAW: card census/config/findings tables render verbatim from the
  envelope records. DETERMINISM LAW: same input -> byte-identical card;
  the envelope carries html_sha256.

rc: 0 PASS / 3 FAIL-or-validation (acpc: codes) / 4 with --fail-on-verdict.
Usage: action_cost_pareto_card.py INPUT [--title T] [--out PATH] [--json]
       [--quiet] [--fail-on-verdict]
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import html as html_mod
import io
import json
import sys

SCHEMA = "l3-portfolio/action-cost-pareto-card/v1"
HEADER = "config,task_id,steps,success"
DEFAULT_TITLE = "Synthetic CUA action-cost vs success-rate"

# Card geometry constants (layout law: fixed, deterministic, no clock/RNG).
SVG_W, SVG_H = 720, 420
ML, MR, MT, MB = 64, 24, 48, 56
PLOT_W = SVG_W - ML - MR
PLOT_H = SVG_H - MT - MB
N_TICKS = 4

FRONTIER_COLOR = "#3fb950"
DOMINATED_COLOR = "#8b949e"
GRID_COLOR = "#21262d"
AXIS_COLOR = "#484f58"
MUTED_COLOR = "#8b949e"


def _fail(code: str) -> None:
    print(f"acpc: {code}", file=sys.stderr)
    raise SystemExit(3)


def parse(text: str) -> list[dict]:
    reader = csv.reader(io.StringIO(text))
    try:
        header = next(reader)
    except StopIteration:
        _fail("bad_header")
    if [h.strip() for h in header] != HEADER.split(","):
        _fail("bad_header")
    rows: list[dict] = []
    seen: set[tuple[str, str]] = set()
    for i, raw in enumerate(reader, start=2):
        if not any(f.strip() for f in raw):
            _fail("empty")
        fields = [f.strip() for f in raw]
        if len(fields) != 4:
            _fail(f"bad_field_count_line_{i}")
        config, task_id, steps_s, success_s = fields
        if not config or not task_id:
            _fail(f"bad_row_line_{i}")
        if (config, task_id) in seen:
            _fail(f"dup_row_line_{i}")
        seen.add((config, task_id))
        try:
            steps = int(steps_s)
        except ValueError:
            _fail(f"bad_steps_line_{i}")
        if steps < 0:
            _fail(f"bad_steps_line_{i}")
        if success_s not in ("0", "1"):
            _fail(f"bad_success_line_{i}")
        rows.append({
            "config": config,
            "task_id": task_id,
            "steps": steps,
            "success": int(success_s),
        })
    if not rows:
        _fail("empty")
    return rows


def _window(vals: list[float], min_half: float) -> tuple[float, float]:
    lo, hi = min(vals), max(vals)
    span = hi - lo
    if span <= 0:
        return lo - min_half, hi + min_half
    return lo - span * 0.08, hi + span * 0.08


def _px(x: float, lo: float, hi: float) -> float:
    return round(ML + (x - lo) / (hi - lo) * PLOT_W, 1)


def _py(y: float, lo: float, hi: float) -> float:
    return round(MT + (1 - (y - lo) / (hi - lo)) * PLOT_H, 1)


def build(rows: list[dict], title: str) -> tuple[dict, str]:
    groups: dict[str, dict] = {}
    for row in rows:
        g = groups.setdefault(
            row["config"], {"tasks": 0, "steps": 0, "success": 0})
        g["tasks"] += 1
        g["steps"] += row["steps"]
        g["success"] += row["success"]
    configs = []
    for name in sorted(groups):  # envelope order: config name (deterministic)
        g = groups[name]
        configs.append({
            "config": name,
            "tasks": g["tasks"],
            "steps_total": g["steps"],
            "cost": round(g["steps"] / g["tasks"], 3),
            "rate": round(g["success"] / g["tasks"], 3),
        })

    def dominates(a: dict, b: dict) -> bool:
        return (a["cost"] <= b["cost"] and a["rate"] >= b["rate"]
                and (a["cost"] < b["cost"] or a["rate"] > b["rate"]))

    for c in configs:
        c["dominated_by"] = sorted(
            other["config"] for other in configs
            if other["config"] != c["config"] and dominates(other, c))
        c["on_frontier"] = not c["dominated_by"]

    # FRONTIER ORDER LAW: ascending cost, ties descending rate, then name.
    frontier = sorted(
        (c for c in configs if c["on_frontier"]),
        key=lambda c: (c["cost"], -c["rate"], c["config"]))
    # FINDINGS LAW: dominated configs sorted by config name; dominators sorted.
    findings = [
        {"config": c["config"], "cost": c["cost"], "rate": c["rate"],
         "dominated_by": c["dominated_by"]}
        for c in configs if not c["on_frontier"]]

    census = {
        "configs": len(configs),
        "tasks": len(rows),
        "frontier": len(frontier),
        "dominated": len(findings),
    }
    env = {
        "schema": SCHEMA,
        "title": title,
        "census": census,
        "verdict": "PASS" if not findings else "FAIL",
        "configs": configs,
        "frontier": [c["config"] for c in frontier],
        "findings": findings,
    }
    card = _render(title, env)
    env["html_sha256"] = hashlib.sha256(card.encode("utf-8")).hexdigest()
    return env, card


def _render(title: str, env: dict) -> str:
    c = env["census"]
    e = html_mod.escape
    parts: list[str] = []
    parts.append("<!doctype html>")
    parts.append('<html lang="en"><head><meta charset="utf-8">')
    parts.append(f"<title>{e(title)} — action-cost Pareto card</title>")
    parts.append("<style>")
    parts.append(
        "body{margin:0;background:#0d1117;color:#c9d1d9;"
        "font:14px/1.5 system-ui,-apple-system,sans-serif;}"
        ".card{max-width:820px;margin:24px auto;padding:20px 24px;"
        "background:#161b22;border:1px solid #30363d;border-radius:8px;}"
        "h1{font-size:18px;margin:0 0 4px;}h2{font-size:14px;margin:16px 0 4px;}"
        ".census{color:#8b949e;margin:0 0 12px;}"
        "table{border-collapse:collapse;width:100%;margin:8px 0 16px;}"
        "th,td{border:1px solid #30363d;padding:4px 8px;text-align:left;}"
        "th{background:#21262d;}"
        ".fr{color:#3fb950;}.dm{color:#8b949e;}"
        ".vPASS{color:#3fb950;}.vFAIL{color:#f85149;}"
        "footer{color:#8b949e;font-size:12px;margin-top:12px;}"
        "</style></head><body>")
    parts.append('<div class="card">')
    parts.append(f"<h1>{e(title)} — action-cost Pareto card</h1>")
    parts.append(
        f'<p class="census">configs: {c["configs"]} · tasks: {c["tasks"]}'
        f' · frontier: {c["frontier"]} · dominated: {c["dominated"]}'
        f' · verdict: <span class="v{env["verdict"]}">{env["verdict"]}</span></p>')

    # ---- SVG scatter (zero-CDN inline geometry) ----
    costs = [cfg["cost"] for cfg in env["configs"]]
    rates = [cfg["rate"] for cfg in env["configs"]]
    xlo, xhi = _window(costs, 0.5)
    ylo, yhi = _window(rates, 0.1)
    svg = [
        f'<svg viewBox="0 0 {SVG_W} {SVG_H}" width="100%" role="img" '
        'aria-label="step cost versus success rate scatter with Pareto frontier">',
    ]
    # Grid + tick labels (4 per axis; deterministic fractions of the window).
    for i in range(N_TICKS):
        xv = xlo + (xhi - xlo) * i / (N_TICKS - 1)
        yv = ylo + (yhi - ylo) * i / (N_TICKS - 1)
        xp = _px(xv, xlo, xhi)
        yp = _py(yv, ylo, yhi)
        svg.append(
            f'<line x1="{xp}" y1="{MT}" x2="{xp}" y2="{MT + PLOT_H}" '
            f'stroke="{GRID_COLOR}"/>')
        svg.append(
            f'<line x1="{ML}" y1="{yp}" x2="{ML + PLOT_W}" y2="{yp}" '
            f'stroke="{GRID_COLOR}"/>')
        svg.append(
            f'<text x="{xp}" y="{MT + PLOT_H + 18}" fill="{MUTED_COLOR}" '
            f'font-size="11" text-anchor="middle">{xv:.2f}</text>')
        svg.append(
            f'<text x="{ML - 8}" y="{yp + 4}" fill="{MUTED_COLOR}" '
            f'font-size="11" text-anchor="end">{yv * 100:.0f}%</text>')
    # Axes + axis titles.
    svg.append(
        f'<line x1="{ML}" y1="{MT}" x2="{ML}" y2="{MT + PLOT_H}" '
        f'stroke="{AXIS_COLOR}"/>')
    svg.append(
        f'<line x1="{ML}" y1="{MT + PLOT_H}" x2="{ML + PLOT_W}" '
        f'y2="{MT + PLOT_H}" stroke="{AXIS_COLOR}"/>')
    svg.append(
        f'<text x="{ML + PLOT_W // 2}" y="{SVG_H - 10}" fill="{MUTED_COLOR}" '
        'font-size="12" text-anchor="middle">mean steps per task (action cost)</text>')
    svg.append(
        f'<text x="16" y="{MT + PLOT_H // 2}" fill="{MUTED_COLOR}" '
        'font-size="12" text-anchor="middle" '
        f'transform="rotate(-90 16 {MT + PLOT_H // 2})">success rate</text>')
    # Legend.
    lx = ML + PLOT_W - 140
    svg.append(f'<rect x="{lx}" y="{MT + 6}" width="12" height="12" '
               f'fill="{FRONTIER_COLOR}"/>')
    svg.append(
        f'<text x="{lx + 18}" y="{MT + 16}" fill="#c9d1d9" '
        'font-size="11">frontier</text>')
    svg.append(f'<rect x="{lx}" y="{MT + 24}" width="12" height="12" '
               f'fill="{DOMINATED_COLOR}"/>')
    svg.append(
        f'<text x="{lx + 18}" y="{MT + 34}" fill="#c9d1d9" '
        'font-size="11">dominated</text>')
    # Frontier polyline (MIRROR LAW: exactly env["frontier"], in order).
    by_name = {cfg["config"]: cfg for cfg in env["configs"]}
    if len(env["frontier"]) >= 2:
        pts = " ".join(
            f"{_px(by_name[n]['cost'], xlo, xhi)},"
            f"{_py(by_name[n]['rate'], ylo, yhi)}"
            for n in env["frontier"])
        svg.append(
            f'<polyline points="{pts}" fill="none" '
            f'stroke="{FRONTIER_COLOR}" stroke-width="2"/>')
    # Points + labels (MIRROR LAW: one circle per config, verbatim records).
    for cfg in env["configs"]:
        xp = _px(cfg["cost"], xlo, xhi)
        yp = _py(cfg["rate"], ylo, yhi)
        color = FRONTIER_COLOR if cfg["on_frontier"] else DOMINATED_COLOR
        svg.append(f'<circle cx="{xp}" cy="{yp}" r="6" fill="{color}"/>')
        label = (f'{cfg["config"]} ({cfg["cost"]:.2f}, '
                 f'{cfg["rate"] * 100:.0f}%)')
        svg.append(
            f'<text x="{xp + 10}" y="{yp - 8}" fill="{color}" '
            f'font-size="11">{e(label)}</text>')
    svg.append("</svg>")
    parts += svg

    # Config table (MIRROR LAW).
    parts.append(
        "<h2>Configurations</h2><table><tr><th>config</th><th>tasks</th>"
        "<th>cost (mean steps)</th><th>success rate</th><th>class</th>"
        "<th>dominated by</th></tr>")
    for cfg in env["configs"]:
        klass = "fr" if cfg["on_frontier"] else "dm"
        cls = "FRONTIER" if cfg["on_frontier"] else "DOMINATED"
        parts.append(
            f'<tr><td>{e(cfg["config"])}</td><td>{cfg["tasks"]}</td>'
            f'<td>{cfg["cost"]:.3f}</td><td>{cfg["rate"]:.3f}</td>'
            f'<td class="{klass}">{cls}</td>'
            f'<td>{e(", ".join(cfg["dominated_by"]))}</td></tr>')
    parts.append("</table>")

    # Findings (MIRROR LAW).
    parts.append("<h2>Dominated configurations</h2>")
    if env["findings"]:
        parts.append(
            "<table><tr><th>config</th><th>cost</th><th>rate</th>"
            "<th>dominated by</th></tr>")
        for f in env["findings"]:
            parts.append(
                f'<tr><td>{e(f["config"])}</td><td>{f["cost"]:.3f}</td>'
                f'<td>{f["rate"]:.3f}</td>'
                f'<td>{e(", ".join(f["dominated_by"]))}</td></tr>')
        parts.append("</table>")
    else:
        parts.append(
            '<p class="census">_No dominated configurations — every config '
            "sits on the frontier._</p>")

    parts.append(
        f"<footer>schema {SCHEMA} · {c['configs']} configs · "
        f"{c['tasks']} task rows</footer>")
    parts.append("</div></body></html>")
    return "\n".join(parts) + "\n"


def run(text: str, title: str = DEFAULT_TITLE):
    rows = parse(text)
    return build(rows, title)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input",
                    help="CSV input (config,task_id,steps,success)")
    ap.add_argument("--title", default=DEFAULT_TITLE)
    ap.add_argument("--out", help="write the HTML card to this path")
    ap.add_argument("--json", action="store_true",
                    help="print JSON envelope to stdout")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress stdout card")
    ap.add_argument("--fail-on-verdict", action="store_true",
                    help="exit 4 on a FAIL verdict (0 on PASS)")
    args = ap.parse_args(argv)
    try:
        with open(args.input, encoding="utf-8") as fh:
            text = fh.read()
    except OSError as exc:
        print(f"acpc: bad_input ({exc})", file=sys.stderr)
        return 3
    try:
        env, card = run(text, args.title)
    except SystemExit as exc:  # _fail already printed the code
        return int(exc.code)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(card)
    if args.json:
        print(json.dumps(env, indent=1, sort_keys=True))
    elif not args.quiet:
        print(card, end="")
    if args.out and not args.quiet:
        print(
            f"acpc: wrote {args.out} (sha256 {env['html_sha256'][:12]}) "
            f"verdict {env['verdict']}",
            file=sys.stderr,
        )
    rc = 0 if env["verdict"] == "PASS" else 3
    if args.fail_on_verdict and rc == 3:
        rc = 4
    return rc


if __name__ == "__main__":
    sys.exit(main())