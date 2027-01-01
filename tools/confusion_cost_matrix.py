#!/usr/bin/env python3
"""Cost-weighted confusion matrix CLI — pick the classification threshold that
minimizes expected cost under an ASYMMETRIC false-positive / false-negative cost
matrix, and report the confusion matrix, metrics, cost curve, Bayes closed
form, and a bootstrap cost interval at that threshold.

Pure Python standard library. No network, no third-party imports, no eval, no
file writes except ``--svg``. One scored binary prediction per row::

    {"score": 0.62, "label": 1, "group": "hard"}

Score aliases: ``score``/``probability``/``prob``/``p``/``confidence``/
``pred_score``. Label aliases: ``label``/``y``/``true``/``truth``/``target``/
``gold``/``actual`` (0/1, bool, or two literals named with --pos/--neg).
Optional id and slice fields. Inputs: JSONL, JSON array, wrapped
``{rows|data|records|items}``, bare single object, wide CSV/TSV (delimiter
sniffed), gzip, stdin.

Method sources (read before changing the algebra):
  * Bayes decision rule under asymmetric losses: choose positive iff
    p >= C_FP / (C_FP + C_FN) — statproofbook.github.io/P/bc-thr.html.
    A larger false-negative cost LOWERS the threshold; a larger false-positive
    cost RAISES it. Reported beside the empirical sweep so the gap between the
    two optima is visible, never averaged away.
  * scikit-learn, "Post-tuning the decision threshold for cost-sensitive
    learning" (scikit-learn.org/stable/auto_examples/model_selection/
    plot_cost_sensitive_learning.html) — sweep candidate thresholds on
    held-out scores and minimize C_FP*FP + C_FN*FN, as this tool does.
  * NIST, "Addressing misclassification costs in machine learning through
    asymmetric loss functions" (tsapps.nist.gov pub_id 936548) — total
    economic misclassification cost over cost ratio and threshold tau.
  * Drummond & Holte, "Cost curves: An improved method for visualizing
    classifier performance" — cost normalized against the mean of the two
    deterministic rules (the ``cost_random`` baseline reported here).

Collision map (read before this tool was written, 2026-12-31):
  * tools/confusion_stats.py — precision/recall/F1/MCC at FIXED predictions;
    no thresholds, no costs, no sweep.
  * tools/roc_auc_trap_cli.py — threshold-free ranking quality (AUC + CI);
    says nothing about which operating point to run in production.
  * tools/cost_breakdown_stacked_bar.py and the cost_* family — dollar cost
    per suite/model, not per misclassification.
Nothing in the repo sweeps thresholds against an explicit FP/FN cost matrix,
reports the confusion matrix at the cost-optimal point, or quantifies the gap
to the Bayes closed-form threshold; those are the axes this tool owns.

Laws, each pinned by tools/test_confusion_cost_matrix.py:

L1  Threshold semantics are FIXED and stated: predicted positive iff
    score >= t (inclusive). FP = negatives at or above t; FN = positives
    strictly below t. Items sharing a score cross the threshold as one atomic
    group, so no tie-break randomness can bend the confusion matrix.
L2  The sweep is EXHAUSTIVE over candidate thresholds: every unique score (the
    minimal representative of its rule class) plus one threshold above max
    (the always-negative rule). Cost(t) is constant between adjacent scores,
    so the argmin over candidates is provably global.
L3  cost(t) = C_FP*FP + C_FN*FN + C_TP*TP + C_TN*TN, computed by incremental
    update along the sorted score axis AND, under --check, by an independent
    O(n) recount per candidate (full recount when n*candidates <= 250000).
    The two paths must agree exactly; the incremental sort trick is where
    off-by-one bugs live.
L4  TP+FP+FN+TN == n identically at every candidate; counts are integers
    throughout, never re-derived from floats.
L5  The Bayes closed form t* = C_FP/(C_FP+C_FN) is reported next to the
    empirical optimum, with the cost of ACTUALLY running at t*. All-zero
    misclassification costs give t* = null, never 0/0.
L6  Deterministic tie-break among cost-equivalent rules: closest to the Bayes
    threshold first, then the smaller t. Same input -> same threshold.
L7  The bootstrap CI resamples ITEM INDICES with replacement (seeded) and
    re-selects the optimum per replicate — an interval on the cost of the
    optimal rule, the honest version of "cost at the point I deploy".
    Percentile; lo <= hi audited; --bootstrap 0 gives nulls, not fake widths.
L8  No fabrication: zero scoreable rows -> rc 3. Non-numeric score, unbinary
    label without --pos/--neg, ragged CSV, missing fields -> rc 2 with a
    1-based row number. Conflicting duplicate ids are rejected; identical
    repeats are idempotent. Undefined quotients are null, never 0.
L9  --by FIELD re-runs the pipeline per slice and reports the divergence
    saving: global-optimum cost minus the sum of per-slice optimum costs —
    what one shared threshold costs you. Slices sort by key.
L10 The SVG (cost curve + confusion matrix at the optimum) is standalone
    (role="img", <title>/<desc>), contains no "nan"/"none" text, and the
    optimal threshold painted into it re-parses from the file.
L11 --check re-runs L3/L4/L5/L6/L7/L10 plus the random-baseline identity
    cost_random = (cost(always-positive) + cost(always-negative)) / 2. Any
    finding is rc 2 and the --svg file is NOT written.
L12 Gates --max-cost (total), --min-reduction (fraction saved vs the default
    threshold), --require-better-than-default, --min-n fail rc 1. A gate on an
    UNDEFINED quantity fails: undefined is not "passed". rc 2 (input/audit)
    outranks rc 1 (gate) outranks rc 0 (pass).
"""

import argparse
import csv
import gzip
import io
import json
import math
import random
import sys
from fractions import Fraction

SCHEMA = "l3-portfolio/confusion-cost/v1"
VERSION = "1.0.0"
DEFAULT_SEED = 20270104
DEFAULT_BOOTSTRAP = 1000
RECOUNT_CAP = 250000
CURVE_MAX_POINTS = 240

ID_KEYS = ("item", "id", "example_id", "query_id", "uid")
SCORE_KEYS = ("score", "probability", "prob", "p", "confidence", "pred_score")
LABEL_KEYS = ("label", "y", "true", "truth", "target", "gold", "actual")
SLICE_KEYS = ("slice", "group", "stratum", "category", "difficulty")


class InputError(Exception):
    """Anything the user gave us that we refuse to guess about."""


# ------------------------------------------------------------------ input ----

def _read_text(path):
    """Read a file ('-' = stdin), transparently gunzipping."""
    try:
        if path == "-":
            data = sys.stdin.buffer.read()
        else:
            with open(path, "rb") as fh:
                data = fh.read()
    except OSError as exc:
        raise InputError("cannot read %s: %s" % (path, exc)) from None
    if data[:2] == b"\x1f\x8b":
        try:
            data = gzip.decompress(data)
        except OSError as exc:
            raise InputError("%s: gzip decompression failed: %s"
                             % (path, exc)) from None
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise InputError("%s: not valid UTF-8: %s" % (path, exc)) from None


def parse_jsonish(text, label):
    """JSONL / JSON array / wrapped dict / bare single object -> row dicts."""
    text = text.strip()
    if not text:
        return []
    try:
        doc = json.loads(text)
    except json.JSONDecodeError:
        doc = None
    if doc is not None:
        if isinstance(doc, dict):
            for key in ("rows", "data", "records", "items"):
                if key in doc:
                    inner = doc[key]
                    if not isinstance(inner, list):
                        raise InputError("%s: '%s' is not a list"
                                         % (label, key))
                    doc = inner
                    break
            else:
                doc = [doc]
        if not isinstance(doc, list):
            raise InputError("%s: JSON document is neither a list of rows "
                             "nor a row" % label)
        rows = []
        for i, row in enumerate(doc):
            if not isinstance(row, dict):
                raise InputError("%s row %d: expected an object, got %s"
                                 % (label, i + 1, type(row).__name__))
            rows.append(row)
        return rows
    rows = []
    for lineno, line in enumerate(text.splitlines(), start=1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            raise InputError("%s line %d: not valid JSON and not a CSV row"
                             % (label, lineno)) from None
        if not isinstance(row, dict):
            raise InputError("%s line %d: expected an object" % (label, lineno))
        rows.append(row)
    return rows


def parse_csv(text, label):
    """Wide CSV/TSV -> row dicts, sniffing , \\t ; | as delimiter."""
    sample = "\n".join(text.splitlines()[:8])
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",\t;|")
    except csv.Error:
        dialect = csv.excel
    rows = []
    header = None
    for lineno, fields in enumerate(csv.reader(io.StringIO(text), dialect),
                                    start=1):
        if not any(f.strip() for f in fields):
            continue
        if fields[0].lstrip().startswith("#"):
            continue
        if header is None:
            header = [f.strip() for f in fields]
            seen = set()
            for i, name in enumerate(header):
                if not name:
                    raise InputError("%s: CSV header column %d is blank"
                                     % (label, i + 1))
                if name.lower() in seen:
                    raise InputError("%s: duplicate CSV header column %r"
                                     % (label, name))
                seen.add(name.lower())
            continue
        if len(fields) != len(header):
            raise InputError("%s: CSV row %d has %d fields, header has %d"
                             % (label, lineno, len(fields), len(header)))
        rows.append(dict(zip(header, fields)))
    if header is None:
        raise InputError("%s: CSV has no header row" % label)
    return rows


def parse_rows(text, label):
    stripped = text.lstrip()
    while stripped.startswith("#"):
        stripped = stripped.split("\n", 1)[1].lstrip() if "\n" in stripped \
            else ""
    if not stripped:
        return []
    if stripped[:1] in ("[", "{"):
        return parse_jsonish(text, label)
    return parse_csv(text, label)


def _pick(row, keys):
    """First alias key present with a non-blank value (case-insensitive)."""
    low = {str(name).lower(): name for name in row}
    for key in keys:
        name = low.get(key)
        if name is not None and str(row[name]).strip() != "":
            return key, row[name]
    return None, None


def _num(value, where):
    if isinstance(value, bool):
        raise InputError("%s: score must be numeric, got a boolean" % where)
    if isinstance(value, (int, float)):
        v = float(value)
    else:
        try:
            v = float(str(value).strip())
        except (TypeError, ValueError):
            raise InputError("%s: score %r is not a number"
                             % (where, value)) from None
    if not math.isfinite(v):
        raise InputError("%s: score %r is not finite" % (where, value))
    return v


def _binary(value, pos, neg, where):
    """Map a raw label to 1/0. bool and 0/1 pass; other literals need
    --pos/--neg."""
    if isinstance(value, bool):
        return 1 if value else 0
    if isinstance(value, int) and value in (0, 1):
        return value
    s = str(value).strip()
    if s in ("0", "0.0"):
        return 0
    if s in ("1", "1.0"):
        return 1
    if pos is not None and s == str(pos).strip():
        return 1
    if neg is not None and s == str(neg).strip():
        return 0
    raise InputError("%s: label %r is not binary; name the classes with "
                     "--pos/--neg" % (where, value))


def build_items(rows, source, pos, neg):
    """Row dicts -> [(item_id, score, label, slice)], deduped, validated."""
    items = {}
    order = []
    for idx, row in enumerate(rows):
        where = "%s row %d" % (source, idx + 1)
        _, raw_score = _pick(row, SCORE_KEYS)
        if raw_score is None:
            raise InputError("%s: no score field (looked for %s)"
                             % (where, "/".join(SCORE_KEYS)))
        _, raw_label = _pick(row, LABEL_KEYS)
        if raw_label is None:
            raise InputError("%s: no label field (looked for %s)"
                             % (where, "/".join(LABEL_KEYS)))
        score = _num(raw_score, where)
        label = _binary(raw_label, pos, neg, where)
        _, raw_id = _pick(row, ID_KEYS)
        item_id = (str(raw_id).strip() if raw_id is not None
                   else "%s#row%d" % (source, idx))
        _, raw_slice = _pick(row, SLICE_KEYS)
        sl = str(raw_slice).strip() if raw_slice is not None else None
        rec = (score, label, sl)
        if item_id in items:
            if items[item_id][:2] != rec[:2]:
                raise InputError("%s: item %r repeated with conflicting "
                                 "score/label" % (where, item_id))
            if items[item_id][2] is None and sl is not None:
                items[item_id] = rec
            continue
        items[item_id] = rec
        order.append(item_id)
    return [(i, items[i][0], items[i][1], items[i][2]) for i in order]


def ingest(paths, pos, neg):
    """Read every input file -> unified item list; concat + dedupe."""
    items = {}
    order = []
    for path in paths:
        rows = parse_rows(_read_text(path), path)
        for item in build_items(rows, path, pos, neg):
            iid = item[0]
            if iid in items:
                if items[iid] != item[1:]:
                    raise InputError("%s: item %r conflicts with an earlier "
                                     "file" % (path, iid))
                continue
            items[iid] = item[1:]
            order.append(iid)
    return [(i,) + items[i] for i in order]


# ------------------------------------------------------------- core maths ----

def cost_of(tp, fp, fn, tn, costs):
    return (costs["fp"] * fp + costs["fn"] * fn
            + costs["tp"] * tp + costs["tn"] * tn)


def confusion_at(items, t):
    """Naive O(n) recount — the independent path of L3."""
    tp = fp = fn = tn = 0
    for _, _s, y, _sl in items:
        if _s >= t:
            if y:
                tp += 1
            else:
                fp += 1
        else:
            if y:
                fn += 1
            else:
                tn += 1
    return tp, fp, fn, tn


def candidates_for(items):
    """Every unique score ascending, plus one threshold above max
    (always-negative). Cost(t) is constant between adjacent scores, so this
    candidate set admits a proof of global optimality (L2)."""
    scores = sorted({_s for _, _s, _, _ in items})
    hi = scores[-1]
    delta = (hi - scores[0]) / 2.0 if hi > scores[0] else 0.5
    return list(scores) + [hi + delta]


def sweep(items, costs):
    """Incremental cost along the sorted score axis. Returns (curve, n_pos,
    n_neg); curve is sorted by threshold ascending.

    At the first candidate (t = min score) every item is >= t: all predicted
    positive. Recording a candidate then moves that score's items strictly
    below the line: its positives become FN, its negatives stop being FP.
    Ties cross atomically (L1)."""
    by_score = {}
    n_pos = n_neg = 0
    for _, _s, y, _sl in items:
        pos, neg = by_score.get(_s, (0, 0))
        if y:
            pos += 1
            n_pos += 1
        else:
            neg += 1
            n_neg += 1
        by_score[_s] = (pos, neg)
    scores = sorted(by_score)
    fn = 0
    fp = n_neg
    curve = []
    for s in scores:
        tp = n_pos - fn
        tn = n_neg - fp
        curve.append({"threshold": s, "tp": tp, "fp": fp, "fn": fn,
                      "tn": tn, "cost": cost_of(tp, fp, fn, tn, costs)})
        pos, neg = by_score[s]
        fn += pos
        fp -= neg
    hi = scores[-1]
    delta = (hi - scores[0]) / 2.0 if hi > scores[0] else 0.5
    curve.append({"threshold": hi + delta, "tp": 0, "fp": 0, "fn": n_pos,
                  "tn": n_neg, "cost": cost_of(0, 0, n_pos, n_neg, costs)})
    return curve, n_pos, n_neg


def bayes_threshold(costs):
    """t* = C_FP/(C_FP+C_FN); None when the misclassification matrix is
    degenerate (L5)."""
    denom = costs["fp"] + costs["fn"]
    if denom <= 0:
        return None
    return costs["fp"] / denom


def rule_at(items, t, costs):
    tp, fp, fn, tn = confusion_at(items, t)
    return {"threshold": t, "tp": tp, "fp": fp, "fn": fn, "tn": tn,
            "cost": cost_of(tp, fp, fn, tn, costs)}


def pick_optimal(curve, t_bayes):
    """Argmin cost; ties closest to the Bayes threshold, then smaller t (L6)."""
    def key(c):
        gap = (abs(c["threshold"] - t_bayes)
               if t_bayes is not None else 0.0)
        return (c["cost"], gap, c["threshold"])
    return min(curve, key=key)


def metrics(tp, fp, fn, tn):
    """Undefined quotients are None, never a fake 0.0 (L8)."""
    n = tp + fp + fn + tn
    prec = tp / (tp + fp) if tp + fp > 0 else None
    rec = tp / (tp + fn) if tp + fn > 0 else None
    if prec is None or rec is None:
        f1 = None
    elif prec + rec == 0:
        f1 = 0.0
    else:
        f1 = 2 * prec * rec / (prec + rec)
    return {"precision": prec, "recall": rec, "f1": f1,
            "accuracy": (tp + tn) / n if n else None,
            "fpr": fp / (fp + tn) if fp + tn > 0 else None,
            "fnr": fn / (fn + tp) if fn + tp > 0 else None}


def rule_block(rec, costs, n):
    return {"threshold": rec["threshold"],
            "cost": rec["cost"],
            "cost_per_item": (rec["cost"] / n) if n else None,
            "confusion": {"tp": rec["tp"], "fp": rec["fp"],
                          "fn": rec["fn"], "tn": rec["tn"]},
            "metrics": metrics(rec["tp"], rec["fp"], rec["fn"], rec["tn"])}


def _percentile(sorted_xs, q):
    pos = q * (len(sorted_xs) - 1)
    lo_i = int(math.floor(pos))
    hi_i = min(lo_i + 1, len(sorted_xs) - 1)
    frac = pos - lo_i
    return sorted_xs[lo_i] + (sorted_xs[hi_i] - sorted_xs[lo_i]) * frac


def bootstrap(items, costs, t_bayes, n_boot, seed, confidence=0.95):
    """Percentile CI on the cost of the OPTIMAL rule, optimum re-selected per
    resample (L7)."""
    alpha = 1.0 - confidence
    out = {"n_boot": n_boot, "reps_used": 0, "ci_cost": None,
           "ci_threshold": None, "confidence": round(confidence, 6)}
    if n_boot < 10:
        return out
    rng = random.Random(seed)
    m = len(items)
    cost_reps = []
    thr_reps = []
    for _ in range(n_boot):
        sample = [items[rng.randrange(m)] for _ in range(m)]
        curve, _, _ = sweep(sample, costs)
        best = pick_optimal(curve, t_bayes)
        cost_reps.append(best["cost"])
        thr_reps.append(best["threshold"])
    cost_reps.sort()
    thr_reps.sort()
    out["reps_used"] = n_boot
    out["ci_cost"] = [_percentile(cost_reps, alpha / 2.0),
                      _percentile(cost_reps, 1.0 - alpha / 2.0)]
    out["ci_threshold"] = [_percentile(thr_reps, alpha / 2.0),
                           _percentile(thr_reps, 1.0 - alpha / 2.0)]
    return out


def downsample_curve(curve, keep_threshold):
    """Keep the picture bounded (CURVE_MAX_POINTS) without losing the
    endpoints or the optimum (L10 paints the curve)."""
    if len(curve) <= CURVE_MAX_POINTS:
        return list(curve)
    keep = next((i for i, c in enumerate(curve)
                 if c["threshold"] == keep_threshold), 0)
    n_out = CURVE_MAX_POINTS - 3
    step = (len(curve) - 1) / float(n_out + 1)
    idx = {0, len(curve) - 1, keep}
    for i in range(n_out):
        idx.add(int(round(i * step)))
    return [curve[i] for i in sorted(idx)]


def score_set(items, by, costs, default_threshold, n_boot, seed,
              confidence):
    """Full report head: overall optimum + per-slice divergence (L9)."""
    t_bayes = bayes_threshold(costs)
    curve, n_pos, n_neg = sweep(items, costs)
    best = pick_optimal(curve, t_bayes)
    default_rec = rule_at(items, default_threshold, costs)
    cost_random = (curve[0]["cost"] + curve[-1]["cost"]) / 2.0
    bayes_rec = None
    if t_bayes is not None:
        bayes_rec = rule_at(items, t_bayes, costs)
    head = {
        "schema": SCHEMA, "version": VERSION, "seed": seed,
        "n": len(items), "n_pos": n_pos, "n_neg": n_neg,
        "costs": dict(costs),
        "default_threshold": default_threshold,
        "bayes_threshold": t_bayes,
        "optimal": rule_block(best, costs, len(items)),
        "default_rule": rule_block(default_rec, costs, len(items)),
        "bayes_rule": (rule_block(bayes_rec, costs, len(items))
                       if bayes_rec is not None else None),
        "cost_random": cost_random,
        "normalized_cost": ((best["cost"] / cost_random)
                            if cost_random > 0 else None),
        "reduction_vs_default": ((default_rec["cost"] - best["cost"])
                                 / default_rec["cost"]
                                 if default_rec["cost"] > 0 else None),
        "bootstrap": bootstrap(items, costs, t_bayes, n_boot, seed,
                               confidence),
        "cost_curve": downsample_curve(curve, best["threshold"]),
        "primary_curve_points": len(curve),
        "confidence": round(confidence, 6),
        "slices": [],
    }
    if by != "none":
        groups = {}
        for it in items:
            groups.setdefault(it[3], []).append(it)
        for key in sorted(groups, key=lambda k: (k is None, str(k))):
            g = groups[key]
            s_curve, s_pos, s_neg = sweep(g, costs)
            s_best = pick_optimal(s_curve, t_bayes)
            s_default = rule_at(g, default_threshold, costs)
            head["slices"].append({
                "slice": key, "n": len(g), "n_pos": s_pos, "n_neg": s_neg,
                "optimal": rule_block(s_best, costs, len(g)),
                "default_rule": rule_block(s_default, costs, len(g)),
            })
        per_slice = sum(s["optimal"]["cost"] for s in head["slices"])
        head["per_slice_cost"] = per_slice
        head["divergence_saving"] = best["cost"] - per_slice
    return head


# ---------------------------------------------------------------- audits ----

def audit_maths(head, items, costs, t_bayes):
    """L3/L4/L5/L6/L7 + random-baseline identity. Returns (findings, detail).
    Independent paths only: Fraction cost, naive recounts, full-candidate
    recounts — never re-running the same incremental loop twice."""
    findings = []
    n = len(items)
    opt = head["optimal"]
    cf = opt["confusion"]
    tp, fp, fn, tn = cf["tp"], cf["fp"], cf["fn"], cf["tn"]
    if tp + fp + fn + tn != n:
        findings.append("chosen confusion sums to %d, not n=%d"
                        % (tp + fp + fn + tn, n))
    exact = (Fraction(str(costs["fp"])) * fp + Fraction(str(costs["fn"])) * fn
             + Fraction(str(costs["tp"])) * tp
             + Fraction(str(costs["tn"])) * tn)
    if not math.isclose(float(exact), opt["cost"], rel_tol=0, abs_tol=1e-9):
        findings.append("exact Fraction cost %s != reported %r"
                        % (exact, opt["cost"]))
    recount = confusion_at(items, opt["threshold"])
    if recount != (tp, fp, fn, tn):
        findings.append("naive recount at optimum disagrees: %r vs %r"
                        % (recount, (tp, fp, fn, tn)))
    curve, _, _ = sweep(items, costs)
    candidates = len(curve)
    full = n * candidates <= RECOUNT_CAP
    if full:
        by_thr = {c["threshold"]: c["cost"] for c in curve}
        for cand in candidates_for(items):
            rtp, rfp, rfn, rtn = confusion_at(items, cand)
            want = cost_of(rtp, rfp, rfn, rtn, costs)
            got = by_thr.get(cand)
            if got is None:
                findings.append("candidate %r missing from curve" % cand)
            elif not math.isclose(want, got, rel_tol=0, abs_tol=1e-9):
                findings.append("full recount mismatch at t=%r: %r vs %r"
                                % (cand, want, got))
        detail = "full recount of %d candidates" % len(by_thr)
    else:
        detail = ("sampled recount only (n*points > %d)" % RECOUNT_CAP)
    if n and tp + fp + fn + tn == n:
        ap = curve[0] if curve[0]["threshold"] == min(
            c["threshold"] for c in curve) else None
        if ap is not None and ap["tp"] != head["n_pos"]:
            findings.append("first candidate is not all-positive")
    best_by_cost = min(curve, key=lambda c: c["cost"])
    if opt["cost"] > best_by_cost["cost"] + 1e-12:
        findings.append("chosen cost %r above curve minimum %r"
                        % (opt["cost"], best_by_cost["cost"]))
    ties = [c for c in curve
            if math.isclose(c["cost"], best_by_cost["cost"],
                            rel_tol=0, abs_tol=1e-12)]
    if t_bayes is not None:
        gap_opt = abs(opt["threshold"] - t_bayes)
        for c in ties:
            gap_c = abs(c["threshold"] - t_bayes)
            if (gap_c < gap_opt - 1e-12
                    or (math.isclose(gap_c, gap_opt, rel_tol=0,
                                     abs_tol=1e-12)
                        and c["threshold"] < opt["threshold"] - 1e-12)):
                findings.append("tie-break violated: t=%r beats t=%r"
                                % (c["threshold"], opt["threshold"]))
        want = Fraction(str(costs["fp"])) / Fraction(
            str(costs["fp"] + costs["fn"]))
        if not math.isclose(float(want), t_bayes, rel_tol=0, abs_tol=1e-12):
            findings.append("bayes threshold drifted from exact ratio")
    else:
        if costs["fp"] + costs["fn"] > 0:
            findings.append("bayes threshold null despite live costs")
    if not math.isclose((curve[0]["cost"] + curve[-1]["cost"]) / 2.0,
                        head["cost_random"], rel_tol=0, abs_tol=1e-9):
        findings.append("random baseline identity broken")
    b = head["bootstrap"]
    if b["ci_cost"] is not None and b["ci_cost"][0] > b["ci_cost"][1]:
        findings.append("bootstrap cost CI inverted")
    if (b["ci_threshold"] is not None
            and b["ci_threshold"][0] > b["ci_threshold"][1]):
        findings.append("bootstrap threshold CI inverted")
    return findings, {"recount": detail, "curve_points": candidates,
                      "ties_at_optimum": len(ties)}


def audit_svg(svg):
    """Structural check on the rendered chart (L10)."""
    low = svg.lower().replace('fill="none"', "")
    return (svg.startswith("<?xml") and svg.rstrip().endswith("</svg>")
            and "nan" not in low and "none" not in low
            and 'role="img"' in svg
            and svg.count("<rect") >= 4 and "<polyline" in svg)


# ------------------------------------------------------------------- svg ----

def _esc(t):
    return (str(t).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;"))


def render_svg(head, title):
    """Cost curve + the 2x2 confusion matrix at the optimum, standalone SVG."""
    opt = head["optimal"]
    curve = head["cost_curve"]
    W, H = 820, 620
    L, T, PW, PH = 74, 66, 720, 250
    xs = [c["threshold"] for c in curve]
    ys = [c["cost"] for c in curve]
    xlo, xhi = min(xs), max(xs)
    ylo, yhi = 0.0, max(ys)
    if xhi - xlo < 1e-12:
        xlo, xhi = xlo - 0.5, xhi + 0.5
    if yhi - ylo < 1e-12:
        yhi = ylo + 1.0

    def sx(v):
        return L + (v - xlo) / (xhi - xlo) * PW

    def sy(v):
        return T + PH - (v - ylo) / (yhi - ylo) * PH

    tb = head["bayes_threshold"]
    tb_txt = "%.4f" % tb if tb is not None else "n/a"
    cf = opt["confusion"]
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" '
           'viewBox="0 0 %d %d" role="img" font-family="DejaVu Sans, '
           'sans-serif">' % (W, H, W, H),
           '<title>%s</title>' % _esc(title),
           '<desc>Expected cost versus classification threshold over %d '
           'candidate thresholds; minimum-cost rule at t=%.4f with cost '
           '%.4f. Bayes closed-form threshold: %s. Confusion matrix at the '
           'optimum: TP %d, FP %d, FN %d, TN %d.</desc>'
           % (head["primary_curve_points"], opt["threshold"], opt["cost"],
              tb_txt, cf["tp"], cf["fp"], cf["fn"], cf["tn"]),
           '<rect width="%d" height="%d" fill="#ffffff"/>' % (W, H),
           '<text x="16" y="26" font-size="16" font-weight="bold" '
           'fill="#1b1f27">%s</text>' % _esc(title),
           '<text x="16" y="44" font-size="11" fill="#5b6472">cost = '
           '%g&#215;FP + %g&#215;FN + %g&#215;TP + %g&#215;TN; predicted '
           'positive iff score &#8805; t; Bayes t* = %s</text>'
           % (head["costs"]["fp"], head["costs"]["fn"], head["costs"]["tp"],
              head["costs"]["tn"], tb_txt),
           '<rect x="%d" y="%d" width="%d" height="%d" fill="#fbfcfe" '
           'stroke="#8b95a5"/>' % (L, T, PW, PH)]
    for frac in (0.0, 0.25, 0.5, 0.75, 1.0):
        yv = ylo + frac * (yhi - ylo)
        out.append('<line x1="%d" y1="%.1f" x2="%d" y2="%.1f" '
                   'stroke="#e6e9ef"/>' % (L, sy(yv), L + PW, sy(yv)))
        out.append('<text x="%d" y="%.1f" font-size="9" fill="#8b95a5" '
                   'text-anchor="end">%g</text>' % (L - 6, sy(yv) + 3, yv))
    pts = " ".join("%.1f,%.1f" % (sx(c["threshold"]), sy(c["cost"]))
                   for c in curve)
    out.append('<polyline fill="none" stroke="#2b6cb0" stroke-width="2" '
               'points="%s"><title>Expected cost as the threshold rises'
               '</title></polyline>' % pts)
    out.append('<line x1="%.1f" y1="%d" x2="%.1f" y2="%d" stroke="#1a7f37" '
               'stroke-width="2" stroke-dasharray="5 3"/>'
               % (sx(opt["threshold"]), T, sx(opt["threshold"]), T + PH))
    out.append('<circle cx="%.1f" cy="%.1f" r="4.5" fill="#1a7f37"/>'
               % (sx(opt["threshold"]), sy(opt["cost"])))
    out.append('<text x="%.1f" y="%d" font-size="10" fill="#1a7f37" '
               'font-weight="bold">t=%.4f cost=%.4g</text>'
               % (min(sx(opt["threshold"]) + 6, L + PW - 130), T - 4,
                  opt["threshold"], opt["cost"]))
    if tb is not None and xlo <= tb <= xhi:
        out.append('<line x1="%.1f" y1="%d" x2="%.1f" y2="%d" '
                   'stroke="#b0521a" stroke-width="1.5" '
                   'stroke-dasharray="2 3"/>'
                   % (sx(tb), T, sx(tb), T + PH))
        out.append('<text x="%.1f" y="%d" font-size="9" fill="#b0521a" '
                   'text-anchor="middle">bayes</text>'
                   % (sx(tb), T + PH + 12))
    out.append('<text x="%d" y="%d" font-size="9" fill="#8b95a5">%.4f</text>'
               % (L, T + PH + 24, xlo))
    out.append('<text x="%d" y="%d" font-size="9" fill="#8b95a5" '
               'text-anchor="end">%.4f</text>' % (L + PW, T + PH + 24, xhi))
    out.append('<text x="%d" y="%d" font-size="10" fill="#5b6472">threshold'
               '</text>' % (L + PW / 2 - 25, T + PH + 40))
    # panel 2: confusion matrix at the optimum
    gy = T + PH + 62
    out.append('<text x="%d" y="%d" font-size="12" font-weight="bold" '
               'fill="#1b1f27">Confusion matrix at t=%.4f</text>'
               % (16, gy, opt["threshold"]))
    cells = [("TN", cf["tn"], "#e2f0e6"), ("FP", cf["fp"], "#f8e3d9"),
             ("FN", cf["fn"], "#f8e3d9"), ("TP", cf["tp"], "#e2f0e6")]
    cell_w, cell_h = 96, 54
    x0, y0 = 130, gy + 14
    out.append('<text x="%d" y="%d" font-size="10" fill="#5b6472">predicted '
               'negative</text>' % (x0, y0 - 4))
    out.append('<text x="%d" y="%d" font-size="10" fill="#5b6472">predicted '
               'positive</text>' % (x0 + cell_w, y0 - 4))
    out.append('<text x="%d" y="%d" font-size="10" fill="#5b6472" '
               'text-anchor="end">actual neg</text>' % (x0 - 8, y0 + 34))
    out.append('<text x="%d" y="%d" font-size="10" fill="#5b6472" '
               'text-anchor="end">actual pos</text>' % (x0 - 8, y0 + 34 + cell_h))
    for j, (name, val, fill) in enumerate(cells):
        cx = x0 + (j % 2) * cell_w
        cy = y0 + 8 + (j // 2) * cell_h
        out.append('<rect x="%d" y="%d" width="%d" height="%d" fill="%s" '
                   'stroke="#8b95a5"><title>%s = %d</title></rect>'
                   % (cx, cy, cell_w - 6, cell_h - 6, fill, name, val))
        out.append('<text x="%d" y="%d" font-size="11" fill="#1b1f27" '
                   'font-weight="bold">%s</text>' % (cx + 8, cy + 18, name))
        out.append('<text x="%d" y="%d" font-size="13" fill="#1b1f27">%d'
                   '</text>' % (cx + 8, cy + 38, val))
    prec = opt["metrics"]["precision"]
    rec = opt["metrics"]["recall"]
    stats = ("precision %s   recall %s   accuracy %s"
             % ("n/a" if prec is None else "%.3f" % prec,
                "n/a" if rec is None else "%.3f" % rec,
                "n/a" if opt["metrics"]["accuracy"] is None
                else "%.3f" % opt["metrics"]["accuracy"]))
    out.append('<text x="%d" y="%d" font-size="10" fill="#5b6472">%s</text>'
               % (420, y0 + 30, _esc(stats)))
    out.append('<text x="%d" y="%d" font-size="10" fill="#5b6472">n = %d '
               '(%d pos / %d neg)   reduction vs default: %s</text>'
               % (420, y0 + 50, head["n"], head["n_pos"], head["n_neg"],
                  "n/a" if head["reduction_vs_default"] is None
                  else "%.1f%%" % (100 * head["reduction_vs_default"])))
    out.append('<text x="16" y="%d" font-size="9" fill="#8b95a5">seed=%d '
               'draws=%d schema=%s</text>'
               % (H - 8, head["seed"], head["bootstrap"]["n_boot"],
                  _esc(head["schema"])))
    out.append('</svg>')
    return "\n".join(out) + "\n"


# ------------------------------------------------------- report and gates ----

def _fmt(v, nd=4):
    if v is None:
        return "n/a"
    if isinstance(v, int):
        return str(v)
    return ("%." + str(nd) + "f") % v


def _pct(v, nd=1):
    return "n/a" if v is None else ("%." + str(nd) + "f%%") % (100.0 * v)


def run_gate(head, gate):
    """L12. A gate on an undefined quantity FAILS — undefined is not passed."""
    fails = []
    opt = head["optimal"]
    if gate.get("min_n") is not None and head["n"] < gate["min_n"]:
        fails.append("n=%d below --min-n %d" % (head["n"], gate["min_n"]))
    if gate.get("max_cost") is not None:
        if opt["cost"] > gate["max_cost"] + 1e-12:
            fails.append("optimal cost %s exceeds --max-cost %s"
                         % (_fmt(opt["cost"]), _fmt(gate["max_cost"])))
    if gate.get("max_cost_per_item") is not None:
        if opt["cost_per_item"] is None:
            fails.append("cost per item undefined; --max-cost-per-item "
                         "cannot pass")
        elif opt["cost_per_item"] > gate["max_cost_per_item"] + 1e-12:
            fails.append("cost per item %s exceeds --max-cost-per-item %s"
                         % (_fmt(opt["cost_per_item"]),
                            _fmt(gate["max_cost_per_item"])))
    if gate.get("min_reduction") is not None:
        red = head["reduction_vs_default"]
        if red is None:
            fails.append("reduction vs default undefined (default-rule cost "
                         "is 0); --min-reduction cannot pass")
        elif red < gate["min_reduction"] - 1e-12:
            fails.append("reduction %s below --min-reduction %s"
                         % (_pct(red), _pct(gate["min_reduction"])))
    if gate.get("require_better_than_default"):
        if head["reduction_vs_default"] is None:
            if opt["cost"] > head["default_rule"]["cost"] + 1e-12:
                fails.append("optimum costs more than the default threshold")
        elif head["reduction_vs_default"] <= -1e-12:
            fails.append("optimum costs more than the default threshold")
    return {"pass": not fails, "fails": fails}


def report_text(head, gate, markdown=False):
    opt = head["optimal"]
    dflt = head["default_rule"]
    cf = opt["confusion"]
    mt = opt["metrics"]
    b = head["bootstrap"]
    hr = "#" if markdown else ""
    ln = []
    ln.append("%s Cost-weighted confusion matrix (%s v%s)"
              % (hr, head["schema"], head["version"]))
    ln.append("")
    ln.append("  n = %d scored items (%d positive / %d negative), "
              "predicted positive iff score >= threshold"
              % (head["n"], head["n_pos"], head["n_neg"]))
    ln.append("  cost matrix: %s per FP, %s per FN, %s per TP, %s per TN"
              % (_fmt(head["costs"]["fp"], 2), _fmt(head["costs"]["fn"], 2),
                 _fmt(head["costs"]["tp"], 2), _fmt(head["costs"]["tn"], 2)))
    ln.append("")
    hdr = "  %-22s %10s %10s %10s %10s %12s" % (
        "rule", "TP", "FP", "FN", "TN", "cost")
    ln.append(hdr)
    ln.append("  " + "-" * (len(hdr) - 2))
    rows = [("optimal", opt), ("default", dflt)]
    if head["bayes_rule"] is not None:
        rows.append(("bayes", head["bayes_rule"]))
    for name, blk in rows:
        c = blk["confusion"]
        ln.append("%s%-22s %10d %10d %10d %10d %12s" % (
            "  ", name, c["tp"], c["fp"], c["fn"], c["tn"],
            _fmt(blk["cost"])))
    ln.append("  " + "-" * (len(hdr) - 2))
    ln.append("")
    ln.append("  optimal threshold   %s   (cost %s, %s per item)"
              % (_fmt(opt["threshold"]), _fmt(opt["cost"]),
                 _fmt(opt["cost_per_item"])))
    ln.append("  default threshold   %s   (cost %s)"
              % (_fmt(head["default_threshold"]), _fmt(dflt["cost"])))
    ln.append("  reduction vs default: %s" % _pct(head["reduction_vs_default"], 2))
    ln.append("  cost at random baseline (mean of the two deterministic "
              "rules): %s -> normalized cost %s"
              % (_fmt(head["cost_random"]), _fmt(head["normalized_cost"], 4)))
    if head["bayes_threshold"] is not None:
        ln.append("  Bayes closed form C_FP/(C_FP+C_FN) = %s ; sweep optimum "
                  "differs by %s"
                  % (_fmt(head["bayes_threshold"]),
                     _fmt(opt["threshold"] - head["bayes_threshold"])))
        if head["bayes_rule"] is not None:
            ln.append("  cost of running the Bayes threshold itself: %s"
                      % _fmt(head["bayes_rule"]["cost"]))
    else:
        ln.append("  Bayes closed form: undefined (no positive FP/FN cost)")
    ln.append("")
    ln.append("  confusion matrix at the optimum:")
    ln.append("                 predicted positive   predicted negative")
    ln.append("    actual positive            %8d             %8d"
              % (cf["tp"], cf["fn"]))
    ln.append("    actual negative            %8d             %8d"
              % (cf["fp"], cf["tn"]))
    ln.append("")
    ln.append("  precision %s  recall %s  f1 %s  accuracy %s  fpr %s  fnr %s"
              % (_fmt(mt["precision"], 3), _fmt(mt["recall"], 3),
                 _fmt(mt["f1"], 3), _fmt(mt["accuracy"], 3),
                 _fmt(mt["fpr"], 3), _fmt(mt["fnr"], 3)))
    if b["ci_cost"] is not None:
        ln.append("  %d%% bootstrap CI on optimal cost (%d resamples): [%s, %s]"
                  "   threshold CI: [%s, %s]"
                  % (int(round(100 * b["confidence"])), b["reps_used"],
                     _fmt(b["ci_cost"][0]), _fmt(b["ci_cost"][1]),
                     _fmt(b["ci_threshold"][0]), _fmt(b["ci_threshold"][1])))
    else:
        ln.append("  bootstrap CI: not computed (--bootstrap %d)"
                  % b["n_boot"])
    curve = head["cost_curve"]
    ln.append("  cost curve: %d candidate thresholds swept (%d in the report)"
              % (head["primary_curve_points"], len(curve)))
    if curve:
        ln.append("    cheapest %s at t=%s ; most expensive %s at t=%s"
                  % (_fmt(min(c["cost"] for c in curve)),
                     _fmt(min(curve, key=lambda c: c["cost"])["threshold"]),
                     _fmt(max(c["cost"] for c in curve)),
                     _fmt(max(curve, key=lambda c: c["cost"])["threshold"])))
    if head["slices"]:
        ln.append("")
        ln.append("  per-slice optima (%d slices):" % len(head["slices"]))
        ln.append("  %-20s %6s %10s %12s %12s" % ("slice", "n", "threshold",
                                                   "cost", "vs default"))
        for s in head["slices"]:
            red = (s["default_rule"]["cost"] - s["optimal"]["cost"])
            if s["default_rule"]["cost"] > 0:
                red = red / s["default_rule"]["cost"]
            else:
                red = None
            ln.append("  %-20s %6d %10s %12s %12s" % (
                str(s["slice"]), s["n"], _fmt(s["optimal"]["threshold"]),
                _fmt(s["optimal"]["cost"]), _pct(red)))
        ln.append("  one shared threshold costs %s more than per-slice "
                  "thresholds (divergence saving %s)"
                  % (_fmt(head["divergence_saving"]),
                     _fmt(head["divergence_saving"])))
    findings = head.get("_audit_findings")
    if findings is not None:
        ln.append("")
        ln.append("  audits: %s" % ("clean" if not findings
                                    else "; ".join(findings)))
        ln.append("  recount: %s ; ties at optimum: %d"
                  % (head["_audit_detail"]["recount"],
                     head["_audit_detail"]["ties_at_optimum"]))
    ln.append("")
    if gate["pass"]:
        ln.append("gates: PASS")
    else:
        ln.append("gates: FAIL")
        for f in gate["fails"]:
            ln.append("  - %s" % f)
    return "\n".join(ln)


def report_json(head, gate):
    out = {k: v for k, v in head.items() if not k.startswith("_audit")}
    out["audits"] = {"findings": list(head.get("_audit_findings", [])),
                     "ran": "_audit_findings" in head}
    for key in ("_audit_detail",):
        out.pop(key, None)
    if "divergence_saving" not in head:
        out.pop("divergence_saving", None)
    out["gate"] = gate
    return out


def generate_items(count, seed):
    """Seeded synthetic scores: separated logistic noise plus two slices, so
    divergence is real."""
    rng = random.Random(seed)
    items = []
    n_pos = int(round(0.4 * count))
    for i in range(count):
        y = 1 if i < n_pos else 0
        mu = 0.72 if y else 0.3
        s = rng.gauss(mu, 0.18)
        s = min(1.0, max(0.0, s))
        sl = "short" if i % 3 else "long"
        items.append(("gen-%05d" % i, round(s, 6), y, sl))
    rng.shuffle(items)
    return items


def build_parser():
    ap = argparse.ArgumentParser(
        prog="confusion_cost_matrix.py",
        description="Pick the classification threshold that minimizes "
                    "expected cost under an asymmetric FP/FN cost matrix, "
                    "with the confusion matrix, metrics, cost curve and "
                    "bootstrap cost CI at that point.")
    ap.add_argument("paths", nargs="*", default=["-"],
                    help="JSONL / JSON / CSV / TSV / .gz files, '-' for "
                         "stdin (default: stdin)")
    ap.add_argument("--cost-fp", type=float, default=1.0,
                    help="cost of one false positive (default 1)")
    ap.add_argument("--cost-fn", type=float, default=1.0,
                    help="cost of one false negative (default 1)")
    ap.add_argument("--cost-tp", type=float, default=0.0,
                    help="cost of one true positive (default 0)")
    ap.add_argument("--cost-tn", type=float, default=0.0,
                    help="cost of one true negative (default 0)")
    ap.add_argument("--pos", default=None, help="label literal for the "
                    "positive class")
    ap.add_argument("--neg", default=None, help="label literal for the "
                    "negative class")
    ap.add_argument("--default-threshold", type=float, default=0.5,
                    help="the operating point you run today (default 0.5)")
    ap.add_argument("--by", choices=("slice", "none"), default="slice",
                    help="slice field for per-group optima (default slice)")
    ap.add_argument("--bootstrap", type=int, default=DEFAULT_BOOTSTRAP,
                    help="bootstrap resamples, 0 disables (default %d)"
                         % DEFAULT_BOOTSTRAP)
    ap.add_argument("--seed", type=int, default=DEFAULT_SEED)
    ap.add_argument("--confidence", type=float, default=0.95)
    ap.add_argument("--generate", type=int, default=0,
                    help="synthesize N scored items instead of reading files")
    ap.add_argument("--svg", default=None, metavar="PATH",
                    help="write a cost-curve + confusion-matrix chart")
    ap.add_argument("--title", default="Cost-weighted threshold selection")
    ap.add_argument("--markdown", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--check", action="store_true",
                    help="re-derive every number through an independent path")
    ap.add_argument("--max-cost", type=float, default=None)
    ap.add_argument("--max-cost-per-item", type=float, default=None)
    ap.add_argument("--min-reduction", type=float, default=None,
                    help="fraction of cost that must be saved vs the default "
                         "threshold")
    ap.add_argument("--require-better-than-default", action="store_true")
    ap.add_argument("--min-n", type=int, default=None)
    ap.add_argument("--version", action="store_true",
                    help="print schema/version/seed and exit")
    return ap


def _valid_cost(name, v):
    if not math.isfinite(v) or v < 0:
        raise InputError("%s must be a finite non-negative number, got %r"
                         % (name, v))


def main(argv=None):
    ap = build_parser()
    ns = ap.parse_args(sys.argv[1:] if argv is None else argv)
    if ns.version:
        print("%s v%s seed=%d" % (SCHEMA, VERSION, ns.seed))
        return 0
    costs = {"fp": ns.cost_fp, "fn": ns.cost_fn,
             "tp": ns.cost_tp, "tn": ns.cost_tn}
    try:
        for name, value in (("--cost-fp", costs["fp"]),
                            ("--cost-fn", costs["fn"]),
                            ("--cost-tp", costs["tp"]),
                            ("--cost-tn", costs["tn"]),
                            ("--default-threshold", ns.default_threshold)):
            _valid_cost(name, value)
        if ns.bootstrap < 0:
            raise InputError("--bootstrap must be >= 0, got %d"
                             % ns.bootstrap)
        if not (0.0 < ns.confidence < 1.0):
            raise InputError("--confidence must lie strictly inside (0, 1), "
                             "got %r" % ns.confidence)
        if ns.generate:
            items = generate_items(ns.generate, ns.seed)
        else:
            items = ingest(ns.paths, ns.pos, ns.neg)
    except InputError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    if not items:
        print("error: no scored rows found in %s"
              % ", ".join(ns.paths), file=sys.stderr)
        return 3
    try:
        head = score_set(items, ns.by, costs, ns.default_threshold,
                         ns.bootstrap, ns.seed, ns.confidence)
    except (KeyError, ValueError, OverflowError) as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    svg_text = None
    if ns.check:
        findings, detail = audit_maths(head, items, costs,
                                      head["bayes_threshold"])
        head["_audit_findings"] = findings
        head["_audit_detail"] = detail
        if findings:
            for f in findings:
                print("audit: %s" % f, file=sys.stderr)
            return 2
    if ns.svg is not None:
        svg_text = render_svg(head, ns.title)
        if not audit_svg(svg_text):
            print("audit: rendered SVG failed its structural check; %s not "
                  "written" % ns.svg, file=sys.stderr)
            return 2
    gate = run_gate(head, {"max_cost": ns.max_cost,
                           "max_cost_per_item": ns.max_cost_per_item,
                           "min_reduction": ns.min_reduction,
                           "require_better_than_default":
                           ns.require_better_than_default,
                           "min_n": ns.min_n})
    if ns.json:
        print(json.dumps(report_json(head, gate), indent=2, sort_keys=True,
                         allow_nan=False))
    elif ns.quiet:
        print("PASS" if gate["pass"] else "FAIL")
    else:
        print(report_text(head, gate, markdown=ns.markdown))
    if svg_text is not None:
        try:
            with open(ns.svg, "w", encoding="utf-8") as fh:
                fh.write(svg_text)
        except OSError as exc:
            print("error: cannot write %s: %s" % (ns.svg, exc),
                  file=sys.stderr)
            return 2
        print("svg: %s" % ns.svg, file=sys.stderr)
    if not gate["pass"]:
        for f in gate["fails"]:
            print("gate: %s" % f, file=sys.stderr)
        return 1
    return 0


CLI = "confusion_cost_matrix.py"


if __name__ == "__main__":
    sys.exit(main())
