"""Deterministic synthetic tool-call corpus + seeded valid-call fuzzer.

The corpus is 45 hand-written cases: 9 per tool (2 valid + 7 drift /
hallucination mutations). Every mutation is labelled with the contract
category it violates so the scorer's verdicts can be hand-anchored in
tests. `build_corpus(seed)` only re-orders the corpus deterministically;
the multiset of cases is seed-invariant.

`random_valid_call` adds the actual fuzz loop: it samples valid optional
parameters from a spec with a seeded RNG, and tests assert the scorer
never fails any of them (valid-by-construction invariant).
"""
from __future__ import annotations

import random

from .tool_specs import TOOLS

DEFAULT_SEED = 279


def _case(tool, case_id, category, args):
    return {"tool": tool, "case_id": case_id, "category": category, "args": args}


# --- valid cases (expected verdict: PASS) -----------------------------
VALID_CASES = (
    _case("search_web", "sw-valid-1", "valid", {"query": "kv cache memory formula"}),
    _case("search_web", "sw-valid-2", "valid",
          {"query": "mcp schema drift", "limit": 25, "recency": "month"}),
    _case("fetch_url", "fu-valid-1", "valid", {"url": "https://example.com/a"}),
    _case("fetch_url", "fu-valid-2", "valid",
          {"url": "https://example.com/b", "max_bytes": 5000, "mode": "markdown"}),
    _case("send_email", "se-valid-1", "valid",
          {"to": "user@example.com", "subject": "Weekly sync", "body": "All green."}),
    _case("send_email", "se-valid-2", "valid",
          {"to": "user@example.com", "subject": "Weekly sync", "body": "All green.",
           "cc": ["ops@example.com"], "priority": "high"}),
    _case("create_event", "ce-valid-1", "valid",
          {"title": "Design review", "date": "2027-01-15"}),
    _case("create_event", "ce-valid-2", "valid",
          {"title": "Design review", "date": "2027-01-15",
           "attendees": ["alice@example.com"], "duration_min": 45}),
    _case("get_weather", "gw-valid-1", "valid", {"city": "Phoenix"}),
    _case("get_weather", "gw-valid-2", "valid",
          {"city": "Phoenix", "units": "c", "days": 3}),
)

# --- mutation cases (expected verdict: FAIL, one per category) --------
MUTATION_CASES = (
    # search_web
    _case("search_web", "sw-hallucinated", "hallucinated_arg",
          {"query": "kv cache sizing", "language": "en"}),
    _case("search_web", "sw-missing", "missing_required", {"limit": 10}),
    _case("search_web", "sw-type", "type_mismatch", {"query": "x", "limit": "twenty"}),
    _case("search_web", "sw-enum", "enum_violation", {"query": "x", "recency": "decade"}),
    _case("search_web", "sw-range", "range_violation", {"query": "x", "limit": 999}),
    _case("search_web", "sw-null", "null_value", {"query": None}),
    _case("search_web", "sw-format", "format_violation", {"query": ""}),
    # fetch_url
    _case("fetch_url", "fu-hallucinated", "hallucinated_arg",
          {"url": "https://example.com/a", "depth": 3}),
    _case("fetch_url", "fu-missing", "missing_required", {"max_bytes": 100}),
    _case("fetch_url", "fu-type", "type_mismatch",
          {"url": "https://example.com/a", "max_bytes": "5kb"}),
    _case("fetch_url", "fu-enum", "enum_violation",
          {"url": "https://example.com/a", "mode": "pdf"}),
    _case("fetch_url", "fu-range", "range_violation",
          {"url": "https://example.com/a", "max_bytes": 10}),
    _case("fetch_url", "fu-null", "null_value", {"url": None}),
    _case("fetch_url", "fu-format", "format_violation", {"url": "example.com/no-scheme"}),
    # send_email
    _case("send_email", "se-hallucinated", "hallucinated_arg",
          {"to": "user@example.com", "subject": "s", "body": "b",
           "reply_to": "ops@example.com"}),
    _case("send_email", "se-missing", "missing_required",
          {"to": "user@example.com", "body": "b"}),
    _case("send_email", "se-type", "type_mismatch",
          {"to": "user@example.com", "subject": "s", "body": 42}),
    _case("send_email", "se-enum", "enum_violation",
          {"to": "user@example.com", "subject": "s", "body": "b", "priority": "urgent"}),
    _case("send_email", "se-nested", "nested_type_mismatch",
          {"to": "user@example.com", "subject": "s", "body": "b", "cc": [42]}),
    _case("send_email", "se-null", "null_value",
          {"to": "user@example.com", "subject": None, "body": "b"}),
    _case("send_email", "se-format", "format_violation",
          {"to": "not-an-email", "subject": "s", "body": "b"}),
    # create_event
    _case("create_event", "ce-hallucinated", "hallucinated_arg",
          {"title": "Design review", "date": "2027-01-15", "reminder": "15m"}),
    _case("create_event", "ce-missing", "missing_required", {"date": "2027-01-15"}),
    _case("create_event", "ce-type", "type_mismatch",
          {"title": "Design review", "date": "2027-01-15", "duration_min": "30"}),
    _case("create_event", "ce-nested", "nested_type_mismatch",
          {"title": "Design review", "date": "2027-01-15",
           "attendees": ["alice@example.com", True]}),
    _case("create_event", "ce-range", "range_violation",
          {"title": "Design review", "date": "2027-01-15", "duration_min": 600}),
    _case("create_event", "ce-null", "null_value",
          {"title": "Design review", "date": None}),
    _case("create_event", "ce-format", "format_violation",
          {"title": "Design review", "date": "01/15/2027"}),
    # get_weather
    _case("get_weather", "gw-hallucinated", "hallucinated_arg",
          {"city": "Phoenix", "country": "US"}),
    _case("get_weather", "gw-missing", "missing_required", {"units": "c"}),
    _case("get_weather", "gw-type", "type_mismatch", {"city": "Phoenix", "days": "3"}),
    _case("get_weather", "gw-enum", "enum_violation",
          {"city": "Phoenix", "units": "kelvin"}),
    _case("get_weather", "gw-range", "range_violation",
          {"city": "Phoenix", "days": 99}),
    _case("get_weather", "gw-null", "null_value", {"city": None}),
    _case("get_weather", "gw-format", "format_violation", {"city": ""}),
)

CASES = VALID_CASES + MUTATION_CASES  # 10 + 35 = 45


def build_corpus(seed: int = DEFAULT_SEED):
    """Return the 45-case corpus in a deterministic seeded order."""
    corpus = list(CASES)
    random.Random(seed).shuffle(corpus)
    return corpus


def random_valid_call(spec, rng: random.Random) -> dict:
    """Sample a contract-VALID argument dict for `spec`.

    Every required param is present; each optional param is present with
    probability 0.4 and drawn from the spec's declared valid values
    (enum members, `samples`, numeric min/max, string array items).
    """
    args = {}
    for p in spec.params:
        if not p.required and rng.random() >= 0.4:
            continue
        if p.enum:
            args[p.name] = rng.choice(p.enum)
        elif p.type == "string":
            if not p.samples:
                raise AssertionError(f"no samples for {spec.name}.{p.name}")
            args[p.name] = rng.choice(p.samples)
        elif p.type == "integer":
            lo = int(p.minimum) if p.minimum is not None else 1
            hi = int(p.maximum) if p.maximum is not None else 100
            args[p.name] = rng.randint(lo, hi)
        elif p.type == "array":
            args[p.name] = [f"user{i}@example.com" for i in range(rng.randint(1, 3))]
        else:
            raise AssertionError(f"unhandled type {p.type}")
    return args
