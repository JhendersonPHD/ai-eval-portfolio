#!/usr/bin/env python3
"""Exact binomial power: minimum n for a pass-rate regression test.

Pure Python, stdlib only. Given a baseline pass rate ``--p0`` and the
regression rate ``--p1`` to detect, find the smallest sample size ``n``
whose exact one-sided binomial test (``--direction`` lower for a drop,
higher for a rise) has size <= ``--alpha`` and power >= ``--power``.

For direction lower, the rejection region is ``X <= k`` where ``k`` is
the largest count with ``P(X <= k | p0) <= alpha``; power is
``P(X <= k | p1)``. Direction higher mirrors this with ``X >= k``.
All probabilities are exact ``math.comb`` sums (no normal approximation),
so small-n discreteness is real: achieved alpha/power may sit below the
targets, never above. ``--max-n`` (default 10000) bounds the search;
``n: null`` when no size in range reaches the target power.

Schema ``l3-portfolio/binomial-power/v1``. ``--out`` writes the JSON
report (stdout default). Exit 0 ok, 2 bad parameters.
"""
import argparse
import json
import math
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/binomial-power/v1"
def _pmf(k, n, p):
    return math.comb(n, k) * p ** k * (1 - p) ** (n - k)


def _critical_and_power(n, p0, p1, alpha, direction):
    """Return (critical_k, achieved_alpha, achieved_power) or None if k invalid."""
    def prefix(p):
        pmfs = [_pmf(i, n, p) for i in range(n + 1)]
        return [sum(pmfs[:k + 1]) for k in range(n + 1)]
    cdf0, cdf1 = prefix(p0), prefix(p1)
    if direction == "lower":
        k = max((k for k in range(n + 1) if cdf0[k] <= alpha), default=None)
        if k is None:
            return None
        return k, cdf0[k], cdf1[k]
    # Higher: P(X >= k) = 1 - P(X <= k-1); k = smallest with tail <= alpha.
    k = min((k for k in range(n + 1) if (1 - cdf0[k - 1] if k else 1.0) <= alpha), default=None)
    if k is None:
        return None
    return k, (1 - cdf0[k - 1] if k else 1.0), (1 - cdf1[k - 1] if k else 1.0)


def minimum_n(p0, p1, alpha=0.05, power=0.8, direction="lower", max_n=10000):
    """Smallest n meeting size and power targets; None if none <= max_n."""
    for n in range(1, max_n + 1):
        result = _critical_and_power(n, p0, p1, alpha, direction)
        if result is not None and result[2] >= power:
            k, achieved_alpha, achieved_power = result
            return {"n": n, "critical_k": k, "achieved_alpha": achieved_alpha,
                    "achieved_power": achieved_power}
    return {"n": None, "critical_k": None, "achieved_alpha": None,
            "achieved_power": None}


def build_report(p0, p1, alpha=0.05, power=0.8, direction="lower", max_n=10000):
    return {"schema": SCHEMA, "p0": p0, "p1": p1, "alpha": alpha, "power": power,
            "direction": direction, "max_n": max_n,
            **minimum_n(p0, p1, alpha, power, direction, max_n)}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--p0", type=float, required=True, help="baseline pass rate in (0, 1)")
    ap.add_argument("--p1", type=float, required=True, help="alternative pass rate in (0, 1)")
    ap.add_argument("--alpha", type=float, default=0.05)
    ap.add_argument("--power", type=float, default=0.8)
    ap.add_argument("--direction", choices=("lower", "higher"), default="lower")
    ap.add_argument("--max-n", type=int, default=10000)
    ap.add_argument("--json", action="store_true",
                    help="print JSON report (default output)")
    ap.add_argument("--out", default=None, help="write JSON report to this path")
    args = ap.parse_args(argv)
    valid = (0 < args.p0 < 1 and 0 < args.p1 < 1 and args.p0 != args.p1
             and 0 < args.alpha < 1 and 0 < args.power < 1 and args.max_n >= 1
             and (args.p1 < args.p0 if args.direction == "lower" else args.p1 > args.p0))
    if not valid:
        print("binomial_power_cli: need 0<p0,p1<1, p1<p0 (lower) or p1>p0 (higher), "
              "0<alpha,power<1, --max-n >= 1", file=sys.stderr)
        return 2
    report = build_report(args.p0, args.p1, args.alpha, args.power, args.direction, args.max_n)
    text_out = json.dumps(report, indent=2) + "\n"
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text_out, encoding="utf-8")
    print(text_out, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
