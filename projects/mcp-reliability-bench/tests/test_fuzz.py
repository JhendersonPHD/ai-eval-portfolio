"""Fuzzer invariants: determinism + valid-by-construction sampling."""
import random
from collections import Counter

from mcp_reliability_bench.fuzz import (CASES, DEFAULT_SEED, MUTATION_CASES,
                                        VALID_CASES, build_corpus,
                                        random_valid_call)
from mcp_reliability_bench.scorer import PASS, score_case
from mcp_reliability_bench.tool_specs import TOOLS


def test_corpus_shape():
    assert len(CASES) == 45
    assert len(VALID_CASES) == 10
    assert len(MUTATION_CASES) == 35
    ids = [c["case_id"] for c in CASES]
    assert len(set(ids)) == 45  # unique case ids


def test_corpus_is_seed_deterministic():
    a = build_corpus(DEFAULT_SEED)
    b = build_corpus(DEFAULT_SEED)
    assert [c["case_id"] for c in a] == [c["case_id"] for c in b]
    # multiset is seed-invariant; only order moves
    assert Counter(c["case_id"] for c in a) == Counter(c["case_id"] for c in CASES)


def test_different_seed_different_order_same_multiset():
    a = build_corpus(279)
    b = build_corpus(999)
    assert [c["case_id"] for c in a] != [c["case_id"] for c in b]
    assert Counter(c["case_id"] for c in a) == Counter(c["case_id"] for c in b)


def test_random_valid_calls_always_score_pass():
    for seed in (1, 2, 3):
        rng = random.Random(seed)
        for spec in TOOLS:
            for _ in range(100):
                args = random_valid_call(spec, rng)
                r = score_case({"tool": spec.name, "case_id": "fuzz",
                                "category": "valid", "args": args})
                assert r.verdict == PASS, (seed, spec.name, args, r.message)


def test_random_valid_calls_always_include_required_params():
    rng = random.Random(7)
    for spec in TOOLS:
        for _ in range(50):
            args = random_valid_call(spec, rng)
            for p in spec.params:
                if p.required:
                    assert p.name in args, (spec.name, args)
