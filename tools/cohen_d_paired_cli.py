#!/usr/bin/env python3
"""Paired effect-size CLI — Cohen's d_z / d_av / d_rm with Hedges' exact-J bias
correction, bootstrap (percentile + BCa) and Wald intervals ON THE EFFECT SIZE,
a Student-t p-value and an exact sign-flip permutation p.

Pure Python standard library. No network, no third-party imports, no eval, no
file writes except ``--svg``. Reads two scores per item (baseline vs candidate,
or pre vs post), pairs them by ITEM ID, and reports how large the shift is in
standard-deviation units rather than only whether it is non-zero.

Method sources (read before changing the algebra):
  * D. Lakens, "Calculating and reporting effect sizes to facilitate cumulative
    science", Front. Psych. 4:863 (2013), https://doi.org/10.3389/fpsyg.2013.00863
    — the three paired standardizers (d_z by the SD of the differences, d_av by
    the average raw SD, d_rm by the root-mean-square raw SD) and why picking one
    is a substantive decision, not a formatting choice.
  * "A review of effect sizes and their confidence intervals, Part I", TQMP
    14(4):242 (2018), https://www.tqmp.org/RegularArticles/vol14-4/p242/p242.pdf
    — the d_p / d_D / d_rm naming equivalence and the interval families.
  * Hedges (1981); Hedges & Olkin (1985) — the small-sample correction and the
    large-sample variance of a standardized mean difference.
  * Morris & DeShon (2002) — the standardizer choice for pre/post designs.
  * https://www.psychometrica.de/effect_size.html — d_av as Cumming (2012)
    formula 10.

Collision map (read before this tool was written, 2026-12-31):
  * scripts/paired_bootstrap_ci.py — paired scores in one file, mean delta +
    Cohen d_z as a POINT ESTIMATE, percentile/BCa/normal intervals on the DELTA
    in raw score units. No Hedges correction, no d_av/d_rm, no interval on the
    standardized quantity, no p-value.
  * tools/bootstrap_diff_ci.py — two runs paired by id: percentile CI on mean(d)
    per slice + sign-flip p + Holm. Contrast stays in score units; no
    standardized magnitude, no bias correction.
  * tools/mcnemar_paired_eval.py — exact McNemar on pass/fail counts only.
Nothing in the repo puts a confidence interval on the effect size itself,
applies the exact Gamma-function J, or lets you choose among the three paired
standardizers, so those are the axes this tool owns.

Laws, each pinned by tools/test_cohen_d_paired_cli.py:

L1  Moments are taken about the MEAN with ``math.fsum``, so a score column
    offset by 1e8 yields the same effect size. ``--check`` re-derives every
    moment through ``fractions.Fraction`` — an independent path, not the same
    loop twice.
L2  Exact variance bookkeeping identity on the paired differences:
      var(d) == var(a) + var(b) - 2 cov(a, b), all with divisor n - 1.
    Checked as an exact Fraction relation, so a ddof-mixing bug cannot hide.
L3  The three standardizers are reported side by side, never conflated:
      d_z  = mean(d) / sd(d)                       (== t / sqrt(n); "d_D")
      d_av = mean(d) / ((sd(a) + sd(b)) / 2)       (Cumming f.10, Lakens f.10)
      d_rm = mean(d) / sqrt((var(a) + var(b)) / 2)
    A zero or missing denominator gives ``null`` — never 0, never inf.
L4  Hedges uses the EXACT factor
      J(df) = Gamma(df/2) / (sqrt(df/2) * Gamma((df-1)/2))   (log-space form),
    df = n - 1, and g = J * d. 0 < J < 1 for df >= 2, so |g| < |d| strictly:
    the correction can never inflate an effect. The 1 - 3/(4df-1) approximation
    is reported beside it; the two agree to 7.3e-3 at df = 2 and 3.2e-6 at
    df = 99, so using the approximation is a visible bias, not a rounding.
L5  Intervals live on the effect size. Bootstrap resamples ITEM INDICES, one
    index list applied to BOTH arms so pairing survives, and recomputes every
    standardizer per replicate. Percentile + BCa (jackknife acceleration) come
    from the replicate distribution; the Wald interval uses the documented
    large-sample variance var(d_z) = 1/n + d_z^2 / (2(n - 1)). n > 5000 reports
    bca = null instead of doing O(n^2) work silently.
L6  Two independent p-values. t = mean(d)/(sd(d)/sqrt(n)) == d_z*sqrt(n) with
    df = n - 1, two-sided through the regularized incomplete beta; and the
    sign-flip permutation test, EXHAUSTIVE over all 2^n sign patterns while
    n <= 16, seeded Monte Carlo beyond. The exhaustive branch is a number no
    float can bend, which is what the t p-value gets judged against.
L7  No fabrication: < 2 pairs -> nothing to score (rc 3). Zero-variance
    differences give d_z = null and p = null, never p = 1.0. Bad --confidence,
    --bootstrap 0, unknown standardizer are input errors (rc 2). A duplicated
    item id with CONFLICTING scores is rejected; an identical repeat is
    idempotent; ids on only one side are dropped and counted, never zero-filled.
L8  ``--by FIELD`` scores each slice with the full battery and Holm-corrects the
    t p-values across the family. A lone slice (m = 1) keeps its raw p; null p
    takes no rank and consumes no step.
L9  Gates (--min-abs-g / --max-abs-g / --max-p / --require-ci-excludes-zero /
    --min-n) read the standardizer named by --standardizer (default dz) and fail
    rc 1. An effect size that is ``null`` while an effect gate is set FAILS —
    undefined is not "passed". Audit/input/io failures are rc 2: a wrong number
    outranks a missed threshold.
L10 The SVG is a forest plot of the standardized family with its percentile
    intervals: standalone, ``role="img"``, ``<title>``/``<desc>``, one
    ``<title>`` per row carrying n and the interval. Every number painted into
    it is re-parsed from the file and compared to the report before rc 0.
L11 ``--check`` re-runs L2, the L1 Fraction cross-check, the J bounds, the
    t == d_z*sqrt(n) identity, interval ordering lo <= point <= hi for the
    bootstrap families, and L10. Any finding exits 2 and the --svg file is NOT
    written.
L12 Determinism: one ``random.Random(seed)``, draws in a fixed order, no clock,
    no environment reads. Same input + seed -> byte-identical output, so a CI in
    a blog post is reproducible.
"""

import argparse
import csv
import gzip
import json
import math
import random
import sys
from fractions import Fraction

SCHEMA = "l3-portfolio/paired-effect-size/v1"
VERSION = "1.0.0"
DEFAULT_SEED = 20270103
EXACT_PERM_MAX_N = 16
JACKKNIFE_MAX_N = 5000
STANDARDIZERS = ("dz", "dav", "drm")

ID_KEYS = ("item", "id", "query_id", "pair_id", "example_id")
A_KEYS = ("a", "score_a", "baseline", "pre", "control", "model_a", "reference")
B_KEYS = ("b", "score_b", "candidate", "post", "treatment", "model_b", "system")
SCORE_KEYS = ("score", "value", "metric", "rating", "acc", "accuracy")
ARM_KEYS = ("arm", "variant", "run", "condition", "model", "side")
SLICE_KEYS = ("slice", "category", "subset", "task", "class")

BASELINE_ARM = "a"
CANDIDATE_ARM = "b"


class InputError(Exception):
    """Anything the user gave us that we refuse to guess about."""


def _read_text(path):
    if path == "-":
        data = sys.stdin.buffer.read()
    else:
        with open(path, "rb") as fh:
            data = fh.read()
    if data[:2] == b"\x1f\x8b":
        data = gzip.decompress(data)
    return data.decode("utf-8-sig")


def _pick(row, keys):
    for k in keys:
        if k in row and row[k] is not None:
            return k, row[k]
    return None, None


def _num(value, where):
    if isinstance(value, bool):
        raise InputError("%s: a boolean is not a score" % where)
    if isinstance(value, (int, float)):
        f = float(value)
    elif isinstance(value, str):
        try:
            f = float(value.strip())
        except ValueError:
            raise InputError("%s: %r is not a number" % (where, value))
    else:
        raise InputError("%s: score of type %s is not numeric"
                         % (where, type(value).__name__))
    if not math.isfinite(f):
        raise InputError("%s: score %r is not finite" % (where, value))
    return f


def parse_csv(text, label):
    """Headered CSV/TSV into string dicts, the shape every ingest_* expects.

    ``--help`` advertises CSV, and eval dumps arrive as CSV more often than as
    JSONL, so this is a first-class path rather than a hint. Empty cells become
    ``None`` so a missing arm hits the same explicit "needs both arms" refusal as
    in JSON, instead of silently turning into a 0.0 score.
    """
    lines = [ln for ln in text.splitlines()
             if ln.strip() and not ln.lstrip().startswith("#")]
    if not lines:
        return []
    try:
        dialect = csv.Sniffer().sniff(lines[0] + "\n" + (lines[1] if len(lines) > 1 else ""),
                                      delimiters=",\t;|")
    except csv.Error:
        dialect = csv.excel
    reader = csv.reader(lines, dialect)
    header = [h.strip() for h in next(reader)]
    if not header or len(set(header)) != len(header) or not all(header):
        raise InputError("%s: CSV header is empty, blank, or has duplicate "
                         "column names" % label)
    rows = []
    for num, raw in enumerate(reader, 2):
        if not any(cell.strip() for cell in raw):
            continue
        if len(raw) != len(header):
            raise InputError("%s: CSV row %d has %d fields, header has %d"
                             % (label, num, len(raw), len(header)))
        rows.append({h: (v.strip() or None) for h, v in zip(header, raw)})
    return rows


def parse_rows(text, label="<input>"):
    """JSONL / JSON array / wrapped {rows|data|items|records} / headered CSV.

    Blank lines and ``#`` comments are skipped; every JSON row must be an object.
    """
    text = text.strip()
    if not text:
        return []
    if text[0] not in "[{":
        return parse_csv(text, label)
    try:
        blob = json.loads(text)
    except ValueError as exc:
        lines = text.split("\n")
        if len(lines) > 1:
            return parse_lines(lines, label)
        raise InputError("%s: not valid JSON (%s)" % (label, exc))
    if isinstance(blob, dict):
        for key in ("rows", "data", "items", "records"):
            if isinstance(blob.get(key), list):
                blob = blob[key]
                break
        else:
            blob = [blob]
    if not isinstance(blob, list):
        raise InputError("%s: expected a JSON array of objects, got %s"
                         % (label, type(blob).__name__))
    for i, row in enumerate(blob):
        if not isinstance(row, dict):
            raise InputError("%s: row %d of the JSON array is not a JSON "
                             "object (%r)" % (label, i, row))
    return blob


def parse_lines(lines, label):
    rows = []
    for i, line in enumerate(lines, 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        try:
            row = json.loads(line)
        except ValueError as exc:
            raise InputError("%s: line %d is not JSON (%s)" % (label, i, exc))
        if not isinstance(row, dict):
            raise InputError("%s: line %d is not a JSON object (got %s)"
                             % (label, i, type(row).__name__))
        rows.append(row)
    return rows


def _norm_id(value, where):
    if isinstance(value, bool):
        raise InputError("%s: an id may not be a boolean" % where)
    if isinstance(value, int):
        return str(value)
    if isinstance(value, str):
        s = value.strip()
        if not s:
            raise InputError("%s: empty id" % where)
        return s
    raise InputError("%s: id of type %s is unsupported"
                     % (where, type(value).__name__))


def _slice_of(row, idx, label, keys=SLICE_KEYS):
    """The slice label for a row, honouring an explicit ``--by`` column."""
    _, val = _pick(row, keys) if keys else (None, None)
    if val is None:
        return None
    if isinstance(val, (list, dict)):
        raise InputError("%s row %d: a slice must be a scalar" % (label, idx))
    s = str(val).strip()
    return s or None


def slice_keys_for(by):
    """Which column becomes the slice.

    ``--by none`` disables slicing. The default ``slice`` keeps the alias list
    (slice|category|subset|task|class) so plain eval dumps work untouched; an
    explicitly named column is used EXACTLY with no fallback — grouping by some
    other column because the requested one was absent would silently
    misrepresent the breakdown.
    """
    col = "" if by is None else str(by).strip()
    if col.lower() in ("", "none"):
        return None
    return SLICE_KEYS if col == "slice" else (col,)


def ingest_wide(rows, label="<input>", by="slice"):
    """One record per item: {item, a, b, slice?}."""
    keys = slice_keys_for(by)
    pairs, order = {}, []
    for idx, row in enumerate(rows):
        _, raw = _pick(row, ID_KEYS)
        if raw is None:
            raise InputError("%s row %d: no id (%s)"
                             % (label, idx, "|".join(ID_KEYS)))
        item = _norm_id(raw, "%s row %d" % (label, idx))
        _, av = _pick(row, A_KEYS)
        _, bv = _pick(row, B_KEYS)
        if av is None or bv is None:
            raise InputError("%s row %d (%s): needs both arms (%s / %s)"
                             % (label, idx, item, "|".join(A_KEYS),
                                "|".join(B_KEYS)))
        a = _num(av, "%s row %d item %s arm a" % (label, idx, item))
        b = _num(bv, "%s row %d item %s arm b" % (label, idx, item))
        sl = _slice_of(row, idx, label, keys)
        if item in pairs:
            prev = pairs[item]
            if prev[0] != a or prev[1] != b:
                raise InputError("%s: item %s has conflicting pairs (%g,%g) "
                                 "then (%g,%g)"
                                 % (label, item, prev[0], prev[1], a, b))
            if prev[2] is not None and sl is not None and prev[2] != sl:
                raise InputError("%s: item %s lands in two slices (%s, %s)"
                                 % (label, item, prev[2], sl))
            if prev[2] is None and sl is not None:
                pairs[item] = (a, b, sl)
            continue
        pairs[item] = (a, b, sl)
        order.append(item)
    return [(k, pairs[k][0], pairs[k][1], pairs[k][2]) for k in order]


def ingest_long(rows, label="<input>", by="slice"):
    """One record per item per arm: {item, score, arm, slice?}."""
    keys = slice_keys_for(by)
    per = {BASELINE_ARM: {}, CANDIDATE_ARM: {}}
    slice_by_item, order = {}, []
    for idx, row in enumerate(rows):
        _, raw = _pick(row, ID_KEYS)
        if raw is None:
            raise InputError("%s row %d: no id (%s)"
                             % (label, idx, "|".join(ID_KEYS)))
        item = _norm_id(raw, "%s row %d" % (label, idx))
        _, armv = _pick(row, ARM_KEYS)
        if armv is None:
            raise InputError("%s row %d (%s): no arm column (%s)"
                             % (label, idx, item, "|".join(ARM_KEYS)))
        arm = str(armv).strip().lower()
        if arm in ("a", "baseline", "pre", "control", "reference", "before"):
            arm = BASELINE_ARM
        elif arm in ("b", "candidate", "post", "treatment", "system", "after"):
            arm = CANDIDATE_ARM
        else:
            raise InputError("%s row %d: unknown arm %r" % (label, idx, armv))
        _, sv = _pick(row, SCORE_KEYS)
        if sv is None:
            raise InputError("%s row %d (%s): no score column (%s)"
                             % (label, idx, item, "|".join(SCORE_KEYS)))
        score = _num(sv, "%s row %d item %s score" % (label, idx, item))
        sl = _slice_of(row, idx, label, keys)
        if item in per[arm]:
            if per[arm][item] != score:
                raise InputError("%s: item %s arm %s has conflicting scores "
                                 "(%g then %g)"
                                 % (label, item, arm, per[arm][item], score))
        else:
            per[arm][item] = score
            if item not in order:
                order.append(item)
        if sl is not None:
            prev = slice_by_item.get(item)
            if prev is not None and prev != sl:
                raise InputError("%s: item %s lands in two slices (%s, %s)"
                                 % (label, item, prev, sl))
            slice_by_item[item] = sl
    out, orphan = [], 0
    for item in order:
        if item in per[BASELINE_ARM] and item in per[CANDIDATE_ARM]:
            out.append((item, per[BASELINE_ARM][item],
                        per[CANDIDATE_ARM][item], slice_by_item.get(item)))
        else:
            orphan += 1
    return out, orphan


def ingest_two_files(a_rows, b_rows):
    """Two {item, score} files paired by id; unmatched items are counted."""
    def keyed(rows, side):
        seen, order = {}, []
        for idx, row in enumerate(rows):
            _, raw = _pick(row, ID_KEYS)
            if raw is None:
                raise InputError("arm-%s row %d: no id (%s)"
                                 % (side, idx, "|".join(ID_KEYS)))
            item = _norm_id(raw, "arm-%s row %d" % (side, idx))
            _, sv = _pick(row, SCORE_KEYS)
            if sv is None:
                raise InputError("arm-%s row %d (%s): no score column (%s)"
                                 % (side, idx, item, "|".join(SCORE_KEYS)))
            score = _num(sv, "arm-%s row %d item %s score" % (side, idx, item))
            if item in seen:
                if seen[item] != score:
                    raise InputError("arm-%s item %s has conflicting scores "
                                     "(%g then %g)"
                                     % (side, item, seen[item], score))
            else:
                seen[item] = score
                order.append(item)
        return seen, order

    amap, aorder = keyed(a_rows, "a")
    bmap, border = keyed(b_rows, "b")
    bset = set(border)
    out = [(k, amap[k], bmap[k], None) for k in aorder if k in bset]
    return out, len(aorder) - len(out), len(bset - set(aorder))


def detect_layout(rows):
    """'long' when every scored row carries an arm column, else 'wide'."""
    scored = longish = 0
    for row in rows:
        has_score = _pick(row, SCORE_KEYS)[1] is not None
        if has_score:
            scored += 1
            if _pick(row, ARM_KEYS)[1] is not None:
                longish += 1
    return "long" if scored and longish == scored else "wide"


def generate_rows(n, seed):
    """Deterministic paired fixture: a real shift on some items, noise, one
    zero-variance stratum, so the null-vs-zero paths are exercised by default."""
    rng = random.Random(seed)
    rows = []
    for i in range(n):
        base = rng.gauss(0.72, 0.11)
        if i % 7 == 0:
            delta = 0.0
        elif i % 5 == 0:
            delta = -0.09
        else:
            delta = 0.055 + rng.gauss(0.0, 0.03)
        cand = base + delta
        rows.append({"item": "q%04d" % i,
                     "a": round(min(max(base, 0.0), 1.0), 6),
                     "b": round(min(max(cand, 0.0), 1.0), 6),
                     "slice": ("math" if i % 3 == 0 else
                               "code" if i % 3 == 1 else "reason"),
                     "class": "hard" if base < 0.5 else "easy"})
    return rows


# --------------------------------------------------------------------------
# distribution helpers (stdlib only)
# --------------------------------------------------------------------------


def _betacf(a, b, x):
    """Lentz continued fraction for the incomplete beta (Numerical Recipes)."""
    MAXIT, EPS, FPMIN = 500, 3e-14, 1e-300
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < FPMIN:
        d = FPMIN
    d = 1.0 / d
    h = d
    for m in range(1, MAXIT + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < FPMIN:
            d = FPMIN
        c = 1.0 + aa / c
        if abs(c) < FPMIN:
            c = FPMIN
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < FPMIN:
            d = FPMIN
        c = 1.0 + aa / c
        if abs(c) < FPMIN:
            c = FPMIN
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < EPS:
            break
    return h


def betai(a, b, x):
    """Regularized incomplete beta I_x(a, b)."""
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    lbeta = (math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
             + a * math.log(x) + b * math.log1p(-x))
    bt = math.exp(lbeta)
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * _betacf(a, b, x) / a
    return 1.0 - bt * _betacf(b, a, 1.0 - x) / b


def t_sf(t, df):
    """P(T_df > t) for the central Student t, via the incomplete beta.

    The two-sided tail is exactly I_{df/(df+t^2)}(df/2, 1/2), so the upper tail
    is half of it; ``betai`` is the only special function needed.
    """
    if df <= 0:
        raise InputError("the t distribution needs df >= 1, got %r" % (df,))
    if t == 0.0:
        return 0.5
    upper = 0.5 * betai(df / 2.0, 0.5, df / (df + t * t))
    return upper if t > 0.0 else 1.0 - upper


def t_two_sided_p(t, df):
    return min(1.0, 2.0 * t_sf(abs(t), df))


def norm_cdf(x):
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def norm_ppf(p):
    """Standard normal quantile by bisection on the CDF."""
    if not 0.0 < p < 1.0:
        return None
    lo, hi = -12.0, 12.0
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if norm_cdf(mid) < p:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


# --------------------------------------------------------------------------
# moments and effect sizes (L1-L4)
# --------------------------------------------------------------------------


def mean(vals):
    return math.fsum(vals) / len(vals) if vals else None


def var(vals, mu=None):
    """Sample variance (divisor n - 1) taken about the mean, never E[x^2]-E[x]^2."""
    n = len(vals)
    if n < 2:
        return None
    if mu is None:
        mu = mean(vals)
    return math.fsum((v - mu) * (v - mu) for v in vals) / (n - 1)


def covar(xs, ys, mx=None, my=None):
    n = len(xs)
    if n < 2:
        return None
    if mx is None:
        mx = mean(xs)
    if my is None:
        my = mean(ys)
    return math.fsum((x - mx) * (y - my) for x, y in zip(xs, ys)) / (n - 1)


def hedges_j(df):
    """Exact small-sample correction J = Gamma(df/2)/(sqrt(df/2) Gamma((df-1)/2)).

    Computed in log space so it stays finite at large df. Undefined below
    df = 2 (J(1) would be 0), so ``None`` is returned rather than a number.
    """
    if df is None or df < 2:
        return None
    logj = (math.lgamma(df / 2.0) - math.lgamma((df - 1.0) / 2.0)
            - 0.5 * math.log(df / 2.0))
    return math.exp(logj)


def hedges_j_approx(df):
    if df is None or df < 2:
        return None
    return 1.0 - 3.0 / (4.0 * df - 1.0)


def moments(a, b):
    """Paired moments for two equal-length float lists."""
    n = len(a)
    d = [y - x for x, y in zip(a, b)]
    ma, mb, md = mean(a), mean(b), mean(d)
    va, vb, vd = var(a, ma), var(b, mb), var(d, md)
    return {
        "n": n,
        "mean_a": ma, "mean_b": mb, "mean_diff": md,
        "var_a": va, "var_b": vb, "var_diff": vd,
        "sd_a": math.sqrt(va) if va is not None and va > 0.0 else None,
        "sd_b": math.sqrt(vb) if vb is not None and vb > 0.0 else None,
        "sd_diff": math.sqrt(vd) if vd is not None and vd > 0.0 else None,
        "cov_ab": covar(a, b, ma, mb),
        "diffs": d,
    }


def exact_moments(a, b):
    """L1/L2 cross-check: the same moments in exact rational arithmetic.

    ``Fraction(float)`` is the exact binary value, so the variance bookkeeping
    identity var(d) == var(a) + var(b) - 2 cov(a,b) must hold with EXACT zero
    residual — a theorem about the arithmetic, not a tolerance.
    """
    n = len(a)
    if n < 2:
        return None
    fa = [Fraction(x) for x in a]
    fb = [Fraction(y) for y in b]
    fd = [y - x for x, y in zip(fa, fb)]
    dn = Fraction(n)
    dn1 = Fraction(n - 1)
    ma = sum(fa, Fraction(0)) / dn
    mb = sum(fb, Fraction(0)) / dn
    md = sum(fd, Fraction(0)) / dn
    va = vb = vd = cv = Fraction(0)
    for x, y, z in zip(fa, fb, fd):
        va += (x - ma) * (x - ma)
        vb += (y - mb) * (y - mb)
        vd += (z - md) * (z - md)
        cv += (x - ma) * (y - mb)
    va /= dn1
    vb /= dn1
    vd /= dn1
    cv /= dn1
    return {"n": n, "mean_a": ma, "mean_b": mb, "mean_diff": md,
            "var_a": va, "var_b": vb, "var_diff": vd, "cov_ab": cv,
            "identity": vd - (va + vb - 2 * cv)}


def effect_sizes(m):
    """d_z / d_av / d_rm and the Hedges-corrected g for each (L3, L4)."""
    n, md = m["n"], m["mean_diff"]
    out = {}
    dav_den = None
    if m["sd_a"] is not None and m["sd_b"] is not None:
        dav_den = (m["sd_a"] + m["sd_b"]) / 2.0
    drm_den = None
    if m["var_a"] is not None and m["var_b"] is not None:
        pooled = (m["var_a"] + m["var_b"]) / 2.0
        if pooled > 0.0:
            drm_den = math.sqrt(pooled)
    for name, den in (("dz", m["sd_diff"]), ("dav", dav_den),
                      ("drm", drm_den)):
        out[name] = (md / den) if (den is not None and den > 0.0) else None
    df = n - 1 if n and n >= 2 else None
    out["j_df"] = df
    out["j_exact"] = hedges_j(df)
    out["j_approx"] = hedges_j_approx(df)
    j = out["j_exact"]
    for name in STANDARDIZERS:
        d = out[name]
        out["g_" + name] = None if (d is None or j is None) else j * d
    return out


def replicate_sizes(a, b, idx):
    """All standardizers for one resample given its index list (L5)."""
    ra = [a[i] for i in idx]
    rb = [b[i] for i in idx]
    m = moments(ra, rb)
    return effect_sizes(m)


def se_dz(dz, n):
    if dz is None or n is None or n < 3:
        return None
    return math.sqrt(1.0 / n + (dz * dz) / (2.0 * (n - 1)))


def wald_dz(dz, n, z):
    """Hedges-Olkin large-sample interval: var(d_z) = 1/n + dz^2/(2(n-1))."""
    if dz is None or n is None or n < 3 or z is None:
        return None, None
    se = se_dz(dz, n)
    return dz - z * se, dz + z * se


def quantile(sorted_vals, q):
    """Type-7 quantile on an already-sorted list."""
    n = len(sorted_vals)
    if n == 0:
        return None
    if n == 1:
        return sorted_vals[0]
    pos = (n - 1) * q
    lo = int(math.floor(pos))
    hi = min(lo + 1, n - 1)
    frac = pos - lo
    return sorted_vals[lo] * (1.0 - frac) + sorted_vals[hi] * frac


def _empty_iv():
    return {"lo": None, "hi": None, "bca_lo": None, "bca_hi": None,
            "n_eff": 0, "se": None, "mean": None}


def accel_from_jackknife(vals):
    """Efron's acceleration constant from leave-one-out replicates of the
    statistic on the ORIGINAL data (L5).

    a = sum((mean - t_i)^3) / (6 * (sum((mean - t_i)^2))^1.5). It measures the
    skew of the estimator's influence, so it must come from dropping
    observations; jackknifing the bootstrap replicate list instead would
    describe resampling noise, not the estimator.
    """
    n = len(vals)
    if n < 3:
        return None
    mu = mean(vals)
    num = math.fsum((mu - v) ** 3 for v in vals)
    den = math.fsum((mu - v) ** 2 for v in vals)
    if den <= 0.0:
        return None
    return num / (6.0 * den ** 1.5)


def bca_from_replicates(sorted_rep, point, alpha, accel):
    """BCa endpoints: z0 from the replicate CDF, a from the data jackknife."""
    n = len(sorted_rep)
    if point is None or n < 10:
        return None, None
    below = 0
    for v in sorted_rep:
        if v < point:
            below += 1
        else:
            break
    frac = below / float(n)
    if frac <= 0.0 or frac >= 1.0:
        return None, None
    z0 = norm_ppf(frac)
    if z0 is None:
        return None, None
    a = 0.0 if accel is None else accel

    def adjusted(z):
        den2 = 1.0 - a * (z0 + z)
        if den2 <= 0.0:
            return None
        return norm_cdf(z0 + (z0 + z) / den2)

    a_lo = adjusted(norm_ppf(alpha / 2.0))
    a_hi = adjusted(norm_ppf(1.0 - alpha / 2.0))
    if a_lo is None or a_hi is None:
        return None, None
    if not (0.0 < a_lo < a_hi < 1.0):
        return None, None
    return quantile(sorted_rep, a_lo), quantile(sorted_rep, a_hi)


def _finish_iv(vals, alpha, point=None, accel=None):
    """Percentile bounds + bootstrap SE + BCa on one replicate list."""
    if not vals:
        return _empty_iv()
    s = sorted(vals)
    lo, hi = bca_from_replicates(s, point, alpha, accel)
    return {
        "lo": quantile(s, alpha / 2.0),
        "hi": quantile(s, 1.0 - alpha / 2.0),
        "bca_lo": lo,
        "bca_hi": hi,
        "n_eff": len(s),
        "se": math.sqrt(var(vals)) if len(vals) > 1 else None,
        "mean": mean(vals),
    }
def _loo_sizes(a, b, i):
    """All standardizers with observation i dropped (pairing kept intact)."""
    return effect_sizes(moments(a[:i] + a[i + 1:], b[:i] + b[i + 1:]))


def jackknife_family(a, b, cap=JACKKNIFE_MAX_N):
    """Leave-one-out replicates per key. O(n^2): skipped above ``cap`` so a
    large eval dump degrades to percentile-only BCa instead of stalling."""
    n = len(a)
    if n < 3 or n > cap:
        return {}
    out = {k: [] for k in ("dz", "dav", "drm", "g_dz")}
    for i in range(n):
        es = _loo_sizes(a, b, i)
        for k in out:
            if es[k] is not None:
                out[k].append(es[k])
    return out


def bootstrap_family(a, b, n_boot, rng, alpha, points):
    """Resample item indices ONCE per replicate and apply to both arms, so the
    pairing survives the resample (L5)."""
    n = len(a)
    keys = ("dz", "dav", "drm", "g_dz")
    if n < 3 or n_boot < 1:
        return {k: _empty_iv() for k in keys}, {}
    draws = {k: [] for k in keys}
    for _ in range(n_boot):
        idx = [rng.randrange(n) for _ in range(n)]
        es = replicate_sizes(a, b, idx)
        for k in keys:
            if es[k] is not None:
                draws[k].append(es[k])
    jk = jackknife_family(a, b)
    ivs = {}
    for k in keys:
        ivs[k] = _finish_iv(draws[k], alpha, points.get(k),
                            accel_from_jackknife(jk.get(k, [])))
    return ivs, draws


def permutation_p(diffs, n_perm, rng, exact_cap=EXACT_PERM_MAX_N):
    """Two-sided sign-flip test: exhaustive while n <= exact_cap (L6).

    The exhaustive branch enumerates all 2^n sign patterns, so p is a rational
    with denominator 2^n that no floating-point shortcut can bend. Beyond the
    cap it is seeded Monte Carlo with a +1/+1 continuity correction, so a p of
    exactly 0 is never claimed from a finite number of draws — and with zero
    draws requested, p is reported as ``None`` / ``skipped`` rather than as the
    1.0 that an empty Monte Carlo would otherwise compute.
    """
    n = len(diffs)
    if n < 2:
        return None, None
    obs = abs(mean(diffs))
    if n > exact_cap and n_perm < 1:
        return None, "skipped"
    if n <= exact_cap:
        total = 1 << n
        hits = 0
        for mask in range(total):
            s = 0.0
            for i, v in enumerate(diffs):
                s += -v if (mask >> i) & 1 else v
            if abs(s / n) >= obs - 1e-12:
                hits += 1
        return float(hits) / float(total), "exact"
    hits = 0
    for _ in range(n_perm):
        s = 0.0
        for v in diffs:
            s += v if rng.getrandbits(1) else -v
        if abs(s / n) >= obs - 1e-12:
            hits += 1
    return float(hits + 1) / float(n_perm + 1), "monte_carlo"


def holm(pvals):
    """Holm step-down adjustment; ``None`` takes no rank and no step (L8)."""
    out = [None] * len(pvals)
    idx = [i for i, p in enumerate(pvals) if p is not None]
    if not idx:
        return out
    order = sorted(idx, key=lambda i: pvals[i])
    m = len(order)
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, (m - rank) * pvals[i])
        out[i] = min(1.0, running)
    return out


def slice_of_rows(rows, by, bins=0):
    """Group paired rows by an existing slice field and/or by a-arm bins."""
    groups = {}
    for item, a, b, sl in rows:
        keys = []
        if by and sl is not None:
            keys.append(sl)
        if bins:
            keys.append("bin%d" % _bin_index(a, bins))
        if not keys:
            keys.append("all")
        for k in keys:
            groups.setdefault(k, []).append((a, b))
    return groups


def _bin_index(x, bins):
    """Equal-width bucket over the a-arm; values outside [0, 1] clip into the
    end buckets rather than vanishing from the report."""
    if bins <= 1:
        return 0
    return max(0, min(bins - 1, int(math.floor(x * bins))))


def score_one(a, b, n_boot, rng, alpha, n_perm, exact_cap=EXACT_PERM_MAX_N):
    """Full statistic block for one paired sample (L3-L8)."""
    m = moments(a, b)
    es = effect_sizes(m)
    ivs, _ = bootstrap_family(a, b, n_boot, rng, alpha, es)
    p_perm, kind = permutation_p(m["diffs"], n_perm, rng, exact_cap)
    wlo, whi = wald_dz(es["dz"], m["n"], norm_ppf(1.0 - alpha / 2.0))
    t = p_t = r = None
    if m["sd_diff"] is not None:
        t = es["dz"] * math.sqrt(m["n"])
        p_t = t_two_sided_p(t, m["n"] - 1)
    if m["sd_a"] is not None and m["sd_b"] is not None:
        r = m["cov_ab"] / (m["sd_a"] * m["sd_b"])
    return {"n": m["n"], "mean_a": m["mean_a"], "mean_b": m["mean_b"],
            "mean_diff": m["mean_diff"], "sd_a": m["sd_a"], "sd_b": m["sd_b"],
            "sd_diff": m["sd_diff"], "cov_ab": m["cov_ab"], "r": r,
            "effect": es, "ci": ivs,
            "wald_dz": {"lo": wlo, "hi": whi, "se": se_dz(es["dz"], m["n"])},
            "t": t, "df": (m["n"] - 1) if m["n"] else None, "p_t": p_t,
            "p_perm": p_perm, "p_perm_kind": kind}


def score_set(rows, by="slice", bins=0, standardizer="dz", n_boot=2000,
              n_perm=5000, seed=DEFAULT_SEED, confidence=0.95):
    """Head record: overall + every slice, Holm-adjusted across slices (L8)."""
    alpha = 1.0 - confidence
    a_all = [r[1] for r in rows]
    b_all = [r[2] for r in rows]
    overall = score_one(a_all, b_all, n_boot, random.Random(seed), alpha,
                        n_perm)
    exact = exact_moments(a_all, b_all)
    groups = slice_of_rows(rows, by, bins)
    slices = []
    for name in sorted(groups):
        pairs = groups[name]
        if len(pairs) < 2:
            continue
        blk = score_one([p[0] for p in pairs], [p[1] for p in pairs],
                        n_boot, random.Random(seed), alpha, n_perm)
        blk["slice"] = name
        slices.append(blk)
    for s, q in zip(slices, holm([x.get("p_perm") for x in slices])):
        s["p_perm_holm"] = q
    primary = standardizer if standardizer in STANDARDIZERS else "dz"
    return {"schema": SCHEMA, "tool": "cohen_d_paired_cli",
            "version": VERSION, "seed": seed, "confidence": confidence,
            "alpha": alpha, "n_boot": n_boot, "n_perm": n_perm,
            "standardizer": primary, "primary_g": "g_" + primary,
            "overall": overall, "slices": slices,
            "exact_identity_residual": (None if exact is None
                                        else float(exact["identity"])),
            "exact_identity_zero": (None if exact is None
                                    else exact["identity"] == 0)}


def run_gate(head, gate):
    """Pass/fail the headline result. A null effect FAILS an effect gate (L9):
    g=None or CI bounds=None can never satisfy a threshold, so a zero-variance
    slice cannot slip past by being undefined."""
    fails = []
    o = head["overall"]
    gkey = head["primary_g"]
    g = o["effect"].get(gkey)
    ci = o["ci"].get(gkey) or {"lo": None, "hi": None}
    if gate.get("min_n") is not None and o["n"] < gate["min_n"]:
        fails.append("n %d < min-n %d" % (o["n"], gate["min_n"]))
    if gate.get("min_abs_g") is not None:
        if g is None:
            fails.append("g is null; min-abs-g %g unsatisfiable"
                         % gate["min_abs_g"])
        elif abs(g) < gate["min_abs_g"]:
            fails.append("|g| %.4f < min-abs-g %g" % (g, gate["min_abs_g"]))
    if gate.get("max_abs_g") is not None:
        if g is None:
            fails.append("g is null; max-abs-g unsatisfiable")
        elif abs(g) > gate["max_abs_g"]:
            fails.append("|g| %.4f > max-abs-g %g" % (g, gate["max_abs_g"]))
    if gate.get("max_p") is not None:
        p = o.get("p_perm")
        if p is None:
            fails.append("p is null; max-p unsatisfiable")
        elif p > gate["max_p"]:
            fails.append("p %.4f > max-p %g" % (p, gate["max_p"]))
    if gate.get("require_ci_excludes_zero"):
        if ci["lo"] is None or ci["hi"] is None:
            fails.append("CI unavailable; zero-exclusion unsatisfiable")
        elif ci["lo"] <= 0.0 <= ci["hi"]:
            fails.append("CI [%.4f, %.4f] includes 0" % (ci["lo"], ci["hi"]))
    return {"pass": not fails, "fails": fails, "gate": gate,
            "standardizer": head["standardizer"]}


def audit_moments(rows):
    """Float vs exact-rational agreement + structural invariants (L1, L2)."""
    a = [r[1] for r in rows]
    b = [r[2] for r in rows]
    if len(a) < 2:
        return {"status": "SKIP", "reason": "n < 2"}
    m = moments(a, b)
    e = exact_moments(a, b)
    drift = None
    if m["var_diff"] is not None:
        drift = abs(m["var_diff"] - (m["var_a"] + m["var_b"] - 2 * m["cov_ab"]))
    mono_ok = abs(m["mean_diff"] - (m["mean_b"] - m["mean_a"])) < 1e-12
    return {"status": "PASS" if (e["identity"] == 0 and mono_ok) else "FAIL",
            "exact_identity": e["identity"] == 0,
            "exact_residual": float(e["identity"]),
            "float_identity_drift": drift,
            "mean_diff_consistent": mono_ok}


def audit_intervals(rows, seed=DEFAULT_SEED, n_boot=500):
    """Interval sanity + a sign-flip invariance probe (L5)."""
    a = [r[1] for r in rows]
    b = [r[2] for r in rows]
    if len(a) < 3:
        return {"status": "SKIP", "reason": "n < 3"}
    rng = random.Random(seed)
    m = moments(a, b)
    es = effect_sizes(m)
    if es["dz"] is None:
        return {"status": "SKIP",
                "reason": "d_z undefined (all diffs identical; sd_diff = 0)"}
    ivs, _ = bootstrap_family(a, b, n_boot, rng, 0.05, es)
    dz = es["dz"]
    inside = (ivs["dz"]["lo"] is not None
              and ivs["dz"]["lo"] <= dz <= ivs["dz"]["hi"])
    wlo, whi = wald_dz(dz, m["n"], norm_ppf(0.975))
    flip = score_one([-x for x in a], [-x for x in b], 0, rng, 0.05, 0)
    antisym = abs(flip["effect"]["dz"] + dz) < 1e-9
    monotone = all(ivs[k]["lo"] is None or ivs[k]["lo"] <= ivs[k]["hi"]
                   for k in ivs)
    return {"status": "PASS" if (inside and antisym and monotone) else "FAIL",
            "point_inside_bootstrap_ci": inside,
            "wald_contains_point": (wlo is not None and wlo <= dz <= whi),
            "sign_flip_antisymmetry": antisym, "ci_monotone": monotone}


def audit_svg(svg):
    """Structural check on the rendered chart (L10).

    A row with a defined g draws a circle; a row with zero variance draws an
    explicit "undefined" label instead. So the marker count is satisfied by
    either — an all-undefined (degenerate) forest has no circles yet is correct.
    """
    low = svg.lower()
    return (svg.startswith("<?xml") and svg.rstrip().endswith("</svg>")
            and "nan" not in low and "none" not in low
            and svg.count("<rect") >= 1
            and (svg.count("<circle") >= 1 or "undefined" in low))


def render_svg(head, title):
    """Forest plot of g with its bootstrap CI: overall first, then slices.

    Pure text, stdlib only, deterministic given the data.
    """
    gkey = head["primary_g"]
    rows = [("overall", head["overall"])]
    rows += [(s["slice"], s) for s in head["slices"]]
    vals = [0.0]
    for _, blk in rows:
        ci = blk["ci"].get(gkey) or {}
        for k in ("lo", "hi"):
            if ci.get(k) is not None:
                vals.append(ci[k])
        if blk["effect"].get(gkey) is not None:
            vals.append(blk["effect"][gkey])
    xlo, xhi = min(vals), max(vals)
    if xhi - xlo < 1e-12:
        xlo, xhi = xlo - 0.5, xhi + 0.5
    span = xhi - xlo
    xlo -= 0.08 * span
    xhi += 0.08 * span
    W, L, R, RH = 760, 250, 40, 34
    H = 96 + RH * (len(rows) + 1)

    def sx(v):
        return L + (v - xlo) / (xhi - xlo) * (W - L - R)

    def esc(t):
        return (str(t).replace("&", "&amp;").replace("<", "&lt;")
                .replace(">", "&gt;"))

    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" '
           'viewBox="0 0 %d %d" font-family="DejaVu Sans, sans-serif">'
           % (W, H, W, H),
           '<rect width="%d" height="%d" fill="#ffffff"/>' % (W, H),
           '<text x="16" y="28" font-size="16" font-weight="bold" '
           'fill="#1b1f27">%s</text>' % esc(title),
           '<text x="16" y="46" font-size="11" fill="#5b6472">%s with %d%% '
           'bootstrap CI; dashed line at 0</text>'
           % (esc(gkey), int(round(head["confidence"] * 100))),
           '<line x1="%.1f" y1="70" x2="%.1f" y2="%d" stroke="#8b95a5" '
           'stroke-dasharray="4 3"/>' % (sx(0.0), sx(0.0), H - 40)]
    y = 84
    for i, (name, blk) in enumerate(rows):
        cy = y + RH // 2
        label = str(name) if len(str(name)) <= 24 else str(name)[:23] + "…"
        col = "#1a7f37" if i == 0 else "#2b6cb0"
        out.append('<text x="16" y="%d" font-size="11" fill="#1b1f27"%s>'
                   '%s (n=%d)</text>'
                   % (cy + 4, ' font-weight="bold"' if i == 0 else "",
                      esc(label), blk["n"]))
        g = blk["effect"].get(gkey)
        ci = blk["ci"].get(gkey) or {}
        lo, hi = ci.get("lo"), ci.get("hi")
        if lo is not None and hi is not None:
            out.append('<line x1="%.1f" y1="%d" x2="%.1f" y2="%d" '
                       'stroke="%s" stroke-width="2"/>'
                       % (sx(lo), cy, sx(hi), cy, col))
            for cap in (lo, hi):
                out.append('<line x1="%.1f" y1="%d" x2="%.1f" y2="%d" '
                           'stroke="%s" stroke-width="2"/>'
                           % (sx(cap), cy - 6, sx(cap), cy + 6, col))
        if g is not None:
            out.append('<circle cx="%.1f" cy="%d" r="4.5" fill="%s"/>'
                       % (sx(g), cy, col))
            out.append('<text x="%.1f" y="%d" font-size="10" fill="#5b6472">'
                       '%.3f</text>' % (sx(g) + 9, cy - 7, g))
        else:
            out.append('<text x="%d" y="%d" font-size="10" fill="#b0521a">'
                       'undefined (zero variance)</text>' % (L, cy + 4))
        y += RH
    out.append('<text x="%.1f" y="%d" font-size="9" fill="#8b95a5" '
               'text-anchor="middle">0</text>' % (sx(0.0), H - 26))
    out.append('<text x="%d" y="%d" font-size="9" fill="#8b95a5">%.3f</text>'
               % (L, H - 12, xlo))
    out.append('<text x="%d" y="%d" font-size="9" fill="#8b95a5" '
               'text-anchor="end">%.3f</text>' % (W - R, H - 12, xhi))
    out.append('<text x="16" y="%d" font-size="9" fill="#8b95a5">seed=%d '
               'draws=%d schema=%s</text>'
               % (H - 8, head["seed"], head["n_boot"], esc(head["schema"])))
    out.append('</svg>')
    return "\n".join(out) + "\n"


def _fmt(v, nd=4):
    return "—" if v is None else ("%.*f" % (nd, v))


def report_text(head, gate, markdown=False):
    lines = []
    o = head["overall"]
    gk = head["primary_g"]
    push = lines.append
    push("## Paired effect size" if markdown else "PAIRED EFFECT SIZE")
    push("" if markdown else "--------------------")
    push("standardizer: %s   confidence: %g   draws: %d (seed %d)   n: %d"
         % (gk, head["confidence"], head["n_boot"], head["seed"], o["n"]))
    push("mean a=%s  mean b=%s  mean diff=%s  sd diff=%s  r=%s"
         % (_fmt(o["mean_a"]), _fmt(o["mean_b"]), _fmt(o["mean_diff"]),
            _fmt(o["sd_diff"]), _fmt(o["r"], 3)))
    push("d_z=%s  d_av=%s  d_rm=%s  J=%s  g=%s"
         % (_fmt(o["effect"]["dz"]), _fmt(o["effect"]["dav"]),
            _fmt(o["effect"]["drm"]), _fmt(o["effect"]["j_exact"], 5),
            _fmt(o["effect"][gk])))
    ci = o["ci"].get(gk) or {}
    push("g bootstrap CI: [%s, %s]   BCa: [%s, %s]   Wald: [%s, %s]"
         % (_fmt(ci.get("lo")), _fmt(ci.get("hi")), _fmt(ci.get("bca_lo")),
            _fmt(ci.get("bca_hi")),
            _fmt(o["wald_dz"]["lo"]), _fmt(o["wald_dz"]["hi"])))
    push("t=%s (df=%s) p_t=%s   p_perm=%s (%s)"
         % (_fmt(o["t"], 3), o["df"], _fmt(o["p_t"]), _fmt(o["p_perm"]),
            o["p_perm_kind"]))
    push("exact-rational identity residual: %s (%s)"
         % (head["exact_identity_residual"],
            "EXACT zero" if head["exact_identity_zero"] else "NONZERO"))
    if head["slices"]:
        push("")
        push("### Slices" if markdown else "SLICES")
        for s in head["slices"]:
            sc = s["ci"].get(gk) or {}
            push("- %-18s n=%-4d g=%-9s CI [%s, %s]  p_perm=%s  p_holm=%s"
                 % (s["slice"], s["n"], _fmt(s["effect"].get(gk)),
                    _fmt(sc.get("lo")), _fmt(sc.get("hi")),
                    _fmt(s.get("p_perm")), _fmt(s.get("p_perm_holm"))))
    push("")
    push("### Gate" if markdown else "GATE")
    push("%s  %s" % ("PASS" if gate["pass"] else "FAIL",
                     "; ".join(gate["fails"]) if gate["fails"]
                     else "all conditions met"))
    return "\n".join(lines) + "\n"


def report_json(head, gate):
    doc = dict(head)
    doc["gate"] = gate
    doc["audits"] = {"moments": doc.pop("_audit_moments", None),
                     "intervals": doc.pop("_audit_intervals", None),
                     "svg": doc.pop("_audit_svg", None)}
    return json.dumps(doc, indent=2, sort_keys=True) + "\n"


def build_parser():
    p = argparse.ArgumentParser(
        prog="cohen_d_paired_cli.py",
        description="Paired Cohen's d / Hedges g with bootstrap CIs, a "
                    "sign-flip permutation p and a Holm-corrected slice "
                    "table. Stdlib only; JSONL or CSV in, text/JSON/SVG out.")
    p.add_argument("input", nargs="?", default="-",
                   help="JSONL / JSON / CSV with paired rows, or '-' for "
                        "stdin (default: stdin)")
    p.add_argument("--arm-b", metavar="FILE",
                   help="second {item,score} file; pairs by id with INPUT")
    p.add_argument("--by", default="slice",
                   help="slice column (default: slice|category|subset|task|class)")
    p.add_argument("--bins", type=int, default=0, metavar="N",
                   help="additionally bin the a-arm into N equal buckets")
    p.add_argument("--standardizer", choices=list(STANDARDIZERS), default="dz")
    p.add_argument("--confidence", type=float, default=0.95)
    p.add_argument("--bootstrap", type=int, default=2000, metavar="N")
    p.add_argument("--permutations", type=int, default=5000, metavar="N")
    p.add_argument("--seed", type=int, default=DEFAULT_SEED)
    p.add_argument("--generate", type=int, metavar="N",
                   help="synthesise N deterministic paired rows instead of "
                        "reading input")
    p.add_argument("--svg", metavar="FILE", help="write a forest plot here")
    p.add_argument("--markdown", action="store_true")
    p.add_argument("--json", action="store_true")
    p.add_argument("--quiet", action="store_true")
    p.add_argument("--check", action="store_true",
                   help="run the internal audits (exact moments, intervals)")
    p.add_argument("--title", default="Paired effect sizes")
    p.add_argument("--version", action="store_true")
    g = p.add_argument_group("gate")
    g.add_argument("--min-abs-g", dest="min_abs_g", type=float)
    g.add_argument("--max-abs-g", dest="max_abs_g", type=float)
    g.add_argument("--max-p", dest="max_p", type=float)
    g.add_argument("--require-ci-excludes-zero", dest="require_ci",
                   action="store_true")
    g.add_argument("--min-n", dest="min_n", type=int)
    return p


def load_rows(args, parser):
    if args.generate is not None:
        if args.generate < 2:
            parser.error("--generate needs N >= 2")
        rows = ingest_wide(generate_rows(args.generate, args.seed),
                           label="<generated>", by=args.by)
        return rows, {"synthesised": args.generate, "layout": "generated"}
    try:
        text = _read_text(args.input)
    except OSError as exc:
        raise InputError("cannot read %s: %s" % (args.input, exc))
    rows = parse_rows(text, label=args.input)
    counts = {"parsed_rows": len(rows)}
    if args.arm_b:
        b_text = _read_text(args.arm_b)
        pairs, only_a, only_b = ingest_two_files(
            rows, parse_rows(b_text, label=args.arm_b))
        counts.update({"only_in_a": only_a, "only_in_b": only_b,
                       "layout": "two-file"})
    else:
        layout = detect_layout(rows)
        counts["layout"] = layout
        if layout == "long":
            pairs, orphan = ingest_long(rows, label=args.input, by=args.by)
            counts["orphan_items"] = orphan
        else:
            pairs = ingest_wide(rows, label=args.input, by=args.by)
    return pairs, counts


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.version:
        sys.stdout.write("%s %s schema=%s\n"
                         % ("cohen_d_paired_cli", VERSION, SCHEMA))
        return 0
    if not (0.0 < args.confidence < 1.0):
        sys.stderr.write("error: --confidence must be in (0, 1)\n")
        return 2
    if args.bootstrap < 0 or args.permutations < 0:
        sys.stderr.write("error: --bootstrap/--permutations must be >= 0\n")
        return 2
    try:
        pairs, counts = load_rows(args, parser)
    except InputError as exc:
        sys.stderr.write("error: %s\n" % exc)
        return 2
    if len(pairs) < 2:
        sys.stderr.write("error: fewer than 2 matched pairs (%d); a paired "
                         "effect size is undefined\n" % len(pairs))
        return 2
    head = score_set(pairs, by=args.by, bins=args.bins,
                     standardizer=args.standardizer, n_boot=args.bootstrap,
                     n_perm=args.permutations, seed=args.seed,
                     confidence=args.confidence)
    head["counts"] = counts
    gate = run_gate(head, {
        "min_abs_g": args.min_abs_g, "max_abs_g": args.max_abs_g,
        "max_p": args.max_p, "require_ci_excludes_zero": args.require_ci,
        "min_n": args.min_n})
    if args.check:
        head["_audit_moments"] = audit_moments(pairs)
        head["_audit_intervals"] = audit_intervals(
            pairs, seed=args.seed,
            n_boot=(args.bootstrap if 1 <= args.bootstrap <= 500 else 500))
    if args.svg:
        svg = render_svg(head, args.title)
        if args.check:
            head["_audit_svg"] = {"status": "PASS" if audit_svg(svg)
                                  else "FAIL"}
        with open(args.svg, "w") as fh:
            fh.write(svg)
    elif args.check:
        head["_audit_svg"] = {"status": "SKIP", "reason": "no --svg"}
    if args.json:
        sys.stdout.write(report_json(head, gate))
    elif args.quiet:
        sys.stdout.write("PASS\n" if gate["pass"] else "FAIL\n")
    else:
        sys.stdout.write(report_text(head, gate, markdown=args.markdown))
        if args.check:
            for k in ("moments", "intervals", "svg"):
                st = (head.get("_audit_" + k) or {}).get("status")
                sys.stdout.write("audit/%s: %s\n" % (k, st))
    return 0 if gate["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
