"""Targeted tests for mm2_svg_chart_ticks (W563). Run ONLY this file."""
import importlib.util
import json
import os
import random
from fractions import Fraction

import pytest

import mm2_svg_chart_ticks as m

HERE = os.path.dirname(os.path.abspath(__file__))


def _load_auditor():
    """The T1/M1/U1 auditor this module claims compatibility with."""
    path = os.path.join(HERE, "tools", "check_chart_axis_labels.py")
    spec = importlib.util.spec_from_file_location("_axis_label_auditor", path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ------------------------------------------------------------------ ladder
def test_nice_step_is_always_a_1_2_5_decade():
    for span in (1e-9, 0.001, 0.3, 1.0, 7.5, 123.456, 999.999, 1e9):
        for n in range(1, 13):
            step = m.nice_step(span, n)
            k = m._floor_log10(step)
            assert step / Fraction(10) ** k in (1, 2, 5), (span, n, step)


def test_nice_step_matches_d3_thresholds_exactly():
    # d3 ticks.js: error >= sqrt(2) -> 2, >= sqrt(10) -> 5, >= sqrt(50) -> 10.
    assert m.nice_step(1.0, 1) == Fraction(1)        # error^2 = 1 < 2
    assert m.nice_step(2.0, 1) == Fraction(2)        # error^2 = 2 -> 2
    assert m.nice_step(10.0, 1) == Fraction(10)      # error^2 = 10 -> 5, then 1.0*10
    assert m.nice_step(50.0, 1) == Fraction(50)      # 5 * 10
    assert m.nice_step(0.3, 3) == Fraction(1, 10)    # raw 0.0999..., not 0.1
    assert m.nice_step(100.0, 5) == Fraction(20)


def test_nice_step_has_no_float_ulp_noise():
    # The float log10 ladder emits 5.000000000000001e-15 here.
    assert m.nice_step(1e-14, 2) == Fraction(5, 10 ** 15)
    assert float(m.nice_step(1e-14, 2)) == 5e-15
    assert m.nice_step(1e-10, 3) == Fraction(5, 10 ** 11)
    assert float(m.nice_step(1e-10, 3)) == 5e-11


def test_nice_step_rejects_bad_input():
    for span in (0, -1, float("nan"), float("inf"), True, "3"):
        with pytest.raises(m.TickError):
            m.nice_step(span, 5)
    for n in (0, -1, True, 2.5, "5"):
        with pytest.raises(m.TickError):
            m.nice_step(1.0, n)


def test_coarsen_walks_the_ladder():
    assert m._coarsen(Fraction(1)) == Fraction(2)
    assert m._coarsen(Fraction(2)) == Fraction(5)
    assert m._coarsen(Fraction(5)) == Fraction(10)
    assert m._coarsen(Fraction(2, 10)) == Fraction(5, 10)


# ------------------------------------------------------------------- values
def test_tick_values_are_exact_multiples_inside_the_domain():
    step = m.nice_step(0.22, 5)
    values = m.tick_values(0.71, 0.93, step)
    assert values == sorted(values)
    assert all(v % step == 0 for v in values)
    assert all(Fraction(0.71) <= v <= Fraction(0.93) for v in values)


def test_tick_values_include_exact_domain_edges_when_they_are_multiples():
    step = Fraction(1, 4)
    assert m.tick_values(0.5, 1.0, step) == [Fraction(1, 2), Fraction(3, 4),
                                             Fraction(1)]


def test_tick_values_empty_when_no_multiple_fits():
    assert m.tick_values(0.51, 0.99, Fraction(1)) == []


# ------------------------------------------------------------------ labels
def test_format_label_fixed_decimals_and_no_negative_zero():
    assert m.format_label(Fraction(1, 4), 2) == "0.25"
    assert m.format_label(Fraction(0), 2) == "0.00"
    # a tiny negative that rounds to zero must not print a sign
    assert m.format_label(Fraction(-1, 10 ** 9), 2) == "0.00"
    assert m.format_label(Fraction(5), 0) == "5"


def test_format_label_thousands_and_unit():
    assert m.format_label(Fraction(1234567), 0, thousands=True) == "1,234,567"
    assert m.format_label(Fraction(-1234), 0, thousands=True) == "-1,234"
    assert m.format_label(Fraction(1000), 0) == "1000"
    assert m.format_label(Fraction(12, 10), 1, unit=" ms") == "1.2 ms"


def test_decimals_for_step():
    assert m._decimals_for(Fraction(1)) == 0
    assert m._decimals_for(Fraction(5)) == 0
    assert m._decimals_for(Fraction(1, 10)) == 1
    assert m._decimals_for(Fraction(2, 100)) == 2


# --------------------------------------------------------------- box model
def test_label_box_matches_the_auditor_box_model():
    auditor = _load_auditor()
    random.seed(563)
    for _ in range(200):
        fs = random.choice([8.0, 10.0, 11.0, 14.0])
        angle = random.choice([0.0, 30.0, 45.0, -45.0, 90.0])
        anchor = random.choice(["start", "middle", "end"])
        pos = round(random.uniform(-500, 500), 3)
        text = random.choice(["0", "-1,234.5", "0.75 ms", "1000000"])
        for orientation in ("horizontal", "vertical"):
            ours = m.label_box(text, fs, angle, anchor, pos, orientation)
            tick = {"fs": fs, "angle": angle, "anchor": anchor, "x": pos,
                    "y": pos, "text": text}
            theirs = auditor._extent(tick, orientation == "horizontal")
            assert ours == pytest.approx(theirs, abs=1e-9), (text, fs, angle,
                                                             anchor, orientation)


def test_label_box_rejects_unknown_orientation():
    with pytest.raises(m.TickError):
        m.label_box("0", 10.0, 0.0, "middle", 0.0, "diagonal")


# ------------------------------------------------------------------ crisp
def test_crisp_offset_grid_law():
    assert m.crisp_offset(1) == 0.5
    assert m.crisp_offset(2) == 0.0
    assert m.crisp_offset(3) == 0.5
    assert m.crisp_offset(1.5) == 0.5
    for bad in (0, -1, float("nan"), True, "1"):
        with pytest.raises(m.TickError):
            m.crisp_offset(bad)


def test_crisp_mark_puts_both_stroke_edges_on_pixels():
    for width in (1, 2, 3, 1.5):
        for pos in (0.0, 10.0, 10.25, 10.5, -3.75, 123.456):
            mark = m.crisp_mark(pos, width)
            assert abs((mark - width / 2) - round(mark - width / 2)) < 1e-9
            assert abs(mark - pos) <= 0.5 + 1e-9


def test_crisp_mark_leaves_an_already_crisp_position_alone():
    assert m.crisp_mark(10.0, 2) == 10.0
    assert m.crisp_mark(10.5, 1) == 10.5


# ------------------------------------------------------------------- plans
def test_plan_positions_are_the_exact_linear_map():
    plan = m.plan_axis(0.0, 1.0, (48.0, 672.0), target_count=5)
    assert plan.ok
    for t in plan.ticks:
        expected = 48.0 + t.value * (672.0 - 48.0)
        assert t.position == pytest.approx(expected, abs=1e-3)
    assert plan.ticks[0].position == pytest.approx(48.0)
    assert plan.ticks[-1].position == pytest.approx(672.0)


def test_plan_handles_a_reversed_track():
    fwd = m.plan_axis(0.0, 100.0, (0.0, 500.0))
    rev = m.plan_axis(0.0, 100.0, (500.0, 0.0))
    assert [t.value for t in fwd.ticks] == [t.value for t in rev.ticks]
    assert [t.position for t in fwd.ticks] == [
        pytest.approx(500.0 - p) for p in (t.position for t in rev.ticks)]


def test_plan_tick_values_stay_inside_the_domain():
    plan = m.plan_axis(0.71, 0.93, (0.0, 400.0))
    assert plan.ticks
    assert all(0.71 <= t.value <= 0.93 for t in plan.ticks)


def test_emitted_decimals_are_exact_multiples_of_the_emitted_step():
    # The plan reports floats; what a renderer consumes is their decimal text,
    # so the invariant is checked on the decimal values, not the binary ones.
    for lo, hi, n in ((0.71, 0.93, 5), (0.0, 1.0, 5), (-3.0, 7.0, 6),
                      (0.0, 1e6, 5), (0.001, 0.002, 5)):
        plan = m.plan_axis(lo, hi, (48.0, 672.0), target_count=n)
        step = Fraction(str(plan.step))
        assert all(Fraction(str(t.value)) % step == 0 for t in plan.ticks)
        assert len({Fraction(str(t.value)) // step for t in plan.ticks}) == \
            len(plan.ticks)


def test_plan_labels_are_unique_and_differ_by_one_step():
    plan = m.plan_axis(0.0, 1.0, (48.0, 672.0), target_count=5)
    labels = [t.label for t in plan.ticks]
    assert len(set(labels)) == len(labels)
    step = Fraction(str(plan.step))
    assert [Fraction(str(t.value)) for t in plan.ticks] == [
        Fraction(str(plan.ticks[0].value)) + step * i
        for i in range(len(plan.ticks))]


def test_narrow_track_escalates_and_never_emits_a_collision():
    plan = m.plan_axis(0.0, 100.0, (0.0, 120.0), target_count=8, font_size=11)
    assert plan.ok
    assert plan.strategy != "all"
    labelled = sorted((t for t in plan.ticks if t.labelled),
                      key=lambda t: t.position)
    assert len(labelled) >= 2
    for a, b in zip(labelled, labelled[1:]):
        overlap = min(a.box_hi, b.box_hi) - max(a.box_lo, b.box_lo)
        assert overlap <= 1.0


def test_thinning_keeps_the_first_and_last_tick_labelled():
    plan = m.plan_axis(0.0, 100.0, (0.0, 120.0), target_count=8, font_size=11)
    if plan.thin > 1:
        assert plan.ticks[0].labelled
        assert plan.ticks[-1].labelled
        unlabelled = [t for t in plan.ticks if not t.labelled]
        assert all(t.index % plan.thin for t in unlabelled)


def test_vertical_axis_never_rotates():
    plan = m.plan_axis(0.0, 100.0, (300.0, 0.0), orientation="vertical",
                       target_count=5, font_size=11)
    assert plan.angle == 0.0
    assert plan.anchor == "end"


def test_impossible_track_is_a_ct01_error_not_a_silent_axis():
    plan = m.plan_axis(0.0, 1.0, (0.0, 4.0), target_count=5)
    assert not plan.ok
    assert {f["law"] for f in plan.findings} == {"CT01_label_collision"}


def test_max_rungs_zero_reports_collision_instead_of_coarsening():
    plan = m.plan_axis(0.0, 100.0, (0.0, 60.0), target_count=8,
                       font_size=12, max_rungs=0)
    assert not plan.ok
    assert plan.rung == 0
    assert any(f["law"] == "CT01_label_collision" for f in plan.findings)


def test_max_ticks_gate_forces_a_coarser_step():
    plan = m.plan_axis(0.0, 100.0, (0.0, 800.0), target_count=10,
                       max_ticks=4)
    assert plan.ok
    assert len(plan.ticks) <= 4


def test_snap_moves_marks_but_not_label_positions():
    plain = m.plan_axis(0.0, 1.0, (0.0, 333.0), stroke_width=1)
    snapped = m.plan_axis(0.0, 1.0, (0.0, 333.0), stroke_width=1, snap=True)
    assert [t.position for t in plain.ticks] == [t.position
                                                 for t in snapped.ticks]
    assert [t.mark for t in plain.ticks] != [t.mark for t in snapped.ticks]
    assert all(abs(t.mark - t.position) <= 0.5 + 1e-9
               for t in snapped.ticks)


def test_a3_fires_only_for_an_unsnapped_odd_stroke():
    laws = lambda plan: {a["law"] for a in plan.advisories}
    assert "A3_odd_stroke_unsnapped" in laws(m.plan_axis(0, 1, (0, 300)))
    assert "A3_odd_stroke_unsnapped" not in laws(
        m.plan_axis(0, 1, (0, 300), snap=True))
    assert "A3_odd_stroke_unsnapped" not in laws(
        m.plan_axis(0, 1, (0, 300), stroke_width=2))


def test_a1_reports_overhang_at_a_track_edge():
    plan = m.plan_axis(0.0, 1.0, (0.0, 300.0), anchor="start")
    overhang = [a for a in plan.advisories if a["law"] == "A1_label_overhang"]
    assert overhang
    assert all(a["line"] in (0, len(plan.ticks) - 1) for a in overhang)


def test_a5_census_is_always_present():
    plan = m.plan_axis(0.0, 1.0, (0.0, 300.0))
    census = [a for a in plan.advisories if a["law"] == "A5_axis_census"]
    assert len(census) == 1
    assert "strategy=" in census[0]["detail"]


def test_ct02_never_fires_on_a_valid_plan():
    random.seed(5631)
    for _ in range(120):
        lo = random.uniform(-1e4, 1e4)
        hi = lo + random.uniform(1e-6, 1e6)
        start = random.uniform(-500, 500)
        track = (start, start + random.uniform(20, 1200))
        plan = m.plan_axis(lo, hi, track, target_count=random.randint(2, 9))
        assert not [f for f in plan.findings
                    if f["law"] == "CT02_position_not_linear"]


def test_plan_is_deterministic():
    kwargs = dict(target_count=6, font_size=11, unit=" ms", thousands=True)
    a = m.plan_axis(0.0, 1e6, (48.0, 672.0), **kwargs)
    b = m.plan_axis(0.0, 1e6, (48.0, 672.0), **kwargs)
    assert m.plan_to_dict(a) == m.plan_to_dict(b)


def test_plan_rejects_unusable_input():
    bad = [
        (1.0, 0.0, (0, 100)),                    # inverted
        (1.0, 1.0, (0, 100)),                    # zero width
        (0.0, 1.0, (50, 50)),                    # zero-length track
        (0.0, 1.0, (0, 100, 200)),               # track not a pair
        (0.0, 1.0, "0-100"),                     # track not a sequence
        (float("nan"), 1.0, (0, 100)),
        (0.0, float("inf"), (0, 100)),
        (True, 1.0, (0, 100)),
        (0.0, 1.0, (0, 100), "diagonal"),
        (0.0, 1.0, (0, 100), "horizontal", 5, 0.0),          # font_size 0
        (0.0, 1.0, (0, 100), "horizontal", 5, float("nan")),
        (0.0, 1.0, (0, 100), "horizontal", 5, 10.0, "sideways"),
        (0.0, 1.0, (0, 100), "horizontal", 5, 10.0, "middle", 3),
        (0.0, 1.0, (0, 100), "horizontal", 5, 10.0, "middle", "", False,
         45.0, -1.0),
        (0.0, 1.0, (0, 100), "horizontal", 5, 10.0, "middle", "", False,
         45.0, 1.0, 1.0, False, -1),
        (0.0, 1.0, (0, 100), "horizontal", 5, 10.0, "middle", "", False,
         45.0, 1.0, 1.0, False, 8, 1),
    ]
    for args in bad:
        with pytest.raises(m.TickError):
            m.plan_axis(*args)


# --------------------------------------------------------------------- CLI
def plan_len(payload):
    """Ticks the JSON reports must match the plan the CLI would build."""
    return len(m.plan_axis(payload["domain"][0], payload["domain"][1],
                           tuple(payload["track"]),
                           orientation=payload["orientation"]).ticks)


def test_cli_exit_codes_and_json(capsys):
    assert m.main(["--domain", "0", "1", "--track", "48", "672",
                   "--quiet"]) == 0
    assert "PASS" in capsys.readouterr().out

    assert m.main(["--domain", "0", "1", "--track", "0", "4",
                   "--quiet"]) == 1
    assert "FAIL" in capsys.readouterr().out

    assert m.main(["--domain", "1", "0", "--track", "0", "4"]) == 2
    assert "error:" in capsys.readouterr().err

    assert m.main(["--domain", "0", "100", "--track", "48", "672",
                   "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["schema"] == m.SCHEMA
    assert payload["ok"] is True
    assert len(payload["ticks"]) == plan_len(payload)
    assert all(set(t) == {"index", "value", "label", "position", "mark",
                          "box", "labelled"} for t in payload["ticks"])


def test_error_laws_are_declared_and_only_those_fire():
    assert m.ERROR_LAWS == ("CT01_label_collision", "CT02_position_not_linear")
    plan = m.plan_axis(0.0, 1.0, (0.0, 4.0))
    assert {f["law"] for f in plan.findings} <= set(m.ERROR_LAWS)
    assert {a["law"] for a in plan.advisories} <= set(m.ADVISORY_LAWS)


# -------------------------------------------------- integration with the T1
def _render_svg(plan, path, scale=1.0, font_size=None):
    """Emit the plan as an axis the neighbouring auditor can read back."""
    horizontal = plan.orientation == "horizontal"
    fs = plan.font_size if font_size is None else font_size
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="800" '
             'height="400" viewBox="0 0 800 400">']
    for t in plan.ticks:
        if not t.labelled:
            continue
        pos = t.position * scale
        if horizontal:
            attrs = 'x="%.3f" y="300"' % pos
            rot = ' transform="rotate(%g %.3f 300)"' % (-plan.angle,
                                                       pos) \
                if plan.angle else ""
        else:
            attrs = 'x="60" y="%.3f"' % pos
            rot = ""
        parts.append('<text %s font-size="%g" text-anchor="%s"%s>%s</text>'
                     % (attrs, fs, plan.anchor, rot, t.label))
    parts.append("</svg>")
    path.write_text("\n".join(parts) + "\n", encoding="utf-8")
    return str(path)


def test_the_auditor_really_flags_a_colliding_axis_from_this_renderer(tmp_path):
    """Negative control: without it, "no T1 findings" above proves nothing."""
    auditor = _load_auditor()
    plan = m.plan_axis(0.0, 100.0, (48.0, 672.0), target_count=5)
    assert plan.ok
    squeezed = _render_svg(plan, tmp_path / "squeezed.svg", scale=0.05,
                           font_size=40)
    findings, advisories = auditor.audit_file(squeezed)
    assert [f for f in findings if f["law"] == "T1_tick_overlap"], findings
    # and the auditor must actually have recognised the emitted labels as one
    # axis, otherwise the positive integration test is vacuous
    census = [a for a in advisories if a["law"] == "A2_axis_census"]
    assert census and any("ticks=%d" % plan.labelled_count in a["detail"]
                          for a in census), advisories


def test_emitted_axis_is_never_flagged_t1_by_the_auditor(tmp_path):
    auditor = _load_auditor()
    cases = [
        dict(lo=0.0, hi=1.0, track=(48.0, 672.0)),
        dict(lo=0.0, hi=100.0, track=(40.0, 200.0), font_size=11, unit=" ms"),
        dict(lo=0.0, hi=100.0, track=(0.0, 120.0), target_count=8,
             font_size=11),
        dict(lo=-3.0, hi=7.0, track=(60.0, 700.0), target_count=6),
        dict(lo=0.0, hi=1e6, track=(48.0, 672.0), thousands=True),
    ]
    for i, kwargs in enumerate(cases):
        plan = m.plan_axis(kwargs.pop("lo"), kwargs.pop("hi"),
                           kwargs.pop("track"), **kwargs)
        assert plan.ok, plan.findings
        findings, advisories = auditor.audit_file(_render_svg(
            plan, tmp_path / ("h%d.svg" % i)))
        assert not [f for f in findings if f["law"] == "T1_tick_overlap"], \
            (kwargs, findings)
        # the auditor must have grouped the emitted labels into an axis
        assert [a for a in advisories if a["law"] == "A2_axis_census"], \
            (kwargs, advisories)

    vplan = m.plan_axis(0.0, 100.0, (320.0, 20.0), orientation="vertical",
                        target_count=5, font_size=11)
    assert vplan.ok
    findings, advisories = auditor.audit_file(_render_svg(vplan,
                                                         tmp_path / "v.svg"))
    assert not [f for f in findings if f["law"] == "T1_tick_overlap"]
    assert [a for a in advisories
            if a["law"] == "A2_axis_census" and "vertical" in a["detail"]]


def test_emitted_axis_values_are_monotonic_for_the_auditor(tmp_path):
    auditor = _load_auditor()
    plan = m.plan_axis(0.0, 100.0, (48.0, 672.0), target_count=5)
    findings, _ = auditor.audit_file(_render_svg(plan, tmp_path / "m.svg"))
    assert not [f for f in findings if f["law"] == "M1_non_monotonic_scale"]
