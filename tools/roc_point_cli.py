#!/usr/bin/env python3
"""roc_point_cli.py - ROC operating points (Youden J, fixed-FPR) with CI tables.

Pure stdlib, offline, read-only, no clock, no network. Input is JSONL (or a JSON
list / ``{"records": [...]}`` wrapper) of scored examples, one per line, using the
same key aliases as ``tools/roc_auc_trap_cli.py`` so one scored-runs file feeds
both tools::

    {"score": 0.8724, "label": 1}
    {"probability": 0.19, "true": false, "group": "hard"}

Score aliases ``score``/``pred``/``probability``; label aliases
``label``/``true``/``y`` (0/1 or bool); optional stratum under
``group``/``stratum``/``difficulty``/``slice``. A record is flagged positive when
``score >= threshold``.

WHY THIS EXISTS
---------------
``tools/roc_auc_trap_cli.py`` answers "how well does the model rank?" (AUC,
bootstrap CI, the curve). ``tools/f1_threshold_sweep.py`` answers "where is F1
best?". Neither answers the question a deployed gate actually has to answer:
**what threshold do we ship, and how uncertain is it?** A case study reporting an
AUC and a 0.5 cutoff reports neither a discriminative result nor a defensible
operating point.

The rules implemented here are the two the literature and reviewers ask for:

* **Youden index** ``J = sensitivity + specificity - 1``, the maximum vertical
  distance between the ROC curve and the chance diagonal, and the cut-point
  attaining it. Youden, "Index for rating diagnostic tests", *Cancer* 32(1) 1973,
  doi:10.1002/1097-0142(197307)32:1<150::AID-CNCR2820320115>3.0.CO;2-3. Its
  uncertainty is a separate problem from the AUC's: Fluss, Faraggi & Reiser,
  "Estimation of the Youden Index and its associated cutoff point",
  *Biomometrical Journal* 47(4) 2005, doi:10.1002/bimj.200410109, show the
  cut-point estimate stays noisy even when J looks stable. Bootstrap CIs for J
  and its cut-point: <https://pmc.ncbi.nlm.nih.gov/articles/PMC4834986/>,
  <https://pmc.ncbi.nlm.nih.gov/articles/PMC8991305/>.
* **Fixed-target constraints** (``--rule fpr=0.05``, ``spec=0.95``,
  ``sens=0.90``): most sensitivity available at a bounded false-positive rate
  (review queues), or most specificity at a required recall (safety gates).
  Zhu, Lapointe & Carpenter, "What is the optimal cut-point for a diagnostic
  test?", *Epidemiology* 2013, <https://pmc.ncbi.nlm.nih.gov/articles/PMC4931251/>,
  is the point: Youden is the *equal-cost* answer, and a decision with asymmetric
  costs must constrain one axis instead. ``--rule close`` (nearest to the
  (0, 1) corner) is the third convention that paper compares them against.

Because a cut-point chosen on the evaluation set is itself a fitted quantity,
every reported number carries an interval: Wilson score intervals for
sensitivity, specificity and flag rate at the *chosen* threshold (Wilson 1927,
the form recommended by Brown, Cai & DasGupta, "Interval Estimation for a
Binomial Proportion", *Statistical Science* 2001, doi:10.1214/ss/1009213269), and
stratified percentile bootstrap intervals for the threshold itself and for the
metrics at each resample's *own* optimum - the part that quantifies cut-point
instability, which a pointwise interval cannot express.

WHAT THIS DOES NOT DUPLICATE
----------------------------
AUC / Mann-Whitney: ``tools/roc_auc_trap_cli.py``. F1 / MCC cutoffs:
``tools/f1_threshold_sweep.py``. Net benefit over threshold *probabilities*:
``tools/decision_curve_cli.py``. Two-model comparison at one cutoff:
``tools/bootstrap_compare_cli.py``, ``tools/mcnemar_exact.py``. This tool owns the
single-model operating-point axis: rule -> threshold -> sens/spec/flag-rate ->
interval table.

SEMANTICS (schema ``l3-portfolio/roc-point/v1``)
------------------------------------------------
``L1`` thresholds are the observed distinct scores, descending, plus one
synthetic ``flag-none`` point (threshold ``null``) as the ROC/sweep endpoint;
rule selection considers real thresholds only, so ``fpr=0`` is satisfiable only
by a top score that no negative reaches; a record is flagged iff
``score >= threshold``.
``L2`` sens = TP/P, spec = TN/N, FPR = 1 - spec, J = sens + spec - 1,
PPV = TP/(TP+FP) (``null`` when nothing is flagged), NPV = TN/(TN+FN) (``null``
when everything is flagged), flag rate = (TP+FP)/n. Cells and ratios are exact
``Fraction``; floats appear only at render, so ``fpr=0.05`` compares as 1/20 and
never as its binary float.
``L3`` ties break deterministically: maximize the objective, then flag fewer
records, then prefer the higher threshold; ``flag-none`` sorts highest.
``L4`` a fixed target is a constraint, not a trade: when no grid point meets it
the rule reports ``reachable: false`` with the closest achievable value and the
gate fails, instead of silently returning the nearest miss.
``L5`` Wilson intervals take z from ``NormalDist().inv_cdf``, so ``--level`` is
not limited to a lookup table; bounds are IEEE floats (point estimates stay
Fractions).
``L6`` the bootstrap is stratified - positives and negatives resampled
separately, class sizes fixed, matching ``tools/roc_auc_trap_cli.py``. Resamples
where a rule is unreachable or has an empty TP/TN cell are counted and reported,
never silently dropped.
``L7`` output is deterministic for a fixed ``--seed`` and byte-identical across
reruns; ``--format json`` is strict RFC 8259 (``allow_nan=False``).
``L8`` reads from and writes to a protected archive (``~/ZWork``, ``~/Probate``,
``koopa:/mnt/backup``) are refused before touching the filesystem.

Exit codes: ``0`` ok, ``1`` a gate failed or the self-audit found a defect,
``2`` input/usage error, ``3`` no usable records (single class).
"""

import argparse
import csv
import io
import json
import os
import random
import re
import sys
from fractions import Fraction
from pathlib import Path
from statistics import NormalDist

SCHEMA = "l3-portfolio/roc-point/v1"
RC_OK, RC_GATE, RC_INPUT, RC_EMPTY = 0, 1, 2, 3

_SCORE_KEYS = ("score", "pred", "probability")
_LABEL_KEYS = ("label", "true", "y")
_GROUP_KEYS = ("group", "stratum", "difficulty", "slice")
_PROTECTED = (r"/ZWork(/|$)", r"/Probate(/|$)", r"^koopa:/mnt/backup")
_TRUE = ("1", "true", "yes")


class InputError(Exception):
    pass


class EmptyData(Exception):
    pass


def _num(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _label_of(item):
    for key in _LABEL_KEYS:
        if key not in item:
            continue
        raw = item[key]
        if isinstance(raw, bool):
            return 1 if raw else 0
        if isinstance(raw, int) and raw in (0, 1):
            return raw
        if isinstance(raw, str) and raw.strip().lower() in _TRUE + ("0", "false", "no"):
            return 1 if raw.strip().lower() in _TRUE else 0
        raise ValueError(f"label {raw!r} is not binary")
    raise ValueError(f"no label key under {'/'.join(_LABEL_KEYS)}")


def parse_records(text):
    """Normalize JSONL / JSON list / {"records": [...]} into [(score, label, group)]."""
    if not text.strip():
        raise EmptyData("input is empty")
    items = None
    head = text.lstrip()[0]
    if head in "[{":
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError:
            parsed = None
        if isinstance(parsed, list):
            items = parsed
        elif isinstance(parsed, dict) and isinstance(parsed.get("records"), list):
            items = parsed["records"]
    if items is None:
        items = []
        for lineno, line in enumerate(text.splitlines(), 1):
            if not line.strip():
                continue
            try:
                items.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise InputError(f"line {lineno}: bad JSON: {exc}") from exc
    records = []
    for index, item in enumerate(items, 1):
        if not isinstance(item, dict):
            raise InputError(f"record {index}: expected an object")
        score = next((item[k] for k in _SCORE_KEYS if _num(item.get(k))), None)
        if score is None:
            raise InputError(f"record {index}: no numeric score under "
                             f"{'/'.join(_SCORE_KEYS)}")
        try:
            label = _label_of(item)
        except ValueError as exc:
            raise InputError(f"record {index}: {exc}") from exc
        group = next((str(item[k]) for k in _GROUP_KEYS
                      if isinstance(item.get(k), (str, int))), "all")
        records.append((float(score), label, group))
    if not records:
        raise EmptyData("no scored records parsed")
    return records


class Point:
    """One operating point: flag iff score >= threshold (None = flag none)."""

    __slots__ = ("threshold", "tp", "fp", "tn", "fn", "npos", "nneg", "n")

    def __init__(self, threshold, tp, fp, tn, fn, npos, nneg, n):
        self.threshold = threshold
        self.tp, self.fp, self.tn, self.fn = tp, fp, tn, fn
        self.npos, self.nneg, self.n = npos, nneg, n

    @property
    def flagged(self):
        return self.tp + self.fp

    @property
    def sens(self):
        return Fraction(self.tp, self.npos)

    @property
    def spec(self):
        return Fraction(self.tn, self.nneg)

    @property
    def fpr(self):
        return 1 - self.spec

    @property
    def j(self):
        return self.sens + self.spec - 1

    @property
    def ppv(self):
        return Fraction(self.tp, self.flagged) if self.flagged else None

    @property
    def npv(self):
        den = self.tn + self.fn
        return Fraction(self.tn, den) if den else None

    @property
    def flag_rate(self):
        return Fraction(self.flagged, self.n)


def build_grid(records):
    """Exact sweep: flag-none point plus one point per distinct score, descending."""
    npos = sum(1 for _, l, _ in records if l == 1)
    nneg = len(records) - npos
    if npos == 0 or nneg == 0:
        raise EmptyData("need both classes present")
    pos_by, neg_by = {}, {}
    for s, l, _ in records:
        bucket = pos_by if l == 1 else neg_by
        bucket[s] = bucket.get(s, 0) + 1
    points = [Point(None, 0, 0, nneg, npos, npos, nneg, len(records))]
    tp = fp = 0
    for t in sorted(pos_by.keys() | neg_by.keys(), reverse=True):
        tp += pos_by.get(t, 0)
        fp += neg_by.get(t, 0)
        points.append(Point(t, tp, fp, nneg - fp, npos - tp, npos, nneg, len(records)))
    return points


RULE_KINDS = ("youden", "fpr", "spec", "sens", "close")


def parse_rule(spec):
    if "=" in spec:
        kind, _, raw = spec.partition("=")
        kind = kind.strip().lower()
        try:
            target = Fraction(raw.strip())
        except (ValueError, ZeroDivisionError) as exc:
            raise InputError(f"rule {spec!r}: target is not a number") from exc
        if kind not in ("fpr", "spec", "sens") or not Fraction(0) <= target <= Fraction(1):
            raise InputError(f"rule {spec!r}: want fpr|spec|sens=T with T in [0, 1]")
        return (kind, target)
    kind = spec.strip().lower()
    if kind not in ("youden", "close"):
        raise InputError(f"rule {spec!r}: want {'|'.join(RULE_KINDS)} or fpr|spec|sens=T")
    return (kind, None)


def rule_label(kind, target):
    if target is None:
        return kind
    return f"{kind}<={target}" if kind == "fpr" else f"{kind}>={target}"


def _thr_rank(point):
    return float("inf") if point.threshold is None else point.threshold


def select_point(points, kind, target):
    """Return (point, reachable, best_target_achieved). Exact Fractions.

    Candidates are the real observed thresholds only: flag-none is a ROC curve
    endpoint, not a shippable cut-point (Fluss et al. 2005 confine the estimate
    to the observed score range). Without this, every target in [0, 1] would be
    trivially 'reachable' by shipping nothing and the gate could never fail.
    """
    points = [p for p in points if p.threshold is not None]
    if kind == "youden":
        obj = lambda p: p.j
        ok = lambda p: True   # flag-none excluded above: it would trivially
        # win every fixed-target constraint by shipping nothing (sklearn's
        # roc_curve keeps it as a curve endpoint only, never as a chosen cut).
    elif kind == "close":
        obj = lambda p: -(p.fpr ** 2 + (1 - p.sens) ** 2)
        ok = lambda p: True
    elif kind == "fpr":
        obj = lambda p: p.sens
        ok = lambda p: p.fpr <= target
    elif kind == "spec":
        obj = lambda p: p.sens
        ok = lambda p: p.spec >= target
    elif kind == "sens":
        obj = lambda p: p.spec
        ok = lambda p: p.sens >= target
    else:
        raise InputError(f"unknown rule {kind!r}")
    feasible = [p for p in points if ok(p)]
    pool = feasible if feasible else points
    best = max(pool, key=lambda p: (obj(p), -p.flagged, _thr_rank(p)))
    if feasible:
        return best, True, (obj(best) if target is None else target)
    if kind == "fpr":
        achieved = min(p.fpr for p in points)
    elif kind == "spec":
        achieved = max(p.spec for p in points)
    elif kind == "sens":
        achieved = max(p.sens for p in points)
    else:
        achieved = obj(best)
    return best, False, achieved


def mann_whitney_auc(records):
    """P(pos strictly > neg) + ties/2 as an exact Fraction."""
    import bisect
    neg = sorted(s for s, l, _ in records if l == 0)
    pos = [s for s, l, _ in records if l == 1]
    halves = 0
    for s in pos:
        lo = bisect.bisect_left(neg, s)
        hi = bisect.bisect_right(neg, s)
        halves += 2 * lo + (hi - lo)
    return Fraction(halves, 2 * len(pos) * len(neg))


def wilson(successes, trials, z):
    """Brown-Cai-DasGupta Wilson score interval; (None, None) when trials == 0."""
    if trials <= 0:
        return None, None
    phat = successes / trials
    den = 1 + z * z / trials
    centre = (phat + z * z / (2 * trials)) / den
    half = (z / den) * ((phat * (1 - phat) / trials + z * z / (4 * trials * trials)) ** 0.5)
    return max(0.0, centre - half), min(1.0, centre + half)


def z_for(level):
    if not Fraction(0) < Fraction(level) < Fraction(1):
        raise InputError(f"--level {level!r} must be inside (0, 1)")
    return NormalDist().inv_cdf(1 - (1 - float(level)) / 2)


def decimate(points, grid_max):
    """Keep rank-exact endpoints and flag-none; quantile-thin the interior.

    Threshold *selection* always runs on the full grid (the optimum may sit
    anywhere); decimation only bounds the sweep CSV / SVG row count.
    """
    if len(points) <= grid_max:
        return list(points)
    keep = {0, 1, len(points) - 1}
    interior = len(points) - 2
    step = max(1, interior // (grid_max - 3))
    for i in range(1, len(points) - 1, step):
        keep.add(i)
    return [points[i] for i in sorted(keep)]


def stratified_bootstrap(records, rules, reps, seed):
    """Resample positives and negatives separately (class sizes fixed).

    Returns per-rule lists of chosen Points (a rep counts toward a rule only
    when that rule is reachable with non-empty TP/TN cells), one AUC per
    class-valid resample, and a per-rule skip count (never silent).
    """
    pos = [s for s, l, _ in records if l == 1]
    neg = [s for s, l, _ in records if l == 0]
    rng = random.Random(seed)
    picks = {rule_label(k, t): [] for k, t in rules}
    aucs = []
    skipped = {rule_label(k, t): 0 for k, t in rules}
    for _ in range(reps):
        samp = ([(s, 1, "all") for s in rng.choices(pos, k=len(pos))]
                + [(s, 0, "all") for s in rng.choices(neg, k=len(neg))])
        try:
            grid = build_grid(samp)
        except EmptyData:
            for label in skipped:
                skipped[label] += 1
            continue
        aucs.append(mann_whitney_auc(samp))
        for kind, target in rules:
            label = rule_label(kind, target)
            point, reachable, _ = select_point(grid, kind, target)
            if not reachable or point.tp == 0 or point.tn == 0:
                skipped[label] += 1
                continue
            picks[label].append(point)
    return picks, aucs, skipped


def percentile(values, q):
    """Linear-interpolated percentile (sklearn 'linear' equivalent, stdlib)."""
    if not values:
        return None
    s = sorted(values)
    if len(s) == 1:
        return s[0]
    pos = (len(s) - 1) * q
    lo = int(pos)
    hi = min(lo + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (pos - lo)


def point_dict(point, z):
    lo_s, hi_s = wilson(point.tp, point.npos, z)
    lo_p, hi_p = wilson(point.tn, point.nneg, z)
    lo_f, hi_f = wilson(point.flagged, point.n, z)
    return {
        "threshold": None if point.threshold is None else point.threshold,
        "flag_none": point.threshold is None,
        "sens": float(point.sens), "spec": float(point.spec),
        "fpr": float(point.fpr), "j": float(point.j),
        "ppv": None if point.ppv is None else float(point.ppv),
        "npv": None if point.npv is None else float(point.npv),
        "flag_rate": float(point.flag_rate),
        "tp": point.tp, "fp": point.fp, "tn": point.tn, "fn": point.fn,
        "sens_ci": [lo_s, hi_s], "spec_ci": [lo_p, hi_p], "flag_rate_ci": [lo_f, hi_f],
    }


def analyze(records, rules, z, level, reps, seed, grid_max):
    """Full analysis over all records; returns the payload dict."""
    grid = build_grid(records)
    auc = mann_whitney_auc(records)
    n = len(records)
    npos = sum(1 for _, l, _ in records if l == 1)
    out_rules = []
    boots, aucs, skips = (None, [], {})
    if reps > 0:
        boots, aucs, skips = stratified_bootstrap(records, rules, reps, seed)
    for kind, target in rules:
        label = rule_label(kind, target)
        point, reachable, achieved = select_point(grid, kind, target)
        entry = {
            "rule": label, "rule_kind": kind,
            "target": None if target is None else float(target),
            "reachable": reachable,
            "achieved_target": float(achieved),
            "point": point_dict(point, z),
        }
        if reachable:
            entry["gate"] = "pass"
        else:
            entry["gate"] = "fail"
            entry["note"] = (f"no grid point meets {label}; closest achievable "
                             f"{kind} is {float(achieved)}")
        if boots is not None:
            samples = boots[label]
            thr = [p.threshold for p in samples if p.threshold is not None]
            entry["bootstrap"] = {
                "reps": reps,
                "usable": len(samples),
                "skipped": skips[label],
                "threshold_ci": [percentile(thr, 0.025), percentile(thr, 0.975)] if thr else [None, None],
                "threshold_spread": (round(percentile(thr, 0.975) - percentile(thr, 0.025), 6)
                                     if thr else None),
                "j_ci": [percentile([float(p.j) for p in samples], 0.025),
                         percentile([float(p.j) for p in samples], 0.975)] if samples else [None, None],
                "sens_ci": [percentile([float(p.sens) for p in samples], 0.025),
                            percentile([float(p.sens) for p in samples], 0.975)] if samples else [None, None],
                "spec_ci": [percentile([float(p.spec) for p in samples], 0.025),
                            percentile([float(p.spec) for p in samples], 0.975)] if samples else [None, None],
            }
        out_rules.append(entry)
    auc_ci = None
    if aucs:
        auc_ci = [percentile([float(a) for a in aucs], 0.025),
                  percentile([float(a) for a in aucs], 0.975)]
    return {
        "schema": SCHEMA,
        "n": n, "npos": npos, "nneg": n - npos,
        "grid_points": len(grid),
        "level": level, "z": z,
        "auc": float(auc), "auc_ci": auc_ci,
        "bootstrap_reps": reps, "bootstrap_seed": seed,
        "rules": out_rules,
        "grid": [point_dict(p, z) for p in decimate(grid, grid_max)],
    }


def analyze_grouped(records, rules, z, level, reps, seed, grid_max):
    """Per-stratum analysis plus the pooled result (records carry groups)."""
    groups = {}
    for rec in records:
        groups.setdefault(rec[2], []).append(rec)
    pooled = analyze(records, rules, z, level, reps, seed, grid_max)
    strata = []
    if len(groups) > 1:
        for name in sorted(groups):
            try:
                row = analyze(groups[name], rules, z, level, min(reps, 500), seed,
                              grid_max)
            except EmptyData as exc:
                strata.append({"group": name, "n": len(groups[name]),
                               "error": str(exc)})
                continue
            row.pop("grid", None)
            row["group"] = name
            strata.append(row)
    pooled["strata"] = strata
    return pooled


def self_audit(records, result, z, level):
    """Independent brute-force recount; returns a list of defect strings.

    Recomputes every reported cell by scanning all records per threshold - the
    O(n^2) path - so an off-by-one in the two-pointer grid builder cannot hide.
    """
    defects = []
    n = len(records)
    npos = sum(1 for _, l, _ in records if l == 1)
    nneg = n - npos
    if result["n"] != n or result["npos"] != npos:
        defects.append("pooled counts disagree with records")
    if not Fraction(0) <= Fraction(result["auc"]).limit_denominator(10 ** 9) <= 1:
        defects.append("AUC outside [0, 1]")
    thresholds = sorted({s for s, _, _ in records}, reverse=True)

    def brute(t):
        if t is None:
            return Point(None, 0, 0, nneg, npos, npos, nneg, n)
        tp = fp = tn = fn = 0
        for s, l, _ in records:
            flagged = s >= t
            if l == 1:
                tp, fn = (tp + 1, fn) if flagged else (tp, fn + 1)
            else:
                fp, tn = (fp + 1, tn) if flagged else (fp, tn + 1)
        return Point(t, tp, fp, tn, fn, npos, nneg, n)

    def check_point(pd, tag):
        p = brute(pd["threshold"])
        if (p.tp, p.fp, p.tn, p.fn) != (pd["tp"], pd["fp"], pd["tn"], pd["fn"]):
            defects.append(f"{tag}: cell counts disagree with brute force")
        for key, val in (("sens", p.sens), ("spec", p.spec), ("j", p.j),
                         ("fpr", p.fpr), ("flag_rate", p.flag_rate)):
            if abs(pd[key] - float(val)) > 1e-12:
                defects.append(f"{tag}: {key} disagrees with brute force")
        if pd["ppv"] is not None and abs(pd["ppv"] - float(p.ppv)) > 1e-12:
            defects.append(f"{tag}: ppv disagrees")
        if pd["npv"] is not None and abs(pd["npv"] - float(p.npv)) > 1e-12:
            defects.append(f"{tag}: npv disagrees")
        for ci_key, point_key, num, den in (("sens_ci", "sens", p.tp, p.npos),
                                            ("spec_ci", "spec", p.tn, p.nneg),
                                            ("flag_rate_ci", "flag_rate", p.flagged, n)):
            lo_hi = pd[ci_key]
            lo, hi = wilson(num, den, z)
            if (lo_hi[0] is None) != (lo is None):
                defects.append(f"{tag}: {ci_key} nullness disagrees")
                continue
            if lo is None:
                continue
            if abs(lo_hi[0] - lo) > 1e-9 or abs(lo_hi[1] - hi) > 1e-9:
                defects.append(f"{tag}: {ci_key} bounds disagree")
            if not lo_hi[0] <= lo_hi[1] + 1e-12:
                defects.append(f"{tag}: {ci_key} CI ordering broken")
            if not (lo_hi[0] - 1e-12 <= pd[point_key] <= lo_hi[1] + 1e-12):
                defects.append(f"{tag}: {ci_key} does not contain the point estimate")

    for entry in result["rules"]:
        kind, target = entry["rule_kind"], None
        if entry["target"] is not None:
            target = Fraction(entry["target"]).limit_denominator(10 ** 9)
        grid = build_grid(records)
        point, reachable, _ = select_point(grid, kind, target)
        if point.threshold != entry["point"]["threshold"]:
            defects.append(f"{entry['rule']}: rule winner disagrees with recount")
        if reachable != entry["reachable"]:
            defects.append(f"{entry['rule']}: reachability disagrees")
        check_point(entry["point"], entry["rule"])
    lo_point = brute(min(thresholds))
    if lo_point.tp != npos or lo_point.tn != 0:
        defects.append("lowest threshold does not flag everything")
    fn_point = result["grid"][0]
    if not fn_point["flag_none"] or fn_point["sens"] != 0.0 or fn_point["spec"] != 1.0:
        defects.append("grid does not start at flag-none (sens 0 / spec 1)")
    return defects


def fmt(v, nd=4):
    return "n/a" if v is None else f"{v:.{nd}f}"


def fmt_ci(ci, nd=4):
    if ci is None or ci[0] is None:
        return "n/a"
    return f"[{ci[0]:.{nd}f}, {ci[1]:.{nd}f}]"


def thr_str(pd):
    return "flag-none" if pd["flag_none"] else fmt(pd["threshold"], 6)


def render_text(result):
    L = []
    L.append(f"ROC operating points ({SCHEMA})")
    L.append(f"n={result['n']} pos={result['npos']} neg={result['nneg']} "
             f"grid={result['grid_points']} level={fmt(result['level'], 3)}")
    L.append(f"AUC={fmt(result['auc'])} CI={fmt_ci(result['auc_ci'])} "
             f"bootstrap reps={result['bootstrap_reps']} seed={result['bootstrap_seed']}")
    for e in result["rules"]:
        pd = e["point"]
        L.append("")
        gate = "PASS" if e["gate"] == "pass" else "FAIL"
        L.append(f"rule {e['rule']} [{gate}]  threshold={thr_str(pd)}")
        if e["gate"] == "fail":
            L.append(f"  {e['note']}")
        L.append(f"  sens={fmt(pd['sens'])} {fmt_ci(pd['sens_ci'])}   "
                 f"spec={fmt(pd['spec'])} {fmt_ci(pd['spec_ci'])}")
        L.append(f"  fpr ={fmt(pd['fpr'])}   J={fmt(pd['j'])}   "
                 f"PPV={fmt(pd['ppv'])} NPV={fmt(pd['npv'])}")
        L.append(f"  flag-rate={fmt(pd['flag_rate'])} {fmt_ci(pd['flag_rate_ci'])}  "
                 f"TP={pd['tp']} FP={pd['fp']} TN={pd['tn']} FN={pd['fn']}")
        if "bootstrap" in e:
            b = e["bootstrap"]
            L.append(f"  bootstrap usable={b['usable']}/{b['reps']} skipped={b['skipped']}")
            L.append(f"  threshold CI={fmt_ci(b['threshold_ci'])} "
                     f"spread={fmt(b['threshold_spread'])}")
            L.append(f"  J CI={fmt_ci(b['j_ci'])}  sens CI={fmt_ci(b['sens_ci'])}  "
                     f"spec CI={fmt_ci(b['spec_ci'])}")
    for row in result.get("strata", []):
        L.append("")
        L.append(f"-- group {row.get('group')} --")
        if "error" in row:
            L.append(f"  skipped: {row['error']}")
            continue
        L.append(f"  n={row['n']} AUC={fmt(row['auc'])} {fmt_ci(row['auc_ci'])}")
        for e in row["rules"]:
            pd = e["point"]
            L.append(f"  {e['rule']}: thr={thr_str(pd)} sens={fmt(pd['sens'])} "
                     f"spec={fmt(pd['spec'])} J={fmt(pd['j'])}")
    return "\n".join(L)


def render_md(result):
    L = [f"## ROC operating points (`{SCHEMA}`)", ""]
    L.append(f"n={result['n']} (pos {result['npos']} / neg {result['nneg']}), "
             f"grid {result['grid_points']} points, level {fmt(result['level'], 3)}. "
             f"AUC {fmt(result['auc'])} {fmt_ci(result['auc_ci'])}.")
    L.append("")
    L.append("| rule | gate | threshold | sens | sens CI | spec | spec CI | "
             "fpr | J | flag rate | threshold CI (boot) |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|")
    for e in result["rules"]:
        pd = e["point"]
        b = e.get("bootstrap", {})
        L.append(f"| {e['rule']} | {e['gate']} | {thr_str(pd)} | {fmt(pd['sens'])} | "
                 f"{fmt_ci(pd['sens_ci'])} | {fmt(pd['spec'])} | {fmt_ci(pd['spec_ci'])} | "
                 f"{fmt(pd['fpr'])} | {fmt(pd['j'])} | {fmt(pd['flag_rate'])} | "
                 f"{fmt_ci(b.get('threshold_ci'))} |")
    for e in result["rules"]:
        if e["gate"] == "fail":
            L.append("")
            L.append(f"> **{e['rule']}**: {e['note']}")
    if result.get("strata"):
        L.append("")
        L.append("| group | n | AUC | youden thr | youden sens | youden spec |")
        L.append("|---|---|---|---|---|---|")
        for row in result["strata"]:
            if "error" in row:
                L.append(f"| {row['group']} | {row['n']} | - | skipped: {row['error']} | | |")
                continue
            y = next((x for x in row["rules"] if x["rule_kind"] == "youden"), row["rules"][0])
            pd = y["point"]
            L.append(f"| {row['group']} | {row['n']} | {fmt(row['auc'])} | "
                     f"{thr_str(pd)} | {fmt(pd['sens'])} | {fmt(pd['spec'])} |")
    return "\n".join(L)


def write_sweep(result, path):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["threshold", "flag_none", "tp", "fp", "tn", "fn",
                "sens", "spec", "fpr", "j", "ppv", "npv", "flag_rate"])
    for pd in result["grid"]:
        w.writerow(["" if pd["flag_none"] else repr(pd["threshold"]),
                    int(pd["flag_none"]), pd["tp"], pd["fp"], pd["tn"], pd["fn"],
                    f"{pd['sens']:.6f}", f"{pd['spec']:.6f}", f"{pd['fpr']:.6f}",
                    f"{pd['j']:.6f}",
                    "" if pd["ppv"] is None else f"{pd['ppv']:.6f}",
                    "" if pd["npv"] is None else f"{pd['npv']:.6f}",
                    f"{pd['flag_rate']:.6f}"])
    Path(path).write_text(buf.getvalue(), encoding="utf-8")


def _xesc(s):
    """XML-escape text nodes (rule labels carry '<' and '>=' verbatim)."""
    return (str(s).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;"))


def write_svg(result, path):
    pts = result["grid"]
    w, h, pad = 520, 520, 52
    def X(f):
        return pad + f * (w - 2 * pad)
    def Y(f):
        return h - pad - f * (h - 2 * pad)
    body = [f'<polyline fill="none" stroke="#1f77b4" stroke-width="2" points="'
            + " ".join(f"{X(p['fpr']):.1f},{Y(p['sens']):.1f}" for p in pts) + '"/>',
            f'<line x1="{X(0)}" y1="{Y(0)}" x2="{X(1)}" y2="{Y(1)}" '
            'stroke="#999" stroke-dasharray="4 4"/>']
    for i, e in enumerate(result["rules"]):
        pd = e["point"]
        cx, cy = X(pd["fpr"]), Y(pd["sens"])
        body.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="5" fill="#d62728"/>')
        body.append(f'<text x="{cx + 8:.1f}" y="{cy - 6 - 14 * i:.1f}" '
                    f'font-size="12" fill="#d62728">{_xesc(e["rule"])} @ '
                    f'{_xesc(thr_str(pd))}</text>')
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
           f'viewBox="0 0 {w} {h}" role="img" aria-label="ROC curve with selected '
           f'operating points"><rect width="{w}" height="{h}" fill="white"/>'
           f'<rect x="{pad}" y="{pad}" width="{w - 2 * pad}" height="{h - 2 * pad}" '
           f'fill="none" stroke="#333"/>'
           f'<text x="{w / 2}" y="{h - 14}" text-anchor="middle" font-size="13">'
           f'1 - specificity</text>'
           f'<text x="14" y="{h / 2}" font-size="13" transform="rotate(-90 14 {h / 2})">'
           f'sensitivity</text>' + "".join(body) + "</svg>")
    Path(path).write_text(svg, encoding="utf-8")


def guard_path(raw, kind="read"):
    """Refuse protected archives before touching the filesystem."""
    probe = os.path.abspath(raw) if not raw.startswith("koopa:") else raw
    for pat in _PROTECTED:
        if re.search(pat, probe):
            raise InputError(f"{kind} {raw!r} is inside a protected archive")


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="roc_point_cli.py",
        description="ROC operating points (Youden J, fixed-FPR/sens/spec) "
                    "with Wilson + stratified-bootstrap CI tables.")
    ap.add_argument("input", help="JSONL / JSON list of {score, label[, group]}")
    ap.add_argument("--rule", action="append", default=[],
                    help="youden|close|fpr=T|spec=T|sens=T (repeatable; "
                         "default youden + fpr=0.05)")
    ap.add_argument("--level", default="0.95", help="CI level in (0,1)")
    ap.add_argument("--reps", type=int, default=2000,
                    help="bootstrap reps (0 disables)")
    ap.add_argument("--seed", type=int, default=13)
    ap.add_argument("--grid-max", type=int, default=2000,
                    help="max rows in --sweep/--svg (selection unaffected)")
    ap.add_argument("--group", action="store_true", help="per-stratum tables")
    ap.add_argument("--format", choices=("text", "md", "json"), default="text")
    ap.add_argument("--out", help="write output here instead of stdout")
    ap.add_argument("--sweep", metavar="CSV", help="write the full sweep table")
    ap.add_argument("--svg", help="write a marked-up ROC SVG")
    ap.add_argument("--no-audit", action="store_true",
                    help="skip the O(n^2) self-audit (not recommended)")
    args = ap.parse_args(argv)
    try:
        guard_path(args.input)
        for out in (args.out, args.sweep, args.svg):
            if out:
                guard_path(out, "write")
        try:
            level = float(Fraction(args.level))
        except (ValueError, ZeroDivisionError) as exc:
            raise InputError(f"--level {args.level!r} is not a number") from exc
        z = z_for(args.level)
        if args.reps < 0:
            raise InputError("--reps must be >= 0")
        if args.grid_max < 5:
            raise InputError("--grid-max must be >= 5")
        rules = [parse_rule(r) for r in args.rule] or [("youden", None), ("fpr", Fraction(1, 20))]
        labels = [rule_label(k, t) for k, t in rules]
        if len(set(labels)) != len(labels):
            raise InputError("duplicate rules")
        text = Path(args.input).read_text(encoding="utf-8")
        records = parse_records(text)
        result = (analyze_grouped(records, rules, z, level, args.reps, args.seed,
                                  args.grid_max) if args.group
                  else analyze(records, rules, z, level, args.reps, args.seed,
                               args.grid_max))
        defects = [] if args.no_audit else self_audit(records, result, z, level)
        result["audit"] = {"checked": not args.no_audit, "defects": defects}
        if args.sweep:
            write_sweep(result, args.sweep)
        if args.svg:
            write_svg(result, args.svg)
        if args.format == "json":
            body = json.dumps(result, allow_nan=False, sort_keys=True, indent=1)
        elif args.format == "md":
            body = render_md(result)
        else:
            body = render_text(result)
        if args.out:
            Path(args.out).write_text(body + "\n", encoding="utf-8")
        else:
            print(body)
        gate_fail = any(e["gate"] == "fail" for e in result["rules"])
        if defects:
            print("SELF-AUDIT DEFECTS:\n  " + "\n  ".join(defects), file=sys.stderr)
            return RC_GATE
        return RC_GATE if gate_fail else RC_OK
    except InputError as exc:
        print(f"input error: {exc}", file=sys.stderr)
        return RC_INPUT
    except EmptyData as exc:
        print(f"no usable records: {exc}", file=sys.stderr)
        return RC_EMPTY
    except FileNotFoundError as exc:
        print(f"input error: {exc}", file=sys.stderr)
        return RC_INPUT


if __name__ == "__main__":
    sys.exit(main())
