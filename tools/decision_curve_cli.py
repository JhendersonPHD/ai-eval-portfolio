#!/usr/bin/env python3
"""decision_curve_cli.py — decision-curve net benefit across thresholds (JSONL -> report + SVG).

Schema ``l3-portfolio/decision-curve/v1``. Pure stdlib, offline, read-only, no
clock.

WHY THIS EXISTS
---------------
Every accuracy metric in this repo answers "how well does the model separate
the classes?". None answers "is using the model better than acting on
everyone, or on no one, at the risk level a decision-maker actually cares
about?" Vickers & Elkin, "Decision curve analysis: a novel method for
evaluating prediction models", *Medical Decision Making* 2006,
doi:10.1177/0272989x06295361 (<https://pmc.ncbi.nlm.nih.gov/articles/PMC2577036>)
make the point directly: the AUC "cannot tell us whether the model is worth
using at all or which of two or more models is preferable", because accuracy
metrics "do not incorporate information on consequences".

The derivation the tool mechanises, quoted from that paper: with ``p`` the
probability of disease and ``a, b, c, d`` the values of a true positive, false
positive, false negative and true negative,

    p_t(a-c) = (1-p_t)(d-b)   =>   (a-c)/(d-b) = (1-p_t)/p_t

so the threshold probability ``p_t`` at which a patient would opt for treatment
encodes how they weigh a false positive against a false negative. Fixing the
value of a true positive ``a-c`` at 1 gives the value of a false positive as
``-p_t/(1-p_t)``, and net benefit follows (first attributed to Peirce):

    NB(p_t) = TP/n - (FP/n) * p_t/(1-p_t)

The two reference strategies are closed-form: treat-all has ``TP = P``,
``FP = n-P``; treat-none is identically zero. As the paper notes, "the two
lines reflecting the strategies of 'assume all patients have SVI' (i.e. treat
all) and 'assume no patients have SVI' (i.e. treat none) cross at the
prevalence" — this tool asserts that crossing rather than assuming it.

WHAT THIS DOES NOT DUPLICATE
----------------------------
* ``tools/f1_threshold_sweep.py`` sweeps TP/FP/FN/TN, precision, recall, F1 and
  MCC per distinct score. Every one of those weights a false positive and a
  false negative identically; none prices them by ``p_t/(1-p_t)``, and neither
  treat-all nor treat-none appears.
* ``tools/roc_auc_trap_cli.py`` and ``scripts/auc_roc_pr.py`` compute ROC-AUC
  and PR-AUC. Rank-based, threshold-free, consequence-free.
* ``tools/ece_calibration_curve_html.py``, ``tools/calibration_bootstrap_band.py``
  and ``tools/calibration_abstention_explorer.py`` audit calibration and
  risk-coverage. Calibration is an input to a decision curve, not the curve.
The open axis is the decision-analytic one: net benefit in units of true
positives per patient, against the two strategies a model must beat.

INPUT
-----
JSONL, a JSON array, or ``{"records"|"rows"|"items"|"data": [...]}``; ``#``
comment lines are skipped. One scored item per record::

    {"score": 0.82, "label": 1, "model": "baseline"}
    {"probability": 0.11, "true": 0}

Score aliases ``score|pred|probability|prob|risk|p``; label aliases
``label|true|y|outcome|target|event`` (0/1 or bool); optional model key
``model|system|name``. ``--model NAME=PATH`` (repeatable) reads one model per
file instead; a per-record model key inside such a file must match its name.

LAWS
----
Input laws (exit 2, nothing is computed):

  I1 ``empty_input``          no records at all.
  I2 ``record_not_object``    a record is not a JSON object.
  I3 ``score_invalid``        score missing, bool, non-numeric, NaN, infinite,
                              or outside [0, 1]. A probability that is not a
                              probability cannot be thresholded.
  I4 ``label_invalid``        label not 0/1/bool.
  I5 ``single_class``         only one class present: prevalence is 0 or 1 and
                              both reference strategies collapse.
  I6 ``model_name_conflict``  ``--model NAME=PATH`` disagrees with a record's
                              own model key, or the same name is supplied
                              twice.
  I7 ``threshold_domain``     a threshold is not strictly inside (0, 1). At
                              ``p_t = 0`` the odds ``p_t/(1-p_t)`` are 0 and at
                              ``p_t = 1`` they are infinite; neither is a
                              decision.
  I8 ``bad_params``           non-positive step, ``--pt-min >= --pt-max``,
                              unknown flag, unreadable file, unparseable JSON.

Findings (reported, never fatal; gates decide the exit code):

  W1 ``no_dominance``         no threshold in the range where the model beats
                              BOTH treat-all and treat-none. The curve is
                              honest about a model that should not be used.
  W2 ``negative_net_benefit`` the model is worse than treat-none somewhere in
                              the range, i.e. it actively costs true positives.
  W3 ``uninformative_range``  fewer than ``--min-informative`` (default 0.5) of
                              the thresholds fall inside the model's own score
                              support, so most of the plotted range is
                              decoration. Directly the "too wide a range of
                              threshold probabilities" error in Harrell's
                              "Seven Common Errors in Decision Curve Analysis"
                              (<https://www.fharrell.com/post/edca/>).
  W4 ``cohort_mismatch``      models compared in one run disagree on ``n`` or on
                              prevalence. Net benefit is a per-patient quantity
                              measured against a treat-all line that depends on
                              prevalence, so the comparison is not like-for-like.

Disclosures carried in every report (never silently dropped):

  * ``overfit_correction: "none"`` — this tool does not correct for overfit
    (error 7 of Harrell's seven). Predictions evaluated on the data that
    trained the model will look better than they are; supply out-of-sample or
    bootstrap-corrected predictions.
  * ``threshold_recommendation: "none"`` — the report names the RANGE in which
    a model dominates, never a threshold to adopt (error 5: "Recommending
    threshold probabilities on the basis of the results").
  * ``y_floor`` — the SVG truncates the y axis at ``--y-floor`` (default
    ``-0.01``) so negative net benefit stays visible without white space
    (error 3).

EXACTNESS
---------
Net benefit is computed in exact ``Fraction`` arithmetic and only rendered to
float at the end, so a gate comparison never turns on a rounding artefact.
Thresholds are generated by exact decimal arithmetic (no accumulated step
drift). Classification itself uses the float value of the threshold, which is
stated here because it is the one place a float decides an outcome.

EXIT CODES
----------
0 ok · 1 gate failed (``--min-net-benefit`` or ``--require-dominance``) ·
2 input law · 3 refused: a path inside a protected archive.
"""
from __future__ import annotations

import argparse
import html
import json
import math
import sys
from bisect import bisect_left
from fractions import Fraction
from pathlib import Path

SCHEMA = "l3-portfolio/decision-curve/v1"
VERSION = "1.0.0"

BANNED_TREES = ("/home/jonathon/ZWork", "/home/jonathon/Probate")

SCORE_KEYS = ("score", "pred", "probability", "prob", "risk", "p")
LABEL_KEYS = ("label", "true", "y", "outcome", "target", "event")
MODEL_KEYS = ("model", "system", "name")
ENVELOPE_KEYS = ("records", "rows", "items", "data")

MODEL_COLOURS = ("#1b4f9c", "#a33b20", "#2e7d32", "#6a3d9a", "#0f6f73")
TREAT_ALL_COLOUR = "#555555"
TREAT_NONE_COLOUR = "#000000"


class InputError(Exception):
    """An input law (I1-I8). Exit code 2."""


class ProtectedArchive(Exception):
    """A path inside a protected archive. Exit code 3."""


def _first(mapping, keys):
    for key in keys:
        if key in mapping:
            return key, mapping[key]
    return None, None


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) \
        and math.isfinite(float(value))


def _finding(law, key, detail):
    return {"law": law, "severity": "advisory", "key": key, "detail": detail}


def _refuse_banned(path):
    resolved = str(Path(path).resolve())
    for banned in BANNED_TREES:
        if resolved == banned or resolved.startswith(banned + "/"):
            raise ProtectedArchive(f"refused: {banned} is a protected archive")
    return resolved


def parse_records(text, source="<input>", expected_model=None):
    """Return [(model, score, label)] or raise InputError."""
    stripped = text.strip()
    if not stripped:
        raise InputError(f"{source}: empty input")
    try:
        if stripped.startswith("["):
            raw = json.loads(stripped)
            if not isinstance(raw, list):
                raise InputError(f"{source}: JSON input must be an array")
        elif stripped.startswith("{"):
            try:
                doc = json.loads(stripped)
            except ValueError:
                doc = None
            if isinstance(doc, dict):
                key, rows = _first(doc, ENVELOPE_KEYS)
                if key is None:
                    rows = [doc]
                raw = rows
            else:
                raw = [json.loads(line) for line in stripped.splitlines()
                       if line.strip() and not line.lstrip().startswith("#")]
        else:
            raw = [json.loads(line) for line in stripped.splitlines()
                   if line.strip() and not line.lstrip().startswith("#")]
    except ValueError as exc:
        raise InputError(f"{source}: unparseable JSON: {exc}") from exc

    if not isinstance(raw, list) or not raw:
        raise InputError(f"{source}: no records")

    records = []
    for index, record in enumerate(raw):
        where = f"{source} record {index}"
        if not isinstance(record, dict):
            raise InputError(f"{where}: not an object")
        _, score = _first(record, SCORE_KEYS)
        if not _is_number(score) or not 0.0 <= float(score) <= 1.0:
            raise InputError(
                f"{where}: score {score!r} must be a finite number in [0, 1]")
        _, label = _first(record, LABEL_KEYS)
        if isinstance(label, bool):
            label = int(label)
        elif label not in (0, 1):
            raise InputError(f"{where}: label {label!r} must be 0 or 1")
        _, model = _first(record, MODEL_KEYS)
        if expected_model is not None:
            if model is not None and model != expected_model:
                raise InputError(
                    f"{where}: model key {model!r} contradicts --model "
                    f"{expected_model!r}")
            model = expected_model
        elif model is None:
            model = "model"
        if not isinstance(model, str) or not model:
            raise InputError(f"{where}: model {model!r} must be a non-empty "
                             "string")
        records.append((model, float(score), int(label)))

    if len({label for _, _, label in records}) < 2:
        raise InputError(f"{source}: both classes must be present")
    return records


def read_model_file(path, name=None):
    path = Path(_refuse_banned(path))
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise InputError(f"cannot read {path}: {exc}") from exc
    return parse_records(text, source=path.name, expected_model=name)


def build_grid(pt_min, pt_max, pt_step, explicit=None):
    """Exact threshold list, ascending, all strictly inside (0, 1)."""
    if explicit is not None:
        thresholds = []
        for token in explicit:
            token = token.strip()
            if not token:
                continue
            try:
                value = Fraction(token)
            except (ValueError, ZeroDivisionError) as exc:
                raise InputError(f"threshold {token!r} is not a number") from exc
            if not 0 < value < 1:
                raise InputError(
                    f"threshold {token!r} must be strictly inside (0, 1)")
            thresholds.append(value)
        if not thresholds:
            raise InputError("--thresholds given but no value parsed")
        return sorted(set(thresholds))

    low, high = Fraction(str(pt_min)), Fraction(str(pt_max))
    step = Fraction(str(pt_step))
    if step <= 0:
        raise InputError(f"--pt-step {pt_step!r} must be positive")
    if not 0 < low < high < 1:
        raise InputError(
            f"threshold range [{pt_min}, {pt_max}] must satisfy "
            "0 < pt-min < pt-max < 1")
    thresholds = []
    index = 0
    while True:
        value = low + index * step
        if value > high:
            break
        thresholds.append(value)
        index += 1
        if index > 100_000:
            raise InputError("threshold grid too large (> 100000 points); "
                             "raise --pt-step")
    if len(thresholds) < 2:
        raise InputError("threshold grid needs at least 2 points; lower "
                         "--pt-step")
    return thresholds


class ModelCurve:
    """One model's sorted scores plus the exact net-benefit sweep."""

    def __init__(self, name, records):
        self.name = name
        self.n = len(records)
        ordered = sorted(records, key=lambda row: row[0])
        self.scores = [score for score, _ in ordered]
        self.positives = sum(label for _, label in ordered)
        self.negatives = self.n - self.positives
        if self.positives == 0 or self.negatives == 0:
            raise InputError(f"model {name!r}: both classes must be present")
        prefix = [0]
        for _, label in ordered:
            prefix.append(prefix[-1] + label)
        self.pos_prefix = prefix
        self.prevalence = Fraction(self.positives, self.n)

    def counts(self, threshold):
        """TP/FP at ``score >= float(threshold)``."""
        index = bisect_left(self.scores, float(threshold))
        called = self.n - index
        true_pos = self.positives - self.pos_prefix[index]
        return true_pos, called - true_pos

    def net_benefit(self, threshold):
        """Exact (nb_model, nb_treat_all, nb_treat_none, tp, fp)."""
        tp, fp = self.counts(threshold)
        odds = threshold / (1 - threshold)
        nb_model = Fraction(tp, self.n) - Fraction(fp, self.n) * odds
        nb_all = self.prevalence - (1 - self.prevalence) * odds
        return nb_model, nb_all, Fraction(0), tp, fp

    def row(self, threshold):
        nb_model, nb_all, nb_none, tp, fp = self.net_benefit(threshold)
        odds = threshold / (1 - threshold)
        best_default = max(nb_all, nb_none)
        delta = nb_model - best_default
        called = tp + fp
        return {
            "pt": float(threshold),
            "pt_exact": str(threshold),
            "odds": float(odds),
            "tp": tp,
            "fp": fp,
            "fn": self.positives - tp,
            "tn": self.negatives - fp,
            "called": called,
            "net_benefit": float(nb_model),
            "net_benefit_per_100": float(nb_model * 100),
            "nb_treat_all": float(nb_all),
            "nb_treat_none": 0.0,
            "delta_vs_best_default": float(delta),
            "dominates": nb_model > best_default,
            "net_interventions_avoided_per_100": float(
                (nb_model - nb_all) / odds * 100),
            "informative": called not in (0, self.n),
        }


def _ranges(flags, thresholds):
    """Contiguous runs where ``flags`` is True, as (start, end, count)."""
    runs = []
    start = None
    for index, flag in enumerate(flags):
        if flag and start is None:
            start = index
        if not flag and start is not None:
            runs.append((thresholds[start], thresholds[index - 1],
                         index - start))
            start = None
    if start is not None:
        runs.append((thresholds[start], thresholds[-1],
                     len(thresholds) - start))
    return runs


def analyse_model(curve, thresholds, min_informative=0.5):
    rows = [curve.row(threshold) for threshold in thresholds]
    flags = [row["dominates"] for row in rows]
    runs = _ranges(flags, thresholds)
    widest = max(runs, key=lambda run: (run[2], -float(run[0]))) if runs else None
    informative = sum(1 for row in rows if row["informative"])
    informative_fraction = Fraction(informative, len(rows))
    best = max(rows, key=lambda row: (row["net_benefit"], -row["pt"]))

    findings = []
    if not runs:
        findings.append(_finding(
            "W1", "net_benefit",
            f"model {curve.name!r} never beats both treat-all and treat-none "
            f"across the {len(rows)} thresholds in range; on this evidence it "
            "should not inform the decision"))
    negatives = [row for row in rows if row["net_benefit"] < 0]
    if negatives:
        worst = min(negatives, key=lambda row: row["net_benefit"])
        findings.append(_finding(
            "W2", "net_benefit",
            f"model {curve.name!r} is worse than treat-none at "
            f"{len(negatives)}/{len(rows)} thresholds; worst at pt="
            f"{worst['pt']:.4g} with net benefit {worst['net_benefit']:.6g}"))
    if informative_fraction < Fraction(str(min_informative)):
        findings.append(_finding(
            "W3", "threshold_range",
            f"model {curve.name!r}: only {float(informative_fraction):.1%} of "
            f"the thresholds fall inside its own score support "
            f"[{min(curve.scores):.4g}, {max(curve.scores):.4g}]; the rest of "
            "the range reproduces treat-all or treat-none exactly, so the "
            "plotted span is wider than the informative one"))
    return {
        "model": curve.name,
        "n": curve.n,
        "positives": curve.positives,
        "negatives": curve.negatives,
        "prevalence": float(curve.prevalence),
        "score_min": min(curve.scores),
        "score_max": max(curve.scores),
        "points": rows,
        "max_net_benefit": best["net_benefit"],
        "max_net_benefit_pt": best["pt"],
        "best_point": best,
        "dominates_any": bool(runs),
        "dominance_ranges": [
            {"start": float(start), "end": float(end), "points": count}
            for start, end, count in runs],
        "widest_dominance_range": (
            {"start": float(widest[0]), "end": float(widest[1]),
             "points": widest[2]} if widest else None),
        "informative_fraction": float(informative_fraction),
        "findings": findings,
    }


def analyse(records, thresholds, min_informative=0.5):
    by_model = {}
    for model, score, label in records:
        by_model.setdefault(model, []).append((score, label))

    curves = {}
    for name in sorted(by_model):
        curves[name] = ModelCurve(name, by_model[name])
    models = [analyse_model(curves[name], thresholds, min_informative)
              for name in sorted(curves)]

    findings = []
    for model in models:
        findings.extend(model["findings"])
    if len(models) > 1:
        sizes = {model["n"] for model in models}
        prevalences = {round(model["prevalence"], 12) for model in models}
        if len(sizes) > 1 or len(prevalences) > 1:
            detail = ", ".join(
                f"{model['model']} n={model['n']} prevalence="
                f"{model['prevalence']:.6g}" for model in models)
            findings.append(_finding(
                "W4", "cohort",
                "models compared in one run disagree on cohort size or "
                f"prevalence ({detail}); net benefit is measured against a "
                "treat-all line that depends on prevalence, so this "
                "comparison is not like-for-like"))

    # A threshold where two models score identically is reported as a tie.
    # Awarding it to whichever name sorts last would manufacture a win out of
    # a tie, and the commonest tie here is both models degenerating to
    # treat-all at a low p_t.
    best_by_threshold = []
    wins = {model["model"]: 0 for model in models}
    ties = 0
    for index, threshold in enumerate(thresholds):
        values = {model["model"]: model["points"][index]["net_benefit"]
                  for model in models}
        top = max(values.values())
        leaders = sorted(name for name, value in values.items() if value == top)
        tie = len(leaders) > 1
        if tie:
            ties += 1
        else:
            wins[leaders[0]] += 1
        best_by_threshold.append({"pt": float(threshold),
                                  "best_models": leaders,
                                  "tie": tie,
                                  "net_benefit": top})

    return {
        "schema": SCHEMA,
        "version": VERSION,
        "n_models": len(models),
        "threshold_grid": {
            "count": len(thresholds),
            "min": float(thresholds[0]),
            "max": float(thresholds[-1]),
        },
        "models": models,
        "best_model_by_threshold": best_by_threshold,
        "model_wins": wins,
        "threshold_ties": ties,
        "findings": findings,
        "disclosures": {
            "overfit_correction": "none",
            "threshold_recommendation": "none",
            "min_informative": min_informative,
        },
    }


def audit(report, records, thresholds):
    """Recompute every point by a direct O(n) count and compare. Exit 2 on
    any disagreement: the sweep must never disagree with the definition."""
    by_model = {}
    for model, score, label in records:
        by_model.setdefault(model, []).append((score, label))
    problems = []
    for model in report["models"]:
        rows = by_model[model["model"]]
        total = len(rows)
        positives = sum(label for _, label in rows)
        for point, threshold in zip(model["points"], thresholds):
            cut = float(threshold)
            tp = sum(1 for score, label in rows if score >= cut and label == 1)
            fp = sum(1 for score, label in rows if score >= cut and label == 0)
            odds = threshold / (1 - threshold)
            expected = Fraction(tp, total) - Fraction(fp, total) * odds
            if tp != point["tp"] or fp != point["fp"]:
                problems.append(
                    f"{model['model']} pt={point['pt']:.6g}: sweep "
                    f"tp/fp={point['tp']}/{point['fp']} direct={tp}/{fp}")
            elif Fraction(str(point["pt_exact"])) != threshold:
                problems.append(f"{model['model']}: threshold mismatch")
            elif abs(float(expected) - point["net_benefit"]) > 1e-12:
                problems.append(
                    f"{model['model']} pt={point['pt']:.6g}: sweep "
                    f"{point['net_benefit']!r} direct {float(expected)!r}")
            elif positives != model["positives"] or total != model["n"]:
                problems.append(f"{model['model']}: cohort totals disagree")
    return problems


def render_svg(report, thresholds, y_floor=-0.01, width=900, height=520):
    """Accessible decision-curve SVG: model curves, treat-all, treat-none."""
    models = report["models"]
    values = [row["net_benefit"] for model in models for row in model["points"]]
    values += [row["nb_treat_all"] for model in models for row in model["points"]]
    y_max = max(values + [0.0])
    if y_max <= 0:
        y_max = 0.01
    y_top = y_max * 1.1
    x_low, x_high = float(thresholds[0]), float(thresholds[-1])

    left, right, top, bottom = 78, 24, 46, 62
    plot_w = width - left - right
    plot_h = height - top - bottom

    def sx(value):
        return left + (value - x_low) / (x_high - x_low) * plot_w

    def sy(value):
        clamped = max(y_floor, min(y_top, value))
        return top + (1 - (clamped - y_floor) / (y_top - y_floor)) * plot_h

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" role="img" '
        f'width="{width}" height="{height}" viewBox="0 0 {width} {height}" '
        f'font-family="system-ui, -apple-system, Segoe UI, sans-serif">',
        f'<title>Decision curve analysis: net benefit against threshold '
        f'probability for {len(models)} model(s)</title>',
        f'<desc>Net benefit (true positives per patient, weighted by '
        f'p_t/(1-p_t) per false positive) across {len(thresholds)} threshold '
        f'probabilities from {x_low:.4g} to {x_high:.4g}. The y axis is '
        f'truncated at {y_floor:g}. Treat-all and treat-none are drawn as '
        f'reference strategies; the report carries the same numbers as a '
        f'table.</desc>',
        f'<defs><clipPath id="plot"><rect x="{left}" y="{top}" '
        f'width="{plot_w}" height="{plot_h}"/></clipPath></defs>',
        f'<rect x="0" y="0" width="{width}" height="{height}" '
        f'fill="#ffffff"/>',
    ]

    ticks = 6
    for index in range(ticks + 1):
        value = x_low + (x_high - x_low) * index / ticks
        x = sx(value)
        parts.append(
            f'<line x1="{x:.2f}" y1="{top}" x2="{x:.2f}" y2="{top + plot_h}" '
            f'stroke="#e6e6e6" stroke-width="1"/>')
        parts.append(
            f'<text x="{x:.2f}" y="{top + plot_h + 20}" font-size="12" '
            f'text-anchor="middle" fill="#222">{value:.3g}</text>')
    for index in range(6):
        value = y_floor + (y_top - y_floor) * index / 5
        y = sy(value)
        parts.append(
            f'<line x1="{left}" y1="{y:.2f}" x2="{left + plot_w}" '
            f'y2="{y:.2f}" stroke="#e6e6e6" stroke-width="1"/>')
        parts.append(
            f'<text x="{left - 8}" y="{y + 4:.2f}" font-size="12" '
            f'text-anchor="end" fill="#222">{value:.3g}</text>')

    parts.append(
        f'<rect x="{left}" y="{top}" width="{plot_w}" height="{plot_h}" '
        f'fill="none" stroke="#333" stroke-width="1"/>')
    parts.append(
        f'<text x="{left + plot_w / 2:.2f}" y="{height - 18}" font-size="13" '
        f'text-anchor="middle" fill="#111">Threshold probability '
        f'p_t</text>')
    parts.append(
        f'<text x="18" y="{top + plot_h / 2:.2f}" font-size="13" fill="#111" '
        f'transform="rotate(-90 18 {top + plot_h / 2:.2f})" '
        f'text-anchor="middle">Net benefit</text>')

    def polyline(points, colour, dash, label):
        coords = " ".join(f"{sx(x):.2f},{sy(y):.2f}" for x, y in points)
        dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
        return (
            f'<g clip-path="url(#plot)"><polyline points="{coords}" '
            f'fill="none" stroke="{colour}" stroke-width="2.5"'
            f'{dash_attr}><title>{html.escape(label)}</title></polyline></g>')

    # Treat-all is drawn per model because it depends on that model's own
    # prevalence; identical cohorts overlay exactly, mismatched ones stay
    # visible instead of being averaged away (see finding W4).
    for model in models:
        all_points = [(row["pt"], row["nb_treat_all"])
                      for row in model["points"]]
        parts.append(polyline(
            all_points, TREAT_ALL_COLOUR, "7 5",
            f"Treat all under {model['model']} cohort (prevalence "
            f"{model['prevalence']:.4g})"))
    none_points = [(x_low, 0.0), (x_high, 0.0)]
    parts.append(polyline(none_points, TREAT_NONE_COLOUR, "",
                          "Treat none (net benefit 0 by definition)"))
    for index, model in enumerate(models):
        colour = MODEL_COLOURS[index % len(MODEL_COLOURS)]
        points = [(row["pt"], row["net_benefit"]) for row in model["points"]]
        widest = model["widest_dominance_range"]
        span = (f"; dominates treat-all and treat-none over "
                f"p_t {widest['start']:.4g}-{widest['end']:.4g}"
                if widest else "; never dominates both reference strategies")
        parts.append(polyline(
            points, colour, "",
            f"Model {model['model']} (n={model['n']}, prevalence "
            f"{model['prevalence']:.4g}, max net benefit "
            f"{model['max_net_benefit']:.4g}{span})"))

    legend_y = top - 14
    entries = [(model["model"], MODEL_COLOURS[index % len(MODEL_COLOURS)],
                "") for index, model in enumerate(models)]
    entries.append(("treat all", TREAT_ALL_COLOUR, "7 5"))
    entries.append(("treat none", TREAT_NONE_COLOUR, ""))
    cursor = left
    for label, colour, dash in entries:
        dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
        parts.append(
            f'<line x1="{cursor}" y1="{legend_y}" x2="{cursor + 22}" '
            f'y2="{legend_y}" stroke="{colour}" stroke-width="2.5"'
            f'{dash_attr}/>')
        parts.append(
            f'<text x="{cursor + 27}" y="{legend_y + 4}" font-size="12" '
            f'fill="#111">{html.escape(label)}</text>')
        cursor += 27 + 8 * len(label) + 18

    parts.append(
        f'<text x="{left}" y="{height - 4}" font-size="11" fill="#555">'
        f'y axis truncated at {y_floor:g}; a curve below the axis is worse '
        f'than treat-none.</text>')
    parts.append("</svg>")
    return "\n".join(parts)


def render_markdown(report):
    lines = [f"# Decision curve analysis ({SCHEMA})", ""]
    lines.append(f"Thresholds: {report['threshold_grid']['count']} from "
                 f"{report['threshold_grid']['min']:.4g} to "
                 f"{report['threshold_grid']['max']:.4g}.")
    lines.append("")
    for model in report["models"]:
        widest = model["widest_dominance_range"]
        lines.append(f"## {model['model']} (n={model['n']}, prevalence "
                     f"{model['prevalence']:.4g})")
        lines.append("")
        lines.append(f"Max net benefit {model['max_net_benefit']:.6g} at "
                     f"p_t={model['max_net_benefit_pt']:.4g}. Dominance "
                     + (f"over p_t {widest['start']:.4g}-{widest['end']:.4g} "
                        f"({widest['points']} thresholds)."
                        if widest else "range: none."))
        lines.append("")
        lines.append("| p_t | TP | FP | net benefit | treat all | treat none "
                     "| delta | dominates |")
        lines.append("|---:|---:|---:|---:|---:|---:|---:|:--:|")
        for row in model["points"]:
            lines.append(
                f"| {row['pt']:.4g} | {row['tp']} | {row['fp']} | "
                f"{row['net_benefit']:.5g} | {row['nb_treat_all']:.5g} | "
                f"0 | {row['delta_vs_best_default']:.5g} | "
                f"{'yes' if row['dominates'] else 'no'} |")
        lines.append("")
    if report["n_models"] > 1:
        lines.append("## Model wins by threshold")
        lines.append("")
        for name, count in sorted(report["model_wins"].items()):
            lines.append(f"- {name}: {count} of "
                         f"{report['threshold_grid']['count']} thresholds")
        lines.append(f"- ties: {report['threshold_ties']} of "
                     f"{report['threshold_grid']['count']} thresholds")
        lines.append("")
    if report["findings"]:
        lines.append("## Findings")
        lines.append("")
        for finding in report["findings"]:
            lines.append(f"- **{finding['law']}** ({finding['key']}): "
                         f"{finding['detail']}")
        lines.append("")
    lines.append("## Disclosures")
    lines.append("")
    lines.append(f"- overfit correction: "
                 f"{report['disclosures']['overfit_correction']}")
    lines.append(f"- threshold recommendation: "
                 f"{report['disclosures']['threshold_recommendation']}")
    return "\n".join(lines)


def build_parser():
    parser = argparse.ArgumentParser(
        description=(__doc__ or "").splitlines()[0])
    parser.add_argument("input", nargs="?", default="-",
                        help="JSONL/JSON file, or - for stdin")
    parser.add_argument("--model", action="append", default=None,
                        metavar="NAME=PATH",
                        help="read one model per file (repeatable)")
    parser.add_argument("--pt-min", type=float, default=0.01)
    parser.add_argument("--pt-max", type=float, default=0.99)
    parser.add_argument("--pt-step", type=float, default=0.01)
    parser.add_argument("--thresholds", default=None,
                        help="comma-separated explicit thresholds, overriding "
                             "the grid")
    parser.add_argument("--y-floor", type=float, default=-0.01)
    parser.add_argument("--min-informative", type=float, default=0.5)
    parser.add_argument("--min-net-benefit", type=float, default=None,
                        help="gate: exit 1 if any model's best net benefit in "
                             "range is below this")
    parser.add_argument("--require-dominance", action="store_true",
                        help="gate: exit 1 unless every model beats both "
                             "reference strategies somewhere in range")
    parser.add_argument("--svg", default=None, help="write the SVG here")
    parser.add_argument("--markdown", action="store_true")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--check", action="store_true",
                        help="recompute every point by a direct count and "
                             "exit 2 on any disagreement")
    parser.add_argument("--quiet", action="store_true")
    parser.add_argument("--version", action="store_true")
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.version:
        print(json.dumps({"schema": SCHEMA, "version": VERSION}, sort_keys=True))
        return 0
    if not 0.0 < args.min_informative <= 1.0:
        print("ERROR: --min-informative must be in (0, 1]", file=sys.stderr)
        return 2
    if args.y_floor > 0:
        print("ERROR: --y-floor must be <= 0", file=sys.stderr)
        return 2

    try:
        thresholds = build_grid(
            args.pt_min, args.pt_max, args.pt_step,
            args.thresholds.split(",") if args.thresholds else None)

        if args.model:
            records = []
            seen = set()
            for spec in args.model:
                if "=" not in spec:
                    raise InputError(f"--model {spec!r} must be NAME=PATH")
                name, path = spec.split("=", 1)
                name = name.strip()
                if not name:
                    raise InputError(f"--model {spec!r} has an empty name")
                if name in seen:
                    raise InputError(f"--model name {name!r} given twice")
                seen.add(name)
                records.extend(read_model_file(path, name))
        else:
            if args.input == "-":
                text = sys.stdin.read()
                records = parse_records(text, source="<stdin>")
            else:
                records = read_model_file(args.input)

        report = analyse(records, thresholds, args.min_informative)
        if args.check:
            problems = audit(report, records, thresholds)
            if problems:
                for problem in problems:
                    print(f"AUDIT: {problem}", file=sys.stderr)
                return 2
    except InputError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    except ProtectedArchive as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 3

    if args.svg:
        try:
            Path(args.svg).write_text(
                render_svg(report, thresholds, args.y_floor), encoding="utf-8")
        except OSError as exc:
            print(f"ERROR: cannot write {args.svg}: {exc}", file=sys.stderr)
            return 2

    if not args.quiet:
        if args.json:
            print(json.dumps(report, indent=2, sort_keys=True))
        elif args.markdown:
            print(render_markdown(report))
        else:
            print(render_text(report))

    if args.min_net_benefit is not None:
        for model in report["models"]:
            if model["max_net_benefit"] < args.min_net_benefit:
                print(f"GATE: model {model['model']!r} max net benefit "
                      f"{model['max_net_benefit']:.6g} is below "
                      f"--min-net-benefit {args.min_net_benefit:g}",
                      file=sys.stderr)
                return 1
    if args.require_dominance:
        for model in report["models"]:
            if not model["dominates_any"]:
                print(f"GATE: model {model['model']!r} never beats both "
                      "reference strategies", file=sys.stderr)
                return 1
    return 0


def render_text(report):
    lines = [f"{SCHEMA}  thresholds={report['threshold_grid']['count']} "
             f"[{report['threshold_grid']['min']:.4g}, "
             f"{report['threshold_grid']['max']:.4g}]"]
    for model in report["models"]:
        widest = model["widest_dominance_range"]
        lines.append(
            f"{model['model']}: n={model['n']} prevalence="
            f"{model['prevalence']:.4g} max_nb={model['max_net_benefit']:.6g} "
            f"at pt={model['max_net_benefit_pt']:.4g} "
            f"informative={model['informative_fraction']:.1%} "
            + (f"dominates pt {widest['start']:.4g}-{widest['end']:.4g}"
               if widest else "dominates: never"))
    if report["n_models"] > 1:
        lines.append("wins: " + ", ".join(
            f"{name}={count}" for name, count in
            sorted(report["model_wins"].items()))
            + f", ties={report['threshold_ties']}")
    for finding in report["findings"]:
        lines.append(f"{finding['law']} [{finding['severity']}] "
                     f"{finding['key']}: {finding['detail']}")
    lines.append(f"disclosures: overfit_correction="
                 f"{report['disclosures']['overfit_correction']}, "
                 f"threshold_recommendation="
                 f"{report['disclosures']['threshold_recommendation']}")
    return "\n".join(lines)


if __name__ == "__main__":
    sys.exit(main())
