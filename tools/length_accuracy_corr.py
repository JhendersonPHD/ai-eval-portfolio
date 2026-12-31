#!/usr/bin/env python3
"""Length <-> accuracy correlation and binned-accuracy reporting over eval runs.

Question answered: does prompt/response length predict pass rate in my run,
and how sharply? Per-item JSONL in; Pearson r, tie-corrected Spearman rho,
tie-corrected Kendall tau-b (each with a 95% interval and two-tailed p),
Wilson-interval accuracy per length bin, and a Cochran-Armitage trend test
out. Text, Markdown, JSON and an accessible standalone SVG reporting modes.

WHAT THIS IS NOT
----------------
``scripts/rank_corr.py`` correlates a model's continuous prediction against a
continuous gold score (scorer accuracy). ``scripts/length_bias.py`` checks
whether a JUDGE prefers longer answers in pairwise preference data. Neither
consumes per-item pass/fail against a length column, and neither bins accuracy
with confidence intervals. This tool owns the length x binary-outcome axis.

LAWS
----
L1  CONTRACT. One JSON object per line (a bare array of objects, or a wrapper
    {rows|items|records|results|samples: [...]}, is also accepted). A row needs
    a length and a binary outcome. Length aliases chosen by ``--which``
    (prompt | response | total) or by ``--length-field``; outcome aliases
    passed/pass/is_pass/correct/is_correct/ok/success/outcome/binary_score
    (bool, 0/1, or the strings pass/fail/true/false/yes/no/correct/incorrect),
    or ``--outcome-field``. Booleans are legal outcomes and ILLEGAL lengths.
    Non-finite numbers refused. Every parse error names the line.
    rc 2 contract/usage, rc 3 empty, rc 0/1 clean/gated.

L2  LENGTH IS FINITE AND >= 0. Negative length is a contract error, never an
    absolute value. Zero-length rows are kept and reported (0-token prompts are
    real data). Length min/median/mean/max ship in the payload.

L3  MIXED GRANULARITY IS AN ERROR. Rows are either ALL item-level
    (length + outcome) or ALL aggregate (length + passes + n). Mixing them
    would silently double-count: a group of 50 averaged with a singleton.

L4  AGGREGATED INPUT IS FLAGGED, NEVER DRESSED AS ITEM-LEVEL. Aggregate rows
    give an ECOLOGICAL correlation (group proportions weighted by n) that can
    differ materially from the item-level value; significance uses the number
    of GROUPS, not summed n; Spearman/tau are skipped (no item order); the
    warning ships in every output and ``aggregated: true`` gates the report.

L5  SPEARMAN IS PEARSON ON AVERAGE (MID) RANKS. Equal values share the mean of
    the ranks they span; naive ordering inflates rho. Kendall tau-b is
    (C-D)/sqrt((C+D+Tx)(C+D+Ty)) with the tie-corrected variance of S under
    H0 for its z. tau-b is O(n^2): skipped above ``--max-tau-n`` with a note.

L6  A CONSTANT COLUMN HAS NO CORRELATION, AND THAT IS NOT ZERO. Undefined
    r/rho/tau -> null plus a note. 0.0 is the positive claim "no linear
    relationship"; null is "cannot say". A gate reading null FAILS.

L7  P-VALUES ARE REAL DISTRIBUTIONS. Pearson/Spearman: t = r*sqrt((n-2)/(1-r^2))
    on n-2 df via the continued-fraction regularised incomplete beta.
    Kendall: normal approximation on tie-corrected var(S). Interval: Fisher
    z with se 1/sqrt(n-3), emitted only when n >= 4 and |r| < 1. Spearman
    shares the Fisher-z form (standard practice, slightly anti-conservative
    under heavy ties) - disclosed in caveats; ``--boot K`` adds a
    deterministic item-resample percentile interval as the model-free check.

L8  BINS USE EXCLUSIVE-UPPER EDGES. ``--bins K`` = length quantiles (ties
    collapse K to fewer real bins, reported); ``--edges a,b,c`` = explicit
    ascending cuts. Bucket i is [e_{i-1}, e_i), first open below, last open
    above. Every bin: n, passes, accuracy, Wilson CI, mean length. Empty bins
    dropped and counted; ``--min-bin-n`` pools thin bins into `other (thin
    bins pooled)` so one item cannot masquerade as a trend.

L9  TREND = COCHRAN-ARMITAGE over bin ordinal scores:
    Z = sum b_i (a_i - n_i p) / sqrt(V),
    V = p(1-p) * (n * sum n_i b_i^2 - (sum n_i b_i)^2) / (n (n - 1)).
    Needs >= 3 populated bins and 0 < overall p < 1, else skipped with a note.
    If its sign disagrees with Spearman rho, the disagreement is REPORTED
    (binning fighting raw order), never hidden.

L10 SELF-AUDIT. ``--check`` recomputes from raw rows: row/item/pass sums,
    length min/max, both correlations (and p via L7), tau-b, per-bin n/k/acc/
    Wilson; with ``--svg`` it parses the figure: one bar per printed bin, no
    nan/inf in geometry, every bin label present in the drawing and in
    <desc>, title/desc/describedby wiring resolves, no script/handler markup.
    Mismatches exit 1.

USAGE
-----
    tools/length_accuracy_corr.py run.jsonl --which prompt --bins 8 \
        --markdown --svg bins.svg --check
    tools/length_accuracy_corr.py --generate 120 --seed 7 | \
        tools/length_accuracy_corr.py - --json

PROVENANCE (live-checked 2026-12-31 via web search; wave record carries the
fetch-tier failures): arxiv.org/abs/2307.11088 + aclanthology.org/2024.acl-
long.776.pdf (L-Eval: metrics fail to correlate with humans without length
control); arxiv.org/abs/2404.04475 (length-controlled AlpacaEval);
aclanthology.org/2025.findings-emnlp.1264 (context length alone degrades
performance despite perfect retrieval); arxiv.org/html/2407.01085v2 (preference
labels spuriously favour longer). Wilson 1927 JASA 22:209-212; Cochran 1954 /
Armitage 1955 trend test; Kendall 1938; incomplete beta per Numerical Recipes
betacf/betai.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import re
import sys
from typing import Any, Iterable, Optional, Sequence

VERSION = "1.0.0"
SCHEMA = "l3-portfolio/length-accuracy-corr/v1"
XMLNS = "http://www.w3.org/2000/svg"
ID_RE = re.compile(r"[A-Za-z][A-Za-z0-9_-]*$")

PROTECTED_ROOTS = ("/home/jonathon/ZWork", "/home/jonathon/Probate")

# Panel constants shared with svg_radar_chart.py (docs/chart-palette-a11y.md).
PAGE = "#0d1117"
CARD = "#161b22"
GRID = "#30363d"
TEXT = "#e6edf3"           # 16.02:1 vs PAGE / 15.4:1 vs CARD
TICK = "#9fb0c6"
BAR = "#56B4E9"            # Okabe-Ito sky: 6.55:1 vs PAGE (SC 1.4.11 >= 3:1)
BAR_POOLED = "#009E73"     # blgreen for the pooled `other` row

Z_TABLE = {"90": 1.6448536269514722, "95": 1.959963984540054,
           "99": 2.5758293035489004}

PROMPT_KEYS = ("prompt_len", "prompt_length", "prompt_tokens", "input_len",
               "input_tokens", "n_input_tokens", "prompt_chars",
               "n_prompt_tokens")
RESPONSE_KEYS = ("response_len", "response_length", "output_len", "len",
                 "output_tokens", "completion_tokens", "generated_tokens",
                 "n_output_tokens", "response_tokens", "completion_length")
TOTAL_KEYS = ("total_len", "total_tokens", "n_tokens", "tokens", "length",
              "num_tokens", "chars", "doc_len", "context_len")
WHICH_KEYS = {"prompt": PROMPT_KEYS, "response": RESPONSE_KEYS,
              "total": TOTAL_KEYS}

PASS_KEYS = ("passed", "pass", "is_pass", "correct", "is_correct", "ok",
             "success", "outcome", "binary_score")
SCORE_KEYS = ("score", "verdict_score")
AGG_K_KEYS = ("passes", "n_pass", "k")
DOC_LIST_KEYS = ("rows", "items", "records", "results", "samples")

STR_TRUE = {"1", "true", "pass", "passed", "correct", "ok", "yes"}
STR_FALSE = {"0", "false", "fail", "failed", "incorrect", "no"}


class ContractError(Exception):
    """Input violates L1-L4 -> exit 2."""


class EmptyData(Exception):
    """No usable rows -> exit 3."""


def _guard_path(path: str, kind: str) -> None:
    for root in PROTECTED_ROOTS:
        if path == root or path.startswith(root + "/"):
            raise ContractError(f"{kind} under protected archive {root} is refused")


# ---------------------------------------------------------------------------
# loading (L1-L3)
# ---------------------------------------------------------------------------

def _finite(value: Any, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ContractError(f"{field} must be a number, got {value!r}")
    v = float(value)
    if not math.isfinite(v):
        raise ContractError(f"{field} must be finite, got {value!r}")
    return v


def _binary(value: Any) -> int:
    if isinstance(value, bool):
        return 1 if value else 0
    if isinstance(value, (int, float)) and math.isfinite(float(value)):
        if float(value) in (0.0, 1.0):
            return int(value)
        raise ContractError(
            f"outcome must be 0/1/bool/pass/fail, got {value!r}; continuous "
            "scores belong to scripts/rank_corr.py")
    if isinstance(value, str):
        s = value.strip().lower()
        if s in STR_TRUE:
            return 1
        if s in STR_FALSE:
            return 0
    raise ContractError(f"unrecognised outcome {value!r}")


def _iter_docs(text: str, lineno_map: bool = False) -> Iterable[tuple[int, dict]]:
    stripped = text.strip()
    if not stripped:
        return
    if stripped[0] in "[{":
        try:
            obj = json.loads(stripped)
        except json.JSONDecodeError:
            obj = None
        if isinstance(obj, list):
            for i, d in enumerate(obj, 1):
                if isinstance(d, dict):
                    yield i, d
            return
        if isinstance(obj, dict):
            for key in DOC_LIST_KEYS:
                if isinstance(obj.get(key), list):
                    for i, d in enumerate(obj[key], 1):
                        if isinstance(d, dict):
                            yield i, d
                    return
            yield 1, obj
            return
    for lineno, line in enumerate(stripped.splitlines(), 1):
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ContractError(f"line {lineno}: invalid JSON: {exc.msg}") from exc
        if not isinstance(obj, dict):
            raise ContractError(f"line {lineno}: expected an object")
        yield lineno, obj


def normalize_rows(text: str, which: str, length_field: Optional[str],
                   outcome_field: Optional[str]) -> tuple[list[dict], list[str]]:
    aliases = ([length_field] if length_field else []) + list(WHICH_KEYS[which])
    okeys = ([outcome_field] if outcome_field else []) + list(PASS_KEYS)
    notes: list[str] = []
    rows: list[dict] = []
    continuous_hint = False
    for lineno, doc in _iter_docs(text):
        raw_len = next((doc[k] for k in aliases if k in doc), None)
        if raw_len is None:
            raise ContractError(
                f"line {lineno}: no {which} length field (tried: "
                + ", ".join(aliases) + ")")
        length = _finite(raw_len, f"line {lineno}: length")
        if length < 0:
            raise ContractError(f"line {lineno}: length must be >= 0, got {length:g}")

        raw_n = doc.get("n")
        raw_k = next((doc[k] for k in AGG_K_KEYS if k in doc), None)
        if raw_n is not None or raw_k is not None:
            if raw_n is None or raw_k is None:
                raise ContractError(
                    f"line {lineno}: aggregate rows need BOTH `n` and "
                    "`passes` (partial aggregate mixes granularities, L3)")
            n = _finite(raw_n, f"line {lineno}: n")
            k = _finite(raw_k, f"line {lineno}: passes")
            if n <= 0 or k < 0 or k > n:
                raise ContractError(
                    f"line {lineno}: need 0 <= passes <= n with n > 0, "
                    f"got passes={k:g} n={n:g}")
            if n != round(n) or k != round(k):
                raise ContractError(f"line {lineno}: n and passes must be whole")
            label = doc.get("label", doc.get("bin"))
            rows.append({"length": length, "n": int(round(n)),
                         "k": int(round(k)),
                         "label": (str(label) if label is not None else
                                   f"len {length:g}")})
            continue

        raw_out = next((doc[k] for k in okeys if k in doc), None)
        if raw_out is None:
            for sk in SCORE_KEYS:
                if sk in doc:
                    raw_out = doc[sk]
                    try:
                        _binary(raw_out)
                    except ContractError:
                        continuous_hint = True
                        raise ContractError(
                            f"line {lineno}: `{sk}` values are not 0/1; a "
                            "continuous score is rank_corr.py's job, not this "
                            "tool's (L1)") from None
                    notes.append(f"line {lineno}: outcome read from `{sk}` "
                                 "(all values were 0/1)")
                    break
        if raw_out is None:
            raise ContractError(
                f"line {lineno}: no outcome field (tried: "
                + ", ".join(okeys + list(SCORE_KEYS)) + ")")
        rows.append({"length": length, "passed": _binary(raw_out)})
    if not rows:
        raise EmptyData("no usable rows (every document lacked the contract)")
    if continuous_hint:
        raise ContractError("scores are continuous; use scripts/rank_corr.py")
    agg = sum(1 for r in rows if "n" in r)
    if 0 < agg < len(rows):
        raise ContractError(
            f"mixed granularity: {agg} of {len(rows)} rows are aggregates with "
            "`n`; provide all item rows or all group rows (L3)")
    return rows, notes


def load_rows(path: str, which: str, length_field: Optional[str],
              outcome_field: Optional[str]) -> tuple[list[dict], list[str]]:
    if path == "-":
        text = sys.stdin.read()
    else:
        _guard_path(path, "input path")
        try:
            with open(path, encoding="utf-8") as fh:
                text = fh.read()
        except OSError as exc:
            raise ContractError(
                f"cannot read {path}: {exc.strerror or exc}") from exc
    if text.strip().lower() in ("[]", "{}"):
        raise EmptyData("input is an empty document")
    return normalize_rows(text, which, length_field, outcome_field)



# ---------------------------------------------------------------------------
# statistics (L5-L9)
# ---------------------------------------------------------------------------

def average_ranks(values: Sequence[float]) -> list[float]:
    """Midranks: equal values share the mean of the ranks they span."""
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        mid = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            ranks[order[k]] = mid
        i = j + 1
    return ranks


def pearson(xs: Sequence[float], ys: Sequence[float],
            ws: Optional[Sequence[float]] = None) -> Optional[float]:
    if len(xs) < 2:
        return None
    n = len(xs)
    w = [1.0] * n if ws is None else [float(v) for v in ws]
    tot = sum(w)
    if tot <= 0:
        return None
    mx = sum(a * b for a, b in zip(w, xs)) / tot
    my = sum(a * b for a, b in zip(w, ys)) / tot
    sxx = sum(ww * (x - mx) ** 2 for ww, x in zip(w, xs))
    syy = sum(ww * (y - my) ** 2 for ww, y in zip(w, ys))
    if sxx <= 0.0 or syy <= 0.0:
        return None                        # L6 undefined, never 0.0
    sxy = sum(ww * (x - mx) * (y - my) for ww, x, y in zip(w, xs, ys))
    r = sxy / math.sqrt(sxx * syy)
    return max(-1.0, min(1.0, r))


def spearman(xs: Sequence[float], ys: Sequence[float],
             ws: Optional[Sequence[float]] = None) -> Optional[float]:
    if len(xs) < 2:
        return None
    return pearson(average_ranks(xs), average_ranks(ys), ws)


def _tie_sizes(values: Sequence[float]) -> list[int]:
    sizes: dict[float, int] = {}
    for v in values:
        sizes[v] = sizes.get(v, 0) + 1
    return [c for c in sizes.values() if c > 1]


def kendall_tau_b(xs: Sequence[float], ys: Sequence[float]) -> Optional[dict]:
    n = len(xs)
    if n < 3:
        return None
    conc = disc = 0
    tx = [0] * n            # per-element tie partners counted once per side
    ty = [0] * n
    for i in range(n - 1):
        for j in range(i + 1, n):
            dx = xs[j] - xs[i]
            dy = ys[j] - ys[i]
            if dx == 0 and dy == 0:
                tx[i] += 1
                ty[i] += 1
            elif dx == 0:
                tx[i] += 1
            elif dy == 0:
                ty[i] += 1
            elif (dx > 0) == (dy > 0):
                conc += 1
            else:
                disc += 1
    ties_x = sum(tx)
    ties_y = sum(ty)
    n0 = n * (n - 1) / 2.0
    denom = math.sqrt((n0 - ties_x) * (n0 - ties_y))
    if denom <= 0:
        return None                        # degenerate column -> L6
    s = conc - disc
    var = n * (n - 1) * (2 * n + 5)
    for group in _tie_sizes(xs) + _tie_sizes(ys):
        var -= group * (group - 1) * (2 * group + 5)
    var /= 18.0
    z = s / math.sqrt(var) if var > 0 else None
    return {"tau_b": s / denom, "concordant": conc, "discordant": disc,
            "tied_pairs_x": ties_x, "tied_pairs_y": ties_y,
            "z": None if z is None else round(z, 6),
            "p": None if z is None else round(math.erfc(abs(z) / math.sqrt(2.0)), 8)}


def _betacf(a: float, b: float, x: float) -> float:
    """Modified Lentz continued fraction (NR betaic)."""
    maxit, eps, fpmin = 300, 3e-14, 1e-300
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < fpmin:
        d = fpmin
    d = 1.0 / d
    h = d
    for m in range(1, maxit + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < fpmin:
            d = fpmin
        c = 1.0 + aa / c
        if abs(c) < fpmin:
            c = fpmin
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < fpmin:
            d = fpmin
        c = 1.0 + aa / c
        if abs(c) < fpmin:
            c = fpmin
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < eps:
            break
    return h


def betainc(a: float, b: float, x: float) -> float:
    """Regularised incomplete beta I_x(a,b) (NR betai)."""
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    logbt = (math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
             + a * math.log(x) + b * math.log1p(-x))
    bt = math.exp(logbt)
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * _betacf(a, b, x) / a
    return 1.0 - bt * _betacf(b, a, 1.0 - x) / b


def t_p_two_tailed(t: float, df: int) -> Optional[float]:
    if df <= 0 or not math.isfinite(t):
        return None
    return betainc(df / 2.0, 0.5, df / (df + t * t))


def corr_inference(r: Optional[float], n: int, zq: float) -> dict:
    out: dict = {"n": n, "r": None if r is None else round(r, 6),
                 "t": None, "df": None, "p": None, "ci": None}
    if r is None or n < 3:
        return out
    out["df"] = n - 2
    denom = 1.0 - r * r
    if denom <= 1e-15:
        out["t"] = None                    # perfect correlation: p ~ 0
        out["p"] = 0.0
    else:
        t = r * math.sqrt((n - 2) / denom)
        out["t"] = round(t, 6)
        p = t_p_two_tailed(t, n - 2)
        out["p"] = None if p is None else round(p, 8)
    if n >= 4 and abs(r) < 1.0:            # L7 Fisher z needs n >= 4
        z = math.atanh(r)
        se = 1.0 / math.sqrt(n - 3)
        out["ci"] = [round(math.tanh(z - zq * se), 6),
                     round(math.tanh(z + zq * se), 6)]
    return out


def wilson_ci(k: int, n: int, z: float) -> tuple[float, float]:
    if n <= 0:
        return (0.0, 0.0)
    p = k / n
    denom = 1.0 + z * z / n
    center = p + z * z / (2.0 * n)
    half = z * math.sqrt(p * (1.0 - p) / n + z * z / (4.0 * n * n))
    lo, hi = (center - half) / denom, (center + half) / denom
    if k == n:
        hi = 1.0                         # exact root of the score quadratic
    return (max(0.0, lo), min(1.0, hi))


def boot_rho(xs: list[float], ys: list[float], iters: int, seed: int
            ) -> Optional[list[float]]:
    """Deterministic item-resample 95% percentile interval for Spearman."""
    n = len(xs)
    if iters <= 0 or n < 4:
        return None
    rng = random.Random(seed)
    stats: list[float] = []
    for _ in range(iters):
        idx = [rng.randrange(n) for _ in range(n)]
        r = spearman([xs[i] for i in idx], [ys[i] for i in idx])
        if r is not None:
            stats.append(r)
    if len(stats) < max(10, iters // 10):
        return None
    stats.sort()
    lo = stats[int(0.025 * (len(stats) - 1))]
    hi = stats[min(len(stats) - 1, int(0.975 * (len(stats) - 1)))]
    return [round(lo, 6), round(hi, 6)]


def quantile_edges(values: Sequence[float], bins: int) -> list[float]:
    s = sorted(values)
    edges: list[float] = []
    for i in range(1, bins):
        pos = i * len(s) / bins
        lo_i = min(int(math.floor(pos)), len(s) - 1)
        hi_i = min(lo_i + 1, len(s) - 1)
        frac = pos - lo_i
        edges.append(s[lo_i] * (1 - frac) + s[hi_i] * frac)
    out: list[float] = []
    for e in edges:
        if not out or e > out[-1]:
            out.append(e)
    return out


def _fmt(v: float) -> str:
    return f"{v:.6g}"


def bin_names(edges: Sequence[float]) -> list[str]:
    if not edges:
        return ["all"]
    names = [f"< {_fmt(edges[0])}"]
    for a, b in zip(edges, edges[1:]):
        names.append(f"{_fmt(a)}-{_fmt(b)}")
    names.append(f">= {_fmt(edges[-1])}")
    return names


def bin_of(length: float, edges: Sequence[float]) -> int:
    for i, e in enumerate(edges):
        if length < e:
            return i
    return len(edges)


def mk_bin(name: str, n: float, k: float, zq: float) -> dict:
    ni, ki = int(round(n)), int(round(k))
    lo, hi = wilson_ci(ki, ni, zq)
    return {"label": name, "n": ni, "passes": ki,
            "accuracy": round(ki / ni, 6) if ni else None,
            "ci": [round(lo, 6), round(hi, 6)]}


def bin_rows(rows: Sequence[dict], edges: Sequence[float], min_bin_n: int,
             zq: float, pooled_label: str) -> tuple[list[dict], list[str]]:
    notes: list[str] = []
    buckets = [[0.0, 0.0] for _ in range(len(edges) + 1)]
    for r in rows:
        i = bin_of(r["length"], edges)
        buckets[i][0] += float(r.get("n", 1))
        buckets[i][1] += float(r.get("k", r.get("passed", 0)))
    names = bin_names(edges)
    bins: list[dict] = []
    thin_n = thin_k = 0.0
    dropped = 0
    for name, (n, k) in zip(names, buckets):
        if n <= 0:
            dropped += 1
            continue
        if 0 < min_bin_n and n < min_bin_n:
            thin_n += n
            thin_k += k
            continue
        bins.append(mk_bin(name, n, k, zq))
    if thin_n > 0:
        bins.append(mk_bin(pooled_label, thin_n, thin_k, zq))
        notes.append(f"{thin_n:g} items fell in bins under --min-bin-n="
                     f"{min_bin_n}; pooled into `{pooled_label}`")
    if dropped:
        notes.append(f"{dropped} empty bin(s) dropped (no row fell in them)")
    return bins, notes


POOLED_LABEL = "other (thin bins pooled)"


def cochrane_armitage(rows: Sequence[dict], edges: Sequence[float],
                      bins: Sequence[dict]) -> Optional[dict]:
    """L9 over the populated (non-pooled) bins, in length order."""
    real = [b for b in bins if b["label"] != POOLED_LABEL]
    if len(real) < 3:
        return None
    label_index = {b["label"]: pos for pos, b in enumerate(real)}
    n_i = [0.0] * len(real)
    a_i = [0.0] * len(real)
    for r in rows:
        i = bin_of(r["length"], edges)
        lbl = bin_names(edges)[i] if edges else "all"
        if lbl not in label_index:
            continue                       # pooled-thin rows excluded
        pos = label_index[lbl]
        w = float(r.get("n", 1))
        n_i[pos] += w
        a_i[pos] += w * float(r.get("k", r.get("passed", 0)))
    n = sum(n_i)
    a = sum(a_i)
    if n <= 1 or a <= 0 or a >= n:
        return None
    p = a / n
    scores = list(range(len(real)))
    sum_nb = sum(ni * b for ni, b in zip(n_i, scores))
    sum_nb2 = sum(ni * b * b for ni, b in zip(n_i, scores))
    var = p * (1.0 - p) * (sum_nb2 - sum_nb * sum_nb / n)
    if var <= 0:
        return None
    zstat = sum(b * (ai - ni * p) for b, ai, ni in zip(scores, a_i, n_i))
    z = zstat / math.sqrt(var)
    if n_i[0] <= 0 or n_i[-1] <= 0:
        return None                      # endpoint delta undefined
    return {"bins_used": len(real), "z": round(z, 6),
            "p": round(math.erfc(abs(z) / math.sqrt(2.0)), 8),
            "direction": "increasing" if z > 0 else "decreasing",
            "endpoint_delta": round(a_i[-1] / n_i[-1] - a_i[0] / n_i[0], 6)}


def weighted_slope(rows: Sequence[dict]) -> Optional[float]:
    """d(accuracy)/d(1000 length units), least squares, n-weighted."""
    xs = [r["length"] / 1000.0 for r in rows]
    ys = [float(r.get("k", r.get("passed", 0))) / float(r.get("n", 1))
          for r in rows]
    ws = [float(r.get("n", 1)) for r in rows]
    if len(xs) < 2 or max(xs) == min(xs):
        return None
    tot = sum(ws)
    mx = sum(w * x for w, x in zip(ws, xs)) / tot
    my = sum(w * y for w, y in zip(ws, ys)) / tot
    sxx = sum(w * (x - mx) ** 2 for w, x in zip(ws, xs))
    if sxx <= 0:
        return None
    sxy = sum(w * (x - mx) * (y - my) for w, x, y in zip(ws, xs, ys))
    return round(sxy / sxx, 6)


def build_model(rows: list[dict], args: argparse.Namespace) -> dict:
    notes: list[str] = []
    aggregated = "n" in rows[0]
    lengths = [r["length"] for r in rows]
    zq = Z_TABLE[args.ci]

    if aggregated:
        ys = [r["k"] / r["n"] for r in rows]
        ws = [float(r["n"]) for r in rows]
        n_stat = len(rows)
        r_p = pearson(lengths, ys, ws)
        r_s = None                          # L4: no item order to rank
        tau = None
        notes.append("AGGREGATE input (rows carry n): the correlation is "
                     "ECOLOGICAL (group accuracy vs group mean length, "
                     "weighted by n) and can differ materially from the "
                     "item-level value (L4); inference df = number of "
                     "groups; Spearman/tau skipped - ranking group means "
                     "discards the within-group information the weights "
                     "stand for")
    else:
        ys = [float(r["passed"]) for r in rows]
        ws = None
        n_stat = len(rows)
        r_p = pearson(lengths, ys)
        r_s = spearman(lengths, ys)
        if n_stat > args.max_tau_n:
            tau = None
            notes.append(f"kendall tau-b skipped: n={n_stat} > --max-tau-n="
                         f"{args.max_tau_n} (pair loop is O(n^2))")
        else:
            tau = kendall_tau_b(lengths, ys)
            if tau is None:
                notes.append("kendall tau-b undefined: a column is constant "
                             "or n < 3 (L6)")

    pear = corr_inference(r_p, n_stat, zq)
    spear = corr_inference(r_s, n_stat, zq) if r_s is not None or n_stat else \
        {"n": n_stat, "r": None, "t": None, "df": None, "p": None, "ci": None}
    boot = None
    if not aggregated and args.boot > 0:
        boot = boot_rho(lengths, ys, args.boot, args.seed)
        if boot is None:
            notes.append("bootstrap interval skipped: n too small or too many "
                         "degenerate resamples")

    passed_total = int(sum(r.get("k", r.get("passed", 0)) for r in rows))
    items_total = int(sum(r.get("n", 1) for r in rows))

    if args.edges:
        edges = list(args.edges)
    else:
        edges = quantile_edges(lengths, args.bins)
        if len(edges) + 1 < args.bins:
            notes.append(f"length ties collapsed the requested {args.bins} "
                         f"quantile bins into {len(edges) + 1}")
    bins, bin_notes = bin_rows(rows, edges, args.min_bin_n, zq, POOLED_LABEL)
    notes.extend(bin_notes)

    trend = cochrane_armitage(rows, edges, bins)
    if trend is None:
        notes.append("trend test skipped: needs >= 3 populated bins and an "
                     "overall accuracy strictly between 0 and 1 (L9)")
    rho = spear["r"]
    if trend and rho is not None:
        rho_dir = "increasing" if rho > 0 else "decreasing"
        if rho_dir != trend["direction"]:
            notes.append("SIGN DISAGREEMENT between Spearman rho and the "
                         "binned trend: binning fights the raw order; inspect "
                         "--edges and ties (L9)")
    srt = sorted(lengths)
    mid = len(srt) // 2
    median = srt[mid] if len(srt) % 2 else (srt[mid - 1] + srt[mid]) / 2.0
    gates: list[str] = []
    if args.min_abs_corr > 0:
        r_abs = None if pear["r"] is None else abs(pear["r"])
        if r_abs is None or r_abs < args.min_abs_corr:
            gates.append(f"--min-abs-corr {args.min_abs_corr}: Pearson r is "
                         + ("undefined" if pear["r"] is None
                           else f"|{pear['r']}|"))
    if args.max_p is not None:
        p = pear["p"]
        if p is None or p > args.max_p:
            gates.append(f"--max-p {args.max_p}: p is "
                         + ("undefined" if p is None else f"{p}"))
    if args.require_monotone:
        seq = [b["accuracy"] for b in bins
               if b["label"] != POOLED_LABEL and b["accuracy"] is not None]
        inc = all(x <= y for x, y in zip(seq, seq[1:]))
        dec = all(x >= y for x, y in zip(seq, seq[1:]))
        if len(seq) >= 3 and not (inc or dec):
            gates.append("--require-monotone: bin accuracies are non-monotone")
    if args.max_slope_abs is not None:
        sl = weighted_slope(rows)
        if sl is not None and abs(sl) > args.max_slope_abs:
            gates.append(f"--max-slope-abs {args.max_slope_abs}: slope "
                         f"{sl:+.4f} per 1k")

    return {
        "schema": SCHEMA, "version": VERSION, "which": args.which,
        "aggregated": aggregated,
        "n_rows": len(rows), "n_items": items_total,
        "passes": passed_total,
        "accuracy": round(passed_total / items_total, 6) if items_total else None,
        "length": {"min": round(min(lengths), 6), "max": round(max(lengths), 6),
                   "mean": round(sum(lengths) / len(lengths), 6),
                   "median": round(median, 6)},
        "pearson": pear,
        "spearman": dict(spear, boot_ci=boot),
        "kendall": tau,
        "trend": trend,
        "slope_per_1k": weighted_slope(rows),
        "ci_level": args.ci, "min_bin_n": args.min_bin_n,
        "bins": bins, "edges": [round(e, 6) for e in edges],
        "gate_failures": gates, "notes": notes,
        "caveats": [
            "correlation is not causation: length usually proxies task "
            "difficulty, not a mechanism",
            "Spearman CI uses the Fisher-z form (slightly anti-conservative "
            "under heavy ties); --boot gives the model-free interval",
        ],
    }


# ---------------------------------------------------------------------------
# rendering
# ---------------------------------------------------------------------------

def _pct(v: Optional[float]) -> str:
    return "n/a" if v is None else f"{100.0 * v:.1f}%"


def _rs(v: Optional[float]) -> str:
    return "undefined" if v is None else f"{v:+.4f}"


def _pp(v: Optional[float]) -> str:
    if v is None:
        return "n/a"
    if v < 1e-4:
        return f"{v:.2e}"
    return f"{v:.4f}"


def render_text(m: dict, top: int) -> str:
    L = m["length"]
    out = [f"length({m['which']}) <-> accuracy   rows={m['n_rows']} "
           f"items={m['n_items']} passes={m['passes']} acc={_pct(m['accuracy'])}"]
    if m["aggregated"]:
        out.append("AGGREGATE INPUT -> ecological correlation (L4)")
    out.append(f"length  min {L['min']:g}  median {L['median']:g}  "
               f"mean {L['mean']:.1f}  max {L['max']:g}")
    for name, key in (("pearson ", "pearson"), ("spearman", "spearman")):
        s = m[key]
        ci = ("CI n/a" if s["ci"] is None else
              f"{m['ci_level']}% CI [{s['ci'][0]:+.3f}, {s['ci'][1]:+.3f}]")
        line = f"{name}  r = {_rs(s['r'])}  p = {_pp(s['p'])}  {ci}"
        if key == "spearman" and s.get("boot_ci"):
            line += f"  boot95 [{s['boot_ci'][0]:+.3f}, {s['boot_ci'][1]:+.3f}]"
        out.append(line)
    if m["kendall"] is None:
        out.append("kendall   tau_b = skipped/undefined (see notes)")
    else:
        t = m["kendall"]
        out.append(f"kendall   tau_b = {_rs(t['tau_b'])}  p = {_pp(t['p'])}  "
                   f"C={t['concordant']} D={t['discordant']}")
    if m["slope_per_1k"] is not None:
        out.append(f"slope     {_pct(m['slope_per_1k'])} accuracy per +1000 "
                   "length units (n-weighted least squares)")
    if m["trend"]:
        t = m["trend"]
        out.append(f"trend     cochran-armitage z = {t['z']:+.3f} "
                   f"p = {_pp(t['p'])}  ({t['direction']} across "
                   f"{t['bins_used']} bins)")
    out.append(f"bins      {'label':<24} {'n':>6} {'acc':>6}  "
               f"{m['ci_level']}% Wilson CI")
    for b in m["bins"][:top]:
        out.append(f"          {b['label']:<24} {b['n']:>6} "
                   f"{_pct(b['accuracy']):>6}  "
                   f"[{b['ci'][0]:.3f}, {b['ci'][1]:.3f}]")
    if len(m["bins"]) > top:
        out.append(f"          ... {len(m['bins']) - top} more bin(s)")
    for note in m["notes"]:
        out.append("note      " + note)
    for g in m["gate_failures"]:
        out.append("GATE      " + g)
    return "\n".join(out)


def esc_xml(s: str) -> str:
    return (s.replace("&", "&amp;").replace("<", "&lt;")
             .replace(">", "&gt;").replace('"', "&quot;"))


def md_esc(s: str) -> str:
    return s.replace("|", "\\|").replace("\n", " ")


def render_markdown(m: dict, top: int) -> str:
    out = [f"## Length ({m['which']}) vs accuracy", "",
           f"{m['n_items']} items, {_pct(m['accuracy'])} overall accuracy. "
           f"Pearson **r = {_rs(m['pearson']['r'])}** "
           f"(p = {_pp(m['pearson']['p'])}), Spearman "
           f"**rho = {_rs(m['spearman']['r'])}** (p = "
           f"{_pp(m['spearman']['p'])})."]
    if m["aggregated"]:
        out.append("")
        out.append("> **Aggregate input** — these are ecological correlations "
                   "over group means, not item-level estimates (L4).")
    out += ["", f"| bin | n | accuracy | {m['ci_level']}% Wilson CI |",
            "|---|---:|---:|---|"]
    for b in m["bins"][:top]:
        out.append(f"| {md_esc(b['label'])} | {b['n']} | {_pct(b['accuracy'])} "
                   f"| [{b['ci'][0]:.3f}, {b['ci'][1]:.3f}] |")
    if m["trend"]:
        t = m["trend"]
        out += ["", f"Cochran-Armitage trend: z = {t['z']:+.3f}, "
                    f"p = {_pp(t['p'])} ({t['direction']} across bins)."]
    for note in m["notes"]:
        out += ["", f"*note: {md_esc(note)}*"]
    for g in m["gate_failures"]:
        out += ["", f"**GATE FAIL: {md_esc(g)}**"]
    return "\n".join(out)


def svg_desc(m: dict) -> str:
    L = m["length"]
    parts = [f"Bar chart of pass accuracy by {m['which']}-length bin for "
             f"{m['n_items']} items; overall accuracy {_pct(m['accuracy'])}.",
             f" Length range {_fmt(L['min'])} to {_fmt(L['max'])}, median "
             f"{_fmt(L['median'])}.",
             f" Pearson r = {_rs(m['pearson']['r'])} (p = "
             f"{_pp(m['pearson']['p'])}); Spearman rho = "
             f"{_rs(m['spearman']['r'])} (p = {_pp(m['spearman']['p'])})."]
    if m["kendall"]:
        parts.append(f" Kendall tau-b = {_rs(m['kendall']['tau_b'])}.")
    if m["aggregated"]:
        parts.append(" Aggregate input: ecological correlation over group "
                     "means, not item-level.")
    if m["trend"]:
        parts.append(f" Cochran-Armitage trend z = {m['trend']['z']:+.3f} "
                     f"({m['trend']['direction']}).")
    parts.append(" Bars: height = accuracy, whiskers = "
                 + m["ci_level"] + "% Wilson interval. ")
    parts.append("; ".join(
        f"{b['label']}: {b['passes']} of {b['n']} passed, accuracy "
        f"{_pct(b['accuracy'])}, CI {b['ci'][0]:.3f} to {b['ci'][1]:.3f}"
        for b in m["bins"]))
    parts.append(".")
    return esc_xml("".join(parts))


def render_svg(m: dict, title: str, ident: str, top: int) -> str:
    if not ID_RE.match(ident):
        raise ContractError(f"--svg-id {ident!r} must match [A-Za-z]"
                            "[A-Za-z0-9_-]*")
    bins = m["bins"][:top] if top else m["bins"]
    if not bins:
        raise ContractError("no bins left to draw")
    W, H = 760, 460
    ml, mr, mt, mb = 70, 24, 58, 96
    pw, ph = W - ml - mr, H - mt - mb
    desc_id = f"{ident}-desc"
    P: list[str] = []
    P.append(f'<svg xmlns="{XMLNS}" viewBox="0 0 {W} {H}" role="img" '
             f'aria-label="{esc_xml(title)}" aria-describedby="{desc_id}">')
    P.append(f"<title>{esc_xml(title)}</title>")
    P.append(f'<desc id="{desc_id}">{svg_desc(m)}</desc>')
    P.append(f'<rect x="0" y="0" width="{W}" height="{H}" fill="{PAGE}"/>')
    P.append(f'<rect x="{ml - 12}" y="{mt - 12}" width="{pw + 24}" '
             f'height="{ph + 24}" rx="8" fill="{CARD}"/>')
    for frac in (0.0, 0.25, 0.5, 0.75, 1.0):
        y = mt + ph * (1 - frac)
        P.append(f'<line x1="{ml}" y1="{y:.1f}" x2="{ml + pw}" y2="{y:.1f}" '
                 f'stroke="{GRID}" stroke-width="1"/>')
        P.append(f'<text x="{ml - 8}" y="{y + 4:.1f}" text-anchor="end" '
                 f'font-family="sans-serif" font-size="12" fill="{TICK}">'
                 f"{int(frac * 100)}%</text>")
    slot = pw / len(bins)
    bw = min(64.0, slot * 0.6)
    for i, b in enumerate(bins):
        cx = ml + slot * (i + 0.5)
        acc = b["accuracy"] or 0.0
        y = mt + ph * (1 - acc)
        fill = BAR_POOLED if b["label"] == POOLED_LABEL else BAR
        P.append(f'<rect class="bar" x="{cx - bw / 2:.1f}" y="{y:.1f}" '
                 f'width="{bw:.1f}" height="{max(ph * acc, 1):.1f}" '
                 f'fill="{fill}"><title>{esc_xml(b["label"])}: '
                 f"{b['passes']} of {b['n']} passed, accuracy "
                 f"{_pct(b['accuracy'])}</title></rect>")
        lo, hi = b["ci"]
        ylo = mt + ph * (1 - lo)
        yhi = mt + ph * (1 - hi)
        P.append(f'<line class="whisk" x1="{cx:.1f}" y1="{ylo:.1f}" '
                 f'x2="{cx:.1f}" y2="{yhi:.1f}" stroke="{TEXT}" '
                 'stroke-width="1.5"/>')
        P.append(f'<line class="whisk" x1="{cx - 5:.1f}" y1="{ylo:.1f}" '
                 f'x2="{cx + 5:.1f}" y2="{ylo:.1f}" stroke="{TEXT}" '
                 'stroke-width="1.5"/>')
        P.append(f'<line class="whisk" x1="{cx - 5:.1f}" y1="{yhi:.1f}" '
                 f'x2="{cx + 5:.1f}" y2="{yhi:.1f}" stroke="{TEXT}" '
                 'stroke-width="1.5"/>')
        P.append(f'<text x="{cx:.1f}" y="{mt + ph + 16}" text-anchor="middle" '
                 f'font-family="sans-serif" font-size="11" fill="{TEXT}">'
                 f"{esc_xml(b['label'])}</text>")
        P.append(f'<text x="{cx:.1f}" y="{mt + ph + 32}" text-anchor="middle" '
                 f'font-family="sans-serif" font-size="11" fill="{TICK}">'
                 f'n={b["n"]}</text>')
        P.append(f'<text x="{cx:.1f}" y="{y - 6:.1f}" text-anchor="middle" '
                 f'font-family="sans-serif" font-size="11" fill="{TEXT}">'
                 f"{_pct(b['accuracy'])}</text>")
    P.append(f'<text x="{ml}" y="{mt - 30}" font-family="sans-serif" '
             f'font-size="16" fill="{TEXT}">{esc_xml(title)}</text>')
    sub = (f"Pearson r {_rs(m['pearson']['r'])} (p {_pp(m['pearson']['p'])})"
           + (f" | Spearman rho {_rs(m['spearman']['r'])}"
              if m["spearman"]["r"] is not None else " | Spearman n/a")
           + (" | AGGREGATE: ecological (L4)" if m["aggregated"] else ""))
    P.append(f'<text x="{ml}" y="{mt - 12}" font-family="sans-serif" '
             f'font-size="12" fill="{TICK}">{esc_xml(sub)}</text>')
    P.append(f'<text x="{ml + pw / 2:.1f}" y="{H - 16}" text-anchor="middle" '
             f'font-family="sans-serif" font-size="12" fill="{TICK}">'
             f'{esc_xml(m["which"] + " length bin")}</text>')
    P.append("</svg>")
    return "\n".join(P)


# ---------------------------------------------------------------------------
# self-audit (L10)
# ---------------------------------------------------------------------------

def audit(m: dict, rows: list[dict]) -> list[dict]:
    problems: list[dict] = []

    def bad(law: str, detail: str) -> None:
        problems.append({"law": law, "detail": detail})

    if m["n_rows"] != len(rows):
        bad("L1", f"row count {m['n_rows']} != input {len(rows)}")
    lengths = [r["length"] for r in rows]
    if abs(m["length"]["min"] - min(lengths)) > 1e-6:
        bad("L2", "length min drifted from the raw rows")
    if abs(m["length"]["max"] - max(lengths)) > 1e-6:
        bad("L2", "length max drifted from the raw rows")
    if m["n_items"] != int(sum(r.get("n", 1) for r in rows)):
        bad("L3", "n_items != recomputed item total")
    if m["passes"] != int(sum(r.get("k", r.get("passed", 0)) for r in rows)):
        bad("L1", "passes != recomputed pass total")

    agg = m["aggregated"]
    ys = ([r["k"] / r["n"] for r in rows] if agg
          else [float(r["passed"]) for r in rows])
    ws = [float(r.get("n", 1)) for r in rows]
    n_stat = len(rows)
    r_now_p = pearson(lengths, ys, ws if agg else None)
    if agg:
        if m["spearman"]["r"] is not None:
            bad("L4", "aggregate input must not report item Spearman")
        if m["kendall"] is not None:
            bad("L4", "aggregate input must not report tau-b")
    else:
        r_now_s = spearman(lengths, ys)
        for key, now in (("pearson", r_now_p), ("spearman", r_now_s)):
            emitted = m[key]["r"]
            if (now is None) != (emitted is None):
                bad("L6", f"{key}: emitted {emitted} vs recomputed {now}")
            elif now is not None and abs(round(now, 6) - emitted) > 1e-5:
                bad("L6", f"{key}: emitted {emitted} vs recomputed "
                          f"{round(now, 6)}")
            p_em = m[key]["p"]
            if p_em is not None and now is not None and n_stat >= 3 \
                    and abs(now) < 1:
                t = now * math.sqrt((n_stat - 2) / (1 - now * now))
                p_now = t_p_two_tailed(t, n_stat - 2)
                if p_now is not None and abs(p_now - p_em) > 2e-4:
                    bad("L7", f"{key}: emitted p {p_em} vs recomputed "
                              f"{round(p_now, 6)}")
            ci = m[key]["ci"]
            if n_stat >= 4 and now is not None and abs(now) < 1 and ci is None:
                bad("L7", f"{key}: n={n_stat} >= 4 but Fisher CI missing")
            if n_stat < 4 and ci is not None:
                bad("L7", f"{key}: Fisher CI emitted with n={n_stat} < 4")
        if n_stat <= 4000 and m["kendall"] is not None:
            t_now = kendall_tau_b(lengths, ys)
            if t_now and abs(t_now["tau_b"] - m["kendall"]["tau_b"]) > 1e-6:
                bad("L5", f"tau-b {m['kendall']['tau_b']} vs recomputed "
                          f"{round(t_now['tau_b'], 6)}")

    names = bin_names(m["edges"]) if m["edges"] else ["all"]
    idx = [0 if m["edges"] is None else bin_of(x, m["edges"]) for x in lengths]
    cnt_n: dict[int, float] = {}
    for r, i in zip(rows, idx):
        cnt_n[i] = cnt_n.get(i, 0.0) + float(r.get("n", 1))
    label_of_idx = {i: (names[i] if (cnt_n[i] >= m["min_bin_n"] or
                                     m["min_bin_n"] <= 0) else POOLED_LABEL)
                    for i in cnt_n}
    row_label = [label_of_idx[i] for i in idx]
    for b in m["bins"]:
        k = n = 0
        for r, lbl in zip(rows, row_label):
            if lbl == b["label"]:
                n += r.get("n", 1)
                k += r.get("k", r.get("passed", 0))
        if int(n) != b["n"] or int(k) != b["passes"]:
            bad("L8", f"bin {b['label']}: emitted n/k {b['n']}/{b['passes']} "
                      f"vs raw {int(n)}/{int(k)}")
        if b["n"] and abs(b["accuracy"] - b["passes"] / b["n"]) > 1e-6:
            bad("L8", f"bin {b['label']}: accuracy != passes/n")
        zq = Z_TABLE[m["ci_level"]]
        lo, hi = wilson_ci(b["passes"], b["n"], zq)
        if abs(b["ci"][0] - lo) > 1e-5 or abs(b["ci"][1] - hi) > 1e-5:
            bad("L8", f"bin {b['label']}: Wilson interval not reproducible")
    bins_from_raw, _ = bin_rows(rows, m["edges"], m["min_bin_n"],
                                Z_TABLE[m["ci_level"]], POOLED_LABEL)
    if [b["label"] for b in bins_from_raw] != [b["label"] for b in m["bins"]]:
        bad("L8", "bin set differs from recomputation over raw rows")

    if m["trend"]:
        t_now = cochrane_armitage(rows, m["edges"], m["bins"])
        if t_now and abs(t_now["z"] - m["trend"]["z"]) > 1e-4:
            bad("L9", f"trend z {m['trend']['z']} vs recomputed {t_now['z']}")
    rho = m["spearman"]["r"]
    if m["trend"] and rho is not None:
        same = (rho > 0) == (m["trend"]["z"] > 0)
        flagged = any("SIGN DISAGREEMENT" in x for x in m["notes"])
        if not same and not flagged:
            bad("L9", "trend/rho sign disagreement went unreported")
    return problems


def audit_svg(svg: str, m: dict, top: int, ident: str) -> list[dict]:
    import xml.etree.ElementTree as ET
    problems: list[dict] = []
    try:
        root = ET.fromstring(svg)
    except ET.ParseError as exc:
        return [{"law": "L10", "detail": f"SVG does not parse: {exc}"}]
    ns = "{" + XMLNS + "}"
    if root.get("role") != "img" or not root.get("aria-label"):
        problems.append({"law": "L8", "detail": "root role/aria-label missing"})
    desc_id = f"{ident}-desc"
    if root.get("aria-describedby") != desc_id:
        problems.append({"law": "L8", "detail": "describedby not wired"})
    desc = root.find(ns + "desc")
    if desc is None or desc.get("id") != desc_id:
        problems.append({"law": "L8", "detail": "<desc> missing or mis-id'd"})
    bars = [el for el in root.iter(ns + "rect") if el.get("class") == "bar"]
    shown = m["bins"][:top] if top else m["bins"]
    if len(bars) != len(shown):
        problems.append({"law": "L10",
                         "detail": f"{len(bars)} bars vs {len(shown)} bins"})
    whisk = [el for el in root.iter(ns + "line") if el.get("class") == "whisk"]
    if len(whisk) != 3 * len(shown):
        problems.append({"law": "L10",
                         "detail": f"{len(whisk)} whisker lines vs "
                                   f"{3 * len(shown)} expected"})
    desc_text = (desc.text or "") if desc is not None else ""
    for b in shown:
        if b["label"] not in desc_text:
            problems.append({"law": "L10",
                             "detail": f"desc omits bin {b['label']}"})
    for el in root.iter():
        for a, v in el.attrib.items():
            if a in ("x", "y", "width", "height", "x1", "x2", "y1", "y2", "r"):
                low = v.lower()
                if "nan" in low or "inf" in low:
                    problems.append({"law": "L10",
                                     "detail": f"non-finite geometry {a}={v}"})
    low = svg.lower()
    if "<script" in low or "onerror" in low or "javascript:" in low:
        problems.append({"law": "L10", "detail": "script/handler markup"})
    return problems


# ---------------------------------------------------------------------------
# fixture + CLI
# ---------------------------------------------------------------------------

def generate_fixture(n: int, seed: int, strength: float) -> list[dict]:
    """Deterministic synthetic runs: length ~ shifted gaussian, pass
    probability logistic in a z-scored length (positive strength -> longer
    scores worse, the common L-Eval shape). No RNG clock."""
    rng = random.Random(seed)
    raw: list[tuple[int, float]] = []
    for _ in range(n):
        length = int(120 + rng.gauss(1400, 700))
        length = max(1, length)
        raw.append((length, rng.gauss(0.0, 1.0)))
    rows: list[dict] = []
    for length, noise in raw:
        z = (length - 1520) / 700.0
        p = 1.0 / (1.0 + math.exp(-(0.4 - strength * z + 0.6 * noise)))
        rows.append({"response_len": length,
                     "passed": 1 if rng.random() < p else 0})
    return rows


def rows_to_jsonl(rows: list[dict]) -> str:
    return "\n".join(json.dumps(r, sort_keys=True) for r in rows)


def build_arg_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="length_accuracy_corr.py",
        description="Pearson/Spearman/Kendall tau-b + Wilson-CI binned "
                    "accuracy + Cochran-Armitage trend over per-item "
                    "pass/fail JSONL runs (see module docstring for the "
                    "L1-L10 laws).")
    ap.add_argument("paths", nargs="*",
                    help="JSONL (or a JSON doc with a rows/items/records/"
                         "results/samples list) run files; '-' for stdin")
    ap.add_argument("--which", choices=("prompt", "response", "total"),
                    default="response", help="which length axis (L3)")
    ap.add_argument("--length-field", help="override the length key")
    ap.add_argument("--outcome-field", help="override the pass/fail key")
    ap.add_argument("--bins", type=int, default=5,
                    help="quantile bins over length (default 5)")
    ap.add_argument("--edges", type=float, nargs="+",
                    help="explicit ascending bin edges; overrides --bins")
    ap.add_argument("--min-bin-n", type=int, default=10,
                    help="pool bins with fewer items (default 10; 0 = never)")
    ap.add_argument("--ci", choices=("90", "95", "99"), default="95")
    ap.add_argument("--boot", type=int, default=2000,
                    help="bootstrap iters for the Spearman CI (0 = off)")
    ap.add_argument("--seed", type=int, default=13)
    ap.add_argument("--max-tau-n", type=int, default=4000,
                    help="skip tau-b above this n (O(n^2) pair loop)")
    ap.add_argument("--top", type=int, default=12,
                    help="cap rendered bins/SVG bars (0 = all)")
    ap.add_argument("--json", action="store_true", help="machine-readable")
    ap.add_argument("--markdown", action="store_true")
    ap.add_argument("--svg", action="store_true")
    ap.add_argument("--svg-title",
                    default="Pass accuracy by response-length bin")
    ap.add_argument("--svg-id", default="lac",
                    help="id prefix for a11y wiring")
    ap.add_argument("--out", help="write the SVG here instead of stdout")
    ap.add_argument("--check", action="store_true",
                    help="run the L1-L10 self-audit before printing")
    ap.add_argument("--generate", type=int, metavar="N",
                    help="synthesise N deterministic rows instead of input")
    ap.add_argument("--strength", type=float, default=0.35,
                    help="fixture slope: longer -> worse (default 0.35)")
    ap.add_argument("--emit-jsonl", action="store_true",
                    help="print the (generated) rows as JSONL and exit 0")
    g = ap.add_argument_group("reporting gates (exit 1 when unmet)")
    g.add_argument("--min-abs-corr", type=float, default=0.0,
                   help="fail if |Pearson r| below this (0 = off)")
    g.add_argument("--max-p", type=float,
                   help="fail if the Pearson p exceeds this")
    g.add_argument("--require-monotone", action="store_true",
                   help="fail if bin accuracies are non-monotone")
    g.add_argument("--max-slope-abs", type=float,
                   help="fail if |accuracy slope per 1k length| exceeds this")
    return ap


def main(argv: Optional[list[str]] = None) -> int:
    args = build_arg_parser().parse_args(argv)
    if args.top <= 0:
        args.top = 10 ** 9
    try:
        if args.generate is not None:
            if args.paths:
                raise ContractError("--generate replaces input paths; "
                                    "drop them")
            if args.generate < 3:
                raise ContractError("--generate needs N >= 3")
            fixture = rows_to_jsonl(
                generate_fixture(args.generate, args.seed, args.strength))
            lf = args.length_field or WHICH_KEYS[args.which][0]
            rows, notes = normalize_rows(fixture, args.which, lf,
                                         args.outcome_field)
            notes.insert(0, "rows are synthetic (--generate), deterministic "
                            "on --seed")
        else:
            if not args.paths:
                raise ContractError("no input paths given (or use --generate)")
            rows = []
            notes = []
            for p in args.paths:
                more, n2 = load_rows(p, args.which, args.length_field,
                                     args.outcome_field)
                rows.extend(more)
                notes.extend(n2)
        if args.bins < 2:
            raise ContractError("--bins must be >= 2")
        if args.edges is not None and any(
                x >= y for x, y in zip(args.edges, args.edges[1:])):
            raise ContractError("--edges must be strictly ascending")
        if args.min_bin_n < 0:
            raise ContractError("--min-bin-n must be >= 0")
        if args.boot < 0:
            raise ContractError("--boot must be >= 0")
        if args.min_abs_corr < 0 or (args.max_p is not None and
                                     not 0 < args.max_p <= 1):
            raise ContractError("--max-p in (0,1], --min-abs-corr >= 0")
        if args.emit_jsonl:
            if not rows:
                raise EmptyData("no rows to emit")
            print(rows_to_jsonl(rows))
            return 0
        if not rows:
            raise EmptyData("no usable rows after field resolution")
        model = build_model(rows, args)
        svg = None
        problems: list[dict] = []
        if args.svg or args.check:
            problems.extend(audit(model, rows))
        if args.svg:
            svg = render_svg(model, args.svg_title, args.svg_id, args.top)
            problems.extend(audit_svg(svg, model, args.top, args.svg_id))
        if args.json:
            payload = dict(model, audit_problems=problems,
                           source_notes=notes)
            print(json.dumps(payload, indent=1, sort_keys=True))
        else:
            print(render_text(model, args.top))
            for note in notes:
                print("note      " + note)
        if args.markdown:
            print()
            print(render_markdown(model, args.top))
        if svg is not None:
            if args.out:
                _guard_path(args.out, "output path")
                try:
                    with open(args.out, "w", encoding="utf-8") as fh:
                        fh.write(svg + "\n")
                    print(f"wrote {args.out} ({len(svg)} bytes)")
                except OSError as exc:
                    raise ContractError(
                        f"cannot write {args.out}: {exc.strerror or exc}")
            else:
                print()
                print(svg)
        if not args.json:
            for pr in problems:
                print(f"AUDIT     {pr['law']}: {pr['detail']}")
        if problems:
            return 1
        return 1 if model["gate_failures"] else 0
    except ContractError as exc:
        print(f"length_accuracy_corr: {exc}", file=sys.stderr)
        return 2
    except EmptyData as exc:
        print(f"length_accuracy_corr: empty input: {exc}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main())
