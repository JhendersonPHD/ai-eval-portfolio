"""Deterministic artifact rendering: results.json, report.html, confusion-matrix.svg.

No clock, no randomness, no absolute paths: the same results dict always
produces byte-identical files (asserted in the tests and re-checked by the
CLI ``render`` command).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

_METRIC_ORDER = (
    "faithfulness",
    "citation_coverage",
    "hallucination_rate",
    "composite",
    "composite_band",
    "judge_precision",
    "judge_recall",
)

_CONFUSION_CELLS = (
    ("tp", "gold supported / predicted supported", "#2e7d32"),
    ("fn", "gold supported / predicted unsupported", "#c62828"),
    ("fp", "gold unsupported / predicted supported", "#ef6c00"),
    ("tn", "gold unsupported / predicted unsupported", "#546e7a"),
)


def write_results(results: dict, outdir: str | Path) -> list[str]:
    """Write the three artifacts under ``outdir``; return their names."""
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    names = ["results.json", "report.html", "confusion-matrix.svg"]
    (out / "results.json").write_text(
        json.dumps(results, indent=1, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    (out / "report.html").write_text(render_report(results), encoding="utf-8")
    (out / "confusion-matrix.svg").write_text(render_svg(results), encoding="utf-8")
    return names


def render_results_dict(results: dict) -> dict[str, str]:
    """Same bytes as write_results, in memory (for tests + ``render``)."""
    return {
        "results.json": json.dumps(results, indent=1, sort_keys=True, ensure_ascii=False) + "\n",
        "report.html": render_report(results),
        "confusion-matrix.svg": render_svg(results),
    }


def _esc(text: str) -> str:
    return (
        text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")
    )


def render_svg(results: dict) -> str:
    """2x2 confusion-matrix chart, one panel per profile (deterministic)."""
    panels = []
    profiles = sorted(results["profiles"].keys())
    for pi, profile in enumerate(profiles):
        conf = results["profiles"][profile]["confusion"]
        ox = 20 + pi * 340
        oy = 70
        cell = 110
        panels.append(
            f'<text x="{ox + cell}" y="{oy - 28}" text-anchor="middle" '
            f'font-family="monospace" font-size="15" fill="#eceff4">{_esc(profile)}</text>'
        )
        # column headers (predicted)
        for ci, (key, label, _) in enumerate((("tp", "", ""), ("fn", "", ""), ("fp", "", ""), ("tn", "", ""))):
            pass
        headers = (("predicted supported", 0), ("predicted unsupported", 1))
        for text, ci in headers:
            panels.append(
                f'<text x="{ox + 40 + ci * (cell + 30) + cell / 2}" y="{oy - 6}" text-anchor="middle" '
                f'font-family="monospace" font-size="10" fill="#9aa5b1">{_esc(text)}</text>'
            )
        grid = (("supported", 0, ("tp", "fn")), ("unsupported", 1, ("fp", "tn")))
        for row_label, ri, keys in grid:
            panels.append(
                f'<text x="{ox + 26}" y="{oy + 40 + ri * (cell + 30) + cell / 2}" '
                f'text-anchor="end" font-family="monospace" font-size="11" fill="#9aa5b1" '
                f'transform="rotate(-90 {ox + 26} {oy + 40 + ri * (cell + 30) + cell / 2})">'
                f"gold {_esc(row_label)}</text>"
            )
            for ci, key in enumerate(keys):
                color = dict((k, c) for k, _, c in _CONFUSION_CELLS)[key]
                x = ox + 40 + ci * (cell + 30)
                y = oy + 40 + ri * (cell + 30)
                panels.append(
                    f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="8" '
                    f'fill="{color}" opacity="0.85"/>'
                )
                panels.append(
                    f'<text x="{x + cell / 2}" y="{y + cell / 2 + 8}" text-anchor="middle" '
                    f'font-family="monospace" font-size="22" fill="#ffffff">{conf[key]}</text>'
                )
        uncited = conf.get("uncited", 0)
        panels.append(
            f'<text x="{ox + cell}" y="{oy + 2 * (cell + 30) + 66}" text-anchor="middle" '
            f'font-family="monospace" font-size="10" fill="#9aa5b1">uncited assertions: {uncited}</text>'
        )
    width = 40 + len(profiles) * 340
    height = 70 + 2 * 140 + 100
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" '
        f'width="{width}" height="{height}" viewBox="0 0 {width} {height}">'
        '<rect width="100%" height="100%" fill="#111820"/>'
        '<text x="20" y="30" font-family="monospace" font-size="14" fill="#eceff4">'
        "Citation-claim confusion matrix (cited claims: gold x predicted)</text>"
        + "\n".join(panels)
        + "</svg>\n"
    )


def render_report(results: dict) -> str:
    """Deterministic HTML report; embeds the confusion-matrix SVG inline."""
    parts = [
        "<!DOCTYPE html>",
        '<html lang="en"><head><meta charset="utf-8">',
        "<title>RAG citation-faithfulness lab</title>",
        "<style>body{background:#111820;color:#eceff4;font-family:monospace;margin:24px}"
        "table{border-collapse:collapse;margin:12px 0}td,th{border:1px solid #2a3441;"
        'padding:4px 8px;font-size:12px;text-align:left}.ok{color:#81c995}.bad{color:#f28b82}'
        ".gap{color:#fdd663}</style></head><body>",
        "<h1>RAG citation-faithfulness lab</h1>",
        "<p>Offline deterministic analyzer. Metrics from hand-labeled gold; "
        "judge precision/recall measure analyzer-vs-gold agreement.</p>",
    ]
    for profile in sorted(results["profiles"]):
        data = results["profiles"][profile]
        m = data["metrics"]
        parts.append(f"<h2>Profile: {_esc(profile)}</h2>")
        parts.append("<table><tr>" + "".join(f"<th>{k}</th>" for k in _METRIC_ORDER) + "</tr><tr>")
        for k in _METRIC_ORDER:
            v = m[k]
            cls = "ok" if k in ("faithfulness", "composite", "judge_precision", "judge_recall") and isinstance(v, float) and v >= 0.8 else (
                "bad" if isinstance(v, float) and v < 0.4 else ""
            )
            parts.append(f'<td class="{cls}">{v}</td>')
        parts.append("</tr></table>")
    parts.append(render_svg(results))
    for profile in sorted(results["profiles"]):
        data = results["profiles"][profile]
        parts.append(f"<h3>Per-case judgements: {_esc(profile)}</h3>")
        parts.append("<table><tr><th>case</th><th>sentence</th><th>gold</th>"
                     "<th>predicted</th><th>ratio</th><th>cite</th><th>status</th></tr>")
        for case in data["per_case"]:
            for row in case["rows"]:
                g = {True: "supported", False: "unsupported", None: "uncited"}[row["gold"]]
                p = {True: "supported", False: "unsupported", None: "uncited"}[row["predicted"]]
                gcls = "ok" if row["gold"] is True else ("bad" if row["gold"] is False else "gap")
                pcls = "ok" if row["predicted"] is True else ("bad" if row["predicted"] is False else "gap")
                parts.append(
                    "<tr>"
                    f"<td>{_esc(case['id'])}</td><td>{_esc(row['sentence'][:80])}</td>"
                    f'<td class="{gcls}">{g}</td><td class="{pcls}">{p}</td>'
                    f"<td>{row['ratio']}</td><td>{row['cite'] or '-'}</td>"
                    f"<td>{_esc(row['status'])}</td></tr>"
                )
        parts.append("</table>")
    parts.append("</body></html>")
    return "\n".join(parts) + "\n"
