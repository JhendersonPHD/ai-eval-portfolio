"""Wave 261 pins — audit-sprint ROI calculator (scripts/audit_sprint_roi.js).

Laws pinned here:
  L1  module surface: loads under node CJS, exports the exact API surface,
      browser globalThis shim present, offline (no fetch/import in source),
      schema + semver version law.
  L2  tier tie law: TIERS prices/labels/billing match site/audit-sprint.html
      ($2,500 Starter / $5,500 Production / $1,500/mo Retainer) and the
      audit.html estimator formula string still exists (retrace trigger).
  L3  math law: monthlyEscapedDefects == round(runs*30*rate/100) (the
      audit.html monthlyFaults formula), savedDefects/savedUsd rounding law.
  L4  hand-computed example + determinism: production tier over 12 months
      at defaults -> gross 216000, net 210500, roiMultiple 39.27,
      paybackDays 10, breakeven 458.33; two runs byte-identical.
  L5  fail-closed law: non-finite/negative/out-of-range/unknown-key/
      unknown-tier/array/string inputs all throw TypeError.
  L6  billing law: flat tiers ignore horizon; retainer = price*months;
      zero savings -> paybackDays 999 sentinel (audit.html-traced).
  L7  recommendTier law: highest netSavingsUsd wins (defaults -> starter),
      allEstimates covers every tier exactly once.
  L8  source law: module carries >=2 live source URLs (scrolltest 30-100x
      rule, fieldpie 10x rule), the schema id, module.exports AND
      globalThis exports.
"""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
MODULE = REPO / "scripts" / "audit_sprint_roi.js"
SPRINT_PAGE = REPO / "site" / "audit-sprint.html"
AUDIT_PAGE = REPO / "site" / "audit.html"

EXPECTED_API = {
    "SCHEMA", "VERSION", "TIERS", "DEFAULTS", "PAYBACK_NO_SAVINGS_DAYS",
    "normalizeInputs", "findTier", "monthlyEscapedDefects",
    "monthlySavedDefects", "monthlySavedUsd", "tierCostUsd", "estimateRoi",
    "recommendTier",
}


def run_node(expr: str):
    """Evaluate a JS expression against the module under node; return parsed JSON."""
    script = (
        "var m = require(%s);"
        "process.stdout.write(JSON.stringify((function(){return (%s);})()));"
        % (json.dumps(str(MODULE)), expr)
    )
    proc = subprocess.run(
        ["node", "-e", script], cwd=REPO, capture_output=True, text=True, timeout=60
    )
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout)


def run_node_raw(expr: str) -> str:
    """Evaluate with try/catch; return 'NO_THROW' or 'Ctor: message'."""
    script = (
        "var m = require(%s); var out;"
        "try { out = 'NO_THROW: ' + JSON.stringify((function(){return (%s);})()); }"
        "catch (e) { out = (e && e.constructor ? e.constructor.name : typeof e) + ': ' + e.message; }"
        "process.stdout.write(out);" % (json.dumps(str(MODULE)), expr)
    )
    proc = subprocess.run(
        ["node", "-e", script], cwd=REPO, capture_output=True, text=True, timeout=60
    )
    assert proc.returncode == 0, proc.stderr
    return proc.stdout


SOURCE = MODULE.read_text(encoding="utf-8")


# --------------------------------------------------------------------- L1
def test_l1_module_surface_and_offline_law():
    assert MODULE.exists()
    surface = run_node("Object.keys(m).sort()")
    assert set(surface) == EXPECTED_API
    assert run_node("m.SCHEMA") == "l3-portfolio/audit-sprint-roi/v1"
    assert re.fullmatch(r"\d+\.\d+\.\d+", run_node("m.VERSION"))
    # browser globalThis shim (the module must work inlined on a page)
    assert "globalThis.AuditSprintROI" in SOURCE
    assert "module.exports" in SOURCE
    # offline law: zero dependencies, no network, no DOM
    assert "fetch(" not in SOURCE
    assert "document." not in SOURCE
    assert not re.search(r"\brequire\(", SOURCE)
    assert "import " not in SOURCE
    # deterministic frozen defaults
    defaults = run_node("m.DEFAULTS")
    assert defaults == {
        "runsPerDay": 2500, "escapeRatePct": 5, "costPerEscapeUsd": 6,
        "catchRatePct": 80, "horizonMonths": 12,
    }


# --------------------------------------------------------------------- L2
def test_l2_tier_tie_to_audit_sprint_page():
    html = SPRINT_PAGE.read_text(encoding="utf-8")
    tiers = run_node("m.TIERS")
    assert [t["id"] for t in tiers] == ["starter", "production", "retainer"]
    assert tiers[0]["priceUsd"] == 2500 and tiers[0]["billing"] == "flat"
    assert tiers[1]["priceUsd"] == 5500 and tiers[1]["billing"] == "flat"
    assert tiers[2]["priceUsd"] == 1500 and tiers[2]["billing"] == "monthly"
    # labels + prices live on the page (page escapes & as &amp;)
    for needle in (
        "Starter Audit", "$2,500",
        "Production Agent &amp; MCP Audit", "$5,500",
        "Continuous Eval Retainer", "$1,500",
    ):
        assert needle in html, needle
    # the estimator formula this module traces to still exists in audit.html
    audit = AUDIT_PAGE.read_text(encoding="utf-8")
    assert "Math.round(runs*30*(rate/100))" in audit
    assert "999" in audit


# --------------------------------------------------------------------- L3
def test_l3_math_law_matches_audit_html_estimator():
    est = run_node("m.estimateRoi('production', null)")
    # defaults: 2500 runs/day, 5% escape rate
    assert est["monthlyEscapedDefects"] == 3750 == round(2500 * 30 * 5 / 100)
    assert est["monthlySavedDefects"] == 3000 == round(3750 * 80 / 100)
    assert est["monthlySavedUsd"] == 18000 == round(3000 * 6)
    # non-default scaling stays on the same law
    est2 = run_node(
        "m.estimateRoi('starter', {runsPerDay: 10000, escapeRatePct: 2.5,"
        " costPerEscapeUsd: 12, catchRatePct: 50, horizonMonths: 6})"
    )
    assert est2["monthlyEscapedDefects"] == 7500
    assert est2["monthlySavedDefects"] == 3750
    assert est2["monthlySavedUsd"] == 45000


# --------------------------------------------------------------------- L4
def test_l4_hand_computed_example_and_determinism():
    est = run_node("m.estimateRoi('production', null)")
    assert est["grossSavingsUsd"] == 216000  # 18000 * 12
    assert est["netSavingsUsd"] == 210500    # 216000 - 5500
    assert est["roiMultiple"] == 39.27       # round2(216000/5500)
    assert est["paybackDays"] == 10          # ceil(5500/18000*30) = ceil(9.17)
    assert est["breakevenMonthlySavedUsd"] == 458.33
    a = run_node("JSON.stringify(m.estimateRoi('retainer', null))")
    # determinism: same call twice -> byte-identical JSON
    c = run_node("JSON.stringify(m.estimateRoi('retainer', null))")
    assert a == c
    starter = run_node("m.estimateRoi('starter', null)")
    assert starter["paybackDays"] == 5   # ceil(2500/18000*30) = ceil(4.17)
    assert starter["roiMultiple"] == 86.4


# --------------------------------------------------------------------- L5
@pytest.mark.parametrize(
    "expr",
    [
        "m.estimateRoi('production', {runsPerDay: NaN})",
        "m.estimateRoi('production', {escapeRatePct: -1})",
        "m.estimateRoi('production', {costPerEscapeUsd: 'six'})",
        "m.estimateRoi('production', {catchRatePct: 101})",
        "m.estimateRoi('production', {horizonMonths: 0})",
        "m.estimateRoi('production', {horizonMonths: 2.5})",
        "m.estimateRoi('production', ['starter'])",
        "m.estimateRoi('production', {nope: 1})",
        "m.estimateRoi('enterprise', null)",
        "m.estimateRoi('production', 'production')",
        "m.findTier(null)",
        "m.tierCostUsd('retainer', 0)",
    ],
)
def test_l5_fail_closed_law(expr):
    out = run_node_raw(expr)
    assert out.startswith("TypeError:"), out


# --------------------------------------------------------------------- L6
def test_l6_billing_and_sentinel_law():
    retainer = run_node("m.estimateRoi('retainer', {horizonMonths: 6})")
    assert retainer["tierCostUsd"] == 9000       # 1500 * 6
    starter = run_node("m.estimateRoi('starter', {horizonMonths: 6})")
    assert starter["tierCostUsd"] == 2500        # flat ignores horizon
    production = run_node("m.estimateRoi('production', {horizonMonths: 6})")
    assert production["tierCostUsd"] == 5500
    zero = run_node("m.estimateRoi('production', {costPerEscapeUsd: 0})")
    assert zero["monthlySavedUsd"] == 0
    assert zero["paybackDays"] == 999            # audit.html-traced sentinel
    assert run_node("m.PAYBACK_NO_SAVINGS_DAYS") == 999


# --------------------------------------------------------------------- L7
def test_l7_recommend_tier_law():
    rec = run_node("m.recommendTier(null)")
    # defaults: starter net 213500 > production 210500 > retainer 198000
    assert rec["recommendedTierId"] == "starter"
    assert rec["netSavingsUsd"] == 213500
    ids = [e["tierId"] for e in rec["allEstimates"]]
    assert sorted(ids) == ["production", "retainer", "starter"]
    assert len(ids) == len(set(ids)) == 3
    # zero-savings world: cheapest tier still wins (least negative net)
    rec0 = run_node("m.recommendTier({costPerEscapeUsd: 0})")
    assert rec0["recommendedTierId"] == "starter"
    # heavy retainer horizon flips the ranking to a flat tier
    rec1 = run_node(
        "m.recommendTier({runsPerDay: 500, escapeRatePct: 1, costPerEscapeUsd: 2,"
        " catchRatePct: 90, horizonMonths: 36})"
    )
    assert rec1["recommendedTierId"] in ("starter", "production")


# --------------------------------------------------------------------- L8
def test_l8_source_law():
    for url in (
        "https://scrolltest.com/shift-left-vs-shift-right-testing-modern-qa-strategy/",
        "https://www.fieldpie.com/blog/quality-inspection-in-manufacturing/",
    ):
        assert url in SOURCE, url
    assert "l3-portfolio/audit-sprint-roi/v1" in SOURCE
    assert "site/audit-sprint.html" in SOURCE
    assert "audit.html" in SOURCE
    assert "30" in SOURCE and "100" in SOURCE  # the cost-multiplier range is cited