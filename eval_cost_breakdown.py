"""Eval token cost breakdown by benchmark slice and token kind.

Pure Python, stdlib only. No CLI wrapper.

Usage records carry the four token kinds reported by modern APIs:
``prompt`` (uncached input), ``cached`` (prompt-cache hits, a subset
of prompt), ``reasoning`` (hidden thinking tokens, a subset of
output) and ``output`` (visible completion). Pricing is per 1M
tokens per model; ``cached`` defaults to the prompt rate and
``reasoning`` to the output rate when omitted.

Report schema ``l3-portfolio/eval-cost-breakdown/v1``. Money is
rounded to 6 decimals; shares are fractions of the grand total.
"""
from dataclasses import dataclass

SCHEMA = "l3-portfolio/eval-cost-breakdown/v1"
KINDS = ("prompt", "cached", "reasoning", "output")


@dataclass(frozen=True)
class UsageRecord:
    model: str
    slice: str  # benchmark slice, e.g. "cua-grounding" / "codegen"
    prompt_tokens: int = 0
    cached_tokens: int = 0
    reasoning_tokens: int = 0
    output_tokens: int = 0

    def __post_init__(self):
        if not self.model or not self.slice:
            raise ValueError("model and slice must be non-empty")
        for name in ("prompt_tokens", "cached_tokens",
                     "reasoning_tokens", "output_tokens"):
            v = getattr(self, name)
            if not isinstance(v, int) or isinstance(v, bool) or v < 0:
                raise ValueError(f"{name} must be a non-negative int")
        if self.cached_tokens > self.prompt_tokens:
            raise ValueError("cached_tokens cannot exceed prompt_tokens")
        if self.reasoning_tokens > self.output_tokens:
            raise ValueError("reasoning_tokens cannot exceed output_tokens")


def _rates(pricing, model):
    if model not in pricing:
        raise KeyError(f"no pricing for model {model!r}")
    rates = pricing[model]
    if "prompt" not in rates or "output" not in rates:
        raise ValueError(f"pricing for {model!r} needs 'prompt' and 'output' rates")
    for k, v in rates.items():
        if k not in KINDS or not isinstance(v, (int, float)) or v < 0:
            raise ValueError(f"bad rate {k}={v!r} for {model!r}")
    return {
        "prompt": float(rates["prompt"]),
        "cached": float(rates.get("cached", rates["prompt"])),
        "reasoning": float(rates.get("reasoning", rates["output"])),
        "output": float(rates["output"]),
    }


def price_record(record, pricing):
    """Return per-kind costs and total for one record (USD)."""
    rates = _rates(pricing, record.model)
    tokens = {"prompt": record.prompt_tokens, "cached": record.cached_tokens,
              "reasoning": record.reasoning_tokens,
              "output": record.output_tokens}
    costs = {k: round(tokens[k] * rates[k] / 1_000_000, 6) for k in KINDS}
    return {**costs, "total": round(sum(costs.values()), 6)}


def _accumulate(bucket, record, costs):
    bucket["records"] += 1
    bucket["tokens"]["prompt"] += record.prompt_tokens
    bucket["tokens"]["cached"] += record.cached_tokens
    bucket["tokens"]["reasoning"] += record.reasoning_tokens
    bucket["tokens"]["output"] += record.output_tokens
    for k in KINDS:
        bucket["cost"][k] = round(bucket["cost"][k] + costs[k], 6)
    bucket["cost"]["total"] = round(bucket["cost"]["total"] + costs["total"], 6)


def _new_bucket():
    return {"records": 0, "tokens": {k: 0 for k in KINDS},
            "cost": {**{k: 0.0 for k in KINDS}, "total": 0.0}}


def breakdown(records, pricing):
    """Aggregate records by slice and by model, with shares of total.

    Returns ``{schema, by_slice, by_model, totals}``. Buckets are
    sorted by key for deterministic output. ``share`` is the bucket's
    fraction of the grand total cost (0.0 when total is 0).
    """
    by_slice, by_model = {}, {}
    totals = _new_bucket()
    for record in records:
        costs = price_record(record, pricing)
        _accumulate(by_slice.setdefault(record.slice, _new_bucket()), record, costs)
        _accumulate(by_model.setdefault(record.model, _new_bucket()), record, costs)
        _accumulate(totals, record, costs)
    grand = totals["cost"]["total"]
    for table in (by_slice, by_model):
        for key in sorted(table):
            bucket = table[key]
            bucket["share"] = round(bucket["cost"]["total"] / grand, 6) if grand else 0.0
            bucket["cache_hit_rate"] = (
                round(bucket["tokens"]["cached"] / bucket["tokens"]["prompt"], 6)
                if bucket["tokens"]["prompt"] else 0.0)
            bucket["reasoning_share_of_output"] = (
                round(bucket["tokens"]["reasoning"] / bucket["tokens"]["output"], 6)
                if bucket["tokens"]["output"] else 0.0)
    totals["cache_hit_rate"] = (
        round(totals["tokens"]["cached"] / totals["tokens"]["prompt"], 6)
        if totals["tokens"]["prompt"] else 0.0)
    totals["reasoning_share_of_output"] = (
        round(totals["tokens"]["reasoning"] / totals["tokens"]["output"], 6)
        if totals["tokens"]["output"] else 0.0)
    return {"schema": SCHEMA, "by_slice": dict(sorted(by_slice.items())),
            "by_model": dict(sorted(by_model.items())), "totals": totals}
