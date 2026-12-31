"""Benchmark runner: fixtures -> agent -> judges -> JSON-native results dict.

Contract:
- ``run_suite(agent_name, axes=None)`` returns a plain dict of JSON-native
  types ONLY (lists/dicts/str/int/float/bool/None — never tuples or
  dataclasses), so ``json.dumps`` -> ``json.loads`` round-trips equal and
  results diff cleanly between runs.
- Axis entries are always emitted in the canonical ``AXES`` order, even when
  the caller passes a subset (or a duplicated/unordered subset).
- No timestamps anywhere: two runs of the same agent are byte-identical.
"""
from __future__ import annotations

from . import AXES, AXIS_DESCRIPTIONS, SUITE_NAME, SUITE_VERSION
from .agents import get_agent
from .judges import CENSUS_ORDER, completion_grade, faithfulness_score, grade_tool_call
from .scoring import composite_score, grade_band, mean
from .tasks import COMPLETION_TASKS, FAITHFULITY_CASES, TOOL_TASKS


def _select_axes(axes) -> list:
    """Validate + canonicalise an axis subset (order, dedupe, membership)."""
    if axes is None:
        return list(AXES)
    requested = list(axes)
    if not requested:
        raise ValueError("at least one axis is required")
    unknown = [a for a in requested if a not in AXES]
    if unknown:
        raise ValueError(
            f"unknown axis/axes {unknown}; valid: {', '.join(AXES)}"
        )
    seen = set()
    ordered = []
    for a in AXES:  # canonical order, deduplicated
        if a in requested and a not in seen:
            seen.add(a)
            ordered.append(a)
    return ordered


def _grade_completion(agent, task) -> dict:
    g = completion_grade(task, agent.respond("completion", task))
    return {
        "task_id": task.task_id,
        "intent": task.intent,
        "score": g.score,
        "complete": g.complete,
        "criteria": [
            {"key": c.key, "description": c.description, "passed": cr.passed, "reason": cr.reason}
            for c, cr in zip(task.criteria, g.criteria)
        ],
    }


def _grade_faithfulness(agent, case) -> dict:
    resp = agent.respond("faithfulness", case)
    fr = faithfulness_score(resp.claims, case.context)
    return {
        "task_id": case.task_id,
        "question": case.question,
        "score_1_5": fr.score_1_5,
        "supported_fraction": fr.supported_fraction,
        "hallucination_rate": fr.hallucination_rate,
        "claims": [{"claim": g.claim, "grade": g.grade} for g in fr.grades],
    }


def _grade_tool(agent, task) -> dict:
    resp = agent.respond("tool_reliability", task)
    g = grade_tool_call(task, resp)
    called = resp.tool_calls[0].name if resp.tool_calls else None
    return {
        "task_id": task.task_id,
        "intent": task.intent,
        "expected_tool": task.expected_tool,
        "called_tool": called,
        "selection": g.selection,
        "known_tool": g.known_tool,
        "schema_errors": list(g.schema_errors),
        "arg_precision": g.arg_precision,
        "arg_recall": g.arg_recall,
        "arg_f1": g.arg_f1,
        "reliability": g.reliability,
        "break_mode": g.break_mode,
    }


def run_suite(agent_name: str, axes=None) -> dict:
    """Run the full suite (or an axis subset) for one registered agent."""
    agent = get_agent(agent_name)
    selected = _select_axes(axes)

    axis_results = []
    scores: dict = {}
    for axis in selected:
        if axis == "completion":
            tasks = [_grade_completion(agent, t) for t in COMPLETION_TASKS]
            score = mean(t["score"] for t in tasks)
            census: dict = {}
        elif axis == "faithfulness":
            tasks = [_grade_faithfulness(agent, c) for c in FAITHFULITY_CASES]
            score = mean(t["score_1_5"] for t in tasks) / 5.0
            claim_grades = [g for t in tasks for g in t["claims"]]
            census = {
                "supported": sum(1 for g in claim_grades if g["grade"] == "supported"),
                "unsupported": sum(1 for g in claim_grades if g["grade"] == "unsupported"),
                "contradicted": sum(1 for g in claim_grades if g["grade"] == "contradicted"),
            }
        else:  # tool_reliability
            tasks = [_grade_tool(agent, t) for t in TOOL_TASKS]
            score = mean(t["reliability"] for t in tasks)
            census = {m: sum(1 for t in tasks if t["break_mode"] == m) for m in CENSUS_ORDER}
        scores[axis] = score
        axis_results.append(
            {
                "axis": axis,
                "description": AXIS_DESCRIPTIONS[axis],
                "score": score,
                "grade_band": grade_band(score),
                "task_count": len(tasks),
                "census": census,
                "tasks": tasks,
            }
        )

    composite = composite_score(scores)
    return {
        "suite": SUITE_NAME,
        "version": SUITE_VERSION,
        "agent": agent_name,
        "axes_requested": list(selected),
        "axes": axis_results,
        "composite": composite,
        "composite_band": grade_band(composite),
    }
