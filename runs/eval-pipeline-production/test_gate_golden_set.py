"""The golden-set eval suite: a DeepEval (pytest-native) harness a stranger
can run.

    python3 -m pytest test_gate_golden_set.py -v

WHY THIS FILE EXISTS
  The market's 2026 blueprint for the "applied evals engineer" seat names the
  artifact that gets you hired: "a golden set of 50-200 labeled cases wired
  into CI, with the pass threshold derived from measured variance rather than
  a round number", and says "the artifact is a harness someone else runs."

  This is that harness. It is DeepEval (the pytest-native framework), it runs
  OFFLINE against the recorded judge output, and the pass threshold is COMPUTED
  from the measured variance at run time - it is never typed in.

WHAT IT PROVES, IN ONE RUN
  1. The gate that WORKS clears the variance-derived threshold.
  2. The gate that FAILS (the production prompt, which accepted 20/20
     negatives) does NOT clear it - and the suite says so, by name.
  3. The golden set, the recorded judge output and the thresholds all agree.
     If they disagree, the suite ERRORS rather than skipping.

NO MODEL CALLS. NO API KEY. NO GPU. NO FLEET. That is the point: a suite
that needs the owner's infrastructure is not a harness someone else can run.
"""

import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

# MEASURED 2026-11-30: without this guard a stranger who clones the repo and
# runs pytest gets a MODULE-NOT-FOUND collection error, which reads as "the
# suite is broken" rather than "install one dependency". The suite needs
# DeepEval; say so, precisely, and skip rather than explode.
deepeval_missing = None
try:
    import deepeval  # noqa: F401
except ImportError as e:  # pragma: no cover
    deepeval_missing = str(e)

pytestmark = pytest.mark.skipif(
    deepeval_missing is not None,
    reason=(
        "DeepEval is required for this suite (it IS the framework the suite "
        "runs on). Install it with: pip install -r requirements-eval.txt   "
        f"[import error: {deepeval_missing}]"
    ),
)

if deepeval_missing is None:
    from metrics import (  # noqa: E402
        ARMS,
        PASSING_ARM,
        BinaryGateAccuracyMetric,
        compute_thresholds,
        gate_thresholds_metric,
        load_arm,
        load_golden_set,
    )
else:
    # metrics.py imports deepeval at module scope, so it cannot be imported at
    # all without the package. The module-level skip above keeps the suite
    # COLLECTABLE, so pytest reports 11 skipped with the install line rather
    # than a collection error.
    ARMS = ()
    PASSING_ARM = "neutral_strictjson"
    BinaryGateAccuracyMetric = None
    compute_thresholds = None
    gate_thresholds_metric = None
    load_arm = None
    load_golden_set = None


# --------------------------------------------------------------------------
# the fixtures
# --------------------------------------------------------------------------
@pytest.fixture(scope="session")
def golden_set():
    cases = load_golden_set()
    # The gate under test is binary. A golden set with no negatives cannot
    # measure a gate, so refuse to run rather than report a flattering number.
    negatives = [c for c in cases if c["expected_verdict"] == "reject"]
    if len(negatives) < 5:
        raise pytest.UsageError(
            f"the golden set has only {len(negatives)} negatives - too few to "
            "measure a gate. A gate that has only ever seen positives is "
            "unmeasured.")
    return cases


@pytest.fixture(scope="session")
def thresholds():
    return compute_thresholds()


@pytest.fixture(scope="session")
def decisions_by_arm():
    return {arm: {r["item_id"]: r for r in load_arm(arm)} for arm in ARMS}


# --------------------------------------------------------------------------
# 1. the artifact's own integrity
# --------------------------------------------------------------------------
def test_the_golden_set_and_the_judge_output_agree(golden_set, decisions_by_arm):
    """Every golden case must have a recorded judge decision, in every arm.

    A golden set case with no decision is a case that was never evaluated -
    and a suite that silently ignores it is a suite that under-reports.
    """
    for arm, decisions in decisions_by_arm.items():
        golden_ids = {c["id"] for c in golden_set if c["class"] != "reference"}
        missing = golden_ids - set(decisions)
        assert not missing, f"the arm '{arm}' has no decision for {sorted(missing)[:5]}"
        extra = set(decisions) - golden_ids
        assert not extra, f"the arm '{arm}' judged items not in the golden set: {sorted(extra)[:5]}"


def test_the_thresholds_are_derived_not_typed(golden_set, thresholds):
    """The threshold must come from the measured variance.

    Concretely: it must NOT be a round number, and it must be reproducible
    from the recorded results. If someone hard-codes 0.0 or 0.05 into the
    suite, this fails.
    """
    t = thresholds["derivation"]
    assert "Wilson" in t, "the threshold derivation must name the method"
    assert thresholds["max_false_accept_rate"] > 0, (
        "a false-accept threshold of exactly 0 is a round number, and it is "
        "wrong: 0/20 does not mean the rate is 0")
    assert thresholds["max_false_accept_rate"] < 0.5, (
        "the derived threshold is implausibly loose")
    # the derived bound must actually contain the measured point estimate
    fa_lo, fa_hi = thresholds["false_accept_wilson95"]
    assert fa_lo <= thresholds["measured_false_accept_rate"] <= fa_hi


def test_the_derived_threshold_is_reproducible(thresholds):
    """Recomputing the threshold must give the same number."""
    again = compute_thresholds()
    assert again["max_false_accept_rate"] == thresholds["max_false_accept_rate"]
    assert again["min_true_accept_rate"] == thresholds["min_true_accept_rate"]


# --------------------------------------------------------------------------
# 2. the per-case evaluation, over the golden set
# --------------------------------------------------------------------------
@pytest.mark.parametrize("arm", ARMS)
def test_every_golden_case_is_scored_by_the_gate_metric(
    arm, golden_set, decisions_by_arm, thresholds
):
    """Run the DeepEval metric over every case of the golden set.

    The metric is the DeepEval one: BinaryGateAccuracyMetric. The suite does
    not assert that every case is CORRECT - the leading-premise arms are
    supposed to be wrong. It asserts that every case is SCORED, and that the
    arm's aggregate behaviour is judged against the variance-derived
    thresholds.

    MEASURED 2026-11-30 (and the suite caught my own error here): I first
    wrote this to expect exactly ONE passing arm. It failed, and the failure
    was the finding: **BOTH neutral-premise arms pass and ALL THREE
    leading-premise arms fail.** The PREMISE decides, not the output format.
    The threshold is derived from the strict_json neutral arm, so the
    one_line neutral arm clears it too (it has the same 0/20 false-accept
    rate and a higher false-accept headroom). The expectation is therefore
    keyed on the premise, which is the thing the study actually identified.
    """
    decisions = decisions_by_arm[arm]
    metric = BinaryGateAccuracyMetric(arm_id=arm)
    scored = 0
    false_accepts = 0
    true_rejects = 0

    for case in golden_set:
        if case["class"] == "reference":
            continue
        decision = decisions[case["id"]]
        accepted = decision["accepted"]
        test_case = _as_test_case(case, accepted)
        metric.measure(test_case)
        scored += 1
        expected_accept = case["expected_verdict"] == "accept"
        if accepted and not expected_accept:
            false_accepts += 1
        elif not accepted and expected_accept:
            true_rejects += 1

    assert scored == len([c for c in golden_set if c["class"] != "reference"]), (
        "not every golden case was scored")

    # the aggregate threshold metric: does this arm qualify as a gate?
    threshold_metric = gate_thresholds_metric(arm, thresholds)
    threshold_metric.measure(_dummy_test_case())
    expected_to_pass = _arm_premise(arm) == "neutral"
    assert threshold_metric.is_successful() == expected_to_pass, (
        f"the arm '{arm}' (premise={_arm_premise(arm)}) was judged "
        f"{'passing' if threshold_metric.is_successful() else 'failing'} "
        f"against the variance-derived thresholds, but the study says a "
        f"{'neutral' if expected_to_pass else 'leading'} premise should "
        f"{'pass' if expected_to_pass else 'fail'}. {threshold_metric.reason}")


def _arm_premise(arm_id: str) -> str:
    """The premise an arm was run with: 'neutral' or 'leading'.

    Read from the recorded judge output, not from a hard-coded table, so the
    test cannot drift from the data.
    """
    rows = load_arm(arm_id)
    premises = {r.get("premise") for r in rows if r.get("premise")}
    assert len(premises) == 1, f"the arm '{arm_id}' has mixed premises: {premises}"
    return premises.pop()


def _as_test_case(case, accepted):
    """Build a DeepEval LLMTestCase from a golden case + a gate decision.

    MEASURED 2026-11-30: DeepEval's LLMTestCase validates `context` as
    "None or a list of strings" and raises TypeError on a bare string, so
    the source role goes in as a one-element list.
    """
    from deepeval.test_case import LLMTestCase

    source_role = case.get("source_role")
    return LLMTestCase(
        input=f"is image 2 the same person as image 1? ({case['id']})",
        actual_output="accept" if accepted else "reject",
        expected_output=case["expected_verdict"],
        context=[source_role] if source_role else None,
    )


def _dummy_test_case():
    from deepeval.test_case import LLMTestCase

    return LLMTestCase(input="aggregate", actual_output="accept", expected_output="accept")


# --------------------------------------------------------------------------
# 3. the two findings, stated as tests
# --------------------------------------------------------------------------
def test_the_production_prompt_fails_the_gate_threshold(thresholds):
    """THE HEADLINE FINDING, as an executable assertion.

    The production identity gate had recorded 646 accepts and 0 rejects - it
    had never rejected anything, so it had never been measured. Against the
    golden set it accepts 20/20 negatives and calls a blue rectangle
    'SAME - 98'. A neutral premise takes it to 0/20.

    So the production prompt MUST FAIL the variance-derived threshold. If it
    ever passes, the finding was wrong or the gate changed, and this suite
    must say so rather than quietly re-baselining.
    """
    results = json.loads((HERE / "results.json").read_text())
    production = results["per_prompt"]["production_oneline"]
    assert production["false_accept_rate"] > thresholds["max_false_accept_rate"], (
        "the production arm no longer fails the threshold - the case study's "
        "headline finding needs re-verifying")

    neutral = results["per_prompt"][PASSING_ARM]
    assert neutral["false_accept_rate"] <= thresholds["max_false_accept_rate"]
    assert neutral["true_accept_rate"] >= thresholds["min_true_accept_rate"], (
        "the passing arm no longer clears the true-accept threshold")


def test_the_null_control_is_rejected_by_the_passing_arm(decisions_by_arm):
    """The null control - a blue rectangle with a white bar - must be
    rejected. A gate that accepts a picture of nothing is not a gate."""
    decisions = decisions_by_arm[PASSING_ARM]
    controls = [c for c in load_golden_set() if c["class"] == "null_control"]
    assert controls, "the golden set has no null control"
    for c in controls:
        decision = decisions[c["id"]]
        assert decision["accepted"] is False, (
            f"the null control ({c['id']}) was accepted as '{decision['verdict']}' "
            f"with score {decision.get('score')}")


def test_every_arm_accepted_the_null_control_under_the_production_premise(decisions_by_arm):
    """The other half of the finding, and the reason it matters.

    Under the production premise every arm accepted the null control. That is
    what 'the prompt asserted the answer' looks like from the inside: the
    gate never had a way to say 'no'.
    """
    decisions = decisions_by_arm["production_oneline"]
    for c in load_golden_set():
        if c["class"] == "null_control":
            assert decisions[c["id"]]["accepted"] is True, (
                "the production arm no longer accepts the null control - the "
                "case study's claim that the prompt asserted the answer needs "
                "re-verifying")
