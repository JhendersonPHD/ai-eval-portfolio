#!/usr/bin/env python3
"""Pinned suite for pass_rate_trend_sparkline_card_html.py (wave 129)."""
from __future__ import annotations

import json
import re
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pass_rate_trend_sparkline_card_html as M  # noqa: E402

TOOL = (Path(__file__).resolve().parent
        / "pass_rate_trend_sparkline_card_html.py")
FIXTURE = (Path(__file__).resolve().parent
           / "pass_rate_trend_sparkline_card_example.csv")
ART = (M.REPO / "runs" / "pass-rate-trend-sparkline-card"
       / "sparkline_card.html")

HDR = "run,passed,total"


def csv_of(*rows: str) -> str:
    return HDR + "\n" + "".join(r + "\n" for r in rows)


def run_cli(*args):
    return subprocess.run([sys.executable, str(TOOL), *map(str, args)],
                          capture_output=True, text=True)


def env_of(text: str, zoom: bool = False) -> dict:
    return M.analyse(M.parse_csv(text), zoom)


# ------------------------------------------------------------ derived rate
def test_rate_is_derived_never_typed():
    rows = M.parse_csv(csv_of("r1,3,4"))
    assert rows[0]["rate"] == Fraction(3, 4)


def test_no_rate_column_can_be_supplied():
    """The header is closed, so a rate can never disagree with its counts."""
    with pytest.raises(M.InputError):
        M.parse_csv("run,passed,total,rate\nr1,1,2,0.9\n")


def test_total_zero_is_a_violation_not_a_silent_zero():
    """Drawing a run that executed nothing at 0 would fabricate a crash."""
    with pytest.raises(M.InputError) as e:
        M.parse_csv(csv_of("r1,0,0"))
    assert "no pass rate" in str(e.value)


def test_passed_exceeding_total_is_a_violation():
    with pytest.raises(M.InputError) as e:
        M.parse_csv(csv_of("r1,5,4"))
    assert "exceeds total" in str(e.value)


def test_passed_equal_total_is_a_perfect_run():
    assert M.parse_csv(csv_of("r1,4,4"))[0]["rate"] == Fraction(1)


def test_non_ascii_digits_rejected_before_int():
    for bad in ("٣", "²", "1.0", "-1", "+1", "1e3", ""):
        with pytest.raises(M.InputError):
            M.parse_csv(csv_of(f"r1,{bad},4"))


# --------------------------------------------------------------- ordering
def test_run_order_is_input_order_not_sorted():
    rows = M.parse_csv(csv_of("r9,1,2", "r1,1,2", "r5,1,2"))
    assert [r["run"] for r in rows] == ["r9", "r1", "r5"]


def test_duplicate_run_is_a_violation():
    with pytest.raises(M.InputError) as e:
        M.parse_csv(csv_of("r1,1,2", "r1,2,2"))
    assert "duplicate run" in str(e.value)


def test_envelope_preserves_input_order():
    env = env_of(csv_of("r9,1,2", "r1,2,2"))
    assert [r["run"] for r in env["runs"]] == ["r9", "r1"]


# ------------------------------------------------------------- y domain
def test_default_y_domain_is_fixed_zero_to_hundred():
    """Auto-zoom turns a 2-point wobble into a cliff; the default must not."""
    env = env_of(csv_of("r1,179,180", "r2,178,180"))
    assert env["y_domain"] == ["0.0", "100.0"]
    assert env["zoom"] is False


def test_zoom_rescales_to_the_data_range():
    env = env_of(csv_of("r1,179,180", "r2,178,180"), zoom=True)
    assert env["zoom"] is True
    assert env["y_domain"][0] != "0.0"


def test_zoom_card_says_so_in_words():
    doc, _ = M.build(csv_of("r1,179,180", "r2,178,180"), "T", zoom=True)
    assert "Zoomed y axis" in doc
    assert "not comparable to an unzoomed card" in doc


def test_unzoomed_card_does_not_claim_zoom():
    doc, _ = M.build(csv_of("r1,179,180", "r2,178,180"), "T", zoom=False)
    assert "Zoomed y axis" not in doc


def test_zoom_with_identical_rates_still_has_a_span():
    env = env_of(csv_of("r1,9,10", "r2,9,10"), zoom=True)
    lo, hi = (Fraction(v.rstrip("%")) for v in env["y_domain"])
    assert hi > lo


# ----------------------------------------------------------------- delta
def test_delta_is_endpoint_to_endpoint_not_first_minus_min():
    """A suite can dip and recover; first-minus-min would overstate the drop."""
    env = env_of(csv_of("r1,90,100", "r2,50,100", "r3,88,100"))
    assert env["delta_pp"] == "-2.0"          # 88 - 90, not 50 - 90
    assert env["worst"]["run"] == "r2"        # the interior dip
    assert env["delta_is_endpoint_to_endpoint"] is True


def test_worst_run_is_reported_separately_from_delta():
    env = env_of(csv_of("r1,90,100", "r2,50,100", "r3,88,100"))
    assert env["worst"]["rate"] == "50.0"
    assert env["delta_pp"] != "-40.0"


def test_delta_null_for_single_run():
    env = env_of(csv_of("r1,9,10"))
    assert env["delta_pp"] is None


def test_best_run_reported():
    env = env_of(csv_of("r1,90,100", "r2,95,100", "r3,88,100"))
    assert env["best"]["run"] == "r2"


# ------------------------------------------------------------ noise floor
def test_real_decline_when_move_exceeds_twice_sd():
    env = env_of(csv_of("r1,95,100", "r2,94,100", "r3,93,100",
                        "r4,60,100", "r5,58,100"))
    assert env["verdict"] == "real decline"
    assert env["move_is_real"] is True


def test_real_improvement_is_labelled_as_such():
    env = env_of(csv_of("r1,50,100", "r2,51,100", "r3,52,100",
                        "r4,90,100", "r5,91,100"))
    assert env["verdict"] == "real improvement"


def test_within_noise_when_move_is_small():
    env = env_of(csv_of("r1,90,100", "r2,91,100", "r3,89,100",
                        "r4,90,100", "r5,88,100"))
    assert env["verdict"] == "within noise"
    assert env["move_is_real"] is False


def test_sub_one_pp_move_is_never_real():
    """Even with a tiny sd, a 0.5pp move is not a trend."""
    env = env_of(csv_of("r1,900,1000", "r2,901,1000", "r3,899,1000",
                        "r4,895,1000"))
    assert abs(float(env["delta_pp"])) < 1.0
    assert env["move_is_real"] is False


def test_two_runs_give_insufficient_runs_not_a_claim():
    """Two points cannot establish a trend; never emit a confident verdict."""
    env = env_of(csv_of("r1,95,100", "r2,50,100"))
    assert env["verdict"] == "insufficient runs"
    assert env["move_is_real"] is None
    assert env["noise_pp"] is None


def test_single_run_is_insufficient():
    env = env_of(csv_of("r1,95,100"))
    assert env["verdict"] == "insufficient runs"


def test_noise_is_mad_of_successive_differences():
    """rates 1.0, 0.5, 0.0 -> |diffs| 0.5, 0.5 -> median 0.5 * 1.4826."""
    env = env_of(csv_of("r1,100,100", "r2,50,100", "r3,0,100"))
    assert env["noise_pp"] == "74.130000"
    assert env["noise_estimator"] == "median-abs-successive-difference*1.4826"


def test_noise_is_exact_fraction_not_float():
    rates = [Fraction(1), Fraction(1, 2), Fraction(1, 3)]
    assert M._noise(rates) == M._median([Fraction(1, 2), Fraction(1, 6)]) \
        * Fraction(14826, 10000)


def test_median_handles_even_counts_by_averaging_the_middle_pair():
    assert M._median([Fraction(1), Fraction(2), Fraction(3), Fraction(4)]) \
        == Fraction(5, 2)


def test_noise_floor_is_the_measurement_granularity():
    """One pass out of 100 is the smallest move this suite can even observe."""
    env = env_of(csv_of("r1,90,100", "r2,91,100", "r3,89,100"))
    assert env["noise_floor_pp"] == "1.000000"


def test_noise_never_falls_below_the_granularity_floor():
    """MAD's hole: one blip after identical runs gives a median difference
    of 0, which would make every move read as a real trend."""
    env = env_of(csv_of("r1,90,100", "r2,90,100", "r3,90,100", "r4,91,100"))
    assert env["noise_pp"] == "1.000000"
    assert env["verdict"] == "within noise"


def test_trend_does_not_inflate_its_own_noise_floor():
    """The defect this estimator exists to fix: a whole-series sd grows with
    the trend, so a genuine 37 pp collapse would be reported "within noise"."""
    env = env_of(csv_of("r1,95,100", "r2,94,100", "r3,93,100",
                        "r4,60,100", "r5,58,100"))
    assert env["verdict"] == "real decline"
    assert float(env["noise_pp"]) < 5.0


def test_detrended_sd_is_not_used_because_it_vanishes_on_a_drift():
    """A steady drift has zero residual sd, so any wobble would read real."""
    env = env_of(csv_of("r1,90,100", "r2,88,100", "r3,86,100",
                        "r4,84,100", "r5,82,100"))
    assert float(env["noise_pp"]) > 0
    assert env["verdict"] == "real decline"


def test_sawtooth_that_cancels_out_is_not_a_trend():
    env = env_of(csv_of("r1,90,100", "r2,92,100", "r3,90,100",
                        "r4,92,100", "r5,90,100"))
    assert env["delta_pp"] == "0.0"
    assert env["verdict"] == "within noise"


def test_mid_series_blip_is_not_a_trend():
    env = env_of(csv_of("r1,90,100", "r2,91,100", "r3,90,100",
                        "r4,90,100", "r5,90,100"))
    assert env["verdict"] == "within noise"


def test_verdict_vocabulary_is_closed():
    for text in (csv_of("r1,95,100", "r2,50,100"),
                 csv_of("r1,95,100", "r2,94,100", "r3,60,100"),
                 csv_of("r1,90,100", "r2,91,100", "r3,89,100"),
                 csv_of("r1,9,10")):
        assert env_of(text)["verdict"] in {
            "real decline", "real improvement", "within noise",
            "insufficient runs"}


# --------------------------------------------------------------- exact math
def test_rate_display_is_half_up_not_bankers():
    assert M.pct(Fraction(2, 3)) == "66.7"
    assert M.pct(Fraction(1, 8)) == "12.5"
    assert M.pct(Fraction(1, 200)) == "0.5"      # 0.5 -> up
    assert M.pct(Fraction(1, 2)) == "50.0"


def test_rate_uses_exact_fractions():
    rows = M.parse_csv(csv_of("r1,1,3"))
    assert rows[0]["rate"] == Fraction(1, 3)
    assert not isinstance(rows[0]["rate"], float)


def test_round_half_up_exact():
    assert M._round_half_up(Fraction(1, 4), 1) == "0.3"
    assert M._round_half_up(Fraction(0), 1) == "0.0"


# ---------------------------------------------------------------- csv laws
def test_all_violations_reported_with_row_numbers():
    with pytest.raises(M.InputError) as e:
        M.parse_csv(csv_of("r1,1,2", "r1,1,2", "r2,x,2", ",1,2", "r3,5,4"))
    msg = str(e.value)
    for n in ("row 2", "row 3", "row 4", "row 5"):
        assert n in msg, n
    assert "duplicate run" in msg and "blank run" in msg


def test_violations_are_fatal_not_skipped():
    with pytest.raises(M.InputError):
        M.parse_csv(csv_of("r1,1,2", "r2,oops,2"))


def test_header_order_case_space_insensitive():
    rows = M.parse_csv("TOTAL , Passed ,RUN\n2,1,r1\n")
    assert rows[0]["run"] == "r1" and rows[0]["total"] == 2


def test_missing_column_named():
    with pytest.raises(M.InputError) as e:
        M.parse_csv("run,passed\nr1,1\n")
    assert "total" in str(e.value)


def test_extra_column_rejected():
    with pytest.raises(M.InputError) as e:
        M.parse_csv("run,passed,total,suite\nr1,1,2,x\n")
    assert "unexpected" in str(e.value)


def test_wrong_field_count_is_a_violation():
    with pytest.raises(M.InputError) as e:
        M.parse_csv(csv_of("r1,1"))
    assert "expected 3 fields" in str(e.value)


def test_blank_lines_ignored():
    assert len(M.parse_csv(HDR + "\n\nr1,1,2\n\n")) == 1


def test_empty_input_is_an_error():
    with pytest.raises(M.InputError):
        M.parse_csv("")


def test_header_only_csv_is_valid():
    env = env_of(HDR + "\n")
    assert env["n_runs"] == 0 and env["delta_pp"] is None


def test_quoted_field_with_newline_is_one_row():
    rows = M.parse_csv('run,passed,total\n"r\n1",1,2\n')
    assert len(rows) == 1 and rows[0]["run"] == "r\n1"


def test_bom_tolerated(tmp_path):
    f = tmp_path / "in.csv"
    f.write_bytes(csv_of("r1,1,2").encode("utf-8-sig"))
    assert run_cli(f, "--out", tmp_path / "o.html").returncode == 0


# ------------------------------------------------------------------ themes
def test_all_three_themes_present():
    doc, _ = M.build(FIXTURE.read_text(), "T", zoom=False)
    assert "@media (prefers-color-scheme: light)" in doc
    assert "@media print" in doc


def test_light_theme_redefines_the_palette():
    doc, _ = M.build(FIXTURE.read_text(), "T", zoom=False)
    light = doc.split("prefers-color-scheme: light")[1]
    assert M.TOKENS["l_bg"] in light
    assert M.TOKENS["l_text"] in light


def test_print_theme_forces_white_paper_and_black_ink():
    doc, _ = M.build(FIXTURE.read_text(), "T", zoom=False)
    pr = doc.split("@media print")[1]
    assert "#ffffff" in pr
    assert M.TOKENS["p_ink"] in pr


def test_print_theme_avoids_page_break_inside_card():
    doc, _ = M.build(FIXTURE.read_text(), "T", zoom=False)
    assert "break-inside:avoid" in doc.split("@media print")[1]


def test_no_unsubstituted_tokens_leak_into_the_css():
    """CSS is emitted by substitution; a leftover @token@ would be dead."""
    doc, _ = M.build(FIXTURE.read_text(), "T", zoom=False)
    for k in M.TOKENS:
        assert f"@{k}@" not in doc, k


def test_css_is_not_an_fstring_so_braces_are_single():
    doc, _ = M.build(FIXTURE.read_text(), "T", zoom=False)
    css = re.search(r"<style>(.*?)</style>", doc, re.S).group(1)
    assert "{{" not in css and "}}" not in css


# ---------------------------------------------------------------- contrast
def test_contrast_law_passes_for_the_shipped_palette():
    assert M.check_contrast() == []


def test_every_text_pair_clears_4_5_to_1():
    for fg, bg in M.TEXT_PAIRS:
        assert M.contrast(M.TOKENS[fg], M.TOKENS[bg]) >= 4.5, (fg, bg)


def test_every_stroke_pair_clears_3_to_1():
    for fg, bg in M.STROKE_PAIRS:
        assert M.contrast(M.TOKENS[fg], M.TOKENS[bg]) >= 3.0, (fg, bg)


def test_contrast_check_would_catch_a_bad_palette(monkeypatch):
    monkeypatch.setitem(M.TOKENS, "text", "#2a3340")
    monkeypatch.setitem(M.TOKENS, "panel", "#161c26")
    assert M.check_contrast()


def test_tool_refuses_to_emit_a_failing_palette(monkeypatch):
    monkeypatch.setitem(M.TOKENS, "text", "#2a3340")
    with pytest.raises(M.InputError) as e:
        M.build(FIXTURE.read_text(), "T", zoom=False)
    assert "contrast law violated" in str(e.value)


def test_contrast_is_measured_in_both_themes():
    """A dark-safe palette is not automatically light-safe."""
    assert any(fg.startswith("l_") for fg, _ in M.TEXT_PAIRS)
    assert any(fg.startswith("l_") for fg, _ in M.STROKE_PAIRS)


# ------------------------------------------------------------------ render
def test_render_has_no_external_references():
    doc, _ = M.build(FIXTURE.read_text(), "T", zoom=False)
    for bad in ("http", "<script", "<link", "src=", "@import", "url(",
                "xmlns"):
        assert bad not in doc, bad


def test_latest_run_gets_a_ring_and_a_direct_label():
    doc, env = M.build(FIXTURE.read_text(), "T", zoom=False)
    assert "lastring" in doc
    assert f'latest {env["last"]["rate"]}' in doc


def test_worst_run_gets_a_square_and_a_direct_label():
    doc, env = M.build(FIXTURE.read_text(), "T", zoom=False)
    assert 'class="worst"' in doc
    assert f'worst {env["worst"]["rate"]}' in doc


def test_worst_marker_is_skipped_when_worst_is_the_last_run():
    """No double-marking on one point."""
    doc, _ = M.build(csv_of("r1,90,100", "r2,50,100"), "T", zoom=False)
    assert 'class="worst"' not in doc
    assert "lastring" in doc


def test_svg_has_accessible_name_and_title():
    doc, _ = M.build(FIXTURE.read_text(), "T", zoom=False)
    assert 'role="img"' in doc and "aria-label=" in doc
    assert "<title>" in doc


def test_every_point_has_a_tooltip():
    doc, env = M.build(FIXTURE.read_text(), "T", zoom=False)
    svg = re.search(r"<svg.*?</svg>", doc, re.S).group(0)
    assert svg.count("<title>") == env["n_runs"] + 1


def test_table_twin_lists_every_run():
    doc, env = M.build(FIXTURE.read_text(), "T", zoom=False)
    body = doc.split("<tbody>")[1].split("</tbody>")[0]
    assert body.count("<tr>") == env["n_runs"]
    for r in env["runs"]:
        assert r["run"] in body


def test_verdict_sentence_states_the_direction():
    doc, _ = M.build(csv_of("r1,95,100", "r2,94,100", "r3,93,100",
                            "r4,60,100", "r5,58,100"), "T", zoom=False)
    assert "real decline" in doc
    assert "twice the run-to-run noise" in doc


def test_insufficient_runs_explains_why():
    doc, _ = M.build(csv_of("r1,95,100", "r2,50,100"), "T", zoom=False)
    assert "insufficient runs" in doc
    assert "no trend can be claimed from two points" in doc


def test_empty_census_renders_a_sentence():
    doc, _ = M.build(HDR + "\n", "T", zoom=False)
    assert "No runs in the census." in doc


def test_title_is_escaped():
    doc, _ = M.build(csv_of("r1,1,2"), "<script>x</script>", zoom=False)
    assert "<script>x</script>" not in doc
    assert "&lt;script&gt;" in doc


def test_run_label_is_escaped():
    doc, _ = M.build(csv_of("r<b,1,2"), "T", zoom=False)
    assert "r<b" not in doc and "r&lt;b" in doc


def test_no_wall_clock():
    doc, _ = M.build(FIXTURE.read_text(), "T", zoom=False)
    assert not re.search(r"20\d\d-\d\d-\d\d", doc)


def test_single_run_renders_without_a_divide_by_zero():
    doc, _ = M.build(csv_of("r1,9,10"), "T", zoom=False)
    assert "insufficient runs" in doc


# ---------------------------------------------------------------- envelope
def test_envelope_schema():
    _, env = M.build(FIXTURE.read_text(), "T", zoom=False)
    assert env["schema"] == "l3-portfolio/pass-rate-trend-sparkline-card/v1"


def test_envelope_is_json_serialisable():
    _, env = M.build(FIXTURE.read_text(), "T", zoom=False)
    assert json.loads(json.dumps(env))["n_runs"] == env["n_runs"]


def test_envelope_runs_match_the_csv():
    _, env = M.build(FIXTURE.read_text(), "T", zoom=False)
    assert len(env["runs"]) == env["n_runs"]


def test_first_and_last_are_the_endpoints():
    _, env = M.build(csv_of("r1,90,100", "r2,50,100", "r3,88,100"), "T", False)
    assert env["first"]["run"] == "r1" and env["last"]["run"] == "r3"


# ------------------------------------------------------------------- cli/rc
def test_cli_renders_byte_identically(tmp_path):
    out = tmp_path / "c.html"
    r1 = run_cli(FIXTURE, "--out", out)
    a = out.read_bytes()
    r2 = run_cli(FIXTURE, "--out", out)
    assert r1.returncode == 0 and r2.returncode == 0
    assert a == out.read_bytes()


def test_cli_json(tmp_path):
    r = run_cli(FIXTURE, "--out", tmp_path / "c.html", "--json")
    assert r.returncode == 0
    assert json.loads(r.stdout)["schema"].endswith("/v1")


def test_cli_zoom_flag(tmp_path):
    r = run_cli(FIXTURE, "--out", tmp_path / "c.html", "--zoom", "--json")
    assert json.loads(r.stdout)["zoom"] is True


def test_cli_unreadable_is_rc1():
    r = run_cli("/tmp/nope_w129.csv")
    assert r.returncode == 1 and "error:" in r.stderr


def test_cli_bad_row_is_rc1(tmp_path):
    f = tmp_path / "bad.csv"
    f.write_text(csv_of("r1,5,4"))
    r = run_cli(f, "--out", tmp_path / "o.html")
    assert r.returncode == 1 and "row 1" in r.stderr
    assert not (tmp_path / "o.html").exists()


def test_cli_zero_total_is_rc1(tmp_path):
    f = tmp_path / "z.csv"
    f.write_text(csv_of("r1,0,0"))
    assert run_cli(f, "--out", tmp_path / "o.html").returncode == 1


def test_cli_argparse_error_is_rc2():
    assert run_cli().returncode == 2


def test_committed_artifact_matches_fresh_render(tmp_path):
    out = tmp_path / "c.html"
    assert run_cli(FIXTURE, "--out", out).returncode == 0
    assert ART.read_bytes() == out.read_bytes()


def test_committed_artifact_has_no_external_references():
    doc = ART.read_text()
    for bad in ("http", "<script", "src=", "url(", "xmlns"):
        assert bad not in doc, bad
