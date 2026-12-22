"""Pins for tools/prompt_cost_accuracy_pareto_md.py (wave 130)."""
from __future__ import annotations

import json
import subprocess
import sys
from decimal import Decimal
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import prompt_cost_accuracy_pareto_md as mod  # noqa: E402

TOOL = Path(__file__).resolve().parent / "prompt_cost_accuracy_pareto_md.py"
EXAMPLE = (Path(__file__).resolve().parent
           / "prompt_cost_accuracy_pareto_example.csv")

CSV = (
    "prompt,cost_usd_per_1k_tokens,accuracy_pct\n"
    "a,0.30,71.5\n"
    "b,0.45,71.5\n"
    "c,0.30,68.0\n"
)


def run(text, title="T", date=None):
    return mod.build(text, title, date)


# --- header / main failures -------------------------------------------
def test_empty_input_raises():
    with pytest.raises(mod.InputError, match="empty input"):
        run("\n\n")


def test_missing_header_column_raises():
    with pytest.raises(mod.InputError, match="missing"):
        run("prompt,cost_usd_per_1k_tokens\na,0.1\n")


def test_extra_header_column_raises():
    with pytest.raises(mod.InputError, match="unexpected"):
        run("prompt,cost_usd_per_1k_tokens,accuracy_pct,notes\n"
            "a,0.1,50,x\n")


def test_header_is_order_case_and_space_insensitive():
    md, env, _ = run(" ACCURACY_PCT , Prompt ,Cost_USD_Per_1K_Tokens\n"
                     "71.5,a,0.30\n")
    assert env["rows"][0]["prompt"] == "a"
    assert env["rows"][0]["accuracy_pct"] == "71.5"


def test_bom_is_tolerated(tmp_path):
    p = tmp_path / "in.csv"
    p.write_bytes(b"\xef\xbb\xbf" + CSV.encode())
    r = subprocess.run([sys.executable, str(TOOL), str(p), "--json"],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout)["n_rows"] == 3


# --- row validation ----------------------------------------------------
def test_short_row_is_violation_and_excluded():
    _, env, viol = run("prompt,cost_usd_per_1k_tokens,accuracy_pct\n"
                       "a,0.1\n")
    assert [v["kind"] for v in viol] == ["bad_row"]
    assert env["n_rows"] == 0


def test_blank_prompt_is_violation():
    _, _, viol = run("prompt,cost_usd_per_1k_tokens,accuracy_pct\n"
                     " ,0.1,50\n")
    assert [v["kind"] for v in viol] == ["blank_prompt"]


@pytest.mark.parametrize("cell", ["", "nan", "inf", "-inf", "abc", "1e"])
def test_bad_cost_is_violation(cell):
    _, _, viol = run("prompt,cost_usd_per_1k_tokens,accuracy_pct\n"
                     f"a,{cell},50\n")
    assert [v["kind"] for v in viol] == ["bad_cost"]


def test_negative_cost_is_violation():
    _, _, viol = run("prompt,cost_usd_per_1k_tokens,accuracy_pct\n"
                     "a,-0.1,50\n")
    assert [v["kind"] for v in viol] == ["negative_cost"]


def test_zero_cost_is_legal():
    _, env, viol = run("prompt,cost_usd_per_1k_tokens,accuracy_pct\n"
                       "a,0,50\n")
    assert viol == []
    assert env["rows"][0]["cost_usd_per_1k_tokens"] == "0"


@pytest.mark.parametrize("acc", ["-0.1", "100.1", "nan", "abc"])
def test_bad_accuracy_is_violation(acc):
    _, _, viol = run("prompt,cost_usd_per_1k_tokens,accuracy_pct\n"
                     f"a,0.1,{acc}\n")
    assert viol and viol[0]["kind"] in ("bad_accuracy",
                                        "accuracy_out_of_range")


@pytest.mark.parametrize("acc", ["0", "100"])
def test_accuracy_bounds_are_inclusive(acc):
    _, env, viol = run("prompt,cost_usd_per_1k_tokens,accuracy_pct\n"
                       f"a,0.1,{acc}\n")
    assert viol == []
    assert env["rows"][0]["accuracy_pct"] == acc


def test_duplicate_prompt_keeps_first_row():
    _, env, viol = run("prompt,cost_usd_per_1k_tokens,accuracy_pct\n"
                       "a,0.1,50\n"
                       "a,0.9,90\n")
    assert [v["kind"] for v in viol] == ["duplicate"]
    assert env["n_rows"] == 1
    assert env["rows"][0]["cost_usd_per_1k_tokens"] == "0.1"


def test_blank_lines_are_skipped():
    _, env, viol = run("prompt,cost_usd_per_1k_tokens,accuracy_pct\n"
                       "\n"
                       "a,0.1,50\n"
                       "\n")
    assert viol == []
    assert env["n_rows"] == 1


def test_violations_are_sorted_and_all_reported():
    _, _, viol = run("prompt,cost_usd_per_1k_tokens,accuracy_pct\n"
                     "a,0.1,101\n"
                     "b,x,50\n"
                     "c,0.1,50,extra\n")
    assert len(viol) == 3
    assert viol == sorted(viol, key=lambda v: (v["kind"], v["row"],
                                               v["detail"]))


def test_violation_row_numbers_are_1based_data_rows():
    _, _, viol = run("prompt,cost_usd_per_1k_tokens,accuracy_pct\n"
                     "a,0.1,50\n"
                     "b,x,50\n")
    assert viol[0]["row"] == 2


# --- dominance law -----------------------------------------------------
def test_cheaper_and_more_accurate_dominates():
    _, env, _ = run(CSV)
    by = {r["prompt"]: r for r in env["rows"]}
    assert by["c"]["on_frontier"] is False
    assert by["c"]["dominator"] == "a"


def test_cheaper_same_accuracy_dominates():
    _, env, _ = run("prompt,cost_usd_per_1k_tokens,accuracy_pct\n"
                    "a,0.30,71.5\n"
                    "b,0.45,71.5\n")
    by = {r["prompt"]: r for r in env["rows"]}
    assert by["b"]["on_frontier"] is False
    assert by["b"]["dominator"] == "a"


def test_same_cost_higher_accuracy_dominates():
    _, env, _ = run("prompt,cost_usd_per_1k_tokens,accuracy_pct\n"
                    "a,0.30,68.0\n"
                    "b,0.30,71.5\n")
    by = {r["prompt"]: r for r in env["rows"]}
    assert by["a"]["on_frontier"] is False
    assert by["a"]["dominator"] == "b"


def test_identical_pair_keeps_both_on_frontier():
    _, env, _ = run("prompt,cost_usd_per_1k_tokens,accuracy_pct\n"
                    "a,0.30,71.5\n"
                    "b,0.30,71.5\n")
    assert env["frontier"] == ["a", "b"]
    assert env["n_dominated"] == 0


def test_tradeoff_rows_both_stay_on_frontier():
    _, env, _ = run("prompt,cost_usd_per_1k_tokens,accuracy_pct\n"
                    "a,0.30,71.5\n"
                    "b,0.45,80.0\n")
    assert env["frontier"] == ["a", "b"]


def test_dominator_is_the_cheapest():
    _, env, _ = run("prompt,cost_usd_per_1k_tokens,accuracy_pct\n"
                    "cheap,0.10,60.0\n"
                    "mid,0.20,70.0\n"
                    "x,0.30,65.0\n")
    by = {r["prompt"]: r for r in env["rows"]}
    assert by["x"]["dominator"] == "mid"  # cheapest dominator with acc>=65


def test_dominator_tie_breaks_on_accuracy_then_name():
    _, env, _ = run("prompt,cost_usd_per_1k_tokens,accuracy_pct\n"
                    "aaa,0.20,70.0\n"
                    "bbb,0.20,75.0\n"
                    "x,0.30,65.0\n")
    by = {r["prompt"]: r for r in env["rows"]}
    assert by["x"]["dominator"] == "bbb"  # equal cost -> higher accuracy


def test_dominator_name_tiebreak_when_cost_and_accuracy_equal():
    _, env, _ = run("prompt,cost_usd_per_1k_tokens,accuracy_pct\n"
                    "zeta,0.20,70.0\n"
                    "alpha,0.20,70.0\n"
                    "x,0.30,65.0\n")
    by = {r["prompt"]: r for r in env["rows"]}
    assert by["x"]["dominator"] == "alpha"


def test_exact_decimal_boundary_not_moved_by_float_noise():
    # 0.1 + 0.2 != 0.3 in binary float; exact Decimal keeps b dominated.
    _, env, _ = run("prompt,cost_usd_per_1k_tokens,accuracy_pct\n"
                    "a,0.1,0.1\n"
                    "b,0.3,0.1\n")
    assert env["dominated"] == ["b"]


def test_dominates_is_strict_on_both_axes():
    a = {"cost": Decimal("1"), "accuracy": Decimal("50")}
    b = {"cost": Decimal("1"), "accuracy": Decimal("50")}
    assert mod.dominates(b, a) is False
    assert mod.dominates(a, b) is False


def test_header_only_csv_is_valid_empty_table():
    md, env, viol = run("prompt,cost_usd_per_1k_tokens,accuracy_pct\n")
    assert viol == []
    assert env["n_rows"] == 0
    assert "_no valid rows_" in md


# --- ordering / groups / marginal price --------------------------------
def test_row_order_cost_asc_then_accuracy_desc_then_name():
    _, env, _ = run(CSV)
    assert [r["prompt"] for r in env["rows"]] == ["a", "c", "b"]


def test_row_order_breaks_equal_cost_on_accuracy_descending():
    _, env, _ = run("prompt,cost_usd_per_1k_tokens,accuracy_pct\n"
                    "low,0.30,60.0\n"
                    "high,0.30,90.0\n"
                    "also,0.30,75.0\n")
    assert [r["prompt"] for r in env["rows"]] == ["high", "also", "low"]


def test_row_order_breaks_full_ties_on_name():
    _, env, _ = run("prompt,cost_usd_per_1k_tokens,accuracy_pct\n"
                    "zeta,0.30,70.0\n"
                    "alpha,0.30,70.0\n")
    assert [r["prompt"] for r in env["rows"]] == ["alpha", "zeta"]


def test_frontier_groups_carry_marginal_price():
    _, env, _ = run("prompt,cost_usd_per_1k_tokens,accuracy_pct\n"
                    "a,0.30,70.0\n"
                    "b,0.60,80.0\n"
                    "c,0.60,90.0\n")
    # b and c share a cost and c is more accurate, so b is DOMINATED and the
    # frontier holds only a and c.
    assert env["dominated"] == ["b"]
    groups = env["frontier_groups"]
    assert [g["prompts"] for g in groups] == [["a"], ["c"]]
    assert groups[0]["marginal_usd_per_1k_per_point"] == "n/a"
    # (0.60-0.30)/(90-70) = 0.015
    assert groups[1]["marginal_usd_per_1k_per_point"] == "0.0150"


def test_marginal_is_printed_to_four_places_half_up():
    _, env, _ = run("prompt,cost_usd_per_1k_tokens,accuracy_pct\n"
                    "a,0.00,0.0\n"
                    "b,1.00,3.0\n")
    # 1/3 = 0.3333..., HALF-UP to 4 places
    assert (env["frontier_groups"][1]["marginal_usd_per_1k_per_point"]
            == "0.3333")


def test_identical_frontier_points_share_one_group():
    _, env, _ = run("prompt,cost_usd_per_1k_tokens,accuracy_pct\n"
                    "a,0.30,70.0\n"
                    "b,0.30,70.0\n"
                    "c,0.60,80.0\n")
    groups = env["frontier_groups"]
    assert groups[0]["prompts"] == ["a", "b"]
    # delta computed group-to-group, not row-to-row
    assert groups[1]["marginal_usd_per_1k_per_point"] == "0.0300"


def test_dominated_rows_carry_no_marginal_price():
    _, env, _ = run(CSV)
    by = {r["prompt"]: r for r in env["rows"]}
    assert by["c"]["marginal_usd_per_1k_per_point"] == "n/a"


def test_frontier_marginal_appears_in_the_row_table():
    _, env, _ = run("prompt,cost_usd_per_1k_tokens,accuracy_pct\n"
                    "a,0.30,70.0\n"
                    "b,0.60,80.0\n")
    by = {r["prompt"]: r for r in env["rows"]}
    assert by["b"]["marginal_usd_per_1k_per_point"] == "0.0300"


# --- rendering ---------------------------------------------------------
def test_dominated_row_is_struck_through_and_names_dominator():
    md, _, _ = run(CSV)
    assert "| ~~c~~ | 0.3 | 68 | dominated by a |" in md


def test_frontier_row_is_not_struck_through():
    md, _, _ = run(CSV)
    assert "| a | 0.3 | 71.5 | frontier |" in md


def test_pipe_in_prompt_is_escaped():
    md, _, _ = run("prompt,cost_usd_per_1k_tokens,accuracy_pct\n"
                   "a|b,0.1,50\n")
    assert "a\\|b" in md


def test_newline_in_prompt_is_flattened():
    md, _, _ = run('prompt,cost_usd_per_1k_tokens,accuracy_pct\n'
                   '"a\nb",0.1,50\n')
    assert "a b" in md
    assert "a\nb" not in md


def test_title_and_generator_line_present():
    md, _, _ = run(CSV, title="My title")
    assert md.startswith("# My title\n")
    assert mod.GENERATOR_LINE in md


def test_no_date_line_by_default():
    md, _, _ = run(CSV)
    assert "- Generated:" not in md


def test_date_line_inserted_when_requested():
    md, _, _ = run(CSV, date="2026-12-22")
    assert md.rstrip().endswith("- Generated: 2026-12-22")


def test_violations_section_only_when_violations_exist():
    clean, _, _ = run(CSV)
    dirty, _, _ = run("prompt,cost_usd_per_1k_tokens,accuracy_pct\n"
                      "a,0.1,50\n"
                      "b,x,50\n")
    assert "## Violations" not in clean
    assert "## Violations" in dirty


def test_envelope_schema_and_counts():
    _, env, _ = run(CSV)
    assert env["schema"] == "l3-portfolio/prompt-cost-accuracy-pareto-md/v1"
    assert env["n_rows"] == 3
    assert env["n_frontier"] == 1
    assert env["n_dominated"] == 2
    assert env["frontier"] == ["a"]
    assert env["dominated"] == ["b", "c"]


def test_number_display_strips_trailing_zeros():
    _, env, _ = run("prompt,cost_usd_per_1k_tokens,accuracy_pct\n"
                    "a,1.500,70.00\n")
    row = env["rows"][0]
    assert row["cost_usd_per_1k_tokens"] == "1.5"
    assert row["accuracy_pct"] == "70"


def test_render_is_deterministic():
    a = run(CSV)[0]
    b = run(CSV)[0]
    assert a == b


# --- CLI ---------------------------------------------------------------
def test_cli_writes_markdown_and_returns_zero(tmp_path):
    out = tmp_path / "pareto.md"
    r = subprocess.run([sys.executable, str(TOOL), str(EXAMPLE),
                        "--out", str(out)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert out.read_text().startswith("# ")


def test_cli_returns_two_on_violations(tmp_path):
    p = tmp_path / "bad.csv"
    p.write_text("prompt,cost_usd_per_1k_tokens,accuracy_pct\n"
                 "a,x,50\n")
    r = subprocess.run([sys.executable, str(TOOL), str(p)],
                       capture_output=True, text=True)
    assert r.returncode == 2


def test_cli_returns_one_on_bad_header(tmp_path):
    p = tmp_path / "bad.csv"
    p.write_text("prompt,cost\n")
    r = subprocess.run([sys.executable, str(TOOL), str(p)],
                       capture_output=True, text=True)
    assert r.returncode == 1
    assert "bad header" in r.stderr


def test_cli_returns_one_on_missing_file(tmp_path):
    r = subprocess.run([sys.executable, str(TOOL),
                        str(tmp_path / "nope.csv")],
                       capture_output=True, text=True)
    assert r.returncode == 1


def test_cli_json_matches_module_envelope(tmp_path):
    r = subprocess.run([sys.executable, str(TOOL), str(EXAMPLE), "--json"],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    cli_env = json.loads(r.stdout)
    _, mod_env, _ = mod.build(EXAMPLE.read_text())
    assert cli_env == mod_env


# --- example fixture ---------------------------------------------------
def test_example_fixture_frontier_is_the_expected_set():
    _, env, viol = mod.build(EXAMPLE.read_text())
    assert viol == []
    assert env["frontier"] == ["prompt-a-minimal", "prompt-d-rag",
                               "prompt-f-frontier", "prompt-i-dupe",
                               "prompt-j-free"]
    assert env["n_frontier"] == 5
    assert env["n_dominated"] == 7


def test_example_fixture_dominated_rows_name_a_dominator():
    _, env, _ = mod.build(EXAMPLE.read_text())
    by = {r["prompt"]: r for r in env["rows"]}
    assert by["prompt-c-cheap"]["dominator"] == "prompt-a-minimal"
    assert by["prompt-e-cot"]["dominator"] == "prompt-d-rag"
    assert by["prompt-h-longctx"]["dominator"] == "prompt-d-rag"
    assert by["prompt-g-reasoning"]["dominator"] == "prompt-f-frontier"
    assert by["prompt-k-exact"]["dominator"] == "prompt-a-minimal"
    assert by["prompt-l-tiny"]["dominator"] == "prompt-j-free"


def test_marginal_uses_the_previous_group_not_the_first():
    _, env, _ = run("prompt,cost_usd_per_1k_tokens,accuracy_pct\n"
                    "a,0.30,70.0\n"
                    "b,0.60,80.0\n"
                    "c,0.90,85.0\n")
    groups = env["frontier_groups"]
    assert [g["prompts"] for g in groups] == [["a"], ["b"], ["c"]]
    assert groups[1]["marginal_usd_per_1k_per_point"] == "0.0300"
    # (0.90-0.60)/(85-80) = 0.06; anchoring on groups[0] would give 0.04
    assert groups[2]["marginal_usd_per_1k_per_point"] == "0.0600"
