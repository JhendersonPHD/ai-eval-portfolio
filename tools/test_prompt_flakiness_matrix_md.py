#!/usr/bin/env python3
"""Pinned suite for prompt_flakiness_matrix_md.py (wave 127)."""
from __future__ import annotations

import json
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import prompt_flakiness_matrix_md as M  # noqa: E402

TOOL = Path(__file__).resolve().parent / "prompt_flakiness_matrix_md.py"
FIXTURE = (Path(__file__).resolve().parent
           / "prompt_flakiness_matrix_example.csv")


def run_cli(*args, cwd=None):
    return subprocess.run([sys.executable, str(TOOL), *map(str, args)],
                          capture_output=True, text=True, cwd=cwd)


# ---------------------------------------------------------------- exact math
def test_pass_at_k_matches_closed_form():
    # Chen et al. 2021: 1 - C(n-c,k)/C(n,k)
    assert M.pass_at_k(6, 3, 3) == Fraction(19, 20)
    assert M.pass_at_k(5, 1, 3) == Fraction(3, 5)
    assert M.pass_at_k(6, 5, 3) == Fraction(1)
    assert M.pass_at_k(6, 6, 3) == Fraction(1)


def test_pass_at_k_is_none_when_k_exceeds_n():
    # undefined, never a fabricated 0 or 1
    assert M.pass_at_k(2, 1, 3) is None
    assert M.pass_at_k(1, 1, 2) is None


def test_pass_at_k_rejects_nonpositive_k():
    with pytest.raises(M.InputError):
        M.pass_at_k(6, 3, 0)


def test_flakiness_is_normalised_bernoulli_variance():
    env = M.analyse(*M.parse_csv("prompt,seed,passed\np,0,1\np,1,0\n"), k=1)
    assert env["prompts"][0]["flakiness"] == "100.0"       # 4*1/4
    env = M.analyse(*M.parse_csv("prompt,seed,passed\np,0,1\np,1,1\n"), k=1)
    assert env["prompts"][0]["flakiness"] == "0.0"


def test_flakiness_is_exact_not_float():
    env = M.analyse(*M.parse_csv(
        "prompt,seed,passed\np,0,1\np,1,1\np,2,1\np,3,0\n"), k=1)
    # 4*1*3/16 = 0.75 exactly; float would give 74.99999999999999
    assert env["prompts"][0]["flakiness"] == "75.0"


def test_round_half_up_not_bankers():
    # 1/20 = 0.05 exactly at 1dp: half-up -> 0.1, banker's would give 0.0
    assert M._round_half_up(Fraction(1, 20), 1) == "0.1"
    # 3/20 = 0.15 -> half-up 0.2, banker's would give 0.2 too; use 5/20=0.25
    # at 1dp where banker's rounds to 0.2 and half-up rounds to 0.3
    assert M._round_half_up(Fraction(1, 4), 1) == "0.3"
    assert M._round_half_up(Fraction(1, 4), 3) == "0.250"
    assert M._round_half_up(Fraction(0), 1) == "0.0"


def test_rate_is_half_up_to_one_dp():
    env = M.analyse(*M.parse_csv(
        "prompt,seed,passed\np,0,1\np,1,1\np,2,0\n"), k=1)
    assert env["prompts"][0]["rate"] == "66.7"   # 2/3 = 66.666.. -> 66.7


# ------------------------------------------------------------------ verdict
def test_verdict_three_way_on_exact_rationals():
    cases = {
        "1,1,1,1": "stable",      # p=1, never flips
        "0,0,0,0": "stable",      # p=0, never flips (always fails)
        "1,1,1,0": "volatile",    # p=3/4, inclusive band edge
        "1,1,0,0": "volatile",    # p=1/2, peak
        "1,1,1,1,1,0": "flaky",   # p=5/6, outside band, still flips
        "0,0,0,0,0,1": "flaky",   # p=1/6, outside band, still flips
    }
    for outcomes, want in cases.items():
        rows = "prompt,seed,passed\n" + "".join(
            f"p,{i},{o}\n" for i, o in enumerate(outcomes.split(",")))
        env = M.analyse(*M.parse_csv(rows), k=1)
        assert env["prompts"][0]["verdict"] == want, outcomes


def test_band_edges_are_inclusive():
    for frac in ("1,0,0,0", "1,1,1,0"):  # p=1/4 and p=3/4
        rows = "prompt,seed,passed\n" + "".join(
            f"p,{i},{o}\n" for i, o in enumerate(frac.split(",")))
        env = M.analyse(*M.parse_csv(rows), k=1)
        assert env["prompts"][0]["verdict"] == "volatile"


def test_always_failing_prompt_is_stable_not_flaky():
    env = M.analyse(*M.parse_csv(
        "prompt,seed,passed\np,0,0\np,1,0\np,2,0\n"), k=1)
    assert env["prompts"][0]["verdict"] == "stable"
    assert env["prompts"][0]["rate"] == "0.0"


# ----------------------------------------------------------------- ragged
def test_absence_is_not_failure():
    """The load-bearing law: a missing (prompt, seed) must never be a fail."""
    env = M.analyse(*M.parse_csv(
        "prompt,seed,passed\np,0,1\np,1,1\nq,1,0\n"), k=1)
    q = next(r for r in env["prompts"] if r["prompt"] == "q")
    assert q["runs"] == 1 and q["passes"] == 0
    assert q["rate"] == "0.0"
    # 2 prompts x 2 seeds = 4 cells; CSV supplies 3 => 1 unobserved (q,0)
    assert env["n_ragged"] == 1
    assert q["cells"] == {"1": "F"}


def test_ragged_cell_renders_dash_and_excludes_from_runs():
    md, env = M.build("prompt,seed,passed\np,0,1\np,1,0\np,2,1\n"
                      "q,0,0\n", "T", 1)
    row = next(line for line in md.splitlines() if line.startswith("| q "))
    assert "—" in row and "| 1 |" in row


def test_zero_filling_would_change_the_verdict():
    """Guard: treating absence as failure would make p volatile."""
    ragged = ("prompt,seed,passed\np,0,1\np,1,1\np,2,1\np,3,1\nq,0,0\n")
    env = M.analyse(*M.parse_csv(ragged), k=1)
    p = next(r for r in env["prompts"] if r["prompt"] == "p")
    assert p["runs"] == 4 and p["verdict"] == "stable"


# -------------------------------------------------------------- csv laws
def test_all_violations_reported_with_row_numbers():
    with pytest.raises(M.InputError) as e:
        M.parse_csv("prompt,seed,passed\na,0,1\na,0,1\nb,1,2\nc,,1\n")
    msg = str(e.value)
    assert "row 2" in msg and "row 3" in msg and "row 4" in msg
    assert "duplicate" in msg and "not 0 or 1" in msg and "blank seed" in msg


def test_violations_are_fatal_not_skipped():
    """Wave 125 skips bad rows; here that would silently change n."""
    with pytest.raises(M.InputError):
        M.parse_csv("prompt,seed,passed\na,0,1\nb,1,yes\n")


def test_blank_lines_are_ignored():
    p, s, c = M.parse_csv("prompt,seed,passed\n\na,0,1\n\n")
    assert p == ["a"] and s == ["0"] and c == {("a", "0"): 1}


def test_header_is_case_and_space_insensitive_and_column_order_free():
    p, s, c = M.parse_csv("Seed, PASSED ,prompt\n0,1,a\n")
    assert p == ["a"] and s == ["0"] and c == {("a", "0"): 1}


def test_missing_column_is_reported_by_name():
    with pytest.raises(M.InputError) as e:
        M.parse_csv("prompt,seed\na,0\n")
    assert "passed" in str(e.value)


def test_extra_column_is_rejected():
    with pytest.raises(M.InputError) as e:
        M.parse_csv("prompt,seed,passed,note\na,0,1,x\n")
    assert "unexpected" in str(e.value)


def test_wrong_field_count_is_a_violation():
    with pytest.raises(M.InputError) as e:
        M.parse_csv("prompt,seed,passed\na,0\n")
    assert "expected 3 fields" in str(e.value)


def test_empty_input_is_an_error():
    with pytest.raises(M.InputError):
        M.parse_csv("")


def test_header_only_csv_is_valid_and_renders():
    md, env = M.build("prompt,seed,passed\n", "T", 2)
    assert env["n_prompts"] == 0 and env["n_seeds"] == 0
    assert "_No prompts in the census._" in md


def test_non_ascii_numeral_is_a_violation_not_a_crash():
    """str.isdigit accepts these; int() would then raise."""
    for bad in ("٣", "²", "10", "-1", "1.0", "true"):
        with pytest.raises(M.InputError):
            M.parse_csv(f"prompt,seed,passed\na,0,{bad}\n")


def test_bom_is_tolerated(tmp_path):
    f = tmp_path / "in.csv"
    f.write_bytes("prompt,seed,passed\na,0,1\n".encode("utf-8-sig"))
    r = run_cli(f, "--out", tmp_path / "o.md")
    assert r.returncode == 0


# -------------------------------------------------------------- ordering
def test_prompts_and_seeds_keep_input_order_not_sorted():
    p, s, _ = M.parse_csv(
        "prompt,seed,passed\nzeta,1,1\nalpha,0,1\nzeta,0,1\n")
    assert p == ["zeta", "alpha"]
    assert s == ["1", "0"]


def test_matrix_never_reorders_but_envelope_ranks():
    env = M.analyse(*M.parse_csv(
        "prompt,seed,passed\nok,0,1\nok,1,1\nbad,0,1\nbad,1,0\n"), k=1)
    assert [r["prompt"] for r in env["prompts"]] == ["ok", "bad"]
    assert next(r for r in env["prompts"] if r["prompt"] == "bad")["rank"] == 1
    assert next(r for r in env["prompts"] if r["prompt"] == "ok")["rank"] == 2


def test_ties_share_a_rank():
    env = M.analyse(*M.parse_csv(
        "prompt,seed,passed\na,0,1\na,1,0\nb,0,1\nb,1,0\n"), k=1)
    assert [r["rank"] for r in env["prompts"]] == [1, 1]


# ------------------------------------------------------------ suite stats
def test_suite_seed_variance_is_sample_ddof1():
    env = M.analyse(*M.parse_csv(
        "prompt,seed,passed\np,0,1\np,1,0\n"), k=1)
    # rates 1 and 0 -> mean .5, sample var = (.25+.25)/1 = 0.5
    assert env["suite_seed_variance"] == "0.500000"


def test_single_seed_variance_is_null_not_zero():
    env = M.analyse(*M.parse_csv("prompt,seed,passed\np,0,1\n"), k=1)
    assert env["suite_seed_variance"] is None


def test_seed_rate_covers_only_prompts_that_seed_ran():
    env = M.analyse(*M.parse_csv(
        "prompt,seed,passed\np,0,1\nq,0,0\nr,1,1\n"), k=1)
    assert env["seed_rates"] == {"0": "50.0", "1": "100.0"}


def test_seed_rate_skips_seed_with_no_prompts():
    env = M.analyse(*M.parse_csv(
        "prompt,seed,passed\np,0,1\np,1,0\n"), k=1)
    assert set(env["seed_rates"]) == {"0", "1"}


# ------------------------------------------------------------- markdown
def test_markdown_structure():
    md, _ = M.build(FIXTURE.read_text(), "Eval prompt", 3)
    lines = md.splitlines()
    assert lines[0] == "# Eval prompt Prompt Flakiness Matrix"
    head = next(line for line in lines if line.startswith("| Prompt |"))
    sep = lines[lines.index(head) + 1]
    assert head.count("|") == sep.count("|")
    for col in ("Runs", "Pass", "Rate", "Flakiness", "pass@k", "Verdict"):
        assert col in head


def test_title_is_escaped():
    md, _ = M.build("prompt,seed,passed\na,0,1\n", "A|B", 1)
    assert "# A\\|B Prompt Flakiness Matrix" in md


def test_pipe_in_prompt_is_escaped():
    md, _ = M.build("prompt,seed,passed\na|b,0,1\n", "T", 1)
    assert "a\\|b" in md
    row = next(line for line in md.splitlines() if line.startswith("| a"))
    # 8 columns (prompt, 1 seed, Runs, Pass, Rate, Flakiness, pass@k,
    # Verdict) => 9 structural pipes; the prompt's own pipe is escaped
    assert row.count("|") - row.count("\\|") == 9
    assert not any(line.startswith("| a|b |") for line in md.splitlines())


def test_newline_in_prompt_is_flattened():
    md, _ = M.build('prompt,seed,passed\n"a\nb",0,1\n', "T", 1)
    for line in md.splitlines():
        assert "a\nb" not in line
    assert "a b" in md


def test_no_wall_clock_by_default():
    md, _ = M.build("prompt,seed,passed\na,0,1\n", "T", 1)
    assert "Generated:" not in md
    assert "Generated by" in md


def test_date_flag_opts_in():
    r = run_cli(FIXTURE, "--out", "/tmp/w127_date.md", "--date", "2026-12-22")
    assert r.returncode == 0
    assert "- Generated: 2026-12-22" in Path("/tmp/w127_date.md").read_text()


def test_volatile_is_bolded_in_markdown():
    md, _ = M.build(FIXTURE.read_text(), "T", 3)
    assert "**volatile**" in md


def test_pass_at_k_na_renders_when_k_exceeds_runs():
    md, env = M.build(FIXTURE.read_text(), "T", 3)
    assert env["prompts"][0]["pass_at_k"] == "1.000"
    row = next(line for line in md.splitlines() if line.startswith("| repair-json "))
    assert "n/a" in row


def test_legend_states_absence_is_not_failure():
    md, _ = M.build(FIXTURE.read_text(), "T", 3)
    assert "never counted as a failure" in md


# -------------------------------------------------------------- envelope
def test_envelope_schema_and_conservation():
    _, env = M.build(FIXTURE.read_text(), "T", 3)
    assert env["schema"] == "l3-portfolio/prompt-flakiness-matrix-md/v1"
    assert env["n_cells"] == sum(r["runs"] for r in env["prompts"])
    assert env["n_ragged"] == env["n_prompts"] * env["n_seeds"] - env["n_cells"]
    assert sum(env["verdict_counts"].values()) == env["n_prompts"]


def test_verdict_counts_match_rows():
    _, env = M.build(FIXTURE.read_text(), "T", 3)
    for v, n in env["verdict_counts"].items():
        assert sum(1 for r in env["prompts"] if r["verdict"] == v) == n


def test_fixture_exercises_every_verdict_and_raggedness():
    _, env = M.build(FIXTURE.read_text(), "T", 3)
    assert env["verdict_counts"]["stable"] >= 1
    assert env["verdict_counts"]["flaky"] >= 1
    assert env["verdict_counts"]["volatile"] >= 1
    assert env["n_ragged"] > 0


def test_envelope_json_is_serialisable():
    _, env = M.build(FIXTURE.read_text(), "T", 3)
    assert json.loads(json.dumps(env))["n_prompts"] == env["n_prompts"]


# ------------------------------------------------------------- cli / rc
def test_cli_renders_and_is_byte_identical_on_rerun(tmp_path):
    out = tmp_path / "m.md"
    r1 = run_cli(FIXTURE, "--out", out, "--k", "3")
    a = out.read_bytes()
    r2 = run_cli(FIXTURE, "--out", out, "--k", "3")
    assert r1.returncode == 0 and r2.returncode == 0
    assert a == out.read_bytes()


def test_cli_json_flag(tmp_path):
    r = run_cli(FIXTURE, "--out", tmp_path / "m.md", "--k", "2", "--json")
    assert r.returncode == 0
    assert json.loads(r.stdout)["schema"].endswith("/v1")


def test_cli_unreadable_input_is_rc1():
    r = run_cli("/tmp/does_not_exist_w127.csv")
    assert r.returncode == 1 and "error:" in r.stderr


def test_cli_bad_row_is_rc1(tmp_path):
    f = tmp_path / "bad.csv"
    f.write_text("prompt,seed,passed\na,0,maybe\n")
    r = run_cli(f, "--out", tmp_path / "o.md")
    assert r.returncode == 1 and "row 1" in r.stderr
    assert not (tmp_path / "o.md").exists()


def test_cli_bad_k_is_rc1(tmp_path):
    r = run_cli(FIXTURE, "--out", tmp_path / "o.md", "--k", "0")
    assert r.returncode == 1


def test_cli_argparse_error_is_rc2():
    assert run_cli().returncode == 2


def test_k_default_is_two():
    _, env = M.build(FIXTURE.read_text(), "T", M.DEFAULT_K)
    assert env["k"] == 2


def test_committed_artifact_matches_a_fresh_render(tmp_path):
    """The run artefact must be regenerable, not hand-edited."""
    fresh = tmp_path / "m.md"
    r = run_cli(FIXTURE, "--out", fresh, "--k", "3")
    assert r.returncode == 0
    committed = (M.REPO / "runs" / "prompt-flakiness-matrix"
                 / "flakiness_matrix.md")
    assert committed.read_bytes() == fresh.read_bytes()
