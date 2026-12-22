"""Hand-anchored contract-scorer anchors.

Every mutation case in fuzz.MUTATION_CASES carries a category label
written by hand; these tests assert the scorer's first-failure category
matches that label, that valid cases pass, and that check precedence
(hallucinated > missing > per-param scan; null > type; container >
nested > enum > range > format) is exactly as documented.
"""
from mcp_reliability_bench.fuzz import MUTATION_CASES, VALID_CASES
from mcp_reliability_bench.scorer import PASS, FAIL, score_case, score_corpus


def test_every_mutation_case_fails_in_its_labelled_category():
    for case in MUTATION_CASES:
        r = score_case(case)
        assert r.verdict == FAIL, case
        assert r.category == case["category"], (
            f"{case['case_id']}: scorer said {r.category}, label says "
            f"{case['category']} — {r.message}")


def test_every_valid_case_passes():
    for case in VALID_CASES:
        r = score_case(case)
        assert r.verdict == PASS, (case, r.message)
        assert r.message == "contract satisfied"


def test_unknown_tool():
    r = score_case({"tool": "nope", "case_id": "x", "category": "unknown_tool",
                    "args": {"q": "1"}})
    assert r.verdict == FAIL and r.category == "unknown_tool"
    assert "unknown tool" in r.message


def test_null_beats_type_mismatch():
    r = score_case({"tool": "search_web", "case_id": "n", "category": "x",
                    "args": {"query": None}})
    assert r.category == "null_value"


def test_hallucinated_beats_missing_required():
    r = score_case({"tool": "create_event", "case_id": "n", "category": "x",
                    "args": {"date": "2027-01-15", "reminder": "15m"}})
    assert r.category == "hallucinated_arg"
    assert "reminder" in r.message


def test_missing_required_beats_param_type_check():
    # title missing AND duration_min wrongly typed: missing wins (check order)
    r = score_case({"tool": "create_event", "case_id": "n", "category": "x",
                    "args": {"date": "2027-01-15", "duration_min": "30"}})
    assert r.category == "missing_required"
    assert "title" in r.message


def test_bool_is_not_an_integer():
    r = score_case({"tool": "create_event", "case_id": "n", "category": "x",
                    "args": {"title": "t", "date": "2027-01-15",
                             "duration_min": True}})
    assert r.category == "type_mismatch"


def test_container_type_beats_nested_element_check():
    # cc given as a bare string (container mismatch) not a nested error
    r = score_case({"tool": "send_email", "case_id": "n", "category": "x",
                    "args": {"to": "user@example.com", "subject": "s",
                             "body": "b", "cc": "ops@example.com"}})
    assert r.category == "type_mismatch"


def test_range_bounds_are_inclusive():
    ok = {"tool": "search_web", "case_id": "n", "category": "x"}
    assert score_case({**ok, "args": {"query": "q", "limit": 1}}).verdict == PASS
    assert score_case({**ok, "args": {"query": "q", "limit": 50}}).verdict == PASS
    assert score_case({**ok, "args": {"query": "q", "limit": 51}}).category == "range_violation"
    ev = {"tool": "create_event", "case_id": "n", "category": "x"}
    base = {"title": "t", "date": "2027-01-15"}
    assert score_case({**ev, "args": {**base, "duration_min": 5}}).verdict == PASS
    assert score_case({**ev, "args": {**base, "duration_min": 480}}).verdict == PASS
    assert score_case({**ev, "args": {**base, "duration_min": 4}}).category == "range_violation"


def test_corpus_totals_hand_computed():
    from mcp_reliability_bench.fuzz import build_corpus
    res = score_corpus(build_corpus(279), seed=279)
    assert (res.n_cases, res.n_pass, res.n_fail) == (45, 10, 35)
    assert res.pass_rate == 0.2222  # round(10/45, 4)
    for tool, c in res.by_tool.items():
        assert c == {"n": 9, "pass": 2, "fail": 7}, (tool, c)
    assert res.by_category == {
        "format_violation": {"n": 5, "pass": 0, "fail": 5},
        "hallucinated_arg": {"n": 5, "pass": 0, "fail": 5},
        "missing_required": {"n": 5, "pass": 0, "fail": 5},
        "type_mismatch": {"n": 5, "pass": 0, "fail": 5},
        "ok": {"n": 10, "pass": 10, "fail": 0},
        "null_value": {"n": 5, "pass": 0, "fail": 5},
        "enum_violation": {"n": 4, "pass": 0, "fail": 4},
        "range_violation": {"n": 4, "pass": 0, "fail": 4},
        "nested_type_mismatch": {"n": 2, "pass": 0, "fail": 2},
    }
