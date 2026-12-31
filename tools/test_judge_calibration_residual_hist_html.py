"""Pins for tools/judge_calibration_residual_hist_html.py -- wave 134.

Every law the card states is asserted here against the real module, and every
number asserted is one the card prints. Fixtures: judge_calibration_residual_
example.csv (13 rows, 11 rendered, a duplicate, an off-scale score, a
non-numeric score) and judge_calibration_residual_empty_example.csv (header
only).
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import judge_calibration_residual_hist_html as jh  # noqa: E402

CSV = str(HERE / "judge_calibration_residual_example.csv")
EMPTY = str(HERE / "judge_calibration_residual_empty_example.csv")
TITLE = "Judge calibration, wave 134"


def opts(**kw):
    base = {"bin_width": Fraction(1), "scale_min": Fraction(1),
            "scale_max": Fraction(5), "disagree_tol": Fraction(1),
            "bias_tol": Fraction(1, 2), "share_tol": Fraction(1, 4)}
    base.update(kw)
    return base


def bundle(**kw):
    text = open(CSV, encoding="utf-8").read()
    return jh.compute(text, CSV, TITLE, opts(**kw))


def page(**kw):
    b = bundle(**kw)
    return jh.render(b["state"], b["env"], TITLE)


def md_label(label: str) -> str:
    return jh.md_cell(label, 24)


@pytest.fixture(scope="module")
def b():
    return bundle()


@pytest.fixture(scope="module")
def env(b):
    return b["env"]


@pytest.fixture(scope="module")
def p(b):
    return jh.render(b["state"], b["env"], TITLE)


# ------------------------------------------------------------------ schema


def test_schema_and_generator():
    assert jh.SCHEMA == "l3-portfolio/judge-calibration-residual-hist/v1"
    assert jh.GENERATOR == "judge_calibration_residual_hist_html"


def test_columns_and_defaults():
    assert jh.REQUIRED_COLS == ("item_id", "human_score", "judge_score")
    assert jh.OPTIONAL_COLS == ("judge_model", "rubric_version", "run_id")
    assert jh.NUM_COLS == ("human_score", "judge_score")
    assert jh.MAX_ROWS == 80
    assert jh.DEFAULT_BIN_WIDTH == 1
    assert (jh.DEFAULT_SCALE_MIN, jh.DEFAULT_SCALE_MAX) == (1, 5)
    assert jh.DEFAULT_DISAGREE_TOL == 1
    assert jh.DEFAULT_BIAS_TOL == Fraction(1, 2)
    assert jh.DEFAULT_SHARE_TOL == Fraction(1, 4)


def test_half_up_display_is_not_bankers():
    assert jh._half_up(Fraction(5, 11) * 100, 1) == "45.5"
    assert jh._half_up(Fraction(1, 8), 1) == "0.1"
    assert jh._half_up(Fraction(3, 8), 1) == "0.4"
    assert jh._half_up(Fraction("0.15"), 1) == "0.2"
    assert jh._half_up(Fraction(-5, 11) * 100, 1) == "-45.5"


def test_fmt_renders_exact_values():
    assert jh._fmt(Fraction(4)) == "4"
    assert jh._fmt(Fraction(-2)) == "-2"
    assert jh._fmt(Fraction(5, 11)) == "0.5"
    assert jh._fmt(None) == jh.EM_DASH


def test_md_cell_escapes_and_truncates():
    assert jh.md_cell("a<b&c", 20) == "a&lt;b&amp;c"
    assert jh.md_cell("abcdef", 4) == "abc\u2026"


def test_frac_parser_rejects_non_numeric():
    assert jh._frac("3.5") == Fraction("3.5")
    assert jh._frac("-2") == Fraction(-2)
    assert jh._frac("abc") is None
    assert jh._frac("3,5") is None
    assert jh._frac("") is None


def test_parse_header_laws():
    assert jh.parse_header(["item_id", "human_score", "judge_score"]) == {
        "item_id": 0, "human_score": 1, "judge_score": 2}
    with pytest.raises(KeyError) as exc:
        jh.parse_header(["item_id", "human_score"])
    assert exc.value.args[0] == "missing:judge_score"
    with pytest.raises(KeyError) as exc:
        jh.parse_header(["item_id", "human_score", "judge_score",
                         "judge_score"])
    assert exc.value.args[0] == "duplicate_column:judge_score"
    with pytest.raises(KeyError) as exc:
        jh.parse_header(["item_id", "", "judge_score"])
    assert exc.value.args[0] == "empty_header_cell"


# ------------------------------------------------------------- bin layout


def test_bins_are_zero_anchored_and_data_bounded():
    layout = jh._bin_layout([Fraction(-2), Fraction(-1), Fraction(0),
                             Fraction(1), Fraction(2)], Fraction(1))
    assert layout["start"] == -2
    assert layout["edges"] == [-2, -1, 0, 1, 2]
    assert layout["n_bins"] == 4
    # the topmost bin is closed, so it holds BOTH 1 and 2 -- law 2
    assert layout["counts"] == [1, 1, 1, 2]


def test_boundary_belongs_to_the_upper_bin():
    layout = jh._bin_layout([Fraction(1)], Fraction(1))
    assert layout["start"] == 1
    assert layout["edges"] == [1, 2]
    assert layout["index"] == [0]
    assert jh._bin_label(layout, 0) == "[1,2]"


def test_top_bin_is_closed():
    layout = jh._bin_layout([Fraction(-2), Fraction(4)], Fraction(1))
    assert layout["counts"][layout["n_bins"] - 1] == 1
    assert jh._bin_label(layout, layout["n_bins"] - 1).endswith("]")


def test_fractional_bin_width_anchors_on_the_grid():
    layout = jh._bin_layout([Fraction("1.5")], Fraction(1, 2))
    assert layout["start"] == Fraction(3, 2)
    assert layout["n_bins"] == 1
    assert jh._bin_label(layout, 0) == "[1.5,2]"


def test_negative_range_anchors_below_zero():
    layout = jh._bin_layout([Fraction(-3)], Fraction(1))
    assert layout["start"] == -3
    assert layout["counts"] == [1]


def test_median_odd_and_even():
    assert jh._median([Fraction(3), Fraction(1), Fraction(2)]) == 2
    assert jh._median([Fraction(1), Fraction(2), Fraction(3),
                       Fraction(4)]) == Fraction(5, 2)


# ------------------------------------------------------------- fixture laws


def test_fixture_census(env):
    assert env["total_rows"] == 13
    assert env["rendered_count"] == 11
    assert env["structural"] is None
    assert [r["item_id"] for r in env["rows"]] == [
        "it-01", "it-02", "it-03", "it-04", "it-05", "it-06", "it-07",
        "it-08", "it-09", "it-10", "it-11"]


def test_residuals_are_judge_minus_human_exact(env):
    assert [r["residual"] for r in env["rows"]] == [
        Fraction(0), Fraction(1), Fraction(1), Fraction(2), Fraction(-1),
        Fraction(-1), Fraction(2), Fraction(4), Fraction(-1), Fraction(0),
        Fraction(-2)]


def test_bias_median_mae_are_exact(env):
    assert env["bias"] == Fraction(5, 11)
    assert env["median"] == Fraction(0)
    assert env["mae"] == Fraction(15, 11)
    assert jh._fmt(env["bias"]) == "0.5"
    assert jh._half_up(env["bias"] * 100, 1) == "45.5"
    assert jh._fmt(env["mae"]) == "1.4"
    assert jh._half_up(env["mae"] * 100, 1) == "136.4"


def test_mean_and_median_disagree_under_skew(env):
    assert env["bias"] != env["median"]


def test_worst_residual_names_the_item(env):
    assert env["worst"]["item_id"] == "it-08"
    assert env["worst"]["residual"] == 4


def test_disagreements_and_share(env):
    assert [r["item_id"] for r in env["disagreements"]] == [
        "it-04", "it-07", "it-08", "it-11"]
    assert env["share"] == Fraction(4, 11)
    assert jh._half_up(env["share"] * 100, 1) == "36.4"


def test_bins_of_the_fixture(env):
    layout = env["layout"]
    assert layout["n_bins"] == 6
    assert layout["edges"] == [-2, -1, 0, 1, 2, 3, 4]
    assert layout["counts"] == [1, 3, 2, 2, 2, 1]
    assert sum(layout["counts"]) == 11
    assert [jh._bin_label(layout, i) for i in range(6)] == [
        "[-2,-1)", "[-1,0)", "[0,1)", "[1,2)", "[2,3)", "[3,4]"]


def test_every_row_carries_its_bin(env):
    assert [r["bin"] for r in env["rows"]] == [2, 3, 3, 4, 1, 1, 4, 5, 1, 2, 0]


def test_findings_are_sorted_by_row_then_kind(env):
    assert [(f["row"], f["kind"]) for f in env["findings"]] == [
        (11, "duplicate_item"), (12, "off_scale"), (13, "bad_number")]


def test_duplicate_keeps_the_first_row(env):
    kept = [r for r in env["rows"] if r["item_id"] == "it-10"]
    assert len(kept) == 1
    assert kept[0]["row"] == 10
    assert kept[0]["residual"] == 0


def test_off_scale_row_still_renders(env):
    row = [r for r in env["rows"] if r["item_id"] == "it-11"][0]
    assert row["off_scale"] is True
    assert row["residual"] == -2


def test_bad_number_row_is_skipped(env):
    assert all(r["item_id"] != "it-12" for r in env["rows"])


def test_verdict_is_breach_and_names_both_gates(env):
    verdict, detail = jh._verdict(env)
    assert verdict == "BREACH"
    assert "|bias| 0.5 vs tolerance 0.5: ok" in detail
    assert "disagreement share 36.4% vs tolerance 25.0%: OVER" in detail


def test_rc_of_the_fixture():
    assert jh.rc_of(bundle()["env"]) == 1


def test_both_tolerances_can_be_widened_to_pass():
    wide = bundle(bias_tol=Fraction(1), share_tol=Fraction(1, 2))
    verdict, _ = jh._verdict(wide["env"])
    assert verdict == "PASS"
    assert jh.rc_of(wide["env"]) == 0


def test_zero_disagreement_tolerance_counts_every_nonzero():
    tight = bundle(disagree_tol=Fraction(0))
    assert len(tight["env"]["disagreements"]) == 9
    assert jh._verdict(tight["env"])[0] == "BREACH"


def test_wider_bin_width_collapses_the_histogram():
    wide = bundle(bin_width=Fraction(2))
    layout = wide["env"]["layout"]
    assert layout["n_bins"] == 3
    assert layout["counts"] == [4, 4, 3]
    assert [jh._bin_label(layout, i) for i in range(3)] == [
        "[-2,0)", "[0,2)", "[2,4]"]


# -------------------------------------------------------------------- page


def test_page_is_a_standalone_html_document(p):
    assert p.startswith("<!DOCTYPE html>")
    assert '<html lang="en">' in p
    assert "<style>" in p and "</style>" in p
    assert p.index("<style>") < p.index("<main>")


def test_page_has_exactly_one_inline_svg(p):
    assert p.count("<svg") == 1
    assert p.count("</svg>") == 1
    assert 'role="img"' in p
    assert 'aria-labelledby="jh-t jh-d"' in p
    assert '<title id="jh-t">' in p
    assert '<desc id="jh-d">' in p


def test_one_group_per_bin_with_a_title(p, env):
    assert p.count("<g>") == 6
    assert p.count("</g>") == 6
    for label in ["[-2,-1)", "[-1,0)", "[0,1)", "[1,2)", "[2,3)", "[3,4]"]:
        assert md_label(label) in p


def test_bar_classes_are_three_state(p):
    assert p.count('class="jh-bar-ok"') == 2
    assert p.count('class="jh-bar-mix"') == 2
    assert p.count('class="jh-bar-over"') == 2


def test_per_bar_title_states_range_count_and_tolerance(p):
    assert "[-2,-1): 1 item(s)" in p
    assert "straddles the \u00b11 disagreement tolerance" in p
    assert "inside the \u00b11 disagreement tolerance" in p
    assert "outside the \u00b11 disagreement tolerance" in p


def test_zero_line_is_drawn(p):
    assert 'class="jh-zero"' in p
    # geometry pin: the [0,1) bar starts at x=371, so the zero line sits at
    # the midpoint of the 8px gap to its left
    assert 'x1="367"' in p


def test_desc_and_caption_name_all_three_bar_states(p):
    assert "blue = entirely inside it" in p
    assert "violet = straddles the boundary" in p
    assert "rose = entirely outside it" in p
    assert "blue = inside the disagreement tolerance" in p
    assert "violet = straddles it" in p
    assert "rose = outside it" in p


def test_counts_and_labels_are_in_the_svg(p):
    assert 'class="jh-count"' in p
    assert 'class="jh-lbl"' in p
    assert "count (max 3)" in p


def test_table_carries_the_same_numbers(p, env):
    assert "<table>" in p and "</table>" in p
    assert "<caption>" in p
    for count in env["layout"]["counts"]:
        share = jh._half_up(Fraction(count, 11) * 100)
        assert f"<td>{count}</td><td>{share}%</td>" in p
    assert p.count("<tbody>") == 1


def test_table_states_tolerance_per_bin(p):
    assert p.count("inside \u00b11") == 2
    assert p.count("straddles \u00b11") == 2
    assert p.count("outside \u00b11") == 2


def test_stats_block_reports_bias_median_mae_and_scope(p):
    assert 'class="jh-stats"' in p
    for needle in ["bias (mean residual)", "median residual",
                   "MAE (mean |residual|)", "0.5", "1.4",
                   "disagreements (|residual| &gt; 1)", "4 of 11 (36.4%)",
                   "largest |residual|", "it-08", "bin width",
                   "anchored at zero"]:
        assert needle in p, needle


def test_findings_section(p):
    assert '<section class="jh-findings">' in p
    assert p.count("<li>row ") == 3
    for kind in ["duplicate_item", "off_scale", "bad_number"]:
        assert f"<code>{kind}</code>" in p


def test_provenance_columns_are_disclosed(p):
    assert "Provenance columns present:" in p
    for col in ["judge_model", "rubric_version", "run_id"]:
        assert f"<code>{col}</code>" in p
    assert "Absent: <em>none</em>" in p


def test_scope_and_laws_note_is_present(p):
    assert "not inter-annotator agreement among humans" in p
    assert "judge_score - human_score" in p
    assert "POSITIVE means the judge scored HIGHER" in p
    assert "HALF-UP" in p
    assert "no clock, no randomness, no JavaScript, no CDN" in p
    assert jh.GENERATOR in p


def test_no_javascript_no_cdn_no_clock(p):
    assert "<script" not in p
    assert "src=" not in p
    assert "cdn." not in p
    for word in ["Generated", "generated", " today", " now", "UTC "]:
        assert word not in p, word


def test_no_raw_fraction_leaks_into_the_page(p):
    assert "Fraction(" not in p
    assert "0.4545454" not in p


def test_badge_matches_the_verdict(p):
    assert 'class="ls-badge ls-badge-breach"' in p
    assert ">BREACH<" in p


# ------------------------------------------------------------------- empty


def test_empty_fixture_is_structurally_valid():
    text = open(EMPTY, encoding="utf-8").read()
    b = jh.compute(text, EMPTY, TITLE, opts())
    env = b["env"]
    assert env["structural"] is None
    assert env["rendered_count"] == 0
    assert env["layout"] is None
    verdict, detail = jh._verdict(env)
    assert verdict == "PASS"
    assert detail == "no residuals to calibrate; the header is valid"
    assert jh.rc_of(env) == 0


def test_empty_page_says_so_and_draws_no_bars():
    text = open(EMPTY, encoding="utf-8").read()
    b = jh.compute(text, EMPTY, TITLE, opts())
    p = jh.render(b["state"], b["env"], TITLE)
    assert "no measured residuals" in p
    assert "<rect" not in p
    assert 'class="ls-badge ls-badge-pass"' in p
    assert '<td colspan="4">' in p


# -------------------------------------------------------------- structural


STRUCTURAL = [
    ("item_id,human_score", "missing:judge_score"),
    ("item_id,human_score,judge_score,judge_score",
     "duplicate_column:judge_score"),
    ("item_id,,judge_score", "empty_header_cell"),
]


@pytest.mark.parametrize("header,expected", STRUCTURAL)
def test_structural_headers(header, expected):
    b = jh.compute(header + "\na,1,2\n", "x.csv", TITLE, opts())
    assert b["env"]["structural"] == expected
    assert jh.rc_of(b["env"]) == 2
    p = jh.render(b["state"], b["env"], TITLE)
    assert "STRUCTURAL" in p
    assert jh.json_payload(b["env"], TITLE)["verdict"] == "STRUCTURAL"


def test_unknown_column_is_ignored_not_fatal():
    b = jh.compute("item_id,human_score,judge_score,notes\na,1,2,hi\n",
                   "x.csv", TITLE, opts())
    assert b["env"]["structural"] is None
    assert b["env"]["ignored_columns"] == ["notes"]
    assert b["env"]["rendered_count"] == 1


def test_too_many_rows_is_structural():
    text = "item_id,human_score,judge_score\n" + \
        "".join(f"i{n},3,4\n" for n in range(81))
    b = jh.compute(text, "x.csv", TITLE, opts())
    assert b["env"]["structural"] == "row_count"
    assert jh.rc_of(b["env"]) == 2


def test_eighty_rows_is_fine():
    text = "item_id,human_score,judge_score\n" + \
        "".join(f"i{n},3,4\n" for n in range(80))
    b = jh.compute(text, "x.csv", TITLE, opts())
    assert b["env"]["structural"] is None
    assert b["env"]["rendered_count"] == 80


@pytest.mark.parametrize("kw,expected", [
    ({"bin_width": Fraction(0)}, "bad_bin_width"),
    ({"bin_width": Fraction(-1)}, "bad_bin_width"),
    ({"scale_min": Fraction(5), "scale_max": Fraction(1)}, "bad_scale"),
    ({"share_tol": Fraction(3, 2)}, "bad_tolerance"),
    ({"bias_tol": Fraction(-1)}, "bad_tolerance"),
])
def test_structural_options(kw, expected):
    b = bundle(**kw)
    assert b["env"]["structural"] == expected
    assert jh.rc_of(b["env"]) == 2


def test_empty_file_is_structural():
    b = jh.compute("", "x.csv", TITLE, opts())
    assert b["env"]["structural"] == "empty_file"
    assert jh.rc_of(b["env"]) == 2


def test_short_row_does_not_crash():
    b = jh.compute("item_id,human_score,judge_score\na,1\n", "x.csv", TITLE,
                   opts())
    assert b["env"]["structural"] is None
    assert [f["kind"] for f in b["env"]["findings"]] == ["bad_number"]
    assert b["env"]["rendered_count"] == 0


def test_missing_item_id_is_a_finding_and_still_renders():
    b = jh.compute("item_id,human_score,judge_score\n,3,4\n,3,4\n", "x.csv",
                   TITLE, opts())
    env = b["env"]
    assert env["rendered_count"] == 2
    assert [(f["row"], f["kind"]) for f in env["findings"]] == [
        (1, "bad_item_id"), (2, "bad_item_id")]
    assert jh.rc_of(env) == 1


def test_scale_widened_from_the_cli_clears_off_scale():
    b = bundle(scale_min=Fraction(0), scale_max=Fraction(9))
    kinds = {f["kind"] for f in b["env"]["findings"]}
    assert "off_scale" not in kinds
    assert b["env"]["rendered_count"] == 11


# -------------------------------------------------------------------- json


def test_json_payload_shape(b):
    payload = jh.json_payload(b["env"], TITLE)
    assert payload["schema"] == jh.SCHEMA
    assert payload["generator"] == jh.GENERATOR
    assert payload["title"] == TITLE
    assert payload["verdict"] == "BREACH"
    assert payload["structural"] is None
    assert payload["rendered_count"] == 11
    assert payload["bias"] == pytest.approx(5 / 11)
    assert payload["median_residual"] == 0.0
    assert payload["mae"] == pytest.approx(15 / 11)
    assert payload["disagreement_count"] == 4
    assert payload["disagreement_share_pct"] == pytest.approx(400 / 11)
    assert payload["share_tol"] == 0.25
    assert payload["worst"]["item_id"] == "it-08"
    assert payload["worst"]["residual"] == 4.0
    assert len(payload["bins"]) == 6
    assert payload["bins"][5]["closed"] is True
    assert payload["bins"][0]["closed"] is False
    assert payload["bins"][0]["label"] == "[-2,-1)"
    assert sum(bin["count"] for bin in payload["bins"]) == 11
    assert len(payload["rows"]) == 11
    assert payload["rows"][0]["residual"] == 0.0
    assert json.dumps(payload)


def test_json_is_sorted_and_stable(b):
    a = json.dumps(jh.json_payload(b["env"], TITLE), sort_keys=True)
    c = json.dumps(jh.json_payload(b["env"], TITLE), sort_keys=True)
    assert a == c


# --------------------------------------------------------------------- cli


def run_cli(*args):
    return subprocess.run(
        [sys.executable,
         str(HERE / "judge_calibration_residual_hist_html.py"), *args],
        capture_output=True, text=True)


def test_cli_rc_and_report():
    proc = run_cli(CSV, "--report", "--title", TITLE)
    assert proc.returncode == 1
    assert "rc=1 verdict=BREACH" in proc.stderr
    assert "bins=6" in proc.stderr
    assert "max_count=3" in proc.stderr
    assert proc.stdout.startswith("<!DOCTYPE html>")


def test_cli_rc_zero_on_the_empty_fixture():
    proc = run_cli(EMPTY, "--report")
    assert proc.returncode == 0
    assert "verdict=PASS" in proc.stderr


def test_cli_out_and_format_json(tmp_path):
    out = tmp_path / "nested" / "card.json"
    proc = run_cli(CSV, "--format", "json", "--out", str(out),
                   "--title", TITLE)
    assert proc.returncode == 1
    assert out.exists()
    payload = json.loads(out.read_text())
    assert payload["verdict"] == "BREACH"
    assert proc.stdout.strip() == out.read_text().strip()


def test_cli_format_both_emits_page_then_json(tmp_path):
    out = tmp_path / "card.txt"
    run_cli(CSV, "--format", "both", "--out", str(out), "--title", TITLE)
    body = out.read_text()
    assert body.startswith("<!DOCTYPE html>")
    tail = body[body.index("</html>") + len("</html>"):]
    assert json.loads(tail.strip())["verdict"] == "BREACH"


def test_cli_matches_the_library_on_the_same_title():
    proc = run_cli(CSV, "--title", TITLE)
    assert proc.stdout == page()


def test_empty_bin_still_renders():
    """Law 3: a gap in the distribution is visible, never hidden."""
    text = "item_id,human_score,judge_score\na,1,1\nb,1,4\n"
    b = jh.compute(text, "x.csv", TITLE, opts())
    env = b["env"]
    assert env["layout"]["counts"] == [1, 0, 1]
    p = jh.render(b["state"], env, TITLE)
    assert p.count("<g>") == 3
    assert 'height="0.0"' in p
    assert ">0</text>" in p
    assert "<td>0</td><td>0.0%</td>" in p


def test_cli_rejects_a_bad_bin_width():
    proc = run_cli(CSV, "--bin-width", "0")
    assert proc.returncode == 2
    assert "STRUCTURAL" in proc.stdout


def test_cli_missing_file():
    proc = run_cli(str(HERE / "nope.csv"))
    assert proc.returncode == 2
    assert "jh:" in proc.stderr


def test_cli_no_arguments():
    assert run_cli().returncode == 2


def test_cli_options_flow_through():
    proc = run_cli(CSV, "--bin-width", "2", "--disagree-tol", "0",
                   "--bias-tol", "1", "--share-tol", "1", "--report")
    assert proc.returncode == 0
    assert "bins=3" in proc.stderr
    assert "verdict=PASS" in proc.stderr


# ------------------------------------------------------------ determinism


def test_determinism_two_invocations():
    a = page()
    c = page()
    assert a == c
    assert hashlib.md5(a.encode()).hexdigest() == \
        hashlib.md5(c.encode()).hexdigest()


def test_determinism_across_processes(tmp_path):
    one = tmp_path / "a.html"
    two = tmp_path / "b.html"
    run_cli(CSV, "--out", str(one), "--title", TITLE)
    run_cli(CSV, "--out", str(two), "--title", TITLE)
    assert one.read_bytes() == two.read_bytes()


def test_a_changed_option_changes_the_page():
    assert page() != page(bin_width=Fraction(2))


def test_source_and_title_are_embedded(p):
    assert jh.md_cell(CSV, 70) in p
    assert TITLE in p