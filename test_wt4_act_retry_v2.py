import random

import pytest

from wt4_act_retry_v2 import retry_delay, retry_plan, retry_schedule


def test_exponential_curve_and_cap():
    assert [retry_delay(a) for a in range(8)] == [
        100.0, 200.0, 400.0, 800.0, 1600.0, 3200.0, 5000.0, 5000.0]
    assert retry_delay(0, base_ms=50, factor=3, max_ms=1000) == 50.0
    assert retry_delay(2, base_ms=50, factor=3, max_ms=1000) == 450.0
    assert retry_delay(3, base_ms=50, factor=3, max_ms=1000) == 1000.0


def test_jitter_bounds_and_reproducibility():
    full = retry_schedule(5, jitter="full", rng=random.Random(42))
    assert all(0 <= d <= min(100 * 2 ** i, 5000) for i, d in enumerate(full))
    equal = retry_schedule(5, jitter="equal", rng=random.Random(42))
    assert all(min(100 * 2 ** i, 5000) / 2 <= d <= min(100 * 2 ** i, 5000)
               for i, d in enumerate(equal))
    assert retry_schedule(3, jitter="full", rng=random.Random(7)) == \
        retry_schedule(3, jitter="full", rng=random.Random(7))


def test_plan_and_validation():
    plan = retry_plan(4)
    assert plan["schema"] == "l3-portfolio/wt4-act-retry-v2/v1"
    assert plan["delays_ms"] == [100.0, 200.0, 400.0, 800.0]
    assert plan["total_ms"] == 1500.0 and plan["capped"] == 0
    assert retry_plan(8)["capped"] == 2
    assert retry_schedule(0) == []
    for bad in (lambda: retry_delay(-1), lambda: retry_delay(0, base_ms=0),
                lambda: retry_delay(0, factor=0.5), lambda: retry_delay(0, max_ms=0),
                lambda: retry_delay(0, jitter="decorrelated"),
                lambda: retry_schedule(-1)):
        with pytest.raises(ValueError):
            bad()
