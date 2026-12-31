"""Wave 85 pins — eval cost estimator widget (site/eval-cost-estimator.html,
schema l3-portfolio/eval-cost-estimator/v1).

The estimator core lives INSIDE the shipped HTML (single self-contained file,
offline, zero CDN) as ``<script id="eval-cost-core">``. These pins extract that
block, write it plus a tiny driver to tmp_path, and drive it under node — the
SAME code the browser runs, so there is no mirror to drift (w2210 roi-calculator
/ wave-52 tradeoff convention). One harness subprocess serves all scenarios.

Anchors hand-computed from the disclosed laws (core header comment):
  A (2000 items, 1700 tok, 3 judge calls, 1700 tok/call, $3.0/$0.6 per Mtok):
      gen  = 2000*1700          = 3.4e6 tok -> $10.20
      judge= 2000*3*1700        = 10.2e6 tok -> $6.12
      total = $16.32 | judge share = 6.12/16.32 = 0.375
      per item = 0.00816 | per 1k = 8.16
  C (no judge: judgeCalls 0):   gen  = 500*1000 = 5e5 -> $1.00, judge $0.00,
      share 0.0, per item 0.002, per 1k 2.0
  D (100k items, 2000 tok, 2 calls, 800 tok, $0.50/$0.25):
      gen  = 2e8 tok -> $100.00 | judge = 1.6e8 tok -> $40.00
      total = $140.00 | share = 2/7 | per item 0.0014 | per 1k 1.4
  B (datasetSize 0): every token, cost, share and per-item field is 0.
  Capacity (budget $50, A's tokens+rates): cost/item = 0.00816 ->
      floor(50/0.00816) = 6127; cost(6127) = 49.99632 <= 50 < cost(6128) = 50.00448.
  Unbounded (cost/item = 0): items = null, totalCostUsdAtItems = null.
"""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
HTML = REPO / "site" / "eval-cost-estimator.html"
SITEMAP = REPO / "site" / "sitemap.xml"

EXPECTED_SCHEMA = "l3-portfolio/eval-cost-estimator/v1"
EXPECTED_BLOCKS = {"eval-cost-core", "eval-cost-ui"}
EXPECTED_EXPORTS = ["estimateRunCost", "itemsWithinBudget", "schema"]
EXPECTED_CITATIONS = ["https://slancha.ai/llm-eval-cost"]

_FORMULAS = [
    "generation_tokens = dataset_size × avg_tokens_per_item",
    "generation_cost_usd = generation_tokens / 1,000,000 × model_rate_usd_per_mtok",
    "judge_tokens = dataset_size × judge_calls_per_item × judge_tokens_per_call",
    "judge_cost_usd = judge_tokens / 1,000,000 × judge_rate_usd_per_mtok",
    "total_cost_usd = generation_cost_usd + judge_cost_usd",
    "judge_share_of_total = judge_cost_usd / total_cost_usd",
    "cost_per_item_usd = total_cost_usd / dataset_size",
    "cost_per_1k_items_usd = cost_per_item_usd × 1,000",
    "items_within_budget = floor(budget_usd / cost_per_item_usd)",
]

_BLOCK_RX = re.compile(r'^<script id="([a-z0-9-]+)">\n(.*?)\n</script>', re.M | re.S)


def _blocks(html: str) -> dict:
    return {m.group(1): m.group(2) for m in _BLOCK_RX.finditer(html)}


# One harness run -> one JSON blob with every scenario + fail-closed probe.
HARNESS = r"""
const core = require(process.argv[2]);
function cap(name, fn) {
  try { return {ok: true, v: fn()}; }
  catch (e) {
    return {ok: false, err: ((e && e.constructor) ? e.constructor.name : "Error") + ": " + e.message};
  }
}
const A = {datasetSize: 2000, avgTokensPerItem: 1700, judgeCallsPerItem: 3,
           judgeTokensPerCall: 1700, modelRateUsdPerMtok: 3.0, judgeRateUsdPerMtok: 0.6};
const CAP = {budgetUsd: 50, avgTokensPerItem: 1700, judgeCallsPerItem: 3,
             judgeTokensPerCall: 1700, modelRateUsdPerMtok: 3.0, judgeRateUsdPerMtok: 0.6};
const out = {};
out.exports = cap("exports", () => Object.keys(core).sort());
out.schema = cap("schema", () => core.schema);
out.result_schema = cap("result_schema", () => core.estimateRunCost(A).schema);
out.a_2000x3 = cap("a_2000x3", () => core.estimateRunCost(A));
out.c_no_judge = cap("c_no_judge", () => core.estimateRunCost(
  {datasetSize: 500, avgTokensPerItem: 1000, judgeCallsPerItem: 0, judgeTokensPerCall: 500,
   modelRateUsdPerMtok: 2.0, judgeRateUsdPerMtok: 1.0}));
out.d_100k = cap("d_100k", () => core.estimateRunCost(
  {datasetSize: 100000, avgTokensPerItem: 2000, judgeCallsPerItem: 2, judgeTokensPerCall: 800,
   modelRateUsdPerMtok: 0.5, judgeRateUsdPerMtok: 0.25}));
out.b_zero_dataset = cap("b_zero_dataset", () => core.estimateRunCost(
  {datasetSize: 0, avgTokensPerItem: 1700, judgeCallsPerItem: 3, judgeTokensPerCall: 1700,
   modelRateUsdPerMtok: 3.0, judgeRateUsdPerMtok: 0.6}));
out.mono_dataset = cap("mono_dataset", () =>
  [100, 200, 400].map(n => core.estimateRunCost(Object.assign({}, A, {datasetSize: n})).totalCostUsd));
out.mono_tokens = cap("mono_tokens", () =>
  [500, 1000, 2000].map(t => core.estimateRunCost(Object.assign({}, A, {avgTokensPerItem: t})).totalCostUsd));
out.mono_judge_calls = cap("mono_judge_calls", () =>
  [0, 1, 3].map(c => core.estimateRunCost(Object.assign({}, A, {judgeCallsPerItem: c})).totalCostUsd));
out.mono_model_rate = cap("mono_model_rate", () =>
  [1, 2, 3].map(r => core.estimateRunCost(Object.assign({}, A, {modelRateUsdPerMtok: r})).totalCostUsd));
out.mono_judge_rate = cap("mono_judge_rate", () =>
  [0.25, 0.5, 1.0].map(r => core.estimateRunCost(Object.assign({}, A, {judgeRateUsdPerMtok: r})).totalCostUsd));
out.cap_50 = cap("cap_50", () => core.itemsWithinBudget(CAP));
out.cap_roundtrip_lo = cap("cap_roundtrip_lo", () => core.estimateRunCost(
  Object.assign({}, A, {datasetSize: out.cap_50.ok ? out.cap_50.v.items : 0})).totalCostUsd);
out.cap_roundtrip_hi = cap("cap_roundtrip_hi", () => core.estimateRunCost(
  Object.assign({}, A, {datasetSize: (out.cap_50.ok ? out.cap_50.v.items : 0) + 1})).totalCostUsd);
out.cap_unbounded = cap("cap_unbounded", () => core.itemsWithinBudget(
  {budgetUsd: 50, avgTokensPerItem: 0, judgeCallsPerItem: 0, judgeTokensPerCall: 0,
   modelRateUsdPerMtok: 3.0, judgeRateUsdPerMtok: 0.6}));
out.bad_tokens = cap("bad_tokens", () =>
  core.estimateRunCost(Object.assign({}, A, {avgTokensPerItem: "1700"})));
out.bad_negative_dataset = cap("bad_negative_dataset", () =>
  core.estimateRunCost(Object.assign({}, A, {datasetSize: -5})));
out.bad_nan = cap("bad_nan", () =>
  core.estimateRunCost(Object.assign({}, A, {judgeCallsPerItem: NaN})));
out.bad_infinity = cap("bad_infinity", () =>
  core.estimateRunCost(Object.assign({}, A, {modelRateUsdPerMtok: Infinity})));
out.bad_negative_rate = cap("bad_negative_rate", () =>
  core.estimateRunCost(Object.assign({}, A, {judgeRateUsdPerMtok: -0.6})));
out.bad_missing_field = cap("bad_missing_field", () => core.estimateRunCost({}));
out.bad_non_object = cap("bad_non_object", () => core.estimateRunCost(42));
out.bad_budget = cap("bad_budget", () =>
  core.itemsWithinBudget(Object.assign({}, CAP, {budgetUsd: -1})));
console.log(JSON.stringify(out));
"""


def _run_core(tmp) -> dict:
    html = HTML.read_text(encoding="utf-8")
    core = _blocks(html)["eval-cost-core"]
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
    return _run_core(tmp_path_factory.mktemp("eval_cost_core"))


@pytest.fixture(scope="module")
def html() -> str:
    return HTML.read_text(encoding="utf-8")


def val(results: dict, key: str):
    assert results[key]["ok"], f"{key} raised: {results[key]['err']}"
    return results[key]["v"]


def approx(a, b, tol=1e-9):
    return abs(a - b) <= tol


# --------------------------------------------------------------------- L1
def test_l1_surface_and_schema_law(results, html):
    assert set(_blocks(html)) == EXPECTED_BLOCKS
    assert val(results, "exports") == EXPECTED_EXPORTS
    assert val(results, "schema") == EXPECTED_SCHEMA
    assert val(results, "result_schema") == EXPECTED_SCHEMA


# --------------------------------------------------------------------- L2
def test_l2_self_contained_offline_and_dual_export_law(html):
    # Zero runtime network: no remote script, no remote stylesheet, no <img>.
    assert "<script src=" not in html
    assert '<link rel="stylesheet"' not in html
    assert "<img" not in html
    core = _blocks(html)["eval-cost-core"]
    assert 'typeof module === "object" && module.exports' in core
    assert 'typeof globalThis !== "undefined" ? globalThis : this' in core
    assert "<noscript>" in html


# --------------------------------------------------------------------- L3
def test_l3_hand_computed_cost_anchor(results):
    r = val(results, "a_2000x3")
    assert r["generationTokens"] == 3_400_000
    assert approx(r["generationCostUsd"], 10.2)
    assert r["judgeTokens"] == 10_200_000
    assert approx(r["judgeCostUsd"], 6.12)
    assert approx(r["totalCostUsd"], 16.32)
    assert approx(r["judgeShareOfTotal"], 0.375)
    assert approx(r["costPerItemUsd"], 0.00816)
    assert approx(r["costPer1kItemsUsd"], 8.16)


def test_l4_no_judge_and_large_scale_anchors(results):
    c = val(results, "c_no_judge")
    assert c["generationTokens"] == 500_000
    assert approx(c["generationCostUsd"], 1.0)
    assert c["judgeTokens"] == 0
    assert approx(c["judgeCostUsd"], 0.0)
    assert approx(c["totalCostUsd"], 1.0)
    assert c["judgeShareOfTotal"] == 0.0
    assert approx(c["costPerItemUsd"], 0.002)
    assert approx(c["costPer1kItemsUsd"], 2.0)

    d = val(results, "d_100k")
    assert d["generationTokens"] == 200_000_000
    assert approx(d["generationCostUsd"], 100.0)
    assert d["judgeTokens"] == 160_000_000
    assert approx(d["judgeCostUsd"], 40.0)
    assert approx(d["totalCostUsd"], 140.0)
    assert approx(d["judgeShareOfTotal"], 2.0 / 7.0)
    assert approx(d["costPerItemUsd"], 0.0014)
    assert approx(d["costPer1kItemsUsd"], 1.4)


# --------------------------------------------------------------------- L5
def test_l5_zero_dataset_guard_law(results):
    b = val(results, "b_zero_dataset")
    assert b["generationTokens"] == 0
    assert b["judgeTokens"] == 0
    assert approx(b["totalCostUsd"], 0.0)
    assert b["judgeShareOfTotal"] == 0.0
    assert b["costPerItemUsd"] == 0.0
    assert b["costPer1kItemsUsd"] == 0.0


def test_l6_monotonicity_law(results):
    for key in ("mono_dataset", "mono_tokens", "mono_judge_calls",
                "mono_model_rate", "mono_judge_rate"):
        xs = val(results, key)
        assert all(a < b for a, b in zip(xs, xs[1:])), f"{key} not strictly increasing: {xs}"


# --------------------------------------------------------------------- L7
def test_l7_budget_capacity_law(results):
    cap = val(results, "cap_50")
    assert cap["schema"] == EXPECTED_SCHEMA
    assert cap["items"] == 6127
    assert approx(cap["costPerItemUsd"], 0.00816)
    # Round-trip: the capacity must fit the budget, and one more item must not.
    assert val(results, "cap_roundtrip_lo") <= 50.0
    assert val(results, "cap_roundtrip_hi") > 50.0


def test_l8_unbounded_capacity_law(results):
    u = val(results, "cap_unbounded")
    assert u["costPerItemUsd"] == 0.0
    assert u["items"] is None
    assert u["totalCostUsdAtItems"] is None


# --------------------------------------------------------------------- L9
@pytest.mark.parametrize(
    "key",
    ["bad_tokens", "bad_negative_dataset", "bad_nan", "bad_infinity",
     "bad_negative_rate", "bad_missing_field", "bad_non_object", "bad_budget"],
)
def test_l9_fail_closed_law(results, key):
    entry = results[key]
    assert not entry["ok"], f"{key} should have thrown"
    assert entry["err"].startswith("TypeError:"), entry["err"]


# --------------------------------------------------------------------- L10
def test_l10_determinism_law(tmp_path_factory):
    first = _run_core(tmp_path_factory.mktemp("eval_cost_a"))
    second = _run_core(tmp_path_factory.mktemp("eval_cost_b"))
    assert json.dumps(first, sort_keys=True) == json.dumps(second, sort_keys=True)


# --------------------------------------------------------------------- L11
def test_l11_ui_wiring_law(html):
    ui = _blocks(html)["eval-cost-ui"]
    ids = set(re.findall(r'"(ece-[a-z0-9-]+)"', ui))
    assert ids, "no ece-* ids referenced from the UI block"
    defined = set(re.findall(r'id="(ece-[a-z0-9-]+)"', html))
    missing = ids - defined
    assert not missing, f"UI references undefined ids: {sorted(missing)}"
    # Every number the UI paints must come from the core, not local math:
    assert "core.estimateRunCost(" in ui
    assert "core.itemsWithinBudget(" in ui
    assert 'role="status"' in html and 'aria-live="polite"' in html


# --------------------------------------------------------------------- L12
def test_l12_formula_disclosure_law(html):
    for formula in _FORMULAS:
        assert formula in html, f"undisclosed formula: {formula!r}"


# --------------------------------------------------------------------- L13
def test_l13_meta_law(html):
    assert '<link rel="canonical" href="https://jonathonhendersonphd.com/eval-cost-estimator.html"' in html
    assert '<meta property="og:title"' in html
    assert '<meta property="og:description"' in html
    assert '<meta name="twitter:card" content="summary">' in html
    m = re.search(
        r'<script type="application/ld\+json">\n(.*?)\n</script>', html, re.S
    )
    assert m, "JSON-LD block not found"
    doc = json.loads(m.group(1))
    assert doc["@type"] == "WebApplication"
    assert doc["name"] == "Eval Cost Estimator"


# --------------------------------------------------------------------- L14
def test_l14_sitemap_law():
    sm = SITEMAP.read_text(encoding="utf-8")
    assert "https://jonathonhendersonphd.com/eval-cost-estimator.html" in sm


# --------------------------------------------------------------------- L15
@pytest.mark.parametrize("url", EXPECTED_CITATIONS)
def test_l15_provenance_law(html, url):
    assert url in html, f"provenance citation missing: {url!r}"
