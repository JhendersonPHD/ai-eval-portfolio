"""Deterministic self-contained HTML report renderer.

Reads only the results dict + module constants: no clock, no randomness, no
network, no filesystem. The same results.json always renders byte-identical
HTML (the ``report`` CLI subcommand proves it with a diff). All dynamic
strings are HTML-escaped.
"""
from __future__ import annotations

import html as _html

_BAND_COLORS = {
    "ceiling": "#2e7d32",
    "strong": "#558b2f",
    "developing": "#f9a825",
    "weak": "#ef6c00",
    "breaking": "#c62828",
}

_SOURCES = (
    ("arXiv 2602.03238", "https://arxiv.org/abs/2602.03238",
     "multi-target evaluation of LLM agents — why one composite score is not the evaluation target"),
    ("arXiv 2410.12222", "https://arxiv.org/abs/2410.12222",
     "hallucination / faithfulness grading on a 1-5 scale — methodology for the faithfulness axis"),
    ("arXiv 2609.07370", "https://arxiv.org/abs/2609.07370",
     "MCP tool-call reliability — 'tool calling is where agents break'"),
)

_CSS = """
body{font-family:system-ui,-apple-system,'Segoe UI',Roboto,sans-serif;margin:0;background:#f6f7f9;color:#1a1d21}
.wrap{max-width:960px;margin:0 auto;padding:24px 16px 48px}
header.card{background:#101418;color:#fff;border-radius:12px;padding:20px 24px;margin-bottom:20px}
header.card h1{margin:0 0 4px;font-size:22px}
header.card .meta{color:#aab2bd;font-size:13px}
.card{background:#fff;border:1px solid #e3e6ea;border-radius:12px;padding:16px 20px;margin-bottom:16px}
h2{font-size:17px;margin:0 0 4px}
h3{font-size:14px;margin:14px 0 6px;color:#3d4450}
.desc{color:#5b6472;font-size:13px;margin:0 0 10px}
.scoreline{display:flex;align-items:center;gap:12px;margin:6px 0 12px}
.score{font-size:26px;font-weight:700;font-variant-numeric:tabular-nums}
.band{font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:.06em;color:#fff;border-radius:999px;padding:3px 10px}
.bar{flex:1;height:10px;background:#e8ebef;border-radius:999px;overflow:hidden}
.bar>span{display:block;height:100%}
table{border-collapse:collapse;width:100%;font-size:13px;margin:6px 0}
th,td{text-align:left;padding:5px 8px;border-bottom:1px solid #eceef1;vertical-align:top}
th{color:#5b6472;font-weight:600;font-size:12px}
td.num{font-variant-numeric:tabular-nums;white-space:nowrap}
.chip{display:inline-block;border-radius:999px;padding:1px 8px;font-size:11px;font-weight:600;margin:1px 2px 1px 0}
.chip-supported{background:#e2f2e4;color:#2e7d32}
.chip-unsupported{background:#fdf0dc;color:#b26a00}
.chip-contradicted{background:#fbe4e4;color:#c62828}
.pass{color:#2e7d32;font-weight:700}
.fail{color:#c62828;font-weight:700}
.crit{margin:2px 0;font-size:13px}
.crit .reason{color:#5b6472}
code{background:#f0f2f5;border-radius:4px;padding:1px 5px;font-size:12px}
footer{color:#5b6472;font-size:12px;margin-top:24px;border-top:1px solid #e3e6ea;padding-top:12px}
footer ul{margin:6px 0;padding-left:18px}
a{color:#1a5fb4}
"""


def _esc(v) -> str:
    return _html.escape(str(v))


def _fmt(v: float) -> str:
    return f"{v:.3f}"


def _pct(score: float) -> str:
    w = max(0.0, min(100.0, score * 100.0))
    return f"{w:.1f}%"


def _scoreline(score: float, band: str) -> str:
    color = _BAND_COLORS.get(band, "#5b6472")
    return (
        '<div class="scoreline">'
        f'<span class="score" style="color:{color}">{_fmt(score)}</span>'
        f'<span class="band" style="background:{color}">{_esc(band)}</span>'
        f'<span class="bar"><span style="width:{_pct(score)};background:{color}"></span></span>'
        "</div>"
    )


def _census_table(census: dict) -> str:
    rows = "".join(
        f"<tr><td>{_esc(k)}</td><td class='num'>{v}</td></tr>" for k, v in census.items()
    )
    return (
        "<h3>Census</h3><table><tr><th>mode</th><th>count</th></tr>"
        + rows
        + "</table>"
    )


def _completion_table(tasks: list) -> str:
    rows = []
    for t in tasks:
        crits = "".join(
            '<div class="crit">'
            + (f"<span class='pass'>&#10003;</span>" if c["passed"] else "<span class='fail'>&#10007;</span>")
            + f" <code>{_esc(c['key'])}</code> {_esc(c['description'])}"
            + (f" <span class='reason'>({_esc(c['reason'])})</span>" if c["reason"] else "")
            + "</div>"
            for c in t["criteria"]
        )
        rows.append(
            f"<tr><td><code>{_esc(t['task_id'])}</code><br><span class='desc'>{_esc(t['intent'])}</span></td>"
            f"<td class='num'>{_fmt(t['score'])}</td>"
            f"<td>{'<span class=\"pass\">complete</span>' if t['complete'] else '<span class=\"fail\">partial</span>'}</td>"
            f"<td>{crits}</td></tr>"
        )
    return (
        "<table><tr><th>task</th><th>score</th><th>status</th><th>criteria</th></tr>"
        + "".join(rows)
        + "</table>"
    )


def _faithfulness_table(tasks: list) -> str:
    rows = []
    for t in tasks:
        chips = "".join(
            f"<span class='chip chip-{_esc(c['grade'])}'>{_esc(c['claim'])}</span>"
            for c in t["claims"]
        )
        rows.append(
            f"<tr><td><code>{_esc(t['task_id'])}</code><br><span class='desc'>{_esc(t['question'])}</span></td>"
            f"<td class='num'>{t['score_1_5']}/5</td>"
            f"<td class='num'>{_fmt(t['hallucination_rate'])}</td>"
            f"<td>{chips}</td></tr>"
        )
    return (
        "<table><tr><th>case</th><th>score</th><th>halluc. rate</th><th>claims</th></tr>"
        + "".join(rows)
        + "</table>"
    )


def _tool_table(tasks: list) -> str:
    rows = []
    for t in tasks:
        errs = "; ".join(t["schema_errors"]) if t["schema_errors"] else ""
        called = _esc(t["called_tool"]) if t["called_tool"] else "&mdash;"
        rows.append(
            f"<tr><td><code>{_esc(t['task_id'])}</code><br><span class='desc'>{_esc(t['intent'])}</span></td>"
            f"<td><code>{_esc(t['expected_tool'])}</code></td><td>{called}</td>"
            f"<td class='num'>{_fmt(t['reliability'])}</td>"
            f"<td class='num'>{_fmt(t['arg_precision'])} / {_fmt(t['arg_recall'])}</td>"
            f"<td>{_esc(t['break_mode'])}{(' — ' + _esc(errs)) if errs else ''}</td></tr>"
        )
    return (
        "<table><tr><th>task</th><th>expected</th><th>called</th><th>reliability</th>"
        "<th>arg P / R</th><th>break mode</th></tr>"
        + "".join(rows)
        + "</table>"
    )


def _axis_section(axis: dict) -> str:
    body = {
        "completion": _completion_table,
        "faithfulness": _faithfulness_table,
        "tool_reliability": _tool_table,
    }[axis["axis"]](axis["tasks"])
    census = _census_table(axis["census"]) if axis["census"] else ""
    return (
        f'<section class="card"><h2>{_esc(axis["axis"])}</h2>'
        f'<p class="desc">{_esc(axis["description"])} — {_esc(axis["task_count"])} tasks.</p>'
        + _scoreline(axis["score"], axis["grade_band"])
        + body
        + census
        + "</section>"
    )


def render_html(results: dict) -> str:
    """Render a results dict (as produced by benchmark.run_suite) to HTML."""
    parts = [
        "<!DOCTYPE html>",
        '<html lang="en">',
        "<head>",
        '<meta charset="utf-8">',
        f"<title>{_esc(results['suite'])} v{_esc(results['version'])} — {_esc(results['agent'])}</title>",
        f"<style>{_CSS}</style>",
        "</head>",
        "<body>",
        '<div class="wrap">',
        '<header class="card">',
        f"<h1>{_esc(results['suite'])} <span class='meta'>v{_esc(results['version'])}</span></h1>",
        f"<div class='meta'>agent: <strong>{_esc(results['agent'])}</strong> &middot; axes: "
        + ", ".join(_esc(a) for a in results["axes_requested"])
        + " &middot; rule-based judges, fully offline, deterministic</div>",
        "</header>",
        '<section class="card"><h2>Composite</h2>',
        _scoreline(results["composite"], results["composite_band"]),
        '<p class="desc">Equal-weight mean over the axes run.</p>',
        "</section>",
    ]
    for axis in results["axes"]:
        parts.append(_axis_section(axis))
    parts.append("<footer><h3>Methodology</h3>")
    parts.append(
        "<p>Rule-based judges only — no LLM calls, no network, no credentials. "
        "Completion is partial credit (passed criteria / total). Faithfulness grades "
        "each atomic claim against the grounding context (supported / contradicted / "
        "unsupported) and maps the supported fraction onto a 1-5 scale, with a "
        "contradiction cap. Tool reliability is multiplicative: "
        "selection &times; schema-validity &times; argument F1, plus a breakage-mode "
        "census. results.json carries no timestamps: runs are byte-diffable and "
        "this page re-renders byte-identically from the same results.</p>"
    )
    parts.append("<h3>Sources</h3><ul>")
    for label, url, why in _SOURCES:
        parts.append(f'<li><a href="{url}">{_esc(label)}</a> — {_esc(why)}</li>')
    parts.append("</ul></footer>")
    parts.append("</div></body></html>")
    return "\n".join(parts) + "\n"
