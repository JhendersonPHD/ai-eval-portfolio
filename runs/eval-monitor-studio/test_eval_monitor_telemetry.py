"""Offline tests for the Eval Monitor Studio deterministic telemetry generator."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
TOOL_PATH = REPO / "tools" / "eval_monitor_telemetry.py"
TELEMETRY_PATH = HERE / "telemetry.json"
RESULTS_PATH = HERE / "results.json"
CHART_PATH = HERE / "telemetry_health_chart.svg"
SITE_HTML = REPO / "site" / "eval-monitor-studio.html"
SITE_CSS = REPO / "site" / "eval-monitor-studio.css"
SITE_JS = REPO / "site" / "eval-monitor-studio.js"

REQUIRED_METRICS = {
    "hallucination_rate",
    "guardrail_precision",
    "guardrail_recall",
    "mcp_tool_safety",
    "jepa_latent_drift",
    "swarm_stall_health",
    "latency_p95_ms",
    "kv_vram_headroom_pct",
    "token_efficiency_pct",
}
REQUIRED_SCENARIOS = {
    "healthy",
    "hallucination_spike",
    "prompt_injection_wave",
    "jepa_drift",
    "swarm_loop",
}
REQUIRED_THEMES = {"exec", "tavern", "memeops"}
REQUIRED_MEME_CARDS = {
    "this_is_fine",
    "stonks",
    "galaxy_brain",
    "distracted_model",
    "guardrail_shield",
}
TAB10 = {
    "#1f77b4", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd",
    "#8c564b", "#e377c2", "#7f7f7f", "#bcbd22", "#17becf",
}


def _load_tool():
    spec = importlib.util.spec_from_file_location("eval_monitor_telemetry", TOOL_PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules["eval_monitor_telemetry"] = mod
    spec.loader.exec_module(mod)
    return mod


T = _load_tool()


def _telemetry() -> dict:
    return json.loads(TELEMETRY_PATH.read_text(encoding="utf-8"))


def _results() -> dict:
    return json.loads(RESULTS_PATH.read_text(encoding="utf-8"))


def test_check_cli_reports_no_drift() -> None:
    assert T.main(["--check"]) == 0


def test_committed_artifacts_match_fresh_rebuild_byte_for_byte() -> None:
    tel = T.build_telemetry()
    res = T.build_results(tel)
    svg = T.render_chart_svg(tel)
    assert TELEMETRY_PATH.read_text(encoding="utf-8") == T.serialize_json(tel)
    assert RESULTS_PATH.read_text(encoding="utf-8") == T.serialize_json(res)
    assert CHART_PATH.read_text(encoding="utf-8") == svg


def test_double_build_is_byte_identical() -> None:
    a = json.dumps(T.build_telemetry(), sort_keys=True)
    b = json.dumps(T.build_telemetry(), sort_keys=True)
    assert hashlib.sha256(a.encode()).hexdigest() == hashlib.sha256(b.encode()).hexdigest()


def test_embedded_site_json_matches_committed_telemetry() -> None:
    html = SITE_HTML.read_text(encoding="utf-8")
    m = T.SCRIPT_TAG_RE.search(html)
    assert m is not None, "missing #ems-telemetry script tag"
    embedded = json.loads(m.group(2))
    assert embedded == _telemetry()


def test_no_wall_clock_random_or_network_imports() -> None:
    src = TOOL_PATH.read_text(encoding="utf-8")
    for banned in ("import time", "import socket", "import urllib", "import requests", "datetime.now", "import random"):
        assert banned not in src, banned


def test_results_declares_matching_study_slug_and_hashes() -> None:
    res = _results()
    tel = _telemetry()
    assert res["study"] == "eval-monitor-studio"
    assert (REPO / "site" / f"{res['study']}.html").is_file()
    assert res["telemetry_sha256"] == tel["telemetry_sha256"]
    assert res["config_sha256"] == tel["config_sha256"]


def test_all_themes_scenarios_metrics_and_meme_cards_present() -> None:
    tel = _telemetry()
    assert {t["id"] for t in tel["themes"]} == REQUIRED_THEMES
    assert set(tel["scenario_order"]) == REQUIRED_SCENARIOS
    assert set(tel["scenarios"]) == REQUIRED_SCENARIOS
    assert set(tel["metric_order"]) == REQUIRED_METRICS

    for sc_id, sc in tel["scenarios"].items():
        metrics = {m["id"]: m for m in sc["metrics"]}
        assert set(metrics) == REQUIRED_METRICS, sc_id
        assert len(sc["suites"]) == 6, sc_id
        assert len(sc["trace_stream"]) == 6, sc_id
        assert set(sc["meme_cards"]) == REQUIRED_MEME_CARDS, sc_id
        for m in metrics.values():
            assert len(m["sparkline"]) == 8, (sc_id, m["id"])
            assert m["status"] in {"ok", "warn", "crit"}, (sc_id, m["id"])
            assert (REPO / "site" / m["cs_href"]).is_file(), (sc_id, m["cs_href"])
        for suite in sc["suites"]:
            assert (REPO / "site" / suite["cs_href"]).is_file(), (sc_id, suite["cs_href"])
        for inc in sc["incidents"]:
            assert (REPO / "site" / inc["cs_href"]).is_file(), (sc_id, inc["cs_href"])


def test_fault_scenarios_shift_target_metrics_realistically() -> None:
    sc = _telemetry()["scenarios"]

    def mval(scenario: str, metric: str) -> float:
        for m in sc[scenario]["metrics"]:
            if m["id"] == metric:
                return float(m["value"])
        raise KeyError((scenario, metric))

    # Healthy baseline is clean across all gates
    assert sc["healthy"]["summary"]["active_incidents"] == 0
    assert sc["healthy"]["summary"]["severity"] == "nominal"
    assert mval("healthy", "hallucination_rate") <= 2.5
    assert mval("healthy", "guardrail_recall") >= 95.0
    assert mval("healthy", "mcp_tool_safety") >= 99.0
    assert mval("healthy", "jepa_latent_drift") <= 0.120
    assert mval("healthy", "swarm_stall_health") >= 97.0
    assert mval("healthy", "latency_p95_ms") <= 450.0
    assert mval("healthy", "kv_vram_headroom_pct") >= 25.0
    assert mval("healthy", "token_efficiency_pct") >= 80.0

    # Fault injections trigger realistic directional shifts
    assert mval("hallucination_spike", "hallucination_rate") > mval("healthy", "hallucination_rate") * 5
    assert mval("prompt_injection_wave", "guardrail_recall") < 85.0
    assert mval("prompt_injection_wave", "mcp_tool_safety") < 90.0
    assert mval("jepa_drift", "jepa_latent_drift") > 0.280
    assert mval("swarm_loop", "swarm_stall_health") < 60.0
    assert mval("swarm_loop", "latency_p95_ms") > 1200.0
    assert mval("swarm_loop", "kv_vram_headroom_pct") < 12.0
    assert mval("swarm_loop", "token_efficiency_pct") < 50.0
    assert sc["swarm_loop"]["summary"]["composite_score"] < sc["healthy"]["summary"]["composite_score"]
    assert sc["swarm_loop"]["meme_cards"]["stonks"]["direction"] == "down"
    assert sc["healthy"]["meme_cards"]["stonks"]["direction"] == "up"


def test_chart_svg_passes_accessibility_and_obsidian_palette_checks() -> None:
    raw = CHART_PATH.read_text(encoding="utf-8")
    ET.fromstring(raw)
    hexes = {h.lower() for h in re.findall(r"#[0-9a-fA-F]{6}\b", raw)}
    assert "<title>" in raw
    assert "<desc>" in raw
    assert 'role="img"' in raw
    assert "aria-label=" in raw
    assert "<text" in raw
    assert "#ffffff" not in hexes
    assert not (hexes & TAB10), sorted(hexes & TAB10)


def test_studio_files_have_zero_cdn_and_zero_privacy_or_secret_leaks() -> None:
    targets = [TOOL_PATH, TELEMETRY_PATH, RESULTS_PATH, CHART_PATH, SITE_HTML, SITE_CSS, SITE_JS]
    banned_tokens = (
        r"\b" + "c" + "wu" + r"\b",
        "glass" + "thorn",
        "law" + "suit",
        "pro" + "bate",
        "z" + "work",
        "/home/" + "jona" + "thon",
        "king" + "boo",
        "koo" + "pa",
        "bow" + "ser",
        "lui" + "gi",
        "ma" + "rio",
        "wind" + "toad",
        "fire" + "toad",
        "earth" + "toad",
        "shy" + "guy",
        r"\b" + "th" + "or" + r"\b",
        "tail" + "32dd06",
        r"\.ts\." + "net",
        "donkey" + "kong",
        "pai" + "ton",
        r"\b" + "ee" + "oc" + r"\b",
    )
    banned_re = re.compile("(?:" + "|".join(banned_tokens) + ")", re.IGNORECASE)
    cdn_re = re.compile(r"""(?:src|href)\s*=\s*["']https?://(?!jonathonhendersonphd\.com|schema\.org)""", re.I)

    for path in targets:
        text = path.read_text(encoding="utf-8")
        assert not banned_re.search(text), f"banned token in {path.name}"
        if path in {SITE_HTML, SITE_CSS, SITE_JS}:
            assert not cdn_re.search(text), f"external CDN ref in {path.name}"
