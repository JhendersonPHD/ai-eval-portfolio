"""Edge-case battery (sub4-w552 wave 240): the four dispatch-mandated edge
families + CLI self-demo verification.

EC1 empty traces (parse + analyze + render on zero spans)
EC2 clock skew (end<start loader law, model clamp, out-of-order/skewed input
    determinism, negative-left waterfall law)
EC3 deeply nested tool loops (4-level nesting, run-floor boundary, 50-span
    loop, sibling isolation across depths)
EC4 XSS escaping in HTML labels (script/quote/ampersand/name/title, JSON
    twin preserves raw names)
EC5 CLI self-demo (fixture rc law, stdin mode, usage errors)

Complements tests/test_agent_zombie_trace.py (w548 DB1-DB5) and
tests/test_tutorial_pins.py (w549 DB6). Unique basename per fleet law.
"""

from __future__ import annotations

import io
import json
import re
import sys
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from agent_zombie_trace import (  # noqa: E402
    EXIT_CODES,
    EXIT_USAGE,
    RETRY_MIN_SPANS,
    SCHEMA,
    VERDICT_CLEAN,
    VERDICT_ZOMBIE,
    FAMILY_RETRY,
    FAMILY_ZOMBIE,
    Span,
    TraceError,
    analyze,
    detect_runs,
    load_fixture,
    load_fixture_text,
    parse_jsonl,
    render_html,
    render_json,
)
from agent_zombie_trace.cli import run  # noqa: E402


def _span(trace="t", sid="s", name="tool.x", parent=None, start=0, end=None,
          status="OK", service="", tin=0, tout=0):
    return Span(
        trace_id=trace, span_id=sid, name=name, parent_span_id=parent,
        start_ms=start, end_ms=end, status=status, service=service,
        input_tokens=tin, output_tokens=tout,
    )


def _line(**kw):
    return json.dumps(kw)


# ---------------------------------------------------------------- EC1 empty

def test_ec1_empty_document_is_trace_error():
    with pytest.raises(TraceError):
        parse_jsonl("")
    with pytest.raises(TraceError):
        parse_jsonl("\n\n   \n")


def test_ec1_analyze_empty_is_clean_zero_report():
    report = analyze([])
    assert report.verdict == VERDICT_CLEAN
    assert report.exit_code == EXIT_CODES[VERDICT_CLEAN] == 0
    assert report.traces == ()
    assert report.span_count == 0
    assert report.tokens_in == report.tokens_out == report.wasted_tokens == 0
    assert report.zombie_runs == report.retry_runs == 0


def test_ec1_render_empty_report_renders_no_trace_sections():
    report = analyze([])
    html_doc = render_html(report, [])
    assert html_doc.startswith("<!doctype html>")
    assert "CLEAN" in html_doc
    assert '<section class="trace"' not in html_doc
    twin = json.loads(render_json(report, []))
    assert twin["schema"] == SCHEMA
    assert twin["traces"] == []
    assert twin["totals"]["spans"] == 0
    assert twin["exit_code"] == 0


# ---------------------------------------------------------------- EC2 skew

def test_ec2_end_before_start_rejected_end_equal_allowed():
    with pytest.raises(TraceError):
        parse_jsonl(_line(trace_id="t", span_id="s", name="n",
                          start_ms=100, end_ms=50))
    span = parse_jsonl(_line(trace_id="t", span_id="s", name="n",
                             start_ms=100, end_ms=100))[0]
    assert span.duration_ms == 0


def test_ec2_model_clamps_negative_duration():
    span = _span(sid="s", start=100, end=50)  # direct construction, loader skipped
    assert span.duration_ms == 0  # max(0, end - start)


def test_ec2_out_of_order_skewed_input_still_detects_deterministic():
    # file order [20, 10, 0]; runs must sort by (start_ms, span_id)
    late = _span(sid="late", start=20, end=30, tin=100, tout=5)
    mid = _span(sid="mid", start=10, end=20, tin=100, tout=5)
    early = _span(sid="early", start=0, end=10, tin=100, tout=5)
    spans = [late, mid, early]
    runs = detect_runs("t", spans)
    assert len(runs) == 1
    assert runs[0].span_ids == ("early", "mid", "late")  # start order, not file order
    assert runs[0].family == FAMILY_RETRY  # output tokens present
    twin_a = render_json(analyze(spans), spans)
    twin_b = render_json(analyze([early, late, mid]), [early, late, mid])
    assert twin_a == twin_b  # deterministic under shuffle


def test_ec2_child_starting_before_parent_never_yields_negative_left():
    parent = _span(sid="p", parent=None, start=1000, end=4000)
    kids = [_span(sid=f"k{i}", parent="p", start=500 + i, end=900 + i)
            for i in range(2)]
    html_doc = render_html(analyze([parent, *kids]), [parent, *kids])
    assert not re.search(r"left:-", html_doc)  # window floor is the global min start


# ------------------------------------------------------------ EC3 nesting

def test_ec3_four_level_nesting_run_fires_only_at_deepest_level():
    root = _span(sid="r", parent=None, start=0, end=900)
    mid = _span(sid="m", parent="r", start=100, end=800)
    leaf = _span(sid="l", parent="m", start=200, end=700)
    tools = [_span(sid=f"tool{i}", parent="l", start=200 + i * 100,
                   end=290 + i * 100) for i in range(RETRY_MIN_SPANS)]
    spans = [root, mid, leaf, *tools]
    runs = detect_runs("t", spans)
    assert len(runs) == 1
    assert runs[0].name == "tool.x"
    assert runs[0].parent_span_id == "l"
    assert runs[0].family == FAMILY_ZOMBIE
    assert runs[0].length == RETRY_MIN_SPANS


def test_ec3_run_floor_boundary_two_silent_no_run_three_fires():
    two = [_span(sid=f"a{i}", parent="p", start=i * 10) for i in range(2)]
    assert detect_runs("t", two) == []
    three = two + [_span(sid="a2", parent="p", start=20)]
    runs = detect_runs("t", three)
    assert len(runs) == 1 and runs[0].length == 3


def test_ec3_fifty_span_loop_is_one_run_with_full_waste():
    spans = [_span(sid=f"s{i}", parent="p", start=i * 5, end=i * 5 + 4,
                   tin=10 + i, tout=0) for i in range(50)]
    runs = detect_runs("t", spans)
    assert len(runs) == 1
    assert runs[0].length == 50
    assert runs[0].family == FAMILY_ZOMBIE
    assert runs[0].wasted_tokens == sum(10 + i for i in range(50))


def test_ec3_same_name_different_parents_stay_isolated_at_depth():
    spans = []
    for parent in ("p1", "p2"):
        for i in range(3):
            spans.append(_span(sid=f"{parent}-{i}", parent=parent,
                               start=i * 10, end=i * 10 + 5, tout=i + 1))
    report = analyze(spans)
    trace = report.traces[0]
    assert len(trace.runs) == 2
    assert {r.parent_span_id for r in trace.runs} == {"p1", "p2"}
    assert all(r.family == FAMILY_RETRY for r in trace.runs)


# ------------------------------------------------------------------ EC4 XSS

_XSS_NAME = '<script>alert("xss")</script>'


def _xss_spans():
    return [
        _span(trace="<b>t</b>", sid="s1", name=_XSS_NAME, parent=None,
              start=0, end=10, service='a&b"c', tin=100),
        _span(trace="<b>t</b>", sid="s2", name=_XSS_NAME, parent=None,
              start=10, end=20, service='a&b"c', tin=100),
        _span(trace="<b>t</b>", sid="s3", name=_XSS_NAME, parent=None,
              start=20, end=30, service='a&b"c', tin=100),
    ]


def test_ec4_html_escapes_script_quotes_and_ampersands():
    spans = _xss_spans()
    html_doc = render_html(analyze(spans), spans)
    assert "&lt;script&gt;alert(&quot;xss&quot;)&lt;/script&gt;" in html_doc
    assert "<script>alert" not in html_doc
    assert 'alert("xss")' not in html_doc  # raw quotes never reach the markup
    assert html_doc.count("<script") == 1  # only the inline JS block
    assert 'a&amp;b\\&quot;c' in html_doc  # service escaped inside the detail <pre> (JSON \\" -> html &quot;)


def test_ec4_title_is_escaped():
    spans = _xss_spans()
    html_doc = render_html(analyze(spans), spans, title="<em>T</em>")
    assert "&lt;em&gt;T&lt;/em&gt;" in html_doc
    assert "<em>T</em>" not in html_doc


def test_ec4_json_twin_preserves_raw_names():
    spans = _xss_spans()
    twin = json.loads(render_json(analyze(spans), spans))
    names = {s["name"] for s in twin["traces"][0]["spans"]}
    assert names == {_XSS_NAME}


# ------------------------------------------------------------------ EC5 CLI

def test_ec5_cli_fixture_self_demo_rc_and_outputs(tmp_path):
    out = tmp_path / "report.html"
    twin = tmp_path / "report.json"
    rc = run(["--fixture", "--out", str(out), "--json-out", str(twin)])
    fixture_verdict = analyze(load_fixture()).verdict
    assert rc == EXIT_CODES[fixture_verdict]  # live: fixture is zombie -> 2
    html_text = out.read_text(encoding="utf-8")
    assert html_text.startswith("<!doctype html>")
    assert html_text.count('<section class="trace"') == 3
    doc = json.loads(twin.read_text(encoding="utf-8"))
    assert doc["schema"] == SCHEMA
    assert doc["totals"]["spans"] == 14
    assert len(doc["traces"]) == 3
    assert doc["exit_code"] == rc


def test_ec5_cli_stdin_mode_matches_file_mode(monkeypatch):
    monkeypatch.setattr(sys, "stdin", io.StringIO(load_fixture_text()))
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        twin_path = Path(tmp) / "twin.json"
        rc = run(["-", "--json-out", str(twin_path)])
        doc = json.loads(twin_path.read_text(encoding="utf-8"))
    assert rc == 2
    assert doc["totals"]["spans"] == 14
    assert len(doc["traces"]) == 3


def test_ec5_cli_usage_errors_exit_64():
    assert run([]) == EXIT_USAGE
    assert run(["--fixture", "extra.jsonl"]) == EXIT_USAGE
