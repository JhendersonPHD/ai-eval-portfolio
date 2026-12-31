#!/usr/bin/env python3
"""Build the zero-CDN interactive judge-drift-check Cohen's-kappa and
calibration-drift demo from the tool's own CLI JSON report (sub4 wave 247).

The demo is rendered from a live ``judge-drift-check --fixture --json-out``
run; ``--check`` regenerates and compares byte-for-byte with the committed
``site/judge-drift-kappa-demo.html`` so the demo cannot drift from the tool.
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
TOOL_DIR = ROOT.parent / "oss-tools" / "judge-drift-check"
OUT = ROOT / "site" / "judge-drift-kappa-demo.html"


def run_cli() -> tuple[int, dict]:
    with tempfile.TemporaryDirectory() as tmp:
        js = Path(tmp) / "summary.json"
        proc = subprocess.run(
            [
                sys.executable,
                "-m",
                "judge_drift_check.cli",
                "--fixture",
                "--json-out",
                str(js),
            ],
            cwd=TOOL_DIR,
            env={**os.environ, "PYTHONPATH": str(TOOL_DIR / "src")},
            capture_output=True,
            text=True,
            timeout=60,
        )
        if proc.returncode not in (0, 1, 2, 64):
            raise SystemExit(f"judge-drift-check CLI failed rc={proc.returncode}: {proc.stderr}")
        raw = json.loads(js.read_text(encoding="utf-8"))
    return proc.returncode, raw


def num(value, digits: int = 3) -> str:
    if value is None:
        return "n/a"
    return f"{value:.{digits}f}"


def pct(value) -> str:
    if value is None:
        return "n/a"
    return f"{value * 100:.1f}%"


def signed(value, digits: int = 3) -> str:
    if value is None:
        return "n/a"
    return f"{value:+.{digits}f}"


def kappa_class(kappa: float) -> str:
    if kappa >= 0.60:
        return "ok"
    if kappa >= 0.40:
        return "warn"
    return "viol"


def alpha_class(alpha: float) -> str:
    if alpha >= 0.80:
        return "ok"
    if alpha >= 0.60:
        return "warn"
    return "viol"


def rubric_band(alpha: float) -> str:
    if alpha >= 0.80:
        return "reliable"
    if alpha >= 0.60:
        return "tentative"
    return "unreliable"


def bar_geometry(value: float, lo: float = -1.0, hi: float = 1.0) -> tuple[float, float]:
    """Return (left_percent, width_percent) for a value on a [lo, hi] axis."""
    clamped = max(lo, min(hi, value))
    if clamped >= 0:
        left = (0.0 - lo) / (hi - lo) * 100.0
        width = clamped / (hi - lo) * 100.0
    else:
        left = clamped / (hi - lo) * 100.0
        width = abs(clamped) / (hi - lo) * 100.0
    return round(left, 2), round(width, 2)


CSS = """
:root{--bg:#0b1020;--panel:#121a2e;--line:#26324d;--fg:#e6ecf7;--muted:#9aa8c0;--accent:#7aa2ff;--ok:#37d67a;--warn:#f7b955;--viol:#ff6b6b}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);font:14px/1.5 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
.wrap{max-width:980px;margin:0 auto;padding:18px}
h1{font-size:22px;margin:0 0 6px;display:flex;gap:10px;align-items:center;flex-wrap:wrap}
h2{font-size:16px;margin:26px 0 8px;border-bottom:1px solid var(--line);padding-bottom:6px}
.badge{font-size:11px;letter-spacing:.08em;padding:3px 8px;border-radius:6px;border:1px solid var(--line);text-transform:uppercase}
.v-block{background:#3b1420;border-color:#7a2233;color:#ff8b8b}
.v-ok{background:#0e2e1e;border-color:#1d6a43;color:var(--ok)}
.v-warn{background:#33270c;border-color:#7a5a17;color:var(--warn)}
.v-viol{background:#331111;border-color:#7a2222;color:var(--viol)}
.meta{color:var(--muted);font-size:12px;margin:0 0 14px;word-break:break-word}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:10px;margin:12px 0}
.card{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:10px 12px}
.card .k{display:block;font-size:11px;color:var(--muted);text-transform:uppercase;letter-spacing:.06em}
.card b{font-size:20px;display:block;margin:2px 0}
.card .s{font-size:11px;color:var(--muted)}
nav.filters{display:flex;gap:8px;flex-wrap:wrap;margin:10px 0}
nav.filters button{min-height:44px;padding:8px 12px;background:var(--panel);color:var(--fg);border:1px solid var(--line);border-radius:8px;font:inherit;cursor:pointer}
nav.filters button[aria-pressed="true"]{border-color:var(--accent);background:#1b2a4d}
.count{color:var(--muted);font-size:12px;margin:0 0 8px}
.rowlist{display:flex;flex-direction:column;gap:8px}
.row{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:8px 10px}
.row.off{display:none}
.row.viol{border-left:4px solid var(--viol)}
.row.warn{border-left:4px solid var(--warn)}
.row.ok{border-left:4px solid var(--ok)}
.rowline{display:flex;flex-wrap:wrap;gap:8px;align-items:center;width:100%}
.rowline .grow{flex:1}
.row-toggle{min-height:44px;min-width:44px;padding:8px 12px;background:#1b2a4d;color:var(--fg);border:1px solid var(--accent);border-radius:8px;font:inherit;cursor:pointer}
.detail{color:var(--muted);font-size:12px;margin:8px 0 0;border-top:1px dashed var(--line);padding-top:8px}
.bar{position:relative;height:10px;background:#0e1526;border:1px solid var(--line);border-radius:5px;overflow:hidden;min-width:110px;flex:1}
.bar i{position:absolute;top:0;bottom:0;display:block}
.bar i.neg{background:var(--viol)}
.bar i.pos-ok{background:var(--ok)}
.bar i.pos-warn{background:var(--warn)}
.bar i.pos-viol{background:var(--viol)}
.kappa{min-width:52px;text-align:right;font-weight:700}
.axis{display:flex;justify-content:space-between;color:var(--muted);font-size:11px;margin-top:4px}
.legend{display:flex;gap:12px;flex-wrap:wrap;font-size:11px;color:var(--muted);margin-top:6px}
.dot{display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:4px;vertical-align:middle}
.dot.ok{background:var(--ok)}.dot.warn{background:var(--warn)}.dot.viol{background:var(--viol)}
.sig{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:8px 10px;display:flex;gap:8px;align-items:flex-start}
.sig.off{display:none}
.sig .code{font-weight:700;min-width:62px;color:var(--viol)}
.sig .msg{flex:1;font-size:12px}
.back{color:var(--accent);display:inline-block;min-height:44px;line-height:44px;margin-bottom:6px}
@media (max-width:420px){.cards{grid-template-columns:1fr 1fr}.rowline{align-items:flex-start}.bar{min-width:80px}}
"""


def render(report: dict) -> str:
    counts = report["counts"]
    pos = report["position"]
    rel = report["reliability"]
    agreement = report["agreement"]
    checkpoints = report["checkpoints"]
    rubrics = report["rubrics"]
    signals = report["signals"]
    decision = report["decision"]
    score = report["score"]

    mean_kappa = sum(p["kappa"] for p in agreement if p["kappa"] is not None) / max(
        1, sum(1 for p in agreement if p["kappa"] is not None)
    )
    rubric_vals = [r["alpha"] for r in rubrics if r["alpha"] is not None]
    rubric_delta = max((r["alpha_delta"] for r in rubrics if r["alpha_delta"] is not None), key=abs)
    max_rubric = max(rubrics, key=lambda r: abs(r["alpha_delta"] or 0.0))
    drift_cp = [c for c in checkpoints if c["alpha_drift"] is not None][0]

    pair_rows = []
    for p in agreement:
        cls = kappa_class(p["kappa"])
        pair_rows.append(
            f'<div class="row {cls}" data-kind="pair" data-kappa="{p["kappa"]:.6f}">'
            f'<div class="rowline"><span class="grow">{html.escape(p["rater_a"])} vs {html.escape(p["rater_b"])}</span>'
            f'<span class="bar"><i class="pos-{cls}" style="left:50%;width:{max(0.0, p["kappa"]) / 2 * 100:.1f}%"></i></span>'
            f'<span class="kappa">{p["kappa"]:.3f}</span>'
            f'<button type="button" class="row-toggle" aria-expanded="false" aria-controls="det-{html.escape(p["rater_a"])}-{html.escape(p["rater_b"])}">Details</button></div>'
            f'<p class="detail" id="det-{html.escape(p["rater_a"])}-{html.escape(p["rater_b"])}" hidden>'
            f'Cohen kappa {p["kappa"]:.3f} (own marginals) · Krippendorff alpha {p["alpha"]:.3f} (pooled marginals) · shared items {p["shared_items"]}</p></div>'
        )

    cp_rows = []
    for idx, c in enumerate(checkpoints):
        cls = alpha_class(c["alpha"])
        drift = c["alpha_drift"]
        drift_txt = "baseline" if drift is None else f"drift {signed(drift)}"
        left, width = bar_geometry(c["alpha"])
        cp_rows.append(
            f'<div class="row {cls}" data-kind="checkpoint" data-alpha="{c["alpha"]:.6f}">'
            f'<div class="rowline"><span class="grow">{html.escape(c["name"])} · alpha {c["alpha"]:.3f} ({rubric_band(c["alpha"])})</span>'
            f'<span class="bar"><i class="{"neg" if c["alpha"] < 0 else "pos-" + cls}" style="left:{left}%;width:{width}%"></i></span>'
            f'<span class="kappa">{drift_txt}</span>'
            f'<button type="button" class="row-toggle" aria-expanded="false" aria-controls="det-cp-{idx}">Details</button></div>'
            f'<p class="detail" id="det-cp-{idx}" hidden>judgments {c["judgments"]} · pairable items {c["pairable_items"]} · raters {c["raters"]} · flip rate {pct(c["flip_rate"])} ({c["flips"]}/{c["flip_pairs"]}) · mean longer-win rate {pct(c["mean_longer_win_rate"])}</p></div>'
        )

    rubric_rows = []
    for r in rubrics:
        cls = alpha_class(r["alpha"])
        left, width = bar_geometry(r["alpha"])
        delta = r["alpha_delta"]
        delta_txt = "default" if delta is None else f"delta {signed(delta)}"
        rubric_rows.append(
            f'<div class="row {cls}" data-kind="rubric" data-alpha="{r["alpha"]:.6f}">'
            f'<div class="rowline"><span class="grow">{html.escape(r["variant"])} · alpha {r["alpha"]:.3f}</span>'
            f'<span class="bar"><i class="{"neg" if r["alpha"] < 0 else "pos-" + cls}" style="left:{left}%;width:{width}%"></i></span>'
            f'<span class="kappa">{delta_txt}</span>'
            f'<button type="button" class="row-toggle" aria-expanded="false" aria-controls="det-rub-{html.escape(r["variant"])}">Details</button></div>'
            f'<p class="detail" id="det-rub-{html.escape(r["variant"])}" hidden>band {rubric_band(r["alpha"])} · delta {signed(delta)} · pairable items {r["pairable_items"]} · raters {r["raters"]}</p></div>'
        )

    pos_verb = [s for s in signals if s["code"].startswith(("POS", "VERB"))]
    rel_rub = [s for s in signals if not s["code"].startswith(("POS", "VERB"))]
    sig_rows = []
    for s in signals:
        bucket = "posverb" if s["code"].startswith(("POS", "VERB")) else "rel"
        sev_cls = "viol" if s["severity"] == "block" else "warn"
        sig_rows.append(
            f'<div class="sig" data-bucket="{bucket}"><span class="code v-{sev_cls}">{html.escape(s["code"])}</span>'
            f'<span class="msg">{html.escape(s["message"])}</span></div>'
        )

    flips_txt = pct(pos["flip_rate"])
    return f"""<!DOCTYPE html>
<html lang="en" data-theme="dark">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>judge-drift-check — Cohen's kappa &amp; calibration drift demo</title>
<style>{CSS}</style>
</head>
<body>
<main class="wrap">
<a class="back" href="judge-inter-run-consistency.html">← CS 07 judge inter-run consistency</a>
<h1>judge-drift-check <span class="badge v-{html.escape(decision)}">{html.escape(decision.upper())}</span></h1>
<p class="meta">source: fixture:judgments.json · items {counts["items"]} · judgments {counts["judgments"]} · raters {counts["raters"]} · swap pairs {counts["flip_pairs"]} ({counts["flips"]} flips, {flips_txt}) · score {score} · signals: {counts["signals_block"]} block / {counts["signals_warn"]} warn · thresholds: alpha ≥ 0.80 reliable, ≥ 0.667 tentative; flip block > 25%; calibration drift block ≥ 0.30; rubric |Δalpha| block ≥ 0.25</p>

<section class="cards" aria-label="Summary">
  <div class="card"><span class="k">Mean Cohen kappa</span><b>{mean_kappa:.3f}</b><span class="s">3 rater pairs · own marginals</span></div>
  <div class="card"><span class="k">Krippendorff alpha</span><b>{rel["alpha"]:.3f}</b><span class="s">{rel["band"]} · pooled marginals</span></div>
  <div class="card"><span class="k">Swap flips</span><b>{flips_txt}</b><span class="s">{pos["flips"]} / {pos["pairs"]} pairs · block &gt; 25%</span></div>
  <div class="card"><span class="k">Calibration drift</span><b>{signed(drift_cp["alpha_drift"])}</b><span class="s">{html.escape(drift_cp["name"])} vs baseline · block ≥ 0.30</span></div>
  <div class="card"><span class="k">Rubric max |Δalpha|</span><b>{abs(rubric_delta):.3f}</b><span class="s">{html.escape(max_rubric["variant"])} · block ≥ 0.25</span></div>
  <div class="card"><span class="k">Decision score</span><b>{score}</b><span class="s">{counts["signals_block"]} block signals</span></div>
</section>

<h2>Cohen's kappa &amp; pairwise alpha — 3 rater pairs</h2>
<nav class="filters" aria-label="Filter rater pairs by kappa band">
  <button type="button" data-pairfilter="all" aria-pressed="true">All pairs ({len(agreement)})</button>
  <button type="button" data-pairfilter="high" aria-pressed="false">kappa ≥ 0.60 ({sum(1 for p in agreement if p["kappa"] >= 0.60)})</button>
  <button type="button" data-pairfilter="low" aria-pressed="false">kappa &lt; 0.40 ({sum(1 for p in agreement if p["kappa"] < 0.40)})</button>
</nav>
<p class="count" id="pair-count" role="status" aria-live="polite">Showing {len(agreement)} of {len(agreement)} rater pairs</p>
<div class="rowlist" id="pairs">
{''.join(pair_rows)}
</div>
<p class="legend"><span><i class="dot ok"></i>kappa ≥ 0.60</span><span><i class="dot warn"></i>0.40 – 0.60</span><span><i class="dot viol"></i>kappa &lt; 0.40</span><span>bar axis: 0 to 1 (own marginals)</span></p>

<h2>Checkpoint calibration drift — baseline vs run-2</h2>
<p class="count">Each checkpoint's alpha is compared against the baseline; CAL-001 blocks when |drift| ≥ 0.30 or the reliability band shifts.</p>
<div class="rowlist" id="checkpoints">
{''.join(cp_rows)}
</div>

<h2>Rubric-swap sensitivity — 4 canonical-label policies</h2>
<p class="count">Bars span −1 to +1 alpha; dashed thresholds at 0.667 (tentative) and 0.80 (reliable).</p>
<div class="rowlist" id="rubrics">
{''.join(rubric_rows)}
</div>
<div class="axis"><span>−1.0</span><span>0.0</span><span>0.667</span><span>0.80</span><span>+1.0</span></div>

<h2>Signals — {len(signals)} ({counts["signals_block"]} block, {counts["signals_warn"]} warn)</h2>
<nav class="filters" aria-label="Filter signals by family">
  <button type="button" data-sigfilter="all" aria-pressed="true">All signals ({len(signals)})</button>
  <button type="button" data-sigfilter="posverb" aria-pressed="false">Position &amp; verbosity ({len(pos_verb)})</button>
  <button type="button" data-sigfilter="rel" aria-pressed="false">Reliability, calibration &amp; rubric ({len(rel_rub)})</button>
</nav>
<p class="count" id="sig-count" role="status" aria-live="polite">Showing {len(signals)} of {len(signals)} signals</p>
<div class="rowlist" id="signals">
{''.join(sig_rows)}
</div>
<p class="legend">Verdict ladder: <span class="badge v-ok">PASS</span> <span class="badge v-warn">WARN</span> <span class="badge v-viol">BLOCK</span> — exit codes 0 / 1 / 2; usage error 64.</p>
</main>
<script>
(function(){{
  function bindToggle(root, btnSel){{
    root.querySelectorAll(btnSel).forEach(function(btn){{
      btn.addEventListener("click", function(){{
        var row = btn.closest(".row");
        var det = row.querySelector(".detail");
        var open = det.hasAttribute("hidden");
        if(open){{ det.removeAttribute("hidden"); }} else {{ det.setAttribute("hidden",""); }}
        btn.setAttribute("aria-expanded", open ? "true" : "false");
        btn.textContent = open ? "Hide" : "Details";
      }});
    }});
  }}
  bindToggle(document, ".row-toggle");

  var pairBtns = document.querySelectorAll("[data-pairfilter]");
  var pairRows = Array.prototype.slice.call(document.querySelectorAll('#pairs .row'));
  function applyPairs(mode){{
    var shown = 0;
    pairRows.forEach(function(row){{
      var k = parseFloat(row.getAttribute("data-kappa"));
      var keep = mode === "all" || (mode === "high" && k >= 0.60) || (mode === "low" && k < 0.40);
      row.classList.toggle("off", !keep);
      if(keep) shown++;
    }});
    document.getElementById("pair-count").textContent = "Showing " + shown + " of " + pairRows.length + " rater pairs";
  }}
  pairBtns.forEach(function(btn){{
    btn.addEventListener("click", function(){{
      pairBtns.forEach(function(b){{ b.setAttribute("aria-pressed", b === btn ? "true" : "false"); }});
      applyPairs(btn.getAttribute("data-pairfilter"));
    }});
  }});

  var sigBtns = document.querySelectorAll("[data-sigfilter]");
  var sigRows = Array.prototype.slice.call(document.querySelectorAll('#signals .sig'));
  function applySigs(mode){{
    var shown = 0;
    sigRows.forEach(function(row){{
      var keep = mode === "all" || row.getAttribute("data-bucket") === mode;
      row.classList.toggle("off", !keep);
      if(keep) shown++;
    }});
    document.getElementById("sig-count").textContent = "Showing " + shown + " of " + sigRows.length + " signals";
  }}
  sigBtns.forEach(function(btn){{
    btn.addEventListener("click", function(){{
      sigBtns.forEach(function(b){{ b.setAttribute("aria-pressed", b === btn ? "true" : "false"); }});
      applySigs(btn.getAttribute("data-sigfilter"));
    }});
  }});
}})();
</script>
</body>
</html>
"""


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true", help="verify committed demo equals fresh render")
    args = ap.parse_args(argv)
    rc, report = run_cli()
    rendered = render(report)
    if args.check:
        current = OUT.read_text(encoding="utf-8") if OUT.exists() else ""
        if current != rendered:
            print(f"DRIFT: {OUT} does not match a fresh judge-drift-check render (rc={rc})", file=sys.stderr)
            return 1
        print(f"ok: {OUT.relative_to(ROOT)} in sync (rc={rc}, {len(rendered.encode('utf-8'))} bytes)")
        return 0
    OUT.write_text(rendered, encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)} ({len(rendered.encode('utf-8'))} bytes, CLI rc={rc})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
