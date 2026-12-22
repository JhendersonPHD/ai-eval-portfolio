#!/usr/bin/env python3
"""Wave 178 (2026-12-21) — seeded Wilson / bootstrap CI calculator (queue w2415-3).

Standalone, stdlib-only, offline, deterministic: reads pass/fail JSONL eval
logs (one JSON object per line), computes seeded Wilson score intervals and
seeded bootstrap percentile intervals for the pass rate, and reports both in
text or JSON. Reproducibility law: the bootstrap draws come from
``random.Random(seed)`` only — no clock, no hash-order — so the same log +
seed + iteration count reproduces the same bounds byte for byte.

Accepted per-line schema (first match wins):
  - ``{"pass": true}`` / ``{"passed": true}`` / ``{"ok": false}`` (bool)
  - ``{"status": "pass"}`` / ``{"result": "fail"}`` (case-insensitive strings)
Any other line shape (non-JSON, non-object, missing/ill-typed field) is a
``bad_line`` violation and is NOT counted toward n.

Laws (all pinned by test_wilson_bootstrap_ci_pins.py):
  - Wilson 95% interval is the score interval (Brown/Cao/DasGupta 2001):
      center = (p + z^2/2n) / (1 + z^2/n)
      half   = z/(1 + z^2/n) * sqrt(p(1-p)/n + z^2/4n^2)
    clamped to [0, 1]; p = 1 => high == 1 exactly, p = 0 => low == 0 exactly.
  - z is derived from the confidence level by bisection on math.erf
    (stdlib only); z(0.95) = 1.959964 (±1e-4) and z is strictly increasing.
  - Bootstrap percentile bounds use nearest-rank on the sorted B resampled
    pass rates: lo = rates[ceil(alpha/2 * B) - 1], hi = rates[ceil((1-alpha/2)
    * B) - 1], both clamped into [0, B-1]; resamples via rng.choices.
  - Deterministic file order: files are processed sorted by resolved path.
  - rc law (house): 0 = computed clean, 2 = violations (bad_line / empty_log),
    1 = IO error (missing/unreadable file, bad CLI args).
  - JSON schema id: l3-portfolio/ci-estimate/v1.

Search grounding (search_hub web 2026-12-21): aievals.co
"Statistical Methods for LLM Evals" + "Confidence intervals: Wilson and
Clopper-Pearson" — Wilson 95% interval for binary pass rates; bootstrap
percentile interval where Wilson does not apply; both reported side by side.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys
from pathlib import Path

SCHEMA_ID = "l3-portfolio/ci-estimate/v1"
DEFAULT_SEED = 20261221
DEFAULT_ITERS = 2000
DEFAULT_CONFIDENCE = 0.95

_TRUE_KEYS = ("pass", "passed", "ok")
_VERDICT_KEYS = ("status", "result")
_PASS_WORDS = {"pass", "passed", "ok", "true", "1"}
_FAIL_WORDS = {"fail", "failed", "error", "false", "0"}


def norm_ppf(p: float) -> float:
    """Inverse standard-normal CDF by bisection on math.erf (stdlib only)."""
    if not 0.0 < p < 1.0:
        raise ValueError("p must be in (0, 1)")
    lo, hi = 0.0, 10.0
    for _ in range(80):
        mid = (lo + hi) / 2.0
        if 0.5 * (1.0 + math.erf(mid / math.sqrt(2.0))) < p:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2.0


def z_for_confidence(confidence: float) -> float:
    """Two-sided z such that P(|Z| <= z) == confidence."""
    if not 0.0 < confidence < 1.0:
        raise ValueError("confidence must be in (0, 1)")
    return norm_ppf(1.0 - (1.0 - confidence) / 2.0)


def wilson_ci(k: int, n: int, z: float) -> tuple[float, float]:
    """Wilson score interval for k passes out of n, clamped to [0, 1]."""
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    denom = 1.0 + z * z / n
    center = (p + z * z / (2.0 * n)) / denom
    half = (z / denom) * math.sqrt(p * (1.0 - p) / n + z * z / (4.0 * n * n))
    low = max(0.0, center - half)
    high = min(1.0, center + half)
    # Epsilon snap: float cancellation leaves ~1e-17 dust at the exact edges
    # (p = 0 / p = 1); the law is exactness, so snap within 1e-12.
    if low < 1e-12:
        low = 0.0
    if high > 1.0 - 1e-12:
        high = 1.0
    return (low, high)


def parse_outcome(line: str) -> tuple[bool | None, str | None]:
    """(outcome, violation-kind) for one JSONL line. outcome None => violation."""
    try:
        obj = json.loads(line)
    except json.JSONDecodeError:
        return (None, "bad_line")
    if not isinstance(obj, dict):
        return (None, "bad_line")
    for key in _TRUE_KEYS:
        if key in obj:
            if isinstance(obj[key], bool):
                return (obj[key], None)
            return (None, "bad_line")
    for key in _VERDICT_KEYS:
        if key in obj:
            val = obj[key]
            if isinstance(val, str):
                low = val.strip().lower()
                if low in _PASS_WORDS:
                    return (True, None)
                if low in _FAIL_WORDS:
                    return (False, None)
            return (None, "bad_line")
    return (None, "bad_line")


def bootstrap_ci(outcomes: list[bool], seed: int, iters: int,
                 alpha: float) -> tuple[float, float]:
    """Nearest-rank percentile bootstrap CI over resampled pass rates."""
    n = len(outcomes)
    if n == 0:
        return (0.0, 0.0)
    rng = random.Random(seed)
    rates: list[float] = []
    for _ in range(iters):
        sample = rng.choices(outcomes, k=n)
        rates.append(sum(sample) / n)
    rates.sort()
    lo_idx = min(iters - 1, max(0, math.ceil(alpha / 2.0 * iters) - 1))
    hi_idx = min(iters - 1, max(0, math.ceil((1.0 - alpha / 2.0) * iters) - 1))
    return (rates[lo_idx], rates[hi_idx])


def estimate_file(path: Path, seed: int, iters: int, confidence: float,
                  ) -> dict:
    """Parse one JSONL log and compute Wilson + bootstrap estimates."""
    violations: list[str] = []
    outcomes: list[bool] = []
    with path.open("r", encoding="utf-8") as fh:
        for lineno, line in enumerate(fh, 1):
            if not line.strip():
                continue
            outcome, kind = parse_outcome(line)
            if outcome is None:
                violations.append(f"{path.name}:{lineno}:{kind}")
            else:
                outcomes.append(outcome)
    n = len(outcomes)
    k = sum(outcomes)
    z = z_for_confidence(confidence)
    if n == 0:
        violations.append(f"{path.name}:1:empty_log")
    wilson = wilson_ci(k, n, z)
    boot = bootstrap_ci(outcomes, seed, iters, 1.0 - confidence)
    return {
        "path": str(path),
        "n": n,
        "passes": k,
        "pass_rate": (k / n) if n else None,
        "z": z,
        "wilson": {"low": wilson[0], "high": wilson[1]},
        "bootstrap": {
            "seed": seed,
            "iters": iters,
            "low": boot[0],
            "high": boot[1],
        },
        "violations": violations,
    }


def build_report(paths: list[Path], seed: int, iters: int,
                 confidence: float) -> dict:
    ordered = sorted(paths, key=lambda p: str(p.resolve()))
    estimates = [estimate_file(p, seed, iters, confidence) for p in ordered]
    violations = [v for est in estimates for v in est["violations"]]
    return {
        "schema": SCHEMA_ID,
        "seed": seed,
        "bootstrap_iters": iters,
        "confidence": confidence,
        "estimates": estimates,
        "violations": violations,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("logs", nargs="+", type=Path, help="pass/fail JSONL logs")
    ap.add_argument("--seed", type=int, default=DEFAULT_SEED,
                    help="bootstrap RNG seed (default %(default)s)")
    ap.add_argument("--bootstrap-iters", type=int, default=DEFAULT_ITERS,
                    help="bootstrap resample count (default %(default)s)")
    ap.add_argument("--confidence", type=float, default=DEFAULT_CONFIDENCE,
                    help="two-sided confidence level (default %(default)s)")
    ap.add_argument("--json", action="store_true", help="JSON report on stdout")
    args = ap.parse_args(argv)

    if args.bootstrap_iters < 1:
        ap.error("--bootstrap-iters must be >= 1")
    missing = [str(p) for p in args.logs if not p.is_file()]
    if missing:
        for m in missing:
            print(f"ERROR: missing log {m}", file=sys.stderr)
        return 1

    report = build_report(args.logs, args.seed, args.bootstrap_iters,
                          args.confidence)

    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        for est in report["estimates"]:
            rate = "n/a" if est["pass_rate"] is None else f"{est['pass_rate']:.4f}"
            print(f"{est['path']}: n={est['n']} passes={est['passes']} "
                  f"rate={rate}")
            print(f"  wilson    [{est['wilson']['low']:.4f}, "
                  f"{est['wilson']['high']:.4f}] z={est['z']:.6f}")
            print(f"  bootstrap [{est['bootstrap']['low']:.4f}, "
                  f"{est['bootstrap']['high']:.4f}] "
                  f"seed={est['bootstrap']['seed']} "
                  f"iters={est['bootstrap']['iters']}")
        for v in report["violations"]:
            print(f"VIOLATION {v}")

    return 2 if report["violations"] else 0


if __name__ == "__main__":
    sys.exit(main())
