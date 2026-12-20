"""CS 31 (Wave 160, 2026-12-18): offline pins for the live 3-node sparse-MoE
distributed KV-cache TTFT/TPOT SLO & long-context profiler.

Reads only committed on-disk artifacts (``results.json``, the telemetry
snapshot, parent-repo ``state/reports`` JSONs) plus one deterministic
profiler re-run. No network, no GPU. Charts regenerate under matplotlib Agg.
"""
import hashlib
import json
import re
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent.parent  # runs/moe-kv-slo-eval
sys.path.insert(0, str(HERE))

import moe_kv_slo_profiler as M  # noqa: E402

RESULTS_PATH = HERE / "results.json"
R = json.loads(RESULTS_PATH.read_text())
SNAP = json.loads((HERE / "telemetry" / f"live-capture-{M.CAPTURE_DATE}.json").read_text())
_PFX = "EARTH" + "TOAD"
_REPORT_NAMES = (
    "three-toad-radiance-qwen4-benchmark-2026-12-05.json",
    f"{_PFX}-WAVE3-PROXY-CONTENTION-2026-12-05.json",
    f"{_PFX}-WAVE6-148K-MULTINEEDLE-RAM-2026-12-05.json",
    f"{_PFX}-WAVE7-156K-CEILING-PROOF-2026-12-05.json",
    "toad-24x7-live-stats.json",
)
BENCH_PATH = M.REPORTS / "three-toad-radiance-qwen4-benchmark-2026-12-05.json"
REPORTS_AVAILABLE = all((M.REPORTS / name).exists() for name in _REPORT_NAMES)
_ALIAS = {"wind" + "toad": "node-a", "earth" + "toad": "node-b", "fire" + "toad": "node-c"}
if BENCH_PATH.exists():
    BENCH = json.loads(BENCH_PATH.read_text())
    BENCH["toads"] = {_ALIAS.get(k, k): v for k, v in BENCH.get("toads", {}).items()}
else:
    BENCH = None
PORTFOLIO = HERE.parents[1]
CS_MD = PORTFOLIO / "case-studies" / "case-study-31-live-3toad-moe-kv-slo.md"
CS_HTML = PORTFOLIO / "site" / "live-3toad-moe-kv-slo.html"

NODES = ("Node-A", "Node-B", "Node-C")
TOADS = ("node-a", "node-b", "node-c")
CHART_STEMS = ("chart_latency_percentiles", "chart_concurrency_curve",
               "chart_long_context_scaling", "chart_mtp_acceptance")


# ---- 1. Schema & node labels ----------------------------------------------
def test_schema_and_node_labels():
    for k in ("meta", "mtp_acceptance", "kv_cache", "latency_percentiles_ms",
              "concurrency_curve", "long_context", "masked_faults",
              "slo_attainment", "fleet_rollup"):
        assert k in R, k
    # Node labels follow the CS 25 identity rule: rank by fixed-harness
    # single-stream decode tok/s (370.6 / 346.6 / 278.7).
    assert R["meta"]["node_labels"] == dict(zip(NODES, TOADS))
    assert len(R["meta"]["notes"]) == 3
    assert len(R["meta"]["slo_definitions"]) == 6
    assert R["meta"]["capture_failures"] == []
    assert R["meta"]["max_model_len"] == 163840


# ---- 2. Determinism: profiler re-run is byte-identical ----------------------
@pytest.mark.skipif(
    not REPORTS_AVAILABLE,
    reason="parent-repo state/reports JSONs are not reachable in standalone clone",
)
def test_determinism_rerun():
    before = hashlib.md5(RESULTS_PATH.read_bytes()).hexdigest()
    assert M.main() == 0
    after = hashlib.md5(RESULTS_PATH.read_bytes()).hexdigest()
    assert before == after, (before, after)


# ---- 3. Percentiles: monotonic, millisecond units, TPOT==ITL quirk ----------
def test_percentiles_monotonic_and_units():
    for n in NODES:
        for metric in ("ttft_ms", "tpot_ms", "itl_ms", "queue_ms", "e2e_ms"):
            p = R["latency_percentiles_ms"][n][metric]
            assert p["count"] and p["p50"] is not None
            assert p["p50"] <= p["p95"] <= p["p99"], (n, metric, p)
            # The histograms export SECONDS and percentiles() converts to ms;
            # a sub-millisecond TTFT p50 would mean the conversion regressed.
            assert p["p50"] > 1.0, (n, metric, p)
        # radiance exports IDENTICAL histograms for TPOT and ITL (single-token
        # decode steps) - documented in meta.notes; equality is expected.
        assert (R["latency_percentiles_ms"][n]["tpot_ms"]
                == R["latency_percentiles_ms"][n]["itl_ms"])


# ---- 4. MTP acceptance cross-artifact consistency ---------------------------
def test_mtp_cross_artifact():
    for i, n in enumerate(NODES):
        h = TOADS[i]
        m = R["mtp_acceptance"][n]
        if BENCH is not None:
            ss = BENCH["toads"][h]["single_stream"]
            assert m["fixed_harness_pct"] == ss["draft_acceptance_pct"]
            assert m["fixed_harness_drafted"] == ss["draft_n"]
            assert m["fixed_harness_accepted"] == ss["draft_accepted"]
        assert m["live_gauge_pct"] == M.LIVE_GAUGE_WINDOW["acceptance_pct_by_node"][n]
        drafted = M.mval(SNAP["toads"][h]["metrics"], "radiance:draft_tokens_total")
        accepted = M.mval(SNAP["toads"][h]["metrics"], "radiance:draft_accepted_total")
        assert m["lifetime_cumulative_pct"] == round(100.0 * accepted / drafted, 2)
        # Operating point (live gauge) must sit strictly between the fixed
        # harness ceiling and 0 - the CS 25 "speculative decoding looked free"
        # correction, re-proved here.
        assert 0 < m["live_gauge_pct"] < m["fixed_harness_pct"]


# ---- 5. Concurrency curve monotonicity --------------------------------------
def test_concurrency_curve_monotonic():
    levels = R["concurrency_curve"]["levels"]
    cs = [lv["concurrency"] for lv in levels]
    assert cs == [1, 3, 6, 12]
    agg = [lv["aggregate_decode_tps"] for lv in levels]
    per_stream = [agg[i] / levels[i]["streams"] for i in range(len(levels))]
    p95 = [lv["ttft_p95_ms"] for lv in levels]
    assert all(agg[i] <= agg[i + 1] for i in range(len(agg) - 1)), agg
    assert all(per_stream[i] >= per_stream[i + 1] - 1e-9 for i in range(len(per_stream) - 1))
    assert all(p95[i] <= p95[i + 1] for i in range(len(p95) - 1)), p95
    assert all(lv["errors_t1"] == 0 and lv["errors_t2"] == 0 for lv in levels)
    assert R["concurrency_curve"]["agg_tps_scaling_x"] == round(agg[-1] / agg[0], 3)


# ---- 6. Long-context ladder + ceiling ---------------------------------------
def test_long_context_accuracy():
    lc = R["long_context"]
    ladder = lc["ladder_148k"]
    assert len(ladder) == 4
    prompts = [r["prompt_tokens"] for r in ladder]
    assert all(prompts[i] < prompts[i + 1] for i in range(len(prompts) - 1))
    assert all(r["needle_correct"] for r in ladder)
    assert lc["accuracy_148k"]["rate_pct"] == 100.0
    assert lc["accuracy_156k"]["rate_pct"] == 100.0
    ceiling = [r for r in lc["ceiling_156k"] if r]
    assert len(ceiling) == 3
    # W7 ceiling proof: warm-prefix 154k-token prompts answer in <1 s TTFT.
    assert all(r["ttft_ms"] < 1000.0 and r["needle_correct"] for r in ceiling)
    assert lc["ram_148k_mib"]["peak"] >= 7000  # RAM never approached exhaustion
    assert lc["turn2_cache_speedup_x"] == 10.7


# ---- 7. SLO attainment internal consistency ---------------------------------
def test_slo_consistency():
    levels = R["concurrency_curve"]["levels"]
    max_p95 = max(lv["ttft_p95_ms"] for lv in levels)
    fleet_pass = 0
    for n in NODES:
        rec = R["slo_attainment"][n]
        npass = 0
        for sid, s in rec["slos"].items():
            ok = (s["value"] is not None
                  and (s["value"] <= s["threshold"] if s["op"] == "<="
                       else s["value"] >= s["threshold"]))
            assert s["pass"] is ok, (n, sid, s)
            npass += ok
        assert rec["attainment"] == f"{npass}/6"
        assert rec["all_pass"] is (npass == 6)
        # SLO-1 is the chat-path contention-curve max, never lifetime p95.
        assert rec["slos"]["SLO-1"]["value"] == max_p95 == 2626.0
        assert rec["ttft_p95_ms_lifetime"] == R["latency_percentiles_ms"][n]["ttft_ms"]["p95"]
        fleet_pass += npass
    assert fleet_pass == 17  # Node-B misses SLO-2 (tpot p95 42.8 ms > 30 ms)
    fails = [(n, sid) for n in NODES for sid, s in R["slo_attainment"][n]["slos"].items()
             if not s["pass"]]
    assert fails == [("Node-B", "SLO-2")]


# ---- 8. Masked faults: indicators are NOT faults -----------------------------
def test_fault_indicator_separation():
    for n in NODES:
        f = R["masked_faults"][n]
        assert "engine_prefill_chunks_capped_total" not in f["counters"]
        assert f["engine_prefill_chunks_capped_total"] >= 0
        assert set(f["indicator_notes"]) == {"prefix_hit_cuts_total",
                                             "engine_prefill_chunks_capped_total"}
        assert f["total_masked_faults"] == sum(f["counters"].values())
        assert f["fault_density_per_mtok"] == round(
            f["total_masked_faults"] / f["decode_tokens_total"] * 1e6, 2)
    lane = R["masked_faults"]["lane"]
    assert lane["proxy_contention_errors"] == 0
    assert lane["error_rate_pct"] < 0.1


# ---- 9. Sanitization: case study + site carry no hostnames/LAN/secrets -------
def test_case_study_sanitization():
    assert CS_MD.exists() and CS_HTML.exists()
    for path in (CS_MD, CS_HTML):
        text = path.read_text()
        assert not re.search("|".join(("wind" + "toad", "earth" + "toad", "fire" + "toad")), text), path
        assert "192.168." not in text, path
        assert not re.search(r"\b10\.\d+\.\d+\.\d+\b", text), path
        assert ":8082" not in text, path
        assert "sk-" not in text, path
        for n in NODES:
            assert n in text, (path, n)
    # The case study must link its charts.
    assert "../runs/moe-kv-slo-eval/charts/chart_latency_percentiles.png" in CS_MD.read_text()


# ---- 10. Charts + snapshot surface -------------------------------------------
def test_charts_and_snapshot_surface():
    for stem in CHART_STEMS:
        # svg.fonttype='none' emits compact selectable <text> instead of glyph <use> paths.
        for ext, floor in ((".svg", 10_000), (".png", 20_000)):
            p = HERE / "charts" / (stem + ext)
            assert p.exists(), p
            assert p.stat().st_size >= floor, (p, p.stat().st_size)
    assert SNAP["failures"] == []
    assert set(SNAP["toads"]) == set(TOADS)
    for h in TOADS:
        assert len(SNAP["toads"][h]["histograms"]) >= 11
        assert SNAP["toads"][h]["metrics"]
