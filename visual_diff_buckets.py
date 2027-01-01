"""Visual diff bucketer — one pass/inspect/regression tier for a page from its
layout-shift score and its screenshot pixel-diff percentage.

Pure Python, stdlib only. No browser, no image library, no CLI wrapper, no
clock, no network. The caller supplies the two numbers a visual-QA run already
produced — a Cumulative Layout Shift score and a pixel difference against a
baseline — and this module grades them.

Why this module exists, and what it owns
----------------------------------------
The two signals answer different questions and are routinely reported as if
they were one. A layout-shift score is a *user-experience* measure: content
moved under someone who was reading or reaching for it. A pixel diff is a
*render* measure: the current frame is not the baseline frame. They disagree
constantly and informatively. A theme switch or a font swap repaints half the
page while shifting nothing (huge pixel diff, zero CLS); a late-loading
banner knocks a paragraph two hundred pixels down after the page has visually
settled (real CLS, and a diff captured against a settled frame shows almost
nothing). A gate wired to either signal alone therefore has a blind spot that
is invisible from inside the gate, and a gate wired to the *maximum* of the two
without separating them reports "diff 0.4%" for a page whose layout collapsed.

So the bucketer grades each metric on its own scale, then takes the worst, and
emits the disagreement as a named finding rather than losing it.

Ownership split (one fact, one owner — W237 header law)
-------------------------------------------------------
* ``ops/evals/multi_viewport_cls_scorecard.py`` — reads a route x viewport CSV
  of ``cls``/``lcp_ms``/``inp_ms`` and bands each into good / needs improvement
  / poor. Core Web Vitals only: it has no pixel-diff concept, no baseline, and
  no pass/inspect/regression vocabulary.
* ``ops/evals/pixel_diff_threshold_sweep.py`` — needs GROUND-TRUTH labels
  (``is_regression`` 0/1) and sweeps 21 candidate thresholds to pick one. It
  calibrates a gate; it cannot grade an observation, because an unlabelled
  run has no ``is_regression`` column.
* ``scripts/check_visual_asset_suite.py`` — subprocess roll-up of three
  static-asset checkers (srcset, ``rel=noopener``, icon manifest). Nothing
  about diffs or shifts.
* ``runs/screenshot-diff-region-digest`` — where the changed pixels are
  (region boxes, IoU). Geometry, not a verdict.

This module is the verdict layer: unlabelled input, calibrated thresholds,
one tier per observation plus a worst-of roll-up for the viewport pair.

Units, because this is where the silent bug lives
-------------------------------------------------
Playwright exposes two different knobs with similar names
(``playwright.dev/docs/api/class-snapshotassertions``): ``maxDiffPixelRatio``
is "an acceptable ratio of pixels that are different to the total amount of
pixels, between 0 and 1", while ``maxDiffPixels`` is a bare count, and
``threshold`` (default 0.2) is something else entirely — the per-pixel YIQ
colour delta that decides whether a pixel counts as different at all. A
number reported as "0.05" therefore means 5% under one knob and 0.05% under
another, and a caller who files a ratio into a percentage field produces a
diff small enough to pass every gate in the building, silently, forever.

Hence: this module has NO ``diff`` field. A caller MUST name the unit —
``diff_ratio`` (0..1), ``diff_pct`` (0..100), or ``diff_pixels`` with
``total_pixels`` / ``width`` + ``height`` to divide by. Everything is
normalised to a ratio internally and the unit it arrived in is recorded. Two
unit fields at once is a refusal, not a preference: agreement cannot be
assumed when the two most common spellings of the same measurement differ by
a factor of 100.

Thresholds, and where the numbers come from
-------------------------------------------
* CLS ``good_at_most = 0.10``, ``poor_above = 0.25`` — the published Core Web
  Vitals thresholds (web.dev/cls; "Largest Contentful Paint and Cumulative
  Layout Shift" assessment criteria), and byte-identical to the pair already
  encoded in ``multi_viewport_cls_scorecard.THRESHOLDS``, so the lane has one
  CLS ladder and not two. Boundary convention is inherited too: ``<= good`` is
  good, ``> poor`` is poor, so exactly 0.25 is needs-improvement.
* Pixel diff ``pass_at_most = 0.05`` — the lane's own measured best-tradeoff
  point. ``runs/pixel-diff-threshold-sweep/sweep.html`` reports
  "best tradeoff t=0.05 (FPR 14.3% + missed 0.0% = 14.3%)": 5% was the lowest
  swept threshold that missed no labelled regression.
* Pixel diff ``regression_above = 0.75`` — derived from the same census the
  sweep ran on (``ops/evals/pixel_diff_sweep_example.csv``, 11 labelled
  cases). Every case above 0.75 there is a labelled regression (0.78, 0.86,
  0.91) and the most extreme benign case is 0.45. Between 0.05 and 0.75 the
  labelled data contains BOTH a benign 45%-changed promo banner and an 8%
  true regression, which is the whole argument for an ``inspect`` tier: in
  that band a pixel diff cannot distinguish an intended redesign from a
  broken render, and pretending otherwise manufactures either noise or
  blind spots.

That census is 11 synthetic points, not a standard. Both pixel bounds are
keyword arguments for exactly that reason; the CLS bounds are published.

Laws
----
TIER LAW — the tier is the worst *finding*: any ``violation`` => ``regression``,
else any ``advisory`` => ``inspect``, else ``pass``. There is no fourth state
and no way to pass while carrying an advisory.
NOTE LAW — a ``note`` is about the CALLER'S DATA, never about the page, and can
never move a tier. That distinction is load-bearing, not cosmetic. The
unit-suspicion note fires only while a ``diff_pct`` is small enough to have
been a ratio, so grading it would let a page improve its verdict by getting
worse: ``diff_pct`` 0.5 (read as 0.5%) would inspect on suspicion, while
``diff_pct`` 2 (a genuine 2%, worse than 0.5%) would pass clean. Notes carry
that suspicion to the reviewer without letting it decide anything.
UNMEASURED LAW — a metric that was not measured cannot vouch for the page, so
it emits an advisory, which by the tier law caps the verdict at ``inspect``.
A clean pixel diff with no CLS in the run is "we did not look", not "it is
fine". Both metrics absent is a bad call and raises.
MONOTONICITY LAW — both metrics are magnitudes where larger is worse, so the
TIER is non-increasing in each: raising either number can never move a verdict
from regression to inspect, or inspect to pass. This holds exactly because the
cross-signal and unit findings are notes; every verdict-bearing finding is a
one-directional threshold comparison.
DISAGREEMENT LAW — the two signals are never averaged, blended, or maxed into
a single number; each keeps its own band, and a cross-signal contradiction is
reported as ``shift_without_pixel_change`` or ``pixel_change_without_shift``.
STRICT-INT LAW — booleans are not numbers, non-finite numbers are refused
(``NaN`` compares false against every bound and would otherwise be silently
graded as ambiguous), negative magnitudes are refused, and a pixel count
larger than the image is refused.
AIRGAP LAW — a target string carrying an L2 lane word or a raw private LAN IP
means the observation came from the wrong tree; refuse to grade it.
DETERMINISM LAW — no clock, no filesystem, no ordering dependence: reports are
stable under sorted-key JSON round-trip, and the roll-up never inherits input
order into its tier.

CLI surface: none, deliberately (this is a library; the lane's CLIs live in
``scripts/`` and ``ops/evals/``).
"""

from __future__ import annotations

import math
import re

__all__ = [
    "SCHEMA",
    "PASS",
    "INSPECT",
    "REGRESSION",
    "TIER_RANK",
    "VIOLATION",
    "ADVISORY",
    "NOTE",
    "TIERS",
    "GOOD",
    "NEEDS_IMPROVEMENT",
    "POOR",
    "DEFAULT_CLS_GOOD_AT_MOST",
    "DEFAULT_CLS_POOR_ABOVE",
    "DEFAULT_DIFF_PASS_AT_MOST",
    "DEFAULT_DIFF_REGRESSION_ABOVE",
    "DiffBucketError",
    "normalise_diff",
    "band_layout_shift",
    "band_pixel_diff",
    "classify",
    "roll_up",
    "summarise",
    "render_markdown",
]

SCHEMA = "l3-portfolio/visual-diff-buckets/v1"
VERSION = "1.0.0"

PASS = "pass"
INSPECT = "inspect"
REGRESSION = "regression"
TIERS = (PASS, INSPECT, REGRESSION)
TIER_RANK = {PASS: 0, INSPECT: 1, REGRESSION: 2}

VIOLATION = "violation"
ADVISORY = "advisory"
NOTE = "note"

# Core Web Vitals band names for the layout-shift metric.
GOOD = "good"
NEEDS_IMPROVEMENT = "needs_improvement"
POOR = "poor"

DEFAULT_CLS_GOOD_AT_MOST = 0.10
DEFAULT_CLS_POOR_ABOVE = 0.25
DEFAULT_DIFF_PASS_AT_MOST = 0.05
DEFAULT_DIFF_REGRESSION_ABOVE = 0.75

#: The three legal spellings of a pixel difference, in the field the caller
#: must use. Anything else is a unit the module refuses to guess about.
_DIFF_FIELDS = ("diff_ratio", "diff_pct", "diff_pixels")

# Strict L3 air-gap: an L2 lane word or a raw private LAN IP in a target means
# the observation came from the wrong tree. Refuse to grade it.
_AIRGAP_RE = re.compile(
    r"(?i)\b(?:l2|glassthorn|probate|explicit|nsfw|uncensored)\b")
_LAN_IP_RE = re.compile(
    r"(?<![\d.])(?:10(?:\.\d{1,3}){3}|192\.168(?:\.\d{1,3}){2}"
    r"|172\.(?:1[6-9]|2\d|3[01])(?:\.\d{1,3}){2})(?![\d.])")


class DiffBucketError(ValueError):
    """Raised for a malformed observation or an air-gap violation, never for a
    bad render: an ugly page is reported, a bad call is refused."""


# ----------------------------------------------------------------- validation

def _num(value, field):
    """A finite non-negative number, or a refusal. ``bool`` is not a number."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise DiffBucketError(f"{field} must be a number, got {value!r}")
    if isinstance(value, float) and not math.isfinite(value):
        raise DiffBucketError(f"{field} must be finite, got {value!r}")
    if value < 0:
        raise DiffBucketError(f"{field} must not be negative, got {value!r}")
    return float(value)


def _check_airgap(text, what):
    if _AIRGAP_RE.search(text):
        raise DiffBucketError(f"air-gap word in {what}: {text!r}")
    if _LAN_IP_RE.search(text):
        raise DiffBucketError(f"raw LAN IP in {what}: {text!r}")


def normalise_diff(obs):
    """Return ``(ratio, source_field)`` for the pixel difference in ``obs``.

    Exactly one of ``diff_ratio`` (0..1), ``diff_pct`` (0..100) or
    ``diff_pixels`` (a count, divided by ``total_pixels`` or by
    ``width * height``) must be present, otherwise :class:`DiffBucketError`.
    A bare ``diff`` field is refused rather than interpreted: the two most
    common meanings of "diff = 0.05" are 5% and 0.05%, a factor of 100 apart.
    """
    if not isinstance(obs, dict):
        raise DiffBucketError(f"observation must be a dict, got {type(obs).__name__}")
    if "diff" in obs:
        raise DiffBucketError(
            "ambiguous field 'diff': name the unit — diff_ratio (0..1), "
            "diff_pct (0..100), or diff_pixels with total_pixels / width+height")
    present = [f for f in _DIFF_FIELDS if obs.get(f) is not None]
    if len(present) > 1:
        raise DiffBucketError(
            f"unit collision: {present[0]} and {present[1]} both set; pass one "
            "(they differ by a factor of 100, so agreement cannot be assumed)")
    if not present:
        return None, None

    field = present[0]
    if field == "diff_ratio":
        ratio = _num(obs["diff_ratio"], "diff_ratio")
        if ratio > 1:
            raise DiffBucketError(
                f"diff_ratio must be within 0..1, got {ratio!r}; a percentage "
                "belongs in diff_pct")
        return ratio, field
    if field == "diff_pct":
        pct = _num(obs["diff_pct"], "diff_pct")
        if pct > 100:
            raise DiffBucketError(f"diff_pct must be within 0..100, got {pct!r}")
        return pct / 100.0, field

    pixels = obs["diff_pixels"]
    if isinstance(pixels, bool) or not isinstance(pixels, int):
        raise DiffBucketError(f"diff_pixels must be an integer count, got {pixels!r}")
    if pixels < 0:
        raise DiffBucketError(f"diff_pixels must not be negative, got {pixels!r}")
    total = obs.get("total_pixels")
    if total is None:
        width, height = obs.get("width"), obs.get("height")
        if width is None or height is None:
            raise DiffBucketError(
                "diff_pixels needs total_pixels, or width and height to divide by")
        for dim, name in ((width, "width"), (height, "height")):
            if isinstance(dim, bool) or not isinstance(dim, int) or dim <= 0:
                raise DiffBucketError(f"{name} must be a positive pixel count, got {dim!r}")
        total = width * height
    else:
        if isinstance(total, bool) or not isinstance(total, int) or total <= 0:
            raise DiffBucketError(f"total_pixels must be a positive pixel count, got {total!r}")
    if pixels > total:
        raise DiffBucketError(
            f"diff_pixels {pixels} exceeds total_pixels {total}; a diff cannot "
            "be larger than the image")
    return pixels / total, field


# ----------------------------------------------------------------- banding

def band_layout_shift(value, *, good_at_most=DEFAULT_CLS_GOOD_AT_MOST,
                      poor_above=DEFAULT_CLS_POOR_ABOVE):
    """Band a layout-shift score as ``(band, tier)`` using the CWV ladder.

    ``value`` of ``None`` means "not measured" and bands as ``inspect`` — the
    page has not been shown to be stable.
    """
    if value is None:
        return None, INSPECT
    v = _num(value, "layout_shift")
    if v <= good_at_most:
        return GOOD, PASS
    if v > poor_above:
        return POOR, REGRESSION
    return NEEDS_IMPROVEMENT, INSPECT


def band_pixel_diff(ratio, *, pass_at_most=DEFAULT_DIFF_PASS_AT_MOST,
                    regression_above=DEFAULT_DIFF_REGRESSION_ABOVE):
    """Band a normalised pixel-diff ratio as ``(tier, band)``.

    ``ratio`` of ``None`` means "no baseline to compare against", which bands
    as ``inspect`` by the unmeasured law.
    """
    if ratio is None:
        return INSPECT, None
    if ratio <= pass_at_most:
        return PASS, "within_tolerance"
    if ratio > regression_above:
        return REGRESSION, "extensive_change"
    return INSPECT, "ambiguous_change"


# ----------------------------------------------------------------- classifying

def _finding(code, severity, metric, value, detail):
    return {"code": code, "severity": severity, "metric": metric,
            "value": value, "detail": detail}


def classify(obs, *, target=None, viewport=None,
             cls_good_at_most=DEFAULT_CLS_GOOD_AT_MOST,
             cls_poor_above=DEFAULT_CLS_POOR_ABOVE,
             diff_pass_at_most=DEFAULT_DIFF_PASS_AT_MOST,
             diff_regression_above=DEFAULT_DIFF_REGRESSION_ABOVE):
    """Grade one observation into ``pass`` / ``inspect`` / ``regression``.

    ``obs`` is a dict. Recognised keys:

    ``layout_shift``
        the CLS score (unitless, >= 0), or ``None`` / absent when unmeasured.
    ``diff_ratio`` | ``diff_pct`` | ``diff_pixels``
        the pixel difference against the baseline, in exactly ONE named unit.
        ``diff_pixels`` needs ``total_pixels`` or ``width`` + ``height``.
    ``target`` / ``viewport``
        optional free labels for the page and the viewport. They may arrive
        either as keys of ``obs`` or as keyword arguments, which is the shape a
        caller has when the label comes from the filename of a screenshot
        rather than from the measurement record. An explicit keyword wins over
        the key in ``obs``.

    Returns a report dict (schema :data:`SCHEMA`) carrying the overall
    ``tier``, the per-metric bands, the ``drivers`` whose band produced that
    tier, and the findings behind them. Findings never raise; only a malformed
    unit, an out-of-range number or an air-gap violation raises
    :class:`DiffBucketError`.
    """
    if not isinstance(obs, dict):
        raise DiffBucketError(
            f"observation must be a dict, got {type(obs).__name__}")
    for name, val, ceiling in (
            ("cls_good_at_most", cls_good_at_most, None),
            ("cls_poor_above", cls_poor_above, None),
            ("diff_pass_at_most", diff_pass_at_most, 1.0),
            ("diff_regression_above", diff_regression_above, 1.0)):
        v = _num(val, name)
        if ceiling is not None and v > ceiling:
            raise DiffBucketError(f"{name} must be within 0..1, got {v!r}")
    if cls_poor_above < cls_good_at_most:
        raise DiffBucketError("cls_poor_above must not be below cls_good_at_most")
    if diff_regression_above < diff_pass_at_most:
        raise DiffBucketError(
            "diff_regression_above must not be below diff_pass_at_most")

    # An explicit keyword wins over the key in obs: relabelling a stored record
    # must not require rewriting the record.
    if target is None:
        target = obs.get("target")
    if viewport is None:
        viewport = obs.get("viewport")
    for label, name in ((target, "target"), (viewport, "viewport")):
        if label is None:
            continue
        if not isinstance(label, str):
            raise DiffBucketError(f"{name} must be a string, got {label!r}")
        _check_airgap(label, name)

    raw_shift = obs.get("layout_shift")
    if raw_shift is None:
        shift = None
    else:
        shift = _num(raw_shift, "layout_shift")
    ratio, diff_source = normalise_diff(obs)

    if shift is None and ratio is None:
        raise DiffBucketError(
            "nothing was measured: an observation needs layout_shift and/or a "
            "pixel diff, otherwise there is no verdict to give")
    shift_band, shift_tier = band_layout_shift(
        shift, good_at_most=cls_good_at_most, poor_above=cls_poor_above)
    diff_tier, diff_band = band_pixel_diff(
        ratio, pass_at_most=diff_pass_at_most, regression_above=diff_regression_above)

    findings = []

    # -- layout-shift metric
    if shift is None:
        findings.append(_finding(
            "layout_shift_unmeasured", ADVISORY, "layout_shift", None,
            "no CLS in this run; a clean pixel diff says nothing about whether "
            "content moved under the reader, so the verdict cannot be pass"))
    elif shift_band == POOR:
        findings.append(_finding(
            "layout_shift_poor", VIOLATION, "layout_shift", shift,
            f"CWV poor: {shift:g} > {cls_poor_above:g}"))
    elif shift_band == NEEDS_IMPROVEMENT:
        findings.append(_finding(
            "layout_shift_needs_improvement", ADVISORY, "layout_shift", shift,
            f"CWV needs improvement: {cls_good_at_most:g} < {shift:g} <= {cls_poor_above:g}"))

    # -- pixel-diff metric
    if ratio is None:
        findings.append(_finding(
            "pixel_diff_unmeasured", ADVISORY, "pixel_diff", None,
            "no baseline screenshot was compared, so a repaint or a swapped "
            "asset would go unreported"))
    else:
        if diff_tier == REGRESSION:
            findings.append(_finding(
                "pixel_diff_extensive", VIOLATION, "pixel_diff", ratio,
                f"{ratio * 100:.2f}% of pixels differ, above the "
                f"{diff_regression_above * 100:g}% regression bound"))
        elif diff_tier == INSPECT:
            findings.append(_finding(
                "pixel_diff_ambiguous", ADVISORY, "pixel_diff", ratio,
                f"{ratio * 100:.2f}% of pixels differ; in this band the lane's "
                "own labelled census holds both a benign 45% promo-banner swap "
                "and an 8% true regression, so a human must say which"))
        # The ratio-versus-percent trap, but only where it changes a mind: a
        # number small enough to be a percentage is also small enough to have
        # been a ratio already, and reading it 100x too low passes everything.
        if diff_source == "diff_pct" and 0 < ratio * 100.0 <= 1.0:
            as_ratio = ratio * 100.0
            alt_tier, _ = band_pixel_diff(
                as_ratio, pass_at_most=diff_pass_at_most,
                regression_above=diff_regression_above)
            if TIER_RANK[alt_tier] > TIER_RANK[diff_tier]:
                findings.append(_finding(
                    "unit_looks_like_ratio", NOTE, "pixel_diff", ratio,
                    f"diff_pct {as_ratio:g} is within 0..1, the range "
                    f"maxDiffPixelRatio also uses; if the number was already a "
                    f"ratio the diff is {as_ratio * 100:g}% and the tier would "
                    f"be {alt_tier}"))

    # -- disagreement: why the two signals differ. NOTE LAW — informational
    if shift is not None and ratio is not None:
        if shift > cls_poor_above and ratio <= diff_pass_at_most:
            findings.append(_finding(
                "shift_without_pixel_change", NOTE, "disagreement", ratio,
                f"layout shifted {shift:g} (poor) while only {ratio * 100:.2f}% "
                "of pixels differ — the diff was probably taken after the "
                "layout settled, or the shifted region is masked out of the "
                "screenshot; do not trust this baseline"))
        elif ratio > diff_pass_at_most and shift <= cls_good_at_most:
            findings.append(_finding(
                "pixel_change_without_shift", NOTE, "disagreement", ratio,
                f"{ratio * 100:.2f}% of pixels differ while layout is stable at "
                f"{shift:g} — a repaint (theme, font, image, copy) rather than "
                "a reflow; often an intended change awaiting a baseline update"))

    tier = REGRESSION if any(f["severity"] == VIOLATION for f in findings) \
        else (INSPECT if any(f["severity"] == ADVISORY for f in findings) else PASS)
    drivers = [m for m, t in (("layout_shift", shift_tier), ("pixel_diff", diff_tier))
               if t == tier and t != PASS]

    return {
        "schema": SCHEMA,
        "version": VERSION,
        "target": target,
        "viewport": viewport,
        "tier": tier,
        "drivers": drivers,
        "unit": "ratio",
        "measured": {"layout_shift": shift is not None, "pixel_diff": ratio is not None},
        "metrics": {
            "layout_shift": {"value": shift, "band": shift_band, "tier": shift_tier},
            "pixel_diff": {"value": ratio, "band": diff_band, "tier": diff_tier,
                           "source": diff_source},
        },
        "thresholds": {
            "cls_good_at_most": cls_good_at_most,
            "cls_poor_above": cls_poor_above,
            "diff_pass_at_most": diff_pass_at_most,
            "diff_regression_above": diff_regression_above,
        },
        "findings": findings,
        "totals": {
            "violations": sum(1 for f in findings if f["severity"] == VIOLATION),
            "advisories": sum(1 for f in findings if f["severity"] == ADVISORY),
            "notes": sum(1 for f in findings if f["severity"] == NOTE),
        },
    }


# ----------------------------------------------------------------- roll-up

def roll_up(reports, *, target=None):
    """Worst-of one page's viewport reports: a regression at 390px is a
    regression for the page, and the roll-up must name which viewport said so.

    ``reports`` are dicts from :func:`classify`, usually one per viewport.
    The tier follows the same tier law applied to the union of their *findings*
    (violation => regression, else advisory => inspect, else pass), so an
    ``inspect`` at one viewport and a ``regression`` at another is a
    ``regression``; the viewport that caused it is named in ``causes``. Notes
    ride along for the reviewer and never decide anything. An empty list is a
    bad call, not a pass.
    """
    if not reports:
        raise DiffBucketError("roll_up needs at least one classified report")
    for i, rep in enumerate(reports):
        if not isinstance(rep, dict) or rep.get("schema") != SCHEMA or "tier" not in rep:
            raise DiffBucketError(f"report {i} is not a {SCHEMA} report")
        if rep["tier"] not in TIERS:
            raise DiffBucketError(
                f"report {i} carries tier {rep['tier']!r}, not a tier of {SCHEMA}")

    findings = []
    for rep in reports:
        label = rep.get("viewport") or "?"
        for f in rep["findings"]:
            findings.append(dict(f, viewport=label))
    tier = REGRESSION if any(f["severity"] == VIOLATION for f in findings) \
        else (INSPECT if any(f["severity"] == ADVISORY for f in findings) else PASS)
    by_tier = {t: 0 for t in TIERS}
    for rep in reports:
        by_tier[rep["tier"]] += 1
    causes = sorted({str(r.get("viewport") or "?") for r in reports if r["tier"] == tier})

    return {
        "schema": SCHEMA,
        "version": VERSION,
        "kind": "roll_up",
        "target": target if target is not None else (reports[0].get("target")),
        "tier": tier,
        "reports": len(reports),
        "by_tier": by_tier,
        "causes": causes if tier != PASS else [],
        "findings": findings,
        "totals": {
            "violations": sum(1 for f in findings if f["severity"] == VIOLATION),
            "advisories": sum(1 for f in findings if f["severity"] == ADVISORY),
            "notes": sum(1 for f in findings if f["severity"] == NOTE),
        },
    }


# ----------------------------------------------------------------- reporting

def summarise(report):
    """One-line digest of a report or roll-up: tier, counts, finding codes."""
    codes = sorted({f["code"] for f in report["findings"]})
    return {"schema": report["schema"], "kind": report.get("kind", "single"),
            "tier": report["tier"], "target": report.get("target"),
            "drivers": report.get("drivers", []), "codes": codes,
            "violations": report["totals"]["violations"],
            "advisories": report["totals"]["advisories"],
            "notes": report["totals"].get("notes", 0)}


def _fmt(value):
    # Bands and diff units are labels, not numbers: only numbers take :g.
    if value is None:
        return "-"
    if isinstance(value, str):
        return value
    return f"{value:g}"


def render_markdown(report):
    """Deterministic Markdown for a single report or a roll-up; no clock, so
    two runs on the same input are byte-identical."""
    if report.get("kind") == "roll_up":
        lines = [f"# Visual diff bucket — `{report.get('target') or '-'}` (roll-up)", "",
                 f"**Tier `{report['tier']}`** across {report['reports']} viewports · "
                 + " · ".join(f"{t} {report['by_tier'][t]}" for t in TIERS)
                 + (f" · causes {', '.join(report['causes'])}" if report["causes"] else ""),
                 ""]
        if not report["findings"]:
            lines.append("No findings: every viewport measured clean on both metrics.")
        for f in report["findings"]:
            lines.append(f"- `{f['severity']}` **{f['code']}** [{f['viewport']}] "
                         f"({_fmt(f['value'])}) — {f['detail']}")
        return "\n".join(lines) + "\n"

    lines = [f"# Visual diff bucket — `{report['target'] or '-'}`"
             + (f" @ {report['viewport']}" if report["viewport"] else ""),
             "", f"**Tier `{report['tier']}`**"
             + (f" · driven by {', '.join(report['drivers'])}" if report["drivers"] else
                " · no metric crossed a bound"),
             "", "| metric | value | band | tier |", "|---|---|---|---|"]
    for key in ("layout_shift", "pixel_diff"):
        m = report["metrics"][key]
        lines.append(f"| {key} | {_fmt(m['value'])} | {_fmt(m['band'])} | {m['tier']} |")
    t = report["thresholds"]
    lines += ["", f"Cls good <={_fmt(t['cls_good_at_most'])}, poor >"
              f"{_fmt(t['cls_poor_above'])} (web.dev/cls) · diff pass <="
              f"{t['diff_pass_at_most'] * 100:g}%, regression >"
              f"{t['diff_regression_above'] * 100:g}% · diff unit "
              f"{_fmt(report['metrics']['pixel_diff']['source'])}", ""]
    if not report["findings"]:
        lines.append("No findings: both metrics measured and inside tolerance.")
    for f in report["findings"]:
        lines.append(f"- `{f['severity']}` **{f['code']}** ({_fmt(f['value'])}) — {f['detail']}")
    return "\n".join(lines) + "\n"
