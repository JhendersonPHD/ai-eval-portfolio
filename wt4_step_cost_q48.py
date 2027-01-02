"""Trajectory step cost sum (pure stdlib).

Aggregates per-step token, latency, and retry costs for CUA benchmark
traces. A step is a dict with optional keys (aliases accepted):

- ``action`` (default ``"unknown"``)
- tokens: ``prompt_tokens``/``input_tokens``, ``completion_tokens``/
  ``output_tokens`` (missing = 0)
- latency: ``latency_ms``/``duration_ms`` (missing = 0)
- retries: ``retries``/``retry_count`` (missing = 0)
- explicit ``cost_usd`` (missing = priced from tokens, else 0)

``aggregate_steps`` sums one trace; ``aggregate_traces`` batches traces
(list of step lists, or ``{id, steps}`` dicts). Pricing is per 1k
tokens: ``price_per_1k={"input": x, "output": y}``. Retry cost is
reported separately (retry token/latency already included in step
totals when the trace records them). No CLI.

Public API: ``normalize_step``, ``aggregate_steps``, ``aggregate_traces``.
Report schema ``l3-portfolio/wt4-step-cost-q48/v1``.
"""
SCHEMA = "l3-portfolio/wt4-step-cost-q48/v1"


def _num(value, name, default=0.0):
    if value is None:
        return default
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a number")
    if value < 0:
        raise ValueError(f"{name} must be >= 0")
    return float(value)


def _first(step, names):
    for name in names:
        if name in step:
            return step[name]
    return None


def _price(value, name):
    if value is None:
        return 0.0
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
        raise ValueError(f"price_per_1k[{name!r}] must be >= 0")
    return float(value)


def normalize_step(step, price_per_1k=None):
    """Normalize one step dict to token/latency/retry/cost fields."""
    if not isinstance(step, dict):
        raise ValueError("step must be a dict")
    pricing = price_per_1k or {}
    prompt = _num(_first(step, ("prompt_tokens", "input_tokens")), "prompt_tokens")
    completion = _num(_first(step, ("completion_tokens", "output_tokens")),
                      "completion_tokens")
    latency = _num(_first(step, ("latency_ms", "duration_ms")), "latency_ms")
    retries = _num(_first(step, ("retries", "retry_count")), "retries")
    if retries != int(retries):
        raise ValueError("retries must be an integer")
    explicit = _first(step, ("cost_usd", "cost"))
    if explicit is not None:
        cost = _num(explicit, "cost_usd")
    else:
        cost = (prompt * _price(pricing.get("input"), "input")
                + completion * _price(pricing.get("output"), "output")) / 1000.0
    return {"action": str(step.get("action", "unknown") or "unknown"),
            "prompt_tokens": prompt, "completion_tokens": completion,
            "total_tokens": prompt + completion, "latency_ms": latency,
            "retries": int(retries), "cost_usd": cost}


def aggregate_steps(steps, price_per_1k=None):
    """Sum token, latency, retry, and cost fields over one trace."""
    normalized = [normalize_step(s, price_per_1k) for s in steps]
    by_action = {}
    for entry in normalized:
        bucket = by_action.setdefault(entry["action"], {
            "steps": 0, "prompt_tokens": 0.0, "completion_tokens": 0.0,
            "total_tokens": 0.0, "latency_ms": 0.0, "retries": 0,
            "cost_usd": 0.0})
        bucket["steps"] += 1
        for key in ("prompt_tokens", "completion_tokens", "total_tokens",
                    "latency_ms", "cost_usd"):
            bucket[key] += entry[key]
        bucket["retries"] += entry["retries"]
    total = {"schema": SCHEMA, "steps": len(normalized),
             "prompt_tokens": sum(e["prompt_tokens"] for e in normalized),
             "completion_tokens": sum(e["completion_tokens"] for e in normalized),
             "total_tokens": sum(e["total_tokens"] for e in normalized),
             "latency_ms": sum(e["latency_ms"] for e in normalized),
             "retries": sum(e["retries"] for e in normalized),
             "cost_usd": sum(e["cost_usd"] for e in normalized),
             "by_action": {k: {**v, "prompt_tokens": round(v["prompt_tokens"], 4),
                               "completion_tokens": round(v["completion_tokens"], 4),
                               "total_tokens": round(v["total_tokens"], 4),
                               "latency_ms": round(v["latency_ms"], 4),
                               "cost_usd": round(v["cost_usd"], 6)}
                           for k, v in sorted(by_action.items())},
             "steps_detail": normalized}
    for key in ("prompt_tokens", "completion_tokens", "total_tokens", "latency_ms"):
        total[key] = round(total[key], 4)
    total["cost_usd"] = round(total["cost_usd"], 6)
    return total


def aggregate_traces(traces, price_per_1k=None):
    """Aggregate each trace; return (entries, report)."""
    entries = []
    for trace in traces:
        if isinstance(trace, dict) and "steps" in trace:
            entry = aggregate_steps(trace["steps"], price_per_1k)
            entry["id"] = trace.get("id")
        else:
            entry = aggregate_steps(trace, price_per_1k)
            entry["id"] = None
        entries.append(entry)
    return entries, {"schema": SCHEMA, "traces": len(entries),
                     "total_steps": sum(e["steps"] for e in entries),
                     "total_prompt_tokens": round(sum(e["prompt_tokens"] for e in entries), 4),
                     "total_completion_tokens": round(sum(e["completion_tokens"] for e in entries), 4),
                     "total_tokens": round(sum(e["total_tokens"] for e in entries), 4),
                     "total_latency_ms": round(sum(e["latency_ms"] for e in entries), 4),
                     "total_retries": sum(e["retries"] for e in entries),
                     "total_cost_usd": round(sum(e["cost_usd"] for e in entries), 6),
                     "entries": entries}
