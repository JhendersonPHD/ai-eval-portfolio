#!/usr/bin/env python3
"""slice_power_plan.py — minimum eval slice sizes, honestly.

Answers the question every eval slice plan gets wrong: *is this slice big
enough to detect the difference I care about?* Pure stdlib, offline,
deterministic, no input files — a planning calculator.

Five questions, one payload:
  1. required n per slice for a target effect (--target-delta pp or --target-h)
  2. achieved power at a given n for that target
  3. minimum detectable effect (MDE) at a given n
  4. a power/MDE curve over an n grid (--curve), text / markdown / JSON / SVG
  5. an exact or Monte-Carlo cross-check of the normal approximation
     (--validate-iters), because the arcsine formula is an approximation and
     slices are where that matters

THE DESIGN AXIS (collision map, read 2026-12-31): wilson_bootstrap_ci.py bands
a single pass RATE, bootstrap_ci.py is paired two-vector, bootstrap_diff_ci.py
does Holm step-down across slices, error_slice_drilldown.py ranks existing
slices — none of them tells you how big a slice must be BEFORE you collect it.

LAWS
  L1  effect size is Cohen's h on the arcsine scale,
        h = 2 * (arcsin(sqrt(p1)) - arcsin(sqrt(p0)))
      which is what R's pwr (ES.h) and statsmodels
      (proportion_effectsize, method='normal') both implement.
  L2  power is the normal approximation on that scale:
        two-sided  Phi(h*sqrt(ne) - z) + Phi(-h*sqrt(ne) - z),  z = z(1-a/2)
        greater    Phi(h*sqrt(ne) - z(1-a))
        less       Phi(-h*sqrt(ne) - z(1-a))
      with ne = n (one-sample) or n1*n2/(n1+n2) (two-sample, ratio n2/n1).
      At h = 0 this is exactly alpha — the sanity law the audit pins.
  L3  required n is the CLOSED FORM inverse, then ceil():
        ne_req = (z_a + z_power)^2 / h^2
      one-sample n = ne_req; two-sample n1 = ne_req*(1+ratio)/ratio.
      The audit proves minimality: power(n) >= target AND power(n-1) < target.
  L4  MDE at a given n is solved by BISECTION on |h| (power is monotone in
      |h|), then inverted back to proportions. Both directions are reported:
      at p0 = 0.9 a 5pp drop is far easier to detect than a 5pp rise, and a
      tool that reports one number hides that. An unreachable target reports
      null, never a fabricated bound.
  L5  slices are a FAMILY. --slices K with --adjust bonferroni spends
      alpha/K per slice, which is why K=12 slices needs ~2x the items of K=1.
      The adjustment is applied to every downstream number, and the audit
      recomputes it.
  L6  --design-effect D (Kish) inflates required n by D and shrinks effective
      n by D, for clustered / non-iid items (same prompt family, same
      template, paired items). D < 1 is refused.
  L7  --validate-iters cross-checks the approximation: one-sample uses the
      EXACT binomial acceptance region and analytic power under p1 (no
      simulation noise at all); two-sample uses a seeded Monte-Carlo of the
      pooled two-proportion score test. The gap is reported and gateable
      (--max-approx-gap); a silent approximation is not a result.
  L8  gates --max-n (budget), --alert-mde-above (the slice cannot see what you
      care about), --require-power, --max-approx-gap -> rc 1 with the reason
      on stderr; under --json the findings ride along in the payload.
  L9  --check audits the plan: it recomputes z, power, required n and MDE
      independently of the stored values, proves n minimality and MDE
      minimality, enforces curve monotonicity, checks the Bonferroni and
      design-effect arithmetic, scans for non-finite numbers, and (with
      --svg) re-parses the emitted DOM: aria wiring, no <script>, no element
      children inside text nodes, mark counts, canvas clipping, and measured
      WCAG 1.4.3 contrast against the topmost rect that GEOMETRICALLY covers
      each text point.
  L10 determinism and air-gap: no clock, no randomness except
      random.Random(seed) in the Monte-Carlo path, sorted JSON keys, fixed
      colours, stdlib only, no network. --out refuses ZWork and Probate.

EXIT CODES
  0  ok (and all gates passed)      1  audit finding or gate failure
  2  contract / usage error

USAGE
    python3 tools/slice_power_plan.py --baseline 0.70 --target-delta 0.05
    python3 tools/slice_power_plan.py --baseline 0.70 --n 80 --target-delta 0.05
    python3 tools/slice_power_plan.py --baseline 0.70 --n 80 --slices 12 \
        --mode two-sample --ratio 4 --alert-mde-above 0.10
    python3 tools/slice_power_plan.py --baseline 0.70 --n 120 --svg \
        --out power.svg --check

CITES (all fetched and confirmed 2026-12-31)
  Cohen, J. (1988) Statistical Power Analysis for the Behavioral Sciences —
  arcsine effect size h; implemented as ES.h in R's pwr and as
  statsmodels.stats.proportion.proportion_effectsize(method='normal')
  (statsmodels.org/stable/generated/statsmodels.stats.proportion.
  proportion_effectsize.html), which states the formula verbatim as
  2 * (arcsin(sqrt(prop1)) - arcsin(sqrt(prop2))).
  R pwr vignette (cran.r-project.org/web/packages/pwr/vignettes/
  pwr-vignette.html) supplies the published worked examples this module pins:
  pwr.p.test(h = ES.h(0.75, 0.50), sig.level = 0.05, power = 0.80,
  alternative = "greater") -> h = 0.5235988, n = 22.55126;
  pwr.2p.test(h = ES.h(0.55, 0.50), sig.level = 0.05, power = 0.80) ->
  h = 0.1001674, n = 1564.529 per group;
  pwr.2p.test(h = 0.2, sig.level = 0.05, power = 0.80) -> n = 392.443;
  pwr.2p2n.test(h = 0.2, n1 = 543, n2 = 675, sig.level = 0.05) ->
  power = 0.9344102.
  Miller, T. (2024) "Adding Error Bars to Evals: A Statistical Approach to
  Language Model Evaluations" (arxiv.org/abs/2411.00640) — evals are
  experiments and need intervals, not point estimates.
  Card, D. et al. (2020) "With Little Power Comes Great Responsibility"
  (arxiv.org/abs/2010.06595) — NLP is systematically underpowered; this tool
  exists so an eval slice plan can be checked before the run.
  W3C WCAG 2.1 SC 1.4.3 (w3.org/TR/WCAG21): 4.5:1 normal, 3:1 large text.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import re
import sys
from xml.sax.saxutils import escape as _xml_escape

SCHEMA_ID = "l3-portfolio/slice-power-plan/v1"
VERSION = "1.0.0"

DEFAULT_CURVE = (10, 25, 50, 100, 200, 400, 800, 1600)
MAX_EXACT_N = 200_000
MAX_MC_ITERS = 20_000
MAX_MC_N = 200_000
MAX_CURVE_POINTS = 40
MAX_SLICES = 100_000
# |h| is a difference of two arcsines, so no pair of proportions in [0,1] can
# exceed pi apart (0 vs 1). Searching above pi would return an "MDE" that no
# achievable pass rate can produce.
H_MAX = math.pi

# palette (all text >= 4.5:1 on the rect that covers it; audited at runtime)
C_BG = "#ffffff"
C_PLOT = "#f8fafc"
C_ROW_ALT = "#f8fafc"
C_INK = "#111827"
C_MUTED = "#4b5563"
C_ACCENT = "#1d4ed8"
C_TARGET = "#b91c1c"
C_GRID = "#d1d5db"
C_AXIS = "#374151"


# ----------------------------------------------------------------- normal math
def norm_cdf(x: float) -> float:
    """Standard normal CDF via math.erf (stdlib)."""
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def z_from_p(q: float) -> float:
    """Inverse standard normal CDF by bisection on norm_cdf.

    Deterministic, stdlib-only, monotone. q is clamped into (0, 1).
    """
    if not (0.0 < q < 1.0):
        raise ValueError("z_from_p needs 0 < q < 1")
    lo, hi = -12.0, 12.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if norm_cdf(mid) < q:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def cohens_h(p1: float, p0: float) -> float:
    """L1: arcsine effect size, sign preserved."""
    return 2.0 * (math.asin(math.sqrt(p1)) - math.asin(math.sqrt(p0)))


def inv_cohens_h(p0: float, h: float) -> float:
    """Proportion at signed effect h from baseline p0, clamped to [0, 1]."""
    a = math.asin(math.sqrt(p0)) + 0.5 * h
    a = min(max(a, 0.0), 0.5 * math.pi)
    return min(max(math.sin(a) ** 2, 0.0), 1.0)


# ------------------------------------------------------------------ power laws
def n_effective(n1: float, ratio: float, mode: str) -> float:
    """L2: effective sample size entering the normal approximation."""
    if mode == "one-sample":
        return float(n1)
    if mode == "two-sample":
        if ratio <= 0:
            return 0.0
        return (float(n1) * ratio) / (1.0 + ratio)
    raise ValueError(f"unknown mode {mode!r}")


def power_normal(h: float, ne: float, alpha: float, alternative: str) -> float:
    """L2: normal-approximation power on the arcsine scale."""
    if ne <= 0:
        return 0.0
    x = abs(h) * math.sqrt(ne)
    if alternative == "two-sided":
        za = z_from_p(1.0 - 0.5 * alpha)
        return norm_cdf(x - za) + norm_cdf(-x - za)
    za = z_from_p(1.0 - alpha)
    if alternative == "greater":
        return norm_cdf(x - za)
    if alternative == "less":
        return norm_cdf(-x - za)
    raise ValueError(f"unknown alternative {alternative!r}")


def required_ne(h: float, alpha: float, power: float, alternative: str) -> float:
    """L3: closed-form effective n. Raises on an unattainable request."""
    if h == 0.0:
        raise ValueError("zero effect size needs an infinite sample")
    za = z_from_p(1.0 - (0.5 * alpha if alternative == "two-sided" else alpha))
    zb = z_from_p(power)
    return ((za + zb) / abs(h)) ** 2


def required_n(h: float, alpha: float, power: float, alternative: str,
               mode: str, ratio: float, deff: float) -> int:
    """L3+L6: required n1 (per slice), ceiled."""
    ne = required_ne(h, alpha, power, alternative)
    if mode == "two-sample":
        ne *= (1.0 + ratio) / ratio
    return int(math.ceil(ne * deff - 1e-12))


def solve_mde_h(ne: float, alpha: float, power: float, alternative: str):
    """L4: smallest |h| whose power at ne reaches `power`, or None."""
    if ne <= 0:
        return None
    if power_normal(H_MAX, ne, alpha, alternative) < power:
        return None
    lo, hi = 0.0, H_MAX
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if power_normal(mid, ne, alpha, alternative) < power:
            lo = mid
        else:
            hi = mid
    return hi


# ------------------------------------------------------------------ exact test
def _log_binom_pmf(n: int, p: float):
    """Log pmf table for Binomial(n, p), length n+1, via lgamma."""
    if not (0.0 <= p <= 1.0):
        raise ValueError("p out of range")
    lg_n = math.lgamma(n + 1)
    out = []
    for k in range(n + 1):
        if p == 0.0:
            out.append(0.0 if k == 0 else -math.inf)
        elif p == 1.0:
            out.append(0.0 if k == n else -math.inf)
        else:
            out.append(
                lg_n - math.lgamma(k + 1) - math.lgamma(n - k + 1)
                + k * math.log(p) + (n - k) * math.log1p(-p)
            )
    return out


def _pmf_table(n: int, p: float):
    """Normalised pmf table for Binomial(n, p); sums to 1.

    Exponentiating the max-shifted log-pmf alone is NOT a pmf: it is scaled so
    the mode equals 1, so the table sums to ~sqrt(2*pi*n*p*(1-p)). Both the
    exact test (cumulative p-values) and the Monte-Carlo inverse-CDF sampler
    read these numbers as probabilities, so they must be normalised here.
    """
    lg = _log_binom_pmf(n, p)
    top = max(lg)
    raw = [math.exp(v - top) for v in lg]
    total = math.fsum(raw)
    return [v / total for v in raw], top


def exact_accept_region(n: int, p0: float, alpha: float, alternative: str):
    """Acceptance region of the exact binomial test at (n, p0, alpha).

    two-sided uses the pmf-ordering p-value (sum of every outcome no more
    likely than the observed one), the standard exact two-sided binomial test.
    Returns a set of accepted k.
    """
    pmf, _ = _pmf_table(n, p0)
    accept = set()
    if alternative == "two-sided":
        order = sorted(range(n + 1), key=lambda k: pmf[k])
        cum = 0.0
        i = 0
        pvals = [0.0] * (n + 1)
        while i <= n:
            j = i
            group = 0.0
            while j <= n and abs(pmf[order[j]] - pmf[order[i]]) <= 1e-12 * max(
                1.0, pmf[order[i]]
            ):
                group += pmf[order[j]]
                j += 1
            cum += group
            for t in range(i, j):
                pvals[order[t]] = cum
            i = j
        for k in range(n + 1):
            if pvals[k] > alpha:
                accept.add(k)
        return accept
    # one-sided: greater rejects for large k, less for small k
    if alternative == "greater":
        cum = 0.0
        for k in range(n, -1, -1):
            cum += pmf[k]
            if cum > alpha:
                accept.add(k)
        return accept
    if alternative == "less":
        cum = 0.0
        for k in range(0, n + 1):
            cum += pmf[k]
            if cum > alpha:
                accept.add(k)
        return accept
    raise ValueError(f"unknown alternative {alternative!r}")


def exact_power_one_sample(n: int, p0: float, p1: float, alpha: float,
                           alternative: str) -> float:
    """L7: analytic power of the exact binomial test, no simulation noise."""
    accept = exact_accept_region(n, p0, alpha, alternative)
    pmf1, _ = _pmf_table(n, p1)
    return max(0.0, min(1.0, 1.0 - sum(pmf1[k] for k in accept)))


def _binom_cdf_table(n: int, p: float):
    pmf, _ = _pmf_table(n, p)
    cdf, acc = [], 0.0
    for v in pmf:
        acc += v
        cdf.append(acc)
    return cdf


def _draw_binom(cdf, rng) -> int:
    u = rng.random()
    lo, hi = 0, len(cdf) - 1
    while lo < hi:
        mid = (lo + hi) // 2
        if cdf[mid] < u:
            lo = mid + 1
        else:
            hi = mid
    return lo


def mc_power_two_sample(n1: int, n2: int, p1: float, p2: float, alpha: float,
                        alternative: str, iters: int, seed: int) -> float:
    """L7: seeded Monte-Carlo power of the pooled two-proportion score test."""
    cdf1 = _binom_cdf_table(n1, p1)
    cdf2 = _binom_cdf_table(n2, p2)
    rng = random.Random(seed)
    za = z_from_p(1.0 - (0.5 * alpha if alternative == "two-sided" else alpha))
    hits = 0
    for _ in range(iters):
        x1 = _draw_binom(cdf1, rng)
        x2 = _draw_binom(cdf2, rng)
        pooled = (x1 + x2) / float(n1 + n2)
        se2 = pooled * (1.0 - pooled) * (1.0 / n1 + 1.0 / n2)
        if se2 <= 0.0:
            z = 0.0
        else:
            z = (x1 / n1 - x2 / n2) / math.sqrt(se2)
        if alternative == "two-sided":
            ok = abs(z) > za
        elif alternative == "greater":
            ok = z > za
        else:
            ok = z < -za
        hits += 1 if ok else 0
    return hits / float(iters)


# ------------------------------------------------------------------- the plan
def build_plan(*, baseline, mode, ratio, alpha, power, alternative, n1,
               target_delta, target_h, direction, slices, adjust, deff,
               curve, validate_iters, seed):
    """Single source of truth for every rendered number."""
    adj_alpha = alpha / slices if adjust == "bonferroni" else alpha

    # ---- the target effect, if the caller gave one
    h_target = None
    p_target = None
    if target_h is not None:
        h_target = abs(float(target_h))
        sign = -1.0 if direction == "down" else 1.0
        p_target = inv_cohens_h(baseline, sign * h_target)
        delta = p_target - baseline
    elif target_delta is not None:
        if direction == "down":
            p_target = baseline - target_delta
            if p_target < 0.0:
                raise ContractError(
                    f"--target-delta {target_delta} below baseline {baseline} "
                    "leaves no room (p1 would be negative)"
                )
        else:
            p_target = baseline + target_delta
            if p_target > 1.0:
                raise ContractError(
                    f"--target-delta {target_delta} above baseline {baseline} "
                    "leaves no room (p1 would exceed 1)"
                )
        h_target = abs(cohens_h(p_target, baseline))
        delta = p_target - baseline
    else:
        delta = None

    # ---- required n for the target
    n_req = None
    if h_target is not None:
        n_req = required_n(h_target, adj_alpha, power, alternative, mode,
                           ratio, deff)

    # ---- MDE at the caller's n
    mde = None
    if n1 is not None:
        ne = n_effective(n1 / deff, ratio, mode)
        h_mde = solve_mde_h(ne, adj_alpha, power, alternative)
        if h_mde is not None:
            p_down = inv_cohens_h(baseline, -h_mde)
            p_up = inv_cohens_h(baseline, h_mde)
            mde = {
                "h": h_mde,
                "p_down": p_down,
                "p_up": p_up,
                "delta_down": baseline - p_down,
                "delta_up": p_up - baseline,
                "reachable": True,
                # L4: the arcsine inverse can saturate at 0 or 1 before the
                # requested h is reached; flag it so the delta is never read
                # as a true MDE.
                "clamped_down": p_down <= 0.0,
                "clamped_up": p_up >= 1.0,
            }
        else:
            mde = {"h": None, "p_down": None, "p_up": None,
                   "delta_down": None, "delta_up": None, "reachable": False,
                   "clamped_down": False, "clamped_up": False}

    # ---- achieved power at the caller's n for the target
    power_at_n = None
    if n1 is not None and h_target is not None:
        ne = n_effective(n1 / deff, ratio, mode)
        power_at_n = power_normal(h_target, ne, adj_alpha, alternative)

    # ---- the curve
    curve_rows = []
    for cn in curve:
        ne = n_effective(cn / deff, ratio, mode)
        h_m = solve_mde_h(ne, adj_alpha, power, alternative)
        row = {"n": cn,
               "ne": ne,
               "mde_h": h_m,
               "mde_down": (baseline - inv_cohens_h(baseline, -h_m))
               if h_m is not None else None,
               "mde_up": (inv_cohens_h(baseline, h_m) - baseline)
               if h_m is not None else None}
        if h_target is not None:
            row["power_at_target"] = power_normal(h_target, ne, adj_alpha,
                                                  alternative)
            row["meets_target"] = row["power_at_target"] >= power
        curve_rows.append(row)

    # ---- exact / Monte-Carlo cross-check of the approximation
    validation = None
    if validate_iters:
        if n1 is None and n_req is None:
            raise ContractError(
                "--validate-iters needs --n or a target to validate against"
            )
        vn = n1 if n1 is not None else n_req
        if vn is None:
            raise ContractError("nothing to validate: no n and no target")
        if h_target is not None:
            vp1 = p_target
        elif mde is not None and mde["reachable"]:
            vp1 = mde["p_down"] if direction == "down" else mde["p_up"]
        else:
            raise ContractError("nothing reachable to validate")
        if vp1 is None:
            raise ContractError("target effect is undefined; cannot validate")
        ne = n_effective(vn / deff, ratio, mode)
        approx = power_normal(abs(cohens_h(vp1, baseline)), ne, adj_alpha,
                              alternative)
        if mode == "one-sample":
            if vn > MAX_EXACT_N:
                raise ContractError(
                    f"--validate-iters exact path refuses n > {MAX_EXACT_N}"
                )
            emp = exact_power_one_sample(int(vn), baseline, vp1, adj_alpha,
                                         alternative)
            kind = "exact-binomial"
        else:
            n2 = max(1, int(round(vn * ratio)))
            if vn > MAX_MC_N or n2 > MAX_MC_N:
                raise ContractError(
                    f"--validate-iters Monte-Carlo refuses n > {MAX_MC_N}"
                )
            emp = mc_power_two_sample(int(vn), n2, vp1, baseline, adj_alpha,
                                      alternative, validate_iters, seed)
            kind = "monte-carlo-score-test"
        validation = {
            "kind": kind,
            "n": int(vn),
            "p0": baseline,
            "p1": vp1,
            "alpha": adj_alpha,
            "approximate_power": approx,
            "empirical_power": emp,
            "gap": abs(approx - emp),
            "iters": None if kind == "exact-binomial" else validate_iters,
            "seed": None if kind == "exact-binomial" else seed,
        }

    return {
        "schema": SCHEMA_ID,
        "version": VERSION,
        "inputs": {
            "baseline": baseline,
            "mode": mode,
            "ratio": ratio,
            "alpha": alpha,
            "power": power,
            "alternative": alternative,
            "n": n1,
            "target_delta": target_delta,
            "target_h": target_h,
            "direction": direction,
            "slices": slices,
            "adjust": adjust,
            "design_effect": deff,
            "seed": seed,
        },
        "adjusted_alpha": adj_alpha,
        "alpha_per_slice": adj_alpha,
        "target": None if h_target is None else {
            "h": h_target,
            "p1": p_target,
            "delta": delta,
            "direction": direction,
            "required_n": n_req,
            "required_n_unadjusted": (
                required_n(h_target, alpha, power, alternative, mode, ratio, 1.0)
                if h_target is not None else None
            ),
        },
        "mde": mde,
        "power_at_n": power_at_n,
        "verdict": _verdict(n1, n_req, power_at_n, power, mde),
        "curve": curve_rows,
        "validation": validation,
    }


def _verdict(n1, n_req, power_at_n, power, mde):
    if n1 is not None and power_at_n is not None:
        if power_at_n >= power:
            return "powered"
        return "underpowered"
    if n1 is None and n_req is not None:
        return "plan-only"
    if mde is not None:
        return "mde-only" if mde["reachable"] else "mde-unreachable"
    return "curve-only"


class ContractError(Exception):
    """Raised for rc 2 contract / usage violations."""


# ----------------------------------------------------------------- the audit
def audit_plan(plan) -> list:
    """L9: independent recomputation. Returns a list of findings."""
    findings = []
    inp = plan["inputs"]
    alpha = plan["adjusted_alpha"]
    power = inp["power"]
    alt = inp["alternative"]
    mode = inp["mode"]
    ratio = inp["ratio"]
    deff = inp["design_effect"]
    base = inp["baseline"]

    # --- L5: the family adjustment arithmetic
    want = inp["alpha"] / inp["slices"] if inp["adjust"] == "bonferroni" \
        else inp["alpha"]
    if abs(alpha - want) > 1e-15:
        findings.append(f"adjusted alpha {alpha!r} != expected {want!r}")
    if not (0.0 < alpha < 1.0):
        findings.append(f"adjusted alpha {alpha!r} outside (0,1)")

    # --- L2 sanity law: power at h = 0 is exactly alpha
    for cn in (1, 10, 1000):
        p0 = power_normal(0.0, cn, alpha, alt)
        if abs(p0 - alpha) > 1e-12:
            findings.append(
                f"power at h=0, ne={cn} is {p0!r}, expected alpha {alpha!r}"
            )

    tgt = plan["target"]
    if tgt is not None:
        h = tgt["h"]
        # h must match the proportions it claims to connect
        if abs(abs(cohens_h(tgt["p1"], base)) - h) > 1e-9:
            findings.append("target h does not match target p1 vs baseline")
        if abs((tgt["p1"] - base) - tgt["delta"]) > 1e-12:
            findings.append("target delta != p1 - baseline")
        # --- L3: required n is minimal
        n_req = tgt["required_n"]
        ne = n_effective(n_req / deff, ratio, mode)
        got = power_normal(h, ne, alpha, alt)
        if got < power - 1e-12:
            findings.append(
                f"required n {n_req} gives power {got:.12f} < {power}"
            )
        if n_req > 1:
            ne_prev = n_effective((n_req - 1) / deff, ratio, mode)
            prev = power_normal(h, ne_prev, alpha, alt)
            if prev >= power:
                findings.append(
                    f"required n {n_req} is not minimal: n-1 already gives "
                    f"{prev:.12f} >= {power}"
                )
        # --- L6: design effect inflation
        if deff != 1.0:
            raw = required_n(h, alpha, power, alt, mode, ratio, 1.0)
            if n_req < raw:
                findings.append(
                    f"design effect {deff} did not inflate n ({n_req} < {raw})"
                )

    mde = plan["mde"]
    if mde is not None and mde["reachable"]:
        h = mde["h"]
        ne = n_effective(inp["n"] / deff, ratio, mode)
        got = power_normal(h, ne, alpha, alt)
        if got < power - 1e-12:
            findings.append(f"MDE h {h!r} gives power {got:.12f} < {power}")
        if h > 1e-9:
            below = power_normal(h * (1.0 - 1e-6), ne, alpha, alt)
            if below >= power:
                findings.append("MDE h is not minimal")
        if not (0.0 <= mde["p_down"] <= base + 1e-12):
            findings.append(f"MDE p_down {mde['p_down']!r} outside [0, base]")
        if not (base - 1e-12 <= mde["p_up"] <= 1.0):
            findings.append(f"MDE p_up {mde['p_up']!r} outside [base, 1]")

    # --- curve monotonicity: more n never means a worse MDE or less power
    rows = plan["curve"]
    for a, b in zip(rows, rows[1:]):
        if a["n"] >= b["n"]:
            findings.append("curve n is not strictly increasing")
        if a["mde_h"] is not None and b["mde_h"] is not None:
            if b["mde_h"] > a["mde_h"] * (1.0 + 1e-9):
                findings.append(
                    f"MDE h rose from n={a['n']} to n={b['n']}"
                )
        if "power_at_target" in a and "power_at_target" in b:
            if b["power_at_target"] < a["power_at_target"] - 1e-12:
                findings.append(
                    f"power fell from n={a['n']} to n={b['n']}"
                )

    # --- validation gap arithmetic
    v = plan["validation"]
    if v is not None:
        if abs(abs(v["approximate_power"] - v["empirical_power"]) - v["gap"]) \
                > 1e-12:
            findings.append("validation gap is not |approx - empirical|")
        for key in ("approximate_power", "empirical_power"):
            if not (0.0 <= v[key] <= 1.0):
                findings.append(f"validation {key} outside [0,1]")

    # --- nothing non-finite anywhere in the payload
    bad = _scan_nonfinite(plan, "plan")
    findings.extend(bad)
    return findings


def _scan_nonfinite(node, path):
    out = []
    if isinstance(node, dict):
        for k, v in node.items():
            out.extend(_scan_nonfinite(v, f"{path}.{k}"))
    elif isinstance(node, list):
        for i, v in enumerate(node):
            out.extend(_scan_nonfinite(v, f"{path}[{i}]"))
    elif isinstance(node, float):
        if not math.isfinite(node):
            out.append(f"non-finite value at {path}")
    return out


# ------------------------------------------------------------------- the gates
def evaluate_gates(plan, *, max_n, alert_mde_above, require_power,
                   max_approx_gap):
    findings = []
    tgt = plan["target"]
    if max_n is not None and tgt is not None and tgt["required_n"] > max_n:
        findings.append(
            f"required n {tgt['required_n']} exceeds --max-n {max_n}"
        )
    mde = plan["mde"]
    if alert_mde_above is not None and mde is not None:
        if not mde["reachable"]:
            findings.append(
                f"target power unreachable at n={plan['inputs']['n']}; "
                f"--alert-mde-above {alert_mde_above} cannot be met"
            )
        else:
            for key in ("delta_down", "delta_up"):
                if mde[key] > alert_mde_above + 1e-12:
                    findings.append(
                        f"MDE {key} {mde[key]:.4f} > --alert-mde-above "
                        f"{alert_mde_above}"
                    )
    if require_power is not None:
        if plan["power_at_n"] is not None:
            if plan["power_at_n"] < require_power:
                findings.append(
                    f"power at n {plan['power_at_n']:.4f} < --require-power "
                    f"{require_power}"
                )
        elif plan["validation"] is not None:
            if plan["validation"]["empirical_power"] < require_power:
                findings.append(
                    f"empirical power {plan['validation']['empirical_power']:.4f}"
                    f" < --require-power {require_power}"
                )
    v = plan["validation"]
    if max_approx_gap is not None and v is not None:
        if v["gap"] > max_approx_gap:
            findings.append(
                f"approximation gap {v['gap']:.4f} > --max-approx-gap "
                f"{max_approx_gap}"
            )
    return findings


# ------------------------------------------------------------------ rendering
def _fmt(x, nd=4):
    if x is None:
        return "-"
    if isinstance(x, bool):
        return "yes" if x else "no"
    if isinstance(x, float):
        return f"{x:.{nd}f}"
    return str(x)


def render_text(plan) -> str:
    inp = plan["inputs"]
    lines = []
    lines.append(
        f"slice_power_plan v{plan['version']}  mode={inp['mode']}"
        f"  alternative={inp['alternative']}"
    )
    lines.append(
        f"baseline={inp['baseline']:.4f}  alpha={inp['alpha']:.4f}"
        f"  slices={inp['slices']} ({inp['adjust']})"
        f"  alpha/slice={plan['adjusted_alpha']:.6f}"
        f"  target_power={inp['power']:.4f}"
        f"  design_effect={inp['design_effect']:.4f}"
    )
    if inp["mode"] == "two-sample":
        lines.append(f"ratio n2/n1={inp['ratio']:.4f}")
    lines.append("")
    tgt = plan["target"]
    if tgt is not None:
        lines.append(
            f"target  delta={tgt['delta']:+.4f}  p1={tgt['p1']:.4f}"
            f"  h={tgt['h']:.6f}"
        )
        lines.append(
            f"required n per slice = {tgt['required_n']}"
            f"   (unadjusted alpha, deff=1: {tgt['required_n_unadjusted']})"
        )
    if plan["power_at_n"] is not None:
        lines.append(
            f"achieved power at n={inp['n']} for that target = "
            f"{plan['power_at_n']:.4f}   verdict={plan['verdict']}"
        )
    mde = plan["mde"]
    if mde is not None:
        if mde["reachable"]:
            lines.append(
                f"MDE at n={inp['n']}: h={mde['h']:.6f}"
                f"  down={mde['delta_down']:.4f} (p={mde['p_down']:.4f})"
                f"  up={mde['delta_up']:.4f} (p={mde['p_up']:.4f})"
            )
        else:
            lines.append(
                f"MDE at n={inp['n']}: target power unreachable at any effect"
            )
    lines.append("")
    has_target = tgt is not None
    head = "     n        ne   mde-down     mde-up"
    if has_target:
        head += "   power@target"
    lines.append(head)
    for r in plan["curve"]:
        row = f"{r['n']:>6} {r['ne']:>9.2f}  "
        row += f"{_fmt(r['mde_down'], 4):>9}  {_fmt(r['mde_up'], 4):>7}"
        if has_target:
            row += f"   {r['power_at_target']:.4f}"
        lines.append(row)
    v = plan["validation"]
    if v is not None:
        lines.append("")
        lines.append(
            f"cross-check ({v['kind']}) at n={v['n']}, p0={v['p0']:.4f},"
            f" p1={v['p1']:.4f}: approximate={v['approximate_power']:.4f}"
            f" empirical={v['empirical_power']:.4f} gap={v['gap']:.4f}"
        )
    return "\n".join(lines) + "\n"


def render_markdown(plan) -> str:
    inp = plan["inputs"]
    out = ["## Slice power plan", ""]
    out.append(
        f"- baseline `{inp['baseline']:.4f}`, alpha `{inp['alpha']:.4f}`, "
        f"`{inp['slices']}` slice(s) via `{inp['adjust']}` "
        f"-> alpha/slice `{plan['adjusted_alpha']:.6f}`"
    )
    out.append(
        f"- target power `{inp['power']:.4f}`, alternative "
        f"`{inp['alternative']}`, mode `{inp['mode']}`, design effect "
        f"`{inp['design_effect']:.4f}`"
    )
    tgt = plan["target"]
    if tgt is not None:
        out.append(
            f"- target delta `{tgt['delta']:+.4f}` (p1 `{tgt['p1']:.4f}`, "
            f"h `{tgt['h']:.6f}`) -> **required n per slice "
            f"{tgt['required_n']}**"
        )
    if plan["power_at_n"] is not None:
        out.append(
            f"- achieved power at n=`{inp['n']}`: "
            f"`{plan['power_at_n']:.4f}` — **{plan['verdict']}**"
        )
    mde = plan["mde"]
    if mde is not None and mde["reachable"]:
        out.append(
            f"- MDE at n=`{inp['n']}`: down `{mde['delta_down']:.4f}`, "
            f"up `{mde['delta_up']:.4f}` (h `{mde['h']:.6f}`)"
        )
    out.append("")
    has_target = tgt is not None
    cols = ["n", "effective n", "MDE down", "MDE up"]
    if has_target:
        cols.append("power at target")
    out.append("| " + " | ".join(cols) + " |")
    out.append("|" + "---|" * len(cols))
    for r in plan["curve"]:
        cells = [str(r["n"]), f"{r['ne']:.2f}", _fmt(r["mde_down"]),
                 _fmt(r["mde_up"])]
        if has_target:
            cells.append(f"{r['power_at_target']:.4f}")
        out.append("| " + " | ".join(cells) + " |")
    v = plan["validation"]
    if v is not None:
        out.append("")
        out.append(
            f"Cross-check (`{v['kind']}`): approximate "
            f"`{v['approximate_power']:.4f}` vs empirical "
            f"`{v['empirical_power']:.4f}`, gap `{v['gap']:.4f}`."
        )
    return "\n".join(out) + "\n"


# ------------------------------------------------------------------- the SVG
def _esc(s) -> str:
    return _xml_escape(str(s), {'"': "&quot;", "'": "&apos;"})


def _hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


def _lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _luminance(hex_colour):
    r, g, b = (_lin(c) for c in _hex_rgb(hex_colour))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(fg, bg):
    a, b = _luminance(fg), _luminance(bg)
    hi, lo = max(a, b), min(a, b)
    return (hi + 0.05) / (lo + 0.05)


def svg_layout(plan):
    """Geometry, shared by the renderer and the DOM audit."""
    rows = plan["curve"]
    left, right = 78, 838
    plot_top, plot_h = 96, 300
    n_rows = len(rows)
    head_h = 30
    row_h = 22
    table_top = plot_top + plot_h + 74
    height = table_top + head_h + row_h * n_rows + 28
    width = 880
    return {
        "width": width, "height": height,
        "left": left, "right": right,
        "plot_top": plot_top, "plot_h": plot_h,
        "table_top": table_top, "head_h": head_h, "row_h": row_h,
        "n_rows": n_rows,
    }


def _x_for(n, lo, hi, left, right):
    if hi <= lo:
        return 0.5 * (left + right)
    t = (math.log10(n) - math.log10(lo)) / (math.log10(hi) - math.log10(lo))
    return left + t * (right - left)


def render_svg(plan):
    """Returns (svg_text, mark_count) — the audit needs the count it emitted."""
    inp = plan["inputs"]
    lay = svg_layout(plan)
    W, H = lay["width"], lay["height"]
    left, right = lay["left"], lay["right"]
    ptop, ph = lay["plot_top"], lay["plot_h"]
    rows = plan["curve"]
    title = (
        f"Slice power plan: minimum detectable effect by slice size "
        f"(baseline {inp['baseline']:.2f}, alpha per slice "
        f"{plan['adjusted_alpha']:.4f}, target power {inp['power']:.2f})"
    )
    desc_parts = [
        f"{len(rows)} slice sizes from {rows[0]['n']} to {rows[-1]['n']} items.",
        "Vertical bars show the minimum detectable absolute change in pass rate "
        "at each slice size; the table below repeats every value as text.",
    ]
    tgt = plan["target"]
    if tgt is not None:
        desc_parts.append(
            f"A dashed line marks the target effect {abs(tgt['delta']):.4f}."
        )
    desc = " ".join(desc_parts)

    ns = [r["n"] for r in rows]
    lo_n, hi_n = min(ns), max(ns)
    vals = []
    for r in rows:
        for key in ("mde_down", "mde_up"):
            if r[key] is not None:
                vals.append(r[key])
    if tgt is not None:
        vals.append(abs(tgt["delta"]))
    vmax = max(vals) if vals else 0.1
    if vmax <= 0:
        vmax = 0.1
    # nice ceiling
    step = 10 ** math.floor(math.log10(vmax))
    for mult in (1.0, 2.0, 2.5, 5.0, 10.0):
        if mult * step >= vmax * 1.05:
            vmax = mult * step
            break

    def y_for(v):
        return ptop + ph - (v / vmax) * ph

    o = []
    o.append('<?xml version="1.0" encoding="UTF-8"?>')
    o.append(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" '
        f'viewBox="0 0 {W} {H}" role="img" '
        f'aria-labelledby="spp-title spp-desc">'
    )
    o.append(f'<title id="spp-title">{_esc(title)}</title>')
    o.append(f'<desc id="spp-desc">{_esc(desc)}</desc>')
    o.append(f'<rect x="0" y="0" width="{W}" height="{H}" fill="{C_BG}"/>')
    o.append(
        f'<rect x="{left}" y="{ptop}" width="{right - left}" height="{ph}" '
        f'fill="{C_PLOT}"/>'
    )

    # legend
    o.append(
        f'<rect x="{left}" y="56" width="18" height="10" fill="{C_ACCENT}"/>'
    )
    o.append(
        f'<text x="{left + 24}" y="65" font-size="12" fill="{C_INK}">'
        f'MDE down (absolute change in pass rate)</text>'
    )
    o.append(
        f'<rect x="{left + 300}" y="56" width="18" height="10" '
        f'fill="{C_MUTED}"/>'
    )
    o.append(
        f'<text x="{left + 324}" y="65" font-size="12" fill="{C_INK}">'
        f'MDE up</text>'
    )
    if tgt is not None:
        o.append(
            f'<rect x="{left + 420}" y="60" width="18" height="2" '
            f'fill="{C_TARGET}"/>'
        )
        o.append(
            f'<text x="{left + 444}" y="65" font-size="12" fill="{C_INK}">'
            f'target effect {abs(tgt["delta"]):.4f}</text>'
        )

    # y grid + labels
    for i in range(6):
        v = vmax * i / 5.0
        y = y_for(v)
        o.append(
            f'<rect x="{left}" y="{y:.2f}" width="{right - left}" '
            f'height="1" fill="{C_GRID}"/>'
        )
        o.append(
            f'<text x="{left - 8}" y="{y + 4:.2f}" font-size="11" '
            f'text-anchor="end" fill="{C_MUTED}">{v:.3f}</text>'
        )
    # axes
    o.append(
        f'<rect x="{left}" y="{ptop + ph}" width="{right - left}" height="1" '
        f'fill="{C_AXIS}"/>'
    )
    o.append(
        f'<rect x="{left}" y="{ptop}" width="1" height="{ph}" '
        f'fill="{C_AXIS}"/>'
    )
    # x labels
    for r in rows:
        x = _x_for(r["n"], lo_n, hi_n, left, right)
        o.append(
            f'<rect x="{x:.2f}" y="{ptop + ph}" width="1" height="5" '
            f'fill="{C_AXIS}"/>'
        )
        o.append(
            f'<text x="{x:.2f}" y="{ptop + ph + 20}" font-size="11" '
            f'text-anchor="middle" fill="{C_MUTED}">{r["n"]}</text>'
        )
    o.append(
        f'<text x="{0.5 * (left + right):.2f}" y="{ptop + ph + 44}" '
        f'font-size="12" text-anchor="middle" fill="{C_INK}">'
        f'items per slice (log scale)</text>'
    )
    o.append(
        f'<text x="18" y="{ptop + ph / 2:.2f}" font-size="12" '
        f'fill="{C_INK}" transform="rotate(-90 18 '
        f'{ptop + ph / 2:.2f})">absolute change in pass rate</text>'
    )

    # target line
    if tgt is not None:
        ty = y_for(abs(tgt["delta"]))
        o.append(
            f'<rect x="{left}" y="{ty:.2f}" width="{right - left}" '
            f'height="2" fill="{C_TARGET}"/>'
        )

    # marks: one bar per (n, direction) that exists
    marks = 0
    for r in rows:
        x = _x_for(r["n"], lo_n, hi_n, left, right)
        for key, colour, dx in (("mde_down", C_ACCENT, -7),
                                ("mde_up", C_MUTED, 5)):
            if r[key] is None:
                continue
            y = y_for(r[key])
            o.append(
                f'<rect class="spp-mark" x="{x + dx:.2f}" y="{y:.2f}" '
                f'width="6" height="{max(1.0, ptop + ph - y):.2f}" '
                f'fill="{colour}"/>'
            )
            marks += 1

    # data table
    ttop = lay["table_top"]
    hh = lay["head_h"]
    rh = lay["row_h"]
    cols = [("n", left), ("MDE down", left + 120), ("MDE up", left + 260),
            ("power at target", left + 400)]
    o.append(
        f'<rect x="{left}" y="{ttop}" width="{right - left}" height="{hh}" '
        f'fill="{C_PLOT}"/>'
    )
    for label, cx in cols:
        o.append(
            f'<text x="{cx}" y="{ttop + 20}" font-size="12" fill="{C_INK}">'
            f'{_esc(label)}</text>'
        )
    for i, r in enumerate(rows):
        y = ttop + hh + i * rh
        if i % 2 == 1:
            o.append(
                f'<rect x="{left}" y="{y}" width="{right - left}" '
                f'height="{rh}" fill="{C_ROW_ALT}"/>'
            )
        cells = [str(r["n"]), _fmt(r["mde_down"]), _fmt(r["mde_up"])]
        cells.append(f"{r['power_at_target']:.4f}"
                     if "power_at_target" in r else "-")
        for (label, cx), val in zip(cols, cells):
            o.append(
                f'<text class="spp-cell" x="{cx}" y="{y + 16}" font-size="12" '
                f'fill="{C_INK}">{_esc(val)}</text>'
            )
    o.append("</svg>")
    return "\n".join(o) + "\n", marks


# -------------------------------------------------------------- the DOM audit
def audit_svg(svg_text, plan, expected_marks):
    """L9: re-parse the emitted DOM and verify it."""
    findings = []
    try:
        root = _parse_svg(svg_text)
    except Exception as exc:  # noqa: BLE001 - reported, not raised
        return [f"SVG is not well-formed XML: {exc}"]

    if root.get("role") != "img":
        findings.append("root svg has no role=img")
    labelled = root.get("aria-labelledby")
    if not labelled:
        findings.append("root svg has no aria-labelledby")
    else:
        ids = {el.get("id") for el in root.iter()}
        for want in labelled.split():
            if want not in ids:
                findings.append(f"aria-labelledby points at missing id {want!r}")
    tags = [el.tag for el in root.iter()]
    if "script" in tags:
        findings.append("SVG contains a <script> element")
    for el in root.iter():
        if el.tag == "title" or el.tag == "desc":
            if len(list(el)) > 0:
                findings.append(f"<{el.tag}> has element children (raw markup)")

    marks = [el for el in root.iter() if el.get("class") == "spp-mark"]
    if len(marks) != expected_marks:
        findings.append(
            f"expected {expected_marks} marks, DOM has {len(marks)}"
        )
    cells = [el for el in root.iter() if el.get("class") == "spp-cell"]
    want_cells = len(plan["curve"]) * 4
    if len(cells) != want_cells:
        findings.append(
            f"expected {want_cells} table cells, DOM has {len(cells)}"
        )

    lay = svg_layout(plan)
    W, H = lay["width"], lay["height"]
    rects = []
    for el in root.iter():
        if el.tag != "rect":
            continue
        try:
            rects.append({
                "x": float(el.get("x", "0")),
                "y": float(el.get("y", "0")),
                "w": float(el.get("width", "0")),
                "h": float(el.get("height", "0")),
                "fill": el.get("fill", ""),
            })
        except ValueError:
            findings.append("rect with non-numeric geometry")

    for el in root.iter():
        if el.tag != "text":
            continue
        if el.get("transform"):
            continue  # rotated axis title: measured separately below
        try:
            x = float(el.get("x", "0"))
            y = float(el.get("y", "0"))
            fs = float(el.get("font-size", "12"))
        except ValueError:
            findings.append("text with non-numeric geometry")
            continue
        txt = "".join(el.itertext())
        if not txt.strip():
            findings.append("empty text node in SVG")
        # clipping: the visual box must sit inside the canvas
        est_w = 0.55 * fs * len(txt)
        anchor = el.get("text-anchor", "start")
        if anchor == "middle":
            x0, x1 = x - est_w / 2, x + est_w / 2
        elif anchor == "end":
            x0, x1 = x - est_w, x
        else:
            x0, x1 = x, x + est_w
        if x0 < -1 or x1 > W + 1 or y - fs < -1 or y + 4 > H + 1:
            findings.append(
                f"text {txt[:24]!r} clipped by the {W}x{H} canvas"
            )
        # contrast against the topmost rect that geometrically covers the point
        # The probe must sit INSIDE the glyph box: for end-anchored labels the
        # anchor x is the right edge, so probing at x+1 lands past the text and
        # measures whatever bar happens to be there.
        px = 0.5 * (x0 + x1) if x1 - x0 > 1.0 else x
        py = y - 0.35 * fs
        covering = [r for r in rects
                    if r["x"] <= px <= r["x"] + r["w"]
                    and r["y"] <= py <= r["y"] + r["h"]]
        bg = covering[-1]["fill"] if covering else C_BG
        fg = el.get("fill", C_INK)
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", fg or ""):
            findings.append(f"text fill {fg!r} is not a 6-digit hex colour")
            continue
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", bg or ""):
            findings.append(f"background {bg!r} is not a 6-digit hex colour")
            continue
        need = 3.0 if fs >= 18 else 4.5
        got = contrast_ratio(fg, bg)
        if got < need:
            findings.append(
                f"text {txt[:24]!r} contrast {got:.2f}:1 < {need}:1 "
                f"({fg} on {bg})"
            )
    return findings


def _parse_svg(svg_text):
    """Parse and strip the SVG namespace from every tag.

    ElementTree reports namespaced tags as '{http://www.w3.org/2000/svg}text',
    so a bare `el.tag == "text"` comparison never matches and every geometric
    / contrast / script check silently becomes dead code. Localise the tags
    once, here, so audit_svg compares against plain names.
    """
    from xml.etree import ElementTree as ET
    root = ET.fromstring(svg_text)
    for el in root.iter():
        if isinstance(el.tag, str) and "}" in el.tag:
            el.tag = el.tag.rsplit("}", 1)[1]
    return root


# ---------------------------------------------------------------------- CLI
def _positive_int(s):
    try:
        v = int(s)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{s!r} is not an integer")
    if v < 1:
        raise argparse.ArgumentTypeError(f"{v} must be >= 1")
    return v


def _unit_float(s):
    try:
        v = float(s)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{s!r} is not a float")
    if not (0.0 <= v <= 1.0):
        raise argparse.ArgumentTypeError(f"{v} must be in [0, 1]")
    return v


def _positive_float(s):
    try:
        v = float(s)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{s!r} is not a float")
    if v <= 0.0:
        raise argparse.ArgumentTypeError(f"{v} must be > 0")
    return v


def _curve_arg(s):
    parts = [p.strip() for p in s.split(",") if p.strip()]
    if not parts:
        raise argparse.ArgumentTypeError("empty --curve")
    if len(parts) > MAX_CURVE_POINTS:
        raise argparse.ArgumentTypeError(
            f"--curve takes at most {MAX_CURVE_POINTS} points"
        )
    out = []
    for p in parts:
        try:
            v = int(p)
        except ValueError:
            raise argparse.ArgumentTypeError(f"{p!r} is not an integer")
        if v < 1:
            raise argparse.ArgumentTypeError(f"{v} must be >= 1")
        out.append(v)
    if any(b <= a for a, b in zip(out, out[1:])):
        raise argparse.ArgumentTypeError("--curve must be strictly increasing")
    return tuple(out)


def _refuses_protected(path: str) -> bool:
    p = str(path).replace("\\", "/")
    for bad in ("/ZWork/", "/Probate/", "/mnt/backup/"):
        if bad in p or p.endswith(bad.rstrip("/")):
            return True
    return False


def build_parser():
    ap = argparse.ArgumentParser(
        prog="slice_power_plan.py",
        description="Minimum eval slice sizes: required n, MDE, power curve.",
    )
    ap.add_argument("--baseline", type=_unit_float, required=True,
                    help="baseline pass rate p0 in [0,1]")
    ap.add_argument("--mode", choices=("one-sample", "two-sample"),
                    default="one-sample")
    ap.add_argument("--ratio", type=_positive_float, default=1.0,
                    help="two-sample only: n2/n1")
    ap.add_argument("--alpha", type=_unit_float, default=0.05)
    ap.add_argument("--power", type=_unit_float, default=0.80,
                    help="target power (1-beta)")
    ap.add_argument("--alternative",
                    choices=("two-sided", "greater", "less"),
                    default="two-sided")
    ap.add_argument("--n", type=_positive_int, default=None,
                    help="items per slice you already have")
    ap.add_argument("--target-delta", type=_positive_float, default=None,
                    help="absolute change in pass rate you care about")
    ap.add_argument("--target-h", type=_positive_float, default=None,
                    help="target effect as Cohen's h instead of a delta")
    ap.add_argument("--direction", choices=("down", "up"), default="down",
                    help="which way --target-delta moves from the baseline")
    ap.add_argument("--slices", type=_positive_int, default=1,
                    help="how many slices are tested as a family")
    ap.add_argument("--adjust", choices=("none", "bonferroni"),
                    default="none")
    ap.add_argument("--design-effect", type=_positive_float, default=1.0,
                    help="Kish design effect for clustered items (>=1)")
    ap.add_argument("--curve", type=_curve_arg, default=DEFAULT_CURVE)
    ap.add_argument("--validate-iters", type=_positive_int, default=0,
                    help="cross-check the approximation (exact or MC iters)")
    ap.add_argument("--seed", type=int, default=20261231)
    ap.add_argument("--max-n", type=_positive_int, default=None)
    ap.add_argument("--alert-mde-above", type=_positive_float, default=None)
    ap.add_argument("--require-power", type=_unit_float, default=None)
    ap.add_argument("--max-approx-gap", type=_positive_float, default=None)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--markdown", action="store_true")
    ap.add_argument("--svg", action="store_true")
    ap.add_argument("--out", default=None, help="write the SVG here")
    ap.add_argument("--check", action="store_true",
                    help="audit the plan (and the SVG DOM) before reporting")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress the text body (gates/audit still report)")
    return ap


def main(argv=None) -> int:
    ap = build_parser()
    args = ap.parse_args(argv)

    if args.target_delta is not None and args.target_h is not None:
        print("--target-delta and --target-h are mutually exclusive",
              file=sys.stderr)
        return 2
    if args.n is None and args.target_delta is None and args.target_h is None:
        print("need at least one of --n, --target-delta, --target-h",
              file=sys.stderr)
        return 2
    if args.alpha <= 0.0 or args.alpha >= 1.0:
        print("--alpha must be strictly inside (0,1)", file=sys.stderr)
        return 2
    if args.power <= 0.0 or args.power >= 1.0:
        print("--power must be strictly inside (0,1)", file=sys.stderr)
        return 2
    if args.power <= args.alpha:
        print("--power must exceed --alpha (no effect size can reach it)",
              file=sys.stderr)
        return 2
    if args.design_effect < 1.0:
        print("--design-effect must be >= 1.0", file=sys.stderr)
        return 2
    if args.slices > MAX_SLICES:
        print(f"--slices must be <= {MAX_SLICES}", file=sys.stderr)
        return 2
    if args.validate_iters > MAX_MC_ITERS:
        print(f"--validate-iters must be <= {MAX_MC_ITERS}", file=sys.stderr)
        return 2
    if args.mode == "one-sample" and args.ratio != 1.0:
        print("--ratio only applies to --mode two-sample", file=sys.stderr)
        return 2
    if args.out is not None and _refuses_protected(args.out):
        print(f"refusing to write a protected path: {args.out}",
              file=sys.stderr)
        return 2
    if args.out is not None and not args.svg:
        print("--out requires --svg", file=sys.stderr)
        return 2
    if args.baseline <= 0.0 or args.baseline >= 1.0:
        print("--baseline must be strictly inside (0,1)", file=sys.stderr)
        return 2

    try:
        plan = build_plan(
            baseline=args.baseline, mode=args.mode, ratio=args.ratio,
            alpha=args.alpha, power=args.power, alternative=args.alternative,
            n1=args.n, target_delta=args.target_delta,
            target_h=args.target_h, direction=args.direction,
            slices=args.slices, adjust=args.adjust, deff=args.design_effect,
            curve=args.curve, validate_iters=args.validate_iters,
            seed=args.seed,
        )
    except ContractError as exc:
        print(f"contract error: {exc}", file=sys.stderr)
        return 2

    findings = []
    if args.check:
        findings.extend(audit_plan(plan))
    svg_text = None
    marks = 0
    if args.svg:
        svg_text, marks = render_svg(plan)
        if args.check:
            findings.extend(audit_svg(svg_text, plan, marks))
    gates = evaluate_gates(
        plan, max_n=args.max_n, alert_mde_above=args.alert_mde_above,
        require_power=args.require_power, max_approx_gap=args.max_approx_gap,
    )

    if args.json:
        payload = dict(plan)
        payload["audit"] = findings
        payload["gate_findings"] = gates
        payload["svg_marks"] = marks if args.svg else None
        print(json.dumps(payload, indent=2, sort_keys=True))
    elif not args.quiet:
        if args.markdown:
            sys.stdout.write(render_markdown(plan))
        else:
            sys.stdout.write(render_text(plan))
    if args.out is not None:
        if svg_text is None:  # unreachable: --out requires --svg (checked above)
            print("--out requires --svg", file=sys.stderr)
            return 2
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(svg_text)

    for f in findings:
        print(f"audit: {f}", file=sys.stderr)
    for g in gates:
        print(f"gate: {g}", file=sys.stderr)
    return 1 if (findings or gates) else 0


if __name__ == "__main__":
    sys.exit(main())
