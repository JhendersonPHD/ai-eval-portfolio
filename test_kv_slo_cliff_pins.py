#!/usr/bin/env python3
"""Pins for the CS 31 kv-slo-bench interactive SLO-cliff preview card (sub4 wave).

Derived assertions only: every number is re-read from the kv-slo-bench
fixture (``../oss-tools/kv-slo-bench/src/kv_slo_bench/fixtures/
toad_moe_prefix_hit_trace.jsonl``), the kv-slo-bench source of truth
(``model.py`` SloConfig defaults), and the generated
``site/kv-slo-cliff-data.js`` / widget JS+CSS / page skeleton, plus the
builder's ``--check`` mode.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FIXTURE = (
    ROOT.parent
    / "oss-tools"
    / "kv-slo-bench"
    / "src"
    / "kv_slo_bench"
    / "fixtures"
    / "toad_moe_prefix_hit_trace.jsonl"
)
MODEL_PY = (
    ROOT.parent / "oss-tools" / "kv-slo-bench" / "src" / "kv_slo_bench" / "model.py"
)
DATA_JS = ROOT / "site" / "kv-slo-cliff-data.js"
WIDGET_JS = ROOT / "site" / "kv-slo-cliff.js"
WIDGET_CSS = ROOT / "site" / "kv-slo-cliff.css"
PAGE = ROOT / "site" / "live-3toad-moe-kv-slo.html"
BUILDER = ROOT / "scripts" / "build_kv_slo_cliff_data.py"

HOSTS = {"earthtoad", "firetoad", "windtoad"}


def _payload() -> dict:
    txt = DATA_JS.read_text()
    m = re.search(r"window\.KVSloCliffData = (\{.*\});\s*$", txt, re.S)
    assert m, "kv-slo-cliff-data.js must assign window.KVSloCliffData"
    return json.loads(m.group(1))


def _row(p: dict, rid: str) -> dict:
    for r in p["rows"]:
        if r["request_id"] == rid:
            return r
    raise AssertionError(f"row {rid} missing")


def _percentile(vals, q):
    n = len(vals)
    idx = max(0, min(n - 1, math.ceil(q / 100.0 * n) - 1))
    return sorted(vals)[idx]


def _verdict(rows, ttft_slo, tpot_slo, warn_pct, degraded):
    tv = [r["request_id"] for r in rows if r["ttft_ms"] > ttft_slo]
    pv = [r["request_id"] for r in rows if r["tpot_ms"] is not None and r["tpot_ms"] > tpot_slo]
    wn = [r["request_id"] for r in rows if r["kv_pressure_pct"] >= warn_pct]
    if tv or pv:
        return "VIOLATED", tv, pv, wn
    if wn or degraded:
        return "DEGRADED", tv, pv, wn
    return "OK", tv, pv, wn


def test_provenance_sha_and_schema():
    p = _payload()
    assert p["schema"] == "l3-portfolio/kv-slo-cliff/v1"
    assert p["provenance"]["fixture_sha256"] == hashlib.sha256(FIXTURE.read_bytes()).hexdigest()
    assert "kv-slo-bench" in p["provenance"]["tool"]
    assert FIXTURE.exists(), "cross-repo fixture must exist for the builder/pins"


def test_rows_population_zoo_and_blanks():
    p = _payload()
    assert len(p["rows"]) == 12
    assert [r["request_id"] for r in p["rows"]] == [f"m{i:02d}" for i in range(1, 13)]
    prompts = [r["prompt_tokens"] for r in p["rows"]]
    assert prompts == sorted(prompts), "fixture file order is prompt-ascending"
    assert p["zoo"] == [
        {"line": 14, "reason": "bad_json"},
        {"line": 15, "reason": "bad_cached"},
    ]
    assert p["blank_lines"] == 1
    assert {r["host"] for r in p["rows"]} == HOSTS


def test_tpot_law():
    p = _payload()
    assert _row(p, "m01")["tpot_ms"] == round((1092.5 - 14.2) / 63, 2) == 17.12
    assert _row(p, "m09")["tpot_ms"] == round((8462.1 - 612.4) / 127, 2) == 61.81
    m11 = _row(p, "m11")
    assert m11["output_tokens"] == 1 and m11["tpot_ms"] is None
    for r in p["rows"]:
        if r["output_tokens"] < 2:
            assert r["tpot_ms"] is None
        else:
            assert r["tpot_ms"] == round(
                (r["latency_ms"] - r["ttft_ms"]) / (r["output_tokens"] - 1), 2
            )


def test_prefix_hit_and_kv_pressure_laws():
    p = _payload()
    assert _row(p, "m01")["prefix_hit_rate"] == round(476 / 512, 4) == 0.9297
    assert _row(p, "m09")["prefix_hit_rate"] == round(819 / 8192, 4) == 0.1
    assert _row(p, "m12")["kv_pressure_pct"] == 100.0
    assert _row(p, "m09")["kv_pressure_pct"] == 85.9
    for r in p["rows"]:
        assert r["prefix_hit_rate"] == round(r["cached_tokens"] / r["prompt_tokens"], 4)


def test_buckets_recompute_and_degraded():
    p = _payload()
    ordered = sorted(p["rows"], key=lambda r: (r["prompt_tokens"], r["request_id"]))
    n = len(ordered)
    expect = []
    for i in range(4):
        chunk = ordered[(n * i) // 4 : (n * (i + 1)) // 4]
        expect.append(
            {
                "bucket": i + 1,
                "requests": len(chunk),
                "mean_hit_rate": round(sum(r["prefix_hit_rate"] for r in chunk) / len(chunk), 4),
            }
        )
    assert [{k: b[k] for k in ("bucket", "requests", "mean_hit_rate")} for b in p["buckets"]] == expect
    assert [b["mean_hit_rate"] for b in p["buckets"]] == [0.9297, 0.6, 0.2333, 0.0333]
    assert p["prefix_degraded"] is True
    assert p["buckets"][-1]["mean_hit_rate"] < p["buckets"][0]["mean_hit_rate"]


def test_verdict_laws_default_and_relaxed():
    p = _payload()
    cfg = p["slo_defaults"]
    v, tv, pv, wn = _verdict(p["rows"], cfg["ttft_slo_ms"], cfg["tpot_slo_ms"], cfg["pressure_warn_pct"], p["prefix_degraded"])
    s = p["summary"]
    assert (v, tv, pv, wn) == (
        "VIOLATED",
        s["ttft_violations_default"],
        s["tpot_violations_default"],
        s["pressure_warnings_default"],
    )
    assert v == "VIOLATED" and tv == ["m09"] and pv == ["m09"]
    assert wn == ["m09", "m10", "m11", "m12"]
    assert s["verdict_default"] == "VIOLATED"
    # relax both SLOs past every breach -> warnings + prefix degradation => DEGRADED
    v2, _, _, _ = _verdict(p["rows"], 700.0, 70.0, cfg["pressure_warn_pct"], p["prefix_degraded"])
    assert v2 == "DEGRADED"
    # tighten TTFT SLO below m12's 240.6ms too -> still VIOLATED, more breaches
    v3, tv3, _, _ = _verdict(p["rows"], 200.0, cfg["tpot_slo_ms"], cfg["pressure_warn_pct"], p["prefix_degraded"])
    assert v3 == "VIOLATED" and "m11" in tv3 and "m12" in tv3


def test_summary_stats_nearest_rank():
    p = _payload()
    ttfts = [r["ttft_ms"] for r in p["rows"]]
    tpots = [r["tpot_ms"] for r in p["rows"] if r["tpot_ms"] is not None]
    ts = p["summary"]["ttft_summary"]
    assert ts["n"] == 12 and ts["mean"] == round(sum(ttfts) / 12, 1) == 132.2
    assert ts["p95"] == round(_percentile(ttfts, 95.0), 1) == 612.4
    ps = p["summary"]["tpot_summary"]
    assert ps["n"] == 11 and ps["p95"] == round(_percentile(tpots, 95.0), 1) == 61.8
    hits = [r["prefix_hit_rate"] for r in p["rows"]]
    assert p["summary"]["prefix_hit_mean"] == round(sum(hits) / len(hits), 4) == 0.4491


def test_slo_defaults_match_tool_source():
    p = _payload()
    src = MODEL_PY.read_text()
    assert "ttft_slo_ms: float = 500.0" in src
    assert "tpot_slo_ms: float = 50.0" in src
    assert "pressure_warn_pct: float = 80.0" in src
    assert p["slo_defaults"] == {"ttft_slo_ms": 500.0, "tpot_slo_ms": 50.0, "pressure_warn_pct": 80.0}


def test_zero_cdn_widget_assets():
    for f in (DATA_JS, WIDGET_JS, WIDGET_CSS):
        txt = f.read_text()
        assert "http://" not in txt and "https://" not in txt, f"{f.name} must be zero-CDN"
        assert "fetch(" not in txt and "XMLHttpRequest" not in txt
    assert "<script" not in WIDGET_JS.read_text()


def test_page_embed_skeleton():
    html = PAGE.read_text()
    assert 'href="kv-slo-cliff.css"' in html
    assert 'src="kv-slo-cliff-data.js"' in html
    assert 'src="kv-slo-cliff.js"' in html
    assert html.index('src="kv-slo-cliff-data.js"') < html.index('src="kv-slo-cliff.js"')
    assert html.index('src="kv-slo-cliff.js"') < html.index('src="app.js"')
    for needle in (
        'id="kv-slo-cliff-preview"',
        'aria-labelledby="ksl-h"',
        'id="ksl-root"',
        'id="ksl-ttft-slo"',
        'id="ksl-tpot-slo"',
        'id="ksl-verdict"',
        'id="ksl-chart"',
        'id="ksl-table-wrap"',
        'id="ksl-detail"',
        'id="ksl-zoo"',
        'id="ksl-status"',
        "<noscript>",
    ):
        assert needle in html, f"page missing {needle}"
    # slider bounds match the JS state laws
    assert 'min="100" max="1000" step="10" value="500"' in html
    assert 'min="10" max="120" step="1" value="50"' in html


def test_no_rfc1918_or_raw_ips_in_assets():
    ip = re.compile(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b")
    for f in (DATA_JS, WIDGET_JS, WIDGET_CSS):
        assert not ip.search(f.read_text()), f"{f.name} carries a raw IP"


def test_builder_check_mode_in_sync():
    rc = subprocess.run(
        [sys.executable, str(BUILDER), "--check"], cwd=str(ROOT), capture_output=True, text=True
    ).returncode
    assert rc == 0, "builder --check must report kv-slo-cliff-data.js in sync"