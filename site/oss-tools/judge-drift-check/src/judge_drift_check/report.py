"""Zero-CDN HTML report and JSON summary renderers.

The HTML is a single self-contained file: inline CSS, inline JS, no
``<link>``, no remote ``src``/``href``, no web fonts, no analytics. It opens
from disk with the network unplugged.
"""

from __future__ import annotations

import html
import json

from typing import Dict, List

from .model import (
    ALPHA_RELIABLE,
    ALPHA_TENTATIVE,
    DECISION_BLOCK,
    DECISION_PASS,
    DECISION_WARN,
    VERB_BLOCK_RATE,
    VERB_SHORTER_FAVORING,
    VERB_WARN_RATE,
    CheckpointDrift,
    DriftReport,
    PositionBias,
    VerbosityBias,
)

_DECISION_COLORS = {
    DECISION_PASS: ("#0a7a3d", "#e7f6ec"),
    DECISION_WARN: ("#9a6700", "#fff4d6"),
    DECISION_BLOCK: ("#b02a37", "#fdecee"),
}


def _fmt_rate(value) -> str:
    if value is None:
        return "n/a"
    return f"{value:.1%}"


def _fmt_number(value, digits: int = 3) -> str:
    if value is None:
        return "n/a"
    return f"{value:.{digits}f}"


def _fmt_drift(value) -> str:
    if value is None:
        return "n/a"
    return f"{value:+.3f}"


def _pos_chart(position: PositionBias) -> str:
    """Inline SVG: per-rater swap-pair bars, stable (green) vs flips (red)."""
    per_rater: Dict[str, List[bool]] = {}
    for row in position.rows:
        per_rater.setdefault(row.rater, []).append(row.flipped)
    if not per_rater:
        return '<p class="sub">No swap pairs to chart.</p>'
    max_pairs = max(len(flags) for flags in per_rater.values())
    label_w, width_px, bar_h, gap = 150, 480, 16, 12
    height = len(per_rater) * (bar_h + gap) + gap
    parts = [f'<svg role="img" aria-label="Swap pairs per rater" viewBox="0 0 760 {height}" width="100%">']
    for index, rater in enumerate(sorted(per_rater)):
        flags = per_rater[rater]
        flips = sum(1 for flag in flags if flag)
        stable = len(flags) - flips
        y = gap + index * (bar_h + gap)
        scale = width_px / max_pairs
        parts.append(f'<text x="0" y="{y + bar_h - 4}" font-size="12">{html.escape(rater)}</text>')
        parts.append(
            f'<rect x="{label_w}" y="{y}" width="{stable * scale:.1f}" height="{bar_h}" fill="#0a7a3d">'
            f"<title>{html.escape(rater)}: {stable} stable swap pairs</title></rect>"
        )
        parts.append(
            f'<rect x="{label_w + stable * scale:.1f}" y="{y}" width="{flips * scale:.1f}" height="{bar_h}" fill="#b02a37">'
            f"<title>{html.escape(rater)}: {flips} flips</title></rect>"
        )
        parts.append(
            f'<text x="{label_w + (stable + flips) * scale + 6:.1f}" y="{y + bar_h - 4}" font-size="11" fill="#5a6169">'
            f"{flips}/{len(flags)} flipped</text>"
        )
    parts.append("</svg>")
    return "".join(parts)


def _verb_chart(verbosity: List[VerbosityBias]) -> str:
    """Inline SVG: per-rater longer-win-rate bars with verdict threshold ticks."""
    if not verbosity:
        return '<p class="sub">No raters to chart.</p>'
    label_w, width_px, bar_h, gap = 150, 480, 16, 12
    height = len(verbosity) * (bar_h + gap) + gap + 18
    parts = [f'<svg role="img" aria-label="Longer-win rate per rater" viewBox="0 0 760 {height}" width="100%">']
    for threshold, color in (
        (VERB_SHORTER_FAVORING, "#0a7a3d"),
        (VERB_WARN_RATE, "#9a6700"),
        (VERB_BLOCK_RATE, "#b02a37"),
    ):
        x = label_w + threshold * width_px
        parts.append(
            f'<line x1="{x:.1f}" y1="0" x2="{x:.1f}" y2="{height - 18}" stroke="{color}" '
            f'stroke-dasharray="4 3" stroke-width="1"/>'
        )
    for index, entry in enumerate(verbosity):
        y = gap + index * (bar_h + gap)
        parts.append(f'<text x="0" y="{y + bar_h - 4}" font-size="12">{html.escape(entry.rater)}</text>')
        if entry.longer_win_rate is None:
            parts.append(
                f'<text x="{label_w + 6}" y="{y + bar_h - 4}" font-size="11" fill="#8a9199">'
                f"no data ({entry.judged} non-tie judgments)</text>"
            )
            continue
        bar_width = entry.longer_win_rate * width_px
        if entry.verdict == "longer-favoring":
            color = "#b02a37"
        elif entry.verdict == "shorter-favoring":
            color = "#0a7a3d"
        else:
            color = "#2f6feb"
        parts.append(
            f'<rect x="{label_w}" y="{y}" width="{bar_width:.1f}" height="{bar_h}" fill="{color}">'
            f"<title>{html.escape(entry.rater)}: {entry.longer_wins}/{entry.judged} longer wins "
            f"({entry.longer_win_rate:.0%}) — {entry.verdict}</title></rect>"
        )
        parts.append(
            f'<text x="{label_w + bar_width + 6:.1f}" y="{y + bar_h - 4}" font-size="11" fill="#5a6169">'
            f"{entry.longer_win_rate:.0%}</text>"
        )
    parts.append(
        f'<text x="{label_w}" y="{height - 4}" font-size="10" fill="#8a9199">'
        f"dashed ticks: {VERB_SHORTER_FAVORING:.0%} shorter-favoring · {VERB_WARN_RATE:.0%} warn · "
        f"{VERB_BLOCK_RATE:.0%} block</text>"
    )
    parts.append("</svg>")
    return "".join(parts)


def _calibration_chart(checkpoints: List[CheckpointDrift]) -> str:
    """Inline SVG: Krippendorff alpha per checkpoint, baseline as a reference line."""
    if not checkpoints:
        return '<p class="sub">No checkpoints.</p>'
    named = [(entry.name, entry.alpha) for entry in checkpoints]
    alphas = [alpha for (_name, alpha) in named if alpha is not None]
    floor = min(alphas + [0.0]) - 0.1
    ceiling = max(alphas + [0.0]) + 0.1
    if ceiling <= floor:
        ceiling = floor + 1.0
    left, right, top, bottom = 46, 640, 16, 210

    def x_for(index: int) -> float:
        if len(named) == 1:
            return (left + right) / 2.0
        return left + index * (right - left) / (len(named) - 1)

    def y_for(alpha: float) -> float:
        return bottom - (alpha - floor) / (ceiling - floor) * (bottom - top)

    parts = [
        '<svg id="calibration-chart" role="img" aria-label="Alpha per checkpoint" '
        'viewBox="0 0 760 250" width="100%">'
    ]
    parts.append(f'<line x1="{left}" y1="{bottom}" x2="{right}" y2="{bottom}" stroke="#dfe2e6"/>')
    zero_y = y_for(0.0)
    parts.append(
        f'<line x1="{left}" y1="{zero_y:.1f}" x2="{right}" y2="{zero_y:.1f}" '
        f'stroke="#8a9199" stroke-dasharray="2 3"/>'
    )
    parts.append(
        f'<text x="{left - 6}" y="{zero_y + 3:.1f}" font-size="10" fill="#8a9199" text-anchor="end">0</text>'
    )
    baseline_alpha = checkpoints[0].alpha
    if baseline_alpha is not None:
        baseline_y = y_for(baseline_alpha)
        parts.append(
            f'<line x1="{left}" y1="{baseline_y:.1f}" x2="{right}" y2="{baseline_y:.1f}" '
            f'stroke="#2f6feb" stroke-dasharray="5 4"/>'
        )
        parts.append(
            f'<text x="{right}" y="{baseline_y - 4:.1f}" font-size="10" fill="#2f6feb" '
            f'text-anchor="end">baseline alpha {baseline_alpha:.3f}</text>'
        )
    points = []
    for index, (name, alpha) in enumerate(named):
        x = x_for(index)
        parts.append(
            f'<text x="{x:.1f}" y="232" font-size="11" text-anchor="middle">{html.escape(name)}</text>'
        )
        if alpha is None:
            parts.append(
                f'<circle cx="{x:.1f}" cy="{bottom - 6}" r="4" fill="none" stroke="#8a9199">'
                f"<title>{html.escape(name)}: alpha n/a</title></circle>"
            )
            continue
        points.append((x, y_for(alpha), name, alpha))
    if len(points) >= 2:
        polyline = " ".join(f"{x:.1f},{y:.1f}" for (x, y, _name, _alpha) in points)
        parts.append(f'<polyline points="{polyline}" fill="none" stroke="#2f6feb" stroke-width="2"/>')
    for (x, y, name, alpha) in points:
        parts.append(
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="#2f6feb">'
            f"<title>{html.escape(name)}: alpha {alpha:.3f}</title></circle>"
        )
        parts.append(
            f'<text x="{x:.1f}" y="{y - 9:.1f}" font-size="10" text-anchor="middle" fill="#1a1d21">'
            f"{alpha:.3f}</text>"
        )
    parts.append("</svg>")
    return "".join(parts)


def _summary_forest_chart(report: DriftReport) -> str:
    """Inline SVG forest plot: point estimates with CI whiskers per agreement stat."""
    boot = report.bootstrap
    kboot = report.bootstrap_kappa
    rows = [
        (
            "Panel alpha (Krippendorff)",
            report.reliability.alpha,
            boot.low if boot is not None else None,
            boot.high if boot is not None else None,
        ),
        (
            "Panel kappa (Cohen)",
            kboot.point if kboot is not None else None,
            kboot.low if kboot is not None else None,
            kboot.high if kboot is not None else None,
        ),
    ]
    for pair in report.agreement:
        label = f"{pair.rater_a} / {pair.rater_b}"
        rows.append((f"{label} — alpha", pair.alpha, None, None))
        rows.append((f"{label} — kappa", pair.kappa, None, None))
    if all(point is None for _label, point, _low, _high in rows):
        return '<p class="sub">No agreement statistics to chart yet.</p>'
    label_w, plot_w, row_h, gap, axis_h = 250, 520, 30, 6, 26
    height = axis_h + len(rows) * (row_h + gap) + gap

    def x(value: float) -> float:
        return label_w + value * plot_w

    parts = [
        '<svg role="img" aria-label="Agreement forest plot with bootstrap confidence intervals" '
        f'viewBox="0 0 990 {height}" width="100%">'
    ]
    for tick in (0.0, 0.2, 0.4, 0.6, 0.8, 1.0):
        parts.append(
            f'<line x1="{x(tick):.1f}" y1="{axis_h - 6}" x2="{x(tick):.1f}" y2="{height - gap}" '
            f'stroke="#eceef0" stroke-width="1"/>'
            f'<text x="{x(tick):.1f}" y="{axis_h - 10}" font-size="10" fill="#8a9199" '
            f'text-anchor="middle">{tick:.1f}</text>'
        )
    for band, name, tint in (
        (ALPHA_TENTATIVE, "tentative", "#9a6700"),
        (ALPHA_RELIABLE, "reliable", "#0a7a3d"),
    ):
        parts.append(
            f'<line x1="{x(band):.1f}" y1="{axis_h - 6}" x2="{x(band):.1f}" y2="{height - gap}" '
            f'stroke="{tint}" stroke-dasharray="4 3" stroke-width="1"/>'
            f'<text x="{x(band):.1f}" y="{axis_h + 5}" font-size="9" fill="{tint}" '
            f'text-anchor="middle">{name}</text>'
        )
    for index, (label, point, low, high) in enumerate(rows):
        y = axis_h + gap + index * (row_h + gap) + row_h / 2
        parts.append(f'<text x="0" y="{y + 4:.1f}" font-size="12">{html.escape(label)}</text>')
        if point is None:
            parts.append(
                f'<text x="{label_w + 6}" y="{y + 4:.1f}" font-size="11" fill="#8a9199">n/a</text>'
            )
            continue
        if low is not None and high is not None:
            parts.append(
                f'<line x1="{x(low):.1f}" y1="{y:.1f}" x2="{x(high):.1f}" y2="{y:.1f}" '
                f'stroke="#5a6169" stroke-width="2"/>'
                f'<line x1="{x(low):.1f}" y1="{y - 5:.1f}" x2="{x(low):.1f}" y2="{y + 5:.1f}" '
                f'stroke="#5a6169" stroke-width="2"/>'
                f'<line x1="{x(high):.1f}" y1="{y - 5:.1f}" x2="{x(high):.1f}" y2="{y + 5:.1f}" '
                f'stroke="#5a6169" stroke-width="2"/>'
            )
        tooltip = f"{html.escape(label)}: point {_fmt_number(point)}"
        if low is not None and high is not None:
            tooltip += f", CI [{_fmt_number(low)}, {_fmt_number(high)}]"
        parts.append(
            f'<circle cx="{x(point):.1f}" cy="{y:.1f}" r="5" fill="#2f6feb">'
            f"<title>{tooltip}</title></circle>"
        )
        note = (
            f"[{_fmt_number(low)}, {_fmt_number(high)}]"
            if low is not None and high is not None
            else "point only"
        )
        parts.append(
            f'<text x="{label_w + plot_w + 8}" y="{y + 4:.1f}" font-size="11" fill="#5a6169">'
            f"{_fmt_number(point)} {note}</text>"
        )
    parts.append("</svg>")
    return "".join(parts)


def render_summary_html(report: DriftReport, title: str = "judge-drift-check") -> str:
    """Render the compact zero-CDN agreement summary: forest plot + pair table.

    One static self-contained file — inline CSS, inline SVG, no scripts, no
    remote references. Same judgments in, same summary out.
    """
    color, tint = _DECISION_COLORS[report.decision]
    counts = report.counts
    forest = _summary_forest_chart(report)
    pair_rows = "".join(
        "<tr>"
        f"<td>{html.escape(pair.rater_a)}</td>"
        f"<td>{html.escape(pair.rater_b)}</td>"
        f"<td>{pair.shared_items}</td>"
        f"<td>{_fmt_number(pair.alpha)}</td>"
        f"<td>{_fmt_number(pair.kappa)}</td>"
        "</tr>"
        for pair in report.agreement
    ) or '<tr><td colspan="5">Fewer than two raters — no pairwise agreement.</td></tr>'
    boot = report.bootstrap
    if boot is not None and boot.low is not None and boot.high is not None:
        ci_note = (
            f"alpha {boot.level:.0%} percentile bootstrap CI "
            f"[{_fmt_number(boot.low)}, {_fmt_number(boot.high)}] over {boot.valid} resamples "
            f"(seed {boot.seed})"
        )
    else:
        ci_note = "no CI — rerun with --bootstrap N to attach percentile bootstrap intervals"
    kboot = report.bootstrap_kappa
    if kboot is not None and kboot.low is not None and kboot.high is not None:
        kappa_note = f"kappa {kboot.level:.0%} CI [{_fmt_number(kboot.low)}, {_fmt_number(kboot.high)}]"
    elif kboot is not None and kboot.point is not None:
        kappa_note = "kappa point estimate only"
    else:
        kappa_note = "panel kappa needs exactly two raters — n/a here"
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)} — agreement summary</title>
<style>
body {{ font-family: system-ui, -apple-system, "Segoe UI", sans-serif; margin: 0; background: #f6f7f9; color: #1a1d21; }}
main {{ max-width: 920px; margin: 0 auto; padding: 24px 16px 48px; }}
h1 {{ font-size: 1.3rem; margin: 0 0 4px; }}
h2 {{ font-size: 1.0rem; margin: 26px 0 8px; }}
.sub {{ color: #5a6169; font-size: 0.85rem; margin-bottom: 16px; }}
.banner {{ border-radius: 10px; padding: 12px 16px; font-size: 1.05rem; font-weight: 700;
  color: {color}; background: {tint}; border: 2px solid {color}; }}
.banner small {{ display: block; font-weight: 400; font-size: 0.78rem; margin-top: 4px; }}
table {{ border-collapse: collapse; width: 100%; background: #fff; border: 1px solid #dfe2e6; border-radius: 8px; font-size: 0.85rem; }}
th, td {{ text-align: left; padding: 6px 10px; border-bottom: 1px solid #eceef0; }}
th {{ background: #f0f2f4; font-size: 0.75rem; text-transform: uppercase; letter-spacing: 0.04em; }}
footer {{ margin-top: 30px; font-size: 0.75rem; color: #8a9199; }}
</style>
</head>
<body>
<main>
<h1>{html.escape(title)} — inter-rater agreement summary</h1>
<div class="sub">Panel + pairwise agreement with bootstrap confidence intervals — one static file, zero CDN, zero scripts.</div>

<div class="banner">{report.decision.upper()} — decision score {report.score}
<small>{counts["raters"]} raters · {counts["items"]} items · {counts["judgments"]} judgments ·
{ci_note} · {kappa_note}</small></div>

<h2>Agreement forest plot (0–1 scale; dashed guides: {ALPHA_TENTATIVE:.3f} tentative, {ALPHA_RELIABLE:.2f} reliable)</h2>
{forest}

<h2>Rater pairs</h2>
<table>
<thead><tr><th>Rater A</th><th>Rater B</th><th>Shared items</th><th>Krippendorff alpha</th><th>Cohen kappa</th></tr></thead>
<tbody>{pair_rows}</tbody>
</table>
<p class="sub">Alpha uses pooled marginals; kappa uses each rater's own marginals. Whiskers are percentile bootstrap CIs where present; dots are point estimates.</p>

<footer>Deterministic: no randomness, no network, no scripts at render time. Same judgments in, same summary out.</footer>
</main>
</body>
</html>
"""

def render_html(report: DriftReport, title: str = "judge-drift-check") -> str:
    """Render the self-contained interactive HTML report."""
    color, tint = _DECISION_COLORS[report.decision]
    counts = report.counts
    position = report.position
    reliability = report.reliability

    signal_rows = "".join(
        f'<li class="signal {s.severity}"><span class="chip {s.severity}">{s.severity.upper()}</span>'
        f'<code>{html.escape(s.code)}</code> {html.escape(s.message)}</li>'
        for s in report.signals
    ) or '<li class="signal pass">No drift signals — the panel is stable.</li>'

    verbosity_rows = "".join(
        "<tr>"
        f"<td>{html.escape(v.rater)}</td>"
        f"<td>{v.judged}</td>"
        f"<td>{v.longer_wins}</td>"
        f"<td>{_fmt_rate(v.longer_win_rate)}</td>"
        f"<td>{_fmt_number(v.mean_len_delta, 1)}</td>"
        f'<td><span class="chip {"bad" if v.verdict == "longer-favoring" else "ok"}">{v.verdict}</span></td>'
        "</tr>"
        for v in report.verbosity
    ) or '<tr><td colspan="6">No non-tie judgments.</td></tr>'

    swap_rows = "".join(
        f'<tr class="{"flip" if row.flipped else "stable"}" data-flipped="{"1" if row.flipped else "0"}">'
        f"<td>{html.escape(row.rater)}</td>"
        f"<td>{html.escape(row.item_id)}</td>"
        f"<td>{html.escape(row.first_order_choice)}</td>"
        f"<td>{html.escape(row.second_order_choice)}</td>"
        f'<td>{"FLIP" if row.flipped else "stable"}</td>'
        "</tr>"
        for row in position.rows
    ) or '<tr><td colspan="5">No (rater, item) pair was judged in both orders.</td></tr>'

    pos_chart = _pos_chart(position)
    verb_chart = _verb_chart(report.verbosity)
    cal_chart = _calibration_chart(report.checkpoints)
    cal_rows = "".join(
        "<tr>"
        f"<td>{html.escape(entry.name)}</td>"
        f"<td>{entry.judgments}</td>"
        f"<td>{entry.raters}</td>"
        f"<td>{_fmt_number(entry.alpha)}</td>"
        f"<td>{_fmt_drift(entry.alpha_drift)}</td>"
        f"<td>{entry.flip_pairs}</td>"
        f"<td>{entry.flips}</td>"
        f"<td>{_fmt_rate(entry.flip_rate)}</td>"
        f"<td>{_fmt_rate(entry.mean_longer_win_rate)}</td>"
        "</tr>"
        for entry in report.checkpoints
    ) or '<tr><td colspan="9">No checkpoints.</td></tr>'
    if len(report.checkpoints) >= 2:
        cal_note = (
            "Drift = alpha at each checkpoint minus alpha at the first checkpoint "
            f"({html.escape(report.checkpoints[0].name)!r}). CAL-001 blocks at |Δalpha| >= 0.30; "
            "CAL-002 warns at |Δalpha| >= 0.15."
        )
    else:
        cal_note = (
            "Only one checkpoint — nothing to drift against yet. Tag judgments with an optional "
            '"checkpoint" field (free-form string, e.g. "run-2"); the first checkpoint seen is the '
            "drift baseline. Judgments without the field belong to the baseline checkpoint."
        )

    ci_text = ""
    if report.bootstrap is not None and report.bootstrap.low is not None and report.bootstrap.high is not None:
        ci_text = (
            f" · {report.bootstrap.level:.0%} CI "
            f"[{_fmt_number(report.bootstrap.low)}, {_fmt_number(report.bootstrap.high)}]"
        )
    agreement_rows = "".join(
        "<tr>"
        f"<td>{html.escape(pair.rater_a)}</td>"
        f"<td>{html.escape(pair.rater_b)}</td>"
        f"<td>{pair.shared_items}</td>"
        f"<td>{_fmt_number(pair.alpha)}</td>"
        f"<td>{_fmt_number(pair.kappa)}</td>"
        "</tr>"
        for pair in report.agreement
    ) or '<tr><td colspan="5">Fewer than two raters — no pairwise agreement.</td></tr>'
    rubric_rows = "".join(
        "<tr>"
        f"<td>{html.escape(row.variant)}</td>"
        f"<td>{row.raters}</td>"
        f"<td>{row.pairable_items}</td>"
        f"<td>{_fmt_number(row.alpha)}</td>"
        f"<td>{html.escape(row.band)}</td>"
        f"<td>{_fmt_drift(row.alpha_delta)}</td>"
        "</tr>"
        for row in report.rubrics
    ) or '<tr><td colspan="6">No rubric rows.</td></tr>'

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)} — judge drift report</title>
<style>
:root {{ color-scheme: light dark; }}
body {{ font-family: system-ui, -apple-system, "Segoe UI", sans-serif; margin: 0; background: #f6f7f9; color: #1a1d21; }}
main {{ max-width: 960px; margin: 0 auto; padding: 24px 16px 64px; }}
h1 {{ font-size: 1.4rem; margin: 0 0 4px; }}
h2 {{ font-size: 1.05rem; margin: 28px 0 8px; }}
.sub {{ color: #5a6169; font-size: 0.85rem; margin-bottom: 20px; }}
.banner {{ border-radius: 10px; padding: 14px 18px; font-size: 1.1rem; font-weight: 700;
  color: {color}; background: {tint}; border: 2px solid {color}; }}
.banner small {{ display: block; font-weight: 400; font-size: 0.8rem; margin-top: 4px; }}
.cards {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 12px; margin-top: 16px; }}
.card {{ background: #fff; border: 1px solid #dfe2e6; border-radius: 10px; padding: 14px; }}
.card .label {{ font-size: 0.75rem; text-transform: uppercase; letter-spacing: 0.05em; color: #5a6169; }}
.card .value {{ font-size: 1.5rem; font-weight: 700; margin: 4px 0; }}
.card .detail {{ font-size: 0.8rem; color: #5a6169; }}
table {{ border-collapse: collapse; width: 100%; background: #fff; border: 1px solid #dfe2e6; border-radius: 8px; font-size: 0.85rem; }}
th, td {{ text-align: left; padding: 6px 10px; border-bottom: 1px solid #eceef0; }}
th {{ background: #f0f2f4; font-size: 0.75rem; text-transform: uppercase; letter-spacing: 0.04em; }}
tr.flip td {{ background: #fdecee; }}
.chip {{ display: inline-block; border-radius: 999px; padding: 1px 9px; font-size: 0.72rem; font-weight: 700; }}
.chip.block, .chip.bad {{ background: #fdecee; color: #b02a37; border: 1px solid #b02a37; }}
.chip.warn {{ background: #fff4d6; color: #9a6700; border: 1px solid #9a6700; }}
.chip.pass, .chip.ok {{ background: #e7f6ec; color: #0a7a3d; border: 1px solid #0a7a3d; }}
ul.signals {{ list-style: none; padding: 0; }}
ul.signals li {{ background: #fff; border: 1px solid #dfe2e6; border-radius: 8px; padding: 8px 12px; margin: 6px 0; font-size: 0.85rem; }}
ul.signals li.block {{ border-left: 4px solid #b02a37; }}
ul.signals li.warn {{ border-left: 4px solid #9a6700; }}
ul.signals li.pass {{ border-left: 4px solid #0a7a3d; }}
.toolbar {{ display: flex; gap: 8px; flex-wrap: wrap; margin: 8px 0; }}
.toolbar button {{ border: 1px solid #dfe2e6; background: #fff; border-radius: 999px; padding: 4px 12px;
  font-size: 0.8rem; cursor: pointer; }}
.toolbar button.active {{ background: #1a1d21; color: #fff; border-color: #1a1d21; }}
.toolbar input {{ flex: 1; min-width: 160px; border: 1px solid #dfe2e6; border-radius: 8px; padding: 5px 10px; font-size: 0.85rem; }}
footer {{ margin-top: 36px; font-size: 0.75rem; color: #8a9199; }}
</style>
</head>
<body>
<main>
<h1>{html.escape(title)} — judge drift report</h1>
<div class="sub">A/B swap flips · verbosity bias · Krippendorff alpha · pairwise agreement & bootstrap CI · rubric-swap sensitivity · calibration drift — one self-contained file, zero CDN.</div>

<div class="banner">{report.decision.upper()} — decision score {report.score}
<small>{counts["raters"]} raters · {counts["items"]} items · {counts["judgments"]} judgments ·
{counts["flip_pairs"]} swap pairs · {counts["flips"]} flips · {counts["signals_block"]} block + {counts["signals_warn"]} warn signals · {counts.get("checkpoints", len(report.checkpoints))} checkpoints</small></div>

<div class="cards">
<div class="card"><div class="label">Position bias (swap flips)</div>
<div class="value">{_fmt_rate(position.flip_rate)}</div>
<div class="detail">{position.flips} flips / {position.pairs} both-order pairs</div></div>
<div class="card"><div class="label">Krippendorff alpha</div>
<div class="value">{_fmt_number(reliability.alpha)}</div>
<div class="detail">{reliability.band} · {reliability.pairable_items} pairable items · {reliability.raters} raters{ci_text}</div></div>
<div class="card"><div class="label">Verbosity signals</div>
<div class="value">{sum(1 for s in report.signals if s.code.startswith("VERB"))}</div>
<div class="detail">longer-win rates in the table below</div></div>
</div>

<h2>Signals</h2>
<ul class="signals">{signal_rows}</ul>

<h2>Position bias per rater (swap pairs)</h2>
{pos_chart}

<h2>Verbosity bias (per rater)</h2>
{verb_chart}
<table>
<thead><tr><th>Rater</th><th>Non-tie judgments</th><th>Longer wins</th><th>Longer-win rate</th><th>Mean length delta (chars)</th><th>Verdict</th></tr></thead>
<tbody>{verbosity_rows}</tbody>
</table>

<h2>Swap-pair detail</h2>
<div class="toolbar" role="group" aria-label="swap pair filters">
<button type="button" class="filter active" data-filter="all">All ({len(position.rows)})</button>
<button type="button" class="filter" data-filter="flips">Flips ({position.flips})</button>
<button type="button" class="filter" data-filter="stable">Stable ({position.pairs - position.flips})</button>
<input id="swap-search" type="search" placeholder="Filter by rater or item id…" aria-label="Filter swap pairs">
</div>
<table id="swap-table">
<thead><tr><th>Rater</th><th>Item</th><th>Choice with A first</th><th>Choice with B first</th><th>Result</th></tr></thead>
<tbody>{swap_rows}</tbody>
</table>

<h2>Pairwise agreement (rater pairs)</h2>
<table>
<thead><tr><th>Rater A</th><th>Rater B</th><th>Shared items</th><th>Krippendorff alpha</th><th>Cohen kappa</th></tr></thead>
<tbody>{agreement_rows}</tbody>
</table>
<p class="sub">Alpha uses pooled marginals; kappa uses each rater's own marginals. They differ by construction — both are shown so the chance correction is explicit.</p>

<h2>Rubric-swap sensitivity</h2>
<table>
<thead><tr><th>Rubric variant</th><th>Raters</th><th>Pairable items</th><th>Alpha</th><th>Band</th><th>Δ alpha vs default</th></tr></thead>
<tbody>{rubric_rows}</tbody>
</table>
<p class="sub">Each variant re-derives the canonical label set under a different policy (which presentation order wins, ties dropped). RUB-001 blocks on a band shift or |Δalpha| >= 0.25; RUB-002 warns at >= 0.10.</p>

<h2>Calibration drift across judge checkpoints</h2>
{cal_chart}
<table>
<thead><tr><th>Checkpoint</th><th>Judgments</th><th>Raters</th><th>Alpha</th><th>Δ alpha vs baseline</th><th>Swap pairs</th><th>Flips</th><th>Flip rate</th><th>Mean longer-win rate</th></tr></thead>
<tbody>{cal_rows}</tbody>
</table>
<p class="sub">{cal_note}</p>

<footer>Deterministic: no randomness, no network at render time. Same judgments in, same report out.</footer>
</main>
<script>
(function () {{
  var buttons = document.querySelectorAll(".toolbar .filter");
  var search = document.getElementById("swap-search");
  var rows = document.querySelectorAll("#swap-table tbody tr");
  var active = "all";
  function apply() {{
    var query = (search.value || "").toLowerCase();
    rows.forEach(function (row) {{
      var flipped = row.getAttribute("data-flipped") === "1";
      var okFilter = active === "all" || (active === "flips" && flipped) || (active === "stable" && !flipped);
      var okSearch = !query || row.textContent.toLowerCase().indexOf(query) !== -1;
      row.style.display = okFilter && okSearch ? "" : "none";
    }});
  }}
  buttons.forEach(function (button) {{
    button.addEventListener("click", function () {{
      buttons.forEach(function (b) {{ b.classList.remove("active"); }});
      button.classList.add("active");
      active = button.getAttribute("data-filter");
      apply();
    }});
  }});
  search.addEventListener("input", apply);
}})();
</script>
</body>
</html>
"""


def render_json(report: DriftReport) -> str:
    """Deterministic JSON summary of the full drift report."""
    return json.dumps(report.as_dict(), indent=2, sort_keys=True, allow_nan=False) + "\n"
