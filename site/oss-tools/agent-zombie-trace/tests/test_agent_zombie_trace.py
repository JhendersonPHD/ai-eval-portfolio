"""Unit tests: loader laws, detection laws, render laws, CLI exit codes.

Batteries: DB1 constants + fixture twins, DB2 strict loader, DB3 loop
detection, DB4 zero-CDN render + JSON twin, DB5 CLI exit-code law.
"""

from __future__ import annotations

import io
import json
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
    VERDICT_RETRY,
    VERDICT_ZOMBIE,
    Span,
    TraceError,
    analyze,
    detect_runs,
    fixture_path,
    load_fixture,
    load_fixture_text,
    parse_jsonl,
    render_html,
    render_json,
    span_families,
)
from agent_zombie_trace.cli import run  # noqa: E402


def _span(trace="t", sid="s", name="tool.x", parent=None, start=0, end=None,
          status="OK", tin=0, tout=0):
    return Span(
        trace_id=trace, span_id=sid, name=name, parent_span_id=parent,
        start_ms=start, end_ms=end, status=status,
        input_tokens=tin, output_tokens=tout,
    )


def _line(**kwargs):
    obj = {"trace_id": "t", "span_id": "s", "name": "tool.x"}
    obj.update(kwargs)
    return json.dumps(obj)


# ---------------------------------------------------------------- DB1 constants

def test_db1_version_and_schema():
    from agent_zombie_trace import __version__
    assert __version__ == "0.1.0"
    assert SCHEMA == "agent-zombie-trace/1.0"
    assert EXIT_CODES == {VERDICT_CLEAN: 0, VERDICT_RETRY: 1, VERDICT_ZOMBIE: 2}
    assert EXIT_USAGE == 64
    assert RETRY_MIN_SPANS == 3


def test_db1_fixture_path_exists():
    assert fixture_path().is_file()
    assert fixture_path().suffix == ".jsonl"


def test_db1_fixture_parses_14_spans_3_traces():
    spans = load_fixture()
    assert len(spans) == 14
    order = []
    for s in spans:
        if s.trace_id not in order:
            order.append(s.trace_id)
    assert order == ["t-clean", "t-zombie", "t-retry"]


def test_db1_fixture_blank_line_skipped():
    text = load_fixture_text()
    assert "\n\n" in text  # the intentional blank line
    assert len(parse_jsonl(text)) == 14


def test_db1_parse_is_deterministic():
    assert load_fixture() == load_fixture()


# ---------------------------------------------------------------- DB2 loader

def test_db2_invalid_json_reports_line():
    text = _line(span_id="a") + "\n" + _line(span_id="b") + "\n{oops\n"
    with pytest.raises(TraceError, match="line 3"):
        parse_jsonl(text)


def test_db2_non_object_line_rejected():
    with pytest.raises(TraceError, match="expected a JSON object"):
        parse_jsonl("[1, 2]")


@pytest.mark.parametrize("key", ["trace_id", "span_id", "name"])
def test_db2_missing_required_key_rejected(key):
    obj = {"trace_id": "t", "span_id": "s", "name": "n"}
    obj.pop(key)
    with pytest.raises(TraceError, match=key):
        parse_jsonl(json.dumps(obj))


def test_db2_empty_string_required_rejected():
    with pytest.raises(TraceError, match="trace_id"):
        parse_jsonl(_line(trace_id="   "))


def test_db2_bool_int_rejected():
    with pytest.raises(TraceError, match="start_ms"):
        parse_jsonl(_line(start_ms=True))


def test_db2_negative_start_rejected():
    with pytest.raises(TraceError, match="start_ms"):
        parse_jsonl(_line(start_ms=-5))


def test_db2_end_before_start_rejected():
    with pytest.raises(TraceError, match="end_ms"):
        parse_jsonl(_line(start_ms=10, end_ms=9))


def test_db2_bad_status_rejected():
    with pytest.raises(TraceError, match="status"):
        parse_jsonl(_line(status="ok"))  # lowercase is not OK


def test_db2_status_defaults_ok():
    span = parse_jsonl(_line())[0]
    assert span.status == "OK"


def test_db2_duplicate_span_id_rejected_with_second_line():
    text = _line(span_id="dup") + "\n" + _line(span_id="dup")
    with pytest.raises(TraceError, match="line 2"):
        parse_jsonl(text)


def test_db2_token_string_not_coerced():
    text = json.dumps({
        "trace_id": "t", "span_id": "s", "name": "n",
        "attributes": {"gen_ai.usage.input_tokens": "5"},
    })
    with pytest.raises(TraceError, match="input_tokens"):
        parse_jsonl(text)


def test_db2_attributes_non_dict_rejected():
    text = json.dumps({
        "trace_id": "t", "span_id": "s", "name": "n", "attributes": [1],
    })
    with pytest.raises(TraceError, match="attributes"):
        parse_jsonl(text)


def test_db2_empty_document_rejected():
    with pytest.raises(TraceError, match="no spans"):
        parse_jsonl("\n\n  \n")


def test_db2_service_and_parent_defaults():
    span = parse_jsonl(_line())[0]
    assert span.service == ""
    assert span.parent_span_id is None
    assert span.start_ms == 0
    assert span.end_ms is None
    assert span.input_tokens == 0 and span.output_tokens == 0


def test_db2_service_and_parent_parsed():
    span = parse_jsonl(_line(service="svc", parent_span_id="p"))[0]
    assert span.service == "svc"
    assert span.parent_span_id == "p"


# ---------------------------------------------------------------- DB3 detection

@pytest.fixture()
def report():
    spans = load_fixture()
    return analyze(spans), spans


def test_db3_fixture_zombie_run(report):
    rep, _ = report
    runs = [r for t in rep.traces for r in t.runs if r.family == "zombie"]
    assert len(runs) == 1
    run = runs[0]
    assert run.name == "tool.fetch_page"
    assert run.length == 4
    assert run.wasted_tokens == 3200
    assert run.all_ok is True
    assert run.span_ids == ("z-fetch-1", "z-fetch-2", "z-fetch-3", "z-fetch-4")


def test_db3_fixture_retry_run(report):
    rep, _ = report
    runs = [r for t in rep.traces for r in t.runs if r.family == "retry"]
    assert len(runs) == 1
    run = runs[0]
    assert run.name == "tool.http_call"
    assert run.length == 3
    assert run.wasted_tokens == 200  # only the two zero-output ERROR spans
    assert run.all_ok is False


def test_db3_trace_verdicts(report):
    rep, _ = report
    verdicts = {t.trace_id: t.verdict for t in rep.traces}
    assert verdicts == {"t-clean": VERDICT_CLEAN, "t-zombie": VERDICT_ZOMBIE,
                        "t-retry": VERDICT_RETRY}


def test_db3_overall_totals_and_verdict(report):
    rep, _ = report
    assert rep.verdict == VERDICT_ZOMBIE
    assert rep.exit_code == 2
    assert rep.span_count == 14
    assert rep.tokens_in == 4290
    assert rep.tokens_out == 1010
    assert rep.wasted_tokens == 3400
    assert rep.zombie_runs == 1
    assert rep.retry_runs == 1


def test_db3_two_span_run_never_fires():
    spans = [_span(sid=f"s{i}", name="tool.x", parent="p", start=i * 10, tout=5)
             for i in range(2)]
    assert detect_runs("t", spans) == []


def test_db3_three_span_floor_fires_zombie():
    spans = [_span(sid=f"s{i}", name="tool.x", parent="p", start=i * 10)
             for i in range(RETRY_MIN_SPANS)]
    runs = detect_runs("t", spans)
    assert len(runs) == 1
    assert runs[0].family == "zombie"
    assert runs[0].length == 3


def test_db3_one_outputting_span_breaks_zombie():
    spans = [
        _span(sid="a", name="tool.x", parent="p", start=0, tin=100),
        _span(sid="b", name="tool.x", parent="p", start=10, tin=100),
        _span(sid="c", name="tool.x", parent="p", start=20, tin=100, tout=50),
    ]
    runs = detect_runs("t", spans)
    assert len(runs) == 1
    assert runs[0].family == "retry"
    assert runs[0].wasted_tokens == 200  # a+b; c produced output -> kept as value


def test_db3_error_span_breaks_zombie_but_still_wastes():
    spans = [
        _span(sid="a", name="tool.x", parent="p", start=0, tin=100, status="ERROR"),
        _span(sid="b", name="tool.x", parent="p", start=10, tin=100, status="ERROR"),
        _span(sid="c", name="tool.x", parent="p", start=20, tin=100, status="ERROR"),
    ]
    runs = detect_runs("t", spans)
    assert runs[0].family == "retry"
    assert runs[0].all_ok is False
    assert runs[0].wasted_tokens == 300  # all zero-output -> all wasted


def test_db3_wasted_rule_excludes_outputting_spans():
    spans = [
        _span(sid="a", name="tool.x", parent="p", start=0, tin=100),
        _span(sid="b", name="tool.x", parent="p", start=10, tout=50),
        _span(sid="c", name="tool.x", parent="p", start=20, tin=200),
    ]
    runs = detect_runs("t", spans)
    assert runs[0].family == "retry"
    assert runs[0].wasted_tokens == 300  # a(100)+c(200); b(50 out) excluded


def test_db3_parent_groups_are_isolated():
    spans = []
    for parent in ("p1", "p2"):
        for i in range(3):
            spans.append(_span(sid=f"{parent}-{i}", name="tool.x", parent=parent,
                               start=i * 10, tin=10))
    runs = detect_runs("t", spans)
    assert len(runs) == 2
    assert all(r.length == 3 and r.family == "zombie" for r in runs)


def test_db3_interleaved_names_split_runs():
    spans = [
        _span(sid="a", name="tool.x", parent="p", start=0),
        _span(sid="b", name="tool.y", parent="p", start=10),
        _span(sid="c", name="tool.x", parent="p", start=20),
        _span(sid="d", name="tool.x", parent="p", start=30),
    ]
    assert detect_runs("t", spans) == []  # runs of 1 and 2, floor is 3


def test_db3_root_sibling_group_counts():
    spans = [_span(sid=f"r{i}", name="agent.run", parent=None, start=i * 10)
             for i in range(3)]
    runs = detect_runs("t", spans)
    assert len(runs) == 1
    assert runs[0].parent_span_id is None
    assert runs[0].family == "zombie"


def _canon(rep):
    """Order-insensitive canonical view (traces keep first-appearance order)."""
    return (
        rep.verdict, rep.exit_code, rep.span_count, rep.tokens_in,
        rep.tokens_out, rep.wasted_tokens, rep.zombie_runs, rep.retry_runs,
        {t.trace_id: (t.verdict, t.tokens_in, t.tokens_out, t.wasted_tokens,
                      tuple(sorted((r.name, r.family, r.length, r.wasted_tokens)
                                   for r in t.runs)))
         for t in rep.traces},
    )


def test_db3_shuffle_invariance():
    spans = load_fixture()
    rep_a = analyze(spans)
    rep_b = analyze(list(reversed(spans)))
    assert _canon(rep_a) == _canon(rep_b)


def test_db3_input_not_mutated():
    spans = load_fixture()
    snapshot = list(spans)
    analyze(spans)
    assert spans == snapshot


def test_db3_span_families_map(report):
    rep, _ = report
    families = span_families(rep)
    assert families["z-fetch-1"] == "zombie"
    assert families["r-http-1"] == "retry"
    assert families["r-http-3"] == "retry"  # inside the retry run
    assert "c-root" not in families  # never in a run


# ---------------------------------------------------------------- DB4 render

def test_db4_html_is_zero_cdn(report):
    rep, spans = report
    html_text = render_html(rep, spans)
    assert "<style>" in html_text
    assert "<script>" in html_text
    for needle in ("<link", "src=\"http", "@import", "url(http", "<img"):
        assert needle not in html_text, needle


def test_db4_html_content(report):
    rep, spans = report
    html_text = render_html(rep, spans)
    assert "ZOMBIE" in html_text
    assert "SILENT ZOMBIE LOOP" in html_text
    assert "RETRY LOOP" in html_text
    assert "tool.fetch_page" in html_text
    assert "wasted 3,200 tokens" in html_text
    assert 'data-family="zombie"' in html_text
    assert 'class="bar zombie"' in html_text
    assert "left:" in html_text and "width:" in html_text


def test_db4_html_escapes_span_names():
    spans = [_span(sid="a", name="a<b&c>", parent="p", start=0),
             _span(sid="b", name="a<b&c>", parent="p", start=10),
             _span(sid="c", name="a<b&c>", parent="p", start=20)]
    html_text = render_html(analyze(spans), spans)
    assert "a&lt;b&amp;c&gt;" in html_text


def test_db4_html_deterministic(report):
    rep, spans = report
    assert render_html(rep, spans) == render_html(rep, spans)


def test_db4_json_twin(report):
    rep, spans = report
    doc = json.loads(render_json(rep, spans))
    assert doc["schema"] == SCHEMA
    assert doc["verdict"] == VERDICT_ZOMBIE
    assert doc["exit_code"] == 2
    assert doc["totals"]["spans"] == 14
    assert doc["totals"]["wasted_tokens"] == 3400
    assert [t["trace_id"] for t in doc["traces"]] == ["t-clean", "t-zombie", "t-retry"]
    zombie = doc["traces"][1]
    assert zombie["verdict"] == VERDICT_ZOMBIE
    assert zombie["runs"][0]["family"] == "zombie"
    assert zombie["runs"][0]["wasted_tokens"] == 3200
    families = {s["span_id"]: s["family"] for s in zombie["spans"]}
    assert families["z-fetch-2"] == "zombie"
    assert families["z-finish"] == "ok"
    assert render_json(rep, spans) == render_json(rep, spans)


# ---------------------------------------------------------------- DB5 CLI

def test_db5_cli_fixture_zombie_rc2(tmp_path):
    out = tmp_path / "report.html"
    rc = run(["--fixture", "--out", str(out)])
    assert rc == 2
    text = out.read_text(encoding="utf-8")
    assert "ZOMBIE" in text


def test_db5_cli_json_out(tmp_path):
    twin = tmp_path / "summary.json"
    rc = run(["--fixture", "--json-out", str(twin)])
    assert rc == 2
    doc = json.loads(twin.read_text(encoding="utf-8"))
    assert doc["exit_code"] == 2


def test_db5_cli_clean_rc0(tmp_path):
    src = tmp_path / "clean.jsonl"
    src.write_text(
        _line(span_id="r", name="agent.run", parent=None) + "\n"
        + _line(span_id="a", name="tool.a", parent="r", tout=5) + "\n"
        + _line(span_id="b", name="tool.b", parent="r", tout=5) + "\n",
        encoding="utf-8",
    )
    assert run([str(src)]) == 0


def test_db5_cli_retry_rc1(tmp_path):
    src = tmp_path / "retry.jsonl"
    lines = []
    for i, status in enumerate(("ERROR", "ERROR", "OK")):
        obj = {"trace_id": "t", "span_id": f"s{i}", "name": "tool.http",
               "parent_span_id": "r", "status": status,
               "attributes": {"gen_ai.usage.output_tokens": 10 if status == "OK" else 0}}
        lines.append(json.dumps(obj))
    src.write_text("\n".join(lines) + "\n", encoding="utf-8")
    assert run([str(src)]) == 1


def test_db5_cli_stdin_rc2(monkeypatch):
    monkeypatch.setattr(sys, "stdin", io.StringIO(load_fixture_text()))
    assert run(["-"]) == 2


def test_db5_cli_missing_file_rc64():
    assert run(["/nonexistent/otel.jsonl"]) == EXIT_USAGE


def test_db5_cli_malformed_rc64(tmp_path):
    src = tmp_path / "bad.jsonl"
    src.write_text("{not json}\n", encoding="utf-8")
    assert run([str(src)]) == EXIT_USAGE


def test_db5_cli_no_source_rc64():
    assert run([]) == EXIT_USAGE


def test_db5_cli_fixture_and_source_conflict_rc64(tmp_path):
    src = tmp_path / "x.jsonl"
    src.write_text(_line(span_id="a") + "\n", encoding="utf-8")
    assert run(["--fixture", str(src)]) == EXIT_USAGE


def test_db5_cli_version_exits_zero():
    with pytest.raises(SystemExit) as excinfo:
        run(["--version"])
    assert excinfo.value.code == 0
