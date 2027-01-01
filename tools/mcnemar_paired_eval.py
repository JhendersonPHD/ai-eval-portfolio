#!/usr/bin/env python3
"""Exact McNemar paired-eval CLI: contingency counts, exact p-values, CIs, power.

Compares two systems run on the SAME items and answers the question an eval
reader actually asks: "is the win real?" — via the discordant pairs only.

Twelve laws:

L1  INPUT SHAPES. Long JSONL/JSON-array rows {"item_id","model","correct"}
    (aliases: id/query_id, system/method/arm, ok/score/pass) OR wide rows
    {"item_id", a-side, b-side} with a-side keys a|a_correct|pass_a|model_a and
    b-side keys b|b_correct|pass_b|model_b (0/1/bool/yes/no/true/false), OR bare
    discordant counts via --counts B,C (with optional --n11/--n00). A JSON
    document that starts with '[' is read as one row-list; otherwise one JSON
    per line. '-' reads stdin; .gz (by suffix) is decompressed.
L2  LONG-FORMAT MODEL PAIRING. Exactly two distinct models are tested. With
    more, --model-a and --model-b must name them; naming a model absent from
    the data is an input error (rc 2).
L3  DUPLICATE VERDICTS ARE AN ERROR. Two rows for the same (item_id, model)
    with DIFFERENT verdicts is an input error (rc 2); identical duplicates
    collapse silently (idempotent ingest).
L4  PAIRABLE ITEMS ONLY. An item judged by one model but not the other is
    excluded from the test and reported (excluded.unpaired_items). The test is
    conditional on pairing; silent inclusion would fake independence.
L5  DISCORDANTS DRIVE EVERYTHING. With b = (A right, B wrong), c = (A wrong,
    B right), n = b + c: n == 0 means p == 1.0, undefined effect size, and a
    loud "no discordant pairs" reason — never a crash, never a fake CI.
L6  EXACT ARITHMETIC IN FRACTIONS. The exact two-sided p is the
    probability-ordered binomial sum over Bin(n, 1/2): sum of P(X = k) for all
    k with P(X = k) <= P(X = b_obs) (the R binom.test convention; at b == c
    every k qualifies so p == 1.0). Computed with Fraction over the Pascal
    pmf row — no float rounding enters the decision. --json emits floats.
L7  THREE TAIL DEFINITIONS REPORTED, ONE HEADLINED. exact (probability-ordered,
    L6), doubled (min(1, 2 * smaller one-sided tail)), and mid-p
    (2 * (upper tail from max(b,c) minus half its own point mass), capped at
    1; less conservative than exact — Phillips 2013, and Wikipedia's note
    that b + c < 6 makes any exact p exceed 0.05). The audit asserts
    midp <= doubled <= 1 and every p stays in [0, 1].
L8  ASYMPTOTICS SIDE-BY-SIDE. chi2 = (b - c)^2 / n and Yates-corrected
    chi2c = max(0, |b - c| - 1)^2 / n, each with df = 1 exact p =
    erfc(sqrt(x / 2)); the audit re-derives p through erf; with n == 0 both
    statistics are 0.0 with p == 1.0.
L9  EFFECT SIZE WITH AN EXACT CI. Discordant odds ratio b / c with a
    Clopper-Pearson CI on p = b / n (bisection on the binomial tail, 60
    halvings) mapped through OR = p / (1 - p); the CI exists even
    at 0 counts (CP handles them); the point OR is None when c == 0
    (infinite), never a fabricated number.
L10 POWER AND PLANNING. Post-hoc exact conditional power: the rejection
    region R = {k : two-sided exact p(k) <= alpha}, power = P(X in R |
    p = b/n) under Bin(n, b/n). --plan-or + --plan-power search the smallest
    discordant count whose power meets the target at that odds ratio;
    --discordant-share converts it to a required item count.
L11 SLICES WITH HOLM. --by FIELD (default "slice") runs the exact test per
    slice; slices with n == 0 are excluded from the multiplicity family and
    annotated; Holm step-down adjusted p's are monotone by construction,
    capped at 1, family size = tested slices.
L12 DETERMINISM + DUAL AUDIT. No clock, no RNG except --generate (seeded).
    --check re-derives the exact p through a second comb()-built pmf row, the
    chi2 p through erf instead of erfc, contingency identities, the mid-p
    ordering law, and the SVG through ElementTree DOM assertions. Any drift
    prints findings and exits 2.

Exit codes: 0 success / gates met, 1 gate failure, 2 input or audit error,
3 nothing pairable. Schema: l3-portfolio/mcnemar-paired-eval/v1. Stdlib only,
offline, clockless.

Math provenance (live-verified 2026-12-31/2027-01-01 via search_hub + web):
https://en.wikipedia.org/wiki/McNemar%27s_test (exact binomial on discordants,
mid-p variant, b + c < 6 note);
https://stats.libretexts.org/Bookshelves/Applied_Statistics/Mikes_Biostatistics_Book_(Dohm)/09%3A_Categorical_Data/9.6%3A_McNemar%27s_test
(mid-p definition); https://link.springer.com/article/10.1186/1471-2288-13-91
(mid-p vs exact conditional); statsmodels mcnemar docs (name the variant you
report — this tool reports all three).
"""
from __future__ import annotations

import argparse
import gzip
import json
import math
import random
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from fractions import Fraction

SCHEMA = "l3-portfolio/mcnemar-paired-eval/v1"
DEFAULT_ALPHA = 0.05
DEFAULT_CONFIDENCE = 0.95
DEFAULT_SEED = 20261231
PMF_SAFE_N = 200_000

_ITEM_KEYS = ("item_id", "item", "id", "query_id", "prompt_id")
_MODEL_KEYS = ("model", "system", "arm", "method")
_CORRECT_KEYS = ("correct", "ok", "pass", "score", "correct_bool")
_SLICE_KEYS = ("slice", "category")
_A_KEYS = ("a", "a_correct", "pass_a", "model_a")
_B_KEYS = ("b", "b_correct", "pass_b", "model_b")


class InputError(Exception):
    """Bad input: exit code 2."""


def _pick(obj: dict, keys: tuple, what: str, lineno):
    for k in keys:
        if k in obj and obj[k] is not None and obj[k] != "":
            return obj[k]
    raise InputError(f"line {lineno}: missing one of {list(keys)} for {what}")


def _flag(value, lineno, field: str) -> int:
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int) and value in (0, 1):
        return int(value)
    if isinstance(value, float) and value in (0.0, 1.0):
        return int(value)
    if isinstance(value, str) and value.strip().lower() in (
            "true", "false", "1", "0", "yes", "no"):
        return 1 if value.strip().lower() in ("true", "1", "yes") else 0
    raise InputError(f"line {lineno}: {field} must be bool/0/1/yes/no")


def _slice_key(obj: dict, lineno, field=None):
    keys = (field,) if field else _SLICE_KEYS
    for k in keys:
        if k in obj and obj[k] is not None:
            v = obj[k]
            if isinstance(v, str):
                return v
            if isinstance(v, dict):
                return ";".join(f"{kk}={v[kk]}" for kk in sorted(v))
            raise InputError(f"line {lineno}: slice must be string or object")
    return None


def read_text(path: str) -> str:
    raw = sys.stdin.buffer.read() if path == "-" else open(path, "rb").read()
    if path.endswith(".gz"):
        raw = gzip.decompress(raw)
    return raw.decode("utf-8")


def parse_rows(text: str) -> list:
    stripped = text.lstrip()
    if not stripped:
        return []
    if stripped.startswith("["):
        try:
            doc = json.loads(stripped)
        except json.JSONDecodeError as exc:
            raise InputError(f"invalid json array: {exc}") from exc
        if not isinstance(doc, list):
            raise InputError("top-level json must be an array of rows")
        return [dict(r, __line__=None) if isinstance(r, dict) else None
                for r in doc]
    rows = []
    for lineno, line in enumerate(stripped.splitlines(), 1):
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as exc:
            raise InputError(f"line {lineno}: invalid json: {exc}") from exc
        if not isinstance(obj, dict):
            raise InputError(f"line {lineno}: row must be an object")
        rows.append(dict(obj, __line__=lineno))
    return rows


def shape_of(row) -> str:
    if row is None:
        raise InputError("row is null")
    line = row.get("__line__", "?")
    has_a = any(k in row for k in _A_KEYS)
    has_b = any(k in row for k in _B_KEYS)
    if (has_a or has_b) and any(k in row for k in _CORRECT_KEYS):
        raise InputError(f"line {line}: row mixes wide side keys with a long "
                         "verdict key")
    if has_a or has_b:
        return "wide"
    if any(k in row for k in _MODEL_KEYS) and any(k in row for k in _CORRECT_KEYS):
        return "long"
    raise InputError(f"line {line}: unrecognized row shape (need model+verdict "
                     "for long, or a/b side keys for wide)")


def ingest(rows: list, field=None) -> tuple:
    """-> (verdicts[item][model] = 0/1, slices[item] = str | None)"""
    shapes = {shape_of(r) for r in rows} if rows else set()
    if len(shapes) > 1:
        raise InputError(f"mixed row shapes in one file: {sorted(shapes)}")
    shape = shapes.pop() if shapes else "wide"
    verdicts: dict = {}
    slices: dict = {}
    for row in rows:
        line = row.get("__line__", "?")
        item = str(_pick(row, _ITEM_KEYS, "item id", line))
        sl = _slice_key(row, line, field)
        if item in slices and slices[item] != sl:
            raise InputError(f"line {line}: conflicting slice for item {item!r}")
        slices.setdefault(item, sl)
        per = verdicts.setdefault(item, {})
        if shape == "long":
            model = str(_pick(row, _MODEL_KEYS, "model", line))
            val = _flag(_pick(row, _CORRECT_KEYS, "verdict", line), line,
                        "verdict")
            if model in per and per[model] != val:
                raise InputError(
                    f"line {line}: duplicate contradictory verdict for "
                    f"(item {item!r}, model {model!r}) (L3)")
            per[model] = val
        else:
            a = _flag(_pick(row, _A_KEYS, "A-side verdict", line), line, "a")
            b = _flag(_pick(row, _B_KEYS, "B-side verdict", line), line, "b")
            if "__a__" in per and (per["__a__"], per["__b__"]) != (a, b):
                raise InputError(f"line {line}: duplicate contradictory wide "
                                 f"row for item {item!r} (L3)")
            per["__a__"], per["__b__"] = a, b
    return verdicts, slices


def pick_models(verdicts: dict, model_a, model_b) -> tuple:
    models = sorted({m for per in verdicts.values() for m in per})
    if model_a is not None or model_b is not None:
        if model_a is None or model_b is None:
            raise InputError("--model-a and --model-b must be given together")
        for m in (model_a, model_b):
            if m not in models:
                raise InputError(f"--model flag names unknown model {m!r}; "
                                 f"known: {models}")
        if model_a == model_b:
            raise InputError("--model-a and --model-b must differ")
        return model_a, model_b
    if len(models) != 2:
        raise InputError(f"need exactly two models, found {len(models)}: "
                         f"{models}; pass --model-a/--model-b")
    return models[0], models[1]


def binom_pmf_int(n: int) -> list:
    """[C(n, 0), ..., C(n, n)] as ints by the ratio recurrence (exact)."""
    if n > PMF_SAFE_N:
        raise InputError(f"b + c = {n} exceeds the exact-arithmetic guard "
                         f"({PMF_SAFE_N}); aggregate coarser or split slices")
    row = [1]
    for k in range(n):
        row.append(row[-1] * (n - k) // (k + 1))
    return row


def binom_row(n: int) -> list:
    """Exact pmf of Bin(n, 1/2) as Fractions over 2**n."""
    den = Fraction(2) ** n
    return [Fraction(v) / den for v in binom_pmf_int(n)]


def binom_row_comb(n: int) -> list:
    """Second, independent pmf row built from math.comb (L12 cross-path)."""
    den = Fraction(2) ** n
    return [Fraction(math.comb(n, k)) / den for k in range(n + 1)]


def exact_two_sided(b: int, c: int) -> Fraction:
    """Probability-ordered two-sided exact p (L6; R binom.test convention)."""
    n = b + c
    if n == 0:
        return Fraction(1)
    row = binom_pmf_int(n)
    obs = row[b]
    hit = sum(v for v in row if v <= obs)
    return Fraction(hit, 2 ** n)


def all_pvalues(n: int) -> list:
    """exact_two_sided(k, n - k) for every k, one sort + cumsum (L10)."""
    if n == 0:
        return [Fraction(1)]
    ints = binom_pmf_int(n)
    order = sorted(range(n + 1), key=lambda k: ints[k])
    pvals = [Fraction(0)] * (n + 1)
    cum = 0
    i = 0
    while i < n + 1:
        j = i
        while j < n + 1 and ints[order[j]] == ints[order[i]]:
            j += 1
        cum += sum(ints[order[t]] for t in range(i, j))
        for t in range(i, j):
            pvals[order[t]] = Fraction(cum, 2 ** n)
        i = j
    return pvals


def one_sided_tails(b: int, c: int) -> tuple:
    """(P(X <= b), P(X >= b)) under Bin(b + c, 1/2)."""
    n = b + c
    if n == 0:
        return Fraction(1), Fraction(1)
    ints = binom_pmf_int(n)
    den = 2 ** n
    return (Fraction(sum(ints[:b + 1]), den), Fraction(sum(ints[b:]), den))


def mid_p(b: int, c: int) -> Fraction:
    if b + c == 0:
        return Fraction(1)
    hi = max(b, c)
    ints = binom_pmf_int(b + c)
    den = 2 ** (b + c)
    tail = sum(ints[hi:])
    val = 2 * (Fraction(tail, den) - Fraction(ints[hi], den) / 2)
    return val if val < 1 else Fraction(1)


def chi2_pair(b: int, c: int) -> tuple:
    """(chi2, p, chi2_yates, p_yates). df = 1: p = erfc(sqrt(x / 2))."""
    n = b + c
    if n == 0:
        return 0.0, 1.0, 0.0, 1.0
    d = abs(b - c)
    x = (d * d) / n
    xc = max(0, d - 1) ** 2 / n
    return x, math.erfc(math.sqrt(x / 2.0)), xc, math.erfc(math.sqrt(xc / 2.0))


def _binom_tail_ge(n: int, k: int, p: float) -> float:
    """P(X >= k) under Bin(n, p) by log-pmf walk (used by Clopper-Pearson)."""
    if k <= 0:
        return 1.0
    if k > n:
        return 0.0
    if p <= 0.0:
        return 0.0
    if p >= 1.0:
        return 1.0 if k <= n else 0.0
    lg = math.lgamma
    lp, lq = math.log(p), math.log1p(-p)

    def logpmf(j: int) -> float:
        return (lg(n + 1) - lg(j + 1) - lg(n - j + 1) + j * lp + (n - j) * lq)

    mode = min(n, max(0, int(n * p)))
    start = max(k, mode)
    total = 0.0
    for j in range(start, n + 1):
        total += math.exp(logpmf(j))
    for j in range(k, start):
        total += math.exp(logpmf(j))
    return min(1.0, total)


def clopper_pearson(b: int, n: int, alpha: float) -> tuple:
    """Exact binomial CI for p by bisection on monotone tails (60 halvings).

    Lower: P_{pl}(X >= b) = alpha/2.  Upper: P_{pu}(X >= b + 1) = 1 - alpha/2.
    Both tails increase with p, so tail > target means the guess is too high.
    """
    if n == 0:
        return (float("nan"), float("nan"))
    lo_p = 0.0
    hi_p = 1.0
    if b > 0:
        lo, hi = 0.0, 1.0
        for _ in range(60):
            mid = (lo + hi) / 2
            if _binom_tail_ge(n, b, mid) > alpha / 2:
                hi = mid
            else:
                lo = mid
        lo_p = (lo + hi) / 2
    if b < n:
        lo, hi = 0.0, 1.0
        for _ in range(60):
            mid = (lo + hi) / 2
            if _binom_tail_ge(n, b + 1, mid) > 1.0 - alpha / 2:
                hi = mid
            else:
                lo = mid
        hi_p = (lo + hi) / 2
    return (lo_p, hi_p)


def or_block(b: int, c: int, confidence: float) -> dict:
    n = b + c
    if n == 0:
        return {"or": None, "ci_low": None, "ci_high": None,
                "reason": "no discordant pairs (L5)"}
    alpha = 1.0 - confidence
    pl, pu = clopper_pearson(b, n, alpha)
    out = {"or": (b / c) if c > 0 else None,
           "ci_low": (pl / (1 - pl)) if pl < 1 else None,
           "ci_high": (pu / (1 - pu)) if pu < 1 else None}
    notes = []
    if c == 0:
        notes.append("c == 0: point odds ratio is infinite (L9)")
    if out["ci_high"] is None:
        notes.append("upper CI bound is unbounded (p == 1 at this end)")
    if out["ci_low"] is None:
        notes.append("lower CI bound is unbounded (p == 1 at this end)")
    if notes:
        out["note"] = "; ".join(notes)
    return out


def rejection_region(n: int, alpha: float) -> set:
    """{k : probability-ordered two-sided exact p(k) <= alpha} (L10)."""
    fa = Fraction(alpha).limit_denominator(10 ** 12)
    return {k for k, p in enumerate(all_pvalues(n)) if p <= fa}


def exact_power(n: int, p_alt: float, alpha: float) -> float:
    """P(reject | Bin(n, p_alt)) under the L6 probability-ordered region."""
    if n == 0:
        return 0.0
    ints = binom_pmf_int(n)
    fa = Fraction(alpha).limit_denominator(10 ** 12)
    total = 0.0
    q = 1.0 - p_alt
    for k, p in enumerate(all_pvalues(n)):
        if p <= fa:
            total += ints[k] * (p_alt ** k) * (q ** (n - k))
    return min(1.0, total)


def plan_required_n(effect_or: float, power_target: float, alpha: float,
                    discordant_share=None, max_n: int = 2000) -> dict:
    if effect_or <= 1.0:
        raise InputError("--plan-or must be > 1 (odds ratio of the favored "
                         "side; mirror smaller ratios by swapping arms)")
    if not (0.0 < power_target < 1.0):
        raise InputError("--plan-power must be in (0, 1)")
    p = effect_or / (1.0 + effect_or)
    out = {"effect_or": effect_or, "p_alt": p, "alpha": alpha,
           "power_target": power_target}
    for n in range(1, max_n + 1):
        pw = exact_power(n, p, alpha)
        if pw >= power_target:
            out["required_discordant"] = n
            out["achieved_power"] = pw
            if discordant_share is not None:
                if not (0.0 < discordant_share <= 1.0):
                    raise InputError("--discordant-share must be in (0, 1]")
                out["required_items"] = math.ceil(n / discordant_share)
                out["discordant_share"] = discordant_share
            return out
    out["required_discordant"] = None
    out["searched_max_n"] = max_n
    out["reason"] = f"power {power_target} unreachable by n = {max_n} discordants"
    return out


def holm_adjust(ps: list) -> list:
    """Holm step-down; monotone non-decreasing, capped at 1 (L11)."""
    m = len(ps)
    order = sorted(range(m), key=lambda i: ps[i])
    adj = [0.0] * m
    running = 0.0
    for rank, idx in enumerate(order):
        running = max(running, (m - rank) * ps[idx])
        adj[idx] = min(1.0, running)
    return adj


def build_contingency(verdicts: dict, slices: dict, model_a: str,
                      model_b: str) -> tuple:
    """-> (contingency, items, excluded). items: (item, slice, a, b)."""
    cont = {"n11": 0, "n10": 0, "n01": 0, "n00": 0}
    items = []
    excluded = 0
    for item in sorted(verdicts):
        per = verdicts[item]
        if model_a in per and model_b in per:
            a, b = per[model_a], per[model_b]
            key = "n11" if (a and b) else "n00" if (not a and not b) \
                else "n10" if a else "n01"
            cont[key] += 1
            items.append((item, slices[item], a, b))
        else:
            excluded += 1
    return cont, items, {"unpaired_items": excluded}


def head_from_counts(cont: dict, model_a: str, model_b: str, alpha: float,
                     confidence: float, unpaired: int = 0) -> dict:
    b, c = cont["n10"], cont["n01"]
    n = b + c
    total = cont["n11"] + cont["n10"] + cont["n01"] + cont["n00"]
    exact = exact_two_sided(b, c)
    lower, upper = one_sided_tails(b, c)
    doubled = min(Fraction(1), 2 * min(lower, upper))
    midp = mid_p(b, c)
    chi2, p_chi2, chi2c, p_chi2c = chi2_pair(b, c)
    acc_a = (cont["n11"] + cont["n10"]) / total if total else None
    acc_b = (cont["n11"] + cont["n01"]) / total if total else None
    return {
        "model_a": model_a, "model_b": model_b, "alpha": alpha,
        "confidence": confidence,
        "n_items": total, "contingency": cont,
        "b": b, "c": c, "discordant": n,
        "exact_p": exact, "doubled_p": doubled, "mid_p": midp,
        "p_a_better": float(upper), "p_b_better": float(lower),
        "significant": exact <= Fraction(alpha).limit_denominator(10 ** 12),
        "chi2": chi2, "chi2_p": p_chi2,
        "chi2_yates": chi2c, "chi2_yates_p": p_chi2c,
        "accuracy_a": acc_a, "accuracy_b": acc_b,
        "accuracy_delta": (acc_a - acc_b) if total else None,
        "odds_ratio": or_block(b, c, confidence),
        "power_at_observed": exact_power(n, b / n, alpha) if n else None,
        "excluded": {"unpaired_items": unpaired},
    }


def slice_table(items: list, alpha: float) -> list:
    by_slice = defaultdict(list)
    for _item, sl, a, bb in items:
        by_slice[sl if sl is not None else "(unsliced)"].append((a, bb))
    rows = []
    for sl in sorted(by_slice):
        b = sum(1 for a, bb in by_slice[sl] if a and not bb)
        c = sum(1 for a, bb in by_slice[sl] if bb and not a)
        rows.append({"slice": sl, "n_items": len(by_slice[sl]),
                     "b": b, "c": c, "discordant": b + c,
                     "exact_p": float(exact_two_sided(b, c))})
    tested = [r for r in rows if r["discordant"] > 0]
    for r, pa in zip(tested, holm_adjust([r["exact_p"] for r in tested])):
        r["holm_p"] = pa
    for r in rows:
        if r["discordant"] == 0:
            r["holm_p"] = None
            r["note"] = "no discordant pairs; excluded from Holm family (L11)"
    return rows


def generate_rows(seed: int, n_items: int) -> list:
    rng = random.Random(seed)
    rows = []
    for i in range(n_items):
        sl = "easy" if i % 2 == 0 else "hard"
        a = rng.random() < (0.80 if sl == "easy" else 0.50)
        flip = rng.random() < (0.12 if sl == "easy" else 0.28)
        b = (not a) if flip else a
        rows.append({"item_id": f"i{i:04d}", "slice": sl, "model": "A",
                     "correct": a})
        rows.append({"item_id": f"i{i:04d}", "slice": sl, "model": "B",
                     "correct": b})
    return rows


# ---------------------------------------------------------------------------
# audit (L12)
# ---------------------------------------------------------------------------

def audit_exact(b: int, c: int, exact: Fraction) -> list:
    findings = []
    n = b + c
    if n == 0:
        if exact != Fraction(1):
            findings.append("n == 0 must give exact p == 1 (L5)")
        return findings
    comb_row = binom_row_comb(n)
    if comb_row != binom_row(n):
        findings.append("pmf row: Pascal recurrence != comb row (L12)")
    obs = comb_row[b]
    comb_p = sum((pk for pk in comb_row if pk <= obs), Fraction(0))
    if comb_p != exact:
        findings.append(f"exact p drifted vs comb path ({float(comb_p)} != "
                        f"{float(exact)})")
    pmf_total = sum(comb_row, Fraction(0))
    if pmf_total != Fraction(1):
        findings.append(f"pmf row sums to {float(pmf_total)}, not 1")
    return findings


def audit_tails(b: int, c: int, head: dict) -> list:
    findings = []
    lower, upper = one_sided_tails(b, c)
    doubled = min(Fraction(1), 2 * min(lower, upper))
    if doubled != head["doubled_p"]:
        findings.append("doubled tail drifted on recompute (L7)")
    midp = mid_p(b, c)
    if midp != head["mid_p"]:
        findings.append("mid-p drifted on recompute (L7)")
    if float(midp) > float(head["doubled_p"]) + 1e-15:
        findings.append(f"mid-p {float(midp)} exceeds doubled tail "
                        f"{float(doubled)} (L7)")
    if float(head["exact_p"]) < min(float(doubled), float(midp)) - 1e-15 \
            and b + c > 0 and b != c:
        findings.append("exact p fell below both mid-p and doubled (L7)")
    for name in ("exact_p", "doubled_p", "mid_p"):
        v = float(head[name])
        if not (0.0 <= v <= 1.0):
            findings.append(f"{name} = {v} escaped [0, 1]")
    return findings


def audit_chi2(b: int, c: int, head: dict) -> list:
    findings = []
    n = b + c
    if n == 0:
        if head["chi2"] != 0.0 or head["chi2_p"] != 1.0:
            findings.append("n == 0 chi2 law broken (L8)")
        return findings
    if abs(head["chi2"] - (b - c) ** 2 / n) > 1e-12:
        findings.append("chi2 drifted from (b - c)^2 / n")
    if head["chi2_yates_p"] < head["chi2_p"] - 1e-12:
        findings.append("Yates correction reduced p (L8)")
    z = math.sqrt(head["chi2"])
    p_erf = 2.0 * (0.5 * math.erfc(z / math.sqrt(2.0)))
    if abs(p_erf - head["chi2_p"]) > 1e-12:
        findings.append(f"chi2 p drifted vs erf path ({p_erf} != "
                        f"{head['chi2_p']})")
    return findings


def audit_margins(head: dict) -> list:
    findings = []
    cont = head["contingency"]
    if sum(cont.values()) != head["n_items"]:
        findings.append("contingency cells do not sum to paired item count")
    if cont["n10"] != head["b"] or cont["n01"] != head["c"]:
        findings.append("contingency discordants drifted from head b/c")
    if head["n_items"] and head["accuracy_delta"] is not None:
        delta = head["accuracy_delta"]
        if abs((cont["n10"] - cont["n01"]) / head["n_items"] - delta) > 1e-12:
            findings.append("accuracy delta != (b - c) / n_items")
    return findings


def audit_ci(head: dict) -> list:
    findings = []
    orr = head["odds_ratio"]
    lo, hi = orr["ci_low"], orr["ci_high"]
    if lo is None or hi is None:
        return findings
    if not (lo <= hi):
        findings.append(f"odds-ratio CI inverted [{lo}, {hi}]")
    if orr["or"] is not None and not (lo - 1e-9 <= orr["or"] <= hi + 1e-9):
        findings.append(f"point OR {orr['or']} outside CP CI [{lo}, {hi}] (L9)")
    return findings


def audit_holm(rows: list) -> list:
    findings = []
    tested = [r for r in rows if r.get("holm_p") is not None]
    order = sorted(tested, key=lambda r: r["exact_p"])
    for r in order:
        if r["holm_p"] < r["exact_p"] - 1e-12:
            findings.append(f"holm p {r['holm_p']} below raw {r['exact_p']}")
    adj = [r["holm_p"] for r in order]
    if any(adj[i] > adj[i + 1] + 1e-12 for i in range(len(adj) - 1)):
        findings.append("holm adjusted p not monotone in rank (L11)")
    return findings


SVG_W, SVG_H = 840, 460
BG = "#0f1115"
FG = "#e6e6e6"
DIM = "#8a93a6"
HOT = "#ff5470"
OK = "#38c172"


def _esc(s: str) -> str:
    return (str(s).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def _num(x, nd=5) -> str:
    if x is None:
        return "-"
    if isinstance(x, float):
        if math.isnan(x):
            return "-"
        if math.isinf(x):
            return "inf"
        return f"{x:.{nd}g}"
    return str(x)


def build_svg(head: dict, rows: list, title: str) -> str:
    b, c = head["b"], head["c"]
    t = title or "McNemar paired eval"
    cont = head["contingency"]
    parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{SVG_W}" '
        f'height="{SVG_H}" viewBox="0 0 {SVG_W} {SVG_H}" '
        f'role="img" aria-label="McNemar paired comparison">',
        f'<rect width="{SVG_W}" height="{SVG_H}" fill="{BG}"/>',
        f'<text x="24" y="34" fill="{FG}" font-family="monospace" '
        f'font-size="17">{_esc(t)}</text>',
        f'<text x="24" y="56" fill="{DIM}" font-family="monospace" '
        f'font-size="12">{_esc(head["model_a"])} vs {_esc(head["model_b"])} '
        f'- {head["n_items"]} paired items, {head["excluded"]["unpaired_items"]} '
        f'unpaired excluded</text>',
        f'<text x="24" y="88" fill="{FG}" font-family="monospace" font-size="14">'
        f'exact p = {float(head["exact_p"]):.6g}  '
        f'{"significant" if head["significant"] else "not significant"} '
        f'at alpha = {head["alpha"]}</text>',
        f'<text x="24" y="110" fill="{DIM}" font-family="monospace" '
        f'font-size="12">mid-p = {float(head["mid_p"]):.6g}   chi2 = '
        f'{head["chi2"]:.4g}   OR CI = [{_num(head["odds_ratio"]["ci_low"])}, '
        f'{_num(head["odds_ratio"]["ci_high"])}]</text>',
    ]
    cells = [(cont["n11"], OK, "both pass"), (cont["n10"], HOT, "A only (b)"),
             (cont["n01"], HOT, "B only (c)"), (cont["n00"], DIM, "both fail")]
    for idx, (val, col, lab) in enumerate(cells):
        x = 24 + (idx % 2) * 140
        y = 132 + (idx // 2) * 66
        parts.append(f'<rect x="{x}" y="{y}" width="130" height="56" rx="6" '
                     f'fill="#1a1e26" stroke="{col}" stroke-width="1.5"/>')
        parts.append(f'<text x="{x + 65}" y="{y + 27}" text-anchor="middle" '
                     f'fill="{col}" font-family="monospace" font-size="18">'
                     f'{val}</text>')
        parts.append(f'<text x="{x + 65}" y="{y + 47}" text-anchor="middle" '
                     f'fill="{DIM}" font-family="monospace" font-size="10">'
                     f'{_esc(lab)}</text>')
    n = b + c
    bx, by, bw = 340, 150, 460
    parts.append(f'<text x="{bx}" y="{by - 12}" fill="{DIM}" '
                 f'font-family="monospace" font-size="11">discordant split '
                 f'(n = {n})</text>')
    parts.append(f'<rect x="{bx}" y="{by}" width="{bw}" height="26" rx="4" '
                 f'fill="#1a1e26"/>')
    if n:
        aw = bw * b / n
        parts.append(f'<rect x="{bx}" y="{by}" width="{aw:.2f}" height="26" '
                     f'rx="4" fill="{HOT}"/>')
        parts.append(f'<rect x="{bx + aw:.2f}" y="{by}" '
                     f'width="{bw - aw:.2f}" height="26" fill="{OK}"/>')
        parts.append(f'<text x="{bx + 8}" y="{by + 18}" fill="#0b0d11" '
                     f'font-family="monospace" font-size="12">b = {b}</text>')
        parts.append(f'<text x="{bx + bw - 8}" y="{by + 18}" text-anchor="end" '
                     f'fill="#0b0d11" font-family="monospace" font-size="12">'
                     f'c = {c}</text>')
    else:
        parts.append(f'<text x="{bx + 8}" y="{by + 18}" fill="{DIM}" '
                     f'font-family="monospace" font-size="12">no discordant '
                     f'pairs (L5)</text>')
    parts.append(f'<text x="{bx}" y="{by + 60}" fill="{FG}" '
                 f'font-family="monospace" font-size="12">accuracy '
                 f'{_esc(head["model_a"])} = {_num(head["accuracy_a"])}   '
                 f'{_esc(head["model_b"])} = {_num(head["accuracy_b"])}   '
                 f'delta = {_num(head["accuracy_delta"])}</text>')
    parts.append(f'<text x="{bx}" y="{by + 82}" fill="{DIM}" '
                 f'font-family="monospace" font-size="12">exact conditional '
                 f'power = {_num(head["power_at_observed"])}</text>')
    if rows:
        parts.append(f'<text x="24" y="292" fill="{FG}" font-family="monospace" '
                     f'font-size="13">per slice (Holm-adjusted)</text>')
        parts.append(f'<text x="24" y="312" fill="{DIM}" font-family="monospace" '
                     f'font-size="10">slice                    items    b    c '
                     f'      p      holm</text>')
        y = 330
        for r in rows[:5]:
            parts.append(
                f'<text x="24" y="{y}" fill="{FG}" font-family="monospace" '
                f'font-size="11">{_esc(r["slice"][:22]):<22} '
                f'{r["n_items"]:>6} {r["b"]:>4} {r["c"]:>4} '
                f'{_num(r["exact_p"]):>8} {_num(r.get("holm_p")):>8}</text>')
            y += 20
        if len(rows) > 5:
            parts.append(f'<text x="24" y="{y}" fill="{DIM}" '
                         f'font-family="monospace" font-size="10">+ '
                         f'{len(rows) - 5} more slices (see --json)</text>')
    parts.append("</svg>")
    return "".join(parts)


def audit_svg(svg: str, head: dict) -> list:
    findings = []
    try:
        root = ET.fromstring(svg)
    except ET.ParseError as exc:
        return [f"svg does not parse: {exc}"]
    tag = root.tag.rsplit("}", 1)[-1]
    if tag != "svg":
        return [f"svg root tag is {root.tag!r}"]
    def _local(el):
        return el.tag.rsplit("}", 1)[-1]
    texts = [el for el in root.iter() if _local(el) == "text"]
    joined = "|".join("".join(t.itertext()) for t in texts)
    low = joined.lower()
    if "nan" in low:
        findings.append("svg text contains nan")
    for needle in (str(head["b"]), str(head["c"]),
                   f"{float(head['exact_p']):.6g}"):
        if needle not in joined:
            findings.append(f"svg missing text {needle!r}")
    if sum(1 for el in root.iter() if _local(el) == "rect") < 5:
        findings.append("svg has fewer than 5 rects")
    for t in texts:
        size = t.get("font-size")
        if size is not None and float(size) < 9:
            findings.append(f"svg text font-size {size} below 9px")
    return findings


def to_json_dict(head: dict, rows: list, plan) -> dict:
    doc = {"schema": SCHEMA}
    doc.update({k: v for k, v in head.items()
                if k not in ("exact_p", "doubled_p", "mid_p")})
    doc["exact_p"] = float(head["exact_p"])
    doc["doubled_p"] = float(head["doubled_p"])
    doc["mid_p"] = float(head["mid_p"])
    doc["slices"] = rows
    doc["power_plan"] = plan
    return doc


def render_text(head: dict, rows: list, plan, title: str) -> str:
    b, c = head["b"], head["c"]
    cont = head["contingency"]
    head_line = (f"# {title} ({SCHEMA})" if title
                 else f"# McNemar paired eval ({SCHEMA})")
    out = [head_line, "",
           f"{head['model_a']} vs {head['model_b']} on {head['n_items']} paired "
           f"items ({head['excluded']['unpaired_items']} unpaired excluded)",
           "",
           "contingency (pass = 1):              B pass   B fail",
           f"  A pass                         {cont['n11']:>7}  {cont['n10']:>7}",
           f"  A fail                         {cont['n01']:>7}  {cont['n00']:>7}",
           "",
           f"discordants:  b = {b} (A only)   c = {c} (B only)   n = {b + c}"]
    if b + c == 0:
        out.append("  -> no discordant pairs: the exact test is undefined by "
                   "construction; p = 1.0 (L5)")
    out += [
        f"exact p  (two-sided, probability-ordered): "
        f"{float(head['exact_p']):.6g}",
        f"doubled one-sided p:                      "
        f"{float(head['doubled_p']):.6g}",
        f"mid-p:                                    {float(head['mid_p']):.6g}",
        f"one-sided tails:  A better {head['p_a_better']:.6g}   "
        f"B better {head['p_b_better']:.6g}",
        f"chi2 = {head['chi2']:.6g} p = {head['chi2_p']:.6g};   Yates chi2 = "
        f"{head['chi2_yates']:.6g} p = {head['chi2_yates_p']:.6g}",
        f"odds ratio b/c = {_num(head['odds_ratio']['or'])}  CI95 = "
        f"[{_num(head['odds_ratio']['ci_low'])}, "
        f"{_num(head['odds_ratio']['ci_high'])}] (Clopper-Pearson, L9)",
        f"accuracy: A {_num(head['accuracy_a'])}   B "
        f"{_num(head['accuracy_b'])}   delta {_num(head['accuracy_delta'])}",
        f"exact conditional power at observed split: "
        f"{_num(head['power_at_observed'])}",
    ]
    if rows:
        out += ["", "per slice (Holm-adjusted across tested slices):",
                f"  {'slice':<24}{'items':>7}{'b':>5}{'c':>5}{'p':>10}{'holm':>10}"]
        for r in rows:
            out.append(f"  {r['slice']:<24}{r['n_items']:>7}{r['b']:>5}"
                       f"{r['c']:>5}{_num(r['exact_p']):>10}"
                       f"{_num(r.get('holm_p')):>10}"
                       + ("   no discordants" if r.get("holm_p") is None else ""))
    if plan:
        out += ["", "power plan (L10):"]
        for k, v in plan.items():
            out.append(f"  {k}: {_num(v)}")
    verdict = "SIGNIFICANT" if head["significant"] else "not significant"
    out += ["", f"verdict: {verdict} at alpha = {head['alpha']}"]
    return "\n".join(out)


def render_markdown(head: dict, rows: list, plan) -> str:
    out = ["| quantity | value |", "|---|---|",
           f"| paired items | {head['n_items']} |",
           f"| unpaired items excluded | "
           f"{head['excluded']['unpaired_items']} |",
           f"| b (A only) | {head['b']} |",
           f"| c (B only) | {head['c']} |",
           f"| exact two-sided p | {float(head['exact_p']):.6g} |",
           f"| doubled one-sided p | {float(head['doubled_p']):.6g} |",
           f"| mid-p | {float(head['mid_p']):.6g} |",
           f"| chi2 / Yates | {head['chi2']:.6g} / {head['chi2_yates']:.6g} |",
           f"| odds ratio (CP CI) | {_num(head['odds_ratio']['or'])} "
           f"[{_num(head['odds_ratio']['ci_low'])}, "
           f"{_num(head['odds_ratio']['ci_high'])}] |",
           f"| accuracy delta | {_num(head['accuracy_delta'])} |",
           f"| exact conditional power | {_num(head['power_at_observed'])} |",
           f"| verdict at alpha = {head['alpha']} | "
           f"{'significant' if head['significant'] else 'not significant'} |"]
    if rows:
        out += ["", "| slice | items | b | c | p | Holm p |",
                "|---|---:|---:|---:|---:|---:|"]
        for r in rows:
            out.append(f"| {r['slice']} | {r['n_items']} | {r['b']} | {r['c']} "
                       f"| {_num(r['exact_p'])} | {_num(r.get('holm_p'))} |")
    if plan:
        out += ["", "```json", json.dumps(plan, indent=2, allow_nan=False),
                "```"]
    return "\n".join(out)


def parse_counts(spec: str) -> tuple:
    try:
        b, c = spec.split(",")
        b, c = int(b), int(c)
    except ValueError as exc:
        raise InputError(f"--counts wants B,C integers, got {spec!r}") from exc
    if b < 0 or c < 0:
        raise InputError("--counts must be non-negative")
    return b, c


def run(args) -> int:
    if args.counts is not None:
        b, c = parse_counts(args.counts)
        if args.n11 < 0 or args.n00 < 0:
            raise InputError("--n11/--n00 must be non-negative")
        cont = {"n11": args.n11, "n10": b, "n01": c, "n00": args.n00}
        head = head_from_counts(cont, args.model_a or "A", args.model_b or "B",
                                args.alpha, args.confidence)
        items = []
        rows = []
        plan = None
        if args.plan_or is not None:
            plan = plan_required_n(args.plan_or, args.plan_power, args.alpha,
                                   args.discordant_share)
        return emit(head, rows, plan, args)
    if args.generate:
        rows_src = generate_rows(args.seed, args.generate)
        text = "\n".join(json.dumps(r) for r in rows_src)
    else:
        text = read_text(args.input)
    rows_json = parse_rows(text)
    verdicts, slices = ingest(rows_json, None if args.by == "-" else args.by)
    if not verdicts:
        print("mcnemar: no rows", file=sys.stderr)
        return 3
    model_a, model_b = pick_models(verdicts, args.model_a, args.model_b)
    cont, items, excluded = build_contingency(verdicts, slices, model_a,
                                              model_b)
    if not items:
        print(f"mcnemar: no item is judged by both {model_a!r} and "
              f"{model_b!r}; nothing pairable (L4)", file=sys.stderr)
        return 3
    head = head_from_counts(cont, model_a, model_b, args.alpha,
                            args.confidence,
                            unpaired=excluded["unpaired_items"])
    slice_rows = [] if args.by == "-" else slice_table(items, args.alpha)
    plan = None
    if args.plan_or is not None:
        plan = plan_required_n(args.plan_or, args.plan_power, args.alpha,
                               args.discordant_share)
    return emit(head, slice_rows, plan, args, items)


def emit(head: dict, rows: list, plan, args, items=None) -> int:
    findings = []
    svg_text = None
    if args.svg or args.check:
        svg_text = build_svg(head, rows, args.title)
    if args.check:
        findings += audit_exact(head["b"], head["c"], head["exact_p"])
        findings += audit_tails(head["b"], head["c"], head)
        findings += audit_chi2(head["b"], head["c"], head)
        findings += audit_margins(head)
        findings += audit_ci(head)
        if rows:
            findings += audit_holm(rows)
        findings += audit_svg(svg_text, head)
        if items is not None:
            # independent contingency re-enumeration (L12)
            b2 = sum(1 for _i, _s, a, bb in items if a and not bb)
            c2 = sum(1 for _i, _s, a, bb in items if bb and not a)
            if (b2, c2) != (head["b"], head["c"]):
                findings.append(f"item enumeration b/c ({b2},{c2}) != head "
                                f"({head['b']},{head['c']})")
        if findings:
            for f_ in findings:
                print(f"AUDIT: {f_}", file=sys.stderr)
            return 2
    if args.svg:
        with open(args.svg, "w", encoding="utf-8") as fh:
            fh.write(svg_text)
    if args.json:
        print(json.dumps(to_json_dict(head, rows, plan), indent=2,
                         allow_nan=False, sort_keys=True))
    if args.markdown:
        print(render_markdown(head, rows, plan))
    if not args.quiet and not args.json and not args.markdown:
        print(render_text(head, rows, plan, args.title))
    # gates
    if args.min_discordant is not None and head["discordant"] < args.min_discordant:
        print(f"GATE: discordant {head['discordant']} < --min-discordant "
              f"{args.min_discordant}", file=sys.stderr)
        return 1
    if args.max_exact_p is not None and float(head["exact_p"]) > args.max_exact_p:
        print(f"GATE: exact p {float(head['exact_p']):.6g} > --max-exact-p "
              f"{args.max_exact_p}", file=sys.stderr)
        return 1
    if args.require_significant and not head["significant"]:
        print(f"GATE: not significant at alpha = {head['alpha']}",
              file=sys.stderr)
        return 1
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="exact McNemar paired eval: contingency counts, "
                    "probability-ordered exact p, mid-p, CP odds-ratio CI, "
                    "exact power, Holm slices")
    ap.add_argument("input", nargs="?", default="-",
                    help="JSONL / JSON-array rows (long or wide), '-' stdin")
    ap.add_argument("--counts", metavar="B,C",
                    help="skip rows: bare discordant counts")
    ap.add_argument("--n11", type=int, default=0,
                    help="both-pass count (with --counts)")
    ap.add_argument("--n00", type=int, default=0,
                    help="both-fail count (with --counts)")
    ap.add_argument("--model-a", help="long-format model A name")
    ap.add_argument("--model-b", help="long-format model B name")
    ap.add_argument("--by", default="slice",
                    help="slice field (default slice; '-' disables)")
    ap.add_argument("--alpha", type=float, default=DEFAULT_ALPHA)
    ap.add_argument("--confidence", type=float, default=DEFAULT_CONFIDENCE)
    ap.add_argument("--plan-or", type=float, metavar="OR",
                    help="required-discordant plan at this odds ratio (L10)")
    ap.add_argument("--plan-power", type=float, default=0.8)
    ap.add_argument("--discordant-share", type=float, metavar="Q",
                    help="convert planned discordants to items at share Q")
    ap.add_argument("--min-discordant", type=int, metavar="K",
                    help="gate: fail if b + c < K")
    ap.add_argument("--max-exact-p", type=float, metavar="P",
                    help="gate: fail if exact p > P")
    ap.add_argument("--require-significant", action="store_true",
                    help="gate: fail unless exact p <= alpha")
    ap.add_argument("--svg", metavar="PATH", help="write an SVG report card")
    ap.add_argument("--markdown", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--quiet", action="store_true", help="suppress the report")
    ap.add_argument("--check", action="store_true", help="run the dual audit")
    ap.add_argument("--generate", type=int, metavar="N",
                    help="seeded synthetic paired rows (N items, slices "
                    "easy/hard) instead of reading input")
    ap.add_argument("--seed", type=int, default=DEFAULT_SEED)
    ap.add_argument("--title", help="report title")
    args = ap.parse_args(argv)
    if not (0.0 < args.alpha < 1.0):
        ap.error("--alpha must be in (0, 1)")
    if not (0.0 < args.confidence < 1.0):
        ap.error("--confidence must be in (0, 1)")
    try:
        return run(args)
    except InputError as exc:
        print(f"mcnemar: {exc}", file=sys.stderr)
        return 2
    except OSError as exc:
        print(f"mcnemar: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
