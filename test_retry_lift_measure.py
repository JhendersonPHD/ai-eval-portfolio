import pytest

from retry_lift_measure import (
    SCHEMA, AttemptRecord, lift_curve, pass_at_k, summarize,
)


def rec(task_id, *attempts):
    return AttemptRecord(task_id, tuple(attempts))


# 4 tasks: t1 passes at 1, t2 at 2, t3 at 3, t4 never.
FIXTURE = [rec("t1", True), rec("t2", False, True),
           rec("t3", False, False, True), rec("t4", False, False, False)]


def test_pass_at_k_values():
    assert pass_at_k(FIXTURE, 1) == 0.25
    assert pass_at_k(FIXTURE, 2) == 0.5
    assert pass_at_k(FIXTURE, 3) == 0.75
    assert pass_at_k(FIXTURE, 99) == 0.75  # beyond recorded attempts
    with pytest.raises(ValueError):
        pass_at_k(FIXTURE, 0)
    with pytest.raises(ValueError):
        pass_at_k([], 1)


def test_lift_curve_marginal_and_conditional():
    curve = lift_curve(FIXTURE)
    assert [r["k"] for r in curve] == [1, 2, 3]
    assert curve[0]["marginal_lift"] == 0.25
    assert curve[1]["marginal_lift"] == 0.25
    # k=2: 1 of 3 still-failing tasks recovered
    assert curve[1]["conditional_lift"] == pytest.approx(1 / 3)
    assert curve[1]["still_failing_before"] == 3
    assert curve[2]["marginal_lift"] == 0.25


def test_summarize_distribution_and_stop():
    report = summarize(FIXTURE, min_marginal=0.3)
    assert report["schema"] == SCHEMA
    assert report["pass_at_1"] == 0.25 and report["pass_at_max"] == 0.75
    assert report["total_lift"] == 0.5
    assert report["first_success"] == {1: 1, 2: 1, 3: 1, 4: 1}
    # expected: (1 + 2 + 3 + 4) / 4, never-solved counts as max+1
    assert report["expected_attempts"] == 2.5
    # every marginal (0.25) < 0.3, so stop after attempt 1
    assert report["recommended_stop_k"] == 1


def test_summarize_stop_never_flattens():
    report = summarize(FIXTURE, min_marginal=0.0)
    assert report["recommended_stop_k"] == 3  # max k, gains never < 0
    with pytest.raises(ValueError):
        summarize(FIXTURE, min_marginal=1.5)


def test_record_validation():
    with pytest.raises(ValueError):
        AttemptRecord("x", ())
    with pytest.raises(ValueError):
        AttemptRecord("x", (1, True))  # int is not bool
    with pytest.raises(ValueError):
        AttemptRecord("", (True,))


def test_all_pass_first_attempt():
    report = summarize([rec("a", True), rec("b", True, True)])
    assert report["pass_at_1"] == 1.0 and report["total_lift"] == 0.0
    assert report["curve"][1]["conditional_lift"] == 0.0
    assert report["expected_attempts"] == 1.0
