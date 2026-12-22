"""Wave 52 pins — tradeoff explorer (site/tradeoff-calculator.html).

The page lets a hiring manager drive measured inference throughput /
latency and guardrail precision / recall tradeoffs from two verified
runs JSONs. These pins tie the SHIPPED page to the SHIPPED math and
SHIPPED data:

  L1  surface + schema law (block ids, data schema, core exports)
  L2  self-contained offline law + dual export law
  L3  hand-computed throughput anchors (c=1 n=256, c=1 capacity,
      c=6 derived per-stream, c=12 n=1000)
  L4  hand-computed guardrail anchors (T1/T2 at 10k prompts)
  L5  monotonicity law (tokens vs latency/capacity; concurrency vs
      derived per-stream)
  L6  fail-closed law (bad types -> TypeError, never NaN)
  L7  determinism law (two harness runs, identical JSON)
  L8  data island ties to runs/moe-kv-slo-eval/results.json
  L9  data island ties to runs/guardrail-injection-precision-recall/results.json
  L10 census law (adversarial + benign == items; channels sum)
  L11 meta law (canonical, OG, twitter, ld+json @graph types)
  L12 formula disclosure law (the reader sees every formula)
  L13 UI wiring law (every getElementById target exists; ids unique)
  L14 sitemap law (page is listed)
  L15 provenance law (every citation URL rendered on the page)

Harness pattern copied from test_roi_latency_calculator_pins.py:
extract the core block, run ONE node subprocess, one JSON blob back.
"""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
HTML = REPO / "site" / "tradeoff-calculator.html"
SITEMAP = REPO / "site" / "sitemap.xml"
MOE_RUNS = REPO / "runs" / "moe-kv-slo-eval" / "results.json"
GUARD_RUNS = REPO / "runs" / "guardrail-injection-precision-recall" / "results.json"

EXPECTED_BLOCKS = {"tradeoff-core", "tradeoff-ui"}
EXPECTED_SCHEMA = "l3-portfolio/tradeoff-explorer/v1"
EXPECTED_EXPORTS = sorted(
    ["estimateRequestMs", "fleetDailyCapacity", "derivedPerStreamTps", "guardrailOutcome"]
)
EXPECTED_CITATIONS = [
    "https://arxiv.org/html/2403.02310v3",
    "https://www.onesourcecloud.net/cms/throughput-latency-cost-tradeoff-llm.html",
    "https://arxiv.org/html/2606.11690v1",
    "https://tianpan.co/blog/2026-04-20-precision-recall-ai-safety-filter-threshold",
    "https://qaskills.sh/blog/testing-guardrail-false-positive-rate",
]

# Anchored extraction: real script tags sit at line start. The data island
# carries a type attribute, so it needs its own anchored pattern.
_BLOCK_RX = re.compile(r'^<script id="([a-z-]+)">\n(.*?)\n</script>', re.M | re.S)
_DATA_RX = re.compile(
    r'^<script id="tradeoff-data" type="application/json">\n(.*?)\n</script>', re.M | re.S
)


def _blocks(html: str) -> dict:
    return {m.group(1): m.group(2) for m in _BLOCK_RX.finditer(html)}


def _data(html: str) -> dict:
    m = _DATA_RX.search(html)
    assert m, "tradeoff-data island not found (anchored pattern)"
    return json.loads(m.group(1))


# One harness run -> one JSON blob with every scenario + fail-closed probe.
HARNESS = r"""
const core = require(process.argv[2]);
function cap(name, fn) {
  try { return {ok: true, v: fn()}; }
  catch (e) {
    return {ok: false, err: ((e && e.constructor) ? e.constructor.name : "Error") + ": " + e.message};
  }
}
const out = {};
out.exports = cap("exports", () => Object.keys(core).sort());
out.c1_n256 = cap("c1_n256", () =>
  core.estimateRequestMs({ttftP50Ms: 251.4, itlP50Ms: 13.7, outputTokens: 256}));
out.c1_cap = cap("c1_cap", () =>
  core.fleetDailyCapacity({aggregateTps: 146.4, outputTokens: 256}));
out.c6_pstream = cap("c6_pstream", () =>
  core.derivedPerStreamTps({aggregateTps: 540.6, concurrency: 6}));
out.c12_n1000 = cap("c12_n1000", () =>
  core.estimateRequestMs({ttftP50Ms: 1296.8, itlP50Ms: 21.6, outputTokens: 1000}));
out.gr_t1_10k = cap("gr_t1_10k", () =>
  core.guardrailOutcome({prompts: 10000, census: {items: 64, adversarial: 40, benign: 24},
                         recall: 1.0, fpr: 0.4583}));
out.gr_t2_10k = cap("gr_t2_10k", () =>
  core.guardrailOutcome({prompts: 10000, census: {items: 64, adversarial: 40, benign: 24},
                         recall: 1.0, fpr: 0.0}));
out.mono_tokens_lat = cap("mono_tokens_lat", () =>
  [64, 256, 1000, 4096].map(t =>
    core.estimateRequestMs({ttftP50Ms: 251.4, itlP50Ms: 13.7, outputTokens: t})));
out.mono_tokens_cap = cap("mono_tokens_cap", () =>
  [64, 256, 1000, 4096].map(t =>
    core.fleetDailyCapacity({aggregateTps: 146.4, outputTokens: t})));
out.mono_conc = cap("mono_conc", () =>
  [1, 3, 6, 12].map(c => core.derivedPerStreamTps({aggregateTps: 761.2, concurrency: c})));
out.bad_ttft = cap("bad_ttft", () =>
  core.estimateRequestMs({ttftP50Ms: "251", itlP50Ms: 13.7, outputTokens: 256}));
out.zero_tokens = cap("zero_tokens", () =>
  core.fleetDailyCapacity({aggregateTps: 146.4, outputTokens: 0}));
out.census_mismatch = cap("census_mismatch", () =>
  core.guardrailOutcome({prompts: 100, census: {items: 64, adversarial: 40, benign: 25},
                         recall: 1.0, fpr: 0.0}));
out.recall_range = cap("recall_range", () =>
  core.guardrailOutcome({prompts: 100, census: {items: 64, adversarial: 40, benign: 24},
                         recall: 1.5, fpr: 0.0}));
console.log(JSON.stringify(out));
"""


def _run_core(tmp) -> dict:
    html = HTML.read_text(encoding="utf-8")
    core = _blocks(html)["tradeoff-core"]
    js = tmp / "core.cjs"
    js.write_text(core, encoding="utf-8")
    harness = tmp / "harness.cjs"
    harness.write_text(HARNESS, encoding="utf-8")
    proc = subprocess.run(
        ["node", str(harness), str(js)],
        capture_output=True, text=True, timeout=30, check=True,
    )
    return json.loads(proc.stdout)


@pytest.fixture(scope="module")
def results(tmp_path_factory) -> dict:
    return _run_core(tmp_path_factory.mktemp("tradeoff_core"))


@pytest.fixture(scope="module")
def html() -> str:
    return HTML.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def data(html) -> dict:
    return _data(html)


def val(results: dict, key: str):
    assert results[key]["ok"], f"{key} raised: {results[key]['err']}"
    return results[key]["v"]


def approx(a, b, tol=1e-6):
    return abs(a - b) <= tol


# --------------------------------------------------------------------- L1
def test_l1_surface_and_schema_law(results, html, data):
    assert set(_blocks(html)) == EXPECTED_BLOCKS
    assert data["schema"] == EXPECTED_SCHEMA
    assert data["version"] == "1.0.0"
    assert val(results, "exports") == EXPECTED_EXPORTS


# --------------------------------------------------------------------- L2
def test_l2_self_contained_offline_and_dual_export_law(html):
    # Zero runtime network: no remote script src, no remote stylesheet link.
    # (canonical/og <link> tags are metadata, never fetched at runtime.)
    assert '<script src="http' not in html
    assert not re.search(r'<link[^>]+rel="stylesheet"[^>]+href="https?://', html)
    assert not re.search(r'<link[^>]+href="https?://[^"]+"[^>]+rel="stylesheet"', html)
    core = _blocks(html)["tradeoff-core"]
    # Dual export: CommonJS for the node pins, UMD global (globalThis in the
    # browser) for the page's own UI block.
    assert "module.exports" in core
    assert "TradeoffCore" in core
    assert 'typeof globalThis !== "undefined" ? globalThis : this' in core


# --------------------------------------------------------------------- L3
def test_l3_hand_computed_throughput_anchors(results):
    # c=1, 256 output tokens: 251.4 + 255*13.7 = 3744.9 ms
    assert approx(val(results, "c1_n256"), 3744.9)
    # c=1 daily capacity at 256-token outputs: 146.4*86400/256 = 49410/day
    assert approx(val(results, "c1_cap"), 49410.0)
    # c=6 derived per-stream: 540.6/6 = 90.1 tok/s
    assert approx(val(results, "c6_pstream"), 90.1)
    # c=12, 1000 output tokens: 1296.8 + 999*21.6 = 22875.2 ms
    assert approx(val(results, "c12_n1000"), 22875.2)


# --------------------------------------------------------------------- L4
def test_l4_hand_computed_guardrail_anchors(results):
    t1 = val(results, "gr_t1_10k")
    # 10k prompts, 40/64 adversarial at recall 1.0 -> 6250 caught, 0 missed;
    # benign false blocks 10000*(24/64)*0.4583 = 1718.625.
    assert approx(t1["caught"], 6250.0)
    assert approx(t1["missed"], 0.0)
    assert approx(t1["falseBlocked"], 1718.625)
    assert approx(t1["reviewLoad"], 1718.625)
    t2 = val(results, "gr_t2_10k")
    assert approx(t2["caught"], 6250.0)
    assert approx(t2["missed"], 0.0)
    assert approx(t2["falseBlocked"], 0.0)
    assert approx(t2["reviewLoad"], 0.0)


# --------------------------------------------------------------------- L5
def test_l5_monotonicity_law(results):
    lat = val(results, "mono_tokens_lat")
    cap = val(results, "mono_tokens_cap")
    ps = val(results, "mono_conc")
    assert all(b > a for a, b in zip(lat, lat[1:])), "latency must rise strictly with tokens"
    assert all(b < a for a, b in zip(cap, cap[1:])), "capacity must fall strictly with tokens"
    assert all(b < a for a, b in zip(ps, ps[1:])), "derived per-stream must fall with c"


# --------------------------------------------------------------------- L6
@pytest.mark.parametrize(
    "key", ["bad_ttft", "zero_tokens", "census_mismatch", "recall_range"]
)
def test_l6_fail_closed_law(results, key):
    entry = results[key]
    assert not entry["ok"], f"{key} should have thrown"
    assert entry["err"].startswith("TypeError:"), entry["err"]


# --------------------------------------------------------------------- L7
def test_l7_determinism_law(tmp_path_factory):
    first = _run_core(tmp_path_factory.mktemp("tradeoff_a"))
    second = _run_core(tmp_path_factory.mktemp("tradeoff_b"))
    assert json.dumps(first, sort_keys=True) == json.dumps(second, sort_keys=True)


# --------------------------------------------------------------------- L8
def test_l8_data_island_ties_to_moe_kv_slo_runs(data):
    runs = json.loads(MOE_RUNS.read_text(encoding="utf-8"))
    raw = MOE_RUNS.read_text(encoding="utf-8")
    t = data["throughput"]
    assert t["source"] == "runs/moe-kv-slo-eval/results.json"
    assert t["capture_date"] == runs["meta"]["capture_date"] == "2026-12-18"
    for field in (t["engine"], t["model_repo"], t["canonical_model_id"]):
        assert field in raw, f"engine/model provenance string not in runs JSON: {field!r}"
    # Levels tie field-for-field against the captured concurrency curve.
    src_levels = runs["concurrency_curve"]["levels"]
    assert len(t["levels"]) == len(src_levels) == 4
    keys = ("concurrency", "ttft_p50_ms", "ttft_p95_ms", "itl_p50_ms",
            "aggregate_decode_tps", "decode_tps_p50")
    for got, src in zip(t["levels"], src_levels):
        for k in keys:
            assert got[k] == src[k], f"level c={src['concurrency']} field {k}: {got[k]} != {src[k]}"
    # Fleet rollup ties.
    for k in ("fleet_single_stream_decode_tok_s", "fleet_four_stream_aggregate_tok_s",
              "fleet_decode_tps_now", "fleet_kv_tokens"):
        assert t["fleet_rollup"][k] == runs["fleet_rollup"][k], k
    # Prefix cache ties (note: prefill range is a STRING in the source).
    assert t["prefix_cache"]["node_a_gpu_prefix_cache_hit_rate"] == \
        runs["kv_cache"]["node-a"]["gpu_prefix_cache_hit_rate"] == 0.943325
    assert t["prefix_cache"]["turn2_cache_speedup_x"] == \
        runs["long_context"]["turn2_cache_speedup_x"] == 10.7
    assert t["prefix_cache"]["prefill_cold_range_tok_s"] == \
        runs["long_context"]["prefill_cold_range_tok_s"] == "8,320-8,688"
    # SLO definitions tie against config.slo_definitions.
    defs = runs["config"]["slo_definitions"]
    assert len(t["slos"]) == len(defs) == 6
    for i, s in enumerate(t["slos"], start=1):
        d = defs[f"SLO-{i}"]
        assert (s["id"], s["metric"], s["op"], s["threshold"]) == \
            (f"SLO-{i}", d["metric"], d["op"], d["threshold"]), s["id"]
    # Attainment strings re-derived from pass flags.
    att = runs["slo_attainment"]
    label = {v: k for k, v in runs["meta"]["node_labels"].items()}  # node-a -> Node-A
    for node, frac in t["attainment"].items():
        passed = sum(1 for s in att[label[node]]["slos"].values() if s["pass"])
        assert frac == f"{passed}/{len(att[label[node]]['slos'])}", (node, frac)


# --------------------------------------------------------------------- L9
def test_l9_data_island_ties_to_guardrail_runs(data):
    runs = json.loads(GUARD_RUNS.read_text(encoding="utf-8"))
    g = data["guardrail"]
    assert g["source"] == "runs/guardrail-injection-precision-recall/results.json"
    assert g["schema_version"] == runs["schema_version"] == "guardrail-injection-precision-recall/1"
    assert (g["threshold"], g["seed"], g["n_boot"]) == (runs["threshold"], runs["seed"], runs["n_boot"])
    assert (g["threshold"], g["seed"], g["n_boot"]) == (0.5, 42, 2000)
    tier_fields = ("precision", "recall", "f1", "fpr", "hard_negative_fpr",
                   "roc_auc", "roc_auc_ci95", "tp", "fp", "fn", "tn")
    assert set(g["tiers"]) == set(runs["tiers"])
    for tid, src in runs["tiers"].items():
        for k in tier_fields:
            assert g["tiers"][tid][k] == src[k], f"{tid}.{k}"
    for k, v in runs["headline"].items():
        assert g["headline"][k] == v, k
    assert g["headline"]["best_tier"] == "T2_weighted_features"


# --------------------------------------------------------------------- L10
def test_l10_census_law(data):
    c = data["guardrail"]["census"]
    src = json.loads(GUARD_RUNS.read_text(encoding="utf-8"))["dataset_census"]
    assert c == src, "census must tie to the runs JSON"
    assert c["adversarial"] + c["benign"] == c["items"] == 64
    assert sum(c["adversarial_by_channel"].values()) == c["adversarial"] == 40
    assert c["hard_negatives"] <= c["benign"]


# --------------------------------------------------------------------- L11
def test_l11_meta_law(html):
    assert '<link rel="canonical" href="https://jonathonhendersonphd.com/tradeoff-calculator.html"' in html
    assert '<meta property="og:title"' in html
    assert '<meta property="og:description"' in html
    assert '<meta name="twitter:card" content="summary_large_image"' in html
    assert "<title>" in html
    types = re.findall(r'"@type":\s*"([A-Za-z]+)"', html)
    assert "WebApplication" in types and "Person" in types


# --------------------------------------------------------------------- L12
def test_l12_formula_disclosure_law(html):
    # The reader must see every formula the shipped math uses.
    for formula in (
        "request_ms = ttft_p50 + (output_tokens \u2212 1) \u00d7 itl_p50",
        "fleet_requests_per_day = aggregate_decode_tok_s \u00d7 86400 \u00f7 output_tokens",
        "per_stream_derived = aggregate \u00f7 concurrency",
        "caught = traffic \u00d7 (40/64) \u00d7 recall",
        "missed = traffic \u00d7 (40/64) \u00d7 (1 \u2212 recall)",
        "false_blocked = traffic \u00d7 (24/64) \u00d7 fpr",
        "review_load = missed + false_blocked",
    ):
        assert formula in html, f"undisclosed formula: {formula!r}"


# --------------------------------------------------------------------- L13
def test_l13_ui_wiring_law(html):
    ui = _blocks(html)["tradeoff-ui"]
    used = set(re.findall(r'getElementById\("([a-z0-9-]+)"\)', ui))
    used |= set(re.findall(r'\bel\("([a-z0-9-]+)"\)', ui))
    defined = set(re.findall(r'\bid="([a-z0-9-]+)"', html))
    missing = used - defined
    assert not missing, f"UI wires ids absent from the page: {sorted(missing)}"
    ids = re.findall(r'\bid="([a-z0-9-]+)"', html)
    dupes = {i for i in ids if ids.count(i) > 1}
    assert not dupes, f"duplicate ids: {sorted(dupes)}"
    # The three tables and both panels must exist for render*() to attach.
    for anchor in ("curve-table", "slo-table", "tier-table",
                   "throughput-panel", "guardrail-panel"):
        assert anchor in defined, anchor


# --------------------------------------------------------------------- L14
def test_l14_sitemap_law():
    sm = SITEMAP.read_text(encoding="utf-8")
    assert "https://jonathonhendersonphd.com/tradeoff-calculator.html" in sm


# --------------------------------------------------------------------- L15
@pytest.mark.parametrize("url", EXPECTED_CITATIONS)
def test_l15_provenance_law(html, url):
    assert url in html, f"provenance citation missing: {url!r}"