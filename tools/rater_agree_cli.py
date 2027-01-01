#!/usr/bin/env python3
"""rater_agree_cli.py — pairwise percent-agreement + weighted-kappa MATRIX from CSV.

The sibling ``inter_rater_kappa.py`` answers "do the judges agree?" with
UNWEIGHTED Cohen/Fleiss over JSONL. On an ordinal rating scale that is the
wrong statistic: two raters who disagree by one point ("3" vs "4") are not as
far apart as "1" vs "5", and unweighted kappa says they are. This tool emits
the matrix people actually put in a methods section:

* **percent agreement** per judge pair, and
* **weighted Cohen's kappa** per judge pair, with ``none`` / ``linear`` /
  ``quadratic`` / ``fractional:P`` weights,

for every pair of raters, as an aligned text matrix, a Markdown matrix (paste
into a report or README), or strict JSON.

Input contract — CSV on a path or ``-`` for stdin, in either of two shapes
(told apart from the header, never guessed):

LONG (one verdict per row)::

    item,rater,label
    q1,ana,5
    q1,bruno,4
    q2,ana,3

WIDE (one row per item, one column per rater; empty cell = no verdict)::

    item,ana,bruno,cira
    q1,5,4,5
    q2,3,,4

The wide shape is what annotation exports look like, so it is first-class:
``tools/rater_agree_cli_example.csv`` ships as a wide fixture and every other
tool in this directory has its ``*_example.*`` next to it.

Statistical laws, each pinned by ``tools/test_rater_agree_cli.py``
(prefix ``L``):

L1  SHAPE. Header detection is exact: a rater column name (``rater``/
    ``judge``/``annotator``/``evaluator``/``rater_name``/``marker``/``scorer``)
    plus a verdict column name (``label``/``score``/``rating``/``grade``/
    ``verdict``/``category``/``class``/``bucket``) means LONG; otherwise the
    file is WIDE and every column after the key column is a rater. Repeated
    column names, a missing key column or a row wider than the header are hard
    errors (exit 2), never silent truncation.
L2  ONE VERDICT. Two different verdicts for the same (item, rater) is a hard
    input error. An identical repeat is a benign duplicate row and is counted
    once. In WIDE, an empty cell means "this rater never saw this item"; it is
    never coerced to a category.
L3  PAIRWISE UNIVERSE. A pair is scored over the items BOTH raters judged -
    the intersection, never a union padded with ghosts. ``shared`` and
    ``agree`` are printed so a 0.95 built on two items is visible.
L4  WEIGHTS. With categories ordered ``0..K-1`` (``--categories`` or the
    detected scale order)::

        none:       w_ij = 1 if i == j else 0
        linear:     w_ij = 1 - |i - j| / (K - 1)
        quadratic:  w_ij = 1 - (|i - j| / (K - 1)) ** 2
        fractional: w_ij = 1 - (|i - j| / (K - 1)) ** P    (P a positive int)

    ``po = sum_ij w_ij f_ij``, ``pe = sum_ij w_ij r_i c_j / n^2``,
    ``kappa = (po - pe) / (1 - pe)``. ``none`` is Cohen's plain kappa, and the
    diagonal agreement of ``none`` is exactly ``percent_agreement``.
    ``fractional:1`` == ``linear`` and ``fractional:2`` == ``quadratic``; a
    non-integer P is refused (L7).
L5  MATRIX ORDER. The weight matrix follows the CATEGORY order, never the
    numeric value: ``--categories low,mid,high`` and numeric labels both work.
    With ``--category-scope dataset`` (default) every pair is scored against
    the same category set, so cells in one matrix are comparable; with
    ``pair`` the set is the union the two raters actually used, which is the
    convention ``sklearn.metrics.cohen_kappa_score`` uses and is what
    ``--category-scope pair`` exists to reproduce.
L6  DEGENERACY. ``pe == 1`` (one category ever chosen, or a scale of width 1)
    yields ``kappa = None`` plus a reason. This tool NEVER prints a fake 0 or 1
    for an undefined statistic; the matrix shows ``n/a``.
L7  EXACTNESS. Counts, weights, po, pe and kappa are ``fractions.Fraction``;
    floats appear only at render time. Fractional powers use integer
    exponents so nothing is rounded before the division. Repeated runs are
    byte-identical: sorted iteration, no clock, no network.
L8  BANDS. Landis & Koch (1977) on the RAW kappa, inclusive upper bounds:
    < 0 Poor | <= 0.20 Slight | <= 0.40 Fair | <= 0.60 Moderate |
    <= 0.80 Substantial | else Almost perfect. Undefined -> "Undefined".
L9  AUDIT. Every pair is computed twice - once through the confusion matrix,
    once directly item-by-item from the verdicts - and the two ``po``/``pe``
    values must be equal, and pair(a,b) must equal pair(b,a) recomputed with
    the raters swapped. Any mismatch is an audit failure (exit 1), not a
    warning.
L10 FLOORS. Items with fewer than ``--min-raters`` verdicts are excluded and
    counted in ``excluded_items``; pairs sharing fewer than ``--min-shared``
    items are excluded and counted in ``excluded_pairs``. Exclusions are
    reported, never hidden inside a mean.

Exit codes: 0 clean | 1 gate or audit failure | 2 bad input/usage |
3 no computable agreement.

Refs: Cohen 1960, 1968 (Educ Psych Measurement 20:37-46; 28:113-124, weighted
kappa); Fleiss, Cohen & Everitt 1969 (J Special Educ 4:251-260, linear and
quadratic weights); Landis & Koch 1977 (Biometrics 33:159-174);
https://en.wikipedia.org/wiki/Cohen%27s_kappa (weighted kappa section);
sklearn.metrics.cohen_kappa_score(weights="linear"|"quadratic") used as the
numerical cross-check in the tests.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import io
import json
import sys
from fractions import Fraction
from typing import Any, Dict, List, Optional, Sequence, Tuple

SCHEMA = "l3-portfolio/rater-agree/v1"
VERSION = "1.0.0"

RC_OK = 0
RC_GATE = 1
RC_INPUT = 2
RC_EMPTY = 3

ITEM_ALIASES = ("item", "item_id", "task", "task_id", "question",
                "question_id", "case", "case_id", "prompt", "prompt_id",
                "id", "subject")
RATER_ALIASES = ("rater", "judge", "annotator", "evaluator", "rater_name",
                 "marker", "scorer")
LABEL_ALIASES = ("label", "score", "rating", "grade", "verdict", "category",
                 "class", "bucket")

WEIGHTS = ("none", "linear", "quadratic", "fractional")

# (name, lower, upper) on the raw kappa, inclusive upper bound (L8).
BANDS: Tuple[Tuple[str, Any, Any], ...] = (
    ("Poor", None, Fraction(0)),
    ("Slight", Fraction(0), Fraction(1, 5)),
    ("Fair", Fraction(1, 5), Fraction(2, 5)),
    ("Moderate", Fraction(2, 5), Fraction(3, 5)),
    ("Substantial", Fraction(3, 5), Fraction(4, 5)),
    ("Almost perfect", Fraction(4, 5), None),
)


class InputError(Exception):
    """Law L1/L2/L4 violation: the payload cannot be scored. Exit 2."""


class EmptyData(Exception):
    """Nothing to agree about. Exit 3."""


# --------------------------------------------------------------------------
# weights and ordering
# --------------------------------------------------------------------------

def parse_weight(spec: str) -> Tuple[str, Optional[int]]:
    """``quadratic`` or ``fractional:3`` -> (name, power). Raises on junk (L4)."""
    name, _, extra = spec.strip().lower().partition(":")
    if name not in WEIGHTS:
        raise InputError(f"unknown --weight {spec!r} "
                         f"(choose {', '.join(WEIGHTS)})")
    if name == "fractional":
        if not extra:
            raise InputError("fractional needs a power: --weight fractional:3")
        try:
            power = int(extra)
        except ValueError:
            raise InputError(
                f"--weight fractional:{extra} is not an integer power; exact "
                "arithmetic (L7) refuses non-integer exponents") from None
        if power < 1:
            raise InputError("--weight fractional power must be >= 1")
        return name, power
    if extra:
        raise InputError(f"--weight {name} takes no power")
    if name == "linear":
        return name, 1
    if name == "quadratic":
        return name, 2
    return name, None


def weight_matrix(order: Sequence[str], name: str,
                  power: Optional[int]) -> List[List[Fraction]]:
    """w_ij in [0, 1] over the ordered scale (L4)."""
    k = len(order)
    if name == "none":
        return [[Fraction(1 if i == j else 0) for j in range(k)]
                for i in range(k)]
    if k < 2:                                   # degenerate scale (L6)
        return [[Fraction(1)]]
    span = Fraction(k - 1)
    rows: List[List[Fraction]] = []
    for i in range(k):
        row: List[Fraction] = []
        for j in range(k):
            d = Fraction(abs(i - j)) / span
            row.append(Fraction(1) - d ** power)
        rows.append(row)
    return rows


def _num(value: str) -> Optional[float]:
    try:
        return float(value)
    except ValueError:
        return None


def natural_order(labels: Sequence[str]) -> List[str]:
    """Scale order for weighting: numeric when every label is numeric (L5)."""
    uniq = sorted(set(labels))
    if uniq and all(_num(v) is not None for v in uniq):
        return sorted(uniq, key=lambda v: (_num(v), v))
    return uniq


# --------------------------------------------------------------------------
# parsing
# --------------------------------------------------------------------------

def sniff_dialect(text: str, delimiter: Optional[str]) -> str:
    if delimiter:
        return delimiter
    sample = text[:4096]
    try:
        return csv.Sniffer().sniff(sample, delimiters=",;\t|").delimiter
    except csv.Error:
        return ","


def read_rows(text: str, delimiter: Optional[str],
              has_header: bool) -> Tuple[List[str], List[List[str]]]:
    """CSV text -> (header, data rows); ragged rows are errors (L1)."""
    if not text.strip():
        raise EmptyData("input is empty")
    reader = csv.reader(io.StringIO(text, newline=""),
                        delimiter=sniff_dialect(text, delimiter))
    raw = [row for row in reader if any(cell.strip() for cell in row)]
    if not raw:
        raise EmptyData("input has no data rows")
    if has_header:
        header = [cell.strip() for cell in raw[0]]
        body = raw[1:]
    else:
        header = [f"col{i + 1}" for i in range(len(raw[0]))]
        body = raw
    if len(header) < 2:
        raise InputError("need at least 2 columns (an item key plus ratings)")
    for n, row in enumerate(body, 1 + (1 if has_header else 0)):
        if len(row) > len(header):
            raise InputError(f"row {n}: {len(row)} cells for "
                             f"{len(header)} header columns")
    return header, body


def _find(header: Sequence[str], wanted: Optional[str],
          aliases: Sequence[str], what: str) -> Optional[int]:
    if wanted is not None:
        if wanted in header:
            return header.index(wanted)
        raise InputError(f"--{what}-key {wanted!r} is not a column "
                         f"({', '.join(header)})")
    for alias in aliases:
        if alias in header:
            return header.index(alias)
    return None


def parse_long(header: Sequence[str], body: Sequence[Sequence[str]],
               item_key: Optional[str], rater_key: Optional[str],
               label_key: Optional[str]
               ) -> Dict[str, Dict[str, str]]:
    """LONG CSV -> {item: {rater: label}} (L1, L2)."""
    ic = _find(header, item_key, ITEM_ALIASES, "item")
    rc = _find(header, rater_key, RATER_ALIASES, "rater")
    lc = _find(header, label_key, LABEL_ALIASES, "label")
    if rc is None or lc is None:
        raise InputError(
            "long format needs a rater column (one of "
            f"{', '.join(RATER_ALIASES)}) and a verdict column (one of "
            f"{', '.join(LABEL_ALIASES)}); found {', '.join(header)}")
    if ic is None:
        ic = 0 if header[0] not in (header[rc], header[lc]) else None
    if ic is None:
        raise InputError("no item column: pass --item-key")
    items: Dict[str, Dict[str, str]] = {}
    for n, row in enumerate(body, 2):
        item = row[ic].strip() if ic < len(row) else ""
        rater = row[rc].strip() if rc < len(row) else ""
        label = row[lc].strip() if lc < len(row) else ""
        if not item or not rater:
            raise InputError(f"row {n}: empty item or rater")
        bucket = items.setdefault(item, {})
        if not label:                      # unrated cell (L2)
            continue
        prev = bucket.get(rater)
        if prev is not None and prev != label:
            raise InputError(f"row {n}: {rater} already rated {item} as "
                             f"{prev!r}, now {label!r}")
        bucket[rater] = label
    return items


def parse_wide(header: Sequence[str], body: Sequence[Sequence[str]],
               key: Optional[str]) -> Dict[str, Dict[str, str]]:
    """WIDE CSV -> {item: {rater: label}}; blank cells are no verdict (L2)."""
    kc = 0 if key is None else header.index(key) if key in header else None
    if kc is None:
        raise InputError(f"--item-key {key!r} is not a column")
    raters = [name for n, name in enumerate(header)
              if n != kc and name]
    if len(raters) < 2:
        raise InputError("wide format needs 2+ rater columns after the key")
    seen: set = set()
    idx = [n for n in range(len(header)) if n != kc and header[n]]
    items: Dict[str, Dict[str, str]] = {}
    for n, row in enumerate(body, 2):
        item = row[kc].strip() if kc < len(row) else ""
        if not item:
            raise InputError(f"row {n}: empty item key")
        if item in seen:
            raise InputError(f"row {n}: duplicate item {item!r} in wide input")
        seen.add(item)
        bucket: Dict[str, str] = {}
        for col in idx:
            if col < len(row):
                value = row[col].strip()
                if value:
                    bucket[header[col]] = value
        items[item] = bucket
    return items


def load_items(text: str, *, delimiter: Optional[str], has_header: bool,
               item_key: Optional[str], rater_key: Optional[str],
               label_key: Optional[str]) -> Tuple[Dict[str, Dict[str, str]],
                                                  str, List[str]]:
    """Detect the shape (L1) and return (items, shape, rater_names)."""
    header, body = read_rows(text, delimiter, has_header)
    dupes = sorted({h for h in header if h and header.count(h) > 1})
    if dupes:
        raise InputError(f"duplicate column names: {', '.join(dupes)}")
    longish = (rater_key is not None or label_key is not None
               or any(h in RATER_ALIASES for h in header))
    if longish:
        items = parse_long(header, body, item_key, rater_key, label_key)
        shape = "long"
    else:
        items = parse_wide(header, body, item_key)
        shape = "wide"
    raters = sorted({r for bucket in items.values() for r in bucket})
    if len(raters) < 2:
        raise EmptyData(f"only {len(raters)} rater(s) found; agreement needs 2")
    if not any(len(b) >= 2 for b in items.values()):
        raise EmptyData("no item was rated by 2+ raters")
    return items, shape, raters


# --------------------------------------------------------------------------
# cores
# --------------------------------------------------------------------------

def usable(items: Dict[str, Dict[str, str]], min_raters: int
           ) -> Tuple[Dict[str, Dict[str, str]], List[str]]:
    keep = {i: b for i, b in items.items() if len(b) >= min_raters}
    return keep, sorted(set(items) - set(keep))


def interpret(kappa: Optional[Fraction]) -> str:
    if kappa is None:
        return "Undefined"
    for name, lo, hi in BANDS:
        if (lo is None or kappa >= lo) and (hi is None or kappa <= hi):
            if name == "Poor" and kappa >= 0:
                continue
            return name
    return "Almost perfect"


def shared_items(items: Dict[str, Dict[str, str]], a: str, b
                 ) -> List[str]:
    return sorted(i for i, bucket in items.items()
                  if a in bucket and b in bucket)


def score_pair(items: Dict[str, Dict[str, str]], a: str, b: str,
               cats: Sequence[str], weight: str, power: Optional[int],
               scope: str) -> Dict[str, Any]:
    """Percent agreement + weighted kappa for one pair (L3, L4, L6)."""
    shared = shared_items(items, a, b)
    pairs = [(items[i][a], items[i][b]) for i in shared]
    if scope == "pair":
        used = natural_order([x for p in pairs for x in p])
        order = [c for c in cats if c in used] or used
    else:
        order = list(cats)
    index = {c: n for n, c in enumerate(order)}
    unknown = sorted({x for p in pairs for x in p} - set(index))
    if unknown:
        raise InputError(f"labels outside the category set: "
                         f"{', '.join(unknown)}")
    k = len(order)
    w = weight_matrix(order, weight, power)
    n = len(shared)
    counts = [[0] * k for _ in range(k)]
    agree = 0
    direct_w = Fraction(0)
    for x, y in pairs:
        i, j = index[x], index[y]
        counts[i][j] += 1
        direct_w += w[i][j]
        if x == y:
            agree += 1
    row_tot = [sum(counts[i][j] for j in range(k)) for i in range(k)]
    col_tot = [sum(counts[i][j] for i in range(k)) for j in range(k)]
    if n == 0:                                  # nothing in common (L3)
        return {"a": a, "b": b, "shared": 0, "agree": 0,
                "percent_agreement": None, "po": None, "pe": None,
                "kappa": None,
                "reason": "the two raters share no item: nothing to score",
                "_po_direct": None, "_cats": list(order)}
    if weight == "none":
        po = Fraction(sum(counts[i][i] for i in range(k)), n)
    else:
        po = Fraction(sum(counts[i][j] * w[i][j]
                          for i in range(k) for j in range(k)), n)
    pe = Fraction(sum(w[i][j] * row_tot[i] * col_tot[j]
                      for i in range(k) for j in range(k)), n * n)
    kappa: Optional[Fraction] = None
    reason: Optional[str] = None
    if k < 2:
        reason = "single-category scale: kappa undefined"
    elif pe == 1:
        reason = "expected agreement is 1 (one category dominates): " \
                 "kappa undefined"
    else:
        kappa = (po - pe) / (1 - pe)
    return {"a": a, "b": b, "shared": n, "agree": agree,
            "percent_agreement": Fraction(agree, n) if n else None,
            "po": po, "pe": pe, "kappa": kappa, "reason": reason,
            "_po_direct": direct_w / n if n else None,
            "_cats": list(order)}


def all_pairs(items: Dict[str, Dict[str, str]], raters: Sequence[str],
              cats: Sequence[str], weight: str, power: Optional[int],
              scope: str, min_shared: int) -> Tuple[List[Dict[str, Any]],
                                                    List[Dict[str, Any]]]:
    rows, skipped = [], []
    for i, a in enumerate(raters):
        for b in raters[i + 1:]:
            row = score_pair(items, a, b, cats, weight, power, scope)
            if row["shared"] < min_shared:
                row["reason"] = (f"shares {row['shared']} item(s) "
                                 f"< --min-shared {min_shared}")
                skipped.append(row)
                continue
            rows.append(row)
    if not rows:
        raise EmptyData("no rater pair passes --min-shared")
    return rows, skipped


def audit(rows: Sequence[Dict[str, Any]], items: Dict[str, Dict[str, str]],
          cats: Sequence[str], weight: str, power: Optional[int],
          scope: str) -> List[str]:
    """Re-derive every number by an independent path (L9)."""
    issues: List[str] = []
    for row in rows:
        if row["percent_agreement"] is not None:
            direct = Fraction(sum(1 for i in shared_items(
                items, row["a"], row["b"])
                if items[i][row["a"]] == items[i][row["b"]]),
                row["shared"])
            if direct != row["percent_agreement"]:
                issues.append(f"{row['a']}|{row['b']}: agreement "
                              f"{row['percent_agreement']} != direct {direct}")
        if row["po"] is not None and row["_po_direct"] != row["po"]:
            issues.append(f"{row['a']}|{row['b']}: matrix po {row['po']} != "
                          f"direct po {row['_po_direct']}")
        swapped = score_pair(items, row["b"], row["a"], cats, weight, power,
                             scope)
        if swapped["kappa"] != row["kappa"]:
            issues.append(f"{row['a']}|{row['b']}: kappa not symmetric "
                          f"({row['kappa']} vs swapped {swapped['kappa']})")
        if swapped["percent_agreement"] != row["percent_agreement"]:
            issues.append(f"{row['a']}|{row['b']}: agreement not symmetric")
        if row["kappa"] is not None and row["kappa"] > 1:
            issues.append(f"{row['a']}|{row['b']}: kappa > 1")
    return issues


# --------------------------------------------------------------------------
# model
# --------------------------------------------------------------------------

def _f(value: Optional[Fraction], places: int = 4) -> Optional[float]:
    return None if value is None else round(float(value), places)


def build_model(items: Dict[str, Dict[str, str]], shape: str,
                args: argparse.Namespace) -> Dict[str, Any]:
    usable_items, dropped = usable(items, args.min_raters)
    all_labels = sorted({lab for bucket in usable_items.values()
                         for lab in bucket.values()})
    if args.categories:
        cats = list(args.categories)
        missing = sorted({lab for lab in all_labels} - set(cats))
        if missing:
            raise InputError(f"--categories omits labels in the data: "
                             f"{', '.join(missing)}")
        extra = sorted(set(cats) - set(all_labels))
        if extra:
            raise InputError(f"--categories names absent labels: "
                             f"{', '.join(extra)}")
    else:
        cats = natural_order(all_labels)
    weight, power = args.weight_parsed
    rows, skipped = all_pairs(usable_items, sorted(
        {r for b in usable_items.values() for r in b}), cats, weight, power,
        args.category_scope, args.min_shared)
    key = {"name": lambda r: (r["a"], r["b"]),
           "agreement": lambda r: (-(r["percent_agreement"]
                                     if r["percent_agreement"] is not None
                                     else Fraction(-1)), r["a"], r["b"]),
           "kappa": lambda r: (-(r["kappa"] if r["kappa"] is not None
                                 else Fraction(-1)), r["a"], r["b"])}[args.sort]
    rows.sort(key=key)
    issues = audit(rows, usable_items, cats, weight, power,
                   args.category_scope) if args.audit else []
    kappas = [r["kappa"] for r in rows if r["kappa"] is not None]
    agreements = [r["percent_agreement"] for r in rows
                  if r["percent_agreement"] is not None]
    return {
        "schema": SCHEMA, "version": VERSION,
        "shape": shape, "weight": weight, "weight_power": power,
        "category_scope": args.category_scope,
        "min_raters": args.min_raters, "min_shared": args.min_shared,
        "n_items": len(items), "n_items_scored": len(usable_items),
        "excluded_items": dropped,
        "raters": sorted({r for b in usable_items.values() for r in b}),
        "categories": cats,
        "pairs": rows, "excluded_pairs": skipped,
        "summary": {
            "n_pairs": len(rows),
            "mean_percent_agreement": _f(sum(agreements, Fraction(0))
                                         / len(agreements)) if agreements
            else None,
            "mean_kappa": _f(sum(kappas, Fraction(0)) / len(kappas))
            if kappas else None,
            "undefined_pairs": len(rows) - len(kappas),
        },
        "audit_issues": issues,
    }


# --------------------------------------------------------------------------
# gates
# --------------------------------------------------------------------------

def run_gates(model: Dict[str, Any], args: argparse.Namespace) -> List[str]:
    fails: List[str] = []
    for row in model["pairs"]:
        name = f"{row['a']}|{row['b']}"
        if args.gate_agreement is not None:
            pa = row["percent_agreement"]
            if pa is not None and float(pa) < args.gate_agreement:
                fails.append(f"GATE agreement_below_floor: {name} "
                             f"{float(pa):.3f} < {args.gate_agreement}")
        if args.gate_kappa is not None:
            kap = row["kappa"]
            if kap is None:
                fails.append(f"GATE kappa_undefined: {name} ({row['reason']})")
            elif float(kap) < args.gate_kappa:
                fails.append(f"GATE kappa_below_floor: {name} "
                             f"{float(kap):.3f} < {args.gate_kappa}")
    return fails


# --------------------------------------------------------------------------
# render
# --------------------------------------------------------------------------

def _pct(value: Optional[Fraction]) -> str:
    return "n/a" if value is None else f"{float(value) * 100:.1f}%"


def _kval(value: Optional[Fraction]) -> str:
    return "n/a" if value is None else f"{float(value):.3f}"


def _strip(row: Dict[str, Any]) -> Dict[str, Any]:
    return {k: v for k, v in row.items() if not k.startswith("_")}


def _matrix(rows: Sequence[Dict[str, Any]], raters: Sequence[str],
            field: str, fmt) -> List[List[str]]:
    cell: Dict[Tuple[str, str], Any] = {}
    for row in rows:
        cell[(row["a"], row["b"])] = row[field]
        cell[(row["b"], row["a"])] = row[field]
    grid = []
    for a in raters:
        line = [a]
        for b in raters:
            line.append("-" if a == b else fmt(cell.get((a, b))))
        grid.append(line)
    return grid


def render_text(model: Dict[str, Any], fails: Sequence[str],
                title: Optional[str]) -> str:
    wname = model["weight"]
    if wname == "fractional":
        wname = f"fractional:{model['weight_power']}"
    out: List[str] = []
    if title:
        out.append(title)
    out.append(f"rater-agreement/v1  weight={wname}  "
               f"scope={model['category_scope']}  "
               f"items={model['n_items_scored']}/{model['n_items']}  "
               f"raters={len(model['raters'])}  pairs={model['summary']['n_pairs']}")
    out.append("")
    for field, heading, fmt in (
            ("percent_agreement", "percent agreement", _pct),
            ("kappa", f"weighted kappa ({wname})", _kval)):
        out.append(heading)
        grid = _matrix(model["pairs"], model["raters"], field, fmt)
        widths = [max(len(grid[r][c]) for r in range(len(grid)))
                  for c in range(len(grid[0]))]
        for n, line in enumerate(grid):
            out.append("  ".join(cell.ljust(widths[i]) if i == 0
                                 else cell.rjust(widths[i])
                                 for i, cell in enumerate(line)))
        out.append("")
    out.append("pair detail")
    out.append(f"  {'pair':<24}{'shared':>7}{'agree':>7}{'pct':>8}"
               f"{'kappa':>8}  band")
    for row in model["pairs"]:
        out.append(f"  {(row['a'] + '|' + row['b'])[:24]:<24}"
                   f"{row['shared']:>7}{row['agree']:>7}"
                   f"{_pct(row['percent_agreement']):>8}"
                   f"{_kval(row['kappa']):>8}  "
                   f"{interpret(row['kappa'])}"
                   + (f"  [{row['reason']}]" if row["kappa"] is None else ""))
    s = model["summary"]
    out.append("")
    out.append(f"mean pairwise agreement: "
               f"{'n/a' if s['mean_percent_agreement'] is None else format(s['mean_percent_agreement'] * 100, '.1f') + '%'}"
               f"   mean kappa: "
               f"{'n/a' if s['mean_kappa'] is None else format(s['mean_kappa'], '.3f')}"
               f"   undefined pairs: {s['undefined_pairs']}")
    if model["excluded_items"]:
        out.append(f"excluded items (<{model['min_raters']} raters): "
                   f"{len(model['excluded_items'])} -> "
                   f"{', '.join(model['excluded_items'][:10])}"
                   + (" ..." if len(model["excluded_items"]) > 10 else ""))
    for row in model["excluded_pairs"]:
        out.append(f"excluded pair {row['a']}|{row['b']}: {row['reason']}")
    for issue in model["audit_issues"]:
        out.append(f"AUDIT FAIL: {issue}")
    for fail in fails:
        out.append(fail)
    return "\n".join(out)


def render_markdown(model: Dict[str, Any], fails: Sequence[str],
                    title: Optional[str]) -> str:
    wname = model["weight"]
    if wname == "fractional":
        wname = f"fractional:{model['weight_power']}"
    out: List[str] = []
    out.append(f"## {title or 'Inter-rater agreement matrix'}")
    out.append("")
    out.append(f"_Weighted {wname}; {model['n_items_scored']}/{model['n_items']} "
               f"items, {len(model['raters'])} raters, "
               f"{model['summary']['n_pairs']} pairs._")
    for field, heading, fmt in (
            ("percent_agreement", "Percent agreement", _pct),
            ("kappa", f"Weighted kappa ({wname})", _kval)):
        out.append("")
        out.append(f"### {heading}")
        out.append("")
        grid = _matrix(model["pairs"], model["raters"], field, fmt)
        out.append("| rater | " + " | ".join(model["raters"]) + " |")
        out.append("|---" * (len(model["raters"]) + 1) + "|")
        for line in grid:
            out.append("| " + " | ".join(line) + " |")
    out.append("")
    out.append("### Pair detail")
    out.append("")
    out.append("| pair | shared | agree | pct | po | pe | kappa | band |")
    out.append("|---|---:|---:|---:|---:|---:|---:|---|")
    for row in model["pairs"]:
        out.append(f"| `{row['a']}|{row['b']}` | {row['shared']} | "
                   f"{row['agree']} | {_pct(row['percent_agreement'])} | "
                   f"{_kval(row['po'])} | {_kval(row['pe'])} | "
                   f"{_kval(row['kappa'])} | {interpret(row['kappa'])} |")
    s = model["summary"]
    out.append("")
    out.append(f"Mean pairwise agreement "
               f"{'n/a' if s['mean_percent_agreement'] is None else format(s['mean_percent_agreement'] * 100, '.1f') + '%'}"
               f", mean kappa "
               f"{'n/a' if s['mean_kappa'] is None else format(s['mean_kappa'], '.3f')}"
               f", {s['undefined_pairs']} undefined pair(s).")
    if model["excluded_items"]:
        out.append(f"\n{len(model['excluded_items'])} item(s) excluded "
                   f"(fewer than {model['min_raters']} raters).")
    for row in model["excluded_pairs"]:
        out.append(f"\nExcluded pair `{row['a']}|{row['b']}`: {row['reason']}.")
    for issue in model["audit_issues"]:
        out.append(f"\n**AUDIT FAIL:** {issue}")
    for fail in fails:
        out.append(f"\n`{fail}`")
    return "\n".join(out)


def to_jsonable(model: Dict[str, Any]) -> Dict[str, Any]:
    out = dict(model)
    out["pairs"] = [
        {**_strip(row),
         "percent_agreement": _f(row["percent_agreement"]),
         "po": _f(row["po"]), "pe": _f(row["pe"]),
         "kappa": _f(row["kappa"]),
         "band": interpret(row["kappa"])}
        for row in model["pairs"]]
    out["excluded_pairs"] = [
        {**_strip(row), "percent_agreement": _f(row["percent_agreement"]),
         "po": _f(row["po"]), "pe": _f(row["pe"]), "kappa": _f(row["kappa"])}
        for row in model["excluded_pairs"]]
    return out


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="rater_agree_cli.py",
        description="Pairwise percent agreement + weighted kappa matrix from "
                    "long- or wide-format rating CSV.")
    ap.add_argument("input", nargs="?", default="-",
                    help="CSV path, .csv.gz, or - for stdin (default -)")
    ap.add_argument("--format", choices=("text", "md", "json"),
                    default="text")
    ap.add_argument("--weight", default="quadratic",
                    help="none | linear | quadratic | fractional:P "
                         "(default quadratic)")
    ap.add_argument("--categories", default=None,
                    help="ordered scale, comma-separated; default detected "
                         "(numeric when every label is numeric)")
    ap.add_argument("--category-scope", choices=("dataset", "pair"),
                    default="dataset",
                    help="category set per pair: shared dataset scale "
                         "(comparable matrix) or the pair's own union "
                         "(sklearn convention)")
    ap.add_argument("--min-raters", type=int, default=2,
                    help="verdicts an item needs to be scored (default 2)")
    ap.add_argument("--min-shared", type=int, default=1,
                    help="items a pair must share to be reported (default 1)")
    ap.add_argument("--sort", choices=("name", "agreement", "kappa"),
                    default="name")
    ap.add_argument("--gate-agreement", type=float, default=None,
                    help="fail (exit 1) any pair below this 0-1 agreement")
    ap.add_argument("--gate-kappa", type=float, default=None,
                    help="fail (exit 1) any pair below this kappa; an "
                         "undefined kappa fails the gate too")
    ap.add_argument("--no-audit", dest="audit", action="store_false",
                    help="skip the independent re-derivation (L9)")
    ap.add_argument("--delimiter", default=None)
    ap.add_argument("--no-header", dest="has_header", action="store_false",
                    help="treat the first row as data; columns become col1..")
    ap.add_argument("--item-key", default=None)
    ap.add_argument("--rater-key", default=None)
    ap.add_argument("--label-key", default=None)
    ap.add_argument("--title", default=None, help="heading for text/md")
    ap.add_argument("--out", default=None, help="also write output here")
    return ap


def read_input(path: str) -> str:
    if path == "-":
        return sys.stdin.read()
    try:
        opener = gzip.open if path.endswith(".gz") else open
        with opener(path, "rt", encoding="utf-8-sig", newline="") as fh:
            return fh.read()
    except FileNotFoundError:
        raise InputError(f"no such file: {path}")
    except OSError as exc:
        raise InputError(f"cannot read {path}: {exc}")
    except UnicodeDecodeError:
        raise InputError(f"{path} is not utf-8 text")


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = build_parser()
    args = ap.parse_args(argv)
    try:
        args.weight_parsed = parse_weight(args.weight)
        if args.min_raters < 2:
            raise InputError("--min-raters must be >= 2")
        if args.min_shared < 1:
            raise InputError("--min-shared must be >= 1")
        args.categories = ([c.strip() for c in args.categories.split(",")
                           if c.strip()] if args.categories else None)
        if args.categories and len(set(args.categories)) != len(args.categories):
            raise InputError("--categories has repeats")
        items, shape, _ = load_items(
            read_input(args.input), delimiter=args.delimiter,
            has_header=args.has_header, item_key=args.item_key,
            rater_key=args.rater_key, label_key=args.label_key)
        model = build_model(items, shape, args)
    except InputError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return RC_INPUT
    except EmptyData as exc:
        print(f"error: {exc}", file=sys.stderr)
        return RC_EMPTY
    fails = run_gates(model, args)
    if args.format == "json":
        text = json.dumps(to_jsonable(model), indent=2, sort_keys=True) + "\n"
    elif args.format == "md":
        text = render_markdown(model, fails, args.title) + "\n"
    else:
        text = render_text(model, fails, args.title) + "\n"
    if args.out:
        try:
            with open(args.out, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(text)
        except OSError as exc:
            print(f"error: cannot write {args.out}: {exc}", file=sys.stderr)
            return RC_INPUT
    sys.stdout.write(text)
    if model["audit_issues"]:
        return RC_GATE
    return RC_GATE if fails else RC_OK


if __name__ == "__main__":
    sys.exit(main())
