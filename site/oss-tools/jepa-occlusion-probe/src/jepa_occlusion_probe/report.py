"""Zero-CDN HTML + JSON renderers. No clock; deterministic output."""

import html as _html
import json
from typing import List

from .model import BenchReport

STYLE = """
:root{--bg:#0d1117;--panel:#161b22;--mut:#8b949e;--txt:#e6edf3;--line:#30363d;--ok:#3fb950;--warn:#d29922;--bad:#f85149;--acc:#4da3ff}
body{background:var(--bg);color:var(--txt);font:14px/1.55 system-ui,-apple-system,sans-serif;margin:0;padding:24px;max-width:980px}
h1{font-size:19px;margin:0 0 4px}h2{font-size:15px;margin:26px 0 8px;color:var(--mut);text-transform:uppercase;letter-spacing:.06em}
.banner{border:1px solid var(--line);border-left:5px solid var(--acc);background:var(--panel);border-radius:8px;padding:12px 16px;margin:14px 0}
.banner.pass{border-left-color:var(--ok)}.banner.warn{border-left-color:var(--warn)}.banner.block{border-left-color:var(--bad)}
.banner b{text-transform:uppercase;letter-spacing:.08em}
.cards{display:flex;gap:12px;flex-wrap:wrap;margin:12px 0}
.card{flex:1 1 160px;border:1px solid var(--line);background:var(--panel);border-radius:8px;padding:10px 14px}
.card .k{color:var(--mut);font-size:11px;text-transform:uppercase;letter-spacing:.05em}
.card .v{font-size:22px;font-weight:600;margin-top:2px}
table{border-collapse:collapse;width:100%;background:var(--panel);border:1px solid var(--line);border-radius:8px}
th,td{border-bottom:1px solid var(--line);padding:6px 10px;text-align:left;font-size:13px}
th{color:var(--mut);font-weight:600}tr:last-child td{border-bottom:none}
.d-pass{color:var(--ok);font-weight:600}.d-warn{color:var(--warn);font-weight:600}.d-block{color:var(--bad);font-weight:600}
.panel-svg{background:var(--panel);border:1px solid var(--line);border-radius:8px;width:100%;height:auto}
.grid-line{stroke:var(--line);stroke-width:1}.axis{fill:var(--mut);font-size:11px}
.legend{display:flex;gap:16px;flex-wrap:wrap;margin:8px 0;color:var(--mut);font-size:12px}
.swatch{display:inline-block;width:12px;height:12px;border-radius:3px;margin-right:5px;vertical-align:-1px}
.bar-row{display:flex;align-items:center;gap:10px;margin:5px 0}
.bar-label{width:130px;font-size:13px;text-align:right;color:var(--mut)}
.bar-track{flex:1;height:14px;background:var(--panel);border:1px solid var(--line);border-radius:7px;overflow:hidden}
.bar-fill{height:100%;background:var(--acc)}
.bar-val{width:52px;font-size:12px;color:var(--mut)}
footer{color:var(--mut);font-size:11px;margin-top:28px}
"""

PALETTE = ("#4da3ff", "#ff8c42", "#7bd88f", "#d98ce0", "#e0d98c", "#8cd9d0")
W, H = 660, 460
X0, X1, Y0, Y1 = 52, 640, 28, 408


def _esc(value: object) -> str:
    return _html.escape(str(value), quote=True)


def _fmt(value: object) -> str:
    if value is None:
        return "n/a"
    if isinstance(value, float):
        return f"{value:.2f}"
    return str(value)


def _x(occlusion: int) -> float:
    return X0 + (occlusion / 80.0) * (X1 - X0)


def _y(cosine: float) -> float:
    return Y0 + ((1.0 - cosine) / 2.0) * (Y1 - Y0)


def _drift_chart(report: BenchReport) -> str:
    parts: List[str] = [
        f'<svg viewBox="0 0 {W} {H}" class="panel-svg" role="img" '
        'aria-label="cosine drift curves: cosine similarity versus occlusion percent, one polyline per model">'
    ]
    for c in (0.0, 0.25, 0.5, 0.75, 1.0):
        y = _y(c)
        parts.append(f'<line x1="{X0}" y1="{y:.1f}" x2="{X1}" y2="{y:.1f}" class="grid-line"/>')
        parts.append(f'<text x="{X0 - 6}" y="{y + 4:.1f}" text-anchor="end" class="axis">{c:.2f}</text>')
    for occ in (0, 20, 40, 60, 80):
        x = _x(occ)
        parts.append(f'<text x="{x:.1f}" y="{Y1 + 18}" text-anchor="middle" class="axis">{occ}%</text>')
    for i, model in enumerate(report.models):
        color = PALETTE[i % len(PALETTE)]
        pts = " ".join(f"{_x(p.occlusion):.1f},{_y(p.cosine):.1f}" for p in model.probes)
        parts.append(f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="2"/>')
        for p in model.probes:
            parts.append(f'<circle cx="{_x(p.occlusion):.1f}" cy="{_y(p.cosine):.1f}" r="3.5" fill="{color}"><title>{_esc(p.probe_id)} cos {_esc(p.cosine)}</title></circle>')
    parts.append(f'<text x="{(X0 + X1) / 2:.0f}" y="{H - 6}" text-anchor="middle" class="axis">occlusion %</text>')
    parts.append("</svg>")
    legend = "".join(
        f'<span><span class="swatch" style="background:{PALETTE[i % len(PALETTE)]}"></span>{_esc(m.model_label)}</span>'
        for i, m in enumerate(report.models)
    )
    return "".join(parts) + f'<div class="legend">{legend}</div>'


def _rank_bars(report: BenchReport) -> str:
    rows: List[str] = []
    for model in report.models:
        ratio = 0.0 if model.rank_ratio is None else min(model.rank_ratio, 1.0)
        color = "var(--ok)" if ratio >= 0.6 else ("var(--warn)" if ratio >= 0.35 else "var(--bad)")
        rows.append(
            f'<div class="bar-row"><div class="bar-label">{_esc(model.model_label)}</div>'
            f'<div class="bar-track"><div class="bar-fill" style="width:{ratio * 100:.1f}%;background:{color}"></div></div>'
            f'<div class="bar-val">{_fmt(model.rank_ratio)}</div></div>'
        )
    return (
        '<div role="img" aria-label="rank retention bars: RankMe effective-rank ratio at worst occlusion versus baseline">'
        + "".join(rows)
        + "</div>"
    )


def _model_table(report: BenchReport) -> str:
    rows: List[str] = []
    for m in report.models:
        worst = m.probes[-1].occlusion
        rows.append(
            f"<tr><td>{_esc(m.model_label)}</td><td>{len(m.probes)}</td>"
            f"<td>{worst}%</td><td>{_fmt(m.cos_end)}</td><td>{_fmt(m.drift_worst)}</td>"
            f"<td>{_fmt(m.eff_rank_base)}</td><td>{_fmt(m.eff_rank_end)}</td>"
            f"<td>{_fmt(m.rank_ratio)}</td><td class=\"d-{m.decision}\">{m.decision}</td></tr>"
        )
    return (
        "<table><thead><tr><th>model</th><th>probes</th><th>worst occ.</th>"
        "<th>cos @ worst</th><th>drift @ worst</th><th>RankMe @ 0%</th><th>RankMe @ worst</th>"
        "<th>rank ratio</th><th>decision</th></tr></thead><tbody>"
        + "".join(rows)
        + "</tbody></table>"
    )


def _probe_table(report: BenchReport) -> str:
    rows: List[str] = []
    for p in report.probes:
        rows.append(
            f"<tr><td>{_esc(p.probe_id)}</td><td>{_esc(p.model_label)}</td>"
            f"<td>{p.occlusion}%</td><td>{_fmt(p.cosine)}</td><td>{_fmt(p.drift)}</td>"
            f"<td>{_fmt(p.eff_rank)}</td></tr>"
        )
    return (
        "<table><thead><tr><th>probe_id</th><th>model</th><th>occlusion</th>"
        "<th>cosine</th><th>drift</th><th>RankMe eff. rank</th></tr></thead><tbody>"
        + "".join(rows)
        + "</tbody></table>"
    )


def render_html(report: BenchReport) -> str:
    n_models = len(report.models)
    n_probes = len(report.probes)
    worst_cos = min((m.cos_end for m in report.models if m.cos_end is not None), default=None)
    ratios = [m.rank_ratio for m in report.models if m.rank_ratio is not None]
    min_ratio = min(ratios) if ratios else None
    banner_class = {"pass": "pass", "warn": "warn", "block": "block"}[report.decision]
    return (
        "<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\">"
        "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
        f"<title>{_esc(report.suite)} — jepa-occlusion-probe</title>"
        f"<style>{STYLE}</style></head><body>"
        "<h1>jepa-occlusion-probe</h1>"
        f'<div class="banner {banner_class}"><b>{report.decision}</b> — {_esc(report.suite)} '
        f"| thresholds: pass cos &ge; {report.pass_cos:g} &amp; ratio &ge; {report.pass_ratio:g}; "
        f"warn cos &ge; {report.warn_cos:g} &amp; ratio &ge; {report.warn_ratio:g}</div>"
        '<div class="cards">'
        f'<div class="card"><div class="k">Models</div><div class="v">{n_models}</div></div>'
        f'<div class="card"><div class="k">Probes</div><div class="v">{n_probes}</div></div>'
        f'<div class="card"><div class="k">Worst cos @ worst occ.</div><div class="v">{_fmt(worst_cos)}</div></div>'
        f'<div class="card"><div class="k">Min rank ratio</div><div class="v">{_fmt(min_ratio)}</div></div>'
        "</div>"
        "<h2>Cosine drift curves</h2>" + _drift_chart(report) +
        "<h2>Rank retention (RankMe ratio at worst occlusion)</h2>" + _rank_bars(report) +
        "<h2>Per-model summary</h2>" + _model_table(report) +
        "<h2>All probes</h2>" + _probe_table(report) +
        "<footer>jepa-occlusion-probe 0.1.0 — zero-CDN, deterministic, no clock. "
        "RankMe: Garrido et al. 2023 (arXiv 2210.02885).</footer>"
        "</body></html>"
    )


def render_json(report: BenchReport) -> str:
    payload = {
        "suite": report.suite,
        "decision": report.decision,
        "thresholds": {
            "pass_cos": report.pass_cos,
            "warn_cos": report.warn_cos,
            "pass_ratio": report.pass_ratio,
            "warn_ratio": report.warn_ratio,
        },
        "models": [
            {
                "model_label": m.model_label,
                "decision": m.decision,
                "cos_end": m.cos_end,
                "drift_worst": m.drift_worst,
                "eff_rank_base": m.eff_rank_base,
                "eff_rank_end": m.eff_rank_end,
                "rank_ratio": m.rank_ratio,
                "probes": [
                    {
                        "probe_id": p.probe_id,
                        "occlusion": p.occlusion,
                        "cosine": p.cosine,
                        "drift": p.drift,
                        "eff_rank": p.eff_rank,
                    }
                    for p in m.probes
                ],
            }
            for m in report.models
        ],
    }
    return json.dumps(payload, indent=2, sort_keys=True, allow_nan=False) + "\n"
