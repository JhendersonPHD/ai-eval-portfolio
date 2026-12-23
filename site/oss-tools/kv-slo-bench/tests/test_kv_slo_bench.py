"""Pins for kv-slo-bench metric laws, zoo precedence, determinism, HTML, CLI."""

import json
import random
import sys
from pathlib import Path

import fixtures as F

from kv_slo_bench.cli import main
from kv_slo_bench.metrics import (
    enrich,
    kv_pressure_pct,
    percentile,
    prefix_buckets,
    prefix_degraded,
    prefix_hit_rate,
    summarize,
    tpot_ms,
)
from kv_slo_bench.model import SCHEMA, SloConfig, TraceRow, parse_trace_text, validate_row
from kv_slo_bench.report import build_report, render_html, report_json, scrub_lan
from kv_slo_bench.trace import build_payload, load_fixture, parse_sse_line


def row_by_id(parsed, request_id):
    for row in parsed.rows:
        if row.request_id == request_id:
            return row
    raise AssertionError("missing row %s" % request_id)


def make_row(**overrides):
    base = dict(
        request_id="t01",
        host="h",
        model="m",
        prompt_tokens=100,
        output_tokens=10,
        cached_tokens=0,
        ttft_ms=100.0,
        latency_ms=200.0,
        kv_cache_used=1.0,
        kv_cache_total=8.0,
    )
    base.update(overrides)
    return TraceRow(**base)


# --- schema & fixture census ------------------------------------------------


def test_schema_constant():
    assert SCHEMA == "kv_slo_bench.v1"


def test_fixture_census():
    parsed = F.demo_parsed()
    assert len(parsed.rows) == 14
    assert [reason for _, reason in parsed.zoo] == [
        "bad_json",
        "bad_fields",
        "bad_numbers",
        "bad_cached",
    ]
    assert parsed.blank_lines == 1


# --- metric laws -------------------------------------------------------------


def test_percentile_nearest_rank_law():
    vals = list(range(1, 11))
    assert percentile(vals, 50) == 5  # idx = ceil(0.5*10)-1 = 4
    assert percentile(vals, 95) == 10  # idx = ceil(9.5)-1 = 9
    assert percentile(vals, 99) == 10
    assert percentile([42.0], 99) == 42.0  # n=1 boundary
    assert percentile([], 50) is None


def test_summarize_rounding():
    stats = summarize([1.0, 2.0, 3.0])
    assert stats == {"n": 3, "mean": 2.0, "p50": 2.0, "p95": 3.0, "p99": 3.0, "max": 3.0}
    empty = summarize([])
    assert empty["n"] == 0 and empty["mean"] is None


def test_tpot_formula_and_guard():
    parsed = F.demo_parsed()
    assert tpot_ms(row_by_id(parsed, "r01")) == 21.4
    assert tpot_ms(row_by_id(parsed, "r11")) == 52.37
    assert tpot_ms(row_by_id(parsed, "r12")) == 61.3
    single = row_by_id(parsed, "r14")
    assert single.output_tokens == 1
    assert tpot_ms(single) is None  # output_tokens < 2 guard


def test_prefix_hit_rate_and_guard():
    parsed = F.demo_parsed()
    assert prefix_hit_rate(row_by_id(parsed, "r10")) == 0.172
    assert prefix_hit_rate(row_by_id(parsed, "r11")) == 0.0
    assert prefix_hit_rate(make_row(prompt_tokens=0, cached_tokens=5)) == 0.0


def test_kv_pressure_pct():
    parsed = F.demo_parsed()
    assert kv_pressure_pct(row_by_id(parsed, "r09")) == 85.9
    assert kv_pressure_pct(row_by_id(parsed, "r14")) == 100.0


def test_violation_boundaries_strict_vs_inclusive():
    cfg = SloConfig()
    at_slo = enrich(make_row(ttft_ms=500.0), cfg)
    assert at_slo["ttft_violation"] is False  # strict >
    over_slo = enrich(make_row(ttft_ms=500.1), cfg)
    assert over_slo["ttft_violation"] is True
    # tpot strict >: (200-100)/(10-1) = 11.11 -> below; craft exact 50.01
    tpot_row = make_row(output_tokens=101, latency_ms=100.0 + 50.0 * 100)  # (5000)/100 = 50.0
    assert enrich(tpot_row, cfg)["tpot_violation"] is False
    tpot_over = make_row(output_tokens=101, latency_ms=100.0 + 50.01 * 100)
    assert enrich(tpot_over, cfg)["tpot_violation"] is True
    # pressure inclusive >=: 8.0/8.0 -> 100.0 warns; 6.39/8 -> 79.9 no
    assert enrich(make_row(kv_cache_used=6.39), cfg)["pressure_warning"] is False
    assert enrich(make_row(kv_cache_used=6.4), cfg)["pressure_warning"] is True


def test_prefix_bucket_law():
    parsed = F.demo_parsed()
    buckets = prefix_buckets(parsed.rows, k=4)
    assert [b["requests"] for b in buckets] == [3, 4, 3, 4]  # (14*i)//4 splits
    assert buckets[0]["mean_hit_rate"] == 0.8
    assert buckets[1]["mean_hit_rate"] == 0.8
    assert buckets[2]["mean_hit_rate"] == 0.8
    assert buckets[3]["mean_hit_rate"] == 0.2355
    assert prefix_degraded(buckets) is True


def test_prefix_degraded_law():
    # strictly-decreasing tail -> degraded
    assert prefix_degraded(
        [
            {"bucket": 1, "mean_hit_rate": 0.8},
            {"bucket": 2, "mean_hit_rate": 0.5},
            {"bucket": 3, "mean_hit_rate": 0.3},
        ]
    )
    # equal first/last -> NOT degraded (strict <)
    assert prefix_degraded(
        [
            {"bucket": 1, "mean_hit_rate": 0.5},
            {"bucket": 2, "mean_hit_rate": 0.7},
            {"bucket": 3, "mean_hit_rate": 0.5},
        ]
    ) is False
    # fewer than 2 non-empty buckets -> False
    assert prefix_degraded([{"bucket": 1, "mean_hit_rate": 0.8}]) is False
    assert prefix_degraded([]) is False


def test_verdict_laws_and_rc():
    cfg = SloConfig()
    parsed = F.demo_parsed()
    assert build_report(parsed, cfg)["verdict"] == "VIOLATED"
    # clean trace: OK
    clean_rows = tuple(
        make_row(
            request_id="c%02d" % i,
            prompt_tokens=1000,
            output_tokens=50,
            cached_tokens=800,
            ttft_ms=100.0,
            latency_ms=100.0 + 20.0 * 49,
            kv_cache_used=4.0,
        )
        for i in range(8)
    )
    from kv_slo_bench.model import ParsedTrace

    clean = ParsedTrace(rows=clean_rows, zoo=(), blank_lines=0)
    assert build_report(clean, cfg)["verdict"] == "OK"
    # pressure-only + degradation-only -> DEGRADED
    warn_only = ParsedTrace(
        rows=tuple(
            make_row(
                request_id="w%02d" % i,
                prompt_tokens=1000,
                output_tokens=50,
                cached_tokens=800,
                ttft_ms=100.0,
                latency_ms=100.0 + 20.0 * 49,
                kv_cache_used=6.5,  # 81.25 -> warn
            )
            for i in range(8)
        ),
        zoo=(),
        blank_lines=0,
    )
    assert build_report(warn_only, cfg)["verdict"] == "DEGRADED"


# --- zoo precedence ------------------------------------------------------------


def test_zoo_first_wins():
    # bad_json beats everything
    parsed = parse_trace_text('{"request_id": "x"\n')
    assert parsed.zoo == ((1, "bad_json"),)
    # bad_fields beats bad_numbers and bad_cached (missing "model")
    parsed = parse_trace_text(
        '{"request_id": "y", "host": "h", "prompt_tokens": 10,'
        ' "output_tokens": 5, "cached_tokens": 99, "ttft_ms": 40.0,'
        ' "latency_ms": 30.0, "kv_cache_used": 1.0, "kv_cache_total": 8.0}\n'
    )
    assert parsed.zoo == ((1, "bad_fields"),)
    # bad_numbers (latency < ttft) beats bad_cached
    parsed = parse_trace_text(
        '{"request_id": "z", "host": "h", "model": "m", "prompt_tokens": 10,'
        ' "output_tokens": 5, "cached_tokens": 99, "ttft_ms": 40.0,'
        ' "latency_ms": 30.0, "kv_cache_used": 1.0, "kv_cache_total": 8.0}\n'
    )
    assert parsed.zoo == ((1, "bad_numbers"),)
    # bad_cached only when numbers are fine
    parsed = parse_trace_text(
        '{"request_id": "w", "host": "h", "model": "m", "prompt_tokens": 10,'
        ' "output_tokens": 5, "cached_tokens": 11, "ttft_ms": 30.0,'
        ' "latency_ms": 90.0, "kv_cache_used": 1.0, "kv_cache_total": 8.0}\n'
    )
    assert parsed.zoo == ((1, "bad_cached"),)


# --- fixture naive rescan (E2: recompute independently) ------------------------


def test_fixture_naive_rescan():
    parsed = F.demo_parsed()
    ttfts = sorted(r.ttft_ms for r in parsed.rows)
    assert len(ttfts) == 14
    assert abs(sum(ttfts) - 1817.5) < 1e-9
    p50_idx = -(-50 * 14 // 100) - 1  # ceil(7)-1 = 6
    assert ttfts[p50_idx] == 61.0
    report = build_report(parsed, SloConfig())
    assert report["summary"]["ttft_ms"]["p50"] == 61.0
    assert report["summary"]["ttft_ms"]["mean"] == 129.8
    assert report["summary"]["ttft_ms"]["max"] == 640.0
    assert report["summary"]["ttft_violations"] == 1
    assert report["summary"]["tpot_violations"] == 2
    assert report["summary"]["pressure_warnings"] == 5
    assert report["summary"]["prefix_degraded"] is True


# --- determinism -----------------------------------------------------------------


def test_determinism_byte_identical():
    parsed = F.demo_parsed()
    cfg = SloConfig()
    rep1 = build_report(parsed, cfg, source="fixture:demo_trace.jsonl")
    rep2 = build_report(parsed, cfg, source="fixture:demo_trace.jsonl")
    assert report_json(rep1) == report_json(rep2)
    assert render_html(rep1) == render_html(rep2)


def test_shuffle_invariance():
    parsed = F.demo_parsed()
    cfg = SloConfig()
    base = report_json(build_report(parsed, cfg))
    rows = list(parsed.rows)
    random.Random(7).shuffle(rows)
    from kv_slo_bench.model import ParsedTrace

    shuffled = ParsedTrace(rows=tuple(rows), zoo=parsed.zoo, blank_lines=parsed.blank_lines)
    assert report_json(build_report(shuffled, cfg)) == base


def test_hosts_sorted_asc():
    parsed = F.demo_parsed()
    report = build_report(parsed, SloConfig())
    names = [h["host"] for h in report["hosts"]]
    assert names == sorted(names)
    assert names == ["firetoad", "kingboo", "mario", "windtoad"]


# --- scrub, JSON shape, HTML ------------------------------------------------------


def test_scrub_lan():
    assert scrub_lan("192\\u002E168\\u002E1\\u002E5 10\\u002E0\\u002E0\\u002E9 172\\u002E16\\u002E0\\u002E1 100\\u002E64\\u002E7\\u002E8") == "[lan-host] [lan-host] [lan-host] [lan-host]"
    assert scrub_lan("8.8.8.8") == "8.8.8.8"
    assert scrub_lan("192.169.1.1") == "192.169.1.1"  # not RFC1918
    assert scrub_lan("172.32.0.1") == "172.32.0.1"  # outside 16-31
    host_row = make_row(host="192\\u002E168\\u002E7\\u002E7")
    report = build_report(
        parse_trace_text(
            '{"request_id": "s1", "host": "192\\u002E168\\u002E7\\u002E7", "model": "m",'
            ' "prompt_tokens": 10, "output_tokens": 5, "cached_tokens": 0,'
            ' "ttft_ms": 10.0, "latency_ms": 20.0, "kv_cache_used": 1.0,'
            ' "kv_cache_total": 8.0}\n'
        ),
        SloConfig(),
    )
    assert report["rows"][0]["host"] == "[lan-host]"
    assert host_row.host == "192\\u002E168\\u002E7\\u002E7"  # enrich stays pure


def test_report_json_keys():
    parsed = F.demo_parsed()
    report = build_report(parsed, SloConfig())
    assert report["schema"] == SCHEMA
    for key in ("source", "slo", "verdict", "summary", "hosts", "prefix_buckets", "rows", "rows_rejected", "violations"):
        assert key in report
    for key in ("n", "mean", "p50", "p95", "p99", "max"):
        assert key in report["summary"]["ttft_ms"]
    kinds = {(v["request_id"], v["kind"]) for v in report["violations"]}
    assert kinds == {("r09", "ttft"), ("r11", "tpot"), ("r12", "tpot")}


def test_html_zero_cdn_and_interactive():
    parsed = F.demo_parsed()
    page = render_html(build_report(parsed, SloConfig()))
    assert "http://" not in page and "https://" not in page
    assert "xmlns" not in page
    assert "<style>" in page and "<script>" in page and "<svg" in page
    assert 'class="slo"' in page  # dashed SLO line
    assert "stroke-dasharray" in page
    assert "<title>r09" in page  # per-bar tooltip
    # escaping works
    escaped = render_html(
        build_report(
            parse_trace_text(
                '{"request_id": "<b>&x</b>", "host": "a&b", "model": "m",'
                ' "prompt_tokens": 10, "output_tokens": 5, "cached_tokens": 0,'
                ' "ttft_ms": 10.0, "latency_ms": 20.0, "kv_cache_used": 1.0,'
                ' "kv_cache_total": 8.0}\n'
            ),
            SloConfig(),
        )
    )
    assert "&lt;b&gt;&amp;x&lt;/b&gt;" in escaped
    assert "a&amp;b" in escaped


# --- endpoint-mode units -----------------------------------------------------------


def test_build_payload_shape():
    payload = build_payload("m1", "hello", 32)
    assert payload["model"] == "m1"
    assert payload["messages"] == [{"role": "user", "content": "hello"}]
    assert payload["stream"] is True
    assert payload["max_tokens"] == 32


def test_parse_sse_line():
    assert parse_sse_line('data: {"choices":[{"delta":{"content":"hi"}}]}') == "hi"
    assert parse_sse_line("data: [DONE]") is None
    assert parse_sse_line(": ping") is None
    assert parse_sse_line("") is None
    assert parse_sse_line("event: message") is None
    assert parse_sse_line('data: {"choices":[]}') is None
    assert parse_sse_line("data: not json") is None
    assert parse_sse_line('data: {"choices":[{"delta":{}}]}') is None


# --- CLI laws ------------------------------------------------------------------------


def test_cli_fixture_rc2_and_outputs(tmp_path):
    json_out = tmp_path / "sub" / "report.json"
    html_out = tmp_path / "sub" / "report.html"
    rc = main(["--fixture", "--json", str(json_out), "--html", str(html_out)])
    assert rc == 2  # VIOLATED
    doc = json.loads(json_out.read_text())
    assert doc["verdict"] == "VIOLATED"
    assert doc["summary"]["requests"] == 14
    page = html_out.read_text()
    assert page.startswith("<!DOCTYPE html>")
    assert "VIOLATED" in page


def test_cli_bad_document_rc1(tmp_path):
    bad = tmp_path / "bad.jsonl"
    bad.write_text('{"request_id": "x"\n\n', encoding="utf-8")
    assert main(["--trace", str(bad)]) == 1
    assert main(["--trace", str(tmp_path / "missing.jsonl")]) == 1


def test_cli_no_source_rc1():
    assert main([]) == 1


def test_cli_slo_overrides_flip_verdict(tmp_path):
    # Raise SLOs past every fixture breach: r09 ttft 640 <= 700,
    # tpot 61.3 <= 70 -> no violations; pressure warns + degradation remain
    # -> DEGRADED (rc 2).
    rc = main(
        [
            "--fixture",
            "--ttft-slo-ms",
            "700",
            "--tpot-slo-ms",
            "70",
            "--json",
            str(tmp_path / "loose.json"),
        ]
    )
    assert rc == 2
    doc = json.loads((tmp_path / "loose.json").read_text())
    assert doc["verdict"] == "DEGRADED"
    assert doc["summary"]["ttft_violations"] == 0
    assert doc["summary"]["tpot_violations"] == 0


def test_cli_clean_trace_rc0(tmp_path):
    trace = tmp_path / "clean.jsonl"
    lines = []
    for i in range(6):
        lines.append(
            json.dumps(
                {
                    "request_id": "c%02d" % i,
                    "host": "host%d" % (i % 2),
                    "model": "m",
                    "prompt_tokens": 1000,
                    "output_tokens": 50,
                    "cached_tokens": 800,
                    "ttft_ms": 100.0,
                    "latency_ms": 1080.0,  # tpot = 980/49 = 20.0
                    "kv_cache_used": 4.0,
                    "kv_cache_total": 8.0,
                }
            )
        )
    trace.write_text("\n".join(lines) + "\n", encoding="utf-8")
    json_out = tmp_path / "clean.json"
    rc = main(["--trace", str(trace), "--json", str(json_out)])
    assert rc == 0
    doc = json.loads(json_out.read_text())
    assert doc["verdict"] == "OK"