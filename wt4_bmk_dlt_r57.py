"""Benchmark delta report for two grounding eval snapshots (pure stdlib).

Compares per-metric proportions (``successes`` out of ``n``) between a
baseline and a candidate snapshot. Each metric gets a delta, a pooled
two-proportion z statistic, and a two-sided normal p-value (via
``math.erf``). A metric is flagged ``regression`` when it drops by at
least ``min_delta`` and ``p < alpha``; ``improvement`` symmetrically;
otherwise ``flat``. Metrics with either snapshot at ``n == 0`` are
``insufficient`` (delta/z/p None).

Snapshots are mappings ``metric -> (successes, n)`` or
``metric -> {"successes": k, "n": n}``. Metrics present in only one
snapshot are compared against ``(0, 0)`` (insufficient).

Public API: ``compare_metric``, ``compare_snapshots``.
Report schema ``l3-portfolio/wt4-bmk-dlt-r57/v1``. No CLI.
"""
import math

SCHEMA = "l3-portfolio/wt4-bmk-dlt-r57/v1"
DEFAULT_ALPHA = 0.05
DEFAULT_MIN_DELTA = 0.01


def _parse_entry(entry, metric):
    if isinstance(entry, dict):
        try:
            successes, n = entry["successes"], entry["n"]
        except KeyError:
            raise ValueError(f"metric {metric!r} needs successes and n: {entry!r}") from None
    else:
        try:
            successes, n = entry
        except (TypeError, ValueError):
            raise ValueError(f"metric {metric!r} must be (successes, n), got {entry!r}") from None
    if isinstance(n, bool) or not isinstance(n, int) or n < 0:
        raise ValueError(f"metric {metric!r} n must be a non-negative int, got {n!r}")
    if isinstance(successes, bool) or not isinstance(successes, int) \
            or not 0 <= successes <= n:
        raise ValueError(f"metric {metric!r} successes must be an int in [0, n], got {successes!r}")
    return successes, n


def _normal_cdf(x):
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def compare_metric(metric, base, cand, alpha=DEFAULT_ALPHA,
                   min_delta=DEFAULT_MIN_DELTA):
    """Compare one metric's (successes, n) between baseline and candidate."""
    if not 0 < alpha < 1:
        raise ValueError(f"alpha must be in (0, 1), got {alpha!r}")
    if min_delta < 0:
        raise ValueError(f"min_delta must be >= 0, got {min_delta!r}")
    bk, bn = _parse_entry(base, metric)
    ck, cn = _parse_entry(cand, metric)
    result = {"metric": metric, "base": (bk, bn), "candidate": (ck, cn),
              "base_accuracy": bk / bn if bn else None,
              "candidate_accuracy": ck / cn if cn else None,
              "delta": None, "z": None, "p": None, "flag": "insufficient"}
    if not bn or not cn:
        return result
    p1, p2 = bk / bn, ck / cn
    pooled = (bk + ck) / (bn + cn)
    se = math.sqrt(pooled * (1 - pooled) * (1 / bn + 1 / cn))
    if se == 0.0:  # both proportions 0 or both 1: no variance
        z, p = 0.0, 1.0
    else:
        z = (p2 - p1) / se
        p = 2.0 * (1.0 - _normal_cdf(abs(z)))
    delta = p2 - p1
    if delta <= -min_delta and p < alpha:
        flag = "regression"
    elif delta >= min_delta and p < alpha:
        flag = "improvement"
    else:
        flag = "flat"
    result.update(delta=delta, z=z, p=p, flag=flag)
    return result


def compare_snapshots(base, cand, alpha=DEFAULT_ALPHA,
                      min_delta=DEFAULT_MIN_DELTA):
    """Compare two snapshots over the sorted union of their metrics."""
    entries = []
    for metric in sorted(set(base) | set(cand)):
        entries.append(compare_metric(metric, base.get(metric, (0, 0)),
                                      cand.get(metric, (0, 0)),
                                      alpha=alpha, min_delta=min_delta))
    flags = {flag: sum(1 for e in entries if e["flag"] == flag)
             for flag in ("regression", "improvement", "flat", "insufficient")}
    return {
        "schema": SCHEMA,
        "alpha": alpha,
        "min_delta": min_delta,
        "metrics": len(entries),
        "flags": flags,
        "entries": entries,
    }
