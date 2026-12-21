"""Benchmark-level tests: ceilings, discrimination, determinism, subsets."""
import json

import pytest

from agent_triad_eval import AXES
from agent_triad_eval.benchmark import run_suite
from agent_triad_eval.scoring import grade_band
from agent_triad_eval.tasks import COMPLETION_TASKS, FAITHFULITY_CASES, TOOL_TASKS


# --------------------------------------------------------------------------
# Fixture invariants
# --------------------------------------------------------------------------


def test_fixtures_have_six_unique_tasks_per_axis():
    for fixtures in (COMPLETION_TASKS, FAITHFULITY_CASES, TOOL_TASKS):
        assert len(fixtures) == 6
        ids = [t.task_id for t in fixtures]
        assert len(set(ids)) == len(ids)


# --------------------------------------------------------------------------
# Grade bands
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "score,band",
    [
        (1.0, "ceiling"),
        (0.95, "ceiling"),
        (0.9499, "strong"),
        (0.80, "strong"),
        (0.7999, "developing"),
        (0.60, "developing"),
        (0.5999, "weak"),
        (0.40, "weak"),
        (0.3999, "breaking"),
        (0.0, "breaking"),
    ],
)
def test_grade_band_boundaries(score, band):
    assert grade_band(score) == band


# --------------------------------------------------------------------------
# Oracle ceiling
# --------------------------------------------------------------------------


def test_oracle_ceiling_all_axes():
    res = run_suite("oracle")
    assert [a["axis"] for a in res["axes"]] == list(AXES)
    for axis in res["axes"]:
        assert axis["score"] == 1.0, axis["axis"]
        assert axis["grade_band"] == "ceiling"
        assert axis["task_count"] == 6
    assert res["composite"] == 1.0
    assert res["composite_band"] == "ceiling"


def test_oracle_tool_census_all_clean():
    res = run_suite("oracle", ["tool_reliability"])
    census = res["axes"][0]["census"]
    assert census["clean"] == 6
    assert sum(census.values()) == 6


# --------------------------------------------------------------------------
# Baseline discrimination (values hand-derived from the fixtures)
# --------------------------------------------------------------------------


def test_baseline_completion_partial_credit():
    res = run_suite("baseline", ["completion"])
    axis = res["axes"][0]
    # support-triage 2/4, invoice-lookup 1/3, log-triage 2/3,
    # calendar-conflict 1/3, changelog-draft 2/4, access-request 1/3
    assert axis["score"] == pytest.approx(4 / 9, abs=1e-9)
    assert axis["grade_band"] == "weak"
    per_task = {t["task_id"]: t["score"] for t in axis["tasks"]}
    assert per_task["support-triage"] == pytest.approx(0.5)
    assert per_task["log-triage"] == pytest.approx(2 / 3, abs=1e-9)


def test_baseline_faithfulness_half_scale():
    res = run_suite("baseline", ["faithfulness"])
    axis = res["axes"][0]
    # per-case scores 2,2,3,2,3,3 -> mean 2.5 -> 0.5 on the 0..1 axis
    assert axis["grade_band"] == "weak"  # 0.5 is in [0.40, 0.60)
    assert [t["score_1_5"] for t in axis["tasks"]] == [2, 2, 3, 2, 3, 3]
    census = axis["census"]
    assert census["supported"] + census["unsupported"] + census["contradicted"] == 24
    assert census["supported"] == 9  # 9/24 supported -> hallucination rate 0.625


def test_baseline_tool_census_breakage_modes():
    res = run_suite("baseline", ["tool_reliability"])
    axis = res["axes"][0]
    assert axis["score"] == pytest.approx(1 / 9, abs=1e-9)  # only email-digest scores 2/3
    census = axis["census"]
    assert census["schema_invalid"] == 3  # search-kb, weather-query, sql-count
    assert census["wrong_tool"] == 1  # file-ticket
    assert census["hallucinated_tool"] == 1  # list-files
    assert census["arg_drift"] == 1  # email-digest
    assert census["clean"] == 0 and census["no_call"] == 0
    assert sum(census.values()) == 6


def test_baseline_composite_and_discrimination():
    base = run_suite("baseline")
    oracle = run_suite("oracle")
    assert base["composite"] == pytest.approx(19 / 54, abs=1e-9)
    assert base["composite_band"] == "breaking"
    for b, o in zip(base["axes"], oracle["axes"]):
        assert b["score"] < o["score"]


# --------------------------------------------------------------------------
# Determinism + JSON-native contract
# --------------------------------------------------------------------------


def _walk_json_native(v):
    if isinstance(v, dict):
        return all(isinstance(k, str) and _walk_json_native(x) for k, x in v.items())
    if isinstance(v, list):
        return all(_walk_json_native(x) for x in v)
    return v is None or isinstance(v, (str, int, float, bool))


def test_results_are_json_native_and_roundtrip():
    res = run_suite("baseline")
    assert _walk_json_native(res)
    assert json.loads(json.dumps(res)) == res


def test_run_is_deterministic():
    a = run_suite("baseline")
    b = run_suite("baseline")
    assert json.dumps(a, indent=2) == json.dumps(b, indent=2)


# --------------------------------------------------------------------------
# Axis subset handling
# --------------------------------------------------------------------------


def test_axis_subset_canonical_order_and_dedupe():
    res = run_suite("oracle", ["tool_reliability", "completion", "tool_reliability"])
    assert res["axes_requested"] == ["completion", "tool_reliability"]
    assert [a["axis"] for a in res["axes"]] == ["completion", "tool_reliability"]
    # composite averages only the axes actually run
    assert res["composite"] == pytest.approx(1.0)


def test_unknown_axis_raises_value_error():
    with pytest.raises(ValueError, match="unknown axis"):
        run_suite("oracle", ["bogus"])


def test_empty_axis_list_raises_value_error():
    with pytest.raises(ValueError, match="at least one axis"):
        run_suite("oracle", [])


def test_unknown_agent_raises_value_error():
    with pytest.raises(ValueError, match="unknown agent"):
        run_suite("nope")
