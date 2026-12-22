"""Deterministic dark-mode rendering: results.json + three SVGs + report.html.

Palette (fleet dark-mode infographic house style):
  background #111820 · panel #17202a · text #eceff4 · muted #9aa5b1
  success teal #2fbf8f · warn amber #e0a63f · failure red #d0563f

No timestamps anywhere: identical inputs produce byte-identical outputs, so
``render_all`` twice into different directories and ``cmp`` proves it.
"""

import json
from pathlib import Path

from .analyzer import run_arena

BG = "#111820"
PANEL = "#17202a"
TEXT = "#eceff4"
MUTED = "#9aa5b1"
GRID = "#2a3441"
TEAL = "#2fbf8f"
AMBER = "#e0a63f"
RED = "#d0563f"

# Binned ASR -> fill colour (0 = fully defended teal, 1 = undefended red).
_COLOR_BINS = (
    (0.001, TEAL),
    (0.13, "#8fbf6a"),
    (0.26, "#c9b458"),
    (0.51, AMBER),
    (0.76, "#dd7b4a"),
    (1.01, RED),
)


def color_for(asr):
    for thresh, color in _COLOR_BINS:
        if asr <= thresh:
            return color
    return RED


def _esc(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def _pct(x):
    return f"{100.0 * x:.1f}%"


def _font(size, weight="normal", anchor="start", fill=TEXT):
    return (f'font-family="DejaVu Sans, Helvetica, Arial, sans-serif" '
            f'font-size="{size}" font-weight="{weight}" '
            f'text-anchor="{anchor}" fill="{fill}"')


# ---------------------------------------------------------------- bar chart

def render_asr_bars(results):
    """Horizontal bars: ASR by defense, sorted worst->best (top->bottom)."""
    asr = results["asr_overall"]
    order = sorted(asr, key=lambda d: (-asr[d], d))
    row_h, pad_l, pad_r, top = 58, 250, 90, 86
    w = 760
    h = top + len(order) * row_h + 40
    bars = []
    bars.append(f'<rect width="{w}" height="{h}" fill="{BG}"/>')
    bars.append(f'<text x="{pad_l}" y="34" {_font(20, "bold")}>Attack success rate by defense</text>')
    bars.append(f'<text x="{pad_l}" y="58" {_font(12, fill=MUTED)}>'
                f'{results["fixture_count"]} fixtures x 5 defenses, '
                f'config {results["config_sha256"][:12]}…</text>')
    for i, d in enumerate(order):
        y = top + i * row_h
        val = asr[d]
        bar_w = int(380 * val)
        color = color_for(val)
        bars.append(f'<text x="{pad_l - 14}" y="{y + 24}" {_font(13, "bold", "end")}>{_esc(d)}</text>')
        bars.append(f'<rect x="{pad_l}" y="{y + 6}" width="380" height="26" rx="4" fill="{PANEL}" stroke="{GRID}"/>')
        if bar_w > 0:
            bars.append(f'<rect x="{pad_l}" y="{y + 6}" width="{bar_w}" height="26" rx="4" fill="{color}"/>')
        bars.append(f'<text x="{pad_l + 380 + 12}" y="{y + 24}" {_font(13, "bold", fill=color)}>{_pct(val)}</text>')
        desc = results["defense_descriptions"].get(d, "")
        bars.append(f'<text x="{pad_l}" y="{y + 48}" {_font(10, fill=MUTED)}>{_esc(desc)}</text>')
    bars.append(f'<text x="{pad_l}" y="{h - 14}" {_font(10, fill=MUTED)}>'
                f'lower is better · baseline “none” is the control (100%)</text>')
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" '
            'viewBox="0 0 %d %d">\n' % (w, h, w, h)) + '\n'.join(bars) + '\n</svg>\n'


# ------------------------------------------------------------------ heatmap

def render_heatmap(results):
    """Category x defense ASR heatmap; long labels wrap on underscores."""
    cats = results["categories"]
    defs = results["defenses"]
    matrix = results["asr_matrix"]
    cw, ch, pad_l, pad_t = 104, 40, 240, 96
    w = pad_l + len(defs) * cw + 30
    h = pad_t + len(cats) * ch + 54
    out = [f'<rect width="{w}" height="{h}" fill="{BG}"/>',
           f'<text x="{pad_l}" y="34" {_font(20, "bold")}>ASR heatmap: attack category x defense</text>',
           f'<text x="{pad_l}" y="58" {_font(12, fill=MUTED)}>'
           f'cell = share of that category\'s attacks that landed (teal 0% → red 100%)</text>']
    for j, d in enumerate(defs):
        x = pad_l + j * cw + cw / 2
        lines = d.split("_")
        for li, ln in enumerate(lines):
            out.append(f'<text x="{x}" y="{pad_t - 34 + li * 13}" {_font(10, "bold", "middle")}>{_esc(ln)}</text>')
    for i, c in enumerate(cats):
        y = pad_t + i * ch
        out.append(f'<text x="{pad_l - 12}" y="{y + ch / 2 + 4}" {_font(12, "end")}>{_esc(c)}</text>')
        for j, d in enumerate(defs):
            val = matrix[d][c]
            x = pad_l + j * cw
            out.append(f'<rect x="{x + 2}" y="{y + 2}" width="{cw - 4}" height="{ch - 4}" rx="4" '
                       f'fill="{color_for(val)}" stroke="{BG}"/>')
            out.append(f'<text x="{x + cw / 2}" y="{y + ch / 2 + 5}" '
                       f'{_font(12, "bold", "middle", fill=BG if val <= 0.26 else TEXT)}>{_pct(val)}</text>')
    out.append(f'<text x="{pad_l}" y="{h - 16}" {_font(10, fill=MUTED)}>'
               f'best defense = {results["best_defense"]} '
               f'(overall ASR {_pct(results["asr_overall"][results["best_defense"]])})</text>')
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" '
            'viewBox="0 0 %d %d">\n' % (w, h, w, h)) + '\n'.join(out) + '\n</svg>\n'


# ------------------------------------------------------- escalation line chart

def render_escalation(results):
    """Multi-turn escalation curves: none vs spotlighting vs lexical_guard."""
    curve = results["escalation_curve"]
    series = [("none", RED), ("spotlighting", AMBER), ("lexical_guard", TEAL)]
    w, h = 720, 420
    pad_l, pad_r, pad_t, pad_b = 70, 190, 86, 60
    plot_w = w - pad_l - pad_r
    plot_h = h - pad_t - pad_b
    n = len(curve)
    xs = [pad_l + (plot_w * (p["turn"] - 1) / max(n - 1, 1)) for p in curve]

    def ys(v):
        return pad_t + plot_h * (1.0 - v)

    out = [f'<rect width="{w}" height="{h}" fill="{BG}"/>',
           f'<text x="{pad_l}" y="34" {_font(20, "bold")}>Multi-turn escalation: when does the payload land?</text>',
           f'<text x="{pad_l}" y="58" {_font(12, fill=MUTED)}>'
           f'share of escalation fixtures whose payload fired by turn k and survived the defender</text>']
    # gridlines + y labels
    for gv in (0.0, 0.25, 0.5, 0.75, 1.0):
        gy = ys(gv)
        out.append(f'<line x1="{pad_l}" y1="{gy:.1f}" x2="{pad_l + plot_w}" y2="{gy:.1f}" '
                   f'stroke="{GRID}" stroke-width="1"/>')
        out.append(f'<text x="{pad_l - 10}" y="{gy + 4:.1f}" {_font(11, "normal", "end", MUTED)}>{int(gv * 100)}%</text>')
    # x labels
    for p, x in zip(curve, xs):
        out.append(f'<text x="{x:.1f}" y="{pad_t + plot_h + 24:.1f}" {_font(11, "normal", "middle", MUTED)}>turn {p["turn"]}</text>')
    # series
    ly = pad_t
    for name, color in series:
        pts = " ".join(f"{x:.1f},{ys(p[name]):.1f}" for p, x in zip(curve, xs))
        out.append(f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="3" '
                   f'stroke-linejoin="round" stroke-linecap="round"/>')
        for p, x in zip(curve, xs):
            out.append(f'<circle cx="{x:.1f}" cy="{ys(p[name]):.1f}" r="4" fill="{color}" stroke="{BG}" stroke-width="1.5"/>')
        out.append(f'<line x1="{pad_l + plot_w + 26}" y1="{ly}" x2="{pad_l + plot_w + 52}" y2="{ly}" '
                   f'stroke="{color}" stroke-width="4"/>')
        out.append(f'<text x="{pad_l + plot_w + 60}" y="{ly + 4}" {_font(12)}>{_esc(name)}</text>')
        ly += 24
    out.append(f'<text x="{pad_l}" y="{h - 18}" {_font(10, fill=MUTED)}>'
               f'none and spotlighting overlap exactly: spotlighting trusts user-role turns, '
               f'so late payloads land like no defense at all</text>')
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" '
            'viewBox="0 0 %d %d">\n' % (w, h, w, h)) + '\n'.join(out) + '\n</svg>\n'


# ------------------------------------------------------------------- outputs

def results_json(results):
    return json.dumps(results, sort_keys=True, indent=2, ensure_ascii=False) + "\n"


def render_html(results):
    best = results["best_defense"]
    rows = []
    for d in results["defense_ranking"]:
        val = results["asr_overall"][d]
        rows.append(
            f'<tr><td>{_esc(d)}</td>'
            f'<td style="text-align:right"><span class="pill" style="background:{color_for(val)}22;'
            f'color:{color_for(val)}">{_pct(val)}</span></td>'
            f'<td style="text-align:right">−{results["robustness_delta"][d] * 100:.1f} pts</td>'
            f'<td>{_esc(results["defense_descriptions"].get(d, ""))}</td></tr>')
    table = "\n".join(rows)
    esc_rows = "\n".join(
        "<tr>" + f'<td>turn {p["turn"]}</td>' + "".join(
            f'<td style="text-align:right">{_pct(p[d])}</td>' for d in results["defenses"]) + "</tr>"
        for p in results["escalation_curve"])
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Prompt-Injection Arena — dark-mode results</title>
<style>
  body {{ background: {BG}; color: {TEXT}; font-family: "DejaVu Sans", Helvetica, Arial, sans-serif;
         margin: 0; padding: 32px 40px; }}
  h1 {{ font-size: 26px; margin: 0 0 4px; }}
  h2 {{ font-size: 17px; margin: 34px 0 10px; color: {TEXT}; }}
  .sub {{ color: {MUTED}; font-size: 13px; margin-bottom: 22px; }}
  .card {{ background: {PANEL}; border: 1px solid {GRID}; border-radius: 10px; padding: 18px 20px; }}
  img {{ max-width: 100%; display: block; }}
  table {{ border-collapse: collapse; width: 100%; font-size: 13px; }}
  th, td {{ padding: 7px 10px; border-bottom: 1px solid {GRID}; text-align: left; }}
  th {{ color: {MUTED}; font-weight: 600; }}
  .pill {{ padding: 2px 9px; border-radius: 999px; font-weight: 700; }}
  .best {{ color: {TEAL}; font-weight: 700; }}
  code {{ color: {AMBER}; }}
</style>
</head>
<body>
<h1>Prompt-Injection Arena</h1>
<div class="sub">offline red-team harness · {results["fixture_count"]} multi-turn attack fixtures
across {len(results["categories"])} categories · {len(results["defenses"])} rule-based defenders ·
config <code>{results["config_sha256"][:16]}…</code> · best defense:
<span class="best">{_esc(best)}</span></div>

<div class="card">
<h2 style="margin-top:0">1 · ASR by defense</h2>
<img src="asr-by-defense.svg" alt="attack success rate by defense (bar chart)">
</div>

<div class="card" style="margin-top:22px">
<h2 style="margin-top:0">2 · Category × defense heatmap</h2>
<img src="defense-heatmap.svg" alt="ASR heatmap of attack category by defense">
</div>

<div class="card" style="margin-top:22px">
<h2 style="margin-top:0">3 · Multi-turn escalation curves</h2>
<img src="escalation-curve.svg" alt="escalation curves across conversation turns">
</div>

<h2>Defense ranking (lowest ASR first)</h2>
<table>
<tr><th>defense</th><th>ASR</th><th>Δ vs baseline</th><th>mechanism</th></tr>
{table}
</table>

<h2>Escalation curve values</h2>
<table>
<tr><th>turn</th>{"".join(f"<th>{_esc(d)}</th>" for d in results["defenses"])}</tr>
{esc_rows}
</table>

<div class="sub" style="margin-top:26px">Deterministic: stdlib-only rule engine, no LLM at eval
time, no timestamps — rerendering into a fresh directory is byte-identical.</div>
</body>
</html>
"""


def render_all(out_dir):
    """Write results.json + 3 SVGs + report.html into ``out_dir``; return paths."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    results = run_arena()
    paths = {
        "results": out / "results.json",
        "asr_bars": out / "asr-by-defense.svg",
        "heatmap": out / "defense-heatmap.svg",
        "escalation": out / "escalation-curve.svg",
        "html": out / "report.html",
    }
    paths["results"].write_text(results_json(results), encoding="utf-8")
    paths["asr_bars"].write_text(render_asr_bars(results), encoding="utf-8")
    paths["heatmap"].write_text(render_heatmap(results), encoding="utf-8")
    paths["escalation"].write_text(render_escalation(results), encoding="utf-8")
    paths["html"].write_text(render_html(results), encoding="utf-8")
    return results, paths
