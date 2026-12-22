"""Wave w2210-4 pins — recruiter-facing ROI & latency-savings calculator
(tools/roi_calculator.html, schema l3-portfolio/roi-latency-calc/v1).

The calculator core lives INSIDE the shipped HTML (single self-contained
file, offline, no CDN). These pins extract the ``<script id="roi-calc-core">``
block, write it to a temp file and drive it under node — the SAME code the
browser runs, so there is no mirror to drift. One harness subprocess serves
all scenarios (determinism re-runs it once); the whole file runs < 2 s.

Anchors are hand-computed from the documented formulas (core header comment):

    monthly cost = Mtok * ( 0.7 * ((1-h) + h*0.1) * $in + 0.3 * $out )
    p50 latency  = ( 2000 * ((1-h) + h*0.1) / prefillTokPerSec
                   + 500 / decodeTokPerSec ) * 1000  ms
    baseline     = frontier tier ($15/$75 per Mtok, 6000/70 tok/s) at h=0

  local-pool @ h=90 @ 100 Mtok:
    effInMult = 0.1 + 0.09 = 0.19
    opt  = 100 * (0.7*0.19*0.6 + 0.3*2.4) = 100 * 0.7998      = $79.98
    base = 100 * (0.7*1*15   + 0.3*75)    = 100 * 33          = $3,300.00
    sav  = 3220.02 · pct = 97.576363...% -> 97.58 · annual = 38,640.24
    baseLat = (2000/6000 + 500/70)*1000   = 7476.190476... -> 7476.19
    optLat  = (380/20000 + 500/220)*1000  = 2291.7272...    -> 2291.73
    delta   = 5184.4632...                -> 5184.46

  defaults (balanced @ h=50 @ 100 Mtok):
    effInMult = 0.55; opt = 100*(0.7*0.55*3 + 0.3*15) = $565.50
    sav = 2734.50 · pct = 82.8636...% -> 82.86 · annual = 32,814.00
    optLat = (1100/15000 + 500/140)*1000 = 3644.7619... -> 3644.76
    delta  = 7476.190476 - 3644.761905 = 3831.4285... -> 3831.43
"""
from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
HTML = REPO / "tools" / "roi_calculator.html"

EXPECTED_TIER_IDS = ["frontier", "balanced", "local-pool"]
EXPECTED_SCHEMA = "l3-portfolio/roi-latency-calc/v1"
EXPECTED_VERSION = "1.0.0"
EXPECTED_ESTIMATE_KEYS = sorted(
    [
        "tierId", "cacheHitPct", "monthlyTokensM", "baselineTierId",
        "baselineMonthlyUsd", "optimizedMonthlyUsd", "monthlySavingsUsd",
        "savingsPct", "annualSavingsUsd", "baselineLatencyMs",
        "optimizedLatencyMs", "latencyDeltaMs",
    ]
)

# Anchored extraction: real script tags sit at line start; the head comment's
# mention of roi-calc-core is mid-line and can never match.
_BLOCK_RX = re.compile(r'^<script id="([a-z-]+)">\n(.*?)\n</script>', re.M | re.S)


def _blocks(html: str) -> dict:
    """{script-id: inner-text} for top-level anchored script blocks."""
    return {m.group(1): m.group(2) for m in _BLOCK_RX.finditer(html)}

# One harness run -> one JSON blob with every scenario + fail-closed probe.
HARNESS = r"""
const m = require(process.env.ROI_CORE);
const out = {};
function cap(name, fn) {
  try { out[name] = { ok: true, v: fn() }; }
  catch (e) {
    out[name] = { ok: false, err: (e && e.constructor ? e.constructor.name : typeof e) + ': ' + (e && e.message) };
  }
}
const est = (tierId, h, vol) => m.estimate({ tierId, cacheHitPct: h, monthlyTokensM: vol });
cap('surface', () => ({
  version: m.VERSION,
  schema: m.SCHEMA,
  tierIds: m.TIERS.map((t) => t.id),
  baselineTierId: m.BASELINE_TIER_ID,
  cacheMult: m.CACHE_MULT,
  inputSharePct: m.INPUT_SHARE_PCT,
  request: m.DEFAULT_REQUEST,
  defaults: m.DEFAULTS,
  maxTokensM: m.MAX_TOKENS_M,
  estimateKeys: Object.keys(m.estimate(null)).sort(),
}));
cap('anchor_local90', () => est('local-pool', 90, 100));
cap('anchor_defaults', () => m.estimate(null));
cap('anchor_explicit', () => est('balanced', 50, 100));
cap('zero_cache_balanced', () => est('balanced', 0, 100));
cap('zero_cache_frontier', () => est('frontier', 0, 100));
cap('mono_savings', () => [0, 25, 50, 75, 100].map((h) => est('balanced', h, 100).monthlySavingsUsd));
cap('mono_latency', () => [0, 25, 50, 75, 100].map((h) => est('balanced', h, 100).optimizedLatencyMs));
cap('scale_2x', () => est('balanced', 50, 200).monthlySavingsUsd);
cap('lat_vol_indep', () => [est('balanced', 50, 100).optimizedLatencyMs, est('balanced', 50, 200).optimizedLatencyMs]);
cap('err_unknown_tier', () => est('nope', 50, 100));
cap('err_hit_over', () => est('balanced', 101, 100));
cap('err_hit_neg', () => est('balanced', -1, 100));
cap('err_vol_neg', () => est('balanced', 50, -5));
cap('err_vol_str', () => est('balanced', 50, 'lots'));
cap('err_vol_over', () => est('balanced', 50, 100001));
cap('null_is_default', () => m.estimate({ tierId: null, cacheHitPct: null, monthlyTokensM: null }));
console.log(JSON.stringify(out));
"""


def _run_core(tmp) -> dict:
    """Extract the shipped core block and run the harness once under node."""
    core_body = _blocks(HTML.read_text(encoding="utf-8"))["roi-calc-core"]
    core = tmp / "roi_calc_core_extracted.js"
    core.write_text(core_body, encoding="utf-8")
    env = dict(os.environ, ROI_CORE=str(core))
    proc = subprocess.run(
        ["node", "-e", HARNESS], capture_output=True, text=True, timeout=30, env=env
    )
    assert proc.returncode == 0, f"node harness failed:\n{proc.stderr}"
    return json.loads(proc.stdout)


@pytest.fixture(scope="module")
def results(tmp_path_factory) -> dict:
    return _run_core(tmp_path_factory.mktemp("roi_core"))


def val(results: dict, key: str):
    assert results[key]["ok"], f"{key} raised: {results[key]['err']}"
    return results[key]["v"]


# --------------------------------------------------------------------- L1
def test_l1_surface_and_schema_law(results):
    s = val(results, "surface")
    assert s["version"] == EXPECTED_VERSION
    assert s["schema"] == EXPECTED_SCHEMA
    assert s["tierIds"] == EXPECTED_TIER_IDS
    assert s["baselineTierId"] == "frontier"
    assert s["cacheMult"] == 0.1
    assert s["inputSharePct"] == 70
    assert s["request"] == {"inputTokens": 2000, "outputTokens": 500}
    assert s["defaults"] == {"tierId": "balanced", "cacheHitPct": 50, "monthlyTokensM": 100}
    assert s["maxTokensM"] == 100000
    assert s["estimateKeys"] == EXPECTED_ESTIMATE_KEYS


# --------------------------------------------------------------------- L2
def test_l2_self_contained_offline_law():
    html = HTML.read_text(encoding="utf-8")
    assert html.lstrip().startswith("<!DOCTYPE html>")
    # No external resource loads: only ../site/ relatives and #anchors.
    for ref in re.findall(r'(?:src|href)\s*=\s*"([^"]+)"', html):
        assert ref.startswith(("#", "../site/")), f"external resource load: {ref!r}"
    for forbidden in ("<script src", "<link rel=\"stylesheet\"", "@import",
                      "fetch(", "XMLHttpRequest", "cdn.", "googleapis"):
        assert forbidden not in html, f"offline law broken by {forbidden!r}"
    # Core block carries the dual-export guards (node CJS + browser global).
    core = _blocks(html)["roi-calc-core"]
    assert "'use strict';" in core
    assert "module.exports" in core and "globalThis.RoiLatencyCalc" in core


# --------------------------------------------------------------------- L3
def test_l3_hand_computed_anchor_local_pool(results):
    r = val(results, "anchor_local90")
    assert r["tierId"] == "local-pool" and r["cacheHitPct"] == 90 and r["monthlyTokensM"] == 100
    assert r["baselineTierId"] == "frontier"
    assert r["baselineMonthlyUsd"] == 3300.0
    assert r["optimizedMonthlyUsd"] == 79.98
    assert r["monthlySavingsUsd"] == 3220.02
    assert r["savingsPct"] == 97.58
    assert r["annualSavingsUsd"] == 38640.24
    assert r["baselineLatencyMs"] == 7476.19
    assert r["optimizedLatencyMs"] == 2291.73
    assert r["latencyDeltaMs"] == 5184.46


# --------------------------------------------------------------------- L4
def test_l4_defaults_and_zero_cache_law(results):
    d = val(results, "anchor_defaults")
    e = val(results, "anchor_explicit")
    assert d == e, "null overrides must equal the explicit defaults"
    assert d["optimizedMonthlyUsd"] == 565.5
    assert d["monthlySavingsUsd"] == 2734.5
    assert d["savingsPct"] == 82.86
    assert d["annualSavingsUsd"] == 32814.0
    assert d["optimizedLatencyMs"] == 3644.76
    assert d["latencyDeltaMs"] == 3831.43
    # h=0 law: caching contributes nothing; cost = plain price sheet.
    z = val(results, "zero_cache_balanced")
    assert z["optimizedMonthlyUsd"] == 660.0
    assert z["monthlySavingsUsd"] == 2640.0
    assert z["savingsPct"] == 80.0
    assert z["optimizedLatencyMs"] == 3704.76
    assert z["latencyDeltaMs"] == 3771.43
    # frontier @ h=0 IS the baseline: zero savings, zero delta, identical rows.
    f = val(results, "zero_cache_frontier")
    assert f["optimizedMonthlyUsd"] == f["baselineMonthlyUsd"] == 3300.0
    assert f["monthlySavingsUsd"] == 0 and f["savingsPct"] == 0
    assert f["annualSavingsUsd"] == 0 and f["latencyDeltaMs"] == 0
    assert f["optimizedLatencyMs"] == f["baselineLatencyMs"] == 7476.19


# --------------------------------------------------------------------- L5
def test_l5_monotonicity_law(results):
    sav = val(results, "mono_savings")
    assert sav == [2640.0, 2687.25, 2734.5, 2781.75, 2829.0]
    assert all(b > a for a, b in zip(sav, sav[1:])), "savings must rise strictly with h"
    lat = val(results, "mono_latency")
    assert lat == [3704.76, 3674.76, 3644.76, 3614.76, 3584.76]
    assert all(b < a for a, b in zip(lat, lat[1:])), "p50 must fall strictly with h"


# --------------------------------------------------------------------- L6
def test_l6_scale_and_latency_independence_law(results):
    # Savings are linear in volume: 200 Mtok doubles the 100 Mtok savings.
    assert val(results, "scale_2x") == 5469.0
    # p50 latency is per-request: independent of monthly volume.
    assert val(results, "lat_vol_indep") == [3644.76, 3644.76]


# --------------------------------------------------------------------- L7
@pytest.mark.parametrize(
    "key",
    ["err_unknown_tier", "err_hit_over", "err_hit_neg", "err_vol_neg",
     "err_vol_str", "err_vol_over"],
)
def test_l7_fail_closed_law(results, key):
    entry = results[key]
    assert not entry["ok"], f"{key} should have thrown"
    assert entry["err"].startswith("TypeError:"), entry["err"]


def test_l7b_null_overrides_fall_back_to_defaults(results):
    r = val(results, "null_is_default")
    assert r["tierId"] == "balanced" and r["cacheHitPct"] == 50 and r["monthlyTokensM"] == 100


# --------------------------------------------------------------------- L8
def test_l8_determinism_law(tmp_path_factory):
    first = _run_core(tmp_path_factory.mktemp("roi_core_a"))
    second = _run_core(tmp_path_factory.mktemp("roi_core_b"))
    assert json.dumps(first, sort_keys=True) == json.dumps(second, sort_keys=True)


# --------------------------------------------------------------------- L9
def test_l9_ui_wiring_law():
    html = HTML.read_text(encoding="utf-8")
    ui = _blocks(html)["roi-calc-ui"]
    # Every getElementById target must exist as an id= in the markup.
    for el_id in set(re.findall(r"getElementById\('([^']+)'\)", ui)):
        assert f'id="{el_id}"' in html, f"UI references missing id {el_id!r}"
    # The tier selector markup must match the core's tier list exactly.
    radios = re.findall(r'<input type="radio" name="tier" value="([^"]+)"', html)
    assert radios == EXPECTED_TIER_IDS
    assert 'data-tier="balanced"' in html and "checked" in html  # default tier preselected
    assert html.count('class="tier-card') == 3


# --------------------------------------------------------------------- L10
def test_l10_provenance_law():
    src = HTML.read_text(encoding="utf-8")
    for cite in ("inference-roi-lab", "audit_sprint_roi.js", "landing.css",
                 EXPECTED_SCHEMA, "test_roi_latency_calculator_pins.py",
                 "$3.00 / $15.00", "0.1"):
        assert cite in src, f"provenance citation missing: {cite!r}"