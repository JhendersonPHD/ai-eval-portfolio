#!/usr/bin/env python3
"""pcsc — prompt-cache savings card: JSONL -> zero-CDN HTML card.

Pure-stdlib CLI. Each input line is one JSON object:
  {"model": str, "cache_hit_ratio": float in [0, 1],
   "ttft_ms_uncached": float > 0, "ttft_ms_cached": float > 0,
   "ttft_ms_cached" <= "ttft_ms_uncached",
   "requests_per_day": int >= 0}
Models are unique; rows are sorted by model for output.

Derived laws (per model):
  ttft_reduction_pct = (uncached - cached) / uncached * 100
  blended_ttft_ms    = (1 - h) * uncached + h * cached
  daily_saved_s      = requests_per_day * (uncached - cached) / 1000

Pooled law (least-squares fit of ttft_reduction_pct against
cache_hit_ratio across models; requires >= 2 records and >= 2
distinct hit ratios, else rc 2 bad_fit):
  slope_pp_per_hit = Sxy / Sxx
  intercept_pct    = mean_y - slope_pp_per_hit * mean_x
  r2               = Sxy^2 / (Sxx * Syy); 1.0 when all reductions identical
  mean_reduction_pct = mean(ttft_reduction_pct)
  total_daily_saved_s = sum(daily_saved_s)
  best/worst model   = first argmax/argmin of ttft_reduction_pct in
                       ascending model order (ties -> first).

Card: accessible inline SVG (role="img" + aria-label census, gridlines,
ticks, labelled point per model, least-squares fit line clipped to the
plot box) + per-model table (caption, th scope="col"/"row") + verdict
banner. Zero CDN: no <script>/<link>/<img>/src=/href= (the SVG xmlns
namespace is the only http string). No timestamps anywhere: output is
a pure function of the input (byte-identical across runs; html_sha256
stable).

Gate: pooled mean_reduction_pct >= --min-reduction (default 30.0,
inclusive, 1e-12 tolerance).
rc 0 PASS | rc 2 input law | rc 3 gate FAIL | rc 4 gate FAIL with
--fail-on-verdict.

rc-2 codes (11): bad_jsonl, bad_row, bad_model, bad_hit_ratio,
bad_ttft, bad_requests, bad_duplicate, bad_rows, bad_name,
bad_min_reduction, bad_fit.

Envelope schema: l3-portfolio/prompt-cache-savings-card/v1, with
html_sha256.

Adjacency: eval_cost_savings_card_html.py (JSON array -> cost-savings
HTML card), context_cache_explorer.py; pcsc differentiates with the
JSONL input law, hit-ratio vs TTFT-reduction SVG scatter + clipped
least-squares fit, and the pooled mean-reduction gate (waves 251-256
lineage).
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import math
import sys
from pathlib import Path

PREFIX = "pcsc"
SCHEMA = "l3-portfolio/prompt-cache-savings-card/v1"
RC_OK = 0
RC_INPUT = 2
RC_GATE = 3
RC_GATE_VERDICT = 4
DEFAULT_MIN_REDUCTION = 30.0
TOL = 1e-12

# SVG card geometry (viewBox 720x420).
W, H = 720, 420
ML, MR, MT, MB = 64, 24, 28, 52
PW, PH = W - ML - MR, H - MT - MB  # 632 x 340


class InputError(Exception):
    def __init__(self, code: str, msg: str) -> None:
        super().__init__(msg)
        self.code = code


def _num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def load_records(path: Path) -> list[dict]:
    if not path.is_file():
        raise InputError("bad_name", f"input not a file: {path}")
    recs: list[dict] = []
    seen: set[str] = set()
    for ln, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as e:
            raise InputError("bad_jsonl", f"line {ln}: {e}") from e
        if not isinstance(obj, dict):
            raise InputError("bad_row", f"line {ln}: not an object")
        model = obj.get("model")
        if not isinstance(model, str) or not model.strip():
            raise InputError("bad_model", f"line {ln}: model")
        model = model.strip()
        h = obj.get("cache_hit_ratio")
        if not _num(h) or not (0.0 <= float(h) <= 1.0):
            raise InputError("bad_hit_ratio", f"line {ln}: cache_hit_ratio {h!r}")
        u = obj.get("ttft_ms_uncached")
        c = obj.get("ttft_ms_cached")
        if not _num(u) or float(u) <= 0.0:
            raise InputError("bad_ttft", f"line {ln}: ttft_ms_uncached {u!r}")
        if not _num(c) or float(c) <= 0.0:
            raise InputError("bad_ttft", f"line {ln}: ttft_ms_cached {c!r}")
        if float(c) > float(u):
            raise InputError("bad_ttft", f"line {ln}: cached > uncached")
        q = obj.get("requests_per_day")
        if not isinstance(q, int) or isinstance(q, bool) or q < 0:
            raise InputError("bad_requests", f"line {ln}: requests_per_day {q!r}")
        if model in seen:
            raise InputError("bad_duplicate", f"line {ln}: duplicate model {model}")
        seen.add(model)
        recs.append({"model": model, "cache_hit_ratio": float(h),
                     "ttft_ms_uncached": float(u), "ttft_ms_cached": float(c),
                     "requests_per_day": q})
    if not recs:
        raise InputError("bad_rows", "no records")
    recs.sort(key=lambda r: r["model"])
    return recs


def derive(r: dict) -> dict:
    u, c, h = r["ttft_ms_uncached"], r["ttft_ms_cached"], r["cache_hit_ratio"]
    return {
        "ttft_reduction_pct": (u - c) / u * 100.0,
        "blended_ttft_ms": (1.0 - h) * u + h * c,
        "daily_saved_s": r["requests_per_day"] * (u - c) / 1000.0,
    }


def pooled_fit(recs: list[dict]) -> dict:
    n = len(recs)
    if n < 2:
        raise InputError("bad_fit", f"need >= 2 records for a fit, got {n}")
    xs = [r["cache_hit_ratio"] for r in recs]
    ys = [derive(r)["ttft_reduction_pct"] for r in recs]
    if len(set(xs)) < 2:
        raise InputError("bad_fit", "all hit ratios identical")
    mx = sum(xs) / n
    my = sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    syy = sum((y - my) ** 2 for y in ys)
    slope = sxy / sxx
    intercept = my - slope * mx
    r2 = 1.0 if syy == 0.0 else (sxy * sxy) / (sxx * syy)
    return {"slope_pp_per_hit": slope, "intercept_pct": intercept, "r2": r2}


def y_max_of(ys: list[float]) -> float:
    m = max(ys) if ys else 0.0
    if m <= 0.0:
        return 10.0
    return float(math.ceil(m / 10.0) * 10)


def _clip_y(x0: float, y0: float, x1: float, y1: float, lo: float, hi: float):
    """Clip a segment (x endpoints already inside [0, 1]) to y in [lo, hi]."""
    dy = y1 - y0
    if dy == 0.0:
        if y0 < lo or y0 > hi:
            return None
        return (x0, y0, x1, y1)
    ta, tb = (lo - y0) / dy, (hi - y0) / dy
    if ta > tb:
        ta, tb = tb, ta
    t0, t1 = max(0.0, ta), min(1.0, tb)
    if t0 > t1:
        return None
    return (x0 + t0 * (x1 - x0), y0 + t0 * dy,
            x0 + t1 * (x1 - x0), y0 + t1 * dy)


def build_svg(rows: list[dict], fit: dict, ymax: float) -> str:
    def X(h_pct: float) -> float:
        return ML + h_pct / 100.0 * PW

    def Y(v: float) -> float:
        return MT + PH - (v / ymax) * PH

    aria = ("Scatter plot of TTFT reduction percent versus prompt-cache hit "
            f"ratio percent for {len(rows)} models; least-squares fit slope "
            f"{fit['slope_pp_per_hit']:.2f} percentage points per full hit "
            f"ratio, R squared {fit['r2']:.3f}.")
    parts: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" '
        f'role="img" aria-label="{aria}">'
    ]
    for xt in (0, 25, 50, 75, 100):
        x = X(xt)
        parts.append(f'<line class="pcsc-grid" x1="{x:.2f}" y1="{MT}" '
                     f'x2="{x:.2f}" y2="{MT + PH}"/>')
        parts.append(f'<text class="pcsc-tick" x="{x:.2f}" '
                     f'y="{MT + PH + 18}" text-anchor="middle">{xt}</text>')
    for k in range(5):
        yv = ymax * k / 4.0
        y = Y(yv)
        parts.append(f'<line class="pcsc-grid" x1="{ML}" y1="{y:.2f}" '
                     f'x2="{ML + PW}" y2="{y:.2f}"/>')
        parts.append(f'<text class="pcsc-tick" x="{ML - 8}" y="{y + 4:.2f}" '
                     f'text-anchor="end">{yv:g}</text>')
    parts.append(f'<line class="pcsc-axis" x1="{ML}" y1="{MT}" x2="{ML}" '
                 f'y2="{MT + PH}"/>')
    parts.append(f'<line class="pcsc-axis" x1="{ML}" y1="{MT + PH}" '
                 f'x2="{ML + PW}" y2="{MT + PH}"/>')
    parts.append(f'<text class="pcsc-axis-label" x="{ML + PW / 2:.1f}" '
                 f'y="{H - 12}" text-anchor="middle">'
                 f'prompt-cache hit ratio (%)</text>')
    parts.append(f'<text class="pcsc-axis-label" transform="translate(16 '
                 f'{MT + PH / 2:.1f}) rotate(-90)" text-anchor="middle">'
                 f'TTFT reduction (%)</text>')
    a, b = fit["intercept_pct"], fit["slope_pp_per_hit"]
    seg = _clip_y(X(0.0), a, X(1.0), a + b, 0.0, ymax)
    if seg:
        parts.append(f'<line class="pcsc-fit" x1="{seg[0]:.2f}" '
                     f'y1="{seg[1]:.2f}" x2="{seg[2]:.2f}" y2="{seg[3]:.2f}"/>')
    for r in rows:
        d = r["_derived"]
        m = html.escape(r["model"])
        cx, cy = X(r["cache_hit_ratio"] * 100.0), Y(d["ttft_reduction_pct"])
        parts.append(
            f'<circle class="pcsc-pt" cx="{cx:.2f}" cy="{cy:.2f}" r="5">'
            f"<title>{m}: hit {r['cache_hit_ratio']:g}, reduction "
            f"{d['ttft_reduction_pct']:.1f}%</title></circle>")
        ly = cy + 18 if cy < MT + PH - 24 else cy - 10
        parts.append(f'<text class="pcsc-pt-label" x="{cx:.2f}" y="{ly:.2f}" '
                     f'text-anchor="middle">{m}</text>')
    parts.append("</svg>")
    return "\n".join(parts)


def build_html(rows, fit, mean_red, total_saved, best, worst,
               gate_min, passed) -> str:
    ymax = y_max_of([r["_derived"]["ttft_reduction_pct"] for r in rows])
    svg = build_svg(rows, fit, ymax)
    vcls = "pcsc-pass" if passed else "pcsc-fail"
    vword = "PASS" if passed else "FAIL"
    verdict = (f"{vword} — pooled mean TTFT reduction {mean_red:.4g}% vs "
               f"gate {gate_min:g}% (n={len(rows)} models; best "
               f"{html.escape(best['model'])} "
               f"{best['_derived']['ttft_reduction_pct']:.4g}%, worst "
               f"{html.escape(worst['model'])} "
               f"{worst['_derived']['ttft_reduction_pct']:.4g}%)")
    head_cols = ["model", "hit ratio", "TTFT uncached (ms)",
                 "TTFT cached (ms)", "reduction (%)", "blended (ms)",
                 "req/day", "saved (s/day)"]
    thead = "".join(f'<th scope="col">{c}</th>' for c in head_cols)
    trs = []
    for r in rows:
        d = r["_derived"]
        tds = (f'<th scope="row">{html.escape(r["model"])}</th>'
               f"<td>{r['cache_hit_ratio']:g}</td>"
               f"<td>{r['ttft_ms_uncached']:g}</td>"
               f"<td>{r['ttft_ms_cached']:g}</td>"
               f"<td>{d['ttft_reduction_pct']:.2f}</td>"
               f"<td>{d['blended_ttft_ms']:g}</td>"
               f"<td>{r['requests_per_day']}</td>"
               f"<td>{d['daily_saved_s']:g}</td>")
        trs.append(f"<tr>{tds}</tr>")
    tbody = "\n".join(trs)
    caption = (f"Per-model prompt-cache TTFT savings (n={len(rows)}); "
               f"total saved {total_saved:g} s/day")
    figcap = (f"TTFT reduction vs prompt-cache hit ratio — {len(rows)} "
              f"models, least-squares fit (slope {fit['slope_pp_per_hit']:.4g} "
              f"pp per full hit ratio, R² {fit['r2']:.4g}); y-axis "
              f"0–{ymax:g}%.")
    css = """
:root{color-scheme:dark}
body{margin:0;background:#0b0d12;color:#e6e9f0;font:16px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif}
.pcsc-wrap{max-width:880px;margin:0 auto;padding:24px 16px 48px}
.pcsc-card{background:#12151d;border:1px solid #232838;border-radius:12px;padding:20px}
h1{font-size:1.3rem;margin:0 0 12px}
.pcsc-verdict{padding:10px 14px;border-radius:8px;font-weight:600;margin:0 0 16px}
.pcsc-pass{background:#0f2417;color:#7ee2a8;border:1px solid #1d4a30}
.pcsc-fail{background:#2a1416;color:#f2a0a6;border:1px solid #5a2429}
figure{margin:0 0 16px}
figcaption{font-size:.85rem;color:#9aa3b8;margin-bottom:8px}
svg{width:100%;height:auto;background:#0e1119;border:1px solid #232838;border-radius:8px}
.pcsc-grid{stroke:#232838;stroke-width:1}
.pcsc-axis{stroke:#4a5268;stroke-width:1.5}
.pcsc-tick{fill:#9aa3b8;font-size:11px}
.pcsc-axis-label{fill:#c3cad9;font-size:12px}
.pcsc-pt{fill:#5ad1e6;stroke:#0e1119;stroke-width:1.5}
.pcsc-pt-label{fill:#e6e9f0;font-size:11px}
.pcsc-fit{stroke:#f2b25c;stroke-width:2;stroke-dasharray:6 4}
table{border-collapse:collapse;width:100%;font-size:.85rem}
caption{text-align:left;color:#9aa3b8;padding:6px 0;font-size:.85rem}
th,td{border:1px solid #232838;padding:6px 8px;text-align:right}
th[scope="row"],td:first-child{text-align:left}
thead th{background:#161b27;color:#c3cad9}
.pcsc-foot{color:#6b7488;font-size:.75rem;margin-top:14px}
"""
    html_sha = hashlib.sha256(svg.encode("utf-8")).hexdigest()
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>pcsc — prompt-cache savings card</title>
<style>{css}</style>
</head>
<body>
<main class="pcsc-wrap">
<section class="pcsc-card">
<h1>Prompt-cache savings card</h1>
<p class="pcsc-verdict {vcls}">{verdict}</p>
<figure>
<figcaption>{figcap}</figcaption>
{svg}
</figure>
<table>
<caption>{caption}</caption>
<thead><tr>{thead}</tr></thead>
<tbody>
{tbody}
</tbody>
</table>
<p class="pcsc-foot">schema {SCHEMA} · svg_sha256 {html_sha[:16]}… · {PREFIX} · zero CDN</p>
</section>
</main>
</body>
</html>
"""


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        prog=PREFIX, description="prompt-cache savings card: JSONL -> HTML")
    ap.add_argument("input", type=Path)
    ap.add_argument("--out", type=Path, default=None,
                    help="HTML card path (default: <input stem>.card.html)")
    ap.add_argument("--json", dest="json_out", type=Path, default=None,
                    help="envelope path (default: <out stem>.json)")
    ap.add_argument("--min-reduction", type=float,
                    default=DEFAULT_MIN_REDUCTION,
                    help="pooled mean-reduction gate, percent (default 30)")
    ap.add_argument("--fail-on-verdict", action="store_true",
                    help="exit 4 (not 3) when the gate fails")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)
    if not math.isfinite(args.min_reduction):
        print(f"{PREFIX}: bad_min_reduction: {args.min_reduction!r}",
              file=sys.stderr)
        return RC_INPUT
    try:
        recs = load_records(args.input)
        for r in recs:
            r["_derived"] = derive(r)
        fit = pooled_fit(recs)
    except InputError as e:
        print(f"{PREFIX}: {e.code}: {e}", file=sys.stderr)
        return RC_INPUT
    ys = [r["_derived"]["ttft_reduction_pct"] for r in recs]
    mean_red = sum(ys) / len(ys)
    total_saved = sum(r["_derived"]["daily_saved_s"] for r in recs)
    passed = mean_red >= args.min_reduction - TOL
    best = max(recs, key=lambda r: r["_derived"]["ttft_reduction_pct"])
    worst = min(recs, key=lambda r: r["_derived"]["ttft_reduction_pct"])
    out = args.out if args.out else args.input.with_suffix(".card.html")
    json_path = (args.json_out if args.json_out
                 else out.with_suffix(".json"))
    html_text = build_html(recs, fit, mean_red, total_saved, best, worst,
                           args.min_reduction, passed)
    env = {
        "schema": SCHEMA,
        "tool": PREFIX,
        "n_records": len(recs),
        "models": [r["model"] for r in recs],
        "per_model": [
            {"model": r["model"],
             "cache_hit_ratio": r["cache_hit_ratio"],
             "ttft_ms_uncached": r["ttft_ms_uncached"],
             "ttft_ms_cached": r["ttft_ms_cached"],
             "requests_per_day": r["requests_per_day"],
             **r["_derived"]}
            for r in recs],
        "pooled": {
            "slope_pp_per_hit": fit["slope_pp_per_hit"],
            "slope_pp_per_10pp_hit": fit["slope_pp_per_hit"] / 10.0,
            "intercept_pct": fit["intercept_pct"],
            "r2": fit["r2"],
            "mean_reduction_pct": mean_red,
            "total_daily_saved_s": total_saved,
        },
        "extremes": {
            "best_model": best["model"],
            "best_reduction_pct": best["_derived"]["ttft_reduction_pct"],
            "worst_model": worst["model"],
            "worst_reduction_pct": worst["_derived"]["ttft_reduction_pct"],
        },
        "gate": {"min_reduction": args.min_reduction, "passed": passed},
        "verdict": "PASS" if passed else "FAIL",
        "html_sha256": hashlib.sha256(html_text.encode("utf-8")).hexdigest(),
        "seed": SEED,
        "seed_policy": SEED_POLICY,
        "config": benchmark_config(),
        "config_sha256": config_sha256(),
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html_text, encoding="utf-8")
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(env, indent=2) + "\n", encoding="utf-8")
    if not args.quiet:
        print(f"{PREFIX}: {env['verdict']} n={len(recs)} "
              f"mean_reduction={mean_red:.4g}% gate={args.min_reduction:g}% "
              f"slope={fit['slope_pp_per_hit']:.4g}pp r2={fit['r2']:.4g} "
              f"-> {out} (+{json_path})")
    if passed:
        return RC_OK
    return RC_GATE_VERDICT if args.fail_on_verdict else RC_GATE


# --- prompt-cache gate provenance API (verify_prompt_cache_repro.py) -----
SEED = None  # unseeded deterministic tool - no RNG
SEED_POLICY = (
    "unseeded deterministic savings calculator - pure closed-form TTFT reduction "
    "and OLS fit over pinned JSONL input; no RNG; clock-free deterministic result.json"
)
ARTIFACT_METADATA_FIELDS = ("seed", "seed_policy", "config", "config_sha256")


def _canonical_order(value):
    if isinstance(value, dict):
        ordered = sorted(value.items(), key=lambda kv: kv[0].encode("utf-16-be"))
        return {k: _canonical_order(v) for k, v in ordered}
    if isinstance(value, list):
        return [_canonical_order(item) for item in value]
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


def benchmark_config() -> dict:
    return {
        "schema": SCHEMA,
        "tool": PREFIX,
        "default_min_reduction": DEFAULT_MIN_REDUCTION,
    }


def config_sha256() -> str:
    payload = json.dumps(
        _canonical_order(benchmark_config()),
        sort_keys=False, separators=(",", ":"), ensure_ascii=False,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


if __name__ == "__main__":
    sys.exit(main())