#!/usr/bin/env python3
"""Brier score decomposition CLI — Murphy reliability / resolution /
uncertainty with the exact grouping residual, an independent second
derivation, and an SVG reliability diagram.

Pure Python standard library. No network, no third-party imports, no eval,
no file writes except ``--svg``. Reads predicted probabilities paired with
binary outcomes, bins them, and reports the Brier score as a signed sum of
interpretable skill terms instead of one scalar.

Method sources (read before changing the algebra):
  * D. F. Murphy, "Reliability of binary probability forecasts in the
    binary case", Mon. Wea. Rev. 101 (1973) — the original three terms.
  * J. Bröcker, "Simplifying and generalising Murphy's Brier score
    decomposition", doi:10.1002/qj.2985 — the grouping/residual term that
    makes the three-term identity exact rather than approximate.
  * S. Siegert, "Variance estimation for Brier Score decomposition",
    arXiv:1303.6182, doi:10.1002/qj.2228 (2013) — sampling variance of the
    individual terms; why |R| on a small sample is not evidence of a bug.
  * Ferraro et al., "Sampling uncertainty and confidence intervals for the
    Brier score and Brier skill score", Wea. Forecasting (2007),
    https://doi.org/10.1175/2007WAF2007049.1

Laws, each pinned by ``tools/test_brier_decomp_cli.py``:

L1  Exact arithmetic. Every probability is parsed to ``fractions.Fraction``
    from its shortest decimal form (``Fraction(str(x))``), so bin means,
    weights and all four Murphy terms are rational. Floats appear only at
    the output boundary.
L2  Murphy identity, exact: BS = REL - RES + UNC + R with
      REL = sum_k w_k (p_k - o_k)^2       reliability (per-bin calibration)
      RES = sum_k w_k (o_k - obar)^2      resolution / information
      UNC = obar (1 - obar)               irreducible event uncertainty
      R   = SPREAD - 2 CROSS              grouping residual, where
          SPREAD = sum_k w_k var_k(p) and
          CROSS  = sum_k w_k cov_k(p, o)  are within-bin moments.
    R is reported, never dropped: "REL - RES + UNC" alone is WRONG for any
    binning that groups unequal forecasts.
L3  Bins are disjoint and exhaustive over scored items; w_k = n_k / N for
    non-empty bins and empty bins contribute nothing.
L4  ``distinct`` binning gives every forecast value its own bin, so
    var_k(p) = cov_k(p, o) = 0 and R == 0 EXACTLY. Checked, not assumed.
L5  Sign facts are asserted only where they hold: RES <= UNC, REL >= 0,
    SPREAD >= 0, UNC <= 1/4, ECE^2 <= REL. R may be negative — the report
    never claims R >= 0, and the gate uses |R|.
L6  Brier skill score against climatology (the constant forecast p = obar,
    whose own Brier score is exactly UNC):
      BSS = 1 - BS / UNC = (RES - REL - R) / UNC
    Both forms are computed and required to agree exactly. UNC == 0
    (all outcomes equal) makes BSS undefined -> null, never 0 or inf.
L7  No fabrication: ``--bins 0`` is an input error; a slice with fewer
    items than bins is scored with its non-empty bins and reported, not
    silently dropped. Exact-duplicate rows are idempotent; conflicting
    forecast/outcome pairs for one item are rejected.
L8  Per-bin observed frequency carries a Wilson score interval (two
    independent derivations, L9) and the plot shows whiskers, so a gap of
    0.05 on 4 items is visibly noise.
L9  Dual audit (``--check``): the decomposition is re-derived by a second
    implementation (reversed item order, direct squared-error Brier) and
    every term must match as an exact Fraction; the Wilson closed form is
    cross-checked against a bisection solve AND against stored bounds; the
    SVG is parsed and its claims re-verified.
L10 Exit codes: 0 clean, 1 gate failure, 2 input/IO/audit failure,
    3 nothing scoreable. A run that cannot be scored never prints a
    confidence-bearing zero.

Usage:
    brier_decomp_cli.py [INPUT] [--bins 10] [--binning equal_width]
        [--by slice] [--max-brier F] [--max-rel F] [--min-res F]
        [--min-bss F] [--max-grouping F] [--max-ece F] [--check]
        [--svg PATH] [--json] [--markdown] [--quiet] [--title T]
        [--generate N] [--seed S]

INPUT is a JSONL file, a JSON array, a ``{"rows": [...]}`` document, a bare
single row object, ``-`` for stdin, or any of those gzip-compressed
(``.gz`` suffix or magic sniff). Rows need a probability and a binary
outcome:
    {"item_id": "q1", "p": 0.72, "outcome": 1, "slice": "hard"}
Key aliases: item_id | item | id | case | prompt_id; p | prob | probability
| confidence | forecast | p_hat | pred; outcome | label | target | y | truth
| event | observed; plus slice | stratum | dimension | group and
class | category for ``--by``.
"""

from __future__ import annotations

import argparse
import gzip
import json
import math
import random
import re
import sys
import xml.sax.saxutils as sax
from fractions import Fraction

SCHEMA = "l3-portfolio/brier-decomp/v1"
VERSION = "1.0.0"
DEFAULT_SEED = 20270102
DEFAULT_BINS = 10
Z95 = 1.959963984540054

BINNINGS = ("equal_width", "equal_freq", "distinct")

_ITEM_KEYS = ("item_id", "item", "id", "case", "prompt_id")
_P_KEYS = ("p", "prob", "probability", "confidence", "forecast", "p_hat",
           "pred")
_OUT_KEYS = ("outcome", "label", "target", "y", "truth", "event", "observed")
_SLICE_KEYS = ("slice", "stratum", "dimension", "group")
_CLASS_KEYS = ("class", "category")

_TRUE = {"1", "true", "yes", "y", "t", "pass", "passed", "positive"}
_FALSE = {"0", "false", "no", "n", "f", "fail", "failed", "negative"}

_TERM_FIELDS = ("brier", "rel", "res", "unc", "spread", "cross", "group")


class InputError(Exception):
    """Malformed or contradictory input; exit code 2."""


# --------------------------------------------------------------- exactness

def exact_p(value, where):
    """Parse a probability to an exact Fraction (L1)."""
    if isinstance(value, bool):
        raise InputError("%s: expected a probability, got a boolean" % where)
    if isinstance(value, int):
        f = Fraction(value)
    elif isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            raise InputError("%s: probability is not finite" % where)
        f = Fraction(str(value))
    elif isinstance(value, str):
        s = value.strip()
        if not re.fullmatch(r"[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?", s):
            raise InputError("%s: %r is not a number" % (where, value))
        f = Fraction(s)
    else:
        raise InputError("%s: expected a probability, got %s"
                         % (where, type(value).__name__))
    if not (Fraction(0) <= f <= Fraction(1)):
        raise InputError("%s: probability %s outside [0,1]" % (where, f))
    return f


def exact_outcome(value, where):
    """Parse a binary outcome to Fraction(0) / Fraction(1)."""
    if isinstance(value, bool):
        return Fraction(int(value))
    if isinstance(value, int) and value in (0, 1):
        return Fraction(value)
    if isinstance(value, float) and value in (0.0, 1.0):
        return Fraction(int(value))
    if isinstance(value, str):
        s = value.strip().lower()
        if s in _TRUE:
            return Fraction(1)
        if s in _FALSE:
            return Fraction(0)
    raise InputError("%s: outcome %r is not binary (0/1/true/false)"
                     % (where, value))


def fl(x, nd=12):
    """Fraction/None -> float at the output boundary (L1)."""
    if x is None:
        return None
    return round(float(x), nd)


# ------------------------------------------------------------------ ingest

def _read_text(path):
    if path == "-":
        data = sys.stdin.buffer.read()
    else:
        with open(path, "rb") as fh:
            data = fh.read()
    if data[:2] == b"\x1f\x8b":
        data = gzip.decompress(data)
    return data.decode("utf-8-sig")


def parse_rows(text):
    """Accept JSONL, a JSON array, {"rows"|"data"|"items"|"records": [...]},
    or a bare single row object."""
    lines = [ln for ln in text.splitlines()
             if ln.strip() and not ln.lstrip().startswith("#")]
    if not lines:
        return []
    blob = "\n".join(lines).strip()
    try:
        doc = json.loads(blob)
    except json.JSONDecodeError:
        doc = None
    if isinstance(doc, dict):
        for key in ("rows", "data", "items", "records"):
            if isinstance(doc.get(key), list):
                return doc[key]
        if any(k in doc for k in _P_KEYS) and any(k in doc for k in _OUT_KEYS):
            return [doc]
        raise InputError("JSON object has no row list (rows/data/items/"
                         "records) and no probability+outcome keys")
    if isinstance(doc, list):
        for j, obj in enumerate(doc):
            if not isinstance(obj, dict):
                raise InputError("row %d of the JSON array is not a JSON "
                                 "object (%r)" % (j, obj))
        return doc
    rows = []
    for ln in lines:
        try:
            obj = json.loads(ln)
        except json.JSONDecodeError as exc:
            raise InputError("row %r is not JSON (%s)" % (ln[:60], exc.msg))
        if not isinstance(obj, dict):
            raise InputError("row %r is not a JSON object" % ln[:60])
        rows.append(obj)
    return rows


def _pick(row, keys, where):
    for k in keys:
        if k in row and row[k] is not None:
            return row[k], k
    raise InputError("%s: missing one of %s" % (where, "/".join(keys)))


def ingest(rows):
    """-> list of (item, p: Fraction, outcome: Fraction, slice, class).

    Exact duplicates are idempotent; a conflicting pair for one item is an
    input error (L7)."""
    items = []
    seen = {}
    slices, classes = {}, {}
    for i, row in enumerate(rows):
        where = "row %d" % i
        if not isinstance(row, dict):
            raise InputError("%s: not a JSON object" % where)
        pv, pk = _pick(row, _P_KEYS, where)
        ov, ok = _pick(row, _OUT_KEYS, where)
        p = exact_p(pv, "%s field %r" % (where, pk))
        o = exact_outcome(ov, "%s field %r" % (where, ok))
        iv, _ = _pick(row, _ITEM_KEYS, where)
        item = str(iv)
        sl = next((row[k] for k in _SLICE_KEYS if row.get(k) is not None),
                  None)
        cl = next((row[k] for k in _CLASS_KEYS if row.get(k) is not None),
                  None)
        sl = None if sl is None else str(sl)
        cl = None if cl is None else str(cl)
        pair = (str(p), str(o))
        prior = seen.get(item)
        if prior is not None and prior != pair:
            raise InputError("item %r carries conflicting forecast/outcome "
                             "pairs: %s then %s"
                             % (item, "/".join(prior), "/".join(pair)))
        seen[item] = pair
        if item in slices and slices[item] != sl:
            raise InputError("item %r appears in two slices (%s, %s)"
                             % (item, slices[item], sl))
        if item in classes and classes[item] != cl:
            raise InputError("item %r appears in two classes (%s, %s)"
                             % (item, classes[item], cl))
        slices[item], classes[item] = sl, cl
        if prior is not None:
            continue        # exact repeat already recorded: idempotent
        items.append((item, p, o, sl, cl))
    return items


# ---------------------------------------------------------------- binning

def assign_bins(items, binning, bins):
    """Partition scored items into bins -> list of lists of records.

    Disjoint and exhaustive (L3). equal_width uses index
    min(floor(p*bins), bins-1) so p==1 lands in the last bin."""
    if bins < 1:
        raise InputError("--bins must be >= 1, got %d" % bins)
    if binning not in BINNINGS:
        raise InputError("--binning must be one of %s" % ", ".join(BINNINGS))
    n = len(items)
    if binning == "equal_width":
        groups = [[] for _ in range(bins)]
        for rec in items:
            groups[min(int(rec[1] * bins), bins - 1)].append(rec)
        return groups
    if binning == "equal_freq":
        order = sorted(items, key=lambda r: (r[1], r[0]))
        k = min(bins, n)
        base, rem = divmod(n, k)
        groups, at = [], 0
        for b in range(k):
            size = base + (1 if b < rem else 0)
            groups.append(order[at:at + size])
            at += size
        return groups
    byval = {}
    for rec in items:
        byval.setdefault(rec[1], []).append(rec)
    return [byval[v] for v in sorted(byval)]


def _moments(group):
    """Exact within-bin mean p, freq o, var(p), var(o), cov(p, o)."""
    nn = len(group)
    mp = sum((r[1] for r in group), Fraction(0)) / nn
    mo = sum((r[2] for r in group), Fraction(0)) / nn
    var_p = sum(((r[1] - mp) ** 2 for r in group), Fraction(0)) / nn
    var_o = sum(((r[2] - mo) ** 2 for r in group), Fraction(0)) / nn
    cov = sum(((r[1] - mp) * (r[2] - mo) for r in group), Fraction(0)) / nn
    return mp, mo, var_p, var_o, cov


def event_rate(items):
    return sum((r[2] for r in items), Fraction(0)) / len(items)


def decompose(groups, obar):
    """Murphy terms from pre-assigned bins (L2). Values are Fractions."""
    total = sum(len(g) for g in groups)
    rel = res = spread = cross = Fraction(0)
    ece = mce = Fraction(0)
    for g in groups:
        if not g:
            continue
        w = Fraction(len(g), total)
        mp, mo, vp, _, cv = _moments(g)
        d = mp - mo
        rel += w * d * d
        res += w * (mo - obar) ** 2
        spread += w * vp
        cross += w * cv
        ece += w * abs(d)
        if abs(d) > mce:
            mce = abs(d)
    unc = obar * (Fraction(1) - obar)
    group = spread - 2 * cross
    return {"obar": obar, "rel": rel, "res": res, "unc": unc,
            "spread": spread, "cross": cross, "group": group,
            "brier": rel - res + unc + group, "ece": ece, "mce": mce}


def decompose_alt(items, binning, bins):
    """Independent re-derivation for L9: bins built from the reversed item
    order, Brier computed directly from squared errors instead of from the
    term identity."""
    obar = event_rate(items)
    t = decompose(assign_bins(list(reversed(items)), binning, bins), obar)
    t["brier_direct"] = sum(((r[1] - r[2]) ** 2 for r in items),
                            Fraction(0)) / len(items)
    return t


# ------------------------------------------------------------------ wilson

def wilson(k, n, z=Z95):
    """Closed-form Wilson score interval on a binomial proportion.

    k=0 and k=n are exact: the closed form collapses to 0 and 1, so the
    endpoints are returned literally instead of their float roundings."""
    if n <= 0:
        return None, None
    ph = k / n
    z2 = z * z
    den = 1 + z2 / n
    ctr = (ph + z2 / (2 * n)) / den
    half = (z / den) * math.sqrt(ph * (1 - ph) / n + z2 / (4 * n * n))
    lo, hi = ctr - half, min(1.0, ctr + half)
    if k == 0:
        lo = 0.0
    if k == n:
        hi = 1.0
    return max(0.0, lo), hi


def _score_stat(p, k, n, z):
    if p <= 0.0 or p >= 1.0:
        return float("inf")
    return abs(k / n - p) / math.sqrt(p * (1 - p) / n)


def wilson_solve(k, n, z=Z95):
    """Interval as the roots of |score statistic| = z, found by bisection.
    Shares no formula with ``wilson``: exists to cross-check it (L9)."""
    if n <= 0:
        return None, None
    ph = k / n
    if k == 0:
        lo = 0.0
    else:
        a, b = 0.0, ph
        for _ in range(80):
            m = (a + b) / 2
            if _score_stat(m, k, n, z) > z:
                a = m
            else:
                b = m
        lo = b
    if k == n:
        hi = 1.0
    else:
        a, b = ph, 1.0
        for _ in range(80):
            m = (a + b) / 2
            if _score_stat(m, k, n, z) > z:
                b = m
            else:
                a = m
        hi = a
    return lo, hi


# -------------------------------------------------------------- bin table

def bin_rows(groups, obar, binning, bins):
    """Per-bin table with Wilson intervals (L8). Empty bins are carried with
    n == 0 and excluded from every sum (L3)."""
    total = sum(len(g) for g in groups)
    out = []
    for i, g in enumerate(groups):
        if binning == "equal_width":
            rng = "%g-%g" % (i / bins, (i + 1) / bins)
        elif not g:
            rng = ""
        elif binning == "distinct":
            rng = "p=%s" % _frac_str(g[0][1])
        else:
            rng = "%s-%s" % (_frac_str(g[0][1]), _frac_str(g[-1][1]))
        if not g:
            out.append({"bin": i, "range": rng, "n": 0, "positives": 0,
                        "p_mean": None, "o_freq": None, "weight": 0.0,
                        "rel_contrib": 0.0, "res_contrib": 0.0, "gap": None,
                        "ci_low": None, "ci_high": None, "var_p": None,
                        "cov": None})
            continue
        mp, mo, vp, _, cv = _moments(g)
        k = sum(int(r[2]) for r in g)
        lo, hi = wilson(k, len(g))
        w = Fraction(len(g), total)
        out.append({"bin": i, "range": rng, "n": len(g), "positives": k,
                    "p_mean": fl(mp), "o_freq": fl(mo), "weight": fl(w),
                    "rel_contrib": fl(w * (mp - mo) ** 2),
                    "res_contrib": fl(w * (mo - obar) ** 2),
                    "gap": fl(mo - mp), "ci_low": fl(lo, 9),
                    "ci_high": fl(hi, 9), "var_p": fl(vp), "cov": fl(cv)})
    return out


def _frac_str(f):
    """Shortest readable form of an exact probability."""
    if f.denominator == 1:
        return str(f.numerator)
    return str(round(float(f), 9))


# -------------------------------------------------------------------- score

def score(items, binning, bins, by):
    """-> head dict (floats + exact Fractions under 'ex'), bin rows, slice
    rows. BSS is reported in both algebraic forms (L6)."""
    obar = event_rate(items)
    groups = assign_bins(items, binning, bins)
    t = decompose(groups, obar)
    bres = bin_rows(groups, obar, binning, bins)
    bss = None if t["unc"] == 0 else Fraction(1) - t["brier"] / t["unc"]
    bss_alt = None if t["unc"] == 0 else \
        (t["res"] - t["rel"] - t["group"]) / t["unc"]
    head = {"n_items": len(items), "n_bins": sum(1 for g in groups if g),
            "bins_requested": bins, "binning": binning,
            "event_rate": fl(obar), "brier": fl(t["brier"]),
            "reliability": fl(t["rel"]), "resolution": fl(t["res"]),
            "uncertainty": fl(t["unc"]), "grouping": fl(t["group"]),
            "grouping_abs": fl(abs(t["group"])), "spread": fl(t["spread"]),
            "cross": fl(t["cross"]), "brier_skill": fl(bss, 9),
            "ece": fl(t["ece"]), "mce": fl(t["mce"]),
            "identity_residual": fl(t["brier"] - (t["rel"] - t["res"]
                                                  + t["unc"] + t["group"])),
            "ex": t, "ex_bss": bss, "ex_bss_alt": bss_alt, "bins": bres}
    return head, bres, slice_rows(items, binning, bins, by)


def slice_rows(items, binning, bins, by):
    """Same decomposition per slice (or class); never drops a slice (L7)."""
    if by == "-":
        return []
    buckets = {}
    for rec in items:
        tag = rec[3] if by == "slice" else rec[4]
        buckets.setdefault("(none)" if tag is None else tag, []).append(rec)
    rows = []
    for tag in sorted(buckets):
        sub = buckets[tag]
        obar = event_rate(sub)
        groups = assign_bins(sub, binning, bins)
        t = decompose(groups, obar)
        bss = None if t["unc"] == 0 else Fraction(1) - t["brier"] / t["unc"]
        rows.append({"slice": tag, "n_items": len(sub),
                     "n_bins": sum(1 for g in groups if g),
                     "event_rate": fl(obar), "brier": fl(t["brier"]),
                     "reliability": fl(t["rel"]), "resolution": fl(t["res"]),
                     "uncertainty": fl(t["unc"]), "grouping": fl(t["group"]),
                     "brier_skill": fl(bss, 9), "ece": fl(t["ece"])})
    return rows


# ------------------------------------------------------------------ audit

def audit_identity(head, items):
    """L9: two independent derivations must agree exactly, and the L2/L5/L6
    algebraic facts must hold as exact Fraction relations."""
    f = []
    t = head["ex"]
    alt = decompose_alt(items, head["binning"], head["bins_requested"])
    for name in _TERM_FIELDS:
        if t[name] != alt[name]:
            f.append("derivation drift in %s: %s vs %s"
                     % (name, t[name], alt[name]))
    if alt["brier"] != alt["brier_direct"]:
        f.append("Murphy sum %s != direct mean squared error %s"
                 % (alt["brier"], alt["brier_direct"]))
    if t["brier"] != t["rel"] - t["res"] + t["unc"] + t["group"]:
        f.append("identity BS = REL - RES + UNC + R does not close exactly")
    if t["res"] > t["unc"]:
        f.append("resolution %s exceeds uncertainty %s" % (t["res"], t["unc"]))
    if t["rel"] < 0 or t["spread"] < 0:
        f.append("negative sum-of-squares term (impossible)")
    if not (Fraction(0) <= t["unc"] <= Fraction(1, 4)):
        f.append("uncertainty outside [0, 1/4]: %s" % t["unc"])
    if not (Fraction(0) <= t["brier"] <= Fraction(1)):
        f.append("Brier score outside [0, 1]: %s" % t["brier"])
    if t["ece"] * t["ece"] > t["rel"]:
        f.append("ECE^2 exceeds reliability (Cauchy-Schwarz violated)")
    if head["binning"] == "distinct" and t["group"] != 0:
        f.append("distinct binning must give grouping residual exactly 0, "
                 "got %s" % t["group"])
    if head["ex_bss"] is not None and head["ex_bss"] != head["ex_bss_alt"]:
        f.append("BSS forms disagree: 1-BS/UNC = %s vs (RES-REL-R)/UNC = %s"
                 % (head["ex_bss"], head["ex_bss_alt"]))
    if sum(r["n"] for r in head["bins"]) != head["n_items"]:
        f.append("bin counts sum to %d, not n_items %d"
                 % (sum(r["n"] for r in head["bins"]), head["n_items"]))
    if head["binning"] == "equal_width" and len(head["bins"]) != \
            head["bins_requested"]:
        f.append("equal_width must emit every requested bin")
    for r in head["bins"]:
        if not r["n"]:
            continue
        k = sum(int(x[2]) for x in _bin_items(items, head, r["bin"]))
        if k != r["positives"]:
            f.append("bin %d recount gives %d positives, table says %d"
                     % (r["bin"], k, r["positives"]))
        if not (r["ci_low"] <= r["o_freq"] <= r["ci_high"]):
            f.append("bin %d observed frequency outside its own Wilson "
                     "interval" % r["bin"])
        if not (0.0 <= r["p_mean"] <= 1.0):
            f.append("bin %d mean forecast outside [0, 1]" % r["bin"])
    return f


def _bin_items(items, head, idx):
    """Recover the raw records of one bin, independently of the table."""
    if head["binning"] == "equal_width":
        bins = head["bins_requested"]
        return [r for r in items if min(int(r[1] * bins), bins - 1) == idx]
    groups = assign_bins(items, head["binning"], head["bins_requested"])
    return groups[idx] if idx < len(groups) else []


def audit_wilson(head):
    """Closed form vs bisection solve vs stored bounds (L9)."""
    f = []
    for r in head["bins"]:
        if not r["n"]:
            continue
        lo1, hi1 = wilson(r["positives"], r["n"])
        lo2, hi2 = wilson_solve(r["positives"], r["n"])
        if abs(lo1 - lo2) > 1e-9 or abs(hi1 - hi2) > 1e-9:
            f.append("Wilson closed/solved drift in bin %d: %.9f-%.9f vs "
                     "%.9f-%.9f" % (r["bin"], lo1, hi1, lo2, hi2))
        if abs(r["ci_low"] - round(lo1, 9)) > 1e-12 or \
                abs(r["ci_high"] - round(hi1, 9)) > 1e-12:
            f.append("stored Wilson bounds in bin %d disagree with the "
                     "recomputed interval" % r["bin"])
    return f


def audit_svg(svg_text, head):
    """The picture must not lie: parse it and re-check every claim."""
    f = []
    if not svg_text.startswith('<?xml version="1.0"'):
        f.append("SVG missing the XML prolog")
    if 'role="img"' not in svg_text or 'aria-labelledby="ttl dsc"' not in \
            svg_text:
        f.append("SVG missing role=img / aria-labelledby")
    if '<title id="ttl">' not in svg_text or '<desc id="dsc">' not in svg_text:
        f.append("SVG missing accessible title/desc")
    if "<script" in svg_text or "href=" in svg_text or "xlink" in svg_text:
        f.append("SVG contains script or external reference")
    try:
        import xml.etree.ElementTree as ET
        root = ET.fromstring(svg_text)
    except Exception as exc:
        f.append("SVG does not parse: %s" % exc)
        return f
    if not root.tag.endswith("svg"):
        f.append("SVG root element is %r" % root.tag)
    for label in ("Brier", "reliability", "resolution", "uncertainty",
                  "grouping"):
        if label not in svg_text:
            f.append("SVG omits the %s term" % label)
    marks = svg_text.count('data-bin="')
    if marks != head["n_bins"]:
        f.append("SVG draws %d bin markers for %d non-empty bins"
                 % (marks, head["n_bins"]))
    return f


# ------------------------------------------------------------------- gates

def evaluate_gates(args, head):
    """Named upper/lower bounds -> list of failure strings. A gate on an
    undefined quantity fails loudly rather than passing (L10)."""
    gates = []
    for flag, bound, field, kind, label in (
            ("--max-brier", args.max_brier, "brier", "max", "Brier score"),
            ("--max-rel", args.max_rel, "reliability", "max", "reliability"),
            ("--min-res", args.min_res, "resolution", "min", "resolution"),
            ("--min-bss", args.min_bss, "brier_skill", "min", "Brier skill"),
            ("--max-grouping", args.max_grouping, "grouping_abs", "max",
             "grouping residual"),
            ("--max-ece", args.max_ece, "ece", "max", "ECE")):
        if bound is None:
            continue
        val = head[field]
        if val is None:
            gates.append("%s unusable: %s is undefined for this run"
                         % (flag, label))
            continue
        if val > bound if kind == "max" else val < bound:
            gates.append("%s: %s %.6f %s %.6f"
                         % (flag, label, val, ">" if kind == "max" else "<",
                            bound))
    return gates


# ----------------------------------------------------------------- render

def render_text(head, srows, title):
    L = [title, "=" * len(title), ""]
    L.append("n=%d  bins=%d/%d (%s)  event rate=%.6f"
             % (head["n_items"], head["n_bins"], head["bins_requested"],
                head["binning"], head["event_rate"]))
    L.append("")
    L.append("Murphy decomposition   BS = REL - RES + UNC + R")
    L.append("  Brier score       (BS) %12.8f" % head["brier"])
    L.append("  reliability       (REL)%12.8f   lower is better"
             % head["reliability"])
    L.append("  resolution        (RES)%12.8f   higher is better"
             % head["resolution"])
    L.append("  uncertainty       (UNC)%12.8f   the task, not the model"
             % head["uncertainty"])
    L.append("  grouping residual (R)  %12.8f   spread=%.8f cross=%.8f"
             % (head["grouping"], head["spread"], head["cross"]))
    L.append("  Brier skill       (BSS)%12s   vs constant climatology p=obar"
             % ("undefined" if head["brier_skill"] is None
                else "%.8f" % head["brier_skill"]))
    L.append("  ECE=%.8f  MCE=%.8f  |identity residual|=%.1e"
             % (head["ece"], head["mce"], abs(head["identity_residual"])))
    L.append("")
    L.append("  bin  range            n   mean_p   o_freq   Wilson95"
             "            gap")
    for r in head["bins"]:
        L.append("  %3d  %-14s %4d  %7s  %7s  %6s-%-6s  %7s"
                 % (r["bin"], r["range"][:14], r["n"],
                    "-" if r["p_mean"] is None else "%.4f" % r["p_mean"],
                    "-" if r["o_freq"] is None else "%.4f" % r["o_freq"],
                    "-" if r["ci_low"] is None else "%.3f" % r["ci_low"],
                    "-" if r["ci_high"] is None else "%.3f" % r["ci_high"],
                    "-" if r["gap"] is None else "%+.4f" % r["gap"]))
    if srows:
        L.append("")
        L.append("  slice           n      BS      REL      RES      UNC"
                 "        R       BSS")
        for s in srows:
            L.append("  %-14s %4d  %.6f  %.6f  %.6f  %.6f  %+.6f  %s"
                     % (str(s["slice"])[:14], s["n_items"], s["brier"],
                        s["reliability"], s["resolution"], s["uncertainty"],
                        s["grouping"],
                        "n/a" if s["brier_skill"] is None
                        else "%.4f" % s["brier_skill"]))
    return "\n".join(L) + "\n"


def render_markdown(head, srows, title):
    bss = "undefined" if head["brier_skill"] is None \
        else "%.8f" % head["brier_skill"]
    L = ["# %s" % title, "",
         "| term | value | reading |", "|---|---:|---|",
         "| Brier score (BS) | %.8f | mean squared error; lower better |"
         % head["brier"],
         "| reliability (REL) | %.8f | calibration error; lower better |"
         % head["reliability"],
         "| resolution (RES) | %.8f | discrimination; higher better |"
         % head["resolution"],
         "| uncertainty (UNC) | %.8f | event variance obar(1-obar); not the "
         "model |" % head["uncertainty"],
         "| grouping residual (R) | %+.8f | within-bin spread left by the "
         "binning |" % head["grouping"],
         "| Brier skill (BSS) | %s | against constant climatology |" % bss,
         "",
         "%d items in %d non-empty %s bins (of %d requested); event rate "
         "%.6f; ECE %.6f; MCE %.6f; identity residual %.1e; spread "
         "%.6f; cross %.6f."
         % (head["n_items"], head["n_bins"], head["binning"],
            head["bins_requested"], head["event_rate"], head["ece"],
            head["mce"], abs(head["identity_residual"]), head["spread"],
            head["cross"]),
         "", "| bin | range | n | mean p | observed | Wilson 95% | gap |",
         "|---|---|---:|---:|---:|---|---:|"]
    for r in head["bins"]:
        if not r["n"]:
            continue
        L.append("| %d | %s | %d | %.4f | %.4f | %.4f-%.4f | %+.4f |"
                 % (r["bin"], r["range"], r["n"], r["p_mean"], r["o_freq"],
                    r["ci_low"], r["ci_high"], r["gap"]))
    if srows:
        L += ["", "| slice | n | BS | REL | RES | UNC | R | BSS |",
              "|---|---:|---:|---:|---:|---:|---:|---:|"]
        for s in srows:
            L.append("| %s | %d | %.6f | %.6f | %.6f | %.6f | %+.6f | %s |"
                     % (s["slice"], s["n_items"], s["brier"], s["reliability"],
                        s["resolution"], s["uncertainty"], s["grouping"],
                        "n/a" if s["brier_skill"] is None
                        else "%.4f" % s["brier_skill"]))
    return "\n".join(L) + "\n"


def to_json_dict(head, srows, gates, findings, title):
    t = head["ex"]
    return {"schema": SCHEMA, "version": VERSION, "title": title,
            "binning": head["binning"], "bins_requested":
            head["bins_requested"],
            "n_items": head["n_items"], "n_bins": head["n_bins"],
            "event_rate": head["event_rate"],
            "brier": head["brier"], "reliability": head["reliability"],
            "resolution": head["resolution"], "uncertainty":
            head["uncertainty"],
            "grouping_residual": head["grouping"], "spread": head["spread"],
            "cross": head["cross"], "brier_skill": head["brier_skill"],
            "ece": head["ece"], "mce": head["mce"],
            "identity_residual": head["identity_residual"],
            "identity": "brier = reliability - resolution + uncertainty + "
                        "grouping_residual",
            "exact_terms": {k: str(t[k]) for k in _TERM_FIELDS},
            "bins": head["bins"], "slices": srows,
            "gates": {"failures": gates}, "audit": {"findings": findings},
            "sources": [
                "Murphy 1973, Mon. Wea. Rev. 101: binary decomposition",
                "Brocker 2009, QJ.2985, doi:10.1002/qj.2985: grouping term",
                "Siegert 2013, arxiv:1303.6182, doi:10.1002/qj.2228: "
                "sampling variance of the terms",
                "Ferraro 2007, doi:10.1175/2007WAF2007049.1: BS/BSS "
                "confidence intervals"]}


# -------------------------------------------------------------------- svg

def build_svg(head, title):
    """Standalone accessibility-checked reliability diagram plus a Murphy
    term bar. Direct labels and shapes, never colour alone."""
    w, h = 780, 560
    x0, y0, pw, ph = 74, 52, 620, 290
    t = sax.escape(title)
    desc = ("%d items in %d non-empty %s bins. Brier score %.6f equals "
            "reliability %.6f minus resolution %.6f plus uncertainty %.6f "
            "plus grouping residual %+.6f. Event rate %.6f, ECE %.6f, "
            "MCE %.6f, Brier skill %s. Each marker is one bin plotted at "
            "its mean forecast probability against its observed frequency, "
            "with a Wilson 95 percent whisker on the observed frequency."
            % (head["n_items"], head["n_bins"], head["binning"],
               head["brier"], head["reliability"], head["resolution"],
               head["uncertainty"], head["grouping"], head["event_rate"],
               head["ece"], head["mce"],
               "undefined" if head["brier_skill"] is None
               else "%.6f" % head["brier_skill"]))
    s = ['<?xml version="1.0" encoding="UTF-8"?>',
         '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" '
         'viewBox="0 0 %d %d" role="img" aria-labelledby="ttl dsc" '
         'font-family="ui-sans-serif,system-ui,sans-serif">' % (w, h, w, h),
         '<rect width="%d" height="%d" fill="#101418"/>' % (w, h),
         '<title id="ttl">%s</title>' % t,
         '<desc id="dsc">%s</desc>' % sax.escape(desc),
         '<text x="%d" y="30" fill="#e8edf2" font-size="17" '
         'font-weight="600">%s</text>' % (x0, t)]
    for i in range(5):
        v = i / 4
        gx, gy = x0 + v * pw, y0 + (1 - v) * ph
        s.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" '
                 'stroke="#2b333c"/>' % (gx, y0, gx, y0 + ph))
        s.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" '
                 'stroke="#2b333c"/>' % (x0, gy, x0 + pw, gy))
        s.append('<text x="%.1f" y="%.1f" fill="#7d8794" font-size="11" '
                 'text-anchor="middle">%d%%</text>'
                 % (gx, y0 + ph + 17, i * 25))
        s.append('<text x="%.1f" y="%.1f" fill="#7d8794" font-size="11" '
                 'text-anchor="end">%d%%</text>'
                 % (x0 - 9, gy + 4, i * 25))
    s.append('<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="#5ec8a0" '
             'stroke-width="1.5" stroke-dasharray="5 4"/>'
             % (x0, y0 + ph, x0 + pw, y0))
    s.append('<text x="%d" y="%d" fill="#5ec8a0" font-size="11">perfect '
             'calibration (diagonal)</text>' % (x0 + pw - 176, y0 + 15))
    for r in head["bins"]:
        if not r["n"]:
            continue
        px, py = x0 + r["p_mean"] * pw, y0 + (1 - r["o_freq"]) * ph
        lo, hi = y0 + (1 - r["ci_low"]) * ph, y0 + (1 - r["ci_high"]) * ph
        rad = 3.5 + min(7.0, math.sqrt(r["n"]) * 0.8)
        tip = ("bin %d  n=%d  mean p=%.4f  observed=%.4f  gap=%+.4f  "
               "Wilson %.4f-%.4f" % (r["bin"], r["n"], r["p_mean"],
                                     r["o_freq"], r["gap"], r["ci_low"],
                                     r["ci_high"]))
        s.append('<g data-bin="%d">' % r["bin"])
        s.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" '
                 'stroke="#f0b429" stroke-width="1.5"/>' % (px, lo, px, hi))
        s.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" '
                 'stroke="%s" stroke-width="1.5" stroke-dasharray="2 3"/>'
                 % (px, py, px, y0 + (1 - r["p_mean"]) * ph,
                    "#e57373" if r["gap"] < 0 else "#64b5f6"))
        s.append('<circle cx="%.1f" cy="%.1f" r="%.1f" fill="#f0b429" '
                 'stroke="#101418" stroke-width="1"><title>%s</title>'
                 '</circle>' % (px, py, rad, sax.escape(tip)))
        s.append('</g>')
    s.append('<text x="%d" y="%d" fill="#7d8794" font-size="12" '
             'text-anchor="middle">forecast probability</text>'
             % (x0 + pw / 2, y0 + ph + 38))
    s.append('<text x="20" y="%d" fill="#7d8794" font-size="12" '
             'transform="rotate(-90 20 %d)" text-anchor="middle">observed '
             'frequency</text>' % (y0 + ph / 2, y0 + ph / 2))
    s.append('<text x="%d" y="%d" fill="#e57373" font-size="11">gap below '
             'diagonal = overconfident</text>' % (x0, y0 + ph + 58))
    s.append('<text x="%d" y="%d" fill="#64b5f6" font-size="11">gap above '
             'diagonal = underconfident</text>' % (x0 + 250, y0 + ph + 58))
    s.append('<text x="%d" y="%d" fill="#7d8794" font-size="11">marker area '
             '= bin n; whisker = Wilson 95%%</text>' % (x0 + 520, y0 + ph + 58))
    by = y0 + ph + 84
    s.append('<text x="%d" y="%d" fill="#e8edf2" font-size="13" '
             'font-weight="600">Murphy terms (BS = REL - RES + UNC + R)'
             '</text>' % (x0, by))
    scale = pw / max(head["uncertainty"], head["brier"], 0.25)
    rows = (("Brier", head["brier"], "#e8edf2", "square"),
            ("reliability", head["reliability"], "#e57373", "square"),
            ("resolution", head["resolution"], "#5ec8a0", "square"),
            ("uncertainty", head["uncertainty"], "#7d8794", "square"),
            ("grouping", head["grouping"], "#f0b429", "diamond"))
    for i, (label, val, color, shape) in enumerate(rows):
        ry = by + 20 + i * 24
        bw = abs(val) * scale
        s.append('<rect x="%d" y="%d" width="%.1f" height="12" fill="%s" '
                 'opacity="0.85"/>' % (x0 + 150, ry, max(bw, 0.0), color))
        s.append('<text x="%d" y="%d" fill="%s" font-size="11">%s</text>'
                 % (x0, ry + 10, color, label))
        s.append('<text x="%.1f" y="%d" fill="#e8edf2" font-size="11">'
                 '%s%.6f</text>'
                 % (x0 + 156 + bw, ry + 10,
                    "R sign: " if shape == "diamond" else "", val))
    return "\n".join(s) + "\n</svg>\n"


# --------------------------------------------------------------- generator

def generate_rows(n, seed):
    """Deterministic synthetic census: a well-calibrated model with a
    genuine but imperfect discrimination signal, plus a mis-calibrated
    slice, so REL > 0, RES > 0 and R != 0 are all exercised."""
    rng = random.Random(seed)
    rows = []
    for i in range(n):
        hard = i % 5 == 4
        truth = rng.random() < (0.28 if hard else 0.62)
        drift = rng.uniform(-0.22, 0.22) if hard else rng.uniform(-0.07, 0.05)
        p = min(1.0, max(0.0, (0.72 if truth else 0.24) + drift
                         + rng.uniform(-0.06, 0.06)))
        rows.append({"item_id": "g%04d" % i, "p": round(p, 4),
                     "outcome": int(truth),
                     "slice": "hard" if hard else "core"})
    return rows


# -------------------------------------------------------------------- main

def build_parser():
    ap = argparse.ArgumentParser(
        prog="brier_decomp_cli.py",
        description="Murphy Brier score decomposition (reliability / "
                    "resolution / uncertainty / grouping) with an SVG "
                    "reliability diagram.")
    ap.add_argument("input", nargs="?", default="-",
                    help="JSONL / JSON rows, or - for stdin")
    ap.add_argument("--bins", type=int, default=DEFAULT_BINS,
                    help="bin count (default %d)" % DEFAULT_BINS)
    ap.add_argument("--binning", default="equal_width", choices=BINNINGS)
    ap.add_argument("--by", default="slice", choices=("slice", "class", "-"),
                    help="slicing key (default slice; - disables)")
    ap.add_argument("--max-brier", type=float, metavar="F",
                    help="fail if Brier > F")
    ap.add_argument("--max-rel", type=float, metavar="F",
                    help="fail if reliability > F")
    ap.add_argument("--min-res", type=float, metavar="F",
                    help="fail if resolution < F")
    ap.add_argument("--min-bss", type=float, metavar="F",
                    help="fail if Brier skill < F")
    ap.add_argument("--max-grouping", type=float, metavar="F",
                    help="fail if |grouping residual| > F")
    ap.add_argument("--max-ece", type=float, metavar="F",
                    help="fail if ECE > F")
    ap.add_argument("--svg", metavar="PATH", help="write an SVG report")
    ap.add_argument("--markdown", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--quiet", action="store_true", help="suppress report")
    ap.add_argument("--check", action="store_true", help="run the dual audit")
    ap.add_argument("--generate", type=int, metavar="N",
                    help="synthesize N rows instead of reading input")
    ap.add_argument("--seed", type=int, default=DEFAULT_SEED)
    ap.add_argument("--title", help="report title")
    ap.add_argument("--version", action="store_true")
    return ap


def run(args):
    """-> (exit code, stdout text). Separated from main() for tests."""
    if args.version:
        text = json.dumps({"schema": SCHEMA, "version": VERSION,
                           "seed": DEFAULT_SEED}) + "\n"
        sys.stdout.write(text)
        return 0, text
    if args.bins < 1:
        raise InputError("--bins must be >= 1, got %d" % args.bins)
    if args.generate is not None:
        if args.generate < 1:
            raise InputError("--generate needs N >= 1, got %d" % args.generate)
        rows = generate_rows(args.generate, args.seed)
    else:
        rows = parse_rows(_read_text(args.input))
    items = ingest(rows)
    if not items:
        sys.stderr.write("brier_decomp: no scoreable rows\n")
        return 3, ""
    title = args.title or "Brier score decomposition"
    head, bres, srows = score(items, args.binning, args.bins, args.by)
    out = []
    findings = []
    if args.check:
        findings = audit_identity(head, items) + audit_wilson(head)
    gates = evaluate_gates(args, head)
    if not args.quiet and not args.json:
        out.append(render_markdown(head, srows, title) if args.markdown
                   else render_text(head, srows, title))
    if args.svg:
        svg = build_svg(head, title)
        if args.check:
            findings.extend(audit_svg(svg, head))
        with open(args.svg, "w", encoding="utf-8") as fh:
            fh.write(svg)
        sys.stderr.write("svg: %s\n" % args.svg)
    if args.json:
        out.append(json.dumps(to_json_dict(head, srows, gates, findings,
                                           title),
                              indent=2, allow_nan=False) + "\n")
    if findings:
        out.append("AUDIT FAILED\n")
        for f in findings:
            out.append("  - %s\n" % f)
        sys.stdout.write("".join(out))
        return 2, "".join(out)
    if gates:
        out.append("GATE FAILED\n")
        for g in gates:
            out.append("  - %s\n" % g)
        sys.stdout.write("".join(out))
        return 1, "".join(out)
    text = "".join(out)
    sys.stdout.write(text)
    return 0, text


def main(argv=None) -> int:
    """Exit-code wrapper: run() reports, main() decides. L10."""
    try:
        code, _ = run(build_parser().parse_args(argv))
        return code
    except InputError as exc:
        sys.stderr.write("input error: %s\n" % exc)
        return 2
    except OSError as exc:
        sys.stderr.write("io error: %s\n" % exc)
        return 2


if __name__ == "__main__":
    sys.exit(main())
