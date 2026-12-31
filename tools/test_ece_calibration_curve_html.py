#!/usr/bin/env python3
"""Pins for ece_calibration_curve_html.py (wave 123).

Each test pins a behaviour a consumer can observe: a statistic, a rendered
byte, an exit code or a diagnostic token. Nothing here pins the shape of an
internal call or the wording of a comment.
"""
from __future__ import annotations

import json
import math
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ece_calibration_curve_html as ec  # noqa: E402

TOOL = Path(__file__).resolve().parent / "ece_calibration_curve_html.py"
EXAMPLE = Path(__file__).resolve().parent / "ece_calibration_curve_example.csv"
RUN_DIR = Path(__file__).resolve().parent.parent / "runs" / "ece-calibration-curve"
HEAD = "item,confidence,correct\n"


def write_csv(tmp_path: Path, rows: str, header: str = HEAD) -> Path:
    path = tmp_path / "in.csv"
    path.write_text(header + rows, encoding="utf-8")
    return path


def run(csv_path: Path, *extra: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(TOOL), str(csv_path), *extra],
        capture_output=True, text=True, check=False)


def envelope(csv_path: Path, *extra: str) -> dict:
    proc = run(csv_path, "--json", *extra)
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout)


# --- contract -----------------------------------------------------------------

def test_example_csv_is_rc0_and_matches_the_committed_artefact():
    proc = run(EXAMPLE, "--out", str(RUN_DIR / "calibration.html"),
               "--results", str(RUN_DIR / "results.json"))
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout == ""
    assert (RUN_DIR / "calibration.html").read_text(encoding="utf-8") == \
        run(EXAMPLE).stdout


def test_check_mode_accepts_the_committed_artefact_and_rejects_drift(tmp_path):
    ok = run(EXAMPLE, "--check", str(RUN_DIR / "calibration.html"))
    assert ok.returncode == 0
    assert ok.stderr.startswith("ec:check_ok ")
    stale = tmp_path / "stale.html"
    stale.write_text("<!-- drift -->\n", encoding="utf-8")
    bad = run(EXAMPLE, "--check", str(stale))
    assert bad.returncode == 1
    assert "ec:check_drift" in bad.stderr
    assert bad.stdout == ""


def test_schema_and_prefix_are_the_documented_ones():
    env = envelope(EXAMPLE)
    assert env["schema"] == "l3-portfolio/ece-calibration-curve/v1"
    assert ec.SCHEMA == "l3-portfolio/ece-calibration-curve/v1"
    assert ec.PREFIX == "ec:"
    assert "l3-portfolio/ece-calibration-curve/v1" in run(EXAMPLE).stdout


def test_envelope_carries_laws_and_sources_but_artefact_carries_no_url():
    env = envelope(EXAMPLE)
    assert len(env["laws"]) == 20
    assert len(env["sources"]) >= 5
    assert all(s.startswith("https://") for s in env["sources"])
    page = run(EXAMPLE).stdout
    for banned in ("http://", "https://", "<script", "<link", "src=",
                   "@import", "url(", "xmlns="):
        assert banned not in page, banned


def test_artefact_is_one_self_contained_dark_document():
    page = run(EXAMPLE).stdout
    assert page.startswith("<!DOCTYPE html>\n<html lang=\"en\">")
    assert page.count("<style>") == 1
    assert page.count("<svg") == 1
    assert 'role="img"' in page and "<desc>" in page
    assert "color-scheme: dark" in page


def test_table_twin_has_one_row_per_bin_including_empty(tmp_path):
    csv_path = write_csv(tmp_path, "a,0.05,0\nb,0.06,0\nc,0.95,1\nd,0.96,1\n")
    env = envelope(csv_path)
    page = run(csv_path).stdout
    assert len(env["bin_rows"]) == 10
    assert env["n_nonempty_bins"] == 2
    assert page.count("<tr><td>") == 10
    assert page.count('<td class="empty">empty</td>') == 8


# --- statistics ---------------------------------------------------------------

def test_hand_computed_ece_mce_brier_on_a_two_bin_fixture(tmp_path):
    # bin 0: p=0.1 (acc 0), p=0.3 (acc 1) -> conf 0.2, acc 0.5, gap +0.3
    # bin 1: p=0.7 (acc 1), p=0.9 (acc 0) -> conf 0.8, acc 0.5, gap -0.3
    csv_path = write_csv(tmp_path, "a,0.1,0\nb,0.3,1\nc,0.7,1\nd,0.9,0\n")
    env = envelope(csv_path, "--bins", "2")
    assert env["ece"] == pytest.approx(0.3)
    assert env["mce"] == pytest.approx(0.3)
    assert env["brier"] == pytest.approx((0.01 + 0.49 + 0.09 + 0.81) / 4)
    assert env["direction"] == "calibrated"
    assert env["worst_bin"] == 0
    assert env["n_items"] == 4 and env["n_positive"] == 2


def test_perfectly_calibrated_input_scores_zero_ece(tmp_path):
    # bin 0 ([0,0.5) at 2 bins): 0.1/0.2/0.3/0.4, one correct -> acc 0.25,
    # mean confidence 0.25, gap 0. bin 1: 0.6/0.7/0.8/0.9, three correct ->
    # acc 0.75, mean confidence 0.75, gap 0.
    rows = "a1,0.1,0\na2,0.2,0\na3,0.3,0\na4,0.4,1\n"
    rows += "b1,0.6,1\nb2,0.7,1\nb3,0.8,1\nb4,0.9,0\n"
    env = envelope(write_csv(tmp_path, rows), "--bins", "2", "--sweep", "2")
    assert env["ece"] == 0.0 and env["mce"] == 0.0
    assert env["direction"] == "calibrated"
    assert env["n_nonempty_bins"] == 2
    assert "ece_varies_with_bins" not in env["findings"]


def test_direction_names_under_and_overconfidence(tmp_path):
    under = envelope(write_csv(tmp_path, "a,0.2,1\nb,0.3,1\nc,0.25,1\n"))
    assert under["direction"] == "underconfident"
    over = envelope(write_csv(tmp_path, "a,0.8,0\nb,0.9,0\nc,0.85,0\n"))
    assert over["direction"] == "overconfident"


def test_ece_is_sample_weighted_not_bin_averaged(tmp_path):
    # bin 4: 9 items, gap -0.4. bin 9: 1 item, gap -0.9.
    # sample-weighted (9*0.4 + 1*0.9)/10 = 0.45; an unweighted bin average
    # would report 0.65 and hide the bin that holds 90% of the data.
    rows = "".join(f"a{i},0.4,0\n" for i in range(9)) + "b,0.9,0\n"
    env = envelope(write_csv(tmp_path, rows))
    assert env["ece"] == pytest.approx(0.45)
    assert env["ece"] != pytest.approx(0.65)
    assert env["mce"] == pytest.approx(0.9)
    assert env["worst_bin"] == 9


def test_worst_bin_tie_breaks_to_the_lowest_index(tmp_path):
    # bin 2: 5 items at 0.2, 2 correct -> acc 0.4, gap +0.2.
    # bin 7: 10 items at 0.7, 9 correct -> acc 0.9, gap +0.2.
    rows = "".join(f"a{i},0.2,{1 if i < 2 else 0}\n" for i in range(5))
    rows += "".join(f"b{i},0.7,{1 if i < 9 else 0}\n" for i in range(10))
    env = envelope(write_csv(tmp_path, rows))
    assert env["mce"] == pytest.approx(0.2)
    assert env["bin_rows"][2]["gap"] == pytest.approx(0.2)
    assert env["bin_rows"][7]["gap"] == pytest.approx(0.2)
    assert env["worst_bin"] == 2


def test_brier_is_independent_of_the_bin_count(tmp_path):
    csv_path = write_csv(tmp_path, "a,0.9,0\nb,0.8,1\nc,0.2,0\nd,0.1,1\n")
    values = {envelope(csv_path, "--bins", str(b))["brier"]
              for b in (2, 4, 10, 20)}
    assert len(values) == 1
    assert values.pop() == pytest.approx((0.81 + 0.04 + 0.04 + 0.81) / 4)


def test_ece_mce_bounds_hold_on_the_example():
    env = envelope(EXAMPLE)
    assert 0.0 <= env["ece"] <= env["mce"] <= 1.0
    assert 0.0 <= env["brier"] <= 1.0


# --- binning ------------------------------------------------------------------

def test_bin_index_is_exact_at_the_float_boundary():
    assert ec.bin_index(Fraction("0.57"), 100) == 57
    assert math.floor(float("0.57") * 100) == 56  # the bug this avoids
    assert ec.bin_index(Fraction("0.5"), 10) == 5
    assert ec.bin_index(Fraction("0.49"), 10) == 4


def test_top_bin_absorbs_confidence_one(tmp_path):
    csv_path = write_csv(tmp_path, "a,1,1\nb,0.99,1\nc,0.0,0\nd,0.01,0\n")
    env = envelope(csv_path)
    assert env["bin_rows"][9]["n"] == 2
    assert env["bin_rows"][0]["n"] == 2
    assert env["bin_rows"][9]["range"].endswith("]")


def test_only_the_top_bin_is_closed(tmp_path):
    env = envelope(EXAMPLE)
    assert all(r["range"].endswith(")") for r in env["bin_rows"][:-1])
    assert env["bin_rows"][-1]["range"].endswith("]")


def test_empty_bin_carries_no_statistics_and_no_interval(tmp_path):
    csv_path = write_csv(tmp_path, "a,0.05,0\nb,0.06,0\nc,0.95,1\nd,0.96,1\n")
    empty = envelope(csv_path)["bin_rows"][5]
    assert empty["n"] == 0
    for key in ("mean_confidence", "accuracy", "gap", "wilson_lo",
                "wilson_hi", "interval_covers_diagonal"):
        assert empty[key] is None
    assert empty["band"] == "empty"


# --- Wilson -------------------------------------------------------------------

def test_wilson_matches_the_closed_form_on_known_values():
    lo, hi = ec.wilson(0, 10)
    assert lo == 0.0
    assert hi == pytest.approx(0.2775328, abs=1e-6)
    lo, hi = ec.wilson(10, 10)
    assert hi == 1.0
    assert lo == pytest.approx(0.7224672, abs=1e-6)
    lo, hi = ec.wilson(5, 10)
    assert lo == pytest.approx(0.2365931, abs=1e-6)
    assert hi == pytest.approx(0.7634069, abs=1e-6)


def test_wilson_interval_always_contains_the_observed_accuracy():
    for positives in range(0, 13):
        for n in range(max(positives, 1), 13):
            lo, hi = ec.wilson(positives, n)
            assert 0.0 <= lo <= positives / n <= hi <= 1.0


def test_wilson_interval_shrinks_as_the_bin_grows():
    widths = [ec.wilson(n // 2, n)[1] - ec.wilson(n // 2, n)[0]
              for n in (4, 16, 64, 256)]
    assert widths == sorted(widths, reverse=True)


def test_cover_flag_separates_a_calibrated_bin_from_a_miscalibrated_one(tmp_path):
    # n=1 and n=2 bins are far too small to exclude the diagonal at 95%...
    weak = envelope(write_csv(tmp_path,
                              "a,0.1,0\nb,0.2,0\nc,0.8,1\nd,0.85,1\n"))
    live = [r for r in weak["bin_rows"] if r["n"]]
    assert [r["n"] for r in live] == [1, 1, 2]
    assert all(r["interval_covers_diagonal"] for r in live)
    assert "all_bins_cover_diagonal" in weak["findings"]
    # ...while 40/40 at confidence 0.2 (bin 2, plus one low bin for the
    # curve) is not calibrated at all.
    rows = "low,0.05,0\n" + "".join(f"a{i},0.2,1\n" for i in range(40))
    strong = envelope(write_csv(tmp_path, rows))
    assert strong["bin_rows"][2]["n"] == 40
    assert strong["bin_rows"][2]["interval_covers_diagonal"] is False
    assert "all_bins_cover_diagonal" not in strong["findings"]
    # (1 * 0.05 + 40 * 0.8) / 41
    assert strong["ece"] == pytest.approx(32.05 / 41, abs=1e-6)


# --- sweep --------------------------------------------------------------------

def test_sweep_recomputes_ece_at_every_requested_bin_count(tmp_path):
    # 2 and 4 bins: both low items share a bin (acc 0.5, conf 0.15, gap
    # +0.35) and both high items share one (acc 0.5, conf 0.85, gap -0.35)
    # -> ECE 0.35 at both counts.
    # 8 bins: every item gets its own bin -> gaps 0.9, 0.2, 0.2, 0.9 ->
    # ECE 0.55.
    csv_path = write_csv(tmp_path, "a,0.9,0\nb,0.8,1\nc,0.2,0\nd,0.1,1\n")
    env = envelope(csv_path, "--bins", "2", "--sweep", "4,2,8")
    assert [e["bins"] for e in env["ece_by_bins"]] == [4, 2, 8]
    assert env["ece_by_bins"][1]["ece"] == env["ece"] == pytest.approx(0.35)
    assert env["ece_by_bins"][0]["ece"] == pytest.approx(0.35)
    assert env["ece_by_bins"][2]["ece"] == pytest.approx(0.55)
    assert env["ece_spread"] == pytest.approx(0.2)
    assert "ece_varies_with_bins" in env["findings"]
    # every bin here has n == 1, so no bin can exclude the diagonal
    assert "all_bins_cover_diagonal" in env["findings"]


def test_example_shows_ece_moving_with_the_bin_count():
    env = envelope(EXAMPLE)
    eces = [e["ece"] for e in env["ece_by_bins"]]
    assert eces == sorted(eces)
    # ece_spread is rounded from the exact rationals; the two ends of the
    # sweep are each already rounded, so they may differ by 1e-6.
    assert env["ece_spread"] == pytest.approx(eces[-1] - eces[0], abs=2e-6)
    assert "ece_varies_with_bins" in env["findings"]


def test_sweep_keeps_command_line_order_not_sorted_order(tmp_path):
    csv_path = write_csv(tmp_path, "a,0.9,0\nb,0.8,1\nc,0.2,0\nd,0.1,1\n")
    env = envelope(csv_path, "--sweep", "20,5")
    assert [e["bins"] for e in env["ece_by_bins"]] == [20, 5]
    page = run(csv_path, "--sweep", "20,5").stdout
    assert page.index(">20<") < page.index(">5<")


def test_single_bin_count_sweep_has_zero_spread(tmp_path):
    csv_path = write_csv(tmp_path, "a,0.9,0\nb,0.8,1\nc,0.2,0\nd,0.1,1\n")
    env = envelope(csv_path, "--sweep", "10")
    assert env["ece_spread"] == 0.0
    assert "ece_varies_with_bins" not in env["findings"]


# --- rejections ---------------------------------------------------------------

@pytest.mark.parametrize("rows,token", [
    ("", "ec:item_count"),
    ("a,0.5,1\n", "ec:item_count"),
    ("a,0.5,1\na,0.4,0\n", "ec:duplicate_item"),
    ("a,1.5,1\nb,0.2,0\n", "ec:confidence_out_of_range"),
    ("a,-0.1,1\nb,0.2,0\n", "ec:confidence_out_of_range"),
    ("a,0.5,2\nb,0.2,0\n", "ec:bad_correct"),
    ("a,0.5,true\nb,0.2,0\n", "ec:bad_correct"),
    ("a,0.5,1.0\nb,0.2,0\n", "ec:bad_correct"),
    ("a,high,1\nb,0.2,0\n", "ec:bad_confidence"),
    ("a,nan,1\nb,0.2,0\n", "ec:bad_confidence"),
    ("a,inf,1\nb,0.2,0\n", "ec:bad_confidence"),
    ("a,,1\nb,0.2,0\n", "ec:bad_confidence"),
    ("a,0.5,1\n", "ec:item_count"),
    (",0.5,1\nb,0.2,0\n", "ec:blank_item"),
    ("a,0.5,1\nb,0.2\n", "ec:short_row"),
])
def test_input_violations_exit_1_with_the_named_token(tmp_path, rows, token):
    proc = run(write_csv(tmp_path, rows))
    assert proc.returncode == 1, proc.stderr
    assert token in proc.stderr
    assert proc.stdout == ""


def test_missing_column_is_named(tmp_path):
    proc = run(write_csv(tmp_path, "a,0.5\n", header="item,confidence\n"))
    assert proc.returncode == 1
    assert "ec:header_missing correct" in proc.stderr


def test_duplicate_required_column_is_rejected(tmp_path):
    proc = run(write_csv(tmp_path, "a,0.5,1\n",
                         header="item,confidence,correct,correct\n"))
    assert proc.returncode == 1
    assert "ec:duplicate_column correct" in proc.stderr


def test_header_is_case_insensitive_and_tolerates_extra_columns(tmp_path):
    csv_path = write_csv(tmp_path, "a,0.9,1,note\nb,0.1,0,note\n",
                         header="Item,Confidence,Correct,Note\n")
    env = envelope(csv_path)
    assert env["n_items"] == 2


def test_blank_lines_and_bom_are_tolerated(tmp_path):
    path = tmp_path / "bom.csv"
    path.write_text("\ufeffitem,confidence,correct\n\na,0.9,1\n\nb,0.1,0\n",
                    encoding="utf-8")
    assert envelope(path)["n_items"] == 2


def test_missing_file_is_rc1_not_a_traceback(tmp_path):
    proc = run(tmp_path / "nope.csv")
    assert proc.returncode == 1
    assert proc.stderr.startswith("ec:io ")
    assert "Traceback" not in proc.stderr


@pytest.mark.parametrize("sweep", ["", "1", "0", "x", "5,5", "5,-3", "5,2.5"])
def test_bad_sweep_is_rc1(tmp_path, sweep):
    csv_path = write_csv(tmp_path, "a,0.9,0\nb,0.1,1\n")
    proc = run(csv_path, "--sweep", sweep)
    assert proc.returncode == 1
    assert "ec:bad_sweep" in proc.stderr


def test_bad_primary_bins_is_rc1(tmp_path):
    csv_path = write_csv(tmp_path, "a,0.9,0\nb,0.1,1\n")
    proc = run(csv_path, "--bins", "1")
    assert proc.returncode == 1
    assert "ec:bad_bins" in proc.stderr


def test_single_nonempty_bin_gates_at_rc3(tmp_path):
    csv_path = write_csv(tmp_path, "a,0.91,1\nb,0.92,0\n")
    proc = run(csv_path, "--bins", "10")
    assert proc.returncode == 3
    assert "ec:no_curve 1 non-empty bin(s) at bins=10" in proc.stderr
    assert proc.stdout == ""


def test_rc3_is_recoverable_by_widening_the_bins(tmp_path):
    # 2 bins puts all three items in [0, 0.5): one non-empty bin, no curve.
    # 10 bins splits them into bins 1, 2 and 3: a real curve.
    csv_path = write_csv(tmp_path, "a,0.1,0\nb,0.2,1\nc,0.3,1\n")
    assert run(csv_path, "--bins", "2").returncode == 3
    assert run(csv_path, "--bins", "10").returncode == 0


def test_out_and_results_create_their_parents(tmp_path):
    csv_path = write_csv(tmp_path, "a,0.9,0\nb,0.1,1\n")
    out = tmp_path / "deep" / "er" / "page.html"
    res = tmp_path / "deep" / "er" / "results.json"
    proc = run(csv_path, "--out", str(out), "--results", str(res))
    assert proc.returncode == 0, proc.stderr
    assert out.exists() and res.exists()
    assert json.loads(res.read_text(encoding="utf-8"))["schema"] == ec.SCHEMA


def test_title_reaches_the_document_and_is_escaped(tmp_path):
    csv_path = write_csv(tmp_path, "a,0.9,0\nb,0.1,1\n")
    page = run(csv_path, "--title", "Judge <b>A</b> & B").stdout
    assert "<title>Judge &lt;b&gt;A&lt;/b&gt; &amp; B</title>" in page
    assert "<b>A</b>" not in page


def test_item_names_never_reach_the_document(tmp_path):
    csv_path = write_csv(tmp_path, "secret-item,0.9,0\nb,0.1,1\n")
    assert "secret-item" not in run(csv_path).stdout


# --- accessibility ------------------------------------------------------------

def test_every_text_colour_clears_wcag_aa_on_the_dark_background():
    for colour in (ec.FG, ec.MUTED, ec.UNDER, ec.OVER, ec.EXACT):
        assert ec.contrast_ratio(colour, ec.BG) >= 4.5, colour


def test_band_never_rests_on_colour_alone():
    page = run(EXAMPLE).stdout
    # the band is a word in its own table cell, not only a fill colour
    assert page.count(">underconfident</td>") >= 1
    assert page.count(">overconfident</td>") >= 1
    assert "calibrated (gap = 0)" in page
    assert "underconfident (gap &gt; 0)" in page
    assert "overconfident (gap &lt; 0)" in page


def test_svg_paints_connectors_before_markers():
    page = run(EXAMPLE).stdout
    assert page.index('class="gap ') < page.index('class="pt ')
    assert page.index('class="ci"') < page.index('class="pt ')
    assert page.index('class="diag"') < page.index('class="gap ')


def test_both_axes_are_the_fixed_calibration_square():
    page = run(EXAMPLE).stdout
    for value in ("0", "0.25", "0.5", "0.75", "1"):
        assert f'text-anchor="middle">{value}</text>' in page
        assert f'text-anchor="end">{value}</text>' in page
    assert "mean confidence" in page and "observed accuracy" in page
