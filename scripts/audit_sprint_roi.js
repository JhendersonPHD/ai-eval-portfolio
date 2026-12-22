/* ===========================================================================
   audit_sprint_roi.js — defect-escape savings vs audit-tier ROI calculator.
   Schema: l3-portfolio/audit-sprint-roi/v1 (W261, 2026-12-21)

   Standalone + offline: zero dependencies, no DOM, no network. Loads under
   node (CommonJS require -> module.exports) AND browser (globalThis shim),
   so the site can inline it later without a build step.

   Fail-closed law (fleet-wide discipline): malformed input throws TypeError;
   unknown tier ids throw; unknown override keys throw.

   Math traced to committed sources:
   - monthlyEscapedDefects = round(runsPerDay * 30 * escapeRatePct / 100)
     mirrors the audit.html "Silent-Failure Cost & Payback Estimator"
     (its monthlyFaults uses the identical formula with defaults
     2500 runs/day, 5% rate).
   - Tier prices traced to site/audit-sprint.html:
     Starter Audit $2,500 flat (72h) / Production Agent & MCP Audit $5,500
     flat (5 business days) / Continuous Eval Retainer $1,500 per month.
   - paybackDays sentinel 999 when nothing is saved: traced to audit.html.

   Cost-multiplier sources (live search, 2026-12-21, search_hub web mode):
   - https://scrolltest.com/shift-left-vs-shift-right-testing-modern-qa-strategy/
     ("a defect found in production costs between thirty and one hundred
     times more to fix")
   - https://www.fieldpie.com/blog/quality-inspection-in-manufacturing/
     ("defects caught early cost 10x less to fix downstream")
   =========================================================================== */
'use strict';

var AUDIT_SPRINT_ROI_VERSION = '1.0.0';
var AUDIT_SPRINT_ROI_SCHEMA = 'l3-portfolio/audit-sprint-roi/v1';

var TIERS = [
  { id: 'starter', label: 'Starter Audit', priceUsd: 2500, billing: 'flat', durationDays: 3 },
  { id: 'production', label: 'Production Agent & MCP Audit', priceUsd: 5500, billing: 'flat', durationDays: 5 },
  { id: 'retainer', label: 'Continuous Eval Retainer', priceUsd: 1500, billing: 'monthly', durationDays: 30 }
];

var DEFAULTS = Object.freeze({
  runsPerDay: 2500,        // audit.html estimator default
  escapeRatePct: 5,        // audit.html estimator default
  costPerEscapeUsd: 6,     // audit.html estimator default
  catchRatePct: 80,        // fraction of escapes the audit catches before production
  horizonMonths: 12        // ROI horizon for flat tiers / retainer months
});

var PAYBACK_NO_SAVINGS_DAYS = 999; // audit.html sentinel

var INPUT_KEYS = Object.keys(DEFAULTS);

function assertFiniteNumber(name, v) {
  if (typeof v !== 'number' || !isFinite(v)) {
    throw new TypeError(name + ' must be a finite number, got ' + JSON.stringify(v));
  }
}

function assertRange(name, v, lo, hi) {
  assertFiniteNumber(name, v);
  if (v < lo || v > hi) {
    throw new TypeError(name + ' must be within [' + lo + ', ' + hi + '], got ' + v);
  }
}

function normalizeInputs(overrides) {
  var merged = {};
  var i, k;
  for (i = 0; i < INPUT_KEYS.length; i += 1) {
    k = INPUT_KEYS[i];
    merged[k] = DEFAULTS[k];
  }
  if (overrides !== undefined && overrides !== null) {
    if (typeof overrides !== 'object' || Array.isArray(overrides)) {
      throw new TypeError('overrides must be an object, got ' + JSON.stringify(overrides));
    }
    var keys = Object.keys(overrides);
    for (i = 0; i < keys.length; i += 1) {
      if (INPUT_KEYS.indexOf(keys[i]) === -1) {
        throw new TypeError('unknown override key: ' + keys[i]);
      }
      merged[keys[i]] = overrides[keys[i]];
    }
  }
  assertRange('runsPerDay', merged.runsPerDay, 0, Number.MAX_SAFE_INTEGER);
  assertRange('escapeRatePct', merged.escapeRatePct, 0, 100);
  assertRange('costPerEscapeUsd', merged.costPerEscapeUsd, 0, Number.MAX_SAFE_INTEGER);
  assertRange('catchRatePct', merged.catchRatePct, 0, 100);
  assertFiniteNumber('horizonMonths', merged.horizonMonths);
  if (!Number.isInteger(merged.horizonMonths) || merged.horizonMonths < 1) {
    throw new TypeError('horizonMonths must be an integer >= 1, got ' + merged.horizonMonths);
  }
  return Object.freeze(merged);
}

function findTier(tierId) {
  for (var i = 0; i < TIERS.length; i += 1) {
    if (TIERS[i].id === tierId) return TIERS[i];
  }
  throw new TypeError('unknown tier id: ' + JSON.stringify(tierId));
}

function monthlyEscapedDefects(inputs) {
  // Same formula as the audit.html estimator's monthlyFaults.
  return Math.round(inputs.runsPerDay * 30 * (inputs.escapeRatePct / 100));
}

function monthlySavedDefects(inputs) {
  return Math.round(monthlyEscapedDefects(inputs) * (inputs.catchRatePct / 100));
}

function monthlySavedUsd(inputs) {
  return Math.round(monthlySavedDefects(inputs) * inputs.costPerEscapeUsd);
}

function tierCostUsd(tierId, horizonMonths) {
  var tier = findTier(tierId);
  if (tier.billing === 'flat') return tier.priceUsd; // flat ignores horizon (law)
  assertFiniteNumber('horizonMonths', horizonMonths);
  if (!Number.isInteger(horizonMonths) || horizonMonths < 1) {
    throw new TypeError('horizonMonths must be an integer >= 1, got ' + horizonMonths);
  }
  return tier.priceUsd * horizonMonths; // monthly billing
}

function round2(v) {
  return Math.round(v * 100) / 100;
}

function estimateRoi(tierId, overrides) {
  var inputs = normalizeInputs(overrides);
  var tier = findTier(tierId);
  var escaped = monthlyEscapedDefects(inputs);
  var savedDefects = monthlySavedDefects(inputs);
  var savedUsd = monthlySavedUsd(inputs);
  var cost = tierCostUsd(tierId, inputs.horizonMonths);
  var gross = savedUsd * inputs.horizonMonths;
  var net = gross - cost;
  var paybackDays = savedUsd > 0
    ? Math.max(1, Math.ceil((cost / savedUsd) * 30))
    : PAYBACK_NO_SAVINGS_DAYS;
  return Object.freeze({
    schema: AUDIT_SPRINT_ROI_SCHEMA,
    version: AUDIT_SPRINT_ROI_VERSION,
    tierId: tier.id,
    tierLabel: tier.label,
    tierPriceUsd: tier.priceUsd,
    tierBilling: tier.billing,
    inputs: inputs,
    monthlyEscapedDefects: escaped,
    monthlySavedDefects: savedDefects,
    monthlySavedUsd: savedUsd,
    horizonMonths: inputs.horizonMonths,
    tierCostUsd: cost,
    grossSavingsUsd: gross,
    netSavingsUsd: net,
    roiMultiple: cost > 0 ? round2(gross / cost) : null,
    paybackDays: paybackDays,
    breakevenMonthlySavedUsd: round2(cost / inputs.horizonMonths)
  });
}

/* Highest net savings over the horizon wins; exact ties break toward the
   tier listed first in TIERS (stable order). */
function recommendTier(overrides) {
  var best = null;
  for (var i = 0; i < TIERS.length; i += 1) {
    var est = estimateRoi(TIERS[i].id, overrides);
    if (best === null || est.netSavingsUsd > best.netSavingsUsd) {
      best = est;
    }
  }
  return Object.freeze({
    schema: AUDIT_SPRINT_ROI_SCHEMA,
    recommendedTierId: best.tierId,
    recommendedTierLabel: best.tierLabel,
    netSavingsUsd: best.netSavingsUsd,
    allEstimates: Object.freeze(TIERS.map(function (t) {
      return estimateRoi(t.id, overrides);
    }))
  });
}

var AUDIT_SPRINT_ROI_API = {
  SCHEMA: AUDIT_SPRINT_ROI_SCHEMA,
  VERSION: AUDIT_SPRINT_ROI_VERSION,
  TIERS: TIERS,
  DEFAULTS: DEFAULTS,
  PAYBACK_NO_SAVINGS_DAYS: PAYBACK_NO_SAVINGS_DAYS,
  normalizeInputs: normalizeInputs,
  findTier: findTier,
  monthlyEscapedDefects: monthlyEscapedDefects,
  monthlySavedDefects: monthlySavedDefects,
  monthlySavedUsd: monthlySavedUsd,
  tierCostUsd: tierCostUsd,
  estimateRoi: estimateRoi,
  recommendTier: recommendTier
};

if (typeof module !== 'undefined' && module.exports) {
  module.exports = AUDIT_SPRINT_ROI_API;
}
if (typeof globalThis !== 'undefined') {
  globalThis.AuditSprintROI = AUDIT_SPRINT_ROI_API;
}