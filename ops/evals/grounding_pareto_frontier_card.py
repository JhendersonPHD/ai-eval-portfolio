#!/usr/bin/env python3
"""grounding_pareto_frontier_card.py — agent-grounding latency-vs-success
Pareto frontier card CLI (JSON -> zero-CDN dark-theme HTML with inline SVG).

Pure stdlib. Reads a synthetic agent-grounding envelope with configs
``[{config, latency_ms, success_rate, n_trials}]`` and renders a single-file
dark-theme HTML page (the strict zero-CDN law: no external script,
stylesheet, image or font anywhere):

* an inline SVG scatter plot: latency_ms on x, success_rate on y;
* DOMINATION LAW: a point is DOMINATED when another config has
  ``latency <= AND success >=`` with at least one strict inequality; the
  Pareto FRONTIER is the non-dominated set;
* FRONTIER ORDER LAW: the frontier polyline connects the frontier points in
  latency-ASC order; dominated points render hollow/faded;
* A11Y POINT LAW (dari-pareto): every point is a tab stop (``tabindex="0"``)
  with a descriptive ``<title>`` + ``aria-label`` — colour is never the
  sole carrier;
* a config table in DOCUMENT order (ORDER LAW: no sorting anywhere except
  the frontier polyline's latency order) with per-config status and
  dominated-by attribution;
* DETERMINISM: same input -> byte-identical HTML; the envelope reports
  ``html_sha256``;
* GATE LAW: ``--fail-on-frontier N`` exits 4 when the frontier size is
  strictly below N (inclusive boundary: ``==`` passes); validation rc 3
  precedes gate rc 4.

Exit codes: 0 ok, 3 validation, 4 gate.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/grounding-pareto-frontier-card/v1"
DEFAULT_TITLE = "Agent grounding latency-vs-success Pareto"
SITE_URL = "https://jonathonhendersonphd.com/grounding-pareto-frontier.html"

# SVG plot geometry (viewBox 640x300; plot area x 56..616, y 24..264).
X0, X1, Y0, Y1 = 56.0, 616.0, 24.0, 264.0


def load_env(path: Path) -> dict:
    env = json.loads(path.read_text(encoding="utf-8"))
    for key in ("trace_id", "schema", "configs"):
        if key not in env:
            raise ValueError(f"envelope missing {key!r}")
    seen: set[str] = set()
    for c in env["configs"]:
        for key in ("config", "latency_ms", "success_rate", "n_trials"):
            if key not in c:
                raise ValueError(f"config missing {key!r}: {c.get('config')}")
        if c["config"] in seen:
            raise ValueError(f"duplicate config: {c['config']}")
        seen.add(c["config"])
        if c["latency_ms"] < 0 or not (0.0 <= c["success_rate"] <= 1.0) \
                or c["n_trials"] < 1:
            raise ValueError(f"bad values in config {c['config']!r}")
    return env


def classify(env: dict) -> tuple[list, list]:
    """DOMINATION LAW. Returns (frontier, dominated) — each a list of
    config dicts; dominated entries carry ``dominated_by``.

    Frontier keeps document order here; the polyline order (latency ASC)
    is applied at render time (FRONTIER ORDER LAW)."""
    configs = env["configs"]
    frontier: list[dict] = []
    dominated: list[dict] = []
    for c in configs:
        dom_by = None
        for o in configs:
            if o is c:
                continue
            latency_le = o["latency_ms"] <= c["latency_ms"]
            success_ge = o["success_rate"] >= c["success_rate"]
            strict = (o["latency_ms"] < c["latency_ms"]
                      or o["success_rate"] > c["success_rate"])
            if latency_le and success_ge and strict:
                dom_by = o["config"]
                break
        if dom_by is None:
            frontier.append(dict(c))
        else:
            row = dict(c)
            row["dominated_by"] = dom_by
            dominated.append(row)
    return frontier, dominated


def _x(lat: float, max_lat: float) -> float:
    return round(X0 + (lat / max_lat) * (X1 - X0 - 40.0), 1)


def _y(succ: float) -> float:
    return round(Y1 - succ * (Y1 - Y0 - 8.0), 1)


def render_html(env: dict, frontier: list, dominated: list,
                title: str) -> str:
    cfgs = env["configs"]
    max_lat = max(c["latency_ms"] for c in cfgs)
    pts = {c["config"]: (_x(c["latency_ms"], max_lat), _y(c["success_rate"]))
           for c in cfgs}
    # FRONTIER ORDER LAW: polyline in latency-ASC order.
    poly = sorted(frontier, key=lambda c: c["latency_ms"])
    poly_pts = " ".join(f"{pts[c['config']][0]},{pts[c['config']][1]}"
                        for c in poly)

    def esc(s: str) -> str:
        return (s.replace("&", "&amp;").replace("<", "&lt;")
                 .replace(">", "&gt;").replace('"', "&quot;"))

    circles = []
    for c in cfgs:  # document order (ORDER LAW)
        x, y = pts[c["config"]]
        name = c["config"]
        label = (f"{name}: {c['latency_ms']} ms latency, "
                 f"{round(c['success_rate'] * 100)}% success, "
                 f"{c['n_trials']} trials")
        status = "FRONTIER" if any(f["config"] == name for f in frontier) \
            else "dominated"
        circles.append(
            f'<circle cx="{x}" cy="{y}" r="6" tabindex="0" role="img" '
            f'aria-label="{esc(label)}" class="{"pt-front" if status == "FRONTIER" else "pt-dom"}">'
            f"<title>{esc(label)} [{status}]</title></circle>")
    circles_svg = "\n      ".join(circles)

    rows = []
    for c in cfgs:  # document order
        status = next((f for f in frontier if f["config"] == c["config"]),
                      None)
        if status:
            cell = '<td class="ok">FRONTIER</td>'
        else:
            dom = next(d for d in dominated if d["config"] == c["config"])
            cell = f'<td class="dim">dominated by {esc(dom["dominated_by"])}</td>'
        rows.append(
            f"<tr><td>{esc(c['config'])}</td><td>{c['latency_ms']}</td>"
            f"<td>{round(c['success_rate'] * 100)}%</td>"
            f"<td>{c['n_trials']}</td>{cell}</tr>")
    rows_html = "\n        ".join(rows)

    desc = (f"Pareto frontier of {len(cfgs)} synthetic agent-grounding "
            f"configs: {len(frontier)} non-dominated (frontier), "
            f"{len(dominated)} dominated. Latency lower-is-better, "
            f"success higher-is-better.")

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)} — grounding benchmark card</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{SITE_URL}">
<meta property="og:title" content="{esc(title)} — grounding benchmark card">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:type" content="article">
<meta property="og:url" content="{SITE_URL}">
<meta property="og:image" content="https://jonathonhendersonphd.com/media/reel-poster.webp">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{esc(title)} — grounding benchmark card">
<meta name="twitter:description" content="{esc(desc)}">
<meta name="twitter:image" content="https://jonathonhendersonphd.com/media/reel-poster.webp">
<script type="application/ld+json">
{{"@context": "https://schema.org", "@type": "TechArticle",
 "headline": "{esc(title)}", "description": "{esc(desc)}",
 "url": "{SITE_URL}"}}
</script>
<style>
:root {{ --bg: #0d1117; --panel: #161b22; --ink: #e6edf3; --dim: #8b949e;
  --acc: #58a6ff; --ok: #3fb950; --line: #30363d; }}
* {{ box-sizing: border-box; }}
body {{ margin: 0; background: var(--bg); color: var(--ink);
  font: 16px/1.55 system-ui, -apple-system, "Segoe UI", sans-serif; }}
main {{ max-width: 960px; margin: 0 auto; padding: 24px 16px 48px; }}
nav a, footer a {{ color: var(--acc); }}
h1 {{ font-size: 1.5rem; }} h2 {{ font-size: 1.15rem; margin-top: 2rem;
  border-bottom: 1px solid var(--line); padding-bottom: 4px; }}
table {{ border-collapse: collapse; width: 100%; }}
th, td {{ border: 1px solid var(--line); padding: 6px 10px;
  text-align: left; }}
th {{ background: var(--panel); }}
td.ok {{ color: var(--ok); font-weight: 600; }}
td.dim {{ color: var(--dim); }}
.strip {{ display: flex; flex-wrap: wrap; gap: 10px; margin: 12px 0; }}
.pill {{ background: var(--panel); border: 1px solid var(--line);
  border-radius: 999px; padding: 4px 14px; }}
.pill b {{ color: var(--acc); }}
svg {{ background: var(--panel); border: 1px solid var(--line);
  border-radius: 8px; max-width: 100%; height: auto; }}
.pt-front {{ fill: var(--acc); stroke: var(--bg); stroke-width: 1.5; }}
.pt-dom {{ fill: none; stroke: var(--dim); stroke-width: 1.5;
  stroke-dasharray: 3 2; }}
circle:focus, circle:hover {{ stroke: var(--ok); stroke-width: 2.5; }}
.axis {{ stroke: var(--line); stroke-width: 1; }}
.grid {{ stroke: var(--line); stroke-width: 0.5; stroke-dasharray: 2 4; }}
.tick {{ fill: var(--dim); font-size: 10px; }}
.polyline {{ fill: none; stroke: var(--ok); stroke-width: 2; }}
pre {{ background: var(--panel); border: 1px solid var(--line);
  border-radius: 8px; padding: 12px; overflow-x: auto; }}
footer {{ margin-top: 3rem; border-top: 1px solid var(--line);
  padding-top: 12px; color: var(--dim); font-size: 0.85rem; }}
@media (max-width: 480px) {{
  main {{ padding: 16px 10px 32px; }}
  th, td {{ padding: 4px 6px; font-size: 0.85rem; }}
}}
</style>
</head>
<body>
<nav><a href="index.html">&larr; eval portfolio</a></nav>
<main>
<h1>{esc(title)} — grounding benchmark card</h1>
<p>Synthetic agent-grounding benchmark (UI element localization):
trade-off between inference <b>latency</b> (lower is better) and
<b>task success rate</b> (higher is better) across {len(cfgs)} configs.
The green polyline is the Pareto frontier; hollow dashed circles are
dominated configs.</p>

<div class="strip" role="group" aria-label="census">
<span class="pill">configs <b>{len(cfgs)}</b></span>
<span class="pill">frontier <b>{len(frontier)}</b></span>
<span class="pill">dominated <b>{len(dominated)}</b></span>
<span class="pill">trace <b>{esc(env["trace_id"])}</b></span>
</div>

<h2>Pareto frontier (latency vs success)</h2>
<svg viewBox="0 0 640 300" role="img"
     aria-label="Scatter plot of latency versus task success rate; the green polyline connects the Pareto frontier points in latency order.">
      <line class="axis" x1="{X0}" y1="{Y1}" x2="{X1}" y2="{Y1}"/>
      <line class="axis" x1="{X0}" y1="{Y0}" x2="{X0}" y2="{Y1}"/>
      <line class="grid" x1="{X0}" y1="{(Y0 + Y1) / 2}" x2="{X1}" y2="{(Y0 + Y1) / 2}"/>
      <line class="grid" x1="{X0 + (X1 - X0) / 2}" y1="{Y0}" x2="{X0 + (X1 - X0) / 2}" y2="{Y1}"/>
      <text class="tick" x="{X0 - 8}" y="{Y1 + 4}" text-anchor="end">0%</text>
      <text class="tick" x="{X0 - 8}" y="{(Y0 + Y1) / 2 + 4}" text-anchor="end">50%</text>
      <text class="tick" x="{X0 - 8}" y="{Y0 + 12}" text-anchor="end">100%</text>
      <text class="tick" x="{X0}" y="{Y1 + 18}">0 ms</text>
      <text class="tick" x="{X1}" y="{Y1 + 18}" text-anchor="end">{max_lat} ms</text>
      <polyline class="polyline" points="{poly_pts}"/>
      {circles_svg}
</svg>
<p class="dim">Every point is a tab stop with a descriptive label
(colour is never the sole carrier — dari-pareto law:
https://github.com/mupt-ai/dari-pareto).</p>

<h2>Config census</h2>
<table>
<thead><tr><th scope="col">config</th><th scope="col">latency (ms)</th>
<th scope="col">success</th><th scope="col">trials</th>
<th scope="col">status</th></tr></thead>
<tbody>
        {rows_html}
</tbody>
</table>

<h2>Laws</h2>
<ul>
<li><b>DOMINATION LAW:</b> a config is dominated when another has
latency &le; AND success &ge; with at least one strict inequality; the
frontier is the non-dominated set ({len(frontier)} of {len(cfgs)} here).</li>
<li><b>FRONTIER ORDER LAW:</b> the polyline connects frontier points in
latency-ASC order.</li>
<li><b>ORDER LAW:</b> the table renders configs in document order; no
sorting.</li>
<li><b>A11Y POINT LAW:</b> every point is a tab stop
(``tabindex="0"``) with ``<title>`` + ``aria-label``.</li>
<li><b>DETERMINISM:</b> same input &rarr; byte-identical HTML; the
envelope reports ``html_sha256``.</li>
<li><b>GATE LAW:</b> ``--fail-on-frontier N`` exits 4 when frontier size
&lt; N (inclusive boundary: ``==`` passes).</li>
</ul>

<h2>Provenance &amp; smoke test</h2>
<pre>python3 ops/evals/grounding_pareto_frontier_card.py ops/evals/grounding_pareto_frontier_example.json --out /tmp/gpfc.html --json /tmp/gpfc.env.json
sha256sum /tmp/gpfc.html    # == envelope html_sha256</pre>

<footer>Wave 274 (wt4_cua_grounding_v2) — trace {esc(env["trace_id"])} —
schema {esc(env["schema"])} — generated {esc(env["generated_utc"])}.
Zero-CDN: no external script, stylesheet, image or font.</footer>
</main>
</body>
</html>
"""


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", type=Path, help="envelope JSON")
    ap.add_argument("--title", default=DEFAULT_TITLE)
    ap.add_argument("--out", type=Path, default=None,
                    help="write the HTML page here")
    ap.add_argument("--json", type=Path, default=None,
                    help="write the envelope JSON here")
    ap.add_argument("--fail-on-frontier", type=int, default=0,
                    help="rc 4 when frontier size < N (inclusive: == passes)")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    if args.fail_on_frontier < 0:
        print("gpfc: bad_fail_on_frontier", file=sys.stderr)
        return 3
    try:
        env = load_env(args.input)
    except (ValueError, KeyError, json.JSONDecodeError) as exc:
        print(f"gpfc: validation: {exc}", file=sys.stderr)
        return 3

    frontier, dominated = classify(env)
    html = render_html(env, frontier, dominated, args.title)
    digest = hashlib.sha256(html.encode("utf-8")).hexdigest()

    envelope = {
        "schema": SCHEMA,
        "trace_id": env["trace_id"],
        "benchmark": env["benchmark"],
        "generated_utc": env["generated_utc"],
        "configs_n": len(env["configs"]),
        "frontier_n": len(frontier),
        "dominated_n": len(dominated),
        "frontier": [{"config": c["config"],
                      "latency_ms": c["latency_ms"],
                      "success_rate": c["success_rate"]} for c in frontier],
        "dominated": [{"config": c["config"],
                       "dominated_by": c["dominated_by"]}
                      for c in dominated],
        "html_sha256": digest,
        "fail_on_frontier": args.fail_on_frontier,
    }
    if args.out:
        args.out.write_text(html, encoding="utf-8")
    if args.json:
        args.json.write_text(
            json.dumps(envelope, indent=2, sort_keys=True) + "\n",
            encoding="utf-8")
    if not args.quiet:
        print(json.dumps(envelope, indent=2, sort_keys=True))
    if envelope["frontier_n"] < args.fail_on_frontier:
        return 4
    return 0


if __name__ == "__main__":
    sys.exit(main())
