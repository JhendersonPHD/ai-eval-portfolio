"""W326 pins: sanitized real-shape MoE prefix-hit trace fixture + HTML report.

The fixture ``src/kv_slo_bench/fixtures/toad_moe_prefix_hit_trace.jsonl`` is a
sanitized real-shape trace derived from the fleet Toad telemetry snapshot
store (``state/tokens/toad_live_snapshots.json``: earthtoad/firetoad/windtoad,
model ``qwen4-35b-a3b``, cache_hit_pct ~90-94 and kv_cache_pct ~62-75 baselines,
plus the w324 MTP cliff band at kv >= 85). It exercises every report law on
real host names under the strict L3 SFW air-gap: hostname-only, ZERO raw
RFC1918/CGNAT IPv4 literals in fixture, report JSON and HTML.

Expected values below are recomputed naively (independent nearest-rank
percentile / rounding implementations) AND pinned as exact laws.
"""

import random
import re

import fixtures as F
import pytest

from kv_slo_bench.cli import main
from kv_slo_bench.model import ParsedTrace, SCHEMA, SloConfig
from kv_slo_bench.report import build_report, render_html, report_json, scrub_lan
from kv_slo_bench.trace import FIXTURES

MOE_FIXTURE = FIXTURES / "toad_moe_prefix_hit_trace.jsonl"
TOAD_HOSTS = ("earthtoad", "firetoad", "windtoad")
IPV4_RE = re.compile(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b")


# --- independent naive rescan (recompute, never trust the package) ----------


def naive_percentile(vals, q):
    import math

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


def rows_by_id(parsed):
    return {r.request_id: r for r in parsed.rows}


@pytest.fixture(scope="module")
def parsed():
    return F.moe_parsed()


@pytest.fixture(scope="module")
def report(parsed):
    return build_report(parsed, SloConfig(), source=str(MOE_FIXTURE))


# --- E1: fixture census -------------------------------------------------------


def test_e1_census(parsed):
    ids = [r.request_id for r in parsed.rows]
    assert ids == ["m%02d" % i for i in range(1, 13)]
    assert len(parsed.rows) == 12
    assert parsed.zoo == ((14, "bad_json"), (15, "bad_cached"))
    assert parsed.blank_lines == 1
    assert all(r.host in TOAD_HOSTS for r in parsed.rows)
    assert all(r.model == "qwen4-35b-a3b" for r in parsed.rows)
    assert all(r.kv_cache_total == 8.0 for r in parsed.rows)


# --- E2: air-gap (strict L3 SFW, zero raw LAN IPs) ----------------------------


def test_e2_airgap_no_ipv4_literals():
    text = MOE_FIXTURE.read_text(encoding="utf-8")
    assert IPV4_RE.search(text) is None  # no IPv4 literal anywhere
    assert scrub_lan(text) == text  # scrubber is identity on the fixture
    assert not re.search(r"\b192\.168\.|\b10\.\d|\b172\.(1[6-9]|2\d|3[01])\.", text)


# --- E3: TTFT law (naive rescan + pinned summary) ------------------------------


def test_e3_ttft_law(parsed, report):
    ttfts = [r.ttft_ms for r in parsed.rows]
    assert report["summary"]["ttft_ms"] == naive_summarize(ttfts)
    assert report["summary"]["ttft_ms"] == {
        "n": 12, "mean": 132.2, "p50": 63.1, "p95": 612.4, "p99": 612.4, "max": 612.4,
    }
    viols = [(v["request_id"], v["kind"], v["value"], v["slo"])
             for v in report["violations"] if v["kind"] == "ttft"]
    assert viols == [("m09", "ttft", 612.4, 500.0)]  # strict > 500


# --- E4: TPOT law (formula + output_tokens==1 guard + pinned summary) ----------


def test_e4_tpot_law(parsed, report):
    by_id = rows_by_id(parsed)
    assert by_id["m11"].output_tokens == 1
    tpots = []
    for r in parsed.rows:
        expect = None if r.output_tokens < 2 else round(
            (r.latency_ms - r.ttft_ms) / (r.output_tokens - 1), 2)
        assert report["summary"]["tpot_ms"]["n"] == 11  # guard excludes m11
        if expect is not None:
            tpots.append(expect)
    assert report["summary"]["tpot_ms"] == naive_summarize(tpots)
    assert report["summary"]["tpot_ms"] == {
        # summarize law: every stat rounded to 1 decimal (row-level tpot is 2-dp).
        "n": 11, "mean": 26.2, "p50": 21.5, "p95": 61.8, "p99": 61.8, "max": 61.8,
    }
    viols = [(v["request_id"], v["kind"], v["value"], v["slo"])
             for v in report["violations"] if v["kind"] == "tpot"]
    assert viols == [("m09", "tpot", 61.81, 50.0)]  # strict > 50


# --- E5: KV pressure law (>= warn boundary + pinned warning set) ---------------


def test_e5_kv_pressure_law(parsed, report):
    rows = {d["request_id"]: d for d in report["rows"]}
    for rid, pct in (("m09", 85.9), ("m10", 90.6), ("m11", 95.3), ("m12", 100.0)):
        assert rows[rid]["kv_pressure_pct"] == pct
        assert rows[rid]["pressure_warning"] is True
    assert sorted(rid for rid, d in rows.items() if d["pressure_warning"]) == [
        "m09", "m10", "m11", "m12"]
    assert report["summary"]["pressure_warnings"] == 4
    # boundary: >= warn_pct is INCLUSIVE at exactly 80.0, exclusive below
    cfg = SloConfig()
    r0 = parsed.rows[0]
    swapped = type(r0)(**{**r0.__dict__, "kv_cache_used": 6.4})
    assert round(100.0 * 6.4 / 8.0, 1) == 80.0
    assert build_report(ParsedTrace(rows=(swapped,), zoo=(), blank_lines=0),
                        cfg)["rows"][0]["pressure_warning"] is True
    below = type(r0)(**{**r0.__dict__, "kv_cache_used": 6.39})
    assert build_report(ParsedTrace(rows=(below,), zoo=(), blank_lines=0),
                        cfg)["rows"][0]["pressure_warning"] is False

# --- E6: prefix-bucket + degradation law (real-shape degraded tail) ------------


def test_e6_prefix_bucket_law(parsed, report):
    assert [d["prefix_hit_rate"] for d in report["rows"]
            if d["request_id"] in ("m01", "m02", "m03")] == [0.9297] * 3
    assert [d["prefix_hit_rate"] for d in report["rows"]
            if d["request_id"] == "m06"] == [0.5999]
    assert [d["prefix_hit_rate"] for d in report["rows"]
            if d["request_id"] == "m09"] == [0.1]
    buckets = report["prefix_buckets"]
    assert [(b["bucket"], b["requests"], b["mean_hit_rate"]) for b in buckets] == [
        (1, 3, 0.9297), (2, 3, 0.6), (3, 3, 0.2333), (4, 3, 0.0333),
    ]
    assert report["summary"]["prefix_degraded"] is True  # 0.0333 < 0.9297


# --- E7: verdict, host table, sort laws -----------------------------------------


def test_e7_verdict_hosts_and_sort(parsed, report):
    assert report["verdict"] == "VIOLATED"  # m09 breaches ttft AND tpot
    names = [h["host"] for h in report["hosts"]]
    assert names == ["earthtoad", "firetoad", "windtoad"]  # ASC
    assert [h["requests"] for h in report["hosts"]] == [4, 4, 4]
    by_host = {h["host"]: h for h in report["hosts"]}
    assert by_host["earthtoad"]["ttft_mean_ms"] == 65.6
    assert by_host["firetoad"]["ttft_mean_ms"] == 95.1
    assert by_host["windtoad"]["ttft_mean_ms"] == 235.9
    assert by_host["windtoad"]["ttft_violations"] == 1
    assert by_host["firetoad"]["tpot_mean_ms"] == 20.9  # m11 excluded (guard)
    keys = [(d["host"], d["request_id"]) for d in report["rows"]]
    assert keys == sorted(keys)


# --- E8: HTML report (zero-CDN, interactive, census, tooltips) -------------------


def test_e8_html_laws(parsed):
    page = render_html(build_report(parsed, SloConfig(), source=str(MOE_FIXTURE)))
    assert "http://" not in page and "https://" not in page and "xmlns" not in page
    assert "<style>" in page and "<script>" in page and "<svg" in page
    assert 'class="slo"' in page and "stroke-dasharray" in page
    assert 'class="badge v-violated"' in page and ">VIOLATED<" in page
    assert "12 requests &middot; 2 rejected &middot; 1 blank lines" in page
    assert "<title>m09 @ windtoad: ttft=612.4 ms (SLO breach)</title>" in page
    assert "<title>m01 @ earthtoad: ttft=14.2 ms</title>" in page
    for i in range(1, 13):
        assert "m%02d" % i in page
    assert "<li>line 14: bad_json</li>" in page
    assert "<li>line 15: bad_cached</li>" in page


def test_e8b_html_card_bool_format(parsed):
    page = render_html(build_report(parsed, SloConfig()))
    assert "pressure warns=4" in page
    assert "prefix degraded=yes" in page  # _fmt(True) == "yes"


# --- E9: HTML host ordering + air-gap ---------------------------------------------


def test_e9_html_host_order_and_airgap(parsed):
    page = render_html(build_report(parsed, SloConfig()))
    hosts_sec = page.split("<h2>Hosts")[1].split("<h2>Prefix-hit buckets")[0]
    ie, ifr, iw = (hosts_sec.index("<td>%s</td>" % h) for h in TOAD_HOSTS)
    assert ie < ifr < iw
    assert IPV4_RE.search(page) is None  # zero raw LAN IPs end-to-end


# --- E10: determinism ---------------------------------------------------------------


def test_e10_determinism_and_shuffle_invariance(parsed):
    cfg = SloConfig()
    rep1 = build_report(parsed, cfg)
    rep2 = build_report(parsed, cfg)
    assert render_html(rep1) == render_html(rep2)
    assert report_json(rep1) == report_json(rep2)
    rows = list(parsed.rows)
    random.Random(326).shuffle(rows)
    shuffled = ParsedTrace(rows=tuple(rows), zoo=parsed.zoo, blank_lines=parsed.blank_lines)
    assert report_json(build_report(shuffled, cfg)) == report_json(rep1)


# --- E11: SLO-override precedence (strict violations outrank degrade) ---------------


def test_e11_slo_override_laws(parsed):
    text = MOE_FIXTURE.read_text(encoding="utf-8")
    from kv_slo_bench.model import parse_trace_text

    p = parse_trace_text(text)
    # raise TTFT SLO past m09: TPOT violation remains -> still VIOLATED
    rep = build_report(p, SloConfig(ttft_slo_ms=700.0))
    assert rep["summary"]["ttft_violations"] == 0
    assert rep["summary"]["tpot_violations"] == 1
    assert rep["verdict"] == "VIOLATED"
    # raise both: warns (4) + degraded -> DEGRADED
    rep2 = build_report(p, SloConfig(ttft_slo_ms=700.0, tpot_slo_ms=70.0))
    assert rep2["summary"]["ttft_violations"] == 0
    assert rep2["summary"]["tpot_violations"] == 0
    assert rep2["summary"]["pressure_warnings"] == 4
    assert rep2["verdict"] == "DEGRADED"


# --- E12: CLI rc + artifact laws -------------------------------------------------------


def test_e12_cli_rc_and_outputs(tmp_path):
    j = tmp_path / "moe.json"
    h = tmp_path / "moe.html"
    rc = main(["--trace", str(MOE_FIXTURE), "--json", str(j), "--html", str(h)])
    assert rc == 2  # VIOLATED -> rc 2 (0 OK, 1 bad document, 2 DEGRADED/VIOLATED)
    import json

    doc = json.loads(j.read_text(encoding="utf-8"))
    assert doc["schema"] == SCHEMA
    assert doc["verdict"] == "VIOLATED"
    assert doc["summary"]["requests"] == 12
    assert doc["summary"]["rejected"] == 2
    page = h.read_text(encoding="utf-8")
    assert "VIOLATED" in page and "<svg" in page
    rc2 = main(["--trace", str(MOE_FIXTURE), "--ttft-slo-ms", "700",
                "--tpot-slo-ms", "70", "--json", str(j)])
    assert rc2 == 2  # DEGRADED -> rc 2 as well
    assert json.loads(j.read_text(encoding="utf-8"))["verdict"] == "DEGRADED"


# --- E13: report JSON key contract -------------------------------------------------------


def test_e13_report_json_keys(report):
    assert set(report) == {
        "schema", "source", "slo", "verdict", "summary", "hosts",
        "prefix_buckets", "rows", "rows_rejected", "violations",
    }
    assert report["schema"] == SCHEMA
    assert report["slo"] == {"ttft_slo_ms": 500.0, "tpot_slo_ms": 50.0,
                             "pressure_warn_pct": 80.0}
    assert set(report["rows_rejected"][0]) == {"line", "reason"}


# --- E14: escaping law ----------------------------------------------------------------------


def test_e14_html_escaping():
    from kv_slo_bench.model import parse_trace_text

    p = parse_trace_text(
        '{"request_id": "<b>&m</b>", "host": "a&b", "model": "<m>", '
        '"prompt_tokens": 10, "output_tokens": 5, "cached_tokens": 0, '
        '"ttft_ms": 10.0, "latency_ms": 20.0, "kv_cache_used": 1.0, '
        '"kv_cache_total": 8.0}\n'
    )
    page = render_html(build_report(p, SloConfig()))
    assert "&lt;b&gt;&amp;m&lt;/b&gt;" in page
    assert "a&amp;b" in page and "&lt;m&gt;" in page