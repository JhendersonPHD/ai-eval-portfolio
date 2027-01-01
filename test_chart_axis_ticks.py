"""Behaviour tests for chart_axis_ticks — pure numeric laws, no SVG render.

Step series, containment, dedup, float-noise scrubbing, label uniqueness
and the error contract. d3-array (https://d3js.org/d3-array/ticks) is the
cross-checked reference for the 1/2/5 decade rule quoted in the module.
"""
import math

import pytest

import chart_axis_ticks as ax


class TestNiceStep:
    @pytest.mark.parametrize("span,target,expected", [
        (100, 5, 20.0),      # ratio 20 -> 2 decade
        (7, 5, 1.0),         # ratio 1.4 -> 1 (Heckbert threshold 1.5)
        (8, 5, 2.0),         # ratio 1.6 -> 2
        (14, 5, 2.0),        # ratio 2.8 -> 2 (threshold 3 exclusive)
        (16, 5, 5.0),        # ratio 3.2 -> 5
        (34, 5, 5.0),        # ratio 6.8 -> 5 (threshold 7 exclusive)
        (36, 5, 10.0),       # ratio 7.2 -> 10 decade
        (1.0, 5, 0.2),       # sub-unit: ratio 0.2 -> 2e-1
        (0.7, 5, 0.1),       # ratio 0.14 -> 1e-1
        (3.0, 3, 1.0),
    ])
    def test_snap_table(self, span, target, expected):
        assert ax.nice_step(span, target) == pytest.approx(expected)

    def test_step_always_1_2_5_decade(self):
        for span in (0.013, 1, 7, 33, 999, 12345, 0.37, 1e6):
            for target in range(1, 13):
                s = ax.nice_step(span, target)
                exp = math.floor(math.log10(s))
                frac = s / 10.0 ** exp
                assert round(frac) in (1, 2, 5, 10), (span, target, s)

    def test_tick_count_within_tolerance(self):
        # snapped decade + outward padding keeps count near the target;
        # step >= 0.6 * raw gives the upper bound ceil(5/0.6)+2 = 11
        for span in (1, 4, 7, 11, 23, 48, 100, 257, 1024, 9999):
            vals, lo, hi, step = ax.ticks(0, span, 5)
            assert 4 <= len(vals) <= 11, (span, len(vals))

    def test_rejects_bad_input(self):
        with pytest.raises(ax.AxisError):
            ax.nice_step(0, 5)
        with pytest.raises(ax.AxisError):
            ax.nice_step(-3, 5)
        with pytest.raises(ax.AxisError):
            ax.nice_step(math.nan, 5)
        with pytest.raises(ax.AxisError):
            ax.nice_step(10, 0)
        with pytest.raises(ax.AxisError):
            ax.nice_step(10, True)
        with pytest.raises(ax.AxisError):
            ax.nice_step(10, 2.5)


class TestAxisBounds:
    def test_contains_domain(self):
        for lo, hi in [(-3.2, 7.9), (0.05, 0.42), (1e6 - 1, 1e6 + 5),
                       (-100, -37), (0, 0.003)]:
            nlo, nhi, step = ax.axis_bounds(lo, hi)
            assert nlo <= lo and hi <= nhi, (lo, hi)
            assert nlo == pytest.approx(round(nlo / step) * step)
            assert nhi == pytest.approx(round(nhi / step) * step)

    def test_zero_width_expands(self):
        nlo, nhi, step = ax.axis_bounds(5.0, 5.0)
        assert nlo < 5.0 < nhi
        vals, *_ = ax.ticks(5.0, 5.0)
        assert len(vals) >= 2 and 5.0 in vals

    def test_zero_base_contains_zero(self):
        nlo, nhi, _ = ax.axis_bounds(3, 9, zero_base=True)
        assert nlo <= 0 and nhi >= 9
        nlo2, nhi2, _ = ax.axis_bounds(-4, -1, zero_base=True)
        assert nhi2 >= 0 and nlo2 <= -4

    def test_zero_base_all_positive_starts_at_zero(self):
        vals, nlo, _, _ = ax.ticks(1.3, 9.7, 5, zero_base=True)
        assert nlo == 0.0 and vals[0] == 0.0

    def test_degenerate_zero_axis(self):
        vals, nlo, nhi, _ = ax.ticks(0.0, 0.0, 5, zero_base=True)
        assert nlo <= 0 <= nhi and len(vals) >= 2

    def test_huge_equal_bounds_do_not_crash(self):
        # +/- 0.5 is below the float gap at 1e308; branch stays reachable
        nlo, nhi, step = ax.axis_bounds(1e308, 1e308)
        assert nlo == nhi and step > 0

    def test_rejects_bad_input(self):
        with pytest.raises(ax.AxisError):
            ax.axis_bounds(5, 1)                    # inverted
        with pytest.raises(ax.AxisError):
            ax.axis_bounds(float("inf"), 3)
        with pytest.raises(ax.AxisError):
            ax.axis_bounds("0", 3)                  # type
        with pytest.raises(ax.AxisError):
            ax.axis_bounds(0, 3, zero_base="yes")


class TestTicks:
    def test_monotonic_unique_finite(self):
        vals, nlo, nhi, step = ax.ticks(-13.7, 42.3, 6)
        assert all(b > a for a, b in zip(vals, vals[1:]))
        assert len(set(vals)) == len(vals)
        assert all(math.isfinite(v) for v in vals)
        assert nlo == vals[0] and nhi == vals[-1]

    def test_every_tick_is_step_multiple(self):
        vals, _, _, step = ax.ticks(0.13, 0.97, 5)
        for v in vals:
            assert v == pytest.approx(round(v / step) * step, abs=1e-9)

    def test_float_noise_scrubbed(self):
        # the classic 0.1 + 0.1 + 0.1 failure mode
        vals, *_ = ax.ticks(0.0, 0.3, 3)
        assert vals == [0.0, 0.1, 0.2, 0.3]

    def test_sub_unit_decimals(self):
        vals, *_ = ax.ticks(0, 1, 4)  # ratio 0.25 -> 2 decade (matches d3)
        assert vals == [0.0, 0.2, 0.4, 0.6, 0.8, 1.0]

    def test_negative_domain(self):
        vals, nlo, nhi, step = ax.ticks(-9.3, -2.1, 4)
        assert nlo <= -9.3 and -2.1 <= nhi
        assert vals[0] < 0 and vals[-1] < 0
        assert all(v <= 0 for v in vals)


class TestTickLabels:
    def test_step_sized_precision(self):
        assert ax.tick_labels([0.0, 0.25, 0.5, 0.75, 1.0], 0.25) == \
            ["0.00", "0.25", "0.50", "0.75", "1.00"]

    def test_integer_steps_no_decimal_point(self):
        vals, nlo, nhi, step = ax.ticks(0, 100, 5)
        assert ax.tick_labels(vals, step) == [
            "0", "20", "40", "60", "80", "100"]

    def test_collision_raises_precision_until_unique(self):
        # 1e6 with a 0.5 step: labels must grow decimals, never collide
        vals = [1000000.0, 1000000.5]
        labels = ax.tick_labels(vals, 0.5)
        assert len(set(labels)) == 2
        assert labels == ["1000000.0", "1000000.5"]

    def test_unreachable_values_error(self):
        with pytest.raises(ax.AxisError):
            ax.tick_labels([1e16, 1e16 + 0.5], 0.5)  # gap < ulp at 1e16

    def test_rejects_bad_input(self):
        with pytest.raises(ax.AxisError):
            ax.tick_labels([1.0, 2.0], 0)
        with pytest.raises(ax.AxisError):
            ax.tick_labels([1.0, float("inf")], 1)
        with pytest.raises(ax.AxisError):
            ax.tick_labels([1.0, True], 1)
        with pytest.raises(ax.AxisError):
            ax.tick_labels([1.0], "1")


class TestEndToEnd:
    def test_latency_axis_shapes(self):
        # realistic eval-chart domains used across the portfolio
        cases = [
            {"latency_ms": 0.4, "p99_ms": 987.0},
            {"latency_ms": 12.1, "p99_ms": 18.9},
            {"latency_ms": 0.0, "p99_ms": 1.0},
        ]
        for row in cases:
            vals, nlo, nhi, step = ax.ticks(row["latency_ms"],
                                            row["p99_ms"], 5)
            labels = ax.tick_labels(vals, step)
            assert nlo <= row["latency_ms"] and row["p99_ms"] <= nhi
            assert len(labels) == len(set(labels))
            assert 3 <= len(vals) <= 8

    def test_determinism(self):
        a = ax.ticks(3.7, 91.2, 6)
        b = ax.ticks(3.7, 91.2, 6)
        assert a == b
        assert ax.tick_labels(*[list(a[0]), a[3]]) == \
               ax.tick_labels(list(b[0]), b[3])
