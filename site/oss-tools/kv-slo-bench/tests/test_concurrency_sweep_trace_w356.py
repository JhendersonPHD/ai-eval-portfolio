"""W356 pins: multi-concurrency sweep trace + TTFT/TPOT tail-latency envelopes.

The fixture ``src/kv_slo_bench/fixtures/toad_concurrency_sweep_trace.jsonl`` is
a synthetic sweep across five concurrency levels (1/2/4/8/16 concurrent
requests, 6 samples each = 30 rows) over the fleet Toad pool
(earthtoad/firetoad/windtoad, model ``qwen4-35b-a3b``). It exercises the
tail-latency envelope laws: per-level TTFT p50/p95 must rise strictly with
concurrency while staying under per-level caps, TPOT must stay under 30 ms
through c8 and CLIFF at c16 (57.3 ms > 50 ms SLO -> the sole violation,
verdict VIOLATED), and KV-cache pressure warnings (>= 80%) must appear first
in the c08 band and blanket every c16 row.

One rejected row (``s356-bad-r01``, cached > prompt -> ``bad_cached`` at
line 32) and one blank line (31) pin the zoo/blank laws. Strict L3 SFW
air-gap: hostname-only, ZERO raw RFC1918/CGNAT IPv4 literals in fixture,
report JSON and HTML.

Expected values below are recomputed naively (independent nearest-rank
percentile / rounding implementations) AND pinned as exact laws.
"""

import json
import math
import random
import re

import fixtures as F
import pytest

from kv_slo_bench.cli import main
from kv_slo_bench.metrics import enrich, kv_pressure_pct, tpot_ms
from kv_slo_bench.model import ParsedTrace, SCHEMA, SloConfig
from kv_slo_bench.report import build_report, render_html, report_json, scrub_lan
from kv_slo_bench.trace import FIXTURES, load_trace

SWEEP_FIXTURE = FIXTURES / "toad_concurrency_sweep_trace.jsonl"
TOAD_HOSTS = ("earthtoad", "firetoad", "windtoad")
IPV4_RE = re.compile(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b")

LEVELS = (1, 2, 4, 8, 16)
PER_LEVEL = 6
EXPECTED_IDS = tuple(
    "s356-c%02d-r%02d" % (lvl, j) for lvl in LEVELS for j in range(1, PER_LEVEL + 1)
)

# Per-level tail-latency envelope caps (ms). c1-c8 TPOT stays <= 30; the c16
# TPOT cap is deliberately EXCEEDED by the fixture (57.3) to pin the cliff.
TTFT_P95_CAP_MS = {1: 30.0, 2: 45.0, 4: 80.0, 8: 170.0, 16: 320.0}
TPOT_P95_CAP_MS = {1: 12.0, 2: 15.0, 4: 20.0, 8: 30.0, 16: 60.0}

PINNED_TTFT_P95 = {1: 19.7, 2: 33.6, 4: 68.3, 8: 141.7, 16: 264.8}
PINNED_TTFT_P50 = {1: 14.8, 2: 24.1, 4: 47.5, 8: 101.4, 16: 197.2}
PINNED_TPOT_P95 = {1: 11.3, 2: 13.9, 4: 18.6, 8: 26.9, 16: 57.3}
PINNED_TTFT_SUMMARY = {
    "n": 30, "mean": 83.2, "p50": 47.5, "p95": 228.5, "p99": 264.8, "max": 264.8,
}
PINNED_TPOT_SUMMARY = {
    "n": 29, "mean": 19.4, "p50": 16.1, "p95": 38.9, "p99": 57.3, "max": 57.3,
}
PINNED_HOST_TTFT_MEAN = {"earthtoad": 72.4, "firetoad": 93.2, "windtoad": 83.8}
PINNED_HOST_PRESSURE_WARNINGS = {"earthtoad": 2, "firetoad": 4, "windtoad": 4}
EXPECTED_WARNING_IDS = {
    "s356-c08-r02", "s356-c08-r03", "s356-c08-r05", "s356-c08-r06",
    "s356-c16-r01", "s356-c16-r02", "s356-c16-r03",
    "s356-c16-r04", "s356-c16-r05", "s356-c16-r06",
}
ENRICH_KEYS = {
    "request_id", "host", "model", "prompt_tokens", "output_tokens",
    "cached_tokens", "ttft_ms", "latency_ms", "tpot_ms", "prefix_hit_rate",
    "kv_pressure_pct", "ttft_violation", "tpot_violation", "pressure_warning",
}


# --- independent naive rescan (recompute, never trust the package) ----------


def naive_percentile(vals, q):
    n = len(vals)
    idx = max(0, min(n - 1, math.ceil(q / 100.0 * n) - 1))
    return sorted(vals)[idx]


def naive_summarize(vals):
    n = len(vals)
    if n == 0:
        return {"n": 0, "mean": None, "p50": None, "p95": None, "p99": None, "max": None}
    return {
        "n": n,
        "mean": round(sum(vals) / n, 1),
        "p50": round(naive_percentile(vals, 50), 1),
        "p95": round(naive_percentile(vals, 95), 1),
        "p99": round(naive_percentile(vals, 99), 1),
        "max": round(max(vals), 1),
    }


def naive_tpot(row):
    if row.output_tokens < 2:
        return None
    return round((row.latency_ms - row.ttft_ms) / (row.output_tokens - 1), 2)


def level_of(request_id):
    return int(request_id.split("-")[1][1:])


def rows_at_level(parsed, lvl):
    return [r for r in parsed.rows if level_of(r.request_id) == lvl]


@pytest.fixture(scope="module")
def parsed():
    return load_trace(SWEEP_FIXTURE)


@pytest.fixture(scope="module")
def report(parsed):
    return build_report(parsed, SloConfig(), source=str(SWEEP_FIXTURE))


# --- S1: census + zoo + host rotation laws ------------------------------------


def test_w356_s1_census(parsed):
    assert len(parsed.rows) == PER_LEVEL * len(LEVELS) == 30
    assert tuple(r.request_id for r in parsed.rows) == EXPECTED_IDS
    assert parsed.zoo == ((32, "bad_cached"),)  # line 32: cached 9999 > prompt 512
    assert parsed.blank_lines == 1
    # host rotation law: row i -> TOAD_HOSTS[i % 3] (10 requests per host)
    for i, r in enumerate(parsed.rows):
        assert r.host == TOAD_HOSTS[i % 3]
        assert r.model == "qwen4-35b-a3b"
        assert r.kv_cache_total == 8.0


# --- S2: fixture air-gap -------------------------------------------------------


def test_w356_s2_fixture_airgap():
    text = SWEEP_FIXTURE.read_text(encoding="utf-8")
    assert IPV4_RE.search(text) is None  # no IPv4 literal anywhere
    assert not re.search(r"\b192\.168\.|\b10\.\d|\b172\.(1[6-9]|2\d|3[01])\.", text)
    assert scrub_lan(text) == text  # scrubbing is a no-op on this fixture


# --- S3: per-row schema laws + tpot guard + enrich key set ---------------------


def test_w356_s3_schema_and_tpot_guard(parsed):
    for r in parsed.rows:
        assert 0 < r.cached_tokens <= r.prompt_tokens
        assert r.output_tokens >= 1
        assert 0 < r.ttft_ms < r.latency_ms
        assert 0 < r.kv_cache_used <= r.kv_cache_total
    # tpot guard law: None iff output_tokens < 2; exactly one single-token row
    guard_rows = [r for r in parsed.rows if r.output_tokens < 2]
    assert [r.request_id for r in guard_rows] == ["s356-c16-r04"]
    for r in parsed.rows:
        assert (tpot_ms(r) is None) == (r.output_tokens < 2)
        assert tpot_ms(r) == naive_tpot(r)
    assert set(enrich(parsed.rows[0], SloConfig())) == ENRICH_KEYS


# --- S4: TTFT tail-latency envelope ---------------------------------------------


def test_w356_s4_ttft_envelope(parsed, report):
    ttfts = [r.ttft_ms for r in parsed.rows]
    assert report["summary"]["ttft_ms"] == naive_summarize(ttfts)
    assert report["summary"]["ttft_ms"] == PINNED_TTFT_SUMMARY
    p50s, p95s = [], []
    for lvl in LEVELS:
        vals = [r.ttft_ms for r in rows_at_level(parsed, lvl)]
        p50 = naive_percentile(vals, 50)
        p95 = naive_percentile(vals, 95)
        assert p50 == PINNED_TTFT_P50[lvl]
        assert p95 == PINNED_TTFT_P95[lvl]
        assert p95 <= TTFT_P95_CAP_MS[lvl]  # envelope cap per level
        p50s.append(p50)
        p95s.append(p95)
    # strict monotone rise with concurrency (median and tail alike)
    assert all(a < b for a, b in zip(p50s, p50s[1:]))
    assert all(a < b for a, b in zip(p95s, p95s[1:]))
    # every TTFT is under the 500 ms SLO -> zero ttft violations
    assert [v for v in report["violations"] if v["kind"] == "ttft"] == []
    assert report["summary"]["ttft_violations"] == 0


# --- S5: TPOT envelope through c8 + c16 cliff -----------------------------------


def test_w356_s5_tpot_cliff(parsed, report):
    tpots = [naive_tpot(r) for r in parsed.rows]
    tpots = [t for t in tpots if t is not None]
    assert len(tpots) == 29
    assert report["summary"]["tpot_ms"] == naive_summarize(tpots)
    assert report["summary"]["tpot_ms"] == PINNED_TPOT_SUMMARY
    for lvl in LEVELS:
        vals = [t for t in (naive_tpot(r) for r in rows_at_level(parsed, lvl)) if t]
        p95 = naive_percentile(vals, 95)
        assert p95 == PINNED_TPOT_P95[lvl]
        if lvl <= 8:
            assert p95 <= TPOT_P95_CAP_MS[lvl]  # no cliff before c16
    # the c16 cliff: p95 TPOT 57.3 > 50 ms SLO, and it is the SOLE violation
    assert PINNED_TPOT_P95[16] > 50.0
    assert report["violations"] == [
        {
            "request_id": "s356-c16-r05",
            "host": "firetoad",
            "kind": "tpot",
            "value": 57.3,
            "slo": 50.0,
        }
    ]
    assert report["summary"]["tpot_violations"] == 1
    assert report["verdict"] == "VIOLATED"


# --- S6: KV-cache pressure band + boundary law ----------------------------------


def test_w356_s6_kv_pressure(parsed, report):
    # per-level mean pressure rises strictly with concurrency
    means = []
    for lvl in LEVELS:
        pct = [kv_pressure_pct(r) for r in rows_at_level(parsed, lvl)]
        assert all(p == round(p) for p in pct)  # integer-percent fixture law
        means.append(sum(pct) / len(pct))
    assert all(a < b for a, b in zip(means, means[1:]))
    # warning set (>= 80%): first appears in c08, blankets every c16 row
    warned = {d["request_id"] for d in report["rows"] if d["pressure_warning"]}
    assert warned == EXPECTED_WARNING_IDS
    assert report["summary"]["pressure_warnings"] == 10
    c16_pct = [kv_pressure_pct(r) for r in rows_at_level(parsed, 16)]
    assert min(c16_pct) >= 85
    # boundary law: >= 80 is INCLUSIVE (w326 swap-row law)
    r0 = next(r for r in parsed.rows if r.request_id == "s356-c08-r01")  # 77%
    at80 = type(r0)(**{**r0.__dict__, "kv_cache_used": 6.4})
    below = type(r0)(**{**r0.__dict__, "kv_cache_used": 6.32})
    assert kv_pressure_pct(at80) == 80.0
    assert enrich(at80, SloConfig())["pressure_warning"] is True
    assert kv_pressure_pct(below) == 79.0
    assert enrich(below, SloConfig())["pressure_warning"] is False


# --- S7: report air-gap, determinism, host section ------------------------------


def test_w356_s7_report_airgap_determinism(parsed, report):
    assert set(report) == {
        "schema", "source", "slo", "verdict", "summary", "hosts",
        "prefix_buckets", "rows", "rows_rejected", "violations",
    }
    assert report["schema"] == SCHEMA
    assert report["source"].endswith("toad_concurrency_sweep_trace.jsonl")
    assert report["rows_rejected"] == [{"line": 32, "reason": "bad_cached"}]
    keys = [d["request_id"] for d in report["rows"]]
    assert keys == sorted(  # rows sorted by (host, request_id)
        keys, key=lambda k: (TOAD_HOSTS[EXPECTED_IDS.index(k) % 3], k)
    )
    page = render_html(report)
    jtxt = report_json(report)
    assert IPV4_RE.search(page) is None  # zero raw LAN IPs end-to-end
    assert IPV4_RE.search(jtxt) is None
    assert scrub_lan(page) == page
    # host section: ASC, 10 requests each, pinned per-host laws
    assert [h["host"] for h in report["hosts"]] == sorted(TOAD_HOSTS)
    for h in report["hosts"]:
        assert h["requests"] == 10
        assert h["ttft_mean_ms"] == PINNED_HOST_TTFT_MEAN[h["host"]]
        assert h["pressure_warnings"] == PINNED_HOST_PRESSURE_WARNINGS[h["host"]]
        assert h["ttft_violations"] == 0
    fire = next(h for h in report["hosts"] if h["host"] == "firetoad")
    assert fire["tpot_violations"] == 1
    # determinism: rebuild + shuffled input rows -> byte-identical JSON
    rep2 = build_report(parsed, SloConfig(), source=str(SWEEP_FIXTURE))
    assert report_json(rep2) == report_json(report)
    rows = list(parsed.rows)
    random.Random(356).shuffle(rows)
    rep3 = build_report(
        ParsedTrace(rows=tuple(rows), zoo=parsed.zoo, blank_lines=parsed.blank_lines),
        SloConfig(),
        source=str(SWEEP_FIXTURE),
    )
    assert report_json(rep3) == report_json(report)


# --- S8: CLI smoke (rc laws + artifacts + air-gap) --------------------------------


def test_w356_s8_cli_smoke(tmp_path):
    j = tmp_path / "sweep.json"
    h = tmp_path / "sweep.html"
    rc = main(["--trace", str(SWEEP_FIXTURE), "--json", str(j), "--html", str(h)])
    assert rc == 2  # VIOLATED -> rc 2 (0 OK, 1 bad document, 2 DEGRADED/VIOLATED)
    assert j.is_file() and h.is_file()
    data = json.loads(j.read_text(encoding="utf-8"))
    assert data["verdict"] == "VIOLATED"
    assert data["summary"]["requests"] == 30
    assert data["summary"]["rejected"] == 1
    assert data["summary"]["pressure_warnings"] == 10
    assert data["summary"]["ttft_ms"]["n"] == 30
    assert data["summary"]["tpot_ms"]["n"] == 29
    page = h.read_text(encoding="utf-8")
    assert IPV4_RE.search(page) is None
    # boundary run: tpot SLO 58 absorbs the 57.3 cliff; warn 100 silences
    # pressure warnings -> verdict OK -> rc 0
    j2 = tmp_path / "sweep_ok.json"
    rc0 = main(
        ["--trace", str(SWEEP_FIXTURE), "--tpot-slo-ms", "58",
         "--pressure-warn-pct", "100", "--json", str(j2)]
    )
    assert rc0 == 0
    ok = json.loads(j2.read_text(encoding="utf-8"))
    assert ok["verdict"] == "OK"
    assert ok["violations"] == []