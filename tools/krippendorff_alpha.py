#!/usr/bin/env python3
"""krippendorff_alpha.py - Krippendorff's alpha reliability over multi-rater JSON.

Answers the question an AI-eval reviewer always asks: **can these labels be
trusted at all?** It computes Krippendorff's alpha from LONG-FORMAT judgement
records - one row per (unit, rater) verdict - under a chosen level of
measurement, and reports where the disagreement actually lives.

Why alpha rather than another kappa: alpha is the only standard reliability
coefficient that simultaneously tolerates

  * any number of coders per unit (3, 5, or ragged),
  * MISSING data (a coder skipped a unit - the normal case in SME sprints),
  * nominal, ordinal, interval and ratio metrics from one code path,
  * small samples (it adjusts to the actual pairable-value count, not m*N).

Input contract (``.jsonl``, ``.jsonl.gz``, ``.json``, ``-`` for stdin)::

    {"item_id": "q1", "rater": "judge_a", "label": "pass"}
    {"item_id": "q1", "rater": "judge_b", "label": "fail"}
    {"item_id": "q2", "rater": "judge_a", "label": "fail"}
    {"item_id": "q2", "rater": "judge_b", "label": null}      # missing

A whole-file JSON array, a ``{"labels": [...]}`` / ``{"rows": [...]}`` /
``{"records": [...]}`` wrapper, or true JSONL are all accepted and told apart.
Without ``--item-key`` / ``--rater-key`` / ``--label-key`` the aliases
``item_id/item/task_id/task/question_id/case_id/prompt_id/unit_id/id``,
``rater/judge/annotator/evaluator/rater_name/marker/scorer/coder`` and
``label/verdict/category/class/rating/grade/score/bucket/value`` are scanned in
order.

Statistical laws, each pinned by ``tools/test_krippendorff_alpha.py``
(prefix ``L``):

L1  SHAPE. Every record needs a non-empty unit id and rater name. A label of
    ``null`` or ``""`` is a legitimate MISSING observation (that is the whole
    point of alpha); a second verdict from the same (unit, rater) is a hard
    input error, never silently overwritten or averaged.
L2  PAIRABILITY. A unit contributes only with m_u >= 2 non-missing values.
    Units below that are EXCLUDED from the coincidence matrix and reported in
    ``units_unpairable`` with their ids - never counted in ``n``, never hidden.
    The pairable-value total is n = sum_u m_u, NOT m*N: incomplete data reduce
    n, and a tool that forgets this overstates reliability.
L3  COINCIDENCE MATRIX. With n_uc = the number of coders assigning value c to
    unit u::

        o_cc' = sum_u [ sum_{i != i'} I(v_iu = c) * I(v_i'u = c') ] / (m_u - 1)
              = sum_u n_uc * (n_uc' - I(c = c')) / (m_u - 1)

    so o is symmetric, n_c = sum_l o_cl equals the raw marginal count of value
    c, and n = sum_{c,l} o_cl. Each pairable unit contributes exactly m_u to
    the matrix total.
L4  METRICS. With delta(c, c) = 0 and delta(c, k) = delta(k, c)::

        nominal : delta(c, k) = 1
        ordinal : delta(c, k) = ( sum_{g=c..k} n_g - (n_c + n_k) / 2 )^2
        interval: delta(c, k) = (x_c - x_k)^2
        ratio   : delta(c, k) = ((x_c - x_k) / (x_c + x_k))^2

    Ordinal distances use the MARGINAL frequencies n_g, not raw rank numbers,
    so a 5-point scale nobody chose "3" on behaves correctly.
L5  ORDERING. ``ordinal`` needs a real total order and ``interval``/``ratio``
    need numbers. ordinal accepts ``--order a,b,c`` (which must cover every
    observed value) or an all-numeric value set sorted NUMERICALLY - never
    alphabetically, which would order "1" < "10" < "2". interval/ratio reject
    non-numeric values; ratio rejects any pair summing to zero. An unordered
    ordinal value set is an input error, never an alphabetical guess.
L6  ALPHA. With Do = (1/n) sum_{c,k} o_cc' delta(c,k) (observed disagreement)
    and De = (1/(n(n-1))) sum_{c,k} n_c n_k delta(c,k) (expected disagreement)::

        alpha = 1 - Do / De

    De == 0 (one value ever used, or every delta is zero) yields alpha ``None``
    plus a reason: this tool never prints a confident 0 or 1 for an undefined
    statistic. alpha MAY be negative, meaning the coders disagree
    systematically more than chance - reported, never clamped to 0.
L7  BANDS. Krippendorff (2004, pp. 241-243), not Landis & Koch (those are for
    kappa): alpha >= 0.800 "Reliable" | 0.667 <= alpha < 0.800 "Tentative"
    (warrant only tentative conclusions) | 0 <= alpha < 0.667 "Discard" |
    alpha < 0 "Worse than chance" | None -> "Undefined".
L8  EXACTNESS. Coincidence counts, deltas, Do, De and alpha are
    ``fractions.Fraction``; floats appear only at render time. Repeated runs on
    the same input are byte-identical: sorted iteration, seed-derived bootstrap
    streams, no clock, no network.
L9  ATTRIBUTION. Disagreement is decomposed two ways so a reviewer can act.
    Per unit: d_u = sum_{c,k} o_cc'^u delta(c,k) and share_u = d_u / Do_raw,
    with sum_u share_u == 1 exactly. Per value: share_c = (sum_k o_ck
    delta(c,k)) / Do_raw, which also sums to 1 because n_c = sum_l o_cl makes
    the row sums add to Do_raw. A single unit or category can therefore be
    named as the cause of a low alpha.
L10 UNCERTAINTY. The interval is a UNIT-resample (case) bootstrap: units are
    drawn with replacement so each unit's agreement structure survives, and the
    ordinal/ratio metric is RECOMPUTED per resample because its deltas depend
    on the resampled marginals. The percentile interval uses the nearest-rank
    law shared by ``inter_rater_kappa.py`` and ``bootstrap_ci.py``:
    ``lo = sorted[ceil(a_lo * B) - 1]``, ``hi = sorted[ceil(a_hi * B) - 1]``.
    The point estimate must fall inside its own interval or the audit fails.
    Intervals measure sampling noise ONLY; a wide interval never converts a low
    alpha into a pass.
L11 CONGRUENCE. When every pairable unit carries the SAME m >= 2 raters
    (complete data) and the metric is nominal, alpha obeys the closed form
    ``alpha = 1 - (1 - kappa_F)(n - 1)/n`` with the Fleiss/Scott-style
    ``kappa_F = (Pbar - Pe)/(1 - Pe)`` derived from raw n_uc WITHOUT ever
    building a coincidence matrix. The audit checks both paths agree, so the
    coincidence machinery and the textbook kappa route verify each other.
L12 INDEPENDENT RECOMPUTE. ``--check`` rebuilds alpha by enumerating coder
    PAIRS directly (no matrix accumulation), compares Do, De, alpha, n, every
    marginal, every attribution share and every band, and runs an SVG DOM audit
    of the emitted file.

Exit codes: 0 clean | 1 gate or audit failure | 2 bad input/usage |
3 nothing computable.

Refs: Krippendorff, K. (2004) *Content Analysis: An Introduction to Its
Methodology*, 2nd ed., pp. 217-248 (reliability coefficients; the
0.800 / 0.667 decision thresholds, pp. 241-243). Krippendorff, K. (2011)
"Computing Krippendorff's Alpha-Reliability", PROC ASC (coincidence-matrix
form and the 3-coder / 15-unit worked example reproduced in the tests).
https://en.wikipedia.org/wiki/Krippendorff%27s_alpha
"""

from __future__ import annotations

import argparse
import gzip
import json
import math
import random
import re
import sys
import xml.etree.ElementTree as ET
from fractions import Fraction
from typing import Any, Dict, List, Optional, Sequence, Tuple

SCHEMA = "l3-portfolio/krippendorff-alpha/v1"
VERSION = "1.0.0"

RC_OK = 0
RC_GATE = 1
RC_INPUT = 2
RC_EMPTY = 3

ITEM_ALIASES = ("item_id", "item", "task_id", "task", "question_id", "case_id",
                "prompt_id", "unit_id", "id")
RATER_ALIASES = ("rater", "judge", "annotator", "evaluator", "rater_name",
                 "marker", "scorer", "coder")
LABEL_ALIASES = ("label", "verdict", "category", "class", "rating", "grade",
                 "score", "bucket", "value")

WRAPPERS = ("labels", "rows", "records", "data", "items", "judgements",
            "annotations", "units")

METRICS = ("nominal", "ordinal", "interval", "ratio")
DEFAULT_METRIC = "nominal"
DEFAULT_SEED = 7
DEFAULT_CONFIDENCE = Fraction(95, 100)

# Krippendorff (2004) pp. 241-243. Inclusive lower bound per band.
BAND_RELIABLE = Fraction(800, 1000)
BAND_TENTATIVE = Fraction(667, 1000)
BAND_NAMES = ("Worse than chance", "Discard", "Tentative", "Reliable")

HEX_RE = re.compile(r"#[0-9a-fA-F]{6}$")


class InputError(Exception):
    """Law L1/L2/L5 violation: the payload cannot be scored. Exit 2."""


class EmptyData(Exception):
    """Nothing to agree about: no records, or no unit with >= 2 values. Exit 3."""


class Violation(Exception):
    """A render/SVG invariant was broken. Exit 1."""


# --------------------------------------------------------------------------
# parsing (L1)
# --------------------------------------------------------------------------

def _clean_id(value: Any, field: str, where: str) -> str:
    """Coerce one unit id or rater name to a trimmed non-empty string."""
    if isinstance(value, bool) or value is None:
        raise InputError(f"{where}: {field} must be a string or number, got "
                         f"{type(value).__name__}")
    if isinstance(value, float) and not math.isfinite(value):
        raise InputError(f"{where}: {field} must be finite, got {value}")
    text = value if isinstance(value, str) else str(value)
    text = text.strip()
    if not text:
        raise InputError(f"{where}: {field} is empty")
    return text


def _clean_label(value: Any, where: str) -> Optional[str]:
    """A label string, or None for a MISSING observation (L1)."""
    if value is None:
        return None
    if isinstance(value, bool):
        raise InputError(f"{where}: label must be a string, number or null; a "
                         "boolean is ambiguous here, name the two classes")
    if isinstance(value, float) and not math.isfinite(value):
        raise InputError(f"{where}: label must be finite, got {value}")
    if isinstance(value, (list, dict, tuple)):
        raise InputError(f"{where}: label must be scalar, got "
                         f"{type(value).__name__}")
    text = value if isinstance(value, str) else str(value)
    text = text.strip()
    return text or None


def _pick(record: Dict[str, Any], wanted: Optional[str],
          aliases: Sequence[str], where: str, field: str) -> str:
    if wanted is not None:
        if wanted not in record:
            raise InputError(f"{where}: missing key {wanted!r} for {field}")
        return _clean_id(record[wanted], field, where)
    for alias in aliases:
        if alias in record:
            return _clean_id(record[alias], field, where)
    raise InputError(f"{where}: no {field} key (tried {', '.join(aliases)})")


def _looks_like_record(doc: Dict[str, Any]) -> bool:
    return (any(k in doc for k in ITEM_ALIASES)
            and any(k in doc for k in RATER_ALIASES)
            and any(k in doc for k in LABEL_ALIASES))


def _as_rows(raw: str) -> List[Dict[str, Any]]:
    """Accept JSONL, a JSON array, or a wrapper object; the shapes differ."""
    text = raw.strip()
    if not text:
        raise EmptyData("no records: input is empty")
    doc: Any = None
    whole = False
    try:
        doc = json.loads(text)
        whole = True
    except json.JSONDecodeError:
        doc = None
    rows: Optional[List[Any]] = None
    if doc is None:
        rows = []
        for lineno, line in enumerate(text.splitlines(), 1):
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError as exc:
                raise InputError(f"line {lineno}: invalid json: {exc.msg}") \
                    from exc
            if not isinstance(obj, dict):
                raise InputError(f"line {lineno}: expected an object, got "
                                 f"{type(obj).__name__}")
            rows.append(obj)
    elif isinstance(doc, dict):
        if _looks_like_record(doc):
            rows = [doc]
        else:
            for key in WRAPPERS:
                if isinstance(doc.get(key), list):
                    rows = doc[key]
                    break
            if rows is None:
                raise InputError("json object is neither a single record nor a"
                                 " wrapper holding a list of records "
                                 "(expected labels/rows/records/units)")
    elif isinstance(doc, list):
        rows = doc
    else:
        raise InputError("json top level must be an object or array, got "
                         f"{type(doc).__name__}")
    out: List[Dict[str, Any]] = []
    for index, row in enumerate(rows or []):
        if not isinstance(row, dict):
            raise InputError(f"record {index}: expected an object, got "
                             f"{type(row).__name__}"
                             + (" (whole file parsed as json)" if whole else ""))
        out.append(row)
    if not out:
        raise EmptyData("no records: input held no data rows")
    return out


def parse_records(raw: str, item_key: Optional[str] = None,
                  rater_key: Optional[str] = None,
                  label_key: Optional[str] = None,
                  values: Optional[Sequence[str]] = None
                  ) -> Dict[str, Dict[str, Optional[str]]]:
    """Long-format records -> {unit_id: {rater: label_or_None}} (L1).

    ``None`` is a MISSING verdict from a rater assigned to the unit; a unit a
    rater never saw has no key at all. Both are unpairable cells, and the
    distinction survives for reporting. With ``values``, a label outside that
    vocabulary becomes MISSING rather than a new category.
    """
    keep = set(values) if values is not None else None
    items: Dict[str, Dict[str, Optional[str]]] = {}
    for index, row in enumerate(_as_rows(raw)):
        where = f"record {index}"
        item = _pick(row, item_key, ITEM_ALIASES, where, "item")
        rater = _pick(row, rater_key, RATER_ALIASES, where, "rater")
        if label_key is not None:
            if label_key not in row:
                raise InputError(f"{where}: missing key {label_key!r} for label")
            label = _clean_label(row[label_key], where)
        else:
            label = None
            for alias in LABEL_ALIASES:
                if alias in row:
                    label = _clean_label(row[alias], where)
                    break
            else:
                raise InputError(f"{where}: no label key (tried "
                                 f"{', '.join(LABEL_ALIASES)})")
        if keep is not None and label is not None and label not in keep:
            label = None
        bucket = items.setdefault(item, {})
        if rater in bucket:
            raise InputError(f"{where}: duplicate verdict for unit {item!r} / "
                             f"rater {rater!r} ({bucket[rater]!r} vs "
                             f"{label!r}); a coder votes once per unit")
        bucket[rater] = label
    return items


# --------------------------------------------------------------------------
# value space and ordering (L5)
# --------------------------------------------------------------------------

def _as_number(text: str, seen: Sequence[str]) -> Fraction:
    """Exact Fraction for a numeric label, or raise (L5)."""
    try:
        return Fraction(text)
    except (ValueError, ZeroDivisionError):
        raise InputError(f"this metric needs numeric values, and {text!r} is "
                         f"not a number (values: {', '.join(seen)})") from None


def resolve_values(items: Dict[str, Dict[str, Optional[str]]], metric: str,
                   order: Optional[Sequence[str]]
                   ) -> Tuple[List[str], Dict[str, Fraction]]:
    """Return (ordered value list, value -> number/position) honouring L5.

    ordinal: --order wins; else an all-numeric value set sorted NUMERICALLY;
    else refused outright. interval/ratio: numeric only. nominal: no order is
    needed, so positions are arbitrary but stable.
    """
    present = sorted({lab for bucket in items.values()
                      for lab in bucket.values() if lab is not None})
    if not present:
        raise EmptyData("no non-missing labels exist anywhere in the input")
    if order is not None:
        wanted = set(order)
        missing = [v for v in present if v not in wanted]
        if missing:
            raise InputError("--order does not cover observed value(s): "
                             + ", ".join(missing))
        values = [v for v in order if v in wanted and v in set(present)]
        if not values:
            raise InputError("--order lists no value that appears in the data")
    elif metric in ("interval", "ratio", "ordinal"):
        try:
            {v: _as_number(v, present) for v in present}
        except InputError as exc:
            if metric == "ordinal":
                raise InputError(
                    "metric=ordinal needs a total order: pass "
                    "--order v1,v2,... or use numeric labels; refusing to sort "
                    f"alphabetically (values: {', '.join(present)})") from exc
            raise
        values = sorted(present, key=lambda v: (_as_number(v, present), v))
    else:
        values = list(present)
    numbers: Dict[str, Fraction] = {}
    if metric in ("interval", "ratio"):
        numbers = {v: _as_number(v, values) for v in values}
        if metric == "ratio":
            for i, a in enumerate(values):
                for b in values[i + 1:]:
                    if numbers[a] + numbers[b] == 0:
                        raise InputError(f"metric=ratio cannot distance "
                                         f"{a!r} and {b!r}: their sum is 0")
    elif metric == "ordinal":
        numbers = {v: Fraction(i) for i, v in enumerate(values)}
    return values, numbers


# --------------------------------------------------------------------------
# core statistics (L2, L3, L4, L6)
# --------------------------------------------------------------------------

def coincidence_matrix(units: Sequence[Sequence[str]], values: Sequence[str],
                       per_unit: Optional[List[List[List[Fraction]]]] = None
                       ) -> Tuple[List[List[Fraction]], List[Fraction], Fraction]:
    """Observed coincidence matrix o, marginals n_c, and n (L3).

    ``per_unit`` optionally collects each unit's own slice so L9 can attribute
    disagreement without a second pass over the data.
    """
    v = len(values)
    index = {c: i for i, c in enumerate(values)}
    o: List[List[Fraction]] = [[Fraction(0)] * v for _ in range(v)]
    for row in units:
        m = len(row)
        if m < 2:                       # L2: unpairable, contributes nothing
            continue
        counts = [0] * v
        for lab in row:
            counts[index[lab]] += 1
        denom = m - 1
        piece = [[Fraction(counts[a] * (counts[b] - (1 if a == b else 0)),
                           denom) for b in range(v)] for a in range(v)]
        if per_unit is not None:
            per_unit.append(piece)
        for a in range(v):
            for b in range(v):
                o[a][b] += piece[a][b]
    marg = [Fraction(sum(row)) for row in o]
    return o, marg, Fraction(sum(marg))


def delta_matrix(metric: str, values: Sequence[str],
                 marg: Sequence[Fraction], numbers: Dict[str, Fraction]
                 ) -> List[List[Fraction]]:
    """delta(c, k) for the chosen level of measurement (L4)."""
    v = len(values)
    if metric not in METRICS:
        raise InputError(f"unknown metric {metric!r} (want "
                         f"{', '.join(METRICS)})")
    d: List[List[Fraction]] = [[Fraction(0)] * v for _ in range(v)]
    for a in range(v):
        for b in range(v):
            if a == b:
                continue
            if metric == "nominal":
                d[a][b] = Fraction(1)
            elif metric == "interval":
                d[a][b] = (numbers[values[a]] - numbers[values[b]]) ** 2
            elif metric == "ratio":
                denom = numbers[values[a]] + numbers[values[b]]
                if denom == 0:
                    raise InputError(f"metric=ratio: {values[a]!r} + "
                                     f"{values[b]!r} == 0")
                d[a][b] = ((numbers[values[a]] - numbers[values[b]])
                           / denom) ** 2
            else:  # ordinal: marginal frequencies of the ranks in between
                lo, hi = (a, b) if a < b else (b, a)
                span = sum((marg[g] for g in range(lo, hi + 1)), Fraction(0))
                d[a][b] = (span - (marg[a] + marg[b]) / 2) ** 2
    return d


def term_sum(mat: Sequence[Sequence[Fraction]],
             delta: Sequence[Sequence[Fraction]]) -> Fraction:
    """sum_{c,k} mat[c][k] * delta[c][k]; diagonal deltas are zero."""
    return sum((mat[a][b] * delta[a][b]
                for a in range(len(mat)) for b in range(len(mat))), Fraction(0))


def alpha_from(o: Sequence[Sequence[Fraction]], marg: Sequence[Fraction],
               total: Fraction, delta: Sequence[Sequence[Fraction]]
               ) -> Dict[str, Any]:
    """Do, De and alpha for one metric (L6)."""
    n = total
    if n < 2:
        return {"do": None, "de": None, "alpha": None, "n": n,
                "reason": f"only {n} pairable value(s): no within-unit pair and"
                          " no expected-disagreement baseline"}
    do_raw = term_sum(o, delta)
    expected = [[marg[a] * marg[b] for b in range(len(marg))]
                for a in range(len(marg))]
    de_raw = term_sum(expected, delta)
    do = do_raw / n
    de = de_raw / (n * (n - 1))
    if de == 0:
        return {"do": do, "de": de, "alpha": None, "n": n,
                "reason": "expected disagreement is 0: one value was used (or "
                          "every metric distance is 0), so reliability is "
                          "undefined rather than perfect"}
    return {"do": do, "de": de, "alpha": Fraction(1) - do / de, "n": n,
            "reason": None}


def band_of(alpha: Optional[Fraction]) -> str:
    """Krippendorff's decision bands (L7)."""
    if alpha is None:
        return "Undefined"
    if alpha < 0:
        return "Worse than chance"
    if alpha < BAND_TENTATIVE:
        return "Discard"
    if alpha < BAND_RELIABLE:
        return "Tentative"
    return "Reliable"


# --------------------------------------------------------------------------
# L11 congruence: the kappa closed form, no coincidence matrix at all
# --------------------------------------------------------------------------

def fleiss_congruence(units: Sequence[Sequence[str]], values: Sequence[str]
                      ) -> Optional[Dict[str, Any]]:
    """Pbar/Pe/kappa_F on raw counts for complete equal-m nominal data.

    None when the design is ragged (units differ in m) or Pe == 1, where the
    closed form says nothing.
    """
    scored = [u for u in units if len(u) >= 2]
    if not scored:
        return None
    sizes = {len(u) for u in scored}
    if len(sizes) != 1:
        return None
    m = sizes.pop()
    if m < 2:
        return None
    index = {c: i for i, c in enumerate(values)}
    v = len(values)
    tot = [0] * v
    pbar = Fraction(0)
    for u in scored:
        counts = [0] * v
        for lab in u:
            counts[index[lab]] += 1
            tot[index[lab]] += 1
        pbar += Fraction(sum(c * (c - 1) for c in counts), m * (m - 1))
    n = m * len(scored)
    pbar /= len(scored)
    pe = Fraction(sum(c * c for c in tot), n * n)
    if pe == 1:
        return None
    kappa_f = (pbar - pe) / (1 - pe)
    return {"m": m, "units": len(scored), "n": Fraction(n), "pbar": pbar,
            "pe": pe, "kappa_f": kappa_f,
            "alpha": Fraction(1) - (1 - kappa_f) * Fraction(n - 1, n)}


# --------------------------------------------------------------------------
# bootstrap (L10)
# --------------------------------------------------------------------------

def nearest_rank(sorted_vals: Sequence[float], level: Fraction) -> int:
    """Nearest-rank percentile index (0-based, clamped)."""
    rank = math.ceil(float(level) * len(sorted_vals))
    return min(max(rank, 1), len(sorted_vals)) - 1


def bootstrap_alpha(per_unit: Sequence[List[List[Fraction]]],
                    values: Sequence[str], metric: str,
                    numbers: Dict[str, Fraction], n_iter: int, seed: int,
                    confidence: Fraction) -> Dict[str, Any]:
    """Unit-resample percentile interval on alpha (L10)."""
    v = len(values)
    rng = random.Random(seed)
    a_lo = (1 - confidence) / 2
    a_hi = 1 - a_lo
    ests: List[float] = []
    degenerate = 0
    for _ in range(max(1, n_iter)):
        draws = [rng.randrange(len(per_unit)) for _ in per_unit]
        o: List[List[Fraction]] = [[Fraction(0)] * v for _ in range(v)]
        for idx in draws:
            piece = per_unit[idx]
            for a in range(v):
                for b in range(v):
                    o[a][b] += piece[a][b]
        marg = [Fraction(sum(row)) for row in o]
        total = Fraction(sum(marg))
        delta = delta_matrix(metric, values, marg, numbers)
        res = alpha_from(o, marg, total, delta)
        if res["alpha"] is None:
            degenerate += 1
            continue
        ests.append(float(res["alpha"]))
    if not ests:
        return {"iterations": max(1, n_iter), "seed": seed,
                "confidence": confidence, "usable": 0, "degenerate": degenerate,
                "ci_low": None, "ci_high": None,
                "method": "unit-resample percentile",
                "reason": "every resample left alpha undefined (the resample "
                          "collapsed onto a single value)"}
    ests.sort()
    return {"iterations": max(1, n_iter), "seed": seed, "confidence": confidence,
            "usable": len(ests), "degenerate": degenerate,
            "ci_low": ests[nearest_rank(ests, a_lo)],
            "ci_high": ests[nearest_rank(ests, a_hi)],
            "method": "unit-resample percentile", "reason": None}


# --------------------------------------------------------------------------
# model
# --------------------------------------------------------------------------

def _fx(value: Optional[Fraction], places: int = 6) -> Optional[float]:
    return None if value is None else round(float(value), places)


def build_units(items: Dict[str, Dict[str, Optional[str]]]) -> Dict[str, Any]:
    """Split units into pairable / unpairable and tally missing cells (L2)."""
    unit_ids = sorted(items)
    pairable_ids: List[str] = []
    pairable: List[List[str]] = []
    unpairable: List[str] = []
    missing_cells = 0
    for uid in unit_ids:
        bucket = items[uid]
        labs = [bucket[r] for r in sorted(bucket)]
        missing_cells += sum(1 for lab in labs if lab is None)
        obs = [lab for lab in labs if lab is not None]
        if len(obs) >= 2:
            pairable_ids.append(uid)
            pairable.append(obs)
        else:
            unpairable.append(uid)
    if not pairable:
        best = max((sum(1 for lab in items[u].values() if lab is not None)
                    for u in items), default=0)
        raise EmptyData(f"no unit carries 2 non-missing values (best is {best}):"
                        " nothing is pairable, so alpha is not computable")
    return {"unit_ids": unit_ids, "pairable_ids": pairable_ids,
            "pairable": pairable, "unpairable": unpairable,
            "units_total": len(unit_ids), "missing_cells": missing_cells}


def model_for(items: Dict[str, Dict[str, Optional[str]]], metric: str,
              order: Optional[Sequence[str]], bootstrap: int = 0,
              seed: int = DEFAULT_SEED,
              confidence: Fraction = DEFAULT_CONFIDENCE,
              leave_one_out: bool = False) -> Dict[str, Any]:
    """Full model for one metric: matrix, alpha, bands, attribution (L2-L11)."""
    values, numbers = resolve_values(items, metric, order)
    split = build_units(items)
    punits = split["pairable"]
    per_unit_mat: List[List[List[Fraction]]] = []
    o, marg, total = coincidence_matrix(punits, values, per_unit_mat)
    delta = delta_matrix(metric, values, marg, numbers)
    res = alpha_from(o, marg, total, delta)
    do_raw = term_sum(o, delta) if res["do"] is not None else Fraction(0)

    # L9 attribution: per unit and per value.
    attribution_units: List[Dict[str, Any]] = []
    for uid, piece in zip(split["pairable_ids"], per_unit_mat):
        attribution_units.append({"unit": uid, "d": term_sum(piece, delta)})
    attribution_values: List[Dict[str, Any]] = []
    for i, val in enumerate(values):
        row_raw = sum((o[i][b] * delta[i][b] for b in range(len(values))),
                      Fraction(0))
        attribution_values.append({"value": val, "d": row_raw, "n_c": marg[i]})
    for row in attribution_units + attribution_values:
        row["share"] = row["d"] / do_raw if do_raw > 0 else Fraction(0)

    raters = sorted({r for bucket in items.values() for r in bucket})
    sizes = [len(u) for u in punits]
    model: Dict[str, Any] = {
        "schema": SCHEMA, "version": VERSION, "metric": metric,
        "values": list(values),
        "order_source": ("explicit" if order is not None else
                         ("numeric" if metric in ("interval", "ratio", "ordinal")
                          else "none")),
        "raters": raters, "raters_total": len(raters),
        "units_total": split["units_total"],
        "units_pairable": len(punits),
        "units_unpairable": len(split["unpairable"]),
        "unpairable_units": list(split["unpairable"]),
        "values_missing": split["missing_cells"],
        "n_pairable": int(total),
        "m_min": min(sizes), "m_max": max(sizes),
        "marginals": {values[i]: _fx(marg[i], 4) for i in range(len(values))},
        "coincidence": [[_fx(o[a][b]) for b in range(len(values))]
                        for a in range(len(values))],
        "delta": [[_fx(delta[a][b]) for b in range(len(values))]
                  for a in range(len(values))],
        "do": _fx(res["do"]), "de": _fx(res["de"]),
        "alpha": _fx(res["alpha"]), "reason": res["reason"],
        "band": band_of(res["alpha"]),
        "unpairable_share": _fx(Fraction(len(split["unpairable"]),
                                         split["units_total"])),
        "per_unit": [{"unit": r["unit"], "d": _fx(r["d"]), "share": _fx(r["share"])}
                     for r in attribution_units],
        "per_value": [{"value": r["value"], "d": _fx(r["d"]),
                       "n_c": _fx(r["n_c"], 4), "share": _fx(r["share"])}
                      for r in attribution_values],
        "exact": {"do": res["do"], "de": res["de"], "alpha": res["alpha"],
                  "n": total, "do_raw": do_raw, "marg": marg, "o": o,
                  "per_unit_mat": per_unit_mat, "punits": punits,
                  "pairable_ids": split["pairable_ids"], "values": values,
                  "numbers": numbers},
    }
    congr = fleiss_congruence(punits, values) if metric == "nominal" else None
    model["congruence"] = None if congr is None else {
        "m": congr["m"], "n": int(congr["n"]), "pbar": _fx(congr["pbar"]),
        "pe": _fx(congr["pe"]), "kappa_f": _fx(congr["kappa_f"]),
        "alpha": _fx(congr["alpha"])}
    cross: Dict[str, Any] = {}
    for other in METRICS:
        if other == metric:
            continue
        try:
            _, numbers_other = resolve_values(items, other, order)
            d_other = delta_matrix(other, values, marg, numbers_other)
            r_other = alpha_from(o, marg, total, d_other)
            cross[other] = {"alpha": _fx(r_other["alpha"]),
                            "band": band_of(r_other["alpha"]),
                            "reason": r_other["reason"]}
        except (InputError, EmptyData, ZeroDivisionError) as exc:
            cross[other] = {"alpha": None, "band": "Undefined",
                            "reason": str(exc)}
    model["all_metrics"] = cross
    if bootstrap > 0:
        boot = bootstrap_alpha(per_unit_mat, values, metric, numbers, bootstrap,
                               seed, confidence)
        model["bootstrap"] = {"iterations": boot["iterations"],
                              "seed": boot["seed"],
                              "confidence": _fx(confidence, 4),
                              "usable": boot["usable"],
                              "degenerate": boot["degenerate"],
                              "ci_low": boot["ci_low"],
                              "ci_high": boot["ci_high"],
                              "method": boot["method"], "reason": boot["reason"]}
    else:
        model["bootstrap"] = None
    model["leave_one_rater_out"] = (
        leave_one_rater_out(items, metric, order, bootstrap, seed, confidence)
        if leave_one_out else None)
    return model


def leave_one_rater_out(items: Dict[str, Dict[str, Optional[str]]], metric: str,
                        order: Optional[Sequence[str]], bootstrap: int = 0,
                        seed: int = DEFAULT_SEED,
                        confidence: Fraction = DEFAULT_CONFIDENCE
                        ) -> List[Dict[str, Any]]:
    """Alpha with each rater removed; exposes a lenient outlier coder.

    A rater whose removal RAISES alpha was the outlier; one whose removal DROPS
    it was propping agreement up by agreeing with everyone.
    """
    raters = sorted({r for bucket in items.values() for r in bucket})
    base = model_for(items, metric, order, bootstrap=0, seed=seed,
                     confidence=confidence)
    rows: List[Dict[str, Any]] = []
    for drop in raters:
        trimmed: Dict[str, Dict[str, Optional[str]]] = {}
        for uid, bucket in items.items():
            kept = {r: lab for r, lab in bucket.items() if r != drop}
            if kept:
                trimmed[uid] = kept
        entry: Dict[str, Any] = {"rater": drop, "alpha": None,
                                 "band": "Undefined", "delta": None,
                                 "units_pairable": None, "reason": None}
        try:
            alt = model_for(trimmed, metric, order, bootstrap=bootstrap,
                            seed=seed, confidence=confidence)
            entry["alpha"] = alt["alpha"]
            entry["band"] = alt["band"]
            entry["units_pairable"] = alt["units_pairable"]
            entry["reason"] = alt["reason"]
            if alt["alpha"] is not None and base["alpha"] is not None:
                entry["delta"] = round(alt["alpha"] - base["alpha"], 6)
        except (InputError, EmptyData, ZeroDivisionError) as exc:
            entry["reason"] = str(exc)
        rows.append(entry)
    return rows


# --------------------------------------------------------------------------
# independent recompute + audit (L12)
# --------------------------------------------------------------------------

def brute_force(items: Dict[str, Dict[str, Optional[str]]], metric: str,
                order: Optional[Sequence[str]]) -> Dict[str, Any]:
    """Derive alpha by enumerating coder PAIRS; never builds a matrix.

    Within unit u carrying m_u non-missing values, each unordered pair {i, i'}
    takes weight 2 / (m_u - 1), so the pair sum equals sum_{c,k} o_cc'
    delta(c,k) exactly by the L3 symmetry of o. Marginals are raw value counts,
    which equal sum_l o_cl by the L3 row-sum identity. Two independent
    derivations of one number: a sign or normalisation slip in the matrix path
    cannot survive the comparison.
    """
    values, numbers = resolve_values(items, metric, order)
    rank = {c: i for i, c in enumerate(values)}
    v = len(values)
    counts = [0] * v
    n = 0
    units: List[Tuple[str, List[str]]] = []
    for uid in sorted(items):
        bucket = items[uid]
        labs = [bucket[r] for r in sorted(bucket) if bucket[r] is not None]
        if len(labs) < 2:
            continue
        n += len(labs)
        for lab in labs:
            counts[rank[lab]] += 1
        units.append((uid, labs))
    marg = [Fraction(c) for c in counts]

    def dist(a: str, b: str) -> Fraction:
        if a == b:
            return Fraction(0)
        if metric == "nominal":
            return Fraction(1)
        if metric == "interval":
            return (numbers[a] - numbers[b]) ** 2
        if metric == "ratio":
            return ((numbers[a] - numbers[b]) / (numbers[a] + numbers[b])) ** 2
        i, j = rank[a], rank[b]
        lo, hi = (i, j) if i < j else (j, i)
        span = sum((marg[g] for g in range(lo, hi + 1)), Fraction(0))
        return (span - (marg[i] + marg[j]) / 2) ** 2

    if n < 2:
        return {"n": n, "do": None, "de": None, "alpha": None,
                "marg": dict(zip(values, marg)), "do_raw": Fraction(0),
                "unit_share": {}, "value_share": {}}
    do_raw = Fraction(0)
    per_unit_raw: Dict[str, Fraction] = {}
    for uid, labs in units:
        weight = Fraction(2, len(labs) - 1)
        local = Fraction(0)
        for i in range(len(labs)):
            for j in range(i + 1, len(labs)):
                local += weight * dist(labs[i], labs[j])
        per_unit_raw[uid] = local
        do_raw += local
    de_raw = Fraction(0)
    value_raw: Dict[str, Fraction] = {val: Fraction(0) for val in values}
    for uid, labs in units:
        weight = Fraction(2, len(labs) - 1)
        for i in range(len(labs)):
            for j in range(i + 1, len(labs)):
                piece = weight * dist(labs[i], labs[j]) / 2
                value_raw[labs[i]] += piece
                value_raw[labs[j]] += piece
    for i in range(v):
        for j in range(v):
            de_raw += marg[i] * marg[j] * dist(values[i], values[j])
    do = do_raw / n
    de = de_raw / (Fraction(n) * Fraction(n - 1))
    alpha = None if de == 0 else Fraction(1) - do / de
    return {"n": n, "do": do, "de": de, "alpha": alpha,
            "marg": dict(zip(values, marg)), "do_raw": do_raw,
            "unit_share": {uid: (raw / do_raw if do_raw else Fraction(0))
                           for uid, raw in per_unit_raw.items()},
            "value_share": {val: (raw / do_raw if do_raw else Fraction(0))
                            for val, raw in value_raw.items()}}


def audit_model(model: Dict[str, Any],
                items: Dict[str, Dict[str, Optional[str]]],
                order: Optional[Sequence[str]]) -> List[str]:
    """L12: re-derive every reported number through the second path."""
    issues: List[str] = []
    if model["schema"] != SCHEMA:
        issues.append("schema stamp drifted")
    if model["version"] != VERSION:
        issues.append("version stamp drifted")
    metric = model["metric"]
    try:
        brute = brute_force(items, metric, order)
    except (InputError, EmptyData, ZeroDivisionError) as exc:
        return [f"independent recompute raised: {exc}"]
    exact = model["exact"]
    if int(brute["n"]) != model["n_pairable"]:
        issues.append(f"n_pairable {model['n_pairable']} != restated "
                      f"{brute['n']} (L2)")
    for key in ("do", "de"):
        got, want = exact[key], brute[key]
        if got is None:
            if want is not None and want != 0:
                issues.append(f"{key} reported None but recompute gives "
                              f"{float(want)}")
        elif want is None or abs(float(got) - float(want)) > 1e-12:
            issues.append(f"{key} {float(got)} != restated "
                          + ("None" if want is None else str(float(want))))
    if (exact["alpha"] is None) != (brute["alpha"] is None):
        issues.append("one path leaves alpha undefined, the other defines it")
    elif exact["alpha"] is not None and brute["alpha"] is not None:
        if abs(float(exact["alpha"]) - float(brute["alpha"])) > 1e-12:
            issues.append(f"alpha {float(exact['alpha'])} != restated "
                          f"{float(brute['alpha'])}")
    # L6: the float the user reads must match the restated exact value.
    if model["alpha"] is not None and brute["alpha"] is not None:
        if abs(model["alpha"] - float(brute["alpha"])) > 5e-7:
            issues.append(f"reported alpha {model['alpha']} drifted (L6) "
                          f"from restated {float(brute['alpha'])}")
    if model["band"] != band_of(brute["alpha"]):
        issues.append("band does not match the restated alpha")
    if model["alpha"] is None and model["reason"] is None:
        issues.append("alpha is undefined but no reason was reported")
    if model["alpha"] is not None and model["reason"] is not None:
        issues.append("alpha is defined but a reason was still reported")
    # L3 marginals: reported row sums must equal raw value counts
    for val, got in model["marginals"].items():
        want = brute["marg"].get(val)
        if want is None:
            issues.append(f"marginal reported for unseen value {val!r}")
        elif abs(float(got) - float(want)) > 1e-9:
            issues.append(f"marginal for {val!r} is {got}, restated "
                          f"{float(want)}")
    # L3 matrix invariants
    o = exact["o"]
    values = exact["values"]
    v = len(values)
    if len(o) != v or any(len(row) != v for row in o):
        issues.append("coincidence matrix is not square over the value set")
    else:
        seen_neg = False
        for a in range(v):
            for b in range(v):
                if o[a][b] < 0 and not seen_neg:
                    issues.append("coincidence cell ("
                                  + repr(values[a]) + ", "
                                  + repr(values[b])
                                  + ") is negative: " + str(o[a][b]))
                    seen_neg = True
                if o[a][b] != o[b][a]:
                    issues.append("coincidence matrix is not symmetric (L3)")
                    break
            if sum(o[a]) != exact["marg"][a]:
                issues.append(f"row sum for {values[a]!r} != its marginal (L3)")
        if sum((sum(row) for row in o), Fraction(0)) != exact["n"]:
            issues.append("coincidence matrix total != n_pairable (L3)")
    # L9 shares
    if exact["do_raw"] > 0:
        unit_total = sum((r["share"] for r in model["per_unit"]
                          if r["share"] is not None), 0.0)
        if abs(unit_total - 1.0) > 1e-4:
            issues.append(f"per-unit shares sum to {unit_total}, not 1 (L9)")
        value_total = sum((r["share"] for r in model["per_value"]
                           if r["share"] is not None), 0.0)
        if abs(value_total - 1.0) > 1e-4:
            issues.append(f"per-value shares sum to {value_total}, not 1 (L9)")
        for row in model["per_unit"]:
            want = brute["unit_share"].get(row["unit"])
            if want is None:
                issues.append(f"attribution names unknown unit {row['unit']!r}")
            elif abs(float(row["share"]) - float(want)) > 1e-5:
                issues.append(f"per-unit share for {row['unit']!r} drifted (L9)")
        for row in model["per_value"]:
            want = brute["value_share"].get(row["value"])
            if want is None:
                issues.append(f"attribution names unknown value "
                              f"{row['value']!r}")
            elif abs(float(row["share"]) - float(want)) > 1e-5:
                issues.append(f"per-value share for {row['value']!r} drifted "
                              "(L9)")
    elif any(r["share"] for r in model["per_unit"] + model["per_value"]):
        issues.append("zero observed disagreement but a nonzero share (L9)")
    # L2 bookkeeping
    split = build_units(items)
    if model["units_pairable"] != len(split["pairable"]):
        issues.append("units_pairable drifted")
    if model["units_unpairable"] != len(split["unpairable"]):
        issues.append("units_unpairable drifted")
    if model["units_total"] != split["units_total"]:
        issues.append("units_total drifted")
    if model["values_missing"] != split["missing_cells"]:
        issues.append("values_missing drifted")
    if sorted(model["unpairable_units"]) != sorted(split["unpairable"]):
        issues.append("unpairable unit ids drifted")
    if (model["units_pairable"] + model["units_unpairable"]
            != model["units_total"]):
        issues.append("pairable + unpairable != units_total")
    if model["n_pairable"] != sum(len(u) for u in split["pairable"]):
        issues.append("n_pairable != sum of per-unit value counts (L2)")
    # L11 congruence
    if model["congruence"] is not None:
        con = model["congruence"]
        if (con["alpha"] is None) != (model["alpha"] is None):
            issues.append("congruence path and alpha disagree on definedness"
                          " (L11)")
        elif con["alpha"] is not None and model["alpha"] is not None:
            if abs(con["alpha"] - model["alpha"]) > 1e-5:
                issues.append(f"congruence alpha {con['alpha']} != primary "
                              f"{model['alpha']} (L11)")
        if con["n"] != model["n_pairable"]:
            issues.append("congruence n != n_pairable (L11)")
    # L10 bootstrap containment + accounting
    boot = model.get("bootstrap")
    if boot:
        if boot["ci_low"] is not None:
            if boot["ci_low"] > boot["ci_high"]:
                issues.append("bootstrap interval is inverted (L10)")
            if model["alpha"] is None:
                issues.append("bootstrap interval exists for an undefined alpha")
            elif not (boot["ci_low"] - 1e-9 <= model["alpha"]
                      <= boot["ci_high"] + 1e-9):
                issues.append("point alpha sits outside its own bootstrap "
                              "interval (L10)")
        elif boot["reason"] is None:
            issues.append("bootstrap gave no interval and no reason (L10)")
        if boot["usable"] + boot["degenerate"] != boot["iterations"]:
            issues.append("bootstrap resample accounting is wrong (L10)")
    # leave-one-out band coherence
    loo = model.get("leave_one_rater_out")
    if loo is not None:
        if len(loo) != model["raters_total"]:
            issues.append("leave-one-out does not cover every rater")
        for row in loo:
            want = band_of(None if row["alpha"] is None
                           else Fraction(str(row["alpha"])))
            if row["band"] != want:
                issues.append(f"leave-one-out band wrong for {row['rater']!r}")
    # cross-metric coherence
    for name, row in model["all_metrics"].items():
        if name == metric:
            issues.append("all_metrics repeats the primary metric")
        if name not in METRICS:
            issues.append(f"all_metrics holds unknown metric {name!r}")
        if row["alpha"] is None and row["reason"] is None:
            issues.append(f"all_metrics {name} undefined without a reason")
        want = band_of(None if row["alpha"] is None
                       else Fraction(str(row["alpha"])))
        if row["band"] != want:
            issues.append(f"all_metrics {name} band mismatch")
    return issues


def gate_alpha(alpha: Optional[float], band: str, min_alpha: Optional[float],
               require_band: Optional[str], name: str = "alpha") -> List[str]:
    """Named, greppable gate failures (L7)."""
    fails: List[str] = []
    if min_alpha is not None:
        if alpha is None:
            fails.append(f"gate:alpha_undefined {name} is undefined, cannot "
                         f"clear --min-alpha {min_alpha}")
        elif alpha < min_alpha:
            fails.append(f"gate:min_alpha {name} {alpha:.6f} < {min_alpha} "
                         f"(band {band})")
    if require_band and band != require_band:
        fails.append(f"gate:band {name} is {band}, required {require_band}")
    return fails


# --------------------------------------------------------------------------
# SVG (L4/L7 visual: heatmap + gauge + contributors)
# --------------------------------------------------------------------------

PALETTE = {
    "bg": "#0d1117", "panel": "#161b22", "grid": "#30363d",
    "fg": "#c9d1d9", "muted": "#8b949e",
    "good": "#3fb950", "warn": "#d29922", "bad": "#f85149",
    "blue": "#58a6ff", "purple": "#bc8cff", "white": "#e6edf3",
}
FONT = "ui-sans-serif,-apple-system,'Segoe UI',Arial,sans-serif"
MONO = "ui-monospace,SFMono-Regular,Menlo,Consolas,monospace"


def _lum(hexcol: str) -> float:
    if not HEX_RE.match(hexcol):
        raise Violation(f"bad hex colour {hexcol!r}")
    h = hexcol.lstrip("#")
    chans = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255.0
        chans.append(c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * chans[0] + 0.7152 * chans[1] + 0.0722 * chans[2]


def contrast_ratio(fg: str, bg: str) -> float:
    hi = max(_lum(fg), _lum(bg))
    lo = min(_lum(fg), _lum(bg))
    return (hi + 0.05) / (lo + 0.05)


def _mix(a: str, b: str, t: float) -> str:
    """Linear hex blend; t=0 -> a, t=1 -> b."""
    ca = [int(a.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]
    cb = [int(b.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]
    vals = []
    for i in range(3):
        vals.append(max(0, min(255, int(round(ca[i] + (cb[i] - ca[i]) * t)))))
    return "#{:02x}{:02x}{:02x}".format(*vals)


def esc(text: Any) -> str:
    return (str(text).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def band_colour(alpha: Optional[float]) -> str:
    if alpha is None:
        return PALETTE["muted"]
    if alpha >= 0.800:
        return PALETTE["good"]
    if alpha >= 0.667:
        return PALETTE["warn"]
    if alpha >= 0:
        return PALETTE["bad"]
    return PALETTE["purple"]


def fmt_a(value: Optional[float]) -> str:
    return "undefined" if value is None else f"{value:.3f}"


def make_svg(model: Dict[str, Any], title: str) -> str:
    """Coincidence heatmap + alpha gauge + top disagreement contributors."""
    values = model["values"]
    v = len(values)
    o = model["coincidence"]
    left = 96
    cell = max(34, min(64, int(560 / max(v, 1))))
    heat_top = 92
    grid_w = cell * v
    heat_h = cell * v
    gauge_top = heat_top + heat_h + 66
    bars_top = gauge_top + 104
    contributors = sorted((r for r in model["per_unit"] if r["share"]),
                          key=lambda r: (-r["share"], r["unit"]))[:8]
    n_bars = len(contributors)
    bars_h = 30 + n_bars * 24
    width = max(760, left + grid_w + 190)
    height = bars_top + bars_h + 30
    omax = max((max(row) for row in o), default=0.0) or 1.0
    parts: List[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="'
        f'{height}" viewBox="0 0 {width} {height}" role="img" '
        f'aria-label="{esc(title)} - Krippendorff alpha '
        f'{fmt_a(model["alpha"])} band {esc(model["band"])} '
        f'metric {esc(model["metric"])}">',
        f'<rect x="0" y="0" width="{width}" height="{height}" '
        f'fill="{PALETTE["bg"]}"/>',
        f'<text x="24" y="34" font-family="{FONT}" font-size="18" '
        f'font-weight="600" fill="{PALETTE["fg"]}">{esc(title)}</text>',
        f'<text x="24" y="56" font-family="{FONT}" font-size="12.5" '
        f'fill="{PALETTE["muted"]}">metric {esc(model["metric"])} · '
        f'{model["units_pairable"]}/{model["units_total"]} pairable units · '
        f'n={model["n_pairable"]} pairable values · '
        f'{model["raters_total"]} rater(s)</text>',
        f'<text x="24" y="78" font-family="{FONT}" font-size="12.5" '
        f'fill="{band_colour(model["alpha"])}">alpha '
        f'{fmt_a(model["alpha"])} [{esc(model["band"])}]'
        + (f' · 95% CI [{model["bootstrap"]["ci_low"]:.3f}, '
           f'{model["bootstrap"]["ci_high"]:.3f}]'
           if model.get("bootstrap") and
           model["bootstrap"].get("ci_low") is not None else "")
        + "</text>",
        f'<text x="24" y="{heat_top - 10}" font-family="{FONT}" font-size="13" '
        f'font-weight="600" fill="{PALETTE["fg"]}">Coincidence matrix '
        f"o(v,v') (off-diagonal = disagreement mass)</text>",
    ]
    for a in range(v):
        for b in range(v):
            val = o[a][b]
            t = max(0.0, min(1.0, val / omax))
            fill = PALETTE["panel"] if a == b else _mix(PALETTE["panel"],
                                                        PALETTE["blue"], t)
            x = left + b * cell
            y = heat_top + a * cell
            parts.append(f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" '
                         f'fill="{fill}" stroke="{PALETTE["grid"]}" '
                         f'stroke-width="1"/>')
            fg = (PALETTE["white"]
                  if contrast_ratio(PALETTE["white"], fill) >= 3
                  else PALETTE["fg"])
            parts.append(f'<text x="{x + cell / 2:g}" y="{y + cell / 2 + 4:g}" '
                         f'font-family="{MONO}" font-size="11" '
                         f'text-anchor="middle" fill="{fg}">{esc(f"{val:g}")}'
                         "</text>")
    for a in range(v):
        cx = left + a * cell + cell / 2
        cy = heat_top + a * cell + cell / 2
        parts.append(f'<text x="{cx:g}" y="{heat_top - 8}" font-family="{MONO}" '
                     f'font-size="11" text-anchor="middle" '
                     f'fill="{PALETTE["muted"]}">{esc(values[a])}</text>')
        parts.append(f'<text x="{left - 10}" y="{cy + 4:g}" '
                     f'font-family="{MONO}" font-size="11" text-anchor="end" '
                     f'fill="{PALETTE["muted"]}">{esc(values[a])}</text>')
        parts.append(f'<text x="{left + grid_w + 12}" y="{cy + 4:g}" '
                     f'font-family="{MONO}" font-size="11" '
                     f'fill="{PALETTE["muted"]}">n={model["marginals"][values[a]]:g}'
                     "</text>")
    # gauge
    gx = 24
    gw = min(640, width - 232)

    def gpos(alpha_val: float) -> float:
        return gx + ((max(-0.5, min(1.0, alpha_val)) + 0.5) / 1.5) * gw

    parts.append(f'<text x="{gx}" y="{gauge_top}" font-family="{FONT}" '
                 f'font-size="13" font-weight="600" fill="{PALETTE["fg"]}">'
                 "Alpha vs Krippendorff bands</text>")
    parts.append(f'<rect x="{gx}" y="{gauge_top + 14}" width="{gw}" height="18" '
                 f'rx="4" fill="{PALETTE["panel"]}" '
                 f'stroke="{PALETTE["grid"]}"/>')
    parts.append(f'<rect x="{gpos(0):.1f}" y="{gauge_top + 14}" '
                 f'width="{gpos(0.667) - gpos(0):.1f}" height="18" '
                 f'fill="{PALETTE["bad"]}" opacity="0.30"/>')
    parts.append(f'<rect x="{gpos(0.667):.1f}" y="{gauge_top + 14}" '
                 f'width="{gpos(0.800) - gpos(0.667):.1f}" height="18" '
                 f'fill="{PALETTE["warn"]}" opacity="0.35"/>')
    parts.append(f'<rect x="{gpos(0.800):.1f}" y="{gauge_top + 14}" '
                 f'width="{gpos(1.0) - gpos(0.800):.1f}" height="18" '
                 f'fill="{PALETTE["good"]}" opacity="0.35"/>')
    alpha = model["alpha"]
    if alpha is not None:
        px = gpos(alpha)
        parts.append(f'<line x1="{px:.1f}" y1="{gauge_top + 8}" x2="{px:.1f}" '
                     f'y2="{gauge_top + 38}" stroke="{band_colour(alpha)}" '
                     'stroke-width="3"/>')
        parts.append(f'<text x="{px:.1f}" y="{gauge_top + 54}" '
                     f'font-family="{MONO}" font-size="12" '
                     f'text-anchor="middle" fill="{band_colour(alpha)}">'
                     f"{fmt_a(alpha)}</text>")
    else:
        parts.append(f'<text x="{gx + 4}" y="{gauge_top + 27}" '
                     f'font-family="{MONO}" font-size="11" '
                     f'fill="{PALETTE["muted"]}">undefined: '
                     f'{esc(model["reason"] or "")}</text>')
    for tick in (0.0, 0.667, 0.8, 1.0):
        tx = gpos(tick)
        parts.append(f'<line x1="{tx:.1f}" y1="{gauge_top + 32}" '
                     f'x2="{tx:.1f}" y2="{gauge_top + 38}" '
                     f'stroke="{PALETTE["grid"]}"/>')
        parts.append(f'<text x="{tx:.1f}" y="{gauge_top + 50}" '
                     f'font-family="{MONO}" font-size="10" '
                     f'text-anchor="middle" fill="{PALETTE["muted"]}">'
                     f"{tick:g}</text>")
    # contributors
    parts.append(f'<text x="{gx}" y="{bars_top}" font-family="{FONT}" '
                 f'font-size="13" font-weight="600" fill="{PALETTE["fg"]}">'
                 "Top disagreement contributors (share of observed "
                 "disagreement)</text>")
    if not contributors:
        parts.append(f'<text x="{gx}" y="{bars_top + 24}" font-family="{MONO}" '
                     f'font-size="11.5" fill="{PALETTE["muted"]}">no observed '
                     "disagreement to attribute</text>")
    bw = min(420, width - 260)
    for i, row in enumerate(contributors):
        y = bars_top + 16 + i * 24
        w = max(2.0, bw * row["share"])
        parts.append(f'<text x="{gx}" y="{y + 12}" font-family="{MONO}" '
                     f'font-size="11" fill="{PALETTE["muted"]}">'
                     f'{esc(row["unit"])}</text>')
        parts.append(f'<rect x="{gx + 92}" y="{y}" width="{w:.1f}" height="15" '
                     f'rx="2" fill="{PALETTE["bad"]}" opacity="0.75"/>')
        parts.append(f'<text x="{gx + 100 + w:.1f}" y="{y + 12}" '
                     f'font-family="{MONO}" font-size="11" '
                     f'fill="{PALETTE["fg"]}">{row["share"] * 100:.1f}%</text>')
    parts.append("</svg>")
    return "\n".join(parts)


def audit_svg(svg: str, model: Dict[str, Any]) -> List[str]:
    """DOM-level checks: parses, every value labelled, shares match the model."""
    issues: List[str] = []
    try:
        root = ET.fromstring(svg)
    except ET.ParseError as exc:
        return [f"svg does not parse: {exc}"]
    if root.tag.rsplit("}", 1)[-1] != "svg":
        issues.append(f"svg root is {root.tag!r}")
        return issues
    if root.get("role") != "img" or not root.get("aria-label"):
        issues.append("svg lacks role=img or aria-label")
    try:
        width = float(root.get("width"))
        height = float(root.get("height"))
    except (TypeError, ValueError):
        issues.append("svg width/height missing or non-numeric")
        return issues
    if not (200 <= width <= 4000 and 200 <= height <= 4000):
        issues.append(f"svg dimensions out of range: {width}x{height}")
    texts = root.findall(".//{*}text")
    rects = root.findall(".//{*}rect")
    if len(rects) < 1 + len(model["values"]) ** 2:
        issues.append(f"expected {len(model['values']) ** 2} heat cells, found "
                      f"fewer ({len(rects)} rects total)")
    shown = {(t.text or "") for t in texts}
    for val in model["values"]:
        if val not in shown:
            issues.append(f"value {val!r} has no axis label in the svg")
    alpha = model["alpha"]
    if alpha is not None and fmt_a(alpha) not in shown:
        issues.append("alpha value is not rendered in the svg")
    elif alpha is None and not any((t.text or "").startswith("undefined")
                                   for t in texts):
        issues.append("undefined alpha is not explained in the svg")
    # every rect inside the canvas
    for el in rects:
        try:
            x = float(el.get("x", 0))
            y = float(el.get("y", 0))
            w = float(el.get("width", 0))
            h = float(el.get("height", 0))
        except (TypeError, ValueError):
            issues.append("rect geometry is not numeric")
            continue
        if x < 0 or y < 0 or x + w > width + 0.5 or y + h > height + 0.5:
            issues.append(f"rect at ({x:g},{y:g}) spills the {width:g}x"
                          f"{height:g} canvas")
            break
    for el in texts:
        try:
            if float(el.get("y", 0)) > height:
                issues.append(f"text {el.text!r} renders below the canvas")
                break
        except (TypeError, ValueError):
            issues.append("text position is not numeric")
            break
    # text contrast against the dark canvas
    for el in texts:
        fill = el.get("fill", "")
        if fill.startswith("#") and contrast_ratio(fill, PALETTE["bg"]) < 2.5:
            issues.append(f"text fill {fill} is unreadable on the canvas")
            break
    contributors = sorted((r for r in model["per_unit"] if r["share"]),
                          key=lambda r: (-r["share"], r["unit"]))[:8]
    for row in contributors:
        if row["unit"] not in shown:
            issues.append(f"top contributor {row['unit']!r} missing from svg")
    return issues


# --------------------------------------------------------------------------
# renderers
# --------------------------------------------------------------------------

def to_jsonable(model: Dict[str, Any]) -> Dict[str, Any]:
    """Public view: exact internals dropped, Fractions -> floats."""
    out = {k: v for k, v in model.items() if k != "exact"}
    boot = out.get("bootstrap")
    if boot:
        boot = dict(boot)
        conf = boot.get("confidence")
        boot["confidence"] = (float(conf) if isinstance(conf, Fraction)
                              else conf)
        out["bootstrap"] = boot
    return out


def render_text(model: Dict[str, Any], fails: Sequence[str],
                issues: Sequence[str], title: Optional[str] = None) -> str:
    lines: List[str] = []
    head = title or "Krippendorff's alpha reliability"
    lines.append(head)
    lines.append("=" * max(len(head), 24))
    lines.append(f"metric                : {model['metric']} "
                 f"(order: {model['order_source']})")
    lines.append(f"values ({len(model['values'])})"
                 f"{' ' * max(0, 18 - len(str(len(model['values']))))}: "
                 f"{', '.join(model['values'])}")
    lines.append(f"raters                : {', '.join(model['raters']) or '-'}")
    lines.append(f"units                 : {model['units_pairable']} pairable"
                 f" / {model['units_total']} total"
                 f"   unpairable: {model['units_unpairable']}"
                 f" ({model['unpairable_share'] * 100:.1f}%)")
    lines.append(f"pairable values (n)   : {model['n_pairable']}"
                 f"   (not m*N: {model['values_missing']} missing cell(s) "
                 "excluded)")
    lines.append(f"coders per unit       : min {model['m_min']}, "
                 f"max {model['m_max']}")
    lines.append("")
    suffix = f"  reason: {model['reason']}" if model["reason"] else ""
    lines.append(f"ALPHA                 : {fmt_a(model['alpha'])}"
                 f"  [{model['band']}]{suffix}")
    lines.append(f"  Do / De             : "
                 f"{'-' if model['do'] is None else f'{model['do']:.6f}'} / "
                 f"{'-' if model['de'] is None else f'{model['de']:.6f}'}")
    boot = model.get("bootstrap")
    if boot and boot.get("ci_low") is not None:
        lines.append(f"  bootstrap {boot['confidence'] * 100:.0f}% CI : "
                     f"[{boot['ci_low']:.3f}, {boot['ci_high']:.3f}] "
                     f"({boot['iterations']} unit resamples, seed "
                     f"{boot['seed']})")
    elif boot:
        lines.append(f"  bootstrap           : n/a  ({boot['reason']})")
    con = model.get("congruence")
    if con:
        lines.append(f"  kappa congruence    : kappa_F {con['kappa_f']:.4f} "
                     f"(m={con['m']}, Pbar {con['pbar']:.4f}, "
                     f"Pe {con['pe']:.4f}) -> alpha "
                     f"{fmt_a(con['alpha'])}  [L11 cross-check]")
    lines.append("")
    lines.append("marginals n_c         : " + "  ".join(
        f"{v}={model['marginals'][v]:g}" for v in model["values"]))
    lines.append("")
    lines.append(f"per-metric view       : {model['metric']} "
                 f"{fmt_a(model['alpha'])} [{model['band']}]"
                 + "".join(f"  |  {name} {fmt_a(row['alpha'])} "
                           f"[{row['band']}]"
                           for name, row in sorted(
                               model["all_metrics"].items())))
    worst = sorted((r for r in model["per_unit"] if r["share"]),
                   key=lambda r: (-r["share"], r["unit"]))[:5]
    if worst:
        lines.append("")
        lines.append("top disagreeing units :")
        for row in worst:
            lines.append(f"  {row['unit']:<24} share {row['share'] * 100:5.1f}%"
                         f"   d {row['d']:.4f}")
    vworst = sorted((r for r in model["per_value"] if r["share"]),
                    key=lambda r: (-r["share"], str(r["value"])))[:5]
    if vworst:
        lines.append("top blame categories  :")
        for row in vworst:
            lines.append(f"  {str(row['value']):<24} share "
                         f"{row['share'] * 100:5.1f}%   n_c {row['n_c']:g}")
    loo = model.get("leave_one_rater_out")
    if loo:
        lines.append("")
        lines.append("leave-one-rater-out   :")
        for row in loo:
            dtxt = "-" if row["delta"] is None else f"{row['delta']:+.4f}"
            lines.append(f"  drop {row['rater']:<16} alpha "
                         f"{fmt_a(row['alpha']):<12} [{row['band']}] "
                         f"delta {dtxt}"
                         + (f"  ({row['reason']})"
                            if row["reason"] and row["alpha"] is None else ""))
    if model["unpairable_units"]:
        shown = ", ".join(model["unpairable_units"][:8])
        more = (" ..." if len(model["unpairable_units"]) > 8 else "")
        lines.append(f"unpairable units      : {shown}{more}")
    if fails:
        lines.append("")
        lines.append("GATE FAILURES:")
        lines += [f"  - {f}" for f in fails]
    if issues:
        lines.append("")
        lines.append("AUDIT FINDINGS:")
        lines += [f"  - {i}" for i in issues]
    return "\n".join(lines)


def render_markdown(model: Dict[str, Any], fails: Sequence[str],
                    issues: Sequence[str], title: Optional[str] = None) -> str:
    head = title or "Krippendorff's alpha reliability"
    out: List[str] = [f"## {head}", ""]
    out.append(f"- metric: **{model['metric']}**  "
               f"(order: {model['order_source']})")
    out.append(f"- units: **{model['units_pairable']}** pairable / "
               f"**{model['units_total']}** total "
               f"({model['units_unpairable']} unpairable, "
               f"{model['unpairable_share'] * 100:.1f}%)")
    out.append(f"- n (pairable values): **{model['n_pairable']}**; "
               f"missing cells: {model['values_missing']}")
    band_txt = f"**{fmt_a(model['alpha'])} — {model['band']}**"
    reason = f" ({model['reason']})" if model["reason"] else ""
    out.append(f"- alpha: {band_txt}{reason}")
    boot = model.get("bootstrap")
    if boot and boot.get("ci_low") is not None:
        out.append(f"- {boot['confidence'] * 100:.0f}% bootstrap CI: "
                   f"[{boot['ci_low']:.3f}, {boot['ci_high']:.3f}] "
                   f"({boot['iterations']} unit resamples)")
    out.append("")
    out.append("| value | n_c | disagreement share |")
    out.append("|---|---:|---:|")
    for row in model["per_value"]:
        out.append(f"| `{row['value']}` | {row['n_c']:g} | "
                   f"{row['share'] * 100:.1f}% |")
    worst = sorted((r for r in model["per_unit"] if r["share"]),
                   key=lambda r: (-r["share"], r["unit"]))[:5]
    if worst:
        out.append("")
        out.append("Worst units:")
        for row in worst:
            out.append(f"- `{row['unit']}` — {row['share'] * 100:.1f}% of all "
                       "observed disagreement")
    if fails:
        out.append("")
        out.append("Gate failures:")
        out += [f"- {f}" for f in fails]
    if issues:
        out.append("")
        out.append("Audit findings:")
        out += [f"- {i}" for i in issues]
    return "\n".join(out)


# --------------------------------------------------------------------------
# fixture generation (deterministic; no clock, no network)
# --------------------------------------------------------------------------

def generate_fixture(n_units: int, n_raters: int = 3, values: int = 3,
                     disagree: float = 0.20, missing: float = 0.10,
                     seed: int = DEFAULT_SEED) -> str:
    """JSONL fixture: `disagree` flips vs the unit's reference label,
    `missing` drops cells. Same seed -> identical bytes (L8)."""
    if not (0.0 <= disagree <= 1.0) or not (0.0 <= missing <= 1.0):
        raise InputError("--disagree-rate and missing share must be in [0, 1]")
    if values < 2 or n_raters < 2:
        raise InputError("--generate needs --raters >= 2 and at least 2 values")
    rng = random.Random(seed)
    labels = [f"v{i + 1}" for i in range(values)]
    rows: List[str] = []
    for u in range(1, n_units + 1):
        ref = rng.choice(labels)
        for k in range(n_raters):
            if rng.random() < missing:
                rows.append(json.dumps({"item_id": f"u{u:04d}",
                                        "rater": f"r{k + 1}",
                                        "label": None}, sort_keys=True))
                continue
            lab = ref
            if rng.random() < disagree:
                others = [x for x in labels if x != ref]
                lab = rng.choice(others)
            rows.append(json.dumps({"item_id": f"u{u:04d}",
                                    "rater": f"r{k + 1}",
                                    "label": lab}, sort_keys=True))
    return "\n".join(rows) + "\n"


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def _read_input(path: str) -> str:
    if path == "-":
        return sys.stdin.read()
    if path.endswith(".gz"):
        with gzip.open(path, "rt", encoding="utf-8") as handle:
            return handle.read()
    with open(path, "r", encoding="utf-8") as handle:
        return handle.read()


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="krippendorff_alpha.py",
        description="Krippendorff's alpha over long-format multi-rater JSON "
                    "(nominal/ordinal/interval/ratio, missing data allowed).",
        epilog="exit: 0 clean | 1 gate/audit | 2 bad input | 3 nothing "
               "computable")
    ap.add_argument("input", nargs="?", default="-",
                    help=".jsonl/.json/.jsonl.gz, or - for stdin")
    ap.add_argument("--item-key", help="unit id key (default: alias scan)")
    ap.add_argument("--rater-key", help="rater name key (default: alias scan)")
    ap.add_argument("--label-key", help="label key (default: alias scan)")
    ap.add_argument("--metric", choices=METRICS, default=DEFAULT_METRIC,
                    help="level of measurement (default nominal)")
    ap.add_argument("--order",
                    help="comma-separated total value order; required for "
                         "non-numeric ordinal data")
    ap.add_argument("--values",
                    help="comma-separated value vocabulary; out-of-vocabulary "
                         "labels become missing")
    ap.add_argument("--bootstrap", type=int, default=0, metavar="N",
                    help="N unit-resamples for a percentile CI (0 = none)")
    ap.add_argument("--seed", type=int, default=DEFAULT_SEED)
    ap.add_argument("--confidence", default="0.95",
                    help="bootstrap confidence level (default 0.95)")
    ap.add_argument("--min-alpha", type=float,
                    help="fail (exit 1) if alpha below this")
    ap.add_argument("--require-band", choices=BAND_NAMES,
                    help="fail unless alpha lands in this Krippendorff band")
    ap.add_argument("--max-unpairable-share", type=float,
                    help="fail if unpairable units exceed this share [0,1]")
    ap.add_argument("--leave-one-out", action="store_true",
                    help="alpha per rater dropped (outlier coder)")
    ap.add_argument("--check", action="store_true",
                    help="independent recompute audit; exit 1 on findings")
    ap.add_argument("--svg", metavar="PATH", help="write an SVG report card")
    ap.add_argument("--markdown", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--quiet", action="store_true", help="suppress the report")
    ap.add_argument("--generate", type=int, metavar="N",
                    help="emit an N-unit synthetic fixture to stdout and exit")
    ap.add_argument("--raters", type=int, default=3, metavar="M",
                    help="coders per unit for --generate (default 3)")
    ap.add_argument("--value-count", type=int, default=3, metavar="K",
                    help="distinct labels for --generate (default 3)")
    ap.add_argument("--disagree-rate", type=float, default=0.20,
                    help="label-flip rate for --generate (default 0.20)")
    ap.add_argument("--missing-rate", type=float, default=0.10,
                    help="missing-cell rate for --generate (default 0.10)")
    ap.add_argument("--title", help="report title")
    return ap


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = build_parser()
    args = ap.parse_args(argv)
    try:
        if args.generate is not None:
            sys.stdout.write(generate_fixture(
                args.generate, args.raters, args.value_count,
                args.disagree_rate, args.missing_rate, args.seed))
            return RC_OK
        order = ([s.strip() for s in args.order.split(",") if s.strip()]
                 if args.order else None)
        if order is not None and len(order) != len(set(order)):
            raise InputError("--order lists a value twice")
        values = ([s.strip() for s in args.values.split(",") if s.strip()]
                  if args.values else None)
        conf = Fraction(args.confidence)
        if not (Fraction(0) < conf < Fraction(1)):
            raise InputError("--confidence must be strictly between 0 and 1")
        raw = _read_input(args.input)
        items = parse_records(raw, args.item_key, args.rater_key,
                              args.label_key, values)
        model = model_for(items, args.metric, order, args.bootstrap,
                          args.seed, conf, args.leave_one_out)
    except InputError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return RC_INPUT
    except EmptyData as exc:
        print(f"no data: {exc}", file=sys.stderr)
        return RC_EMPTY
    except (OSError, json.JSONDecodeError, ValueError, ZeroDivisionError,
            KeyError) as exc:
        print(f"error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return RC_INPUT
    fails = gate_alpha(model["alpha"], model["band"], args.min_alpha,
                       args.require_band)
    if (args.max_unpairable_share is not None
            and model["unpairable_share"] > args.max_unpairable_share):
        fails.append(f"gate:unpairable {model['unpairable_share'] * 100:.1f}% "
                     f"of units are unpairable (<2 coders), max allowed "
                     f"{args.max_unpairable_share * 100:.1f}% "
                     f"(e.g. {', '.join(model['unpairable_units'][:3])})")
    issues = audit_model(model, items, order) if args.check else []
    svg_path = None
    if args.svg:
        svg = make_svg(model, args.title or "Krippendorff's alpha")
        try:
            with open(args.svg, "w", encoding="utf-8") as handle:
                handle.write(svg)
        except OSError as exc:
            print(f"error: cannot write --svg: {exc}", file=sys.stderr)
            return RC_INPUT
        if args.check:
            issues += audit_svg(svg, model)
        svg_path = args.svg
    if args.json:
        print(json.dumps(to_jsonable(model), indent=2, sort_keys=True))
    elif args.markdown:
        print(render_markdown(model, fails, issues, args.title))
    elif not args.quiet:
        print(render_text(model, fails, issues, args.title))
    elif fails or issues:
        for f in fails:
            print(f"FAIL {f}", file=sys.stderr)
        for i in issues:
            print(f"AUDIT {i}", file=sys.stderr)
    if svg_path and not args.quiet and not args.json:
        print(f"svg: {svg_path}")
    if issues:
        return RC_GATE
    if fails:
        return RC_GATE
    return RC_OK


if __name__ == "__main__":
    sys.exit(main())
