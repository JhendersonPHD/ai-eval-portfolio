"""Unit tests for tools/llm_serving_roofline.py and site/llm-serving-roofline-lab.html."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
TOOL = REPO / "tools" / "llm_serving_roofline.py"
SITE_HTML = REPO / "site" / "llm-serving-roofline-lab.html"


def _load_mod():
    spec = importlib.util.spec_from_file_location("llm_serving_roofline_mod", TOOL)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


MOD = _load_mod()


def test_roofline_knee_exact_ratio():
    for pid, prof in MOD.HARDWARE_PROFILES.items():
        expected = (prof.peak_tflops * 1e12) / (prof.bandwidth_gbps * 1e9)
        assert MOD.roofline_knee(prof) == pytest.approx(expected, rel=1e-9), pid


def test_prefix_cache_reduces_kv_footprint_and_ttft():
    prof = MOD.HARDWARE_PROFILES["r9700_dflash2"]
    cold = MOD.evaluate_point(
        prof,
        context_tokens=32768,
        concurrency=8,
        prefix_cache_hit_pct=0.0,
        avg_output_tokens=512,
        decode_share=0.70,
    )
    warm = MOD.evaluate_point(
        prof,
        context_tokens=32768,
        concurrency=8,
        prefix_cache_hit_pct=90.0,
        avg_output_tokens=512,
        decode_share=0.70,
    )
    assert warm["vram"]["kv_total_gib"] < cold["vram"]["kv_total_gib"]
    assert warm["throughput"]["ttft_ms"] < cold["throughput"]["ttft_ms"]
    assert warm["throughput"]["turns_per_hr"] > cold["throughput"]["turns_per_hr"]


def test_oom_eviction_risk_triggers_on_extreme_context_and_concurrency():
    prof = MOD.HARDWARE_PROFILES["r9700_dflash2"]
    heavy = MOD.evaluate_point(
        prof,
        context_tokens=196608,
        concurrency=32,
        prefix_cache_hit_pct=0.0,
        avg_output_tokens=2048,
        decode_share=0.70,
    )
    assert heavy["vram"]["headroom_gib"] < 0.0
    assert heavy["vram"]["status"] == "OOM_EVICTION_RISK"
    assert heavy["throughput"]["eviction_penalty"] < 1.0


def test_b200_outperforms_spark_on_decode_throughput_at_same_workload():
    rep = MOD.build_report(
        preset="r9700_dflash2",
        context_tokens=32768,
        concurrency=8,
        prefix_cache_hit_pct=85.0,
        avg_output_tokens=512,
        decode_share=0.70,
    )
    by_id = {r["profile_id"]: r for r in rep["profile_comparison"]}
    assert by_id["dgx_b200_nvfp4"]["throughput"]["steady_agg_tok_s"] > by_id["dgx_spark_nvfp4"]["throughput"]["steady_agg_tok_s"]
    assert by_id["dgx_spark_nvfp4"]["vram"]["capacity_gib"] == 128.0


def test_cli_json_and_markdown_deterministic():
    cmd = [
        sys.executable,
        str(TOOL),
        "--preset",
        "r9700_dflash2",
        "--context",
        "32768",
        "--concurrency",
        "4",
        "--prefix-hit",
        "85",
        "--output-tokens",
        "512",
        "--decode-share",
        "0.7",
    ]
    out1 = subprocess.check_output(cmd, text=True)
    out2 = subprocess.check_output(cmd, text=True)
    assert out1 == out2
    parsed = json.loads(out1)
    assert parsed["schema"] == "l3-portfolio/llm-serving-roofline/v1"
    assert len(parsed["profile_comparison"]) == 4
    assert len(parsed["concurrency_sweep"]) == 9

    md = subprocess.check_output(cmd + ["--format", "markdown"], text=True)
    assert "# LLM Serving Roofline & KV-Cache Report" in md
    assert "R9700 + DFlash-2" in md
    assert "DGX B200 NVFP4" in md


def test_html_lab_exists_and_has_zero_cdn_and_sliders():
    assert SITE_HTML.exists()
    text = SITE_HTML.read_text(encoding="utf-8")
    js_text = (REPO / "site" / "llm-serving-roofline-lab.js").read_text(encoding="utf-8")
    assert "https://cdn." not in text
    assert "fonts.googleapis.com" not in text
    for slider_id in ("rf-ctx", "rf-conc", "rf-hit", "rf-out", "rf-decode"):
        assert f'id="{slider_id}"' in text
    assert 'id="rf-roofline-chart"' in text
    assert 'id="rf-sweep-chart"' in text
    assert 'id="rf-roofline-svg"' in js_text
    assert 'id="rf-sweep-svg"' in js_text
