"""Wave 191 pins — zombie-trace step-stall highlights, tooltips, filter."""
import html as htmlmod
import json
import re
from pathlib import Path

HTML = (Path(__file__).parent / "site" / "agent-zombie-trace-waterfall-demo.html").read_text(encoding="utf-8")
JS = HTML.split("<script>", 1)[1].split("</script>", 1)[0]

def _spans():
    return [json.loads(htmlmod.unescape(m)) for m in re.findall(r"<pre>(\{.*?\})</pre>", HTML, re.S)]

def _stall_runs(spans):
    runs, cur = [], []
    def flush():
        if len(cur) >= 2: runs.append(list(cur))
        cur.clear()
    for d in spans:
        if d["parent_span_id"] is None: continue  # root spans do not break a sibling run
        ok = d["status"] == "OK" and d["output_tokens"] == 0
        if ok and cur and cur[-1]["name"] == d["name"] and cur[-1]["parent_span_id"] == d["parent_span_id"]:
            cur.append(d)
        else:
            flush()
            if ok: cur.append(d)
    flush()
    return runs

def test_fixture_has_exactly_one_stall_run_of_four():
    runs = _stall_runs(_spans())
    assert len(runs) == 1 and len(runs[0]) == 4
    assert {d["name"] for d in runs[0]} == {"tool.fetch_page"}
    assert {d["parent_span_id"] for d in runs[0]} == {"z-root"}
    assert all(d["input_tokens"] == 800 for d in runs[0])

def test_stall_js_marks_rows_bars_badges_tooltips():
    for needle in ['data-stall', 'is-stall', 'stall-badge', 'data-tooltip', 'Step-stall ', 'STALL ', 'output_tokens === 0']:
        assert needle in JS, needle
    assert 'data-filter="stall"' in HTML and 'chip-stall' in HTML
    assert 'state.filter === "stall"' in JS

def test_stall_css_highlight_and_hover_focus_tooltip():
    for needle in [".row.is-stall", ".bar.is-stall", ".row[data-stall] .label::after",
                   ":hover .label::after", ":focus-visible .label::after", ".stall-badge", ".swatch.stall"]:
        assert needle in HTML, needle
    assert "Step-stall" in HTML  # legend entry
