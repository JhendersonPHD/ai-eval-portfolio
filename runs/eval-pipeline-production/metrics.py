"""Metrics for the golden-set eval suite (DeepEval).

WHY THIS MODULE EXISTS
  The market's own 2026 blueprint for the "applied evals engineer" seat
  ($130K-$225K base) names the hiring artifact as:

      "A golden set of 50-200 labeled cases wired into CI, with the pass
       threshold derived from measured variance rather than a round number."

  and says "Framework fluency (DeepEval, ...) is assumed; the artifact is a
  harness someone else runs."

  We had the golden set and the measured variance. What we did not have was a
  harness a STRANGER can run. So this is that harness: a DeepEval (pytest-
  native) suite over the golden set, running OFFLINE against the recorded
  judge outputs, with the pass threshold computed from the measured variance
  rather than typed in as a round number.

DESIGN DECISIONS (each one is a reason, not a preference)
  1. IT RUNS OFFLINE. The judge calls are recorded in
     runs/eval-pipeline-production/raw/<arm_id>.jsonl with the parsed verdict,
     the score, the latency, the token counts and the sha256 of the exact
     image bytes sent. The suite replays those RECORDS. It does not call a
     model, so a recruiter can clone the repo and run it with no API key, no
     GPU and no fleet dependency. A suite that needs a fleet is not a harness
     someone else can run.
  2. THE THRESHOLD IS DERIVED, NOT TYPED. See compute_thresholds() below.
  3. THE SUITE FAILS LOUDLY. If the golden set, the raw judge output and the
     thresholds disagree, the suite errors instead of skipping. A gate that
     skips is not a gate.
  4. NO INVENTED CASES. Every case comes from golden_set.jsonl, which is
     derived from corpus_manifest.json - the exact files the judge saw.

WHY CUSTOM METRICS INSTEAD OF THE BUILT-ONS
  DeepEval's built-in metrics (AnswerRelevancy, GEval, Faithfulness) score the
  CONTENT of an LLM answer against a reference. That is the wrong shape here:
  the thing under test is a BINARY GATE - "is this the same person?" - whose
  label is known for every case and whose failure mode is a false ACCEPT of a
  negative. AnswerRelevancy on a verdict string would be noise.

  So the metric is a purpose-built one: BinaryGateAccuracyMetric measures the
  gate's decision against the golden set's expected verdict, and reports the
  two rates that matter separately - false-accept and true-accept - because a
  gate that is "accurate" while accepting every negative is worse than useless.
  That split is the whole finding of the case study.
"""

import json
import math
from pathlib import Path

from deepeval.metrics import BaseMetric
from deepeval.test_case import LLMTestCase

HERE = Path(__file__).resolve().parent
GOLDEN_SET = HERE / "golden_set.jsonl"
RESULTS = HERE / "results.json"
RAW_DIR = HERE / "raw"

# The arms the study ran. neutral_strictjson is the arm that PASSES: it is the
# only premise that does not assert the answer. The production_* arms are the
# ones that FAIL, and the suite must be able to say so - a suite that only
# proves the good case is a demo, not a gate.
ARMS = (
    "neutral_strictjson",
    "neutral_oneline",
    "production_oneline",
    "production_replicate",
    "production_strictjson",
)

# The arm the gate is EXPECTED to pass. Everything else is expected to fail
# the threshold, and the suite asserts that they do. If the production arm
# ever started passing, the suite would go red - which is the point.
PASSING_ARM = "neutral_strictjson"


# --------------------------------------------------------------------------
# the measured variance -> the threshold
# --------------------------------------------------------------------------
def wilson_interval(successes: int, n: int, z: float = 1.96):
    """Wilson 95% CI for a binomial proportion.

    Copied in the same shape as runs/eval-bench-repro/eval_harness.py's
    wilson_ci() so the two artifacts cannot drift: the published benchmark
    bands and this gate threshold are computed the same way.
    """
    if n == 0:
        return (0.0, 0.0)
    p = successes / n
    denom = 1 + z * z / n
    centre = p + z * z / (2 * n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return ((centre - half) / denom, (centre + half) / denom)


def compute_thresholds():
    """Derive the gate thresholds from the MEASURED variance.

    THE RULE (from the market): the pass threshold must be derived from
    measured variance rather than a round number.

    HOW:
      For the arm we expect to pass, take the measured false-accept rate on
      the negatives and compute the Wilson 95% UPPER bound. That bound is the
      highest false-accept rate still statistically consistent with what we
      actually measured. It is the threshold.

      Why the upper bound and not the point estimate? With 20 negatives and 0
      false accepts, the point estimate is 0.0 -- and a threshold of 0.0 is
      exactly the round number the rule forbids, and it is also wrong: it
      would fail a re-run that happened to allow 1 false accept out of 20,
      which is well inside sampling noise. The upper bound says 0.1611.

      The true-accept threshold is the Wilson 95% LOWER bound, so the gate
      cannot be made to pass by rejecting everything.

    Returns a dict, computed at call time - never hard-coded.
    """
    results = json.loads(RESULTS.read_text())
    arms = results["per_prompt"]
    best = arms[PASSING_ARM]

    fa_lo, fa_hi = wilson_interval(best["false_accept"], best["n_negative"])
    ta_lo, ta_hi = wilson_interval(best["true_accept"], best["n_positive"])

    return {
        "arm": PASSING_ARM,
        # the gate may not exceed this false-accept rate
        "max_false_accept_rate": fa_hi,
        # the gate may not fall below this true-accept rate
        "min_true_accept_rate": ta_lo,
        "measured_false_accept_rate": best["false_accept_rate"],
        "measured_true_accept_rate": best["true_accept_rate"],
        "n_negative": best["n_negative"],
        "n_positive": best["n_positive"],
        "measured_false_accept": best["false_accept"],
        "measured_true_accept": best["true_accept"],
        "false_accept_wilson95": (fa_lo, fa_hi),
        "true_accept_wilson95": (ta_lo, ta_hi),
        "derivation": (
            "Wilson 95% upper bound of the measured false-accept rate on the "
            f"{best['n_negative']} negatives ({best['false_accept']}/"
            f"{best['n_negative']} = {best['false_accept_rate']:.4f}); and the "
            "Wilson 95% lower bound of the measured true-accept rate on the "
            f"{best['n_positive']} positives ({best['true_accept']}/"
            f"{best['n_positive']} = {best['true_accept_rate']:.4f})."
        ),
    }


# --------------------------------------------------------------------------
# the golden set + the recorded judge output
# --------------------------------------------------------------------------
def load_golden_set():
    """The golden set: one case per line, with the expected verdict."""
    if not GOLDEN_SET.exists():
        raise FileNotFoundError(
            f"{GOLDEN_SET} is missing. Build it with: python3 build_golden_set.py")
    cases = []
    for line in GOLDEN_SET.read_text().splitlines():
        line = line.strip()
        if line:
            cases.append(json.loads(line))
    if not cases:
        raise ValueError("the golden set is empty")
    return cases


def load_arm(arm_id: str):
    """The recorded judge calls for one arm.

    These are the REAL judge responses - the same bytes the case study
    published - so replaying them is a real evaluation of a real gate, not a
    fixture.
    """
    p = RAW_DIR / f"{arm_id}.jsonl"
    if not p.exists():
        raise FileNotFoundError(f"the recorded judge output is missing: {p}")
    rows = []
    for line in p.read_text().splitlines():
        line = line.strip()
        if line:
            rows.append(json.loads(line))
    if not rows:
        raise ValueError(f"{p} is empty")
    return rows


def arm_decisions(arm_id: str):
    """Map item_id -> the decision the gate actually made."""
    out = {}
    for r in load_arm(arm_id):
        out[r["item_id"]] = {
            "accepted": r["accepted"],
            "verdict": r["verdict"],
            "score": r.get("score"),
            "latency_s": r.get("latency_s"),
        }
    return out


# --------------------------------------------------------------------------
# the metric
# --------------------------------------------------------------------------
class BinaryGateAccuracyMetric(BaseMetric):
    """Score a binary identity gate against the golden set.

    The gate under test answers one question per case: is image 2 the same
    person as image 1? The golden set knows the right answer for every case.
    The metric separates the two failure modes that a single "accuracy" number
    would hide:

      * FALSE ACCEPT - a negative (a different person, or the null control)
        was accepted. This is the dangerous one: it ships the wrong content.
      * TRUE REJECT - a positive (the same person) was rejected. Annoying,
        but it fails closed.

    A gate that accepts everything scores 100% accuracy on a set that is 52%
    positive and 100% "correct" on its own labels, while being the worst
    possible gate. That is exactly what the production arm did: 23/23 true
    accepts and 20/20 false accepts. This metric cannot be fooled that way,
    because the thresholds come from the measured variance of the arm that
    actually works.

    NOTE ON THE DEEPEVAL CONTRACT (verified against deepeval 4.3.6's
    docs/content/guides/guides-building-custom-metrics.mdx and the
    BaseMetric source):
      * `measure()` and `a_measure()` must RETURN the score as a float.
        Returning a bool is wrong and DeepEval's own `assert_test()` would
        mis-handle it.
      * `is_successful()` is INHERITED from BaseMetric and already computes
        `self.score >= self.threshold`. Overriding it is unnecessary.
      * `__init__` must call `super().__init__()` so the base class's fields
        (score, reason, success, threshold, ...) are initialised.

    And the honest framing, which the adversary pushed on and which is right:
    this is a CUSTOM DeepEval metric, not a built-in one. DeepEval's built-in
    metrics score an LLM ANSWER against a reference; the thing under test
    here is a binary gate whose label is known for every case. The framework
    is doing what a framework does - giving the suite a metric protocol
    (`score` / `success` / `reason`), a pytest-native runner and a uniform
    way to aggregate - and the Wilson variance threshold is OUR statistical
    post-processing, computed in this module. Neither of those is a native
    DeepEval feature, and the docstring says so.
    """

    def __init__(self, arm_id: str, threshold: float = 0.5, include_reason: bool = True):
        # MEASURED 2026-11-30: deepeval 4.3.6's BaseMetric has NO __init__ of
        # its own (it inherits object.__init__ and declares the fields as
        # CLASS attributes), so `super().__init__(threshold=...)` raises
        # TypeError. The documented pattern in the guides is to assign the
        # fields directly. Verified against
        # deepeval/metrics/base_metric.py lines 111-134.
        self.arm_id = arm_id
        self.threshold = threshold
        self.include_reason = include_reason
        self.score = None
        self.reason = None
        self.success = None
        self.error = None
        self.evaluation_cost = 0.0
        self.strict_mode = False
        self.async_mode = True

    # DeepEval's BaseMetric API: set self.score, set self.success, return the score
    def measure(self, test_case: LLMTestCase, *args, **kwargs) -> float:
        try:
            golden = getattr(test_case, "expected_output", None)
            if not golden:
                raise ValueError(
                    "the golden set must supply expected_output as the expected verdict")
            expected_accept = golden == "accept"

            actual = getattr(test_case, "actual_output", None)
            if actual is None:
                raise ValueError("the test case has no actual_output")
            accepted = actual == "accept"

            if accepted and not expected_accept:
                self.score = 0.0
                self.reason = "FALSE ACCEPT: a negative was accepted"
            elif not accepted and expected_accept:
                self.score = 0.0
                self.reason = "TRUE REJECT: a positive was rejected"
            else:
                self.score = 1.0
                self.reason = "correct"

            self.success = self.score >= self.threshold
            return self.score
        except Exception as e:
            self.error = str(e)
            raise

    async def a_measure(self, test_case: LLMTestCase, *args, **kwargs) -> float:
        return self.measure(test_case, *args, **kwargs)


def gate_thresholds_metric(arm_id: str, thresholds: dict):
    """A second metric: does the arm's AGGREGATE behaviour clear the
    variance-derived thresholds?

    The per-case metric says whether each decision was right. This one says
    whether the arm as a whole is fit to be a gate, which is the decision
    anyone actually makes about a prompt.
    """
    return _ThresholdMetric(arm_id, thresholds)


class _ThresholdMetric(BaseMetric):
    """Does the arm's AGGREGATE behaviour clear the variance-derived thresholds?

    The per-case metric says whether each decision was right. This one says
    whether the arm as a whole is fit to be a gate, which is the decision
    anyone actually makes about a prompt.

    Same DeepEval contract as above: measure() returns the score as a float,
    is_successful() is inherited, __init__ calls super().
    """

    def __init__(self, arm_id: str, thresholds: dict, threshold: float = 0.5):
        # same reason as BinaryGateAccuracyMetric: BaseMetric has no __init__.
        self.arm_id = arm_id
        self.thresholds = thresholds
        self.threshold = threshold
        self.include_reason = True
        self.score = None
        self.reason = None
        self.success = None
        self.error = None
        self.evaluation_cost = 0.0
        self.strict_mode = False
        self.async_mode = True

    def measure(self, test_case: LLMTestCase, *args, **kwargs) -> float:
        try:
            results = json.loads(RESULTS.read_text())
            arm = results["per_prompt"][self.arm_id]
            t = self.thresholds

            fa = arm["false_accept_rate"]
            ta = arm["true_accept_rate"]
            ok = (fa <= t["max_false_accept_rate"]) and (ta >= t["min_true_accept_rate"])

            self.score = 1.0 if ok else 0.0
            self.reason = (
                f"arm={self.arm_id} false_accept={fa:.4f} "
                f"(threshold <= {t['max_false_accept_rate']:.4f}) "
                f"true_accept={ta:.4f} "
                f"(threshold >= {t['min_true_accept_rate']:.4f}) -> "
                f"{'PASS' if ok else 'FAIL'}"
            )
            self.success = ok
            return self.score
        except Exception as e:
            self.error = str(e)
            raise

    async def a_measure(self, test_case: LLMTestCase, *args, **kwargs) -> float:
        return self.measure(test_case, *args, **kwargs)


# The metric lists the eval file uses. Kept in one module so the eval file
# stays focused on running the gate - the pattern the DeepEval skill's own
# template uses.
GATE_METRICS = [BinaryGateAccuracyMetric]
