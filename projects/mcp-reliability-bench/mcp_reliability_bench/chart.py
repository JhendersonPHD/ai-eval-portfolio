"""Self-contained HTML pass/fail breakdown chart.

No CDN, no network, no external assets. Deterministic: same CorpusResult
-> byte-identical HTML (sorted keys, fixed template, table rows sorted by
(tool, case_id) so the chart is seed-order-invariant).
"""
from __future__ import annotations

import html
import json

from .scorer import CorpusResult, FAIL

_CSS = """
:root { color-scheme: dark; }
body { background:#14161a; color:#e6e6e6; font:14px/1.5 system-ui,sans-serif;
       margin:0; padding:2rem; }
h1 { font-size:1.4rem; margin:0 0 .25rem; }
.sub { color:#9aa4b2; margin-bottom:1.5rem; }
.cards { display:flex; gap:1rem; flex-wrap:wrap; margin-bottom:2rem; }
.card { background:#1d2127; border:1px solid #2c313a; border-radius:10px;
        padding:.9rem 1.2rem; min-width:120px; }
.card .k { color:#9aa4b2; font-size:.75rem; text-transform:uppercase;
           letter-spacing:.05em; }
.card .v { font-size:1.6rem; font-weight:700; }
h2 { font-size:1.05rem; margin:1.6rem 0 .6rem; }
.row { display:grid; grid-template-columns:220px 1fr 60px; gap:.6rem;
       align-items:center; margin:.3rem 0; }
.label { text-align:right; color:#c7ced8; overflow:hidden;
         text-overflow:ellipsis; }
.track { background:#22262d; border-radius:6px; height:20px;
         display:flex; overflow:hidden; }
.bar { height:100%; }
.bar.fail { background:#e5534b; }
.bar.pass { background:#3fb950; }
.count { font-variant-numeric:tabular-nums; color:#9aa4b2; }
table { border-collapse:collapse; width:100%; margin-top:.5rem; }
th,td { text-align:left; padding:.3rem .6rem; border-bottom:1px solid #2c313a;
        font-size:.85rem; }
th { color:#9aa4b2; cursor:pointer; user-select:none; }
td.verdict { font-weight:700; }
td.verdict.PASS { color:#3fb950; }
td.verdict.FAIL { color:#e5534b; }
.chip { background:#22262d; border-radius:5px; padding:.05rem .4rem;
        font-size:.75rem; color:#c7ced8; }
button { background:#1d2127; color:#e6e6e6; border:1px solid #2c313a;
         border-radius:8px; padding:.35rem .8rem; cursor:pointer; }
footer { color:#6b7480; margin-top:2rem; font-size:.75rem; }
"""

_JS = """
function sortBy(key) {
  const tb = document.querySelector('#cases tbody');
  const rows = Array.from(tb.rows);
  const dir = tb.dataset.dir = (tb.dataset.dir === 'asc') ? 'desc' : 'asc';
  const sign = dir === 'asc' ? 1 : -1;
  const col = {tool:0, case_id:1, category:2, verdict:3}[key];
  rows.sort((a, b) => sign * a.cells[col].textContent
                                .localeCompare(b.cells[col].textContent));
  rows.forEach(r => tb.appendChild(r));
}
"""


def _bar_row(label: str, fails: int, max_fails: int, count_text: str) -> str:
    pct = (100.0 * fails / max_fails) if max_fails else 0.0
    return (
        f'<div class="row"><div class="label">{html.escape(label)}</div>'
        f'<div class="track"><div class="bar fail" style="width:{pct:.1f}%"></div></div>'
        f'<div class="count">{count_text}</div></div>'
    )


def _tool_row(tool: str, n: int, n_pass: int, n_fail: int) -> str:
    p_pct = 100.0 * n_pass / n if n else 0.0
    f_pct = 100.0 * n_fail / n if n else 0.0
    return (
        f'<div class="row"><div class="label">{html.escape(tool)}</div>'
        f'<div class="track">'
        f'<div class="bar pass" style="width:{p_pct:.1f}%"></div>'
        f'<div class="bar fail" style="width:{f_pct:.1f}%"></div></div>'
        f'<div class="count">{n_pass}/{n}</div></div>'
    )


def render_html(result: CorpusResult) -> str:
    rows = sorted(result.results, key=lambda r: (r.tool, r.case_id))
    max_fails = max((c["fail"] for c in result.by_category.values()), default=0)
    cat_rows = "\n".join(
        _bar_row(cat, c["fail"], max_fails, f'{c["fail"]} fail')
        for cat, c in sorted(result.by_category.items(),
                             key=lambda kv: (-kv[1]["fail"], kv[0]))
        if c["fail"] > 0
    )
    tool_rows = "\n".join(
        _tool_row(t, c["n"], c["pass"], c["fail"])
        for t, c in sorted(result.by_tool.items())
    )
    table_rows = "\n".join(
        "<tr>"
        f'<td>{html.escape(r.tool)}</td>'
        f'<td>{html.escape(r.case_id)}</td>'
        f'<td><span class="chip">{html.escape(r.category)}</span></td>'
        f'<td class="verdict {r.verdict}">{r.verdict}</td>'
        f'<td>{html.escape(r.message)}</td>'
        "</tr>"
        for r in rows
    )
    payload = json.dumps(result.to_dict(), sort_keys=True)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>mcp-reliability-bench — contract fuzz chart</title>
<style>{_CSS}</style>
</head>
<body>
<h1>MCP tool-call reliability — contract fuzz chart</h1>
<div class="sub">seed {result.seed} &middot; {result.n_cases} synthetic calls
&middot; offline, deterministic, no CDN</div>

<div class="cards">
<div class="card"><div class="k">cases</div><div class="v">{result.n_cases}</div></div>
<div class="card"><div class="k">pass</div><div class="v">{result.n_pass}</div></div>
<div class="card"><div class="k">fail</div><div class="v">{result.n_fail}</div></div>
<div class="card"><div class="k">pass rate</div>
<div class="v">{result.pass_rate * 100:.2f}%</div></div>
</div>

<h2>Failure breakdown by contract category</h2>
{cat_rows}

<h2>Per-tool reliability (green = pass, red = fail)</h2>
{tool_rows}

<h2>All cases <button onclick="sortBy('verdict')">sort by verdict</button>
<button onclick="sortBy('category')">sort by category</button></h2>
<table id="cases">
<thead><tr><th>tool</th><th>case id</th><th>category</th><th>verdict</th>
<th>scorer message</th></tr></thead>
<tbody data-dir="asc">
{table_rows}
</tbody>
</table>

<footer>mcp-reliability-bench v0.1.0 &middot; stdlib only &middot;
pass rate = pass / cases = {result.n_pass}/{result.n_cases} =
{result.pass_rate:.4f}</footer>
<script id="data" type="application/json">{payload}</script>
<script>{_JS}</script>
</body>
</html>
"""
