"""Zero-CDN HTML report: Set-of-Marks overlay + click-miss heatmap + stats.

Everything is inlined: one `<style>` block, one tiny `<script>` block (filter
chips), inline SVG panels. No font, no icon set, no analytics, no remote
fetch — the file opens offline from a USB stick and renders identically on a
locked-down CI box. Deterministic: no timestamps, stable ordering.
"""

from __future__ import annotations

import html as _html
import json
from typing import List

from .model import STRATEGIES, BenchReport

STYLE = """
:root{color-scheme:dark;--bg:#0b0d12;--panel:#131824;--line:#232b3d;--fg:#e8ecf4;--mut:#93a0b8;
--ok:#3ee0a8;--miss:#ff5d73;--cyan:#3ad6f2}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.5 ui-monospace,SFMono-Regular,Menlo,monospace}
.wrap{max-width:1100px;margin:0 auto;padding:24px 16px 64px}
h1{font-size:20px;margin:0 0 4px}
h2{font-size:13px;margin:28px 0 8px;color:var(--mut);text-transform:uppercase;letter-spacing:.06em}
.sub{color:var(--mut);font-size:12px;margin-bottom:14px}
.decision{display:inline-block;padding:6px 14px;border-radius:999px;font-weight:700;letter-spacing:.08em;text-transform:uppercase}
.decision.pass{background:rgba(62,224,168,.14);color:var(--ok);border:1px solid var(--ok)}
.decision.warn{background:rgba(247,185,85,.14);color:#f7b955;border:1px solid #f7b955}
.decision.block{background:rgba(255,93,115,.14);color:var(--miss);border:1px solid var(--miss)}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:10px;margin:18px 0}
.card{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:10px 12px}
.card b{display:block;font-size:22px}
.card span{color:var(--mut);font-size:11px;text-transform:uppercase;letter-spacing:.06em}
.bar{display:flex;flex-wrap:wrap;gap:6px;margin:14px 0}
.chip{background:var(--panel);border:1px solid var(--line);color:var(--mut);border-radius:999px;padding:4px 12px;cursor:pointer;font:inherit;font-size:12px}
.chip[aria-pressed=true]{border-color:var(--ok);color:var(--ok)}
table{width:100%;border-collapse:collapse;font-size:13px}
th,td{text-align:left;padding:6px 8px;border-bottom:1px solid var(--line);vertical-align:top}
th{color:var(--mut);font-size:11px;text-transform:uppercase;letter-spacing:.06em}
.st{font-weight:700}
.st.hit{color:var(--ok)}.st.miss{color:var(--miss)}
.panel{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:12px;margin:10px 0}
.panel-svg{width:100%;height:auto;display:block}
.viewport-rect{fill:#0e1320;stroke:var(--line)}
.el-rect{fill:rgba(58,214,242,.10);stroke:var(--cyan)}
.el-target{fill:rgba(62,224,168,.14);stroke:var(--ok);stroke-width:2}
.el-mark{font:700 16px ui-monospace,monospace;fill:var(--ok);paint-order:stroke;stroke:#0b0d12;stroke-width:3px}
.el-ghost{fill:none;stroke:var(--line)}
.target-box{fill:none;stroke:var(--miss);stroke-dasharray:6 4}
.miss-vector{stroke:rgba(255,93,115,.45);stroke-width:1.5}
.dot-hit{fill:var(--ok)}
.legend{color:var(--mut);font-size:12px;margin-top:8px}
.sw{display:inline-block;width:10px;height:10px;border-radius:50%;margin:0 4px 0 12px;vertical-align:middle}
.sw-hit{background:var(--ok)}.sw-mid{background:hsl(70,80%,55%)}.sw-worst{background:hsl(0,80%,55%)}
.sw-orphan{background:#93a0b8}
.hide-hit .dot-hit{display:none}
.hide-miss .dot-miss{display:none}
footer{color:var(--mut);font-size:11px;margin-top:28px}
"""

SCRIPT = """
for(const b of document.querySelectorAll("[data-filter]")){b.addEventListener("click",()=>{
const on=b.getAttribute("aria-pressed")==="true";b.setAttribute("aria-pressed",String(!on));
document.body.classList.toggle("hide-"+b.dataset.filter,on);});}
"""


def _esc(value: object) -> str:
    return _html.escape(str(value), quote=True)


def _fmt_margin(margin: float | None) -> str:
    return "—" if margin is None else f"{margin:g}"


def _miss_color(margin: float, tolerance: int) -> str:
    """Green near the tolerance ring, red at >= 4x tolerance (capped)."""
    denom = max(4.0 * tolerance, 1.0)
    ratio = min(margin / denom, 1.0)
    hue = 140.0 * (1.0 - ratio)
    return f"hsl({hue:.0f},80%,55%)"


def _overlay_svg(report: BenchReport) -> str:
    vw, vh = report.viewport
    targets = {t.target_id for t in report.trials}
    parts: List[str] = [
        f'<svg viewBox="0 0 {vw} {vh}" class="panel-svg" role="img" '
        'aria-label="set-of-marks overlay: every element with its mark; green = a trial target">'
    ]
    parts.append(f'<rect x="0" y="0" width="{vw}" height="{vh}" class="viewport-rect"/>')
    for el in report.elements:
        x, y, w, h = el.bbox
        cls = "el-rect el-target" if el.id in targets else "el-rect"
        parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" class="{cls}"><title>{_esc(el.label)}</title></rect>')
        parts.append(f'<text x="{x + 8}" y="{y + 20}" class="el-mark">{_esc(el.mark)}</text>')
    parts.append("</svg>")
    return "".join(parts)


def _heatmap_svg(report: BenchReport) -> str:
    vw, vh = report.viewport
    by_id = {el.id: el for el in report.elements}
    parts: List[str] = [
        f'<svg viewBox="0 0 {vw} {vh}" class="panel-svg" role="img" '
        'aria-label="click-miss heatmap: one dot per trial, miss dots colored by margin">'
    ]
    parts.append(f'<rect x="0" y="0" width="{vw}" height="{vh}" class="viewport-rect"/>')
    for el in report.elements:
        x, y, w, h = el.bbox
        parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" class="el-ghost"><title>{_esc(el.label)}</title></rect>')
    for t in report.trials:
        if t.hit and t.point is not None:
            cx = min(max(t.point[0], 0.0), float(vw))
            cy = min(max(t.point[1], 0.0), float(vh))
            parts.append(f'<circle cx="{cx:g}" cy="{cy:g}" r="3.5" class="dot-hit"/>')
            continue
        el = by_id[t.target_id]
        x, y, w, h = el.bbox
        parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="4" class="target-box"/>')
        tcx, tcy = el.center
        if t.point is None:  # orphan mark: no distance exists; draw at viewport centre
            cx, cy = vw / 2.0, vh / 2.0
            parts.append(f'<circle cx="{cx:g}" cy="{cy:g}" r="6" class="dot-miss orphan" fill="#93a0b8"/>')
            continue
        cx = min(max(t.point[0], 0.0), float(vw))  # clamp display only; margin is unclamped
        cy = min(max(t.point[1], 0.0), float(vh))
        parts.append(
            f'<line x1="{cx:g}" y1="{cy:g}" x2="{tcx:g}" y2="{tcy:g}" class="miss-vector"/>'
        )
        color = _miss_color(t.margin, report.tolerance) if t.margin is not None else "#93a0b8"
        parts.append(f'<circle cx="{cx:g}" cy="{cy:g}" r="6" class="dot-miss" fill="{color}"/>')
    parts.append("</svg>")
    return "".join(parts)


def _stats_table(report: BenchReport) -> str:
    parts: List[str] = [
        "<table><thead><tr><th>strategy</th><th>trials</th><th>hits</th><th>misses</th>"
        "<th>hit rate</th><th>mean miss px</th><th>median miss px</th><th>worst miss px</th>"
        "</tr></thead><tbody>"
    ]
    for s in STRATEGIES:
        st = report.stats[s]
        if st.trials == 0:
            parts.append(f"<tr><td>{s}</td><td>0</td><td>0</td><td>0</td><td>0.00%</td><td>—</td><td>—</td><td>—</td></tr>")
            continue
        parts.append(
            f"<tr><td>{s}</td><td>{st.trials}</td><td>{st.hits}</td><td>{st.misses}</td>"
            f"<td>{_esc(st.hit_rate)}%</td><td>{_esc(st.mean_miss_margin) if st.mean_miss_margin else '—'}</td>"
            f"<td>{_esc(st.median_miss_margin) if st.median_miss_margin else '—'}</td>"
            f"<td>{_esc(st.worst_miss_margin) if st.worst_miss_margin else '—'}</td></tr>"
        )
    parts.append("</tbody></table>")
    return "".join(parts)


def _trials_table(report: BenchReport) -> str:
    parts: List[str] = [
        "<table><thead><tr><th>trial</th><th>strategy</th><th>target</th><th>prediction</th>"
        "<th>margin px</th><th>status</th></tr></thead><tbody>"
    ]
    if not report.trials:
        parts.append('<tr><td colspan="6">_(no trials)_</td></tr>')
        return "".join(parts)
    for t in report.trials:
        cls = "hit" if t.hit else "miss"
        parts.append(
            f"<tr><td>{_esc(t.trial_id)}</td><td>{_esc(t.strategy)}</td>"
            f"<td>{_esc(t.target_id)} [{_esc(t.target_mark)}]</td><td>{_esc(t.prediction)}</td>"
            f"<td>{_fmt_margin(t.margin)}</td><td><span class=\"st {cls}\">{t.status}</span></td></tr>"
        )
    parts.append("</tbody></table>")
    return "".join(parts)


def render_html(report: BenchReport) -> str:
    """Render the full zero-CDN HTML report. Deterministic, escaped, offline."""
    som = report.stats["som"]
    rul = report.stats["ruler"]
    parts: List[str] = ["<!doctype html>", '<html lang="en"><head><meta charset="utf-8">']
    parts.append('<meta name="viewport" content="width=device-width,initial-scale=1">')
    parts.append(f"<title>cua-ruler-bench — {_esc(report.suite)}</title>")
    parts.append(f"<style>{STYLE}</style></head><body>")
    parts.append('<div class="wrap">')
    parts.append(f"<h1>cua-ruler-bench — {_esc(report.suite)}</h1>")
    parts.append(
        f'<div class="sub">Set-of-Marks vs coordinate-ruler grounding | tolerance {report.tolerance}px '
        f"| pass &ge; {report.pass_threshold:g}% | warn &ge; {report.warn_threshold:g}% "
        "| zero-CDN, opens offline</div>"
    )
    parts.append(f'<div class="decision {report.decision}">{report.decision.upper()}</div>')
    parts.append('<div class="cards">')
    for value, label in (
        (f"{report.total_hits}/{report.total_trials}", "trials hit"),
        (f"{report.hit_rate}%", "overall hit rate"),
        (f"{som.hit_rate}%", "som hit rate"),
        (f"{rul.hit_rate}%", "ruler hit rate"),
    ):
        parts.append(f'<div class="card"><b>{_esc(value)}</b><span>{label}</span></div>')
    parts.append("</div>")
    parts.append(
        '<div class="bar"><button class="chip" data-filter="hit" aria-pressed="true">hit dots</button>'
        '<button class="chip" data-filter="miss" aria-pressed="true">miss dots</button></div>'
    )
    parts.append("<h2>Strategy stats</h2>")
    parts.append(_stats_table(report))
    parts.append('<h2>Set-of-Marks target overlay</h2><div class="panel">')
    parts.append(_overlay_svg(report))
    parts.append("</div>")
    parts.append('<h2>Click-miss heatmap</h2><div class="panel">')
    parts.append(_heatmap_svg(report))
    parts.append(
        '<div class="legend"><span class="sw sw-hit"></span>hit (margin &le; tolerance)'
        '<span class="sw sw-mid"></span>~2&times;tolerance<span class="sw sw-worst"></span>&ge;4&times;tolerance'
        '<span class="sw sw-orphan"></span>orphan mark (no distance)</div>'
    )
    parts.append("</div>")
    parts.append("<h2>Trials</h2>")
    parts.append(_trials_table(report))
    parts.append(
        "<footer>cua-ruler-bench — deterministic zero-CDN report: no &lt;link&gt;, no remote src/href; "
        "elements sorted by id, trials by (strategy, trial_id).</footer>"
    )
    parts.append(f"<script>{SCRIPT}</script>")
    parts.append("</div></body></html>")
    return "".join(parts)


def render_json(report: BenchReport) -> str:
    return json.dumps(report.summary(), indent=2, sort_keys=True, allow_nan=False)
