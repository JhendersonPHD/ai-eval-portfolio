#!/usr/bin/env python3
"""inter_rater_kappa.py — Cohen + Fleiss agreement reporting over multi-judge labels.

Reads LONG-FORMAT judgement records - one row per (item, rater) verdict - and
reports how much the judges agree: **Fleiss' kappa** overall and per category,
**Cohen's kappa** for every judge pair, optional bootstrap confidence
intervals, Landis-Koch interpretation bands, machine gates and a self-audit.

Input contract (``.jsonl``, ``.jsonl.gz``, ``.json``, ``-`` for stdin)::

    {"item_id": "q1", "rater": "judge_a", "label": "pass"}
    {"item_id": "q1", "rater": "judge_b", "label": "fail"}
    {"item_id": "q1", "rater": "judge_c", "label": "pass"}

A whole-file JSON array, a ``{"labels": [...]}`` / ``{"rows": [...]}`` /
``{"records": [...]}`` wrapper, or true JSONL (one object per line) are all
accepted and told apart. Key names are configurable (``--item-key``,
``--rater-key``, ``--label-key``); without them the aliases ``item_id/item/
task_id/task/question_id/case_id/prompt_id/id``,
``rater/judge/annotator/evaluator/rater_name/marker/scorer`` and
``label/verdict/category/class/rating/grade/score/bucket`` are scanned in order.

Statistical laws, each pinned by ``tools/test_inter_rater_kappa.py``
(prefix ``L``):

L1  SHAPE. Every record needs a non-empty item id, rater name and label.
    A second verdict from the same (item, rater) is a hard input error, never
    silently overwritten or averaged.
L2  FLOOR. At least two distinct raters overall, and at least two raters on
    some item, or the tool exits 3 (no agreement is computable). Items rated
    by fewer than ``--min-raters`` judges are EXCLUDED from every kappa and
    counted in ``excluded_items``; they are reported, not hidden.
L3  FLEISS. With N items and ``n_i`` verdicts on item i::

        P_i  = sum_j n_ij (n_ij - 1) / (n_i (n_i - 1))
        Pbar = (1/N) sum_i P_i
        p_j  = (sum_i n_ij) / (sum_i n_i)        # Light (1995) varying-raters
        Pe   = sum_j p_j ** 2
        k    = (Pbar - Pe) / (1 - Pe)

    The published worked example (N=10 patients, n=14 psychiatrists, k=5)
    reproduces exactly: Pbar 0.378, Pe 0.212, kappa 0.210.
    https://en.wikipedia.org/wiki/Fleiss%27s_kappa
L4  CATEGORY. Per-category kappa treats one category against all others with
    the same P/Pe machinery. A category nobody chose gets kappa ``None`` with
    a reason, never a fabricated 0.0.
L5  COHEN. Pairwise kappa runs over the items BOTH judges rated - never a
    union padded with ghosts. ``po``/``pe`` use Cohen (1960) marginals.
    Identity pinned: with exactly two raters per item, Cohen == the
    two-category-form Fleiss for that pair.
L6  DEGENERACY. ``Pe == 1`` (one category ever used) yields kappa ``None``
    with a reason string. This tool NEVER prints a fake 0 or 1 for an
    undefined statistic.
L7  EXACTNESS. Every statistic is an ``fractions.Fraction``; floats appear only
    at render time. Repeated runs are byte-identical: sorted iteration,
    seed-derived bootstrap streams, no clock, no network.
L8  BANDS. Landis & Koch (1977) on the RAW kappa, inclusive upper bounds:
    < 0 Poor | <= 0.20 Slight | <= 0.40 Fair | <= 0.60 Moderate |
    <= 0.80 Substantial | else Almost perfect. Undefined -> "Undefined".
L9  INTERVAL. Nearest-rank percentile: ``lo = sorted[ceil(alpha/2 * B) - 1]``,
    ``hi = sorted[min(B - 1, ceil((1 - alpha/2) * B) - 1)]`` - the same law as
    ``bootstrap_ci.py`` / ``bootstrap_diff_ci.py``. Pair intervals use
    Bonferroni ``alpha / m`` so m quoted pairs cannot inflate coverage claims.
L10 UNCERTAINTY. The interval is an item-resample (case) bootstrap: items
    are drawn with replacement so each item's agreement structure survives
    the resample; label-shuffling would be a null permutation TEST and is
    deliberately NOT used for a CI. The point estimate must fall inside its
    own interval or the audit fails. Intervals measure sampling noise ONLY;
    they never turn a low kappa into a pass.

Exit codes: 0 clean | 1 gate or audit failure | 2 bad input/usage |
3 no computable agreement.

Refs: Fleiss 1971 (Educ Psych Measurement 41:113-120); Light 1995 (Proc
Stat Computing Section, ASA - varying raters per subject); Landis & Koch 1977
(Biometrics 33:159-174); Cohen 1960 (Educ Psych Measurement 20:37-46);
Sim & Wright 2005 (J Fam Community Med 12(1):3-4, kappa interpretation);
https://en.wikipedia.org/wiki/Fleiss%27s_kappa
https://en.wikipedia.org/wiki/Cohen%27s_kappa
"""

from __future__ import annotations

import argparse
import gzip
import json
import math
import random
import sys
from fractions import Fraction
from typing import Any, Dict, List, Optional, Sequence, Tuple

SCHEMA = "l3-portfolio/inter-rater-kappa/v1"
VERSION = "1.0.0"

RC_OK = 0
RC_GATE = 1
RC_INPUT = 2
RC_EMPTY = 3

ITEM_ALIASES = ("item_id", "item", "task_id", "task", "question_id",
                "case_id", "prompt_id", "id")
RATER_ALIASES = ("rater", "judge", "annotator", "evaluator", "rater_name",
                 "marker", "scorer")
LABEL_ALIASES = ("label", "verdict", "category", "class", "rating", "grade",
                 "score", "bucket")

# (name, lower, upper) with None meaning open-ended on that side.
BANDS: Tuple[Tuple[str, Any, Any], ...] = (
    ("Poor", None, Fraction(0)),
    ("Slight", Fraction(0), Fraction(20, 100)),
    ("Fair", Fraction(20, 100), Fraction(40, 100)),
    ("Moderate", Fraction(40, 100), Fraction(60, 100)),
    ("Substantial", Fraction(60, 100), Fraction(80, 100)),
    ("Almost perfect", Fraction(80, 100), None),
)
BAND_NAMES = tuple(name for name, _, _ in BANDS)

DEFAULT_SEED = 7
WRAPPERS = ("labels", "rows", "records", "data", "items", "judgements",
            "annotations")


class InputError(Exception):
    """Law L1/L2 violation: the payload cannot be scored. Exit 2."""


class EmptyData(Exception):
    """Nothing to agree about: no records, or no multi-rater item. Exit 3."""


# --------------------------------------------------------------------------
# parsing
# --------------------------------------------------------------------------

def _clean(value: Any, field: str, where: str) -> str:
    """Coerce one key to a trimmed non-empty string or raise (L1)."""
    if isinstance(value, bool) or value is None:
        raise InputError(f"{where}: {field} must be a string or number, "
                         f"got {type(value).__name__}")
    if isinstance(value, float) and not math.isfinite(value):
        raise InputError(f"{where}: {field} must be finite, got {value}")
    text = value if isinstance(value, str) else str(value)
    text = text.strip()
    if not text:
        raise InputError(f"{where}: {field} is empty")
    return text


def _pick(record: Dict[str, Any], wanted: Optional[str],
          aliases: Sequence[str], where: str, field: str) -> str:
    if wanted is not None:
        if wanted not in record:
            raise InputError(f"{where}: missing key {wanted!r} for {field}")
        return _clean(record[wanted], field, where)
    for alias in aliases:
        if alias in record:
            return _clean(record[alias], field, where)
    raise InputError(f"{where}: no {field} key (tried "
                     f"{', '.join(aliases)})")


def _looks_like_record(doc: Dict[str, Any]) -> bool:
    return (any(k in doc for k in ITEM_ALIASES)
            and any(k in doc for k in RATER_ALIASES)
            and any(k in doc for k in LABEL_ALIASES))


def _as_rows(raw: str) -> List[Dict[str, Any]]:
    """Accept JSONL, a JSON array, or a wrapper object (shape is told apart)."""
    text = raw.strip()
    if not text:
        raise EmptyData("no records: input is empty")
    try:
        doc = json.loads(text)
    except json.JSONDecodeError:
        doc = None
    if doc is None:
        rows: List[Dict[str, Any]] = []
        for lineno, line in enumerate(text.splitlines(), 1):
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise InputError(
                    f"line {lineno}: invalid json: {exc.msg}") from exc
    elif isinstance(doc, dict):
        found: Optional[List[Dict[str, Any]]] = None
        for key in WRAPPERS:
            if isinstance(doc.get(key), list):
                found = doc[key]
                break
        rows = found
        if rows is None:
            if _looks_like_record(doc):
                rows = [doc]
            else:
                raise InputError("json object has no list of records "
                                 "(expected labels/rows/records) and is "
                                 "not a single record")
    elif isinstance(doc, list):
        rows = doc
    else:
        raise InputError("json top level must be object or array, got "
                         f"{type(doc).__name__}")
    out: List[Dict[str, Any]] = []
    for i, row in enumerate(rows):
        if not isinstance(row, dict):
            raise InputError(f"record {i}: expected an object, got "
                             f"{type(row).__name__}")
        out.append(row)
    if not out:
        raise EmptyData("no records: input had no data rows")
    return out


def parse_records(raw: str, item_key: Optional[str] = None,
                  rater_key: Optional[str] = None,
                  label_key: Optional[str] = None
                  ) -> Dict[str, Dict[str, str]]:
    """Long-format records -> {item_id: {rater: label}} (L1, dupes rejected)."""
    items: Dict[str, Dict[str, str]] = {}
    for index, row in enumerate(_as_rows(raw)):
        where = f"record {index}"
        item = _pick(row, item_key, ITEM_ALIASES, where, "item")
        rater = _pick(row, rater_key, RATER_ALIASES, where, "rater")
        label = _pick(row, label_key, LABEL_ALIASES, where, "label")
        bucket = items.setdefault(item, {})
        if rater in bucket:
            if bucket[rater] == label:
                raise InputError(f"{where}: duplicate verdict for item "
                                 f"{item!r} / rater {rater!r} (same label); "
                                 f"collapse it in the source first")
            raise InputError(f"{where}: duplicate verdict for item "
                             f"{item!r} / rater {rater!r} "
                             f"({bucket[rater]!r} vs {label!r}); a judge may "
                             f"vote once per item")
        bucket[rater] = label
    return items


def restrict_categories(items: Dict[str, Dict[str, str]],
                        allowed: Optional[Sequence[str]]
                        ) -> Dict[str, Dict[str, str]]:
    """Validate labels against --categories; unknown labels are errors (L1)."""
    if not allowed:
        return items
    allow = set(allowed)
    for item in sorted(items):
        for rater in sorted(items[item]):
            label = items[item][rater]
            if label not in allow:
                raise InputError(f"item {item!r} rater {rater!r}: label "
                                 f"{label!r} is not in --categories "
                                 f"{sorted(allow)}")
    return items


def usable(items: Dict[str, Dict[str, str]], min_raters: int
           ) -> Tuple[Dict[str, Dict[str, str]], List[str]]:
    """Split into usable items and excluded thin ones (L2)."""
    keep = {k: v for k, v in items.items() if len(v) >= min_raters}
    dropped = sorted(k for k, v in items.items() if len(v) < min_raters)
    if not keep:
        best = max(len(v) for v in items.values()) if items else 0
        raise EmptyData(f"no item has {min_raters} raters (max is {best})")
    if len({r for b in keep.values() for r in b}) < 2:
        raise EmptyData("fewer than two distinct raters exist")
    return keep, dropped


def category_order(items: Dict[str, Dict[str, str]],
                   allowed: Optional[Sequence[str]] = None) -> List[str]:
    if allowed:
        return sorted(set(allowed))
    return sorted({bucket[r] for bucket in items.values() for r in bucket})


# --------------------------------------------------------------------------
# cores
# --------------------------------------------------------------------------

def interpret(kappa: Optional[Fraction]) -> str:
    """Landis-Koch band on a RAW kappa (L8)."""
    if kappa is None:
        return "Undefined"
    for name, low, high in BANDS:
        if low is None and kappa < high:
            return name
        if high is None:
            return name
        if low is not None and high is not None and low <= kappa <= high:
            return name
    return "Almost perfect"


def _pgroups(groups: Sequence[Sequence[int]], k: int
             ) -> Tuple[Fraction, List[Fraction]]:
    """Pbar and per-category p_j for groups of integer category ids (L3)."""
    total = 0
    pbar = Fraction(0)
    totals = [0] * k
    for group in groups:
        n_i = len(group)
        total += n_i
        counts = [0] * k
        for cat in group:
            counts[cat] += 1
        pbar += Fraction(sum(c * (c - 1) for c in counts), n_i * (n_i - 1))
        for j in range(k):
            totals[j] += counts[j]
    pbar /= len(groups)
    return pbar, [Fraction(t, total) for t in totals]


def fleiss_overall(groups: Sequence[Sequence[int]], k: int) -> Dict[str, Any]:
    """Fleiss kappa over groups of >=2 integer category ids (L3, L6)."""
    if not groups:
        raise EmptyData("no multi-rater items")
    pbar, p_j = _pgroups(groups, k)
    pe = sum((p * p for p in p_j), Fraction(0))
    if pe == 1:
        return {"pbar": pbar, "pe": pe, "kappa": None, "reason": "pe_eq_1",
                "n_items": len(groups)}
    return {"pbar": pbar, "pe": pe, "kappa": (pbar - pe) / (1 - pe),
            "reason": None, "n_items": len(groups)}


def fleiss_category(groups: Sequence[Sequence[int]], j: int) -> Dict[str, Any]:
    """One category against all others (L4)."""
    pbar = Fraction(0)
    hits = 0
    total = 0
    for group in groups:
        n_i = len(group)
        total += n_i
        in_j = sum(1 for c in group if c == j)
        out = n_i - in_j
        pbar += Fraction(in_j * (in_j - 1) + out * (out - 1),
                         n_i * (n_i - 1))
        hits += in_j
    pbar /= len(groups)
    p_j = Fraction(hits, total)
    rest = 1 - p_j
    pe = p_j * p_j + rest * rest
    base = {"label_index": j, "n_assigned": hits, "share": p_j,
            "pbar": pbar, "pe": pe}
    if pe == 1:
        base.update(kappa=None,
                    reason="unused_category" if p_j == 0 else "pe_eq_1")
        return base
    base.update(kappa=(pbar - pe) / (1 - pe), reason=None)
    return base


def cohen_pair(items: Dict[str, Dict[str, str]], a: str, b: str
               ) -> Dict[str, Any]:
    """Cohen kappa over commonly-rated items only (L5, L6)."""
    common = []
    for item in sorted(items):
        bucket = items[item]
        if a in bucket and b in bucket:
            common.append((bucket[a], bucket[b]))
    n = len(common)
    if n == 0:
        return {"a": a, "b": b, "n": 0, "po": None, "pe": None, "kappa": None,
                "reason": "no_common_items"}
    if n == 1:
        agree = common[0][0] == common[0][1]
        one = Fraction(1) if agree else Fraction(0)
        return {"a": a, "b": b, "n": 1, "po": one, "pe": None, "kappa": None,
                "reason": "single_common_item"}
    labels = sorted({x for x, _ in common} | {y for _, y in common})
    agree = sum(1 for x, y in common if x == y)
    po = Fraction(agree, n)
    marg_a = {lab: sum(1 for x, _ in common if x == lab) for lab in labels}
    marg_b = {lab: sum(1 for _, y in common if y == lab) for lab in labels}
    pe = sum((Fraction(marg_a[lab] * marg_b[lab], n * n) for lab in labels),
             Fraction(0))
    if pe == 1:
        return {"a": a, "b": b, "n": n, "po": po, "pe": pe, "kappa": None,
                "reason": "pe_eq_1"}
    return {"a": a, "b": b, "n": n, "po": po, "pe": pe,
            "kappa": (po - pe) / (1 - pe), "reason": None}


def pairwise(items: Dict[str, Dict[str, str]]) -> List[Dict[str, Any]]:
    """Every judge pair that shares >=1 item (L5); sorted deterministically."""
    raters = sorted({r for b in items.values() for r in b})
    rows = []
    for i, a in enumerate(raters):
        for b in raters[i + 1:]:
            rows.append(cohen_pair(items, a, b))
    return rows


# --------------------------------------------------------------------------
# bootstrap interval
# --------------------------------------------------------------------------

def bootstrap_interval(groups: List[List[int]], k: int, n_iter: int,
                       seed: int, alpha: Fraction
                       ) -> Optional[Dict[str, Any]]:
    """Item-resample (case) bootstrap interval for Fleiss-form kappa.

    ITEMS are resampled with replacement (L10): the agreement structure of
    each item is preserved, so the interval tracks sampling noise across
    items. Resampling LABELS instead would destroy the item signal — that is
    a null-distribution permutation test, not a confidence interval. For
    two-element groups the Fleiss form equals Cohen's kappa (L5 identity),
    so the same routine covers both. Degenerate resamples (Pe == 1) are
    dropped and counted; percentiles use the nearest-rank law of L9.
    """
    if n_iter <= 0 or len(groups) < 2:
        return None
    n = len(groups)
    values: List[Fraction] = []
    rng = random.Random(seed)  # L7: one derived stream; seed shifts it wholly
    for _step in range(n_iter):
        dealt = [groups[rng.randrange(n)] for _ in range(n)]
        pbar, p_j = _pgroups(dealt, k)
        pe = sum((p * p for p in p_j), Fraction(0))
        if pe == 1:
            continue
        values.append((pbar - pe) / (1 - pe))
    if len(values) < max(2, n_iter // 4):
        return None
    values.sort()
    b = len(values)
    half = float(alpha) / 2.0
    lo = values[max(0, math.ceil(half * b) - 1)]
    hi = values[min(b - 1, math.ceil((1.0 - half) * b) - 1)]
    return {"n_iterations": b, "ci_low": lo, "ci_high": hi,
            "method": "item_resample_bootstrap_nearest_rank"}


def _groups_for(items: Dict[str, Dict[str, str]], cats: Sequence[str],
                pair: Optional[Tuple[str, str]] = None) -> List[List[int]]:
    index = {lab: i for i, lab in enumerate(cats)}
    groups: List[List[int]] = []
    for item in sorted(items):
        bucket = items[item]
        if pair is None:
            if len(bucket) < 2:
                continue
            labels = [bucket[r] for r in sorted(bucket)]
        else:
            if pair[0] not in bucket or pair[1] not in bucket:
                continue
            labels = [bucket[pair[0]], bucket[pair[1]]]
        groups.append([index[lab] for lab in labels])
    return groups


def bootstrap_report(items: Dict[str, Dict[str, str]], cats: Sequence[str],
                     n_iter: int, seed: int, alpha: Fraction,
                     pair_rows: Sequence[Dict[str, Any]]
                     ) -> Dict[str, Any]:
    """Overall interval plus Bonferroni-corrected pairwise intervals (L9)."""
    out: Dict[str, Any] = {}
    groups = _groups_for(items, cats)
    if len(groups) >= 2 and len(cats) >= 2:
        out["fleiss"] = bootstrap_interval(groups, len(cats), n_iter, seed,
                                           alpha)
    m = sum(1 for p in pair_rows if p.get("kappa") is not None)
    pair_alpha = alpha / m if m > 1 else alpha
    per_pair: Dict[str, Any] = {}
    for idx, row in enumerate(pair_rows):
        if row.get("kappa") is None:
            continue
        key = f"{row['a']}|{row['b']}"
        per_pair[key] = bootstrap_interval(
            _groups_for(items, cats, (row["a"], row["b"])), len(cats),
            n_iter, seed + 1000 + 7 * idx, pair_alpha)
    if per_pair:
        out["pairs"] = per_pair
        out["pair_alpha"] = pair_alpha
    return out


# --------------------------------------------------------------------------
# model
# --------------------------------------------------------------------------

def _f(value: Optional[Fraction], places: int = 4) -> Optional[float]:
    return None if value is None else round(float(value), places)


def _entry(row: Dict[str, Any],
           boot: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    kappa = row.get("kappa")
    entry = {"a": row["a"], "b": row["b"], "n": row["n"],
             "po": _f(row.get("po")), "pe": _f(row.get("pe")),
             "kappa": _f(kappa), "band": interpret(kappa),
             "reason": row.get("reason")}
    if boot is not None:
        entry["ci"] = boot
    return entry


def build_model(items: Dict[str, Dict[str, str]], excluded: Sequence[str],
                cats: Sequence[str], n_iter: int = 0, seed: int = DEFAULT_SEED,
                alpha: Fraction = Fraction(5, 100), want_pairs: bool = True,
                want_fleiss: bool = True) -> Dict[str, Any]:
    raters = sorted({r for b in items.values() for r in b})
    model: Dict[str, Any] = {
        "schema": SCHEMA, "version": VERSION,
        "n_items": sum(1 for b in items.values() if len(b) >= 2),
        "n_excluded_items": len(excluded),
        "excluded_items": list(excluded),
        "raters": raters,
        "categories": list(cats),
        "n_assignments": sum(len(b) for b in items.values()),
        "per_rater": {r: sum(1 for b in items.values() if r in b)
                      for r in raters},
    }
    groups = _groups_for(items, cats)
    if want_fleiss:
        overall = fleiss_overall(groups, len(cats))
        model["fleiss_raw"] = overall
        model["fleiss"] = {
            "n_items": overall["n_items"], "pbar": _f(overall["pbar"]),
            "pe": _f(overall["pe"]), "kappa": _f(overall["kappa"]),
            "reason": overall["reason"], "band": interpret(overall["kappa"]),
        }
        details = []
        for j, lab in enumerate(cats):
            row = fleiss_category(groups, j)
            details.append({"label": lab, "n_assigned": row["n_assigned"],
                            "share": _f(row["share"]),
                            "pbar": _f(row["pbar"]), "pe": _f(row["pe"]),
                            "kappa": _f(row["kappa"]),
                            "band": interpret(row["kappa"]),
                            "reason": row["reason"]})
        model["categories_detail"] = details
    model["pairs"] = []
    if want_pairs:
        raw_pairs = pairwise(items)
        model["pairs_raw"] = raw_pairs
        model["pairs"] = [_entry(p) for p in raw_pairs if p["n"] > 0]
    if n_iter > 0 and len(cats) >= 2:
        boot = bootstrap_report(items, cats, n_iter, seed, alpha,
                                model.get("pairs", []))
        def _ci(v: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
            if not v:
                return None
            return {"n_iterations": v["n_iterations"],
                    "ci_low": _f(v["ci_low"]), "ci_high": _f(v["ci_high"]),
                    "method": v["method"]}
        model["bootstrap"] = {
            "requested": n_iter, "seed": seed, "alpha": _f(alpha),
            "fleiss": _ci(boot.get("fleiss")),
            "pairs": {key: _ci(v)
                      for key, v in (boot.get("pairs") or {}).items()},
            "pair_alpha": _f(boot.get("pair_alpha", alpha)),
        }
    return model


# --------------------------------------------------------------------------
# self-audit (L re-derivation)
# --------------------------------------------------------------------------

def audit_model(model: Dict[str, Any], items: Dict[str, Dict[str, str]],
                cats: Sequence[str],
                pair_items: Optional[Dict[str, Dict[str, str]]] = None
                ) -> List[str]:
    """Re-derive every reported number from raw items and demand agreement."""
    issues: List[str] = []
    if model["schema"] != SCHEMA:
        issues.append("schema stamp drifted")
    if model["categories"] != list(cats):
        issues.append("category list drifted from the label set")
    if model["n_assignments"] != sum(len(b) for b in items.values()):
        issues.append("assignment count drifted")
    used = sum(1 for b in items.values() if len(b) >= 2)
    if model["n_items"] != used:
        issues.append(f"n_items {model['n_items']} != restated {used}")
    groups = _groups_for(items, cats)
    fleiss = model.get("fleiss")
    if groups and fleiss:
        overall = fleiss_overall(groups, len(cats))
        for key in ("pbar", "pe", "kappa"):
            if fleiss[key] != _f(overall[key]):
                issues.append(f"fleiss.{key} {fleiss[key]} != restated "
                              f"{_f(overall[key])}")
        if fleiss["band"] != interpret(overall["kappa"]):
            issues.append("fleiss band does not match its kappa")
        for detail in model.get("categories_detail", []):
            j = cats.index(detail["label"])
            row = fleiss_category(groups, j)
            if detail["kappa"] != _f(row["kappa"]):
                issues.append(f"per-category kappa drift for {detail['label']}")
            if detail["n_assigned"] != row["n_assigned"]:
                issues.append(f"per-category count drift for "
                              f"{detail['label']}")
    for entry in model.get("pairs", []):
        row = cohen_pair(pair_items or items, entry["a"], entry["b"])
        for field in ("n", "po", "pe", "kappa"):
            want = row[field] if field == "n" else _f(row[field])
            if entry[field] != want:
                issues.append(f"pair {entry['a']}|{entry['b']} {field} "
                              f"does not match restatement")
        if entry["band"] != interpret(row["kappa"]):
            issues.append(f"pair {entry['a']}|{entry['b']} band mismatch")
    boot = model.get("bootstrap") or {}
    ci = boot.get("fleiss")
    if ci and fleiss and fleiss["kappa"] is not None:
        if not (ci["ci_low"] - 1e-9 <= fleiss["kappa"]
                <= ci["ci_high"] + 1e-9):
            issues.append("point kappa sits outside its bootstrap interval")
    seen = set()
    for entry in model.get("pairs", []):
        key = (entry["a"], entry["b"])
        if key in seen:
            issues.append(f"pair {key} reported twice")
        seen.add(key)
    return issues


# --------------------------------------------------------------------------
# gates
# --------------------------------------------------------------------------

def _gate_one(name: str, kappa: Optional[float], band: str,
              args: argparse.Namespace) -> List[str]:
    out = []
    if args.min_kappa is not None:
        if kappa is None:
            out.append(f"gate:kappa_undefined {name} is undefined, cannot "
                       f"clear --min-kappa {args.min_kappa}")
        elif kappa < args.min_kappa:
            out.append(f"gate:min_kappa {name} kappa {kappa} < "
                       f"{args.min_kappa} (band {band})")
    if args.require_band and band != args.require_band:
        out.append(f"gate:band {name} is {band}, required {args.require_band}")
    return out


def run_gates(model: Dict[str, Any], args: argparse.Namespace) -> List[str]:
    """Machine gates; every failure is a named greppable string."""
    fails: List[str] = []
    target = args.gate_target
    if target in ("overall", "both"):
        fleiss = model.get("fleiss") or {}
        fails += _gate_one("fleiss_overall", fleiss.get("kappa"),
                           fleiss.get("band", "Undefined"), args)
    if target in ("pairs", "both", "worst"):
        rows = [p for p in model.get("pairs", []) if p["n"] >= 2]
        if target == "worst":
            scored = [p for p in rows if p["kappa"] is not None]
            rows = [min(scored, key=lambda p: (p["kappa"], p["a"], p["b"]))] \
                if scored else []
        for row in rows:
            fails += _gate_one(f"pair {row['a']}|{row['b']}", row["kappa"],
                               row["band"], args)
    if args.require_complete and model["n_excluded_items"]:
        fails.append(f"gate:incomplete {model['n_excluded_items']} item(s) "
                     f"below --min-raters (e.g. "
                     f"{model['excluded_items'][:3]})")
    return fails


# --------------------------------------------------------------------------
# renderers
# --------------------------------------------------------------------------

def _fmt_k(value: Optional[float]) -> str:
    return "n/a" if value is None else f"{value:.3f}"


def _pctf(value: Optional[float]) -> str:
    return "-" if value is None else f"{value * 100:.1f}%"


def render_text(model: Dict[str, Any], fails: Sequence[str],
                issues: Sequence[str], title: Optional[str] = None) -> str:
    lines: List[str] = []
    head = title or "Inter-rater agreement (Cohen + Fleiss)"
    lines.append(head)
    lines.append("=" * max(len(head), 24))
    lines.append(f"items scored          : {model['n_items']}"
                 f"   excluded (<min-raters): {model['n_excluded_items']}")
    lines.append(f"raters                : "
                 f"{', '.join(model['raters']) or '-'}")
    lines.append(f"categories ({len(model['categories'])}): "
                 f"{', '.join(model['categories']) or '-'}")
    lines.append(f"verdicts              : {model['n_assignments']}")
    fleiss = model.get("fleiss")
    if fleiss:
        lines.append("")
        suffix = f"  reason={fleiss['reason']}" if fleiss.get("reason") else ""
        lines.append(f"FLEISS kappa        : {_fmt_k(fleiss['kappa'])}  "
                     f"[{fleiss['band']}]  (Pbar {_fmt_k(fleiss['pbar'])}, "
                     f"Pe {_fmt_k(fleiss['pe'])}, N {fleiss['n_items']})"
                     + suffix)
        boot = model.get("bootstrap") or {}
        ci = boot.get("fleiss")
        if ci:
            lvl = f"{(1 - (boot.get('alpha') or 0.05)) * 100:.0f}%"
            lines.append(f"  boot {lvl} CI     : [{_fmt_k(ci['ci_low'])}, "
                         f"{_fmt_k(ci['ci_high'])}] "
                         f"({ci['n_iterations']} item resamples)")
        lines.append("  per category      :")
        for row in model.get("categories_detail", []):
            lines.append(f"    {row['label']:<24} kappa "
                         f"{_fmt_k(row['kappa']):>7} [{row['band']}]  "
                         f"n={row['n_assigned']:>5}  share "
                         f"{_pctf(row['share'])}")
    pairs = model.get("pairs")
    if pairs:
        lines.append("")
        lines.append("COHEN pairwise (common items only)")
        lines.append("  rater a                rater b                  "
                     "  n   agree      pe   kappa  band")
        for row in pairs:
            ci = row.get("ci")
            tail = (f"  CI[{_fmt_k(ci['ci_low'])},{_fmt_k(ci['ci_high'])}]"
                    if ci else "")
            lines.append(f"  {row['a']:<24} {row['b']:<24} {row['n']:>4} "
                         f"{_pctf(row['po']):>7} {_fmt_k(row['pe']):>7} "
                         f"{_fmt_k(row['kappa']):>7}  {row['band']}{tail}")
    if model["excluded_items"]:
        shown = ", ".join(model["excluded_items"][:12])
        more = " ..." if len(model["excluded_items"]) > 12 else ""
        lines.append("")
        lines.append(f"excluded items: {shown}{more}")
    if issues:
        lines.append("")
        lines.append("AUDIT FINDINGS")
        lines += [f"  - {x}" for x in issues]
    if fails:
        lines.append("")
        lines.append("GATE FAILURES")
        lines += [f"  - {x}" for x in fails]
    lines.append("")
    lines.append("rc 0 clean, 1 gate/audit, 2 input, 3 no data")
    return "\n".join(lines)


def render_markdown(model: Dict[str, Any], fails: Sequence[str],
                    issues: Sequence[str], title: Optional[str] = None) -> str:
    lines: List[str] = []
    head = title or "Inter-rater agreement (Cohen + Fleiss)"
    lines.append(f"# {head}")
    lines.append("")
    lines.append(f"Schema `{model['schema']}` v{model['version']} — "
                 f"{model['n_items']} items scored, "
                 f"{len(model['raters'])} raters, "
                 f"{len(model['categories'])} categories, "
                 f"{model['n_assignments']} verdicts, "
                 f"{model['n_excluded_items']} item(s) excluded for fewer "
                 f"than the required raters.")
    fleiss = model.get("fleiss")
    if fleiss:
        k = "undefined" if fleiss["kappa"] is None else fleiss["kappa"]
        lines.append("")
        reason = (f", reason `{fleiss['reason']}`"
                  if fleiss.get("reason") else "")
        lines.append(f"**Fleiss' kappa {k}** ({fleiss['band']}); "
                     f"Pbar {fleiss['pbar']}, Pe {fleiss['pe']}{reason}.")
        lines.append("")
        lines.append("| category | verdicts | share | kappa | band |")
        lines.append("| --- | ---: | ---: | ---: | --- |")
        for row in model.get("categories_detail", []):
            kv = "-" if row["kappa"] is None else row["kappa"]
            lines.append(f"| {row['label']} | {row['n_assigned']} | "
                         f"{_pctf(row['share'])} | {kv} | {row['band']} |")
    pairs = model.get("pairs")
    if pairs:
        lines.append("")
        lines.append("## Pairwise Cohen's kappa")
        lines.append("")
        lines.append("| rater A | rater B | n | % agree | Pe | kappa | band |")
        lines.append("| --- | --- | ---: | ---: | ---: | ---: | --- |")
        for row in pairs:
            kv = "-" if row["kappa"] is None else row["kappa"]
            pv = "-" if row["pe"] is None else row["pe"]
            lines.append(f"| {row['a']} | {row['b']} | {row['n']} | "
                         f"{_pctf(row['po'])} | {pv} | {kv} | {row['band']} |")
    if fails:
        lines.append("")
        lines.append("## Gate failures")
        lines += [f"- `{x}`" for x in fails]
    if issues:
        lines.append("")
        lines.append("## Audit findings")
        lines += [f"- {x}" for x in issues]
    return "\n".join(lines)


def to_jsonable(model: Dict[str, Any]) -> Dict[str, Any]:
    return {k: v for k, v in model.items() if not k.endswith("_raw")}


# --------------------------------------------------------------------------
# fixture generator
# --------------------------------------------------------------------------

def generate_fixture(n_items: int, n_raters: int = 3,
                     cats: Sequence[str] = ("pass", "partial", "fail",
                                            "refusal"),
                     disagree_rate: float = 0.18,
                     seed: int = 11) -> str:
    """Deterministic multi-judge fixture (L7)."""
    if n_items < 1 or n_raters < 2:
        raise InputError("fixture needs n_items >= 1 and n_raters >= 2")
    if not 0.0 <= disagree_rate <= 1.0:
        raise InputError("--disagree-rate must be within 0..1")
    rng = random.Random(seed)
    cat_list = list(cats)
    raters = [f"judge_{chr(97 + i)}" if i < 26 else f"judge_{i}"
              for i in range(n_raters)]
    rows: List[str] = []
    for item in range(n_items):
        truth = rng.randrange(len(cat_list))
        for rater in raters:
            pick = truth if rng.random() >= disagree_rate \
                else rng.randrange(len(cat_list))
            rows.append(json.dumps({"item_id": f"q{item + 1:03d}",
                                    "rater": rater,
                                    "label": cat_list[pick]},
                                   sort_keys=True))
    return "\n".join(rows) + "\n"


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="inter_rater_kappa.py",
        description="Cohen + Fleiss agreement over multi-judge label records.")
    ap.add_argument("input", nargs="?", default="-",
                    help="JSONL/JSON(.gz) file, or - for stdin")
    ap.add_argument("--item-key")
    ap.add_argument("--rater-key")
    ap.add_argument("--label-key")
    ap.add_argument("--categories",
                    help="comma-separated fixed label set (validates input)")
    ap.add_argument("--min-raters", type=int, default=2,
                    help="verdicts an item needs to count (default 2)")
    ap.add_argument("--pairs-only",
                    help="comma-separated rater names to restrict pairs to")
    ap.add_argument("--no-pairs", action="store_true")
    ap.add_argument("--no-fleiss", action="store_true")
    ap.add_argument("--bootstrap", type=int, default=0,
                    help="bootstrap resamples for CIs (0 = off)")
    ap.add_argument("--seed", type=int, default=DEFAULT_SEED)
    ap.add_argument("--alpha", default="0.05")
    ap.add_argument("--gate-target", choices=("overall", "pairs", "worst",
                                              "both"), default="overall")
    ap.add_argument("--min-kappa", type=float)
    ap.add_argument("--require-band", choices=BAND_NAMES)
    ap.add_argument("--require-complete", action="store_true",
                    help="fail if any item is below --min-raters")
    ap.add_argument("--check", action="store_true",
                    help="self-audit; exit 1 on any finding")
    ap.add_argument("--markdown", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--generate", type=int, metavar="N",
                    help="emit a deterministic N-item fixture instead of "
                         "reading input")
    ap.add_argument("--raters", type=int, default=3,
                    help="raters per item for --generate (default 3)")
    ap.add_argument("--disagree-rate", type=float, default=0.18)
    ap.add_argument("--title")
    return ap


def _read_input(path: str) -> str:
    try:
        if path == "-":
            return sys.stdin.read()
        if path.endswith(".gz"):
            with gzip.open(path, "rt", encoding="utf-8") as fh:
                return fh.read()
        with open(path, "r", encoding="utf-8") as fh:
            return fh.read()
    except FileNotFoundError:
        raise InputError(f"no such file: {path}")
    except OSError as exc:
        raise InputError(f"cannot read {path}: {exc}")
    except UnicodeDecodeError:
        raise InputError(f"{path} is not utf-8 text")


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        try:
            alpha = Fraction(str(args.alpha))
        except (ValueError, ZeroDivisionError):
            raise InputError(f"--alpha must be a number, got {args.alpha!r}")
        if not 0 < alpha < 1:
            raise InputError("--alpha must be strictly inside (0, 1)")
        if args.bootstrap < 0:
            raise InputError("--bootstrap must be >= 0")
        if args.min_raters < 2:
            raise InputError("--min-raters must be >= 2")
        cats_arg = ([c.strip() for c in args.categories.split(",")]
                    if args.categories else None)
        if cats_arg:
            if any(not c for c in cats_arg):
                raise InputError("--categories contains an empty name")
            if len(set(cats_arg)) != len(cats_arg):
                raise InputError("--categories has duplicates")
        if args.generate:
            # Emit mode: print the deterministic fixture and stop, so it
            # chains into a scoring run (same contract as svg_pareto_plot).
            sys.stdout.write(generate_fixture(
                args.generate, args.raters,
                cats_arg or ("pass", "partial", "fail", "refusal"),
                args.disagree_rate, args.seed))
            return RC_OK
        raw = _read_input(args.input)
        items = parse_records(raw, args.item_key, args.rater_key,
                              args.label_key)
        items = restrict_categories(items, cats_arg)
        keep, excluded = usable(items, args.min_raters)
        cats = category_order(keep, cats_arg)
        pair_items = keep
        if args.pairs_only:
            wanted = [p.strip() for p in args.pairs_only.split(",") if
                      p.strip()]
            known = {r for b in keep.values() for r in b}
            missing = [p for p in wanted if p not in known]
            if missing:
                raise InputError(f"--pairs-only names absent raters: "
                                 f"{missing}")
            pair_items = {}
            for item, bucket in keep.items():
                thin = {r: lab for r, lab in bucket.items() if r in wanted}
                if len(thin) >= 2:
                    pair_items[item] = thin
            if not pair_items:
                raise EmptyData("--pairs-only left no commonly-rated item")
        model = build_model(keep, excluded, cats, n_iter=args.bootstrap,
                            seed=args.seed, alpha=alpha,
                            want_pairs=not args.no_pairs,
                            want_fleiss=not args.no_fleiss)
        boot_pairs = ((model.get("bootstrap") or {}).get("pairs")
                      or {})
        if args.pairs_only:
            raw_rows = pairwise(pair_items)
            model["pairs_raw"] = raw_rows
            model["pairs"] = [
                _entry(r, boot_pairs.get(f"{r['a']}|{r['b']}"))
                for r in raw_rows if r["n"] > 0]
        elif boot_pairs:
            model["pairs"] = [
                _entry(r, boot_pairs.get(f"{r['a']}|{r['b']}"))
                for r in model.get("pairs_raw", []) if r["n"] > 0]
        audit_items = pair_items if args.pairs_only else keep
        issues = audit_model(model, keep, cats, audit_items)
        fails = run_gates(model, args)
        if args.check and issues:
            fails = fails + [f"gate:audit {x}" for x in issues]
    except InputError as exc:
        print(f"INPUT ERROR: {exc}", file=sys.stderr)
        return RC_INPUT
    except EmptyData as exc:
        print(f"NO DATA: {exc}", file=sys.stderr)
        return RC_EMPTY
    rc = RC_GATE if (fails or issues) else RC_OK
    if args.json:
        payload = {"schema": SCHEMA, "version": VERSION, "rc": rc,
                   "report": to_jsonable(model),
                   "gates": {"passed": not fails, "failures": fails},
                   "audit": {"issues": issues}}
        print(json.dumps(payload, sort_keys=True, indent=2))
    elif args.markdown:
        print(render_markdown(model, fails, issues, args.title))
    elif args.quiet:
        fleiss = model.get("fleiss") or {}
        summary = f"fleiss={_fmt_k(fleiss.get('kappa'))}" \
            f"[{fleiss.get('band', 'Undefined')}]"
        scored = [p for p in model.get("pairs", []) if p["kappa"] is not None]
        if scored:
            worst = min(scored, key=lambda p: (p["kappa"], p["a"], p["b"]))
            summary += (f" worst={worst['a']}|{worst['b']}"
                        f"={_fmt_k(worst['kappa'])}")
        print(summary)
    else:
        print(render_text(model, fails, issues, args.title))
    for line in fails:
        print(line, file=sys.stderr)
    for line in issues:
        print(f"AUDIT {line}", file=sys.stderr)
    return rc


if __name__ == "__main__":
    sys.exit(main())
