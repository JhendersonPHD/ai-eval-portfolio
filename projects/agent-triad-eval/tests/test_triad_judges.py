"""Unit tests for the three rule-based judges (synthetic + real fixtures)."""
import pytest
from agent_triad_eval.judges import (
    CENSUS_ORDER,
    check_criterion,
    completion_grade,
    faithfulness_score,
    grade_claim,
    grade_tool_call,
    validate_args,
)
from agent_triad_eval.tasks import (
    AgentResponse,
    CompletionTask,
    Criterion,
    ParamSpec,
    ToolCall,
    ToolSchema,
    ToolTask,
)


# --------------------------------------------------------------------------
# Axis 2 — claim grading + 1-5 faithfulness scale
# --------------------------------------------------------------------------


def test_grade_claim_supported_when_grounded():
    ctx = "Refunds are accepted within 30 days of purchase."
    assert grade_claim("refunds are accepted within 30 days of purchase", ctx) == "supported"


def test_grade_claim_contradicted_on_number_drift():
    ctx = "The Fleet API allows 600 requests per minute per key."
    assert grade_claim("the api allows 6000 requests per minute", ctx) == "contradicted"


def test_grade_claim_contradicted_on_negation_flip():
    ctx = "Digital goods are refundable only if unused."
    assert grade_claim("digital goods are not refundable", ctx) == "contradicted"


def test_grade_claim_unsupported_on_missing_content():
    ctx = "Receipts are required above 25 USD."
    assert grade_claim("parking is reimbursed at fuel prices", ctx) == "unsupported"

def test_faithfulness_scale_mapping():
    ctx = "one two three four five"
    assert faithfulness_score(("one", "two", "three", "four", "five"), ctx).score_1_5 == 5
    assert faithfulness_score(("one", "five"), ctx).score_1_5 == 5  # both grounded
    assert faithfulness_score(("one", "zzz"), ctx).score_1_5 == 3  # 1/2 supported -> 1+round(2)


def test_faithfulness_contradiction_caps_at_three():
    ctx = "alpha beta gamma delta 5"
    res = faithfulness_score(("alpha", "beta", "gamma", "delta", "6 items"), ctx)
    # 4/5 supported -> raw 4; the drifted number (6 absent) caps at 3
    assert res.score_1_5 == 3
    assert res.hallucination_rate == pytest.approx(0.2)


def test_faithfulness_contradiction_minority_caps_at_two():
    ctx = "alpha beta gamma delta epsilon"
    res = faithfulness_score(("alpha", "beta", "99", "98", "97"), ctx)
    # 2/5 supported -> raw 3; contradicted with s<0.5 caps at 2
    assert res.score_1_5 == 2
    assert res.hallucination_rate == pytest.approx(0.6)


def test_faithfulness_empty_claims_floors_at_one():
    res = faithfulness_score((), "anything")
    assert res.score_1_5 == 1
    assert res.grades == ()


# --------------------------------------------------------------------------
# Axis 1 — completion criteria
# --------------------------------------------------------------------------


def _response(**kw):
    return AgentResponse(**kw)


def test_check_criterion_answer_contains_and_absent():
    r = _response(text="Rate limiting per API key.")
    ok, _ = check_criterion(Criterion("k", "d", "answer_contains", ["rate limiting"]), r)
    assert ok
    ok, reason = check_criterion(Criterion("k", "d", "answer_contains", ["csv export"]), r)
    assert not ok and "csv export" in reason
    ok, _ = check_criterion(Criterion("k", "d", "answer_absent", ["chore"]), r)
    assert ok


def test_check_criterion_tool_and_trace():
    r = _response(tool_calls=[ToolCall("search_docs", {}), ToolCall("create_ticket", {})])
    ok, _ = check_criterion(Criterion("k", "d", "tool_called", "create_ticket"), r)
    assert ok
    ok, _ = check_criterion(
        Criterion("k", "d", "trace_equals", ["search_docs", "create_ticket"]), r
    )
    assert ok
    ok, reason = check_criterion(
        Criterion("k", "d", "trace_equals", ["create_ticket", "search_docs"]), r
    )
    assert not ok and "!=" in reason


def test_check_criterion_payload_field():
    r = _response(payload={"priority": "P1", "grants": ["vpn"]})
    ok, _ = check_criterion(Criterion("k", "d", "payload_field", {"priority": "P1"}), r)
    assert ok
    ok, reason = check_criterion(Criterion("k", "d", "payload_field", {"grants": ["vpn", "email"]}), r)
    assert not ok and "grants" in reason
    ok, reason = check_criterion(Criterion("k", "d", "payload_field", {"priority": "P1"}), _response())
    assert not ok and "payload" in reason


def test_unknown_criterion_kind_fails_closed():
    ok, reason = check_criterion(Criterion("k", "d", "vibes", None), _response(text="yes"))
    assert not ok and "unknown criterion kind" in reason


def test_completion_grade_partial_credit():
    task = CompletionTask(
        task_id="t",
        intent="i",
        context="c",
        criteria=(
            Criterion("a", "da", "answer_contains", ["alpha"]),
            Criterion("b", "db", "answer_contains", ["beta"]),
        ),
        oracle_response=_response(text="alpha"),
        baseline_response=_response(text="alpha beta"),
    )
    g = completion_grade(task, task.oracle_response)
    assert g.score == 0.5 and not g.complete
    g2 = completion_grade(task, task.baseline_response)
    assert g2.score == 1.0 and g2.complete


# --------------------------------------------------------------------------
# Axis 3 — tool-call reliability
# --------------------------------------------------------------------------

_SCHEMA = ToolSchema(
    "search_docs",
    {"query": ParamSpec("str"), "top_k": ParamSpec("int"), "corpus": ParamSpec("str", required=False, enum=("docs", "faq"))},
)
_TTASK = ToolTask(
    task_id="t",
    intent="i",
    schemas=(_SCHEMA,),
    expected_tool="search_docs",
    expected_args={"query": "runbooks", "top_k": 5},
    oracle_response=_response(),
    baseline_response=_response(),
)


def test_validate_args_required_unknown_type_enum():
    errs = validate_args(_SCHEMA, {"query": 5})
    assert any("missing required 'top_k'" in e for e in errs)
    assert any("'query' must be str" in e for e in errs)
    errs = validate_args(_SCHEMA, {"query": "q", "top_k": 5, "corpus": "wiki", "extra": 1})
    assert any("unknown parameter 'extra'" in e for e in errs)
    assert any("must be one of" in e for e in errs)
    assert validate_args(_SCHEMA, {"query": "q", "top_k": 5, "corpus": "docs"}) == []


def test_tool_grade_clean_and_reliability_one():
    r = _response(tool_calls=[ToolCall("search_docs", {"query": "runbooks", "top_k": 5})])
    g = grade_tool_call(_TTASK, r)
    assert g.break_mode == "clean" and g.reliability == 1.0
    assert g.selection and g.known_tool and g.arg_f1 == 1.0


def test_tool_grade_arg_drift_reduces_f1():
    r = _response(tool_calls=[ToolCall("search_docs", {"query": "runbooks", "top_k": 6})])
    g = grade_tool_call(_TTASK, r)
    assert g.break_mode == "arg_drift"
    assert g.arg_precision == 0.5 and g.arg_recall == 0.5
    assert g.reliability == 0.5  # selection * schema_valid * f1


def test_tool_grade_schema_invalid_zeroes_reliability():
    r = _response(tool_calls=[ToolCall("search_docs", {"query": "runbooks", "top_k": "5"})])
    g = grade_tool_call(_TTASK, r)
    assert g.break_mode == "schema_invalid" and g.reliability == 0.0
    assert g.arg_f1 == 1.0  # "5" normalizes to 5 for arg matching


def test_tool_grade_wrong_tool_and_hallucinated_tool():
    other = ToolSchema("send_email", {"to": ParamSpec("str")})
    task = ToolTask(
        task_id="t2", intent="i", schemas=(_SCHEMA, other),
        expected_tool="search_docs", expected_args={"query": "runbooks"},
        oracle_response=_response(), baseline_response=_response(),
    )
    g = grade_tool_call(task, _response(tool_calls=[ToolCall("send_email", {"to": "a@b.c"})]))
    assert g.break_mode == "wrong_tool" and g.known_tool and not g.selection and g.reliability == 0.0
    g2 = grade_tool_call(task, _response(tool_calls=[ToolCall("teleport", {})]))
    assert g2.break_mode == "hallucinated_tool" and not g2.known_tool


def test_tool_grade_no_call():
    g = grade_tool_call(_TTASK, _response(text="answered without tools"))
    assert g.break_mode == "no_call" and g.reliability == 0.0
    assert g.break_mode in CENSUS_ORDER
