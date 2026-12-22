"""Pins for tools/rubric_score_disagreement_md.py (wave 125)."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rubric_score_disagreement_md as mod  # noqa: E402

TOOL = Path(__file__).resolve().parent / "rubric_score_disagreement_md.py"

CSV = (
    "item,annotator,score\n"
    "a,ann-a,4\n"
    "a,ann-b,2\n"
    "b,ann-a,3\n"
    "b,ann-b,3\n"
    "c,ann-a,1\n"
    "c,ann-b,4.5\n"
)


def run(text, **kw):
    return mod.build(text, kw.pop("title", "T"), kw.pop("threshold", "1.0"))


# --- header / main failures -------------------------------------------
def test_missing_header_column_raises():
    with pytest.raises(mod.InputError, match="missing column"):
        run("item,annotator\nx,y\n")


def test_empty_input_raises():
    with pytest.raises(mod.InputError, match="empty input"):
        run("\n\n")


def test_bad_threshold_raises():
    with pytest.raises(mod.InputError):
        run(CSV, threshold="abc")


def test_negative_threshold_raises():
    with pytest.raises(mod.InputError, match=">= 0"):
        run(CSV, threshold="-1")


def test_header_column_order_is_free():
    md, env, rc = run("score,item,annotator\n4,a,x\n2,a,y\n")
    assert env["summary"]["n_flagged"] == 1
    assert env["flagged"][0]["item"] == "a"
    assert rc == 0


def test_header_is_case_sensitive():
    with pytest.raises(mod.InputError):
        run("Item,annotator,score\n")


# --- spread + flag law ------------------------------------------------
def test_spread_is_max_minus_min():
    _, env, _ = run(CSV)
    by = {r["item"]: r for r in env["items"]}
    assert by["a"]["spread"] == "2"
    assert by["c"]["spread"] == "3.5"


def test_strict_flag_excludes_equal_threshold():
    # b has spread exactly 1.0 == threshold -> not flagged
    _, env, _ = run("item,annotator,score\nb,x,1\nb,y,2\n")
    assert env["summary"]["n_flagged"] == 0


def test_flag_just_above_threshold():
    _, env, _ = run("item,annotator,score\nb,x,1\nb,y,2.0001\n")
    assert env["summary"]["n_flagged"] == 1


def test_unflagged_item_has_no_severity_band():
    _, env, _ = run(CSV)
    by = {r["item"]: r for r in env["items"]}
    assert by["b"]["severity"] is None
    assert by["b"]["flagged"] is False


def test_agreeing_item_spread_zero_not_flagged():
    _, env, _ = run(CSV)
    by = {r["item"]: r for r in env["items"]}
    assert by["b"]["spread"] == "0"
    assert by["b"]["flagged"] is False


def test_threshold_two_raises_the_bar():
    _, env, _ = run(CSV, threshold="2")
    assert [r["item"] for r in env["flagged"]] == ["c"]


def test_threshold_zero_flags_any_spread():
    _, env, _ = run(CSV, threshold="0")
    assert {r["item"] for r in env["flagged"]} == {"a", "c"}


# --- exact arithmetic -------------------------------------------------
def test_float_noise_cannot_flag_a_one_point_spread():
    # 0.1+0.2 style noise: 1.1 - 0.1 is 1.0000000000000002 in binary float.
    _, env, _ = run("item,annotator,score\nn,x,0.1\nn,y,1.1\n")
    assert env["summary"]["n_flagged"] == 0


def test_exact_spread_above_one_on_decimal_boundary():
    _, env, _ = run("item,annotator,score\nn,x,0.1\nn,y,1.1000001\n")
    assert env["summary"]["n_flagged"] == 1


def test_large_scores_keep_exact_spread():
    _, env, _ = run("item,annotator,score\nn,x,1000000000000.1\n"
                    "n,y,1000000000001.2\n")
    assert env["items"][0]["spread"] == "1.1"
    assert env["summary"]["n_flagged"] == 1


# --- severity bands ---------------------------------------------------
def test_severity_moderate_at_exactly_two():
    _, env, _ = run(CSV)
    by = {r["item"]: r for r in env["items"]}
    assert by["a"]["severity"] == "moderate"


def test_severity_severe_above_two():
    _, env, _ = run(CSV)
    by = {r["item"]: r for r in env["items"]}
    assert by["c"]["severity"] == "severe"


def test_severity_counts_in_summary():
    _, env, _ = run(CSV)
    assert env["summary"]["n_severe"] == 1
    assert env["summary"]["n_moderate"] == 1


# --- ranking ----------------------------------------------------------
def test_ranking_is_spread_descending():
    _, env, _ = run(CSV)
    assert [r["item"] for r in env["flagged"]] == ["c", "a"]


def test_tie_on_spread_sorts_item_ascending():
    text = ("item,annotator,score\nz,x,1\nz,y,4\n"
            "a,x,1\na,y,4\n")
    _, env, _ = run(text)
    assert [r["item"] for r in env["flagged"]] == ["a", "z"]


def test_tie_shares_competition_rank_and_next_skips():
    text = ("item,annotator,score\nz,x,1\nz,y,4\n"
            "a,x,1\na,y,4\nm,x,1\nm,y,5\n")
    _, env, _ = run(text)
    ranks = {r["item"]: r["rank"] for r in env["flagged"]}
    assert ranks == {"m": 1, "a": 2, "z": 2}


def test_ranks_are_contiguous_from_one_without_ties():
    _, env, _ = run(CSV)
    assert [r["rank"] for r in env["flagged"]] == [1, 2]


# --- duplicates / single annotator ------------------------------------
def test_duplicate_annotator_first_score_wins():
    text = "item,annotator,score\na,x,5\na,x,1\na,y,2\n"
    _, env, rc = run(text)
    assert rc == 2
    assert env["items"][0]["spread"] == "3"
    assert [v["kind"] for v in env["violations"]] == ["duplicate"]


def test_duplicate_does_not_change_min_max_from_first_score():
    text = "item,annotator,score\na,x,5\na,x,0\na,y,5\n"
    _, env, _ = run(text)
    assert env["items"][0]["spread"] == "0"


def test_single_annotator_item_excluded_and_reported():
    _, env, rc = run(CSV + "solo,x,3\n")
    solo = next(r for r in env["items"] if r["item"] == "solo")
    assert solo["spread"] is None
    assert solo["flagged"] is False
    assert any(v["kind"] == "single_annotator" for v in env["violations"])
    assert rc == 2


def test_single_annotator_item_absent_from_flagged_table():
    _, env, _ = run(CSV + "solo,x,3\n")
    assert "solo" not in [r["item"] for r in env["flagged"]]


def test_scored_count_excludes_single_annotator_items():
    _, env, _ = run(CSV + "solo,x,3\n")
    assert env["summary"]["n_items"] == 4
    assert env["summary"]["n_scored"] == 3


# --- malformed rows ---------------------------------------------------
def test_bad_score_is_a_violation_not_a_crash():
    text = "item,annotator,score\na,x,abc\na,y,2\n"
    _, env, rc = run(text)
    assert rc == 2
    assert env["violations"][0]["kind"] == "bad_score"
    assert env["summary"]["n_flagged"] == 0


@pytest.mark.parametrize("bad", ["", "nan", "inf", "-inf", "sNaN", "four"])
def test_non_finite_or_blank_scores_rejected(bad):
    text = f"item,annotator,score\na,x,{bad}\na,y,2\n"
    _, env, _ = run(text)
    assert any(v["kind"] == "bad_score" for v in env["violations"])


def test_huge_exponent_score_is_finite_and_parses_exactly():
    text = "item,annotator,score\na,x,1e400\na,y,1e400\n"
    _, env, rc = run(text)
    assert rc == 0
    assert env["items"][0]["spread"] == "0"


def test_negative_score_is_accepted_as_a_number():
    text = "item,annotator,score\na,x,-2\na,y,2\n"
    _, env, rc = run(text)
    assert rc == 0
    assert env["items"][0]["spread"] == "4"


def test_short_row_is_a_bad_row_violation():
    text = "item,annotator,score\na,x\n"
    _, env, rc = run(text)
    assert rc == 2
    assert env["violations"][0]["kind"] == "bad_row"


def test_blank_item_is_a_bad_row_violation():
    text = "item,annotator,score\n,x,1\n,y,2\n"
    _, env, _ = run(text)
    assert env["violations"][0]["detail"] == "blank item"


def test_blank_annotator_is_a_bad_row_violation():
    text = "item,annotator,score\na,,1\na,y,2\n"
    _, env, _ = run(text)
    assert env["violations"][0]["detail"] == "blank annotator"


def test_blank_lines_are_skipped():
    text = "item,annotator,score\n\na,x,1\n\n\na,y,4\n"
    _, env, rc = run(text)
    assert rc == 0
    assert env["summary"]["n_flagged"] == 1


def test_whitespace_around_cells_is_stripped():
    text = "item,annotator,score\n  a  ,  x  ,  1  \n a , y , 4 \n"
    _, env, _ = run(text)
    assert env["items"][0]["item"] == "a"
    assert env["items"][0]["spread"] == "3"


def test_violations_sorted_by_kind_item_detail():
    text = ("item,annotator,score\nz,,1\n"
            "a,,1\na,x,abc\na,y,1\n")
    _, env, _ = run(text)
    keys = [(v["kind"], v["item"], v["detail"])
            for v in env["violations"]]
    assert keys == sorted(keys)


def test_violations_never_block_the_queue():
    text = ("item,annotator,score\n"
            "a,x,1\na,y,5\nb,x,1\nb,x,2\nb,y,1\n")
    _, env, rc = run(text)
    assert rc == 2
    assert env["summary"]["n_flagged"] == 1


# --- number formatting ------------------------------------------------
def test_trailing_zeros_stripped():
    text = "item,annotator,score\na,x,2.50\na,y,4.50\n"
    _, env, _ = run(text)
    assert env["items"][0]["spread"] == "2"
    assert env["items"][0]["min"] == "2.5"


def test_integer_valued_score_prints_without_point():
    text = "item,annotator,score\na,x,3.0\na,y,5\n"
    _, env, _ = run(text)
    assert env["items"][0]["min"] == "3"


def test_negative_zero_normalizes():
    text = "item,annotator,score\na,x,-0.0\na,y,3\n"
    _, env, _ = run(text)
    assert env["items"][0]["min"] == "0"


def test_scientific_notation_cell_parses_exactly():
    text = "item,annotator,score\na,x,1e1\na,y,1.2e1\n"
    _, env, _ = run(text)
    assert env["items"][0]["spread"] == "2"


# --- markdown rendering -----------------------------------------------
def test_md_has_title_and_summary_bullets():
    md, _, _ = run(CSV, title="Wave 125")
    assert md.startswith("# Wave 125 Rubric Score Disagreement\n")
    assert "- Items: 3" in md
    assert "Threshold: spread > 1" in md


def test_md_table_header_is_exact():
    md, _, _ = run(CSV)
    assert ("| Rank | Item | Spread | Severity | Min | Max | Annotators "
            "| Scores |") in md


def test_md_rows_are_ranked_by_spread():
    md, _, _ = run(CSV)
    body = [ln for ln in md.splitlines()
            if ln.startswith("| ") and "Rank" not in ln and "---" not in ln]
    assert body[0].split("|")[2].strip() == "c"
    assert body[1].split("|")[2].strip() == "a"


def test_severe_is_bolded_in_the_table():
    md, _, _ = run(CSV)
    assert "**severe**" in md
    assert "| moderate |" in md


def test_scores_cell_lists_pairs_sorted_by_annotator():
    md, _, _ = run(CSV)
    assert "ann-a=1, ann-b=4.5" in md


def test_pipe_in_item_name_is_escaped():
    md, _, _ = run("item,annotator,score\na|b,x,1\na|b,y,4\n")
    assert "a\\|b" in md
    assert "| a|b |" not in md


def test_empty_queue_renders_a_sentence_not_a_table():
    md, _, _ = run("item,annotator,score\na,x,3\na,y,3\n")
    assert "_No item exceeds the spread threshold._" in md
    assert "| Rank |" not in md


def test_violations_section_present_only_when_needed():
    clean, _, _ = run(CSV)
    dirty, _, _ = run(CSV + "solo,x,1\n")
    assert "## Violations" not in clean
    assert "## Violations" in dirty


def test_no_wall_clock_by_default():
    md, _, _ = run(CSV)
    assert "Generated:" not in md
    assert mod.GENERATOR_LINE in md


def test_md_ends_with_single_newline():
    md, _, _ = run(CSV)
    assert md.endswith("\n") and not md.endswith("\n\n")


# --- determinism ------------------------------------------------------
def test_two_builds_are_byte_identical():
    assert run(CSV)[0] == run(CSV)[0]


def test_envelope_is_json_serializable():
    _, env, _ = run(CSV)
    assert json.loads(json.dumps(env))["schema"] == mod.SCHEMA


def test_envelope_schema_string():
    _, env, _ = run(CSV)
    assert env["schema"] == "l3-portfolio/rubric-score-disagreement-md/v1"


def test_envelope_flagged_and_items_are_both_present():
    _, env, _ = run(CSV)
    assert len(env["items"]) == 3
    assert len(env["flagged"]) == 2


def test_envelope_scores_are_strings_not_decimals():
    _, env, _ = run(CSV)
    assert all(isinstance(v, str)
               for v in env["flagged"][0]["scores"].values())


# --- CLI --------------------------------------------------------------
def test_cli_writes_md_and_returns_zero(tmp_path):
    out = tmp_path / "d.md"
    p = subprocess.run([sys.executable, str(TOOL), str(EXAMPLE), "--out",
                        str(out)], capture_output=True, text=True)
    assert p.returncode == 0, p.stderr
    assert "Rubric Score Disagreement" in out.read_text()


def test_cli_json_flag_emits_envelope(tmp_path):
    p = subprocess.run([sys.executable, str(TOOL), str(EXAMPLE), "--out",
                        str(tmp_path / "d.md"), "--json"],
                       capture_output=True, text=True)
    assert json.loads(p.stdout)["schema"] == mod.SCHEMA


def test_cli_date_inserts_generated_line(tmp_path):
    out = tmp_path / "d.md"
    subprocess.run([sys.executable, str(TOOL), str(EXAMPLE), "--out",
                    str(out), "--date", "2026-12-21"], check=True,
                   capture_output=True)
    assert "- Generated: 2026-12-21" in out.read_text()


def test_cli_missing_file_returns_one(tmp_path):
    p = subprocess.run([sys.executable, str(TOOL),
                        str(tmp_path / "nope.csv"), "--out",
                        str(tmp_path / "d.md")],
                       capture_output=True, text=True)
    assert p.returncode == 1
    assert "error:" in p.stderr


def test_cli_violations_return_two(tmp_path):
    src = tmp_path / "bad.csv"
    src.write_text("item,annotator,score\na,x,abc\n", encoding="utf-8")
    p = subprocess.run([sys.executable, str(TOOL), str(src), "--out",
                        str(tmp_path / "d.md")], capture_output=True,
                       text=True)
    assert p.returncode == 2
    assert "bad_score" in p.stderr


def test_cli_bad_header_returns_one(tmp_path):
    src = tmp_path / "bad.csv"
    src.write_text("item,annotator\n", encoding="utf-8")
    p = subprocess.run([sys.executable, str(TOOL), str(src), "--out",
                        str(tmp_path / "d.md")], capture_output=True,
                       text=True)
    assert p.returncode == 1


def test_cli_creates_the_output_directory(tmp_path):
    out = tmp_path / "deep" / "nested" / "d.md"
    subprocess.run([sys.executable, str(TOOL), str(EXAMPLE), "--out",
                    str(out)], check=True, capture_output=True)
    assert out.exists()


EXAMPLE = (Path(__file__).resolve().parent
           / "rubric_score_disagreement_example.csv")


def test_example_fixture_has_both_bands():
    _, env, _ = run(EXAMPLE.read_text(encoding="utf-8"))
    assert env["summary"]["n_severe"] >= 1
    assert env["summary"]["n_moderate"] >= 1


def test_example_fixture_covers_every_law():
    _, env, rc = run(EXAMPLE.read_text(encoding="utf-8"))
    assert rc == 0
    assert env["summary"]["n_flagged"] == 4
