#!/usr/bin/env python3
"""Paired bootstrap diff significance across two eval runs, per slice, Holm-corrected.

Two eval runs over the SAME items (run A = baseline, run B = candidate) are
paired by ITEM ID, reduced to paired differences d_i = b_i - a_i, and every
slice (task / category / subset) plus the overall pooled set gets a seeded
paired-bootstrap percentile CI for mean(d) and a sign-flip permutation p-value.
The slice p-values are then adjusted with the Holm-Bonferroni step-down
procedure, so a suite of per-task comparisons reports which tasks survive
multiplicity instead of printing one raw p-value per task and hoping.

Stdlib only, offline, deterministic: no clock, no network, no subprocess.

Collision map (read before this tool was written, 2026-12-31):
  * tools/bootstrap_ci.py - two sources aligned by ITEM INDEX (equal length or
    rc 3), one POOLED contrast, no slice dimension and no multiplicity control.
  * scripts/paired_bootstrap.py - two {id, score} files paired by id, pooled
    mean delta only, no CI-per-slice, no p-value, no multiplicity.
  * scripts/paired_bootstrap_ci.py / scripts/bootstrap_delta.py - one paired
    file, pooled delta + BCa/normal CI, no id alignment, no slices.
  * scripts/mcnemar*.py - exact McNemar on pass/fail counts, no bootstrap, no
    continuous scores, no multiplicity.
Nothing in the repo pairs two runs by ID AND reports per-slice CIs with a
family-wise error control, so that is the axis this tool owns.

Laws (all pinned by tools/test_bootstrap_diff_ci.py):
  L1 a record needs an id (id|item_id|key|uid|example_id; int or non-empty
     string, normalised to str), a score (score|value|metric|correct|pass|ok;
     finite int/float, bools coerce to 1.0/0.0, strings rejected) and an
     optional slice (task|category|slice|subset|benchmark|dataset, default
     '-'). Any violation is an InputLaw -> rc 3, never a traceback.
  L2 a duplicate id inside ONE run is an InputLaw. Ids present in only one run
     are DROPPED and counted per run; `--require-same-ids` turns a non-zero
     drop count into a gate failure rather than a silent subset.
  L3 pairing is by id, in run-A file order, so the pairing never depends on how
     run B happens to be sorted.
  L4 the paired mean delta equals the mean of the paired differences
     (mean(b)-mean(a) == mean(d)); the bootstrap resamples DIFFERENCES, which is
     exactly the paired resample and is what preserves item-level correlation.
  L5 CI is nearest-rank percentile over B replicates (lo index
     ceil(alpha/2*B)-1, hi index ceil((1-alpha/2)*B)-1) - the same rank law as
     tools/bootstrap_ci.py and tools/wilson_bootstrap_ci.py.
  L6 each group draws from its OWN random.Random seeded from
     (--seed, n, iteration count) via zlib.crc32, so a slice's CI never depends
     on how many slices precede it and file order cannot change a number.
     Equal-n groups share the same index stream (common random numbers), which
     makes slice comparisons less noisy, not more.
  L7 the sign-flip p-value is never zero: p = (1 + #{|t*| >= |t_obs|}) / (1 + P)
     (Phipson & Smythe 2010). `--permutations exact` enumerates all 2^n sign
     patterns for n <= 15; a count samples them.
  L8 Holm-Bonferroni step-down over the slices that HAVE a p-value: sorted by
     (p, name), adjusted_k = min(1, max_{j<=k} (m-j+1) * p_j), rejected when
     adjusted <= --alpha. The pooled `overall` group is NOT part of the family
     (it is the same items, not an independent test).
  L9 a group with n < 2 items is `insufficient`: no CI, no p-value, excluded
     from the Holm family, reported with its n and mean delta.
  L10 rc 0 clean | 1 gate failure | 2 usage / bad knob | 3 input law.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import random
import sys
import zlib

SCHEMA = "l3-portfolio/bootstrap-diff-ci/v1"
VERSION = "1.0.0"

DEFAULT_SEED = 20261231
DEFAULT_ITERS = 2000
DEFAULT_PERMUTATIONS = 2000
DEFAULT_CONFIDENCE = 0.95
DEFAULT_ALPHA = 0.05
EXACT_MAX_N = 15
MAX_RECORDS = 200_000
ROUND_DP = 12
NO_SLICE = "-"

_ID_KEYS = ("id", "item_id", "key", "uid", "example_id")
_SCORE_KEYS = ("score", "value", "metric", "correct", "pass", "ok")
_SLICE_KEYS = ("task", "category", "slice", "subset", "benchmark", "dataset")
_A_KEYS = ("a_score", "a", "score_a", "model_a_score", "baseline")
_B_KEYS = ("b_score", "b", "score_b", "model_b_score", "candidate")

_PROTECTED = ("/home/jonathon/ZWork", "/home/jonathon/Probate")


class InputLaw(Exception):
    """Any record/input violation; main() maps it to rc 3."""


# ------------------------------------------------------------------ numerics

def mean(values: list[float]) -> float:
    """Arithmetic mean via math.fsum (empty sequence is a programming error)."""
    return math.fsum(values) / len(values)


def sample_sd(values: list[float]) -> float | None:
    n = len(values)
    if n < 2:
        return None
    m = mean(values)
    return math.sqrt(math.fsum((v - m) ** 2 for v in values) / (n - 1))


def percentile_bounds(reps: list[float], confidence: float) -> tuple[float, float]:
    """Nearest-rank percentile interval (LAW 5)."""
    ordered = sorted(reps)
    total = len(ordered)
    alpha = 1.0 - confidence
    lo = max(0, min(total - 1, math.ceil(alpha / 2.0 * total) - 1))
    hi = max(0, min(total - 1, math.ceil((1.0 - alpha / 2.0) * total) - 1))
    return ordered[lo], ordered[hi]


def group_seed(seed: int, name: str, stream: int) -> int:
    """Deterministic per-group seed (LAW 6); order-independent by construction."""
    return (seed * 1000003 + zlib.crc32(name.encode("utf-8")) + stream) % (2 ** 32)


def bootstrap_delta(diffs: list[float], iters: int, confidence: float,
                    seed: int) -> dict:
    """Paired bootstrap of mean(d) over the paired differences (LAW 4, 5, 6)."""
    n = len(diffs)
    rng = random.Random(group_seed(seed, f"boot:{n}:{iters}", 0))
    reps = []
    for _ in range(iters):
        reps.append(math.fsum(diffs[rng.randrange(n)] for _ in range(n)) / n)
    lo, hi = percentile_bounds(reps, confidence)
    centre = mean(reps)
    se = math.sqrt(math.fsum((v - centre) ** 2 for v in reps) / len(reps))
    return {"lo": lo, "hi": hi, "width": hi - lo, "se": se}


def signflip_p(diffs: list[float], permutations: int, seed: int) -> dict:
    """Two-sided paired sign-flip p-value, never zero (LAW 7)."""
    n = len(diffs)
    obs = mean(diffs)
    if permutations < 0:
        if n > EXACT_MAX_N:
            raise InputLaw(f"--permutations exact needs n <= {EXACT_MAX_N}, "
                           f"got {n}; pass a count instead")
        total_sum = math.fsum(diffs)
        sums = [0.0]
        for d in diffs:  # all 2^n subset sums: flipping S gives (2*sum_S - D)/n
            sums = sums + [s + d for s in sums]
        count = sum(1 for u in sums
                    if abs(2.0 * u - total_sum) >= abs(total_sum) - 1e-12)
        return {"mode": "exact", "permutations": len(sums),
                "p_value": (1 + count) / (1 + len(sums))}
    rng = random.Random(group_seed(seed, f"perm:{n}:{permutations}", 1))
    count = 0
    for _ in range(permutations):
        t = math.fsum(d if rng.getrandbits(1) else -d for d in diffs) / n
        if abs(t) >= abs(obs) - 1e-12:
            count += 1
    return {"mode": "sampled", "permutations": permutations,
            "p_value": (1 + count) / (1 + permutations)}


def holm_adjust(pvals: dict[str, float]) -> dict[str, float]:
    """Holm-Bonferroni step-down adjusted p-values (LAW 8).

    >>> holm_adjust({"a": 0.01, "b": 0.04, "c": 0.20})
    {'a': 0.03, 'b': 0.08, 'c': 0.2}
    """
    order = sorted(pvals, key=lambda name: (pvals[name], name))
    m = len(order)
    out: dict[str, float] = {}
    running = 0.0
    for j, name in enumerate(order):
        running = max(running, (m - j) * pvals[name])
        out[name] = min(1.0, running)
    return out


# --------------------------------------------------------------------- input

def _num(raw, where: str) -> float:
    if isinstance(raw, bool):
        return 1.0 if raw else 0.0
    if isinstance(raw, (int, float)):
        value = float(raw)
    else:
        raise InputLaw(f"{where}: score must be a finite number, got "
                       f"{type(raw).__name__}")
    if not math.isfinite(value):
        raise InputLaw(f"{where}: score must be finite")
    return value


def _pick(obj: dict, keys, where: str, what: str, required: bool = True):
    for key in keys:
        if key in obj:
            return obj[key]
    if required:
        raise InputLaw(f"{where}: missing {what} (one of {list(keys)})")
    return None


def _id_of(obj: dict, where: str, id_key: str | None) -> str:
    keys = (id_key,) if id_key else _ID_KEYS
    raw = _pick(obj, keys, where, "id")
    if isinstance(raw, bool) or not isinstance(raw, (int, str)):
        raise InputLaw(f"{where}: id must be an int or a non-empty string")
    if isinstance(raw, str):
        if not raw.strip():
            raise InputLaw(f"{where}: id must be a non-empty string")
        return raw.strip()
    return str(raw)


def _slice_of(obj: dict, where: str, slice_key: str | None) -> str:
    keys = (slice_key,) if slice_key else _SLICE_KEYS
    raw = _pick(obj, keys, where, "slice", required=False)
    if raw is None:
        return NO_SLICE
    if not isinstance(raw, str) or not raw.strip():
        raise InputLaw(f"{where}: slice must be a non-empty string")
    return raw.strip()


def parse_run_record(obj, where: str, id_key, score_key, slice_key) -> tuple[str, float, str]:
    if not isinstance(obj, dict):
        raise InputLaw(f"{where}: record must be a JSON object")
    keys = (score_key,) if score_key else _SCORE_KEYS
    return (_id_of(obj, where, id_key),
            _num(_pick(obj, keys, where, "score"), f"{where} score"),
            _slice_of(obj, where, slice_key))


def parse_paired_record(obj, where: str, id_key, slice_key) -> tuple[str, float, float, str]:
    if not isinstance(obj, dict):
        raise InputLaw(f"{where}: record must be a JSON object")
    a = _num(_pick(obj, _A_KEYS, where, "a score"), f"{where} a")
    b = _num(_pick(obj, _B_KEYS, where, "b score"), f"{where} b")
    return _id_of(obj, where, id_key), a, b, _slice_of(obj, where, slice_key)


def _guard_path(path: str) -> None:
    try:
        real = os.path.realpath(path)
    except OSError:
        real = path
    for root in _PROTECTED:
        if real == root or real.startswith(root + "/"):
            raise InputLaw("input path is inside a protected archive")


def parse_text(text: str, source: str, id_key, score_key, slice_key,
               paired: bool) -> list:
    """JSONL records (a JSON array of records is also accepted)."""
    stripped = text.strip()
    if not stripped:
        raise InputLaw(f"{source}: no records")
    if stripped[0] == "[":
        try:
            payload = json.loads(stripped)
        except json.JSONDecodeError as exc:
            raise InputLaw(f"{source}: invalid JSON array ({exc.msg})") from None
        if not isinstance(payload, list):
            raise InputLaw(f"{source}: expected a JSON array")
        if len(payload) > MAX_RECORDS:
            raise InputLaw(f"{source}: {len(payload)} records exceeds the "
                           f"{MAX_RECORDS} ceiling")
        return [parse_any(o, f"{source} element {i}", id_key, score_key,
                          slice_key, paired) for i, o in enumerate(payload)]
    rows = []
    for lineno, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        where = f"{source}:{lineno}"
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as exc:
            raise InputLaw(f"{where}: invalid JSON ({exc.msg})") from None
        rows.append(parse_any(obj, where, id_key, score_key, slice_key, paired))
    if not rows:
        raise InputLaw(f"{source}: no records")
    if len(rows) > MAX_RECORDS:
        raise InputLaw(f"{source}: {len(rows)} records exceeds the "
                       f"{MAX_RECORDS} ceiling")
    return rows


def parse_any(obj, where: str, id_key, score_key, slice_key, paired: bool):
    if paired:
        return parse_paired_record(obj, where, id_key, slice_key)
    return parse_run_record(obj, where, id_key, score_key, slice_key)


def load_source(path: str, *, id_key=None, score_key=None, slice_key=None,
                paired: bool = False) -> list:
    if path == "-":
        return parse_text(sys.stdin.read(), "stdin", id_key, score_key,
                          slice_key, paired)
    _guard_path(path)
    with open(path, "r", encoding="utf-8") as handle:
        text = handle.read()
    return parse_text(text, path, id_key, score_key, slice_key, paired)


def pair_runs(run_a: list, run_b: list) -> tuple[list, list[str], list[str]]:
    """LAW 2/3: pair by id in run-A order; report the dropped ids per run."""
    index_b: dict[str, tuple[float, str]] = {}
    for item_id, score, slice_name in run_b:
        if item_id in index_b:
            raise InputLaw(f"run B: duplicate id {item_id!r}")
        index_b[item_id] = (score, slice_name)
    seen: set[str] = set()
    pairs = []
    dropped_a = []
    for item_id, score, slice_name in run_a:
        if item_id in seen:
            raise InputLaw(f"run A: duplicate id {item_id!r}")
        seen.add(item_id)
        if item_id not in index_b:
            dropped_a.append(item_id)
            continue
        b_score, b_slice = index_b[item_id]
        pairs.append((item_id, score, b_score, slice_name, b_slice))
    dropped_b = [item_id for item_id in index_b if item_id not in seen]
    return pairs, dropped_a, dropped_b


# ---------------------------------------------------------------- aggregation

def _r(value):
    return None if value is None else round(float(value), ROUND_DP)


def summarize(name: str, diffs: list[float], *, iters: int, permutations: int,
              confidence: float, seed: int) -> dict:
    """One group (overall or slice) -> its statistics."""
    n = len(diffs)
    row = {
        "group": name,
        "n": n,
        "insufficient": n < 2,
        "mean_delta": _r(mean(diffs)) if n else None,
        "sd_delta": _r(sample_sd(diffs)),
        "n_positive": sum(1 for d in diffs if d > 0),
        "n_negative": sum(1 for d in diffs if d < 0),
        "n_ties": sum(1 for d in diffs if d == 0),
    }
    if n < 2:
        row.update({"ci_low": None, "ci_high": None, "ci_width": None, "se": None,
                    "p_value": None, "permutation_mode": None,
                    "permutations": 0, "ci_excludes_zero": None})
        return row
    boot = bootstrap_delta(diffs, iters, confidence, seed)
    perm = signflip_p(diffs, permutations, seed)
    row.update({
        "ci_low": _r(boot["lo"]),
        "ci_high": _r(boot["hi"]),
        "ci_width": _r(boot["width"]),
        "se": _r(boot["se"]),
        "p_value": _r(perm["p_value"]),
        "permutation_mode": perm["mode"],
        "permutations": perm["permutations"],
        "ci_excludes_zero": bool(boot["lo"] > 0.0 or boot["hi"] < 0.0),
    })
    return row


def analyze(pairs, *, iters=DEFAULT_ITERS, permutations=DEFAULT_PERMUTATIONS,
            confidence=DEFAULT_CONFIDENCE, alpha=DEFAULT_ALPHA,
            seed=DEFAULT_SEED, slice_mismatch="a") -> dict:
    """Paired records -> the l3-portfolio/bootstrap-diff-ci/v1 payload."""
    overall_diffs = [b - a for _, a, b, _, _ in pairs]
    slices: dict[str, list[float]] = {}
    mismatched = 0
    for _, a, b, slice_a, slice_b in pairs:
        if slice_a != slice_b:
            mismatched += 1
        name = slice_a if slice_mismatch == "a" else slice_b
        slices.setdefault(name, []).append(b - a)

    overall = summarize("overall", overall_diffs, iters=iters,
                        permutations=permutations, confidence=confidence,
                        seed=seed)
    rows = [summarize(name, slices[name], iters=iters,
                      permutations=permutations, confidence=confidence,
                      seed=seed)
            for name in sorted(slices)]
    family = {row["group"]: row["p_value"] for row in rows
              if row["p_value"] is not None}
    adjusted = holm_adjust(family) if family else {}
    for row in rows:
        row["p_holm"] = _r(adjusted.get(row["group"]))
        row["holm_rejected"] = (None if row["p_holm"] is None
                                else bool(row["p_holm"] <= alpha))
    rows.sort(key=lambda row: (row["p_holm"] is None, row["p_holm"] or 0.0,
                               row["group"]))
    return {
        "schema": SCHEMA,
        "version": VERSION,
        "n_paired": len(pairs),
        "n_slices": len(rows),
        "iterations": iters,
        "permutations": permutations,
        "confidence": confidence,
        "alpha": alpha,
        "seed": seed,
        "slice_mismatch": slice_mismatch,
        "n_slice_mismatched": mismatched,
        "overall": overall,
        "slices": rows,
        "holm_family_size": len(family),
        "holm_rejected": [row["group"] for row in rows if row["holm_rejected"]],
        "insufficient": [row["group"] for row in rows if row["insufficient"]],
    }


def check_gates(res: dict, *, require_significant=False, require_same_ids=False,
                min_holm_significant=None, dropped=(0, 0)) -> list[str]:
    fails = []
    overall = res["overall"]
    if require_significant and not overall["ci_excludes_zero"]:
        fails.append(f"GATE FAIL overall: {res['confidence']} CI "
                     f"[{overall['ci_low']}, {overall['ci_high']}] includes 0")
    if require_same_ids and (dropped[0] or dropped[1]):
        fails.append(f"GATE FAIL id sets differ: {dropped[0]} dropped from run A, "
                     f"{dropped[1]} from run B")
    if min_holm_significant is not None:
        got = len(res["holm_rejected"])
        if got < min_holm_significant:
            fails.append(f"GATE FAIL holm: {got} slice(s) significant after "
                         f"Holm < --min-holm-significant {min_holm_significant}")
    return fails


# -------------------------------------------------------------------- render

def _fmt(v, nd=4) -> str:
    return "n/a" if v is None else f"{v:.{nd}f}"


def _ci(row: dict) -> str:
    if row["ci_low"] is None:
        return "n/a"
    return f"[{row['ci_low']:.4f}, {row['ci_high']:.4f}]"


def _row_line(row: dict) -> str:
    mark = ""
    if row["insufficient"]:
        mark = " !"
    elif row["holm_rejected"]:
        mark = " *"
    return (f"{(row['group'] + mark):<24}{row['n']:>5}{_fmt(row['mean_delta']):>11}"
            f"{_fmt(row['sd_delta']):>10}  {_ci(row):<22}"
            f"{_fmt(row['p_value'], 5):>9}{_fmt(row['p_holm'], 5):>10}")


def render_table(res: dict) -> str:
    head = (f"{'group':<24}{'n':>5}{'mean_d':>11}{'sd_d':>10}  "
            f"{'ci(mean_d)':<22}{'p':>9}{'p_holm':>10}")
    lines = [head, "-" * len(head)]
    overall = dict(res["overall"])
    overall["p_holm"] = None
    overall["holm_rejected"] = None
    lines.append(_row_line(overall))
    if res["slices"]:
        lines.append("-" * len(head))
        lines.extend(_row_line(row) for row in res["slices"])
    lines.append("")
    lines.append(f"paired={res['n_paired']} slices={res['n_slices']} "
                 f"family={res['holm_family_size']} B={res['iterations']} "
                 f"P={res['permutations']} confidence={res['confidence']} "
                 f"alpha={res['alpha']} seed={res['seed']}")
    lines.append(f"holm-rejected: {', '.join(res['holm_rejected']) or 'none'}")
    if res["insufficient"]:
        lines.append("insufficient (n<2): " + ", ".join(res["insufficient"]))
    if res["n_slice_mismatched"]:
        lines.append(f"advisory: {res['n_slice_mismatched']} pair(s) carry "
                     f"different slice labels in the two runs; used run "
                     f"{res['slice_mismatch'].upper()}")
    return "\n".join(lines)


def render_markdown(res: dict) -> str:
    out = [
        f"# Paired bootstrap diff significance ({res['schema']})",
        "",
        f"paired={res['n_paired']} slices={res['n_slices']} "
        f"family={res['holm_family_size']} B={res['iterations']} "
        f"P={res['permutations']} confidence={res['confidence']} "
        f"alpha={res['alpha']} seed={res['seed']}",
        "",
        "| group | n | mean delta | sd | CI | p | p (Holm) | significant |",
        "| --- | ---: | ---: | ---: | --- | ---: | ---: | --- |",
    ]
    overall = dict(res["overall"])
    overall["p_holm"] = None
    overall["holm_rejected"] = None
    for row in [overall] + res["slices"]:
        verdict = ("n/a" if row["holm_rejected"] is None
                   else ("yes" if row["holm_rejected"] else "no"))
        out.append(f"| {row['group']} | {row['n']} | {_fmt(row['mean_delta'])} | "
                   f"{_fmt(row['sd_delta'])} | {_ci(row)} | "
                   f"{_fmt(row['p_value'], 5)} | {_fmt(row['p_holm'], 5)} | "
                   f"{verdict} |")
    out += ["", f"Holm-rejected slices: {', '.join(res['holm_rejected']) or 'none'}"]
    if res["insufficient"]:
        out.append("Insufficient (n<2): " + ", ".join(res["insufficient"]))
    return "\n".join(out) + "\n"


# ----------------------------------------------------------------- generator

def generate_rows(items: int, slices: int, seed: int, effect: float = 0.10,
                  noise: float = 0.08) -> list[dict]:
    """Seeded synthetic PAIRED records: shared latent item difficulty."""
    rng = random.Random(seed)
    rows = []
    for i in range(items):
        slice_name = f"task-{i % max(1, slices) + 1:02d}"
        latent = rng.random()
        a = min(1.0, max(0.0, latent + rng.gauss(0.0, noise)))
        b = min(1.0, max(0.0, latent + effect + rng.gauss(0.0, noise)))
        rows.append({"id": f"item-{i:04d}", "task": slice_name,
                     "a_score": round(a, 6), "b_score": round(b, 6)})
    return rows


def render_jsonl(rows: list[dict]) -> str:
    return "\n".join(json.dumps(r, sort_keys=True) for r in rows) + "\n"


# ----------------------------------------------------------------------- CLI

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Paired bootstrap diff significance between two eval runs "
                    "(id-paired, per-slice CIs, Holm-Bonferroni adjusted)")
    p.add_argument("run_a", nargs="?", default="-",
                   help="baseline JSONL (id + score [+ slice]) or '-' for stdin")
    p.add_argument("run_b", nargs="?",
                   help="candidate JSONL; omit with --paired")
    p.add_argument("--paired", action="store_true",
                   help="read ONE stream of {id, a_score, b_score} records")
    p.add_argument("--id-key")
    p.add_argument("--score-key")
    p.add_argument("--slice-key")
    p.add_argument("--iterations", type=int, default=DEFAULT_ITERS)
    p.add_argument("--permutations", default=str(DEFAULT_PERMUTATIONS),
                   help="'exact' (all 2^n, n <= 15), a count, or 0 to skip")
    p.add_argument("--confidence", type=float, default=DEFAULT_CONFIDENCE)
    p.add_argument("--alpha", type=float, default=DEFAULT_ALPHA)
    p.add_argument("--seed", type=int, default=DEFAULT_SEED)
    p.add_argument("--slice-mismatch", default="a", choices=("a", "b"),
                   help="which run's slice label wins when the two disagree")
    p.add_argument("--require-significant", action="store_true")
    p.add_argument("--require-same-ids", action="store_true")
    p.add_argument("--min-holm-significant", type=int)
    p.add_argument("--json", action="store_true")
    p.add_argument("--json-out", metavar="PATH")
    p.add_argument("--markdown", action="store_true")
    p.add_argument("--quiet", action="store_true")
    p.add_argument("--generate", type=int, metavar="ITEMS",
                   help="emit synthetic paired JSONL and exit")
    p.add_argument("--slices", type=int, default=4)
    p.add_argument("--effect", type=float, default=0.10)
    p.add_argument("--noise", type=float, default=0.08)
    p.add_argument("--version", action="version", version=VERSION)
    return p


def _permutations_arg(raw: str, parser) -> int:
    token = str(raw).strip().lower()
    if token in ("exact", "all", "-1"):
        return -1
    try:
        value = int(token)
    except ValueError:
        parser.error("--permutations must be 'exact', 0, or a count")
    if value < 0:
        parser.error("--permutations must be 'exact', 0, or a count")
    return value


def main(argv=None) -> int:
    p = build_parser()
    args = p.parse_args(argv)
    if args.iterations < 2:
        p.error("--iterations must be >= 2")
    if not 0.0 < args.confidence < 1.0:
        p.error("--confidence must be in (0, 1)")
    if not 0.0 < args.alpha < 1.0:
        p.error("--alpha must be in (0, 1)")
    if args.min_holm_significant is not None and args.min_holm_significant < 0:
        p.error("--min-holm-significant must be >= 0")
    if args.slices < 1:
        p.error("--slices must be >= 1")
    if args.generate is not None and args.generate < 1:
        p.error("--generate must be >= 1")
    for knob in ("effect", "noise"):
        value = getattr(args, knob)
        if not math.isfinite(value) or value < 0.0:
            p.error(f"--{knob} must be a finite number >= 0")
    permutations = _permutations_arg(args.permutations, p)

    if args.generate is not None:
        sys.stdout.write(render_jsonl(generate_rows(
            args.generate, args.slices, args.seed, args.effect, args.noise)))
        return 0
    if args.paired and args.run_b is not None:
        p.error("--paired reads both sides; do not pass run_b")
    if not args.paired and args.run_b is None:
        p.error("two runs are required (or --paired)")

    try:
        if args.paired:
            records = load_source(args.run_a, id_key=args.id_key,
                                  slice_key=args.slice_key, paired=True)
            pairs = []
            seen = set()
            for item_id, a, b, slice_name in records:
                if item_id in seen:
                    raise InputLaw(f"duplicate id {item_id!r}")
                seen.add(item_id)
                pairs.append((item_id, a, b, slice_name, slice_name))
            dropped = ([], [])
        else:
            run_a = load_source(args.run_a, id_key=args.id_key,
                                score_key=args.score_key,
                                slice_key=args.slice_key)
            run_b = load_source(args.run_b, id_key=args.id_key,
                                score_key=args.score_key,
                                slice_key=args.slice_key)
            pairs, drop_a, drop_b = pair_runs(run_a, run_b)
            dropped = (drop_a, drop_b)
        if len(pairs) < 2:
            raise InputLaw(f"need at least 2 paired items, got {len(pairs)}")
        res = analyze(pairs, iters=args.iterations, permutations=permutations,
                      confidence=args.confidence, alpha=args.alpha,
                      seed=args.seed, slice_mismatch=args.slice_mismatch)
        res["dropped_from_a"] = len(dropped[0])
        res["dropped_from_b"] = len(dropped[1])
        fails = check_gates(res, require_significant=args.require_significant,
                            require_same_ids=args.require_same_ids,
                            min_holm_significant=args.min_holm_significant,
                            dropped=dropped)
    except InputLaw as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 3
    except OSError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 3

    payload = json.dumps(res, sort_keys=True, indent=1)
    if args.json_out:
        try:
            with open(args.json_out, "w", encoding="utf-8") as handle:
                handle.write(payload + "\n")
        except OSError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 3
    for msg in fails:
        print(msg, file=sys.stderr)
    if res["dropped_from_a"] or res["dropped_from_b"]:
        print(f"ADVISORY dropped {res['dropped_from_a']} id(s) from run A, "
              f"{res['dropped_from_b']} from run B", file=sys.stderr)
    for name in res["insufficient"]:
        print(f"ADVISORY {name}: fewer than 2 paired items", file=sys.stderr)

    rc = 1 if fails else 0
    if args.quiet:
        state = "GATE" if fails else "CLEAN"
        print(f"BOOTDIFF {state} rc={rc} paired={res['n_paired']} "
              f"slices={res['n_slices']} holm={len(res['holm_rejected'])}")
    elif args.json:
        sys.stdout.write(payload + "\n")
    elif args.markdown:
        sys.stdout.write(render_markdown(res))
    else:
        print(render_table(res))
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
