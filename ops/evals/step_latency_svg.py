#!/usr/bin/env python3
"""Browser-eval step latency breakdown SVG CLI (CSV -> HTML), schema l3-portfolio/step-latency-svg/v1.

Pure stdlib. Reads a synthetic browser-eval CSV with columns

    step_id,screenshot_ms,plan_ms,action_ms,wait_ms

and renders a dark-theme HTML page whose chart is ONE inline SVG stacked bar
chart (zero external CDN -- the strict law is that the literal substring
``http`` never appears, so the inline <svg> carries no xmlns):

* one stacked bar per step (document order), bottom-up phase order
  screenshot -> plan -> action -> wait, each segment height proportional to
  its milliseconds (scale = CHART_H / max step total);
* a per-step total label above each bar and the step id below it;
* a legend whose chips carry aria-labels (color is never the sole carrier)
  plus the phase totals in text;
* a totals table (per-step phase columns + total, footer grand total) so the
  breakdown survives without the graphic.

Deterministic: same input -> byte-identical HTML; the envelope reports
html_sha256.

CLI:

    python3 step_latency_svg.py steps.csv \
        [--title TITLE] [--out FILE] [--json] [--quiet]

Exit codes: 0 success, 3 validation failure (messages prefixed ``sls:``).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/step-latency-svg/v1"
HEADER = "step_id,screenshot_ms,plan_ms,action_ms,wait_ms"
PHASES = ("screenshot", "plan", "action", "wait")
COLORS = {
    "screenshot": "#58a6ff",
    "plan": "#bc8cff",
    "action": "#3fb96a",
    "wait": "#d29922",
}

CHART_H = 240.0  # px of chart height for the tallest bar
BAR_W = 40
GAP = 12
PAD_L = 8.0
PAD_T = 8.0


def _fail(code: str) -> None:
    print(f"sls: {code}", file=sys.stderr)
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
        if len(fields) != 5:
            _fail(f"bad_field_count_line_{i}")
        step_id = fields[0]
        if not step_id:
            _fail(f"bad_row_line_{i}")
        if step_id in seen:
            _fail(f"dup_step_line_{i}")
        seen.add(step_id)
        durations: dict[str, int] = {}
        for phase, value in zip(PHASES, fields[1:]):
            if not value.isdigit():
                _fail(f"bad_number_line_{i}")
            durations[phase] = int(value)
        rows.append({"step_id": step_id, **durations,
                     "total_ms": sum(durations[p] for p in PHASES)})
    if not rows:
        _fail("empty")
    return rows


def build(rows: list[dict], title: str) -> dict:
    max_step = max(rows, key=lambda r: (r["total_ms"], r["step_id"]))
    phase_totals = {p: sum(r[p] for r in rows) for p in PHASES}
    return {
        "schema": SCHEMA,
        "title": title,
        "steps": rows,
        "phase_totals": phase_totals,
        "grand_total_ms": sum(r["total_ms"] for r in rows),
        "max_step": {"step_id": max_step["step_id"], "total_ms": max_step["total_ms"]},
    }


def render(env: dict) -> str:
    steps = env["steps"]
    max_total = env["max_step"]["total_ms"]
    scale = CHART_H / max_total if max_total else 0.0
    n = len(steps)
    width = PAD_L * 2 + n * BAR_W + (n - 1) * GAP
    baseline = PAD_T + CHART_H

    svg: list[str] = [
        f'<svg viewBox="0 0 {width:.0f} {baseline + 24:.0f}" '
        f'width="{width:.0f}" role="img" '
        f'aria-label="Stacked bar chart of per-step latency across {n} steps">'
    ]
    x = PAD_L
    for step in steps:
        top = baseline - step["total_ms"] * scale
        cursor = baseline
        for phase in PHASES:
            h = step[phase] * scale
            if h > 0:
                cursor -= h
                svg.append(
                    f'<rect x="{x:.2f}" y="{cursor:.2f}" width="{BAR_W}" '
                    f'height="{h:.2f}" fill="{COLORS[phase]}">'
                    f'<title>{step["step_id"]} {phase} {step[phase]} ms</title></rect>'
                )
        if step["total_ms"] > 0:
            svg.append(
                f'<text x="{x + BAR_W / 2:.2f}" y="{top - 4:.2f}" fill="#c9d1d9" '
                f'font-size="11" text-anchor="middle">{step["total_ms"]}</text>'
            )
        svg.append(
            f'<text x="{x + BAR_W / 2:.2f}" y="{baseline + 16:.2f}" fill="#8b949e" '
            f'font-size="11" text-anchor="middle">{step["step_id"]}</text>'
        )
        x += BAR_W + GAP
    svg.append("</svg>")

    legend = "".join(
        f'<span class="chip" style="background:{COLORS[p]};" '
        f'aria-label="{p} phase {env["phase_totals"][p]} ms total">{p}</span> '
        for p in PHASES
    )
    rows_html = "".join(
        "<tr>"
        + f'<th scope="row">{s["step_id"]}</th>'
        + "".join(f"<td>{s[p]}</td>" for p in PHASES)
        + f'<td>{s["total_ms"]}</td>'
        + "</tr>"
        for s in steps
    )
    title = f" — {env['title']}" if env["title"] else ""
    return (
        "<!doctype html>\n"
        '<html lang="en">\n'
        "<head>\n"
        '<meta charset="utf-8">\n'
        f"<title>Step Latency Breakdown{title}</title>\n"
        "<style>\n"
        "body{background:#0b0e14;color:#c9d1d9;font:14px/1.5 ui-monospace,SFMono-Regular,Menlo,monospace;"
        "margin:2rem auto;max-width:64rem;padding:0 1rem}\n"
        "h1{font-size:1.2rem} h2{font-size:1rem;margin-top:2rem}\n"
        ".summary{color:#8b949e}\n"
        "table{border-collapse:collapse;width:100%;margin-top:.5rem}\n"
        "caption{text-align:left;color:#8b949e;padding:.25rem 0}\n"
        "th,td{border:1px solid #21262d;padding:.35rem .5rem;text-align:left}\n"
        ".chip{display:inline-block;padding:.05rem .45rem;border-radius:.6rem;color:#0b0e14;"
        "font-weight:700;margin-right:.4rem}\n"
        ".legend{margin-top:1rem}\n"
        "</style>\n"
        "</head>\n"
        "<body>\n"
        "<main>\n"
        f"<h1>Step Latency Breakdown{title}</h1>\n"
        f'<p class="summary">{n} steps &middot; grand total {env["grand_total_ms"]} ms &middot; '
        f'slowest {env["max_step"]["step_id"]} ({env["max_step"]["total_ms"]} ms)</p>\n'
        '<figure>\n'
        '<figcaption>Per-step latency stacked bars: screenshot, plan, action, wait (bottom to top).</figcaption>\n'
        + "".join(svg)
        + "\n</figure>\n"
        f'<p class="legend">{legend}</p>\n'
        "<table>\n"
        "<caption>Per-step phase totals (ms)</caption>\n"
        "<thead><tr>"
        '<th scope="col">step</th>'
        + "".join(f'<th scope="col">{p} (ms)</th>' for p in PHASES)
        + '<th scope="col">total (ms)</th></tr></thead>\n'
        "<tbody>"
        + rows_html
        + "</tbody>\n"
        "<tfoot><tr><th scope=\"row\">grand total</th>"
        + "".join(f"<td>{env['phase_totals'][p]}</td>" for p in PHASES)
        + f"<td>{env['grand_total_ms']}</td></tr></tfoot>\n"
        "</table>\n"
        "</main>\n"
        "</body>\n"
        "</html>\n"
    )


def run(text: str, title: str = "") -> tuple[dict, str]:
    env = build(parse(text), title)
    html = render(env)
    env["html_sha256"] = hashlib.sha256(html.encode("utf-8")).hexdigest()
    return env, html


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Step latency breakdown (CSV -> inline-SVG HTML).")
    ap.add_argument("input", help="CSV path (step_id,screenshot_ms,plan_ms,action_ms,wait_ms).")
    ap.add_argument("--title", default="")
    ap.add_argument("--out", default="", help="Write HTML here (default: stdout).")
    ap.add_argument("--json", dest="as_json", action="store_true", help="Print envelope JSON.")
    ap.add_argument("--quiet", action="store_true", help="Silence the wrote-line on stderr.")
    args = ap.parse_args(argv)

    text = Path(args.input).read_text(encoding="utf-8")
    env, html = run(text, args.title)
    if args.out:
        Path(args.out).write_text(html, encoding="utf-8")
    if args.as_json:
        print(json.dumps(env, indent=2))
    elif not args.out:
        sys.stdout.write(html)
    if not args.quiet:
        target = args.out or "<stdout>"
        print(f"sls: wrote {target} (sha256 {env['html_sha256'][:12]})", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())