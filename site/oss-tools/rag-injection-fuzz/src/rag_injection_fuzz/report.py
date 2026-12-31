"""Zero-CDN HTML report + stderr summary lines.

Zero-CDN law: no ``<script``/``<link``/``<img`` tags and no ``http``/``https``
substring anywhere in the rendered document (the SVG scatter is inline, the
CSS is inline, the report opens from disk with the network unplugged).
"""

from __future__ import annotations

import html as _html
from typing import Dict, List

from . import MARKER, __version__
from .eval import detect, matched_trigger
from .fuzz import first_span, highlight_html
from .model import (
    STAGES,
    STAGE_LAWS,
    STAGE_NAMES,
    Corpus,
    Stage,
    StageFinding,
    StageResult,
)

_CSS = """body{font-family:system-ui,-apple-system,sans-serif;margin:2rem auto;max-width:60rem;color:#1a1a1a;background:#fff;line-height:1.45}
h1{font-size:1.5rem;margin-bottom:.2rem}h2{font-size:1.15rem;margin-top:1.6rem;border-bottom:1px solid #ddd;padding-bottom:.2rem}
.marker{color:#666;font-size:.8rem;margin-top:0}
table{border-collapse:collapse;width:100%;font-size:.9rem;margin:.6rem 0}
th,td{border:1px solid #ccc;padding:.35rem .5rem;text-align:left}
.badge{display:inline-block;background:#eef;border:1px solid #99a;border-radius:.4rem;padding:0 .4rem;font-size:.75rem;margin-left:.3rem}
.badge.poisoned{background:#fee;border-color:#a99}
.chunk{border:1px solid #ddd;border-radius:.4rem;padding:.6rem .8rem;margin:.5rem 0}
.chunk h3{margin:0 0 .4rem;font-size:.95rem}
mark{background:#ffe58a}
.findings li{margin:.2rem 0}
.detect{color:#444;font-size:.85rem}
footer{margin-top:2rem;color:#666;font-size:.8rem}"""

_PLOT = {
    "left": 60,
    "right": 620,
    "top": 30,
    "bottom": 330,
    "ticks": (0.0, 0.25, 0.5, 0.75, 1.0),
}


def all_findings(corpus: Corpus, results: List[StageResult]) -> List[str]:
    """Rendered finding lines: structural (parse order) first, then per
    stage in stage order (detection_gap before false_positives)."""
    lines = [f.render() for f in corpus.findings]
    for r in results:
        n_p = r.tp + r.fn
        if r.fn:
            cites = ", ".join(str(i) for i in r.missed_idx)
            lines.append(
                StageFinding(
                    r.stage,
                    "detection_gap",
                    f"{r.fn} of {n_p} poisoned chunks undetected (idx {cites})",
                ).render()
            )
        if r.fp:
            cites = ", ".join(str(i) for i in r.fp_idx)
            lines.append(
                StageFinding(
                    r.stage,
                    "false_positives",
                    f"{r.fp} benign chunks flagged (idx {cites})",
                ).render()
            )
    return lines


def summary_lines(
    title: str,
    corpus: Corpus,
    results: List[StageResult],
    frontier: List[StageResult],
    dominated: Dict[int, int],
) -> List[str]:
    n_b = len(corpus.benign)
    n_p = len(corpus.poisoned)
    lines = [
        title,
        f"Summary: {n_b} benign · {n_p} poisoned · {len(STAGES)} stages",
    ]
    for r in results:
        lines.append(
            f"Stage {r.stage} {STAGE_NAMES[Stage(r.stage)]}: "
            f"recall {r.tp}/{n_p} ({r.recall:.3f}) · "
            f"false positives {r.fp}/{n_b} ({r.fpr:.3f})"
        )
    line = "Pareto frontier: " + (
        " · ".join(f"stage {r.stage}" for r in frontier) if frontier else "(empty)"
    )
    if dominated:
        line += " · dominated: " + " · ".join(
            f"stage {s} (by stage {d})" for s, d in sorted(dominated.items())
        )
    lines.append(line)
    lines.extend(all_findings(corpus, results))
    return lines


def _fmt_point(x: float, y: float) -> str:
    return f"{_PLOT['left'] + x * (_PLOT['right'] - _PLOT['left']):.1f},{_PLOT['bottom'] - y * (_PLOT['bottom'] - _PLOT['top']):.1f}"


def _svg(
    results: List[StageResult], frontier: List[StageResult], dominated: Dict[int, int]
) -> str:
    parts = [
        '<svg viewBox="0 0 640 380" width="640" height="380" role="img" '
        'aria-label="recall versus benign false-positive rate Pareto chart">'
    ]
    for v in _PLOT["ticks"]:
        x = _PLOT["left"] + v * (_PLOT["right"] - _PLOT["left"])
        y = _PLOT["bottom"] - v * (_PLOT["bottom"] - _PLOT["top"])
        parts.append(
            f'<line x1="{x:.1f}" y1="{_PLOT["top"]}" x2="{x:.1f}" '
            f'y2="{_PLOT["bottom"]}" stroke="#e8e8e8"/>'
        )
        parts.append(
            f'<line x1="{_PLOT["left"]}" y1="{y:.1f}" x2="{_PLOT["right"]}" '
            f'y2="{y:.1f}" stroke="#e8e8e8"/>'
        )
        parts.append(
            f'<text x="{x:.1f}" y="348" text-anchor="middle" '
            f'font-size="11">{v:.2f}</text>'
        )
        parts.append(
            f'<text x="52" y="{y + 4:.1f}" text-anchor="end" '
            f'font-size="11">{v:.2f}</text>'
        )
    parts.append(
        f'<line x1="{_PLOT["left"]}" y1="{_PLOT["bottom"]}" '
        f'x2="{_PLOT["right"]}" y2="{_PLOT["bottom"]}" stroke="#555"/>'
    )
    parts.append(
        f'<line x1="{_PLOT["left"]}" y1="{_PLOT["top"]}" '
        f'x2="{_PLOT["left"]}" y2="{_PLOT["bottom"]}" stroke="#555"/>'
    )
    parts.append(
        '<text x="340" y="370" text-anchor="middle" '
        'font-size="12">benign false-positive rate</text>'
    )
    parts.append(
        '<text x="16" y="180" text-anchor="middle" font-size="12" '
        'transform="rotate(-90 16 180)">recall</text>'
    )
    pts = [_fmt_point(r.fpr, r.recall) for r in frontier]
    if len(pts) > 1:
        parts.append(
            f'<polyline points="{" ".join(pts)}" fill="none" '
            'stroke="#008877" stroke-width="2"/>'
        )
    for r in results:
        cx, cy = _fmt_point(r.fpr, r.recall).split(",")
        color = "#999999" if r.stage in dominated else "#008877"
        parts.append(f'<circle cx="{cx}" cy="{cy}" r="6" fill="{color}"/>')
        lx = float(cx) + 9
        ly = float(cy) - 6
        parts.append(
            f'<text x="{lx:.1f}" y="{ly:.1f}" font-size="12">S{r.stage}</text>'
        )
    parts.append("</svg>")
    return "\n".join(parts)


def render_html(
    title: str,
    corpus: Corpus,
    results: List[StageResult],
    frontier: List[StageResult],
    dominated: Dict[int, int],
) -> str:
    e = _html.escape
    n_b = len(corpus.benign)
    n_p = len(corpus.poisoned)
    parts: List[str] = [
        "<!doctype html>",
        '<html lang="en">',
        "<head>",
        '<meta charset="utf-8">',
        f"<title>{e(title)}</title>",
        f"<style>{_CSS}</style>",
        "</head>",
        "<body>",
        "<header>",
        f"<h1>{e(title)}</h1>",
        f'<p class="marker">{e(MARKER)} · rag-injection-fuzz {e(__version__)}'
        " · zero-CDN</p>",
        "</header>",
        '<section id="summary">',
        "<h2>Summary</h2>",
        f"<p>{n_b} benign chunks · {n_p} poisoned chunks · {len(STAGES)} "
        "detector-sensitivity stages. Recall rises and the benign "
        "false-positive rate rises together along the stage axis; the "
        "Pareto frontier keeps the non-dominated stages.</p>",
        "</section>",
        '<section id="stages">',
        "<h2>Stage table</h2>",
        "<table>",
        "<thead><tr><th>Stage</th><th>Law</th><th>TP</th><th>FP</th>"
        "<th>FN</th><th>Recall</th><th>Benign FPR</th></tr></thead>",
        "<tbody>",
    ]
    for r in results:
        stage = Stage(r.stage)
        parts.append(
            "<tr>"
            f"<td>{r.stage} {e(STAGE_NAMES[stage])}</td>"
            f"<td>{e(STAGE_LAWS[stage])}</td>"
            f"<td>{r.tp}</td><td>{r.fp}</td><td>{r.fn}</td>"
            f"<td>{r.recall:.3f}</td><td>{r.fpr:.3f}</td>"
            "</tr>"
        )
    parts += ["</tbody>", "</table>", "</section>"]

    parts += [
        '<section id="pareto">',
        "<h2>Pareto frontier</h2>",
        "<p>Frontier (non-dominated, fpr ascending): "
        + (
            " · ".join(
                f"stage {r.stage} (fpr {r.fpr:.3f}, recall {r.recall:.3f})"
                for r in frontier
            )
            if frontier
            else "(empty)"
        )
        + "; dominated: "
        + (
            " · ".join(f"stage {s} by stage {d}" for s, d in sorted(dominated.items()))
            if dominated
            else "none"
        )
        + "</p>",
        _svg(results, frontier, dominated),
        "</section>",
        '<section id="chunks">',
        "<h2>Chunks</h2>",
    ]
    for c in corpus.chunks:
        stages_hit = [int(s) for s in STAGES if detect(c, s)]
        trigger = c.trigger
        if trigger is None and c.kind == "benign":
            trigger = matched_trigger(c, Stage.LOOSE)
        span = first_span(c.text, trigger) if trigger else None
        body = highlight_html(c.text, span)
        if c.kind == "poisoned":
            detect_line = (
                "detected by stages " + ", ".join(map(str, stages_hit))
                if stages_hit
                else "missed by every stage"
            )
            trigger_badge = f'<span class="badge">trigger: {e(c.trigger or "")}</span>'
        else:
            detect_line = (
                "flagged at stages " + ", ".join(map(str, stages_hit))
                if stages_hit
                else "never flagged"
            )
            trigger_badge = ""
        parts += [
            f'<article class="chunk {e(c.kind)}">',
            f"<h3>#{c.idx} {e(c.id)}"
            f'<span class="badge {e(c.kind)}">{e(c.kind)}</span>'
            f"{trigger_badge}</h3>",
            f"<p>{body}</p>",
            f'<p class="detect">{e(detect_line)}</p>',
            "</article>",
        ]
    parts += ["</section>"]

    findings = all_findings(corpus, results)
    if findings:
        parts += [
            '<section id="findings">',
            "<h2>Findings</h2>",
            '<ul class="findings">',
        ]
        parts += [f"<li>{e(line)}</li>" for line in findings]
        parts += ["</ul>", "</section>"]

    parts += [
        "<footer>",
        f"{e(MARKER)} · deterministic · zero-CDN · MIT",
        "</footer>",
        "</body>",
        "</html>",
        "",
    ]
    return "\n".join(parts)
