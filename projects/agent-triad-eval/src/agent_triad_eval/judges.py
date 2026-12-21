"""Rule-based judges for the three axes. No LLM, no network: every grade is
a deterministic string/structure check against the fixture expectations.

Faithfulness methodology (arXiv 2410.12222, "On A Scale From 1 to 5"):
each answer claim is graded ``supported`` / ``contradicted`` / ``unsupported``
against the grounding context, then mapped onto a 1-5 scale from the
supported fraction, with a contradiction cap. Documented approximation:
claims are fixture-pre-extracted (a real deployment extracts them with an
LLM); support is token/number containment, not full textual entailment;
a number present in the context but attached to another entity still counts
as supported (the judge's known blind spot, disclosed in the report).
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Optional

from .tasks import AgentResponse, CompletionTask, Criterion, ToolSchema, ToolTask

# --------------------------------------------------------------------------
# Text normalization shared by the faithfulness judge
# --------------------------------------------------------------------------

STOPWORDS = frozenset(
    {
        "the", "a", "an", "and", "or", "of", "to", "in", "for", "on", "is",
        "are", "was", "were", "be", "been", "being", "per", "at", "by",
        "with", "as", "that", "this", "these", "those", "it", "its", "from",
        "up", "down", "than", "then", "only", "just", "also", "very",
        "actually", "simply", "purely", "nearly", "almost", "even",
        "however", "thus", "have", "has", "had", "do", "does", "did",
        "will", "would", "can", "could", "shall", "should", "may", "might",
        "must", "next", "day", "one", "two",
    }
)
NEGATIONS = frozenset(
    {"not", "no", "never", "without", "cant", "dont", "doesnt", "isnt",
     "arent", "wasnt", "werent", "nor"}
)
_NUM_RE = re.compile(r"\d+(?:\.\d+)?%?")
_WORD_RE = re.compile(r"[a-z0-9]+")


def _norm(text: str) -> str:
    """Lowercase, drop apostrophes, de-comma digit groups ("1,240" -> "1240")."""
    t = text.lower().replace("'", "")
    return re.sub(r"(?<=\d),(?=\d)", "", t)


def _tokens(text: str) -> list:
    return _WORD_RE.findall(_norm(text))


def content_tokens(text: str) -> list:
    """Checkable tokens: len > 2, not a stopword/negation, not pure digits."""
    return [
        t for t in _tokens(text)
        if len(t) > 2 and t not in STOPWORDS and t not in NEGATIONS and not t.isdigit()
    ]


def numbers(text: str) -> list:
    return _NUM_RE.findall(_norm(text))


def has_negation(text: str) -> bool:
    return any(t in NEGATIONS for t in _tokens(text))


# --------------------------------------------------------------------------
# Axis 2 judge — claim grading + 1-5 faithfulness scale
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class ClaimGrade:
    claim: str
    grade: str  # "supported" | "contradicted" | "unsupported"


@dataclass(frozen=True)
class FaithfulnessResult:
    score_1_5: int
    grades: tuple
    supported_fraction: float
    hallucination_rate: float


def grade_claim(claim: str, context: str) -> str:
    """Grade one claim against the grounding context.

    Priority: contradicted (number drift or negation flip) > unsupported
    (content token missing) > supported.
    """
    claim_tokens = set(content_tokens(claim))
    ctx_tokens = set(content_tokens(context))
    claim_nums = numbers(claim)
    ctx_nums = set(numbers(context))
    missing = sorted(claim_tokens - ctx_tokens)
    num_missing = [n for n in claim_nums if n not in ctx_nums]
    neg_flip = has_negation(claim) and not has_negation(context)
    if num_missing or neg_flip:
        return "contradicted"
    if missing:
        return "unsupported"
    return "supported"


def faithfulness_score(claims, context: str) -> FaithfulnessResult:
    """Map graded claims onto the 1-5 scale.

    score = 1 + round(4 * supported_fraction); a single contradicted claim
    caps the score at 3 (when >= half the claims are supported) or 2.
    Empty claim list floors at 1 (nothing to stand on).
    """
    grades = tuple(ClaimGrade(c, grade_claim(c, context)) for c in claims)
    n = len(grades)
    if n == 0:
        return FaithfulnessResult(1, (), 0.0, 0.0)
    supported = sum(1 for g in grades if g.grade == "supported")
    contradicted = sum(1 for g in grades if g.grade == "contradicted")
    s = supported / n
    score = 1 + round(4 * s)
    if contradicted:
        score = min(score, 3 if s >= 0.5 else 2)
    return FaithfulnessResult(score, grades, s, (n - supported) / n)


# --------------------------------------------------------------------------
# Axis 1 judge — completion criteria
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class CriterionResult:
    passed: bool
    reason: str


@dataclass(frozen=True)
class CompletionTaskGrade:
    score: float  # passed criteria / total criteria (partial credit)
    complete: bool  # all criteria passed
    criteria: tuple  # CriterionResult, aligned with task.criteria


def _needles(expect: Any) -> list:
    if isinstance(expect, str):
        return [expect]
    return list(expect)


def check_criterion(criterion: Criterion, response: AgentResponse):
    """Evaluate one criterion; returns (passed, reason). Unknown kinds fail closed."""
    kind = criterion.kind
    if kind == "answer_contains":
        low = response.text.lower()
        missing = [n for n in _needles(criterion.expect) if n.lower() not in low]
        if missing:
            return False, "missing: " + ", ".join(missing)
        return True, ""
    if kind == "answer_absent":
        low = response.text.lower()
        present = [n for n in _needles(criterion.expect) if n.lower() in low]
        if present:
            return False, "present: " + ", ".join(present)
        return True, ""
    if kind == "tool_called":
        if any(tc.name == criterion.expect for tc in response.tool_calls):
            return True, ""
        return False, f"tool '{criterion.expect}' not called"
    if kind == "trace_equals":
        actual = [tc.name for tc in response.tool_calls]
        expected = list(criterion.expect)
        if actual == expected:
            return True, ""
        return False, f"trace {actual} != expected {expected}"
    if kind == "payload_field":
        if response.payload is None:
            return False, "no payload emitted"
        bad = [
            k for k, v in criterion.expect.items()
            if k not in response.payload or response.payload[k] != v
        ]
        if bad:
            return False, "mismatched/missing payload fields: " + ", ".join(sorted(bad))
        return True, ""
    return False, f"unknown criterion kind '{kind}'"


def completion_grade(task: CompletionTask, response: AgentResponse) -> CompletionTaskGrade:
    results = tuple(check_criterion(c, response) for c in task.criteria)
    passed = sum(1 for ok, _ in results if ok)
    total = len(results)
    return CompletionTaskGrade(
        score=(passed / total) if total else 0.0,
        complete=total > 0 and passed == total,
        criteria=tuple(CriterionResult(ok, reason) for ok, reason in results),
    )


# --------------------------------------------------------------------------
# Axis 3 judge — MCP-style tool-call reliability
# --------------------------------------------------------------------------

CENSUS_ORDER = ("clean", "arg_drift", "schema_invalid", "wrong_tool", "hallucinated_tool", "no_call")

_TYPE_CHECKS = {
    "str": lambda v: isinstance(v, str),
    "int": lambda v: isinstance(v, int) and not isinstance(v, bool),
    "float": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
    "bool": lambda v: isinstance(v, bool),
    "list": lambda v: isinstance(v, list),
}


@dataclass(frozen=True)
class ToolTaskGrade:
    selection: bool
    known_tool: bool
    schema_errors: tuple
    arg_precision: float
    arg_recall: float
    arg_f1: float
    reliability: float
    break_mode: str


def _norm_scalar(v: Any) -> str:
    """Value normalization for arg matching: 5 and "5" are the same argument."""
    return str(v).strip().lower()


def validate_args(schema: ToolSchema, args: dict) -> list:
    """Schema-validity errors for one call (deterministic order)."""
    errors = []
    for name, spec in schema.params.items():
        if spec.required and name not in args:
            errors.append(f"missing required '{name}'")
    for name, v in args.items():
        if name not in schema.params:
            errors.append(f"unknown parameter '{name}'")
            continue
        spec = schema.params[name]
        check = _TYPE_CHECKS.get(spec.type_name)
        if check is not None and not check(v):
            errors.append(f"'{name}' must be {spec.type_name} (got {type(v).__name__})")
        if spec.enum and v not in spec.enum:
            errors.append(f"'{name}' must be one of {list(spec.enum)} (got {v!r})")
    return errors


def grade_tool_call(task: ToolTask, response: AgentResponse) -> ToolTaskGrade:
    """Grade the FIRST tool call of a response against the expected call.

    reliability = selection * schema_valid * arg_f1 (multiplicative: a
    wrong tool or an invalid schema breaks the task even if args look right
    — "tool calling is where agents break").
    """
    calls = response.tool_calls
    if not calls:
        return ToolTaskGrade(False, False, ("no tool call emitted",), 0.0, 0.0, 0.0, 0.0, "no_call")
    call = calls[0]
    schema = next((s for s in task.schemas if s.name == call.name), None)
    known = schema is not None
    schema_errors = tuple(validate_args(schema, call.args)) if known else (
        f"unknown tool '{call.name}' is not in the offered schemas",
    )
    selection = known and call.name == task.expected_tool

    emitted = {(k, _norm_scalar(v)) for k, v in call.args.items()}
    expected = {(k, _norm_scalar(v)) for k, v in task.expected_args.items()}
    correct = len(emitted & expected)
    if expected and emitted:
        precision = correct / len(emitted)
        recall = correct / len(expected)
    elif not expected and not emitted:
        precision = recall = 1.0
    else:
        precision = recall = 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else (
        1.0 if not expected and not emitted else 0.0
    )

    reliability = (1.0 if selection else 0.0) * (0.0 if schema_errors else 1.0) * f1

    if not known:
        mode = "hallucinated_tool"
    elif not selection:
        mode = "wrong_tool"
    elif schema_errors:
        mode = "schema_invalid"
    elif f1 < 1.0:
        mode = "arg_drift"
    else:
        mode = "clean"
    return ToolTaskGrade(
        selection=selection,
        known_tool=known,
        schema_errors=schema_errors,
        arg_precision=precision,
        arg_recall=recall,
        arg_f1=f1,
        reliability=reliability,
        break_mode=mode,
    )
