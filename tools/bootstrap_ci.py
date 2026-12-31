#!/usr/bin/env python3
"""Seeded paired bootstrap confidence intervals comparing two benchmark score vectors.

Standalone, stdlib-only, offline, deterministic. Two eval runs on the SAME items
(the usual "did model B beat model A on this suite?" question) are reduced to a
location/win-rate contrast and the uncertainty comes from a PAIRED bootstrap:
every resample draws one index set and applies it to both vectors, so item-level
correlation is preserved. Zero-dep, air-gap safe (L2/L3 boundary respected: this
file touches no network, no clock, no filesystem outside the named inputs).

USAGE
    python3 tools/bootstrap_ci.py a_scores.jsonl b_scores.jsonl [options]
    cat a.json b.json | python3 tools/bootstrap_ci.py - --stdin-pairs -

INPUTS. Each source is one of:
  * a text file with one number per line (`0.87`, `true`/`false` -> 1/0),
  * a JSON array of numbers (`[0.9, 0.4]`),
  * JSONL objects carrying the score under `--key` (default `score`, then
    `value`, then `correct`; `correct`/`pass`/`ok` booleans coerce to 1/0),
  * `-` for stdin.
`--stdin-pairs` reads ONE stream of `{"a_score":..,"b_score":..}`-style records
instead of two streams (alias keys: a/b, score_a/score_b).

LAWS (each pinned by tools/test_bootstrap_ci.py)
  1. PAIRING. A resample is one index vector `idx` of length n drawn with
     replacement from `range(n)`, applied to BOTH score vectors. Consequence,
     used as the pairing witness: if `b_i = a_i + c` for every item then every
     bootstrap replicate equals `c` exactly, so `bootstrap.se == 0.0` and both
     confidence intervals collapse onto `c`. Independent (unpaired) resampling
     of the two vectors cannot satisfy this; it is deliberately NOT offered here.
  2. ALIGNMENT. Sources are matched by ITEM INDEX, so they MUST have equal
     length; unequal lengths are an input-law error (rc 3), never silent
     truncation or padding. n < 2 is an input-law error too (a single item has
     no sampling distribution).
  3. STATISTIC. `--statistic` selects the contrast, always B minus A:
       mean    = mean(b) - mean(a)
       median  = median(b) - median(a)
       trimmed = tmean10(b) - tmean10(a), g = floor(0.1*n) dropped per tail
                 (Yuen-style; g = 0 for n < 10, so it equals `mean` there)
       winrate = (#{b_i > a_i} + 0.5 * #{b_i == a_i}) / n
     `winrate` is the paired win rate (0.5 credit for ties) and is the only
     scale-free choice; the others keep the score units.
  4. DETERMINISM. Draws come only from `random.Random(--seed)`; identical
     (inputs, seed, iterations, confidence) => byte-identical JSON. No clock, no
     hash-order dependence, no `PYTHONHASHSEED` sensitivity.
  5. PERCENTILE INTERVAL. Nearest-rank on the sorted B replicates:
     `lo = sorted[ceil(alpha/2 * B) - 1]`, `hi = sorted[ceil((1-alpha/2)*B) - 1]`
     (same rank law as tools/wilson_bootstrap_ci.py), clamped into [0, B-1].
  6. BCA INTERVAL. Bias correction `z0 = ppf(count(rep < obs) / B)`; acceleration
     from the delete-one jackknife of the statistic over items,
     `a = sum((jac_mean - jac_i)^3) / (6 * (sum((jac_mean - jac_i)^2))^(3/2))`.
     Degenerate jackknife (zero spread, e.g. all differences equal) => BCa falls
     back to the percentile interval and reports `"bca_fallback": true`.
     `ppf` is a bisection on `math.erf` (no scipy).
  7. PERMUTATION TEST. `--permutations N` runs the paired sign-flip
     randomisation test on `mean(d_i)` (Edgington 1995): the null is that item
     differences are symmetric about 0, so replicate statistics come from
     random sign flips of the observed differences.
       N = 0  -> test skipped (`permutation.mode == "none"`)
       N = -1 -> EXACT enumeration of all 2^n sign patterns when n <= 15;
                 seed-independent by construction
       N > 0  -> N seeded samples
  8. A PERMUTATION P-VALUE IS NEVER ZERO: `p = (1 + #{|t*| >= |t_obs|}) / (1 + P)`
     (Phipson & Smiles 2010). Two-sided.
  9. DIRECTION / DECISION fields describe the SELECTED interval
     (`--interval percentile|bca`): `ci_excludes_zero`, and for `winrate`
     `ci_excludes_half` (0.5 = no edge). `includes_zero` is the honest inverse.
 10. GATES. `--min-delta F` fails if the observed statistic < F;
     `--ci-positive` fails unless the selected interval's lower bound > 0.
     Gate failure is rc 1 and a single `ci: GATE FAIL ...` stderr line.
     Exit codes: 0 ok, 1 gate fail, 2 CLI/argument error (argparse, or a value
     outside its documented range), 3 input law (parse failure, length
     mismatch, n < 2, unknown --key, non-finite score).
 11. FLOAT CONTRACT. Scores must be finite real numbers (`nan`/`inf` rejected,
     bools coerced per INPUTS); statistics are floats rounded to 12 decimals in
     JSON so the byte-identical determinism claim (LAW 4) is not hostage to
     platform `repr`; no exact-rational claim is made here, unlike
     tools/ece_calculator.py (bootstrap draws are inherently sampled).

SCHEMA: `l3-portfolio/bootstrap-ci/v1` (--json). Text, --markdown and --json
report the same numbers.

COLLISION MAP (why this exists next than the two neighbours)
  * scripts/bootstrap_delta.py - ONE paired JSONL file, mean delta only,
    percentile + BCa, exit 2 when the CI includes 0. No pluggable statistic, no
    permutation test, no exact small-n p-value, no two-file alignment contract.
  * tools/wilson_bootstrap_ci.py - ONE vector, pass rate only, Wilson +
    bootstrap percentile. Not a comparison.
This tool adds: two-source index alignment, mean/median/trimmed/winrate,
delete-one jackknife BCa fallback disclosure, exact-or-sampled sign-flip
permutation p-value with the never-zero correction, and the house rc map.

REFERENCES
  * Edgington, E. S. (1995). Randomization Tests (3rd ed.). - the paired
    sign-flip null used by LAW 7.
    https://www.crcpress.com/Randomization-Tests/Edgington-Strouth/9780824795140
  * Phipson, B. & Smiles, G. K. (2010). "Permutation P-values Should Never Be
    Zero: Calculating Exact P-values", Statistical Applications in Genetics and
    Molecular Biology 9(1). - the +1 correction in LAW 8.
    https://doi.org/10.2202/1544-6115.1585
  * Efron, B. (1987). "Better Bootstrap Confidence Intervals", JASA 82(397).
    - BCa bias-correction/acceleration (LAW 6).
    https://doi.org/10.2307/2289138
  * Yue, L., Li, Z. & Neuhaus, E. (2019). "Statistical Comparison of Two
    Samples", Springer (trimmed/Yuen contrasts, LAW 3).
    https://link.springer.com/book/10.1007/978-981-13-8978-2
  * Miller, E. (1997). "From Intuitively Significant to Difficult to Defend",
    Chance 10(4). - why the fraction of bootstrap replicates beyond 0 is NOT a
    p-value, which is why LAW 7 exists as a separate estimate.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import statistics
import sys
from pathlib import Path
from typing import Any

SCHEMA_ID = "l3-portfolio/bootstrap-ci/v1"
DEFAULT_SEED = 20261231
DEFAULT_ITERS = 5000
DEFAULT_CONFIDENCE = 0.95
STATISTICS = ("mean", "median", "trimmed", "winrate")
INTERVALS = ("percentile", "bca")
TRIM_FRACTION = 0.10
EXACT_MAX_N = 15
ROUND_DP = 12
_SCORE_KEYS = ("score", "value", "correct", "pass", "ok")
_PAIR_A_KEYS = ("a_score", "a", "score_a", "model_a_score")
_PAIR_B_KEYS = ("b_score", "b", "score_b", "model_b_score")


class InputLaw(Exception):
    """A violation of the documented input contract -> exit 3."""


class GateFail(Exception):
    """A decision gate was not met -> exit 1."""


# --------------------------------------------------------------------------- #
# normal quantile (LAW 6)
# --------------------------------------------------------------------------- #
def norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def norm_ppf(p: float) -> float:
    """Inverse standard-normal CDF by bisection on math.erf (stdlib only)."""
    if not 0.0 < p < 1.0:
        raise ValueError(f"norm_ppf needs 0 < p < 1, got {p!r}")
    lo, hi = -12.0, 12.0
    for _ in range(200):
        mid = (lo + hi) / 2.0
        if norm_cdf(mid) < p:
            lo = mid
        else:
            hi = mid
        if hi - lo < 1e-13:
            break
    return (lo + hi) / 2.0


# --------------------------------------------------------------------------- #
# statistics (LAW 3)
# --------------------------------------------------------------------------- #
def trimmed_mean(values: list[float], fraction: float = TRIM_FRACTION) -> float:
    ordered = sorted(values)
    n = len(ordered)
    g = int(math.floor(fraction * n))
    if 2 * g >= n:  # never trim a sample to emptiness
        g = 0
    kept = ordered[g:n - g] if g else ordered
    return sum(kept) / len(kept)


def winrate(a: list[float], b: list[float]) -> float:
    wins = sum(1 for x, y in zip(a, b) if y > x)
    ties = sum(1 for x, y in zip(a, b) if y == x)
    return (wins + 0.5 * ties) / len(a)


def contrast(a: list[float], b: list[float], kind: str) -> float:
    """B minus A under `kind`; requires equal lengths (caller guarantees)."""
    if kind == "mean":
        return statistics.fmean(b) - statistics.fmean(a)
    if kind == "median":
        return statistics.median(b) - statistics.median(a)
    if kind == "trimmed":
        return trimmed_mean(b) - trimmed_mean(a)
    if kind == "winrate":
        return winrate(a, b)
    raise ValueError(f"unknown statistic {kind!r}")


def stat_on_index(a: list[float], b: list[float], idx: list[int], kind: str) -> float:
    return contrast([a[i] for i in idx], [b[i] for i in idx], kind)


# --------------------------------------------------------------------------- #
# input parsing (LAW 2, rc 3)
# --------------------------------------------------------------------------- #
def _num(raw: object, where: str) -> float:
    if isinstance(raw, bool):
        return 1.0 if raw else 0.0
    if isinstance(raw, (int, float)):
        value = float(raw)
    elif isinstance(raw, str):
        token = raw.strip().lower()
        if token in ("true", "yes", "pass", "passed", "ok"):
            return 1.0
        if token in ("false", "no", "fail", "failed", "error"):
            return 0.0
        try:
            value = float(token)
        except ValueError:
            raise InputLaw(f"{where}: not a number: {raw!r}") from None
    else:
        raise InputLaw(f"{where}: expected a number or boolean, got "
                       f"{type(raw).__name__}")
    if not math.isfinite(value):
        raise InputLaw(f"{where}: score must be finite, got {raw!r}")
    return value


def _from_object(rec: dict, where: str, key: str | None) -> float:
    keys = (key,) if key else _SCORE_KEYS
    for name in keys:
        if name in rec:
            return _num(rec[name], f"{where} field {name!r}")
    shown = key if key else "/".join(_SCORE_KEYS)
    raise InputLaw(f"{where}: no score under {shown!r}; keys present: "
                   f"{sorted(rec)}")


def load_scores(path: str, key: str | None) -> list[float]:
    """Numbers from a file / JSON array / JSONL object stream / '-' stdin."""
    if path == "-":
        text, label = sys.stdin.read(), "<stdin>"
    else:
        try:
            text = Path(path).read_text(encoding="utf-8")
        except OSError as exc:
            raise InputLaw(f"{path}: cannot read: {exc.strerror or exc}") from None
        label = path
    stripped = text.lstrip()
    if stripped.startswith("["):
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            raise InputLaw(f"{label}: invalid JSON array (line {exc.lineno}): "
                           f"{exc.msg}") from None
        if not isinstance(data, list):
            raise InputLaw(f"{label}: expected a JSON array")
        return [_num(v, f"{label} element {i}") for i, v in enumerate(data)]
    values: list[float] = []
    for lineno, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        where = f"{label}:{lineno}"
        if line.startswith("{"):
            try:
                rec = json.loads(line)
            except json.JSONDecodeError as exc:
                raise InputLaw(f"{where}: invalid JSON: {exc.msg}") from None
            if not isinstance(rec, dict):
                raise InputLaw(f"{where}: expected an object")
            values.append(_from_object(rec, where, key))
        else:
            values.append(_num(line, where))
    return values


def load_stdin_pairs(key_a: str | None, key_b: str | None) -> tuple[list[float], list[float]]:
    a: list[float] = []
    b: list[float] = []
    for lineno, line in enumerate(sys.stdin, 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        where = f"<stdin>:{lineno}"
        if line.startswith("{"):
            try:
                rec = json.loads(line)
            except json.JSONDecodeError as exc:
                raise InputLaw(f"{where}: invalid JSON: {exc.msg}") from None
            if not isinstance(rec, dict):
                raise InputLaw(f"{where}: expected an object")
            a.append(_pick_pair(rec, where, key_a or "a", _PAIR_A_KEYS))
            b.append(_pick_pair(rec, where, key_b or "b", _PAIR_B_KEYS))
        else:
            parts = line.replace(",", " ").split()
            if len(parts) != 2:
                raise InputLaw(f"{where}: expected two numbers (a then b), "
                               f"got {len(parts)} token(s)")
            a.append(_num(parts[0], f"{where} a"))
            b.append(_num(parts[1], f"{where} b"))
    return a, b


def _pick_pair(rec: dict, where: str, key: str, defaults: tuple[str, ...]) -> float:
    for name in (key,) + tuple(k for k in defaults if k != key):
        if name in rec:
            return _num(rec[name], f"{where} field {name!r}")
    raise InputLaw(f"{where}: no score for {key!r}; keys present: {sorted(rec)}")


def check_aligned(a: list[float], b: list[float]) -> int:
    if len(a) != len(b):
        raise InputLaw(f"alignment law: sources have different item counts "
                       f"({len(a)} vs {len(b)}); index pairing forbids silent "
                       f"truncation")
    if len(a) < 2:
        raise InputLaw(f"alignment law: need at least 2 paired items, got {len(a)}")
    return len(a)


# --------------------------------------------------------------------------- #
# bootstrap (LAW 1, 4, 5, 6)
# --------------------------------------------------------------------------- #
def paired_bootstrap(a: list[float], b: list[float], kind: str, n: int,
                     seed: int, iterations: int) -> tuple[list[float], float]:
    rng = random.Random(seed)
    reps: list[float] = []
    obs = contrast(a, b, kind)
    for _ in range(iterations):
        idx = [rng.randrange(n) for _ in range(n)]
        reps.append(stat_on_index(a, b, idx, kind))
    return reps, obs


def percentile_bounds(reps: list[float], confidence: float) -> tuple[float, float]:
    ordered = sorted(reps)
    total = len(ordered)
    alpha = 1.0 - confidence
    lo_rank = max(0, min(total - 1, math.ceil(alpha / 2.0 * total) - 1))
    hi_rank = max(0, min(total - 1, math.ceil((1.0 - alpha / 2.0) * total) - 1))
    return ordered[lo_rank], ordered[hi_rank]


def jackknife_accel(a: list[float], b: list[float], kind: str,
                    n: int) -> tuple[float, bool]:
    """(acceleration, degenerate_flag) from the delete-one jackknife (LAW 6)."""
    loo = [contrast(*(a[:i] + a[i + 1:], b[:i] + b[i + 1:]), kind)
           for i in range(n)]
    jack_mean = statistics.fmean(loo)
    dev = [jack_mean - value for value in loo]
    s2 = sum(d * d for d in dev)
    if s2 <= 0.0:
        return 0.0, True
    s3 = sum(d ** 3 for d in dev)
    return s3 / (6.0 * s2 ** 1.5), False


def bca_bounds(reps: list[float], obs: float, confidence: float,
               accel: float) -> tuple[float, float]:
    total = len(reps)
    below = sum(1 for value in reps if value < obs)
    frac = min(1.0 - 1.0 / total, max(1.0 / total, below / total))
    z0 = norm_ppf(frac)
    alpha = 1.0 - confidence
    ordered = sorted(reps)
    out = []
    for tail in (alpha / 2.0, 1.0 - alpha / 2.0):
        z = norm_ppf(tail)
        adjusted = norm_cdf(z0 + (z0 + z) / (1.0 - accel * z))
        rank = int(math.ceil(adjusted * total)) - 1
        out.append(ordered[max(0, min(total - 1, rank))])
    return out[0], out[1]


# --------------------------------------------------------------------------- #
# sign-flip permutation test (LAW 7, 8)
# --------------------------------------------------------------------------- #
def permutation_test(diffs: list[float], permutations: int,
                     seed: int) -> dict[str, Any]:
    obs = statistics.fmean(diffs)
    n = len(diffs)
    if permutations == 0:
        return {"mode": "none", "permutations": 0, "p_value": None,
                "observed": obs, "two_sided": True}
    if permutations < 0:
        if n > EXACT_MAX_N:
            raise InputLaw(f"permutations=exact needs n <= {EXACT_MAX_N}, got {n}; "
                           f"use a positive --permutations count instead")
        total_sum = math.fsum(diffs)
        sums = [0.0]
        for d in diffs:  # all 2^n subset sums
            sums = sums + [s + d for s in sums]
        # flip pattern S flips exactly the items in S: t = (2*sum_S - D) / n
        count = sum(1 for u in sums if abs(2.0 * u - total_sum)
                    >= abs(total_sum) - 1e-12)
        total = len(sums)
        p = (1 + count) / (1 + total)
        return {"mode": "exact", "permutations": total, "p_value": p,
                "observed": obs, "two_sided": True}
    rng = random.Random(seed ^ 0x5F3759DF)
    count = 0
    for _ in range(permutations):
        t = sum(d if rng.getrandbits(1) else -d for d in diffs) / n
        if abs(t) >= abs(obs) - 1e-12:
            count += 1
    p = (1 + count) / (1 + permutations)
    return {"mode": "sampled", "permutations": permutations, "p_value": p,
            "observed": obs, "two_sided": True}


# --------------------------------------------------------------------------- #
# report (LAW 9, 10)
# --------------------------------------------------------------------------- #
def r(value: float) -> float:
    return round(float(value), ROUND_DP)


def build_report(a: list[float], b: list[float], kind: str, seed: int,
                 iterations: int, confidence: float, interval: str,
                 permutation: dict[str, Any], labels: tuple[str, str],
                 sources: tuple[str, str]) -> dict[str, Any]:
    n = len(a)
    reps, obs = paired_bootstrap(a, b, kind, n, seed, iterations)
    p_lo, p_hi = percentile_bounds(reps, confidence)
    accel, degenerate = jackknife_accel(a, b, kind, n)
    se = statistics.pstdev(reps)
    point_mass = se <= 1e-12  # BCa undefined on identical replicates
    fell_back = degenerate or point_mass
    if fell_back:
        b_lo, b_hi = p_lo, p_hi
    else:
        b_lo, b_hi = bca_bounds(reps, obs, confidence, accel)
    lo, hi = (p_lo, p_hi) if interval == "percentile" else (b_lo, b_hi)
    diffs = [y - x for x, y in zip(a, b)]
    report: dict[str, Any] = {
        "schema": SCHEMA_ID,
        "n": n,
        "labels": list(labels),
        "sources": list(sources),
        "statistic": kind,
        "interval": interval,
        "seed": seed,
        "iterations": iterations,
        "confidence": confidence,
        "observed": r(obs),
        "a": _side(a),
        "b": _side(b),
        "diff": {
            "mean": r(statistics.fmean(diffs)),
            "sd": r(statistics.pstdev(diffs)),
            "median": r(statistics.median(diffs)),
            "min": r(min(diffs)),
            "max": r(max(diffs)),
            "n_positive": sum(1 for d in diffs if d > 0),
            "n_negative": sum(1 for d in diffs if d < 0),
            "n_ties": sum(1 for d in diffs if d == 0),
            "winrate": r(winrate(a, b)),
        },
        "bootstrap": {
            "se": r(se),
            "percentile": {"lo": r(p_lo), "hi": r(p_hi), "width": r(p_hi - p_lo)},
            "bca": {"lo": r(b_lo), "hi": r(b_hi), "width": r(b_hi - b_lo),
                    "acceleration": r(accel), "fallback": fell_back},
        },
        "permutation": {**permutation,
                        "p_value": None if permutation["p_value"] is None
                        else r(permutation["p_value"])},
        "decision": {
            "direction": "b_better" if obs > 0 else ("a_better" if obs < 0 else "tie"),
            "ci_excludes_zero": bool(lo > 0.0 or hi < 0.0),
            "includes_zero": bool(lo <= 0.0 <= hi),
            "ci_excludes_half": (bool(lo > 0.5 or hi < 0.5) if kind == "winrate"
                                 else None),
        },
    }
    return report


def _side(values: list[float]) -> dict[str, float]:
    return {"n": len(values), "mean": r(statistics.fmean(values)),
            "sd": r(statistics.pstdev(values)),
            "median": r(statistics.median(values)),
            "min": r(min(values)), "max": r(max(values))}


def selected_bounds(report: dict[str, Any]) -> tuple[float, float]:
    boot: dict[str, Any] = report["bootstrap"]
    block: dict[str, Any] = boot["percentile"] if report["interval"] == "percentile" else boot["bca"]
    return float(block["lo"]), float(block["hi"])


def to_markdown(report: dict[str, Any]) -> str:
    lo, hi = selected_bounds(report)
    boot: dict[str, Any] = report["bootstrap"]
    p_lo, p_hi = boot["percentile"]["lo"], boot["percentile"]["hi"]
    b_lo, b_hi = boot["bca"]["lo"], boot["bca"]["hi"]
    sel = " (selected)"
    pw = sel if report["interval"] == "percentile" else ""
    bw = sel if report["interval"] == "bca" else ""
    lines = [
        f"# Paired bootstrap CI ({report['statistic']}, B = {report['iterations']},"
        f" seed = {report['seed']})",
        "",
        f"n = {report['n']} paired items; contrast **{report['labels'][1]} minus "
        f"{report['labels'][0]}** at {report['confidence']:.0%} confidence.",
        "",
        "| Quantity | Value |",
        "|---|---|",
        f"| observed {report['statistic']} (B-A) | {report['observed']:+.4f} |",
        f"| bootstrap SE | {boot['se']:.4f} |",
        f"| percentile CI{pw} | [{float(p_lo):.4f}, {float(p_hi):.4f}] |",
        f"| BCa CI{bw} | [{float(b_lo):.4f}, {float(b_hi):.4f}] |",
    ]
    if boot["bca"]["fallback"]:
        lines.append("| BCa note | degenerate/point-mass replicates - "
                     "fell back to percentile |")
    perm = report["permutation"]
    if perm["mode"] != "none":
        p = float(perm["p_value"])
        lines.append(f"| sign-flip p ({perm['mode']}, {perm['permutations']}) | "
                     f"{p:.5f} |")
    else:
        lines.append("| sign-flip p | not requested |")
    d = report["diff"]
    lines += [
        f"| items B>A / A>B / ties | {d['n_positive']} / {d['n_negative']} / "
        f"{d['n_ties']} |",
        f"| CI excludes 0 | {'yes' if report['decision']['ci_excludes_zero'] else 'no'} |",
        "",
        f"Direction: **{report['decision']['direction']}**.",
    ]
    return "\n".join(lines) + "\n"


def render_text(report: dict[str, object]) -> str:
    lo, hi = selected_bounds(report)
    kind = report["statistic"]
    la, lb = report["labels"]
    unit = "win rate" if kind == "winrate" else kind
    out = [
        f"paired bootstrap {unit} - {lb} minus {la} over n={report['n']} items",
        f"  statistic   {kind}",
        f"  observed    {float(report['observed']):+.6f}",
        f"  {la:<10} mean {float(report['a']['mean']):.6f}  sd {float(report['a']['sd']):.6f}"
        f"  median {float(report['a']['median']):.6f}",
        f"  {lb:<10} mean {float(report['b']['mean']):.6f}  sd {float(report['b']['sd']):.6f}"
        f"  median {float(report['b']['median']):.6f}",
        f"  diffs       +{report['diff']['n_positive']} / "
        f"-{report['diff']['n_negative']} / ={report['diff']['n_ties']}"
        f"  (win rate {float(report['diff']['winrate']):.4f})",
        f"  bootstrap   B={report['iterations']} seed={report['seed']}"
        f"  se {float(report['bootstrap']['se']):.6f}",
        f"  percentile  [{float(report['bootstrap']['percentile']['lo']):.6f},"
        f" {float(report['bootstrap']['percentile']['hi']):.6f}]",
        f"  bca         [{float(report['bootstrap']['bca']['lo']):.6f},"
        f" {float(report['bootstrap']['bca']['hi']):.6f}]"
        f"{'  (fallback = percentile: degenerate jackknife or point mass)' if report['bootstrap']['bca']['fallback'] else ''}",
        f"  selected    {report['interval']}"
        f" [{lo:.6f}, {hi:.6f}] excludes 0:"
        f" {report['decision']['ci_excludes_zero']}",
    ]
    perm = report["permutation"]
    if perm["mode"] == "none":
        out.append("  permutation none (pass --permutations N or --permutations exact)")
    else:
        out.append(f"  permutation {perm['mode']} p={float(perm['p_value']):.5f}"
                   f" over {perm['permutations']} sign patterns")
    out.append(f"direction   {report['decision']['direction']}")
    return "\n".join(out)


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="bootstrap_ci.py",
        description="Seeded paired bootstrap CI comparing two benchmark score "
                    "vectors (percentile + BCa, optional sign-flip permutation "
                    "p-value). Zero-dep, offline, deterministic.")
    parser.add_argument("source_a", nargs="?", default="-",
                        help="A scores: numbers file, JSON array, JSONL, or '-' "
                             "for stdin (default '-')")
    parser.add_argument("source_b", nargs="?",
                        help="B scores (same shapes). Omit with --stdin-pairs to"
                             " read one paired stream instead.")
    parser.add_argument("--stdin-pairs", action="store_true",
                        help="read a/b pairs from a single stdin stream "
                             "(JSONL or two numbers per line)")
    parser.add_argument("--key", default=None,
                        help="JSONL field holding the score (default tries "
                             "score, value, correct, pass, ok)")
    parser.add_argument("--statistic", choices=STATISTICS, default="mean",
                        help="contrast type (default mean)")
    parser.add_argument("--interval", choices=INTERVALS, default="percentile",
                        help="interval used for the decision/gate (default percentile)")
    parser.add_argument("--iterations", type=int, default=DEFAULT_ITERS,
                        help=f"bootstrap replicates B (default {DEFAULT_ITERS})")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED,
                        help=f"RNG seed (default {DEFAULT_SEED})")
    parser.add_argument("--confidence", type=float, default=DEFAULT_CONFIDENCE,
                        help=f"coverage in (0,1) (default {DEFAULT_CONFIDENCE})")
    parser.add_argument("--permutations", default="0",
                        help="sign-flip permutation replicates: 0 = skip, "
                             "'exact' = all 2^n patterns when n <= %d, or a count"
                             % EXACT_MAX_N)
    parser.add_argument("--labels", default="A,B",
                        help="comma-separated vector names (default 'A,B')")
    parser.add_argument("--min-delta", type=float, default=None, metavar="F",
                        help="gate: fail (rc 1) if observed statistic < F")
    parser.add_argument("--ci-positive", action="store_true",
                        help="gate: fail (rc 1) unless the selected CI lower "
                             "bound > 0")
    parser.add_argument("--json", action="store_true",
                        help=f"emit schema {SCHEMA_ID} on stdout")
    parser.add_argument("--json-out", metavar="PATH", default=None,
                        help="also write the JSON report to PATH")
    parser.add_argument("--markdown", action="store_true",
                        help="emit a Markdown report instead of text")
    parser.add_argument("--quiet", action="store_true",
                        help="suppress the human report (gates still apply)")
    return parser


def _permutations_arg(raw: str) -> int:
    token = str(raw).strip().lower()
    if token in ("exact", "all", "-1"):
        return -1
    try:
        value = int(token)
    except ValueError:
        raise ValueError("--permutations must be 'exact' or an integer >= 0") from None
    if value < 0:
        raise ValueError("--permutations must be 'exact' or an integer >= 0")
    return value


def run(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.stdin_pairs and args.source_b is not None:
        parser.error("--stdin-pairs reads both vectors; do not pass source_b")
    if not args.stdin_pairs and args.source_b is None:
        parser.error("two sources are required (or --stdin-pairs)")
    if args.iterations < 2:
        parser.error("--iterations must be >= 2")
    if not 0.0 < args.confidence < 1.0:
        parser.error("--confidence must be strictly between 0 and 1")
    try:
        permutations = _permutations_arg(args.permutations)
    except ValueError as exc:
        parser.error(str(exc))
    parts = [p.strip() for p in args.labels.split(",")]
    if len(parts) != 2 or not all(parts):
        parser.error("--labels needs exactly two comma-separated names")
    la, lb = parts

    try:
        if args.stdin_pairs:
            a, b = load_stdin_pairs(None, None)
            sources = ("<stdin>", "<stdin>")
        else:
            a = load_scores(args.source_a, args.key)
            b = load_scores(args.source_b, args.key)
            sources = (args.source_a, args.source_b)
        check_aligned(a, b)
        perm = permutation_test([y - x for x, y in zip(a, b)], permutations, args.seed)
        report = build_report(a, b, args.statistic, args.seed, args.iterations,
                              args.confidence, args.interval, perm,
                              (la, lb), sources)
    except InputLaw as exc:
        print(f"ci: {exc}", file=sys.stderr)
        return 3

    payload = json.dumps(report, sort_keys=True, separators=(",", ":"))
    if args.json_out:
        try:
            Path(args.json_out).write_text(payload + "\n", encoding="utf-8")
        except OSError as exc:
            print(f"ci: cannot write {args.json_out}: {exc.strerror or exc}",
                  file=sys.stderr)
            return 3
    if args.json:
        print(payload)
    elif args.markdown:
        sys.stdout.write(to_markdown(report))
    elif not args.quiet:
        print(render_text(report))

    lo, _ = selected_bounds(report)
    try:
        if args.min_delta is not None and float(report["observed"]) < args.min_delta:
            raise GateFail(f"observed {args.statistic} {float(report['observed']):.4f}"
                           f" < --min-delta {args.min_delta:.4f}")
        if args.ci_positive and not lo > 0.0:
            raise GateFail(f"{args.interval} CI lower bound {lo:.4f} is not > 0 "
                           f"(observed {float(report['observed']):.4f})")
    except GateFail as exc:
        print(f"ci: GATE FAIL {exc}", file=sys.stderr)
        return 1
    return 0


def main(argv: list[str] | None = None) -> int:
    try:
        return run(argv)
    except BrokenPipeError:  # piped to head
        return 0


if __name__ == "__main__":
    sys.exit(main())
