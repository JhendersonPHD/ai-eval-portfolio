#!/usr/bin/env python3
"""Build site/kv-slo-envelope-demo.html from the kv-slo-bench demo fixture.

Zero-CDN, self-contained interactive latency-envelope demo: one row per valid
request with a prefill (TTFT) bar, a decode (TPOT) bar, SLO markers and a
click-to-expand detail row; filter chips by violation / pressure-warn / clean.

The data comes from running the kv-slo-bench CLI itself over its bundled
``fixtures/demo_trace.jsonl`` fixture (source of truth:
``../oss-tools/kv-slo-bench/src/kv_slo_bench/``), so the committed demo can
never drift from the tool's metric laws. Deterministic; pure stdlib; no
network. Run with ``--check`` to verify the committed file is current
(rc 0 = in sync, rc 1 = stale).
"""
from __future__ import annotations

import argparse
import html
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "site" / "kv-slo-envelope-demo.html"
TOOL_DIR = ROOT.parent / "oss-tools" / "kv-slo-bench"
FIXTURE = TOOL_DIR / "src" / "kv_slo_bench" / "fixtures" / "demo_trace.jsonl"


def _pct(value: float, maximum: float) -> str:
    if maximum <= 0:
        return "0"
    return f"{(value / maximum * 100):.4f}".rstrip("0").rstrip(".")


def _run_cli() -> dict:
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "report.json"
        proc = subprocess.run(
            [
                sys.executable,
                "-m",
                "kv_slo_bench.cli",
                "--trace",
                str(FIXTURE),
                "--json",
                str(out),
            ],
            cwd=TOOL_DIR,
            env={**os.environ, "PYTHONPATH": str(TOOL_DIR / "src")},
            capture_output=True,
            text=True,
            timeout=60,
        )
        if proc.returncode not in (0, 2):
            raise SystemExit(f"kv-slo-bench CLI failed rc={proc.returncode}: {proc.stderr}")
        return json.loads(out.read_text(encoding="utf-8"))


def _fmt(value: float | None) -> str:
    if value is None:
        return "n/a"
    if float(value).is_integer():
        return f"{value:.1f}"
    return f"{value:.2f}".rstrip("0").rstrip(".")


def render(report: dict) -> str:
    rows = report["rows"]
    summary = report["summary"]
    slo = report["slo"]
    verdict = report["verdict"]
    ttft_max = max(r["ttft_ms"] for r in rows)
    tpot_vals = [r["tpot_ms"] for r in rows if r["tpot_ms"] is not None]
    tpot_max = max(tpot_vals) if tpot_vals else 0.0
    ttft_slo_line = _pct(slo["ttft_slo_ms"], ttft_max)
    tpot_slo_line = _pct(slo["tpot_slo_ms"], tpot_max)
    ttft_band_a = _pct(summary["ttft_ms"]["p50"], ttft_max)
    ttft_band_b = _pct(summary["ttft_ms"]["p95"], ttft_max)
    tpot_band_a = _pct(summary["tpot_ms"]["p50"], tpot_max)
    tpot_band_b = _pct(summary["tpot_ms"]["p95"], tpot_max)

    row_html = []
    for r in rows:
        viol = bool(r["ttft_violation"] or r["tpot_violation"])
        warn = bool(r["pressure_warning"])
        cls = "viol" if viol else ("warn" if warn else "ok")
        flags = []
        if r["ttft_violation"]:
            flags.append("ttft-viol")
        if r["tpot_violation"]:
            flags.append("tpot-viol")
        if r["pressure_warning"]:
            flags.append("pressure-warn")
        flag_txt = ", ".join(flags) if flags else "ok"
        rid = html.escape(r["request_id"], quote=True)
        host = html.escape(r["host"], quote=True)
        ttft_w = _pct(r["ttft_ms"], ttft_max)
        tpot = r["tpot_ms"]
        if tpot is None:
            tpot_bar = '<span class="bar na" style="width:0"></span>'
            tpot_val = "n/a"
        else:
            tpot_bar = f'<span class="bar" style="width:{_pct(tpot, tpot_max)}%"></span>'
            tpot_val = _fmt(tpot)
        decode_ms = round(r["latency_ms"] - r["ttft_ms"], 2)
        detail = (
            f"prompt {r['prompt_tokens']} · output {r['output_tokens']} · cached {r['cached_tokens']} · "
            f"ttft {_fmt(r['ttft_ms'])} ms · tpot {_fmt(tpot)} ms · latency {_fmt(r['latency_ms'])} ms · "
            f"decode {_fmt(decode_ms)} ms · prefix hit {r['prefix_hit_rate']} · "
            f"kv pressure {_fmt(r['kv_pressure_pct'])}%"
        )
        row_html.append(
            f'<div class="row {cls}" data-id="{rid}" data-host="{host}" data-viol="{1 if viol else 0}" '
            f'data-warn="{1 if warn else 0}" data-ttft="{_fmt(r["ttft_ms"])}" data-tpot="{_fmt(tpot) if tpot is not None else ""}">\n'
            f'  <button type="button" class="row-toggle" aria-expanded="false" aria-controls="det-{rid}">\n'
            f'    <span class="rid">{rid}</span><span class="rhost">{host}</span>\n'
            f'    <span class="track t-ttft"><span class="bar" style="width:{ttft_w}%"></span>'
            f'<span class="slo" style="left:{ttft_slo_line}%"></span></span>\n'
            f'    <span class="val">{_fmt(r["ttft_ms"])}</span>\n'
            f'    <span class="track t-tpot">{tpot_bar}<span class="slo" style="left:{tpot_slo_line}%"></span></span>\n'
            f'    <span class="val">{tpot_val}</span>\n'
            f'    <span class="flag">{flag_txt}</span>\n'
            f'  </button>\n'
            f'  <p class="detail" id="det-{rid}" hidden>{html.escape(detail)}</p>\n'
            f'</div>'
        )

    rejected = report.get("rows_rejected", [])
    zoo = "; ".join(f"line {z['line']}: {z['reason']}" for z in rejected)
    n_req = summary["requests"]
    n_viol = summary["ttft_violations"] + summary["tpot_violations"]
    pressure_rows = sum(1 for r in rows if r["pressure_warning"])
    clean_rows = sum(
        1 for r in rows if not (r["ttft_violation"] or r["tpot_violation"] or r["pressure_warning"])
    )
    viol_rows = sum(1 for r in rows if r["ttft_violation"] or r["tpot_violation"])

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>kv-slo-bench — TTFT/TPOT latency envelope</title>
<style>
:root{{color-scheme:dark}}
body{{font-family:system-ui,sans-serif;margin:0 auto;padding:1.5rem 1rem 2.5rem;max-width:1100px;color:#e9e9f2;background:#0b0d12}}
.wrap{{display:block}}
h1{{font-size:1.5rem;margin:.2rem 0 .6rem}} h2{{font-size:1.08rem;margin:1.6rem 0 .5rem}}
.badge{{padding:.15rem .6rem;border-radius:999px;font-size:.85rem;color:#fff;vertical-align:middle}}
.v-violated{{background:#b71c1c}}
.meta{{color:#b7b7c9;font-size:.86rem;margin:.2rem 0 1rem;line-height:1.5}}
.cards{{display:flex;flex-wrap:wrap;gap:.75rem}}
.card{{background:#141824;border:1px solid #2a3040;border-radius:10px;padding:.6rem .9rem;min-width:180px;flex:1 1 200px}}
.card .k{{display:block;font-size:.74rem;text-transform:uppercase;letter-spacing:.05em;color:#9aa0b4}}
.card b{{display:block;font-size:1.05rem;margin:.2rem 0}}
.card span.s{{font-size:.8rem;color:#a8aec2}}
nav.filters{{display:flex;flex-wrap:wrap;gap:.5rem;margin:1.1rem 0 .6rem}}
nav.filters button{{min-height:44px;min-width:44px;padding:.45rem .85rem;border-radius:999px;border:1px solid #3a4258;background:#141824;color:#e9e9f2;font-size:.86rem;cursor:pointer}}
nav.filters button[aria-pressed="true"]{{background:#e9e9f2;color:#0b0d12;font-weight:700}}
.hint{{color:#b7b7c9;font-size:.83rem;margin:.3rem 0 .8rem;line-height:1.5}}
.band-head{{display:grid;grid-template-columns:70px 88px minmax(0,1fr) 56px minmax(0,1fr) 56px 90px;gap:8px;align-items:center;font-size:.76rem;color:#b7b7c9;margin-bottom:6px}}
.band{{position:relative;height:10px;border-radius:999px;background:#1c2230;overflow:hidden}}
.band i{{position:absolute;top:0;bottom:0;background:linear-gradient(90deg,#4a6fa5,#81c784)}}
.rows{{display:grid;gap:6px}}
.row{{border:1px solid #2a3040;border-radius:10px;background:#141824}}
.row[hidden]{{display:none}}
.row.viol{{border-color:#b71c1c}}
.row.warn{{border-color:#b26a00}}
.row-toggle{{display:grid;grid-template-columns:64px 84px minmax(0,1fr) 56px minmax(0,1fr) 56px 88px;gap:8px;align-items:center;width:100%;min-height:44px;padding:8px 10px;border:0;border-radius:10px;background:transparent;color:inherit;font:inherit;font-size:.82rem;text-align:left;cursor:pointer}}
.row-toggle:hover,.row-toggle:focus-visible{{background:#1a2030}}
nav.filters button:focus-visible,.row-toggle:focus-visible{{outline:2px solid #9cc2ff;outline-offset:2px}}
.rid{{font-family:ui-monospace,monospace;font-weight:700}}
.rhost{{font-size:.78rem;color:#a8aec2;overflow-wrap:anywhere}}
.track{{position:relative;height:12px;border-radius:4px;background:#1c2230;overflow:hidden}}
.track .bar{{position:absolute;left:0;top:0;bottom:0;border-radius:4px;background:#4a6fa5;min-width:2px}}
.track .bar.na{{background:transparent}}
.track .slo{{position:absolute;top:0;bottom:0;width:0;border-left:2px dashed #ef9a9a}}
.t-ttft .bar{{background:#4a6fa5}}
.t-tpot .bar{{background:#6b8fbf}}
.row.viol .t-ttft .bar,.row.viol .t-tpot .bar{{background:#c62828}}
.row.warn .t-ttft .bar,.row.warn .t-tpot .bar{{background:#ef6c00}}
.val{{font-family:ui-monospace,monospace;text-align:right;font-variant-numeric:tabular-nums}}
.flag{{font-size:.72rem;color:#b7b7c9;overflow-wrap:anywhere}}
.row.viol .flag{{color:#ef9a9a;font-weight:700}}
.row.warn .flag{{color:#ffb74d;font-weight:700}}
.detail{{margin:0;padding:8px 12px 12px;border-top:1px solid #2a3040;color:#c9cede;font-size:.8rem;line-height:1.5;font-family:ui-monospace,monospace;overflow-wrap:anywhere}}
#count{{color:#b7b7c9;font-size:.82rem;margin:.2rem 0 .4rem}}
.zoo{{color:#b7b7c9;font-size:.82rem;line-height:1.5}}
footer{{margin-top:1.6rem;color:#8d93a8;font-size:.78rem}}
@media (max-width:600px){{
  .band-head{{display:none}}
  .row-toggle{{grid-template-columns:56px minmax(0,1fr) auto;gap:6px}}
  .row-toggle .track{{grid-column:1 / -1}}
  .row-toggle .val{{text-align:left}}
  .row-toggle .flag{{grid-column:1 / -1}}
}}
</style>
</head>
<body>
<main class="wrap">
<h1>kv-slo-bench <span class="badge v-violated">{html.escape(verdict)}</span></h1>
<p class="meta">source: trace:{html.escape(Path(str(report.get("source", "demo_trace.jsonl"))).name)} · schema {html.escape(str(report.get("schema", "kv_slo_bench.v1")))} · {n_req} requests · {summary["rejected"]} rejected · {summary["blank_lines"]} blank line · SLO: ttft &lt;= {slo["ttft_slo_ms"]} ms, tpot &lt;= {slo["tpot_slo_ms"]} ms, pressure warn &gt;= {slo["pressure_warn_pct"]}%</p>
<section class="cards" aria-label="Summary">
  <div class="card"><span class="k">TTFT ms</span><b>p50 {_fmt(summary["ttft_ms"]["p50"])} · p95 {_fmt(summary["ttft_ms"]["p95"])}</b><span class="s">n={summary["ttft_ms"]["n"]} · mean {_fmt(summary["ttft_ms"]["mean"])} · max {_fmt(summary["ttft_ms"]["max"])}</span></div>
  <div class="card"><span class="k">TPOT ms</span><b>p50 {_fmt(summary["tpot_ms"]["p50"])} · p95 {_fmt(summary["tpot_ms"]["p95"])}</b><span class="s">n={summary["tpot_ms"]["n"]} · mean {_fmt(summary["tpot_ms"]["mean"])} · max {_fmt(summary["tpot_ms"]["max"])}</span></div>
  <div class="card"><span class="k">SLO breaches</span><b>ttft {summary["ttft_violations"]} · tpot {summary["tpot_violations"]}</b><span class="s">pressure warns {summary["pressure_warnings"]} · prefix degraded {"yes" if summary["prefix_degraded"] else "no"}</span></div>
</section>
<nav class="filters" aria-label="Filter requests by flag">
  <button type="button" data-filter="all" aria-pressed="true">All ({n_req})</button>
  <button type="button" data-filter="viol" aria-pressed="false">SLO breach ({viol_rows})</button>
  <button type="button" data-filter="warn" aria-pressed="false">Pressure warn ({pressure_rows})</button>
  <button type="button" data-filter="ok" aria-pressed="false">Clean ({clean_rows})</button>
</nav>
<p id="count" role="status" aria-live="polite">Showing {n_req} of {n_req} requests</p>
<p class="hint">Each row splits wall-clock latency into prefill (TTFT, first token) and decode (TPOT × (output_tokens − 1)); dashed line = SLO threshold ({_fmt(slo["ttft_slo_ms"])} ms TTFT, {_fmt(slo["tpot_slo_ms"])} ms TPOT). Click a request row to expand its numbers.</p>
<h2>TTFT and TPOT by request — envelope band p50 → p95</h2>
<div class="band-head" aria-hidden="true">
  <span>request</span><span>host</span>
  <span class="band" role="img" aria-label="TTFT p50 {_fmt(summary["ttft_ms"]["p50"])} to p95 {_fmt(summary["ttft_ms"]["p95"])} ms envelope"><i style="left:{ttft_band_a}%;width:calc({ttft_band_b}% - {ttft_band_a}%)"></i></span>
  <span>ms</span>
  <span class="band" role="img" aria-label="TPOT p50 {_fmt(summary["tpot_ms"]["p50"])} to p95 {_fmt(summary["tpot_ms"]["p95"])} ms envelope"><i style="left:{tpot_band_a}%;width:calc({tpot_band_b}% - {tpot_band_a}%)"></i></span>
  <span>ms</span>
  <span>flags</span>
</div>
<div class="rows" role="list" aria-label="Per-request latency envelope">
{"".join(row_html)}
</div>
<h2>Rejected rows ({summary["rejected"]})</h2>
<p class="zoo">{html.escape(zoo)}</p>
<footer>kv-slo-bench · zero-dependency · deterministic report · {n_viol} SLO breach rows</footer>
</main>
<script>
(function(){{
  "use strict";
  var rows = Array.prototype.slice.call(document.querySelectorAll(".row"));
  var chips = Array.prototype.slice.call(document.querySelectorAll("nav.filters button"));
  var count = document.getElementById("count");
  function apply(mode){{
    var shown = 0;
    rows.forEach(function(r){{
      var viol = r.getAttribute("data-viol") === "1";
      var warn = r.getAttribute("data-warn") === "1";
      var show = mode === "all" || (mode === "viol" && viol) || (mode === "warn" && warn) || (mode === "ok" && !viol && !warn);
      r.hidden = !show;
      if (show) shown++;
    }});
    chips.forEach(function(c){{
      c.setAttribute("aria-pressed", c.getAttribute("data-filter") === mode ? "true" : "false");
    }});
    if (count) count.textContent = "Showing " + shown + " of " + rows.length + " requests";
  }}
  chips.forEach(function(c){{
    c.addEventListener("click", function(){{ apply(c.getAttribute("data-filter")); }});
  }});
  rows.forEach(function(r){{
    var btn = r.querySelector(".row-toggle");
    var det = r.querySelector(".detail");
    btn.addEventListener("click", function(){{
      var open = btn.getAttribute("aria-expanded") === "true";
      btn.setAttribute("aria-expanded", open ? "false" : "true");
      det.hidden = open;
    }});
  }});
}})();
</script>
</body>
</html>
"""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    report = _run_cli()
    rendered = render(report)
    if args.check:
        if not OUT.exists() or OUT.read_text(encoding="utf-8") != rendered:
            print(f"STALE: {OUT.relative_to(ROOT)} (re-run {Path(__file__).name})")
            return 1
        print(f"ok: {OUT.relative_to(ROOT)} in sync")
        return 0
    OUT.write_text(rendered, encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)} ({len(rendered.encode())} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
