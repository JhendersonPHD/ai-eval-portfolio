"""Wilson score confidence intervals for per-category accuracy slices.

For a slice with ``k`` correct out of ``n`` trials, the Wilson interval
is the inversion of the score test::

    denom  = 1 + z^2 / n
    centre = (phat + z^2 / (2n)) / denom
    half   = z * sqrt(phat(1-phat)/n + z^2 / (4n^2)) / denom

It stays inside [0, 1] and behaves well for small ``n`` and extreme
proportions, unlike the normal approximation. ``z`` defaults to 1.96
(95%). ``n == 0`` yields a (0.0, 1.0) interval with accuracy None.

Public API: ``wilson_interval``, ``slice_interval``, ``evaluate_slices``,
``intervals_overlap``.
Report schema ``l3-portfolio/wt4-slc-ci-r56/v1``. No CLI.
"""
import math

SCHEMA = "l3-portfolio/wt4-slc-ci-r56/v1"
DEFAULT_Z = 1.96


def _validate_counts(successes, n):
    if isinstance(n, bool) or not isinstance(n, int) or n < 0:
        raise ValueError(f"n must be a non-negative int, got {n!r}")
    if isinstance(successes, bool) or not isinstance(successes, int) \
            or not 0 <= successes <= n:
        raise ValueError(f"successes must be an int in [0, n], got {successes!r}")


def wilson_interval(successes, n, z=DEFAULT_Z):
    """Return ``(low, high)`` Wilson interval for successes/n at level z."""
    _validate_counts(successes, n)
    if not isinstance(z, (int, float)) or isinstance(z, bool) or z <= 0:
        raise ValueError(f"z must be a positive number, got {z!r}")
    if n == 0:
        return (0.0, 1.0)
    phat = successes / n
    z2 = z * z
    denom = 1.0 + z2 / n
    centre = (phat + z2 / (2 * n)) / denom
    half = z * math.sqrt(phat * (1 - phat) / n + z2 / (4 * n * n)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


def slice_interval(category, successes, n, z=DEFAULT_Z):
    """Interval entry for one named slice, with accuracy and width."""
    low, high = wilson_interval(successes, n, z=z)
    return {
        "category": category,
        "successes": successes,
        "n": n,
        "accuracy": successes / n if n else None,
        "low": low,
        "high": high,
        "width": high - low,
        "z": float(z),
    }


def evaluate_slices(records, z=DEFAULT_Z):
    """Aggregate ``(category, correct)`` records into sorted slice entries.

    ``correct`` must be a bool. Returns (entries, report) with entries
    sorted by category name for deterministic output.
    """
    counts = {}
    for category, correct in records:
        if not isinstance(correct, bool):
            raise ValueError(f"correct must be a bool, got {correct!r}")
        k, n = counts.get(category, (0, 0))
        counts[category] = (k + int(correct), n + 1)
    entries = [slice_interval(cat, k, n, z=z)
               for cat, (k, n) in sorted(counts.items())]
    total_n = sum(e["n"] for e in entries)
    total_k = sum(e["successes"] for e in entries)
    report = {
        "schema": SCHEMA,
        "slices": len(entries),
        "checked": total_n,
        "overall": slice_interval("overall", total_k, total_n, z=z),
        "entries": entries,
    }
    return entries, report


def intervals_overlap(a, b):
    """True when two (low, high) intervals intersect (edges inclusive)."""
    return a[0] <= b[1] and b[0] <= a[1]
