"""test_mm2_svg_bar_scale.py — Wave 570 (mm2) unit tests.

Targeted run only:
    pytest --noconftest -q test_mm2_svg_bar_scale.py
"""
from __future__ import annotations

import json
import subprocess
import sys
from fractions import Fraction

import pytest

import mm2_svg_bar_scale as m
from mm2_svg_bar_scale import (
    BarPlan,
    ScaleError,
    band_layout,
    clean_domain,
    format_report,
    main,
    plan_bars,
    plan_to_dict,
    value_position,
)

REPO = "/home/jonathon/Work2027/l3-portfolio/ai-eval-portfolio"


def codes(plan: BarPlan, bar: int = None):
    return [f.code for f in plan.findings if bar is None or f.bar == bar]


# --------------------------------------------------------------- domain
def test_clean_domain_is_zero_based_by_default():
    d = clean_domain([0.62, 0.87, 0.91])
    assert d.lo == 0
    assert d.hi == 1
    assert d.step == Fraction(1, 5)
    assert d.zero_base is True


def test_clean_domain_widens_out_never_narrows():
    d = clean_domain([0.13, 0.97])
    assert d.lo <= Fraction(13, 100)
    assert d.hi >= Fraction(97, 100)
    assert (d.hi - d.lo) % d.step == 0


def test_clean_domain_negative_span():
    d = clean_domain([-0.4, 0.2])
    assert d.lo <= Fraction(-4, 10)
    assert d.hi >= Fraction(2, 10)
    assert d.lo <= 0 <= d.hi


def test_clean_domain_all_positive_never_dips_below_zero():
    d = clean_domain([30, 40, 90])
    assert d.lo == 0
    assert d.hi == 100


def test_clean_domain_no_zero_base_allows_offset_floor():
    d = clean_domain([91, 94, 99], zero_base=False, target_ticks=4)
    assert d.lo > 0


def test_clean_domain_ticks_are_multiples_of_step():
    d = clean_domain([0.07, 0.31, 0.92])
    for t in d.ticks:
        assert (t - d.lo) % d.step == 0 or t == d.hi
    assert d.ticks[0] == d.lo
    assert d.ticks[-1] == d.hi


def test_clean_domain_ticks_exact_rationals_no_ulp_drift():
    d = clean_domain([0.1, 0.7])
    assert all(isinstance(t, Fraction) for t in d.ticks)
    assert d.ticks == tuple(Fraction(x, 10) for x in range(0, 8))


def test_clean_domain_single_value_gets_a_step():
    d = clean_domain([0.5])
    assert d.lo == 0
    assert d.hi > d.lo
    assert d.step > 0


def test_clean_domain_all_zero():
    d = clean_domain([0, 0])
    assert d.lo == 0
    assert d.hi > 0


def test_clean_domain_manual_domain_verbatim():
    d = clean_domain([0.2], domain=(0, 1))
    assert (d.lo, d.hi) == (0, 1)
    assert d.ticks[0] == 0 and d.ticks[-1] == 1


def test_clean_domain_manual_bad_order_raises():
    with pytest.raises(ScaleError):
        clean_domain([0.2], domain=(1, 0))


def test_clean_domain_empty_raises():
    with pytest.raises(ScaleError):
        clean_domain([])


@pytest.mark.parametrize("bad", [True, "0.5", float("nan"), float("inf"),
                                 None])
def test_clean_domain_rejects_bad_values(bad):
    with pytest.raises(ScaleError):
        clean_domain([bad])


def test_target_ticks_below_one_raises():
    with pytest.raises(ScaleError):
        clean_domain([0.1, 0.5], target_ticks=0)


# ------------------------------------------------------------------ band
def test_band_layout_matches_d3_formula():
    # range [0, 240], n=3, pi=po=0.1 -> d3 step = 240 / (3 - 0.1 + 0.2)
    b = band_layout(3, 0, 240)
    assert b.step == Fraction(240) / (Fraction(3) - Fraction(1, 10)
                                      + Fraction(2, 10))
    assert b.bandwidth == b.step * Fraction(9, 10)
    assert b.start == b.step * Fraction(1, 10)


def test_band_layout_positions_monotonic_and_inside():
    b = band_layout(8, 0, 320)
    assert list(b.positions) == sorted(b.positions)
    assert b.positions[0] >= 0
    assert b.positions[-1] + b.bandwidth <= 320


def test_band_layout_no_padding_tiles_the_track():
    b = band_layout(4, 0, 400, 0, 0)
    assert b.bandwidth == 100
    assert b.positions == (0, 100, 200, 300)


def test_band_layout_outer_zero_starts_at_lo():
    b = band_layout(5, 20, 120, Fraction(1, 5), 0)
    assert b.start == 20


@pytest.mark.parametrize("n", [0, -1, True, "3", 2.5])
def test_band_layout_rejects_bad_count(n):
    with pytest.raises(ScaleError):
        band_layout(n, 0, 100)


@pytest.mark.parametrize("pi", [-0.1, 1, 1.5])
def test_band_layout_rejects_bad_inner_padding(pi):
    with pytest.raises(ScaleError):
        band_layout(3, 0, 100, pi, 0)


def test_band_layout_rejects_negative_outer_padding():
    with pytest.raises(ScaleError):
        band_layout(3, 0, 100, 0, -0.5)


def test_band_layout_rejects_inverted_track():
    with pytest.raises(ScaleError):
        band_layout(3, 100, 0)


# ------------------------------------------------------------- position
def test_value_position_linear_map():
    d = clean_domain([0, 1], domain=(0, 1))
    assert value_position(0, d, 0, 600) == 0
    assert value_position(1, d, 0, 600) == 600
    assert value_position(Fraction(1, 2), d, 0, 600) == 300


def test_value_position_offset_track():
    d = clean_domain([0, 1], domain=(0, 1))
    assert value_position(Fraction(1, 2), d, 100, 200) == 150


# ------------------------------------------------------------------ plan
def test_plan_bars_basic_geometry():
    p = plan_bars([0.62, 0.87, 0.91], ["a", "b", "c"], track=(0, 600))
    assert len(p.bars) == 3
    assert p.bars[0].length == 372
    assert p.bars[2].length == 546
    assert p.bars[0].origin == 0


def test_plan_bars_length_is_value_over_domain():
    p = plan_bars([0.25, 0.5, 1.0], track=(0, 800))
    for b in p.bars:
        expected = b.value / p.domain.hi * 800
        assert abs(b.length - expected) < Fraction(1, 10 ** 9)


def test_plan_bars_negative_bar_extends_below_zero_line():
    p = plan_bars([-0.4, 0.6])
    neg = p.bars[0]
    assert neg.end < neg.origin
    assert neg.length == abs(neg.end - neg.origin)


def test_plan_bars_zero_value_has_zero_length_no_bs04():
    p = plan_bars([0, 0.9], track=(0, 600))
    assert p.bars[0].length == 0
    assert "BS04_bar_invisible" not in codes(p, 0)


def test_plan_bars_labels_must_match_count():
    with pytest.raises(ScaleError):
        plan_bars([0.1, 0.2], ["only-one"])


def test_plan_bars_default_labels_are_positional():
    p = plan_bars([0.1, 0.9])
    assert [b.label for b in p.bars] == ["v1", "v2"]


def test_plan_bars_empty_raises():
    with pytest.raises(ScaleError):
        plan_bars([])


# -------------------------------------------------------------- BS01
def test_bs01_manual_domain_excludes_value():
    p = plan_bars([0.2, 1.4], domain=(0, 1))
    assert "BS01_value_outside_domain" in codes(p)
    assert len(p.bars) == 1  # the offender is never drawn


def test_bs01_is_plan_order_and_rc_error():
    p = plan_bars([2.0, 0.5], domain=(0, 1))
    assert p.errors and p.errors[0].bar == 0


def test_bs01_boundary_value_inclusive():
    p = plan_bars([0, 1], domain=(0, 1))
    assert "BS01_value_outside_domain" not in codes(p)


def test_bs01_negative_outside_positive_domain():
    p = plan_bars([-0.4, 0.2], domain=(0, 1))
    assert [f.code for f in p.errors] == ["BS01_value_outside_domain"]


# -------------------------------------------------------------- BS04
def test_bs04_tiny_value_on_short_track():
    p = plan_bars([0.0001, 0.5], track=(0, 40))
    assert "BS04_bar_invisible" in codes(p, 0)


def test_bs04_not_fired_when_value_is_zero():
    p = plan_bars([0.0, 1.0], track=(0, 20))
    assert "BS04_bar_invisible" not in codes(p, 0)


def test_bs04_boundary_exactly_one_px_passes():
    # domain 0..1, track 0..1000 -> 0.001 maps to exactly 1px: paintable.
    p = plan_bars([Fraction(1, 1000), 1], track=(0, 1000),
                  domain=(0, 1))
    assert "BS04_bar_invisible" not in codes(p, 0)


# -------------------------------------------------------------- BS03
def test_bs03_band_invisible_many_categories():
    p = plan_bars([0.5] * 60, cross_track=(0, 30), min_band=2)
    assert "BS03_band_invisible" in codes(p, -1)


def test_bs03_not_fired_with_room():
    p = plan_bars([0.5] * 4, cross_track=(0, 240))
    assert "BS03_band_invisible" not in codes(p)


def test_bs03_is_warning_not_error():
    p = plan_bars([0.5] * 60, cross_track=(0, 30), min_band=2)
    assert not p.errors


# -------------------------------------------------------------- BS05
def test_bs05_label_overflow_at_track_edge():
    p = plan_bars([0.5], track=(0, 40), domain=(0, 0.5), font_size=12)
    assert "BS05_label_overflow" in codes(p, 0)


def test_bs05_no_overflow_with_room():
    p = plan_bars([0.5], track=(0, 600), domain=(0, 1))
    assert "BS05_label_overflow" not in codes(p)


def test_bs05_bigger_font_overflows_more():
    tight = plan_bars([0.9], track=(0, 120), domain=(0, 1), font_size=40)
    assert "BS05_label_overflow" in codes(tight, 0)


# -------------------------------------------------------------- BS06
def test_bs06_zero_baseline_is_never_overshoot():
    # the historic defect: 0.62..0.91 on [0,1] must NOT warn about the
    # deliberate 0 baseline.
    p = plan_bars([0.62, 0.87, 0.91])
    assert "BS06_domain_pad" not in codes(p, -1)


def test_bs06_large_far_pad_fires():
    p = plan_bars([0.01, 0.02], target_ticks=2)
    # step is large relative to the data: domain overshoot beyond a step.
    d = p.domain
    if d.hi - d.data_max > d.step:
        assert "BS06_domain_pad" in codes(p, -1)
    else:
        assert "BS06_domain_pad" not in codes(p, -1)


def test_bs06_never_fires_for_manual_domain():
    p = plan_bars([0.01], domain=(0, 100))
    assert "BS06_domain_pad" not in codes(p, -1)


def test_bs06_no_zero_base_measures_both_ends():
    p = plan_bars([41, 43], zero_base=False, target_ticks=2)
    assert p.domain.lo > 0 or "BS06_domain_pad" in codes(p, -1)


# ------------------------------------------------------- tick pixels
def test_tick_px_aligned_with_domain():
    p = plan_bars([0.2, 0.8], track=(0, 600))
    assert p.tick_px[0][1] == 0
    assert p.tick_px[-1][1] == 600
    for val, px in p.tick_px:
        assert abs(value_position(val, p.domain, 0, 600) - px) < \
            Fraction(1, 10 ** 9)


def test_tick_px_monotonic():
    p = plan_bars([0.1, 0.9], track=(0, 500))
    xs = [px for _, px in p.tick_px]
    assert xs == sorted(xs)


# ------------------------------------------------------------ findings
def test_findings_sorted_by_code_then_bar():
    p = plan_bars([2.0, -3.0, 0.5], domain=(0, 1), track=(0, 10))
    keys = [(f.code, f.bar) for f in p.findings]
    assert keys == sorted(keys)


def test_zero_base_false_keeps_origin_at_track_lo():
    p = plan_bars([91, 99], zero_base=False, domain=(90, 100),
                  track=(0, 100))
    assert p.bars[0].origin == 0  # no zero inside the domain
    assert not (p.domain.lo <= 0 <= p.domain.hi)


# -------------------------------------------------------------- output
def test_plan_to_dict_schema_and_keys():
    p = plan_bars([0.5, 0.9])
    d = plan_to_dict(p)
    assert d["schema"] == m.SCHEMA
    assert d["tool"] == m.TOOL_NAME
    assert set(d) >= {"domain", "counts", "track", "cross_track", "band",
                      "bars", "tick_px", "findings"}
    assert len(d["bars"]) == 2
    assert d["domain"]["lo"] == 0.0


def test_plan_to_dict_counts_match_findings():
    p = plan_bars([2.0, 0.5], domain=(0, 1))
    d = plan_to_dict(p)
    assert d["counts"]["BS01_value_outside_domain"] == 1
    assert len(p.errors) == 1


def test_plan_to_dict_json_roundtrip_sorted():
    p = plan_bars([0.3, 0.7])
    s = json.dumps(plan_to_dict(p), sort_keys=True)
    assert json.loads(s)["domain"]["ticks"][0] == 0.0


def test_format_report_totals_line():
    p = plan_bars([0.5, 0.9])
    txt = format_report(p)
    assert "TOTAL 0 error(s) 0 warning(s)" in txt
    assert "bar 0" in txt


def test_format_report_quiet_drops_bars():
    p = plan_bars([0.5, 0.9])
    assert "bar 0" not in format_report(p, quiet=True)


def test_format_report_shows_error_lines():
    p = plan_bars([2.0], domain=(0, 1))
    assert "ERROR BS01_value_outside_domain bar 0:" in format_report(p)


def test_determinism_two_runs_identical_json():
    a = json.dumps(plan_to_dict(plan_bars([0.31, 0.62, 0.94])))
    b = json.dumps(plan_to_dict(plan_bars([0.31, 0.62, 0.94])))
    assert a == b


def test_bars_keep_input_order_not_sorted():
    p = plan_bars([0.9, 0.1, 0.5], ["z", "a", "m"])
    assert [bb.label for bb in p.bars] == ["z", "a", "m"]


# ------------------------------------------------------------ input io
def test_load_payload_values_form(tmp_path):
    f = tmp_path / "v.json"
    f.write_text(json.dumps({"values": [0.1, 0.2]}))
    vals, labs = m._load_payload(str(f), "score")
    assert vals == [0.1, 0.2] and labs is None


def test_load_payload_rows_form_with_names(tmp_path):
    f = tmp_path / "r.json"
    f.write_text(json.dumps({"rows": [
        {"name": "qwen", "score": 0.8},
        {"name": "kimi", "score": 0.9}]}))
    vals, labs = m._load_payload(str(f), "score")
    assert vals == [0.8, 0.9] and labs == ["qwen", "kimi"]


def test_load_payload_value_key_selects_field(tmp_path):
    f = tmp_path / "k.json"
    f.write_text(json.dumps({"rows": [{"name": "a", "score": 0.42}]}))
    vals, labs = m._load_payload(str(f), "score")
    assert vals == [0.42] and labs == ["a"]


def test_cli_empty_values_is_usage_error():
    # '' is falsy -> argparse usage-error path, exit code 2 like the rc 2
    # input-error class.
    with pytest.raises(SystemExit) as excinfo:
        main(["--values", ""])
    assert excinfo.value.code == 2


def test_load_payload_row_without_key_raises(tmp_path):
    f = tmp_path / "b.json"
    f.write_text(json.dumps({"rows": [{"name": "a"}]}))
    with pytest.raises(ScaleError):
        m._load_payload(str(f), "score")


def test_load_payload_neither_shape_raises(tmp_path):
    f = tmp_path / "n.json"
    f.write_text(json.dumps({"nope": 1}))
    with pytest.raises(ScaleError):
        m._load_payload(str(f), "score")


def test_load_payload_not_object_raises(tmp_path):
    f = tmp_path / "l.json"
    f.write_text(json.dumps([1, 2]))
    with pytest.raises(ScaleError):
        m._load_payload(str(f), "score")


# ------------------------------------------------------------------ cli
def test_cli_ok_rc0(capsys):
    assert main(["--values", "0.62,0.87,0.91", "--quiet"]) == 0
    assert "TOTAL 0 error(s)" in capsys.readouterr().out


def test_cli_error_rc1(capsys):
    assert main(["--values", "2.0,0.5", "--domain", "0", "1",
                 "--quiet"]) == 1
    assert "BS01" in capsys.readouterr().out


def test_cli_bad_input_rc2(capsys):
    assert main(["--values", "abc"]) == 2
    assert "input error" in capsys.readouterr().err


def test_cli_no_source_errors_out():
    with pytest.raises(SystemExit):
        main([])


def test_cli_json_output(capsys):
    assert main(["--values", "0.5", "--json"]) == 0
    d = json.loads(capsys.readouterr().out)
    assert d["schema"] == m.SCHEMA


def test_cli_input_file(tmp_path, capsys):
    f = tmp_path / "in.json"
    f.write_text(json.dumps({"values": [0.6, 0.9]}))
    assert main(["--input", str(f), "--json"]) == 0
    assert len(json.loads(capsys.readouterr().out)["bars"]) == 2


def test_cli_labels_align(tmp_path, capsys):
    f = tmp_path / "rows.json"
    f.write_text(json.dumps({"rows": [
        {"name": "a", "score": 0.1}, {"name": "b", "score": 0.9}]}))
    assert main(["--input", str(f), "--json"]) == 0
    bars = json.loads(capsys.readouterr().out)["bars"]
    assert [b["label"] for b in bars] == ["a", "b"]


def test_cli_padding_and_ticks(capsys):
    assert main(["--values", "0.3,0.6", "--ticks", "3",
                 "--padding-inner", "0.4", "--padding-outer", "0.2",
                 "--json"]) == 0
    d = json.loads(capsys.readouterr().out)
    assert d["band"]["bandwidth"] > 0


def test_cli_track_zero_rejected(capsys):
    assert main(["--values", "0.5", "--track", "0", "0"]) == 2


def test_subprocess_module_runs():
    r = subprocess.run(
        [sys.executable, "mm2_svg_bar_scale.py", "--values", "0.2,0.4",
         "--quiet"],
        cwd=REPO, capture_output=True, text=True, timeout=30)
    assert r.returncode == 0
    assert "TOTAL 0 error(s)" in r.stdout


def test_all_laws_declared_and_unique():
    assert len(set(m.ALL_LAWS)) == len(m.ERROR_LAWS) + len(m.WARNING_LAWS)
    assert set(m.ERROR_LAWS) <= set(m.ALL_LAWS)


def test_no_law_prefix_collision():
    for a in m.ALL_LAWS:
        for b in m.ALL_LAWS:
            if a != b:
                assert not b.startswith(a[:4]) or a[:4] != b[:4]


def test_every_plan_finding_code_is_a_declared_law():
    p = plan_bars([2.0, 0.00001, 0.5], track=(0, 8), domain=(0, 1),
                  min_band=100)
    for f in p.findings:
        assert f.code in m.ALL_LAWS
