"""Episode step-latency percentiles for CUA evaluation traces (pure stdlib).

Extracts per-step latencies (milliseconds) from evaluation traces and
reports p50/p95 latency across episodes. Percentiles use linear
interpolation (type 7, the NumPy default): rank ``p/100 * (n - 1)``
interpolated between neighbouring sorted values. Step dicts may carry
``latency_ms``/``duration_ms``/``elapsed_ms``/``dt_ms`` (ms) or
``latency_s``/``duration_s`` (seconds, converted to ms); bare numbers
are taken as ms. No CLI.

Public API: ``percentile``, ``latency_percentiles``, ``step_latencies``,
``episode_latency_summary``, ``episode_latency_report``.
Report schema ``l3-portfolio/wt4-ep-lat-quant/v1``.
"""
import math

SCHEMA = "l3-portfolio/wt4-ep-lat-quant/v1"
_MS_KEYS = ("latency_ms", "duration_ms", "elapsed_ms", "dt_ms")
_S_KEYS = ("latency_s", "duration_s", "elapsed_s", "dt_s")


def _as_ms(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"latency must be a number, got {value!r}")
    ms = float(value)
    if not math.isfinite(ms) or ms < 0:
        raise ValueError(f"latency must be finite and >= 0, got {value!r}")
    return ms


def percentile(values, p):
    """Linear-interpolation percentile of ``values`` for ``p`` in [0, 100]."""
    if not 0 <= p <= 100:
        raise ValueError("p must be in [0, 100]")
    vals = sorted(_as_ms(v) for v in values)
    if not vals:
        raise ValueError("percentile of empty values")
    if len(vals) == 1:
        return vals[0]
    rank = p / 100 * (len(vals) - 1)
    lo, hi = math.floor(rank), math.ceil(rank)
    if lo == hi:
        return vals[lo]
    return vals[lo] + (vals[hi] - vals[lo]) * (rank - lo)


def latency_percentiles(values, percentiles=(50, 95)):
    """Return ``{"p50": ..., "p95": ...}`` (keys from requested percentiles)."""
    return {f"p{int(p)}": round(percentile(values, p), 4)
            for p in percentiles}


def step_latencies(trace):
    """Extract step latencies (ms) from one trace.

    Accepts an iterable of step dicts/numbers, or a dict with a
    ``"steps"`` list. Raises ValueError on missing/non-numeric latencies.
    """
    if isinstance(trace, dict):
        trace = trace.get("steps")
        if trace is None:
            raise ValueError("trace dict has no 'steps' list")
    latencies = []
    for step in trace:
        if isinstance(step, dict):
            for key in _MS_KEYS:
                if key in step:
                    latencies.append(_as_ms(step[key]))
                    break
            else:
                for key in _S_KEYS:
                    if key in step:
                        latencies.append(_as_ms(step[key]) * 1000.0)
                        break
                else:
                    raise ValueError(f"step has no latency key: {step!r}")
        else:
            latencies.append(_as_ms(step))
    return latencies


def _summary(latencies):
    if not latencies:
        return {"count": 0, "p50": None, "p95": None, "mean": None,
                "min": None, "max": None}
    pct = latency_percentiles(latencies)
    return {"count": len(latencies), "p50": pct["p50"], "p95": pct["p95"],
            "mean": round(sum(latencies) / len(latencies), 4),
            "min": min(latencies), "max": max(latencies)}


def episode_latency_summary(trace):
    """p50/p95/mean/min/max summary for one episode trace."""
    return _summary(step_latencies(trace))


def episode_latency_report(episodes):
    """Per-episode summaries plus pooled p50/p95 across all episodes."""
    per_episode, pooled = [], []
    for index, episode in enumerate(episodes):
        latencies = step_latencies(episode)
        pooled.extend(latencies)
        entry = {"episode": index}
        entry.update(_summary(latencies))
        per_episode.append(entry)
    overall = _summary(pooled)
    return {"schema": SCHEMA, "episodes": len(per_episode),
            "episodes_detail": per_episode, "overall": overall}
