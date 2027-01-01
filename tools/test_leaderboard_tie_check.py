#!/usr/bin/env python3
"""Behavioural tests for leaderboard_tie_check.py.

Every test pins a consumer-visible law: determinism under input permutation,
rank/direction/interval contradictions, CI-overlap flagging, scope detection,
and CLI exit codes. Fixtures are tiny tmp_path JSON files; no network, no clock.
"""
import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import leaderboard_tie_check as ltc  # noqa: E402

TOOL = Path(__file__).resolve().parent / "leaderboard_tie_check.py"


def board(entries, **extra):
    doc = {"entries": entries}
    doc.update(extra)
    return doc


def laws(record):
    return sorted(f["law"] for f in record["findings"])


def write(tmp_path, name, doc):
    path = tmp_path / name
    path.write_text(json.dumps(doc), encoding="utf-8")
    return path


# --- E4: order is not determined by the data -------------------------------

def test_exact_score_tie_without_chain_is_row_order_dependent():
    doc = board([
        {"name": "alpha", "score": 0.812},
        {"name": "beta", "score": 0.812},
        {"name": "gamma", "score": 0.700},
    ])
    record = ltc.lint_document(doc)
    assert "E4" in laws(record)
    assert record["tie_groups"] == [["alpha", "beta"]]
    assert record["tie_fraction"] == pytest.approx(2 / 3)
    detail = next(f for f in record["findings"] if f["law"] == "E4")
    assert "seed" in detail["detail"]
    assert "input row" in detail["detail"]


def test_declared_tie_break_makes_the_order_reproducible():
    doc = board([
        {"name": "beta", "score": 0.812, "n": 120},
        {"name": "alpha", "score": 0.812, "n": 120},
        {"name": "gamma", "score": 0.700, "n": 120},
    ], tie_break=["n", "name"])
    record = ltc.lint_document(doc)
    assert record["findings"] == []
    assert record["tie_groups"] == []


def test_tie_break_on_a_constant_key_still_leaves_row_order_dependence():
    doc = board([
        {"name": "alpha", "score": 0.812, "n": 120},
        {"name": "beta", "score": 0.812, "n": 120},
    ], tie_break=["n"])
    record = ltc.lint_document(doc)
    assert "E4" in laws(record)


def test_permutation_test_reports_a_seed_that_reproduces_the_divergence():
    doc = board([
        {"name": "alpha", "score": 1.0},
        {"name": "beta", "score": 1.0},
        {"name": "gamma", "score": 1.0},
    ])
    record = ltc.lint_document(doc, permutations=64, seed=7)
    detail = next(f for f in record["findings"] if f["law"] == "E4")["detail"]
    seed = int(detail.split("seed ")[1].split(" ")[0])
    # the reported seed must reproduce the divergence on its own
    assert seed >= 7
    again = ltc.lint_document(doc, permutations=1, seed=seed)
    assert "E4" in laws(again)


def test_higher_is_better_false_orders_ascending_and_resolves_ties():
    doc = board([
        {"name": "fast", "score": 1.8, "higher_is_better": False},
        {"name": "slow", "score": 3.1, "higher_is_better": False},
    ])
    record = ltc.lint_document(doc)
    assert record["findings"] == []
    assert record["higher_is_better"] is False


# --- E5 / E6: emitted order and declared rank ------------------------------

def test_rank_inversion_against_declared_direction():
    doc = board([
        {"name": "worse", "score": 0.61},
        {"name": "better", "score": 0.92},
    ])
    record = ltc.lint_document(doc)
    assert "E5" in laws(record)
    assert "better" in next(f for f in record["findings"] if f["law"] == "E5")["detail"]


def test_lower_is_better_inversion_is_flagged():
    doc = board([
        {"name": "slow", "score": 3.1, "higher_is_better": False},
        {"name": "fast", "score": 1.8, "higher_is_better": False},
    ])
    record = ltc.lint_document(doc)
    assert "E5" in laws(record)


def test_declared_rank_must_match_emitted_position():
    doc = board([
        {"name": "a", "score": 0.9, "rank": 2},
        {"name": "b", "score": 0.8, "rank": 1},
    ])
    record = ltc.lint_document(doc)
    assert laws(record) == ["E6", "E6"]
    assert all("position" in f["detail"] or "declared" in f["detail"]
               for f in record["findings"])


def test_non_integer_rank_is_rejected():
    doc = board([
        {"name": "a", "score": 0.9, "rank": 1},
        {"name": "b", "score": 0.8, "rank": "2"},
    ])
    assert laws(ltc.lint_document(doc)) == ["E6"]


# --- E2 / E3 / E7 / E8: data integrity ------------------------------------

def test_non_finite_score_is_an_error():
    doc = board([
        {"name": "a", "score": 0.9},
        {"name": "b", "score": "n/a"},
    ])
    record = ltc.lint_document(doc)
    assert "E2" in laws(record)
    assert "E4" not in laws(record)  # cannot prove order on unusable scores


def test_boolean_score_is_not_a_number():
    doc = board([{"name": "a", "score": True}, {"name": "b", "score": 0.1}])
    assert "E2" in laws(ltc.lint_document(doc))


def test_duplicate_identity_is_an_error():
    doc = board([
        {"name": "same", "score": 0.9},
        {"name": "same", "score": 0.8},
    ])
    record = ltc.lint_document(doc)
    assert "E3" in laws(record)
    assert "appears 2 times" in next(f for f in record["findings"]
                                     if f["law"] == "E3")["detail"]


def test_inverted_interval_is_an_error():
    doc = board([
        {"name": "a", "score": 0.9, "ci_low": 0.95, "ci_high": 0.85},
        {"name": "b", "score": 0.8, "ci_low": 0.7, "ci_high": 0.85},
    ])
    record = ltc.lint_document(doc)
    assert "E7" in laws(record)
    # an inverted bound is its own defect, distinct from a point estimate that
    # merely falls outside a well-formed interval
    assert "ci_low=0.95 > ci_high=0.85" in next(f for f in record["findings"]
                                               if f["law"] == "E7")["detail"]


def test_non_numeric_interval_bound_is_an_error():
    doc = board([
        {"name": "a", "score": 0.9, "ci_low": "0.85", "ci_high": 0.95},
        {"name": "b", "score": 0.8, "ci_low": 0.7, "ci_high": 0.85},
    ])
    record = ltc.lint_document(doc)
    assert laws(record) == ["E7"]
    assert "finite numbers" in record["findings"][0]["detail"]


def test_point_estimate_outside_its_own_interval_is_an_error():
    doc = board([
        {"name": "a", "score": 0.99, "ci_low": 0.80, "ci_high": 0.90},
        {"name": "b", "score": 0.50, "ci_low": 0.40, "ci_high": 0.60},
    ])
    record = ltc.lint_document(doc)
    assert "E7" in laws(record)
    assert "outside its own interval" in next(f for f in record["findings"]
                                             if f["law"] == "E7")["detail"]


def test_mixed_direction_is_an_error():
    doc = board([
        {"name": "a", "score": 0.9, "higher_is_better": True},
        {"name": "b", "score": 0.8, "higher_is_better": False},
    ])
    assert "E8" in laws(ltc.lint_document(doc))


# --- A1 / A2: confidence-interval overlap ----------------------------------

def test_overlapping_adjacent_intervals_are_flagged_as_advisory():
    doc = board([
        {"name": "a", "score": 0.91, "ci_low": 0.86, "ci_high": 0.96},
        {"name": "b", "score": 0.89, "ci_low": 0.85, "ci_high": 0.94},
    ])
    record = ltc.lint_document(doc)
    assert laws(record) == ["A1"]
    assert record["findings"][0]["severity"] == "advisory"
    assert record["ci_overlap_pairs"] == [[1, 2]]
    assert record["distinguishable_prefix"] == 0


def test_touching_intervals_overlap_but_a_gap_does_not():
    touching = board([
        {"name": "a", "score": 0.90, "ci_low": 0.85, "ci_high": 0.95},
        {"name": "b", "score": 0.80, "ci_low": 0.75, "ci_high": 0.85},
    ])
    assert laws(ltc.lint_document(touching)) == ["A1"]

    gapped = board([
        {"name": "a", "score": 0.90, "ci_low": 0.85, "ci_high": 0.95},
        {"name": "b", "score": 0.70, "ci_low": 0.60, "ci_high": 0.84},
    ])
    record = ltc.lint_document(gapped)
    assert record["findings"] == []
    assert record["distinguishable_prefix"] == 2


def test_overlap_is_compared_unrounded():
    # 0.8499999 rounds to 0.8500 at four decimals, which would manufacture an
    # overlap with the next rank's 0.85 lower bound. Unrounded it is a gap.
    gapped = board([
        {"name": "b", "score": 0.86, "ci_low": 0.85, "ci_high": 0.90},
        {"name": "a", "score": 0.84, "ci_low": 0.80, "ci_high": 0.8499999},
    ])
    record = ltc.lint_document(gapped)
    assert record["findings"] == []
    assert record["distinguishable_prefix"] == 2

    overlapping = board([
        {"name": "b", "score": 0.86, "ci_low": 0.85, "ci_high": 0.90},
        {"name": "a", "score": 0.84, "ci_low": 0.80, "ci_high": 0.8500001},
    ])
    assert laws(ltc.lint_document(overlapping)) == ["A1"]


def test_distinguishable_prefix_stops_at_the_first_overlap():
    doc = board([
        {"name": "a", "score": 0.95, "ci_low": 0.93, "ci_high": 0.97},
        {"name": "b", "score": 0.80, "ci_low": 0.78, "ci_high": 0.82},
        {"name": "c", "score": 0.79, "ci_low": 0.77, "ci_high": 0.81},
        {"name": "d", "score": 0.60, "ci_low": 0.55, "ci_high": 0.65},
    ])
    record = ltc.lint_document(doc)
    assert record["ci_overlap_pairs"] == [[2, 3]]
    # only rank 1 is separated from its successor; ranks 2 and 3 overlap
    assert record["distinguishable_prefix"] == 1


def test_partial_interval_declaration_is_disclosed_not_assumed_clear():
    doc = board([
        {"name": "a", "score": 0.95, "ci_low": 0.93, "ci_high": 0.97},
        {"name": "b", "score": 0.80},
    ])
    record = ltc.lint_document(doc)
    assert laws(record) == ["A2"]
    assert record["ci_overlap_pairs"] == []
    assert record["distinguishable_prefix"] == 0


def test_interval_pair_form_is_read():
    doc = board([
        {"name": "a", "score": 0.9, "ci": [0.85, 0.95]},
        {"name": "b", "score": 0.8, "ci": [0.75, 0.85]},
    ])
    assert laws(ltc.lint_document(doc)) == ["A1"]


# --- scope -----------------------------------------------------------------

def test_out_of_scope_document_is_reported_not_dropped():
    record = ltc.lint_document({"title": "not a leaderboard"})
    assert record["in_scope"] is False
    assert record["findings"] == []
    assert record["entries"] == 0


def test_entry_array_without_identity_or_score_is_out_of_scope():
    assert ltc.lint_document({"entries": [{"label": "x"}]})["in_scope"] is False


def test_long_format_scorecard_is_out_of_scope():
    # one row per agent x criterion: no single rank per identity, so ordering
    # laws must not fire on it
    doc = {"rows": [
        {"name": "agent-a", "criterion": "accuracy", "score": 0.9},
        {"name": "agent-a", "criterion": "tone", "score": 0.8},
        {"name": "agent-b", "criterion": "accuracy", "score": 0.6},
    ]}
    record = ltc.lint_document(doc)
    assert record["in_scope"] is False
    assert record["findings"] == []


def test_repeated_identity_with_a_varying_dimension_is_out_of_scope():
    doc = {"entries": [
        {"name": "agent-a", "score": 0.9, "split": "dev"},
        {"name": "agent-a", "score": 0.8, "split": "test"},
    ]}
    assert ltc.lint_document(doc)["in_scope"] is False


def test_repeated_identity_with_no_distinguishing_column_stays_in_scope():
    # nothing separates the two rows, so this IS a leaderboard defect
    doc = {"entries": [
        {"name": "agent-a", "score": 0.9},
        {"name": "agent-a", "score": 0.8},
    ]}
    record = ltc.lint_document(doc)
    assert record["in_scope"] is True
    assert "E3" in laws(record)


def test_alternative_entry_and_key_names_are_detected():
    doc = {"models": [{"model": "m1", "accuracy": 0.9},
                      {"model": "m2", "accuracy": 0.8}]}
    record = ltc.lint_document(doc)
    assert record["in_scope"] is True
    assert record["entries_key"] == "models"
    assert record["name_key"] == "model"
    assert record["score_key"] == "accuracy"
    assert record["findings"] == []


def test_sort_chain_forms_are_equivalent():
    # the same semantics written three ways must parse to the same chain
    for chain in (["n", "name"], "n,name", [{"key": "n"}, {"key": "name"}]):
        doc = board([
            {"name": "b", "score": 0.8, "n": 10},
            {"name": "a", "score": 0.8, "n": 10},
        ], tie_break=chain)
        record = ltc.lint_document(doc)
        assert record["findings"] == [], chain
        assert record["chain"] == [{"key": "score", "order": "desc"},
                                   {"key": "n", "order": "desc"},
                                   {"key": "name", "order": "desc"}], chain


def test_declared_chain_direction_is_honoured():
    ascending = board([
        {"name": "a", "score": 0.8, "n": 10},
        {"name": "b", "score": 0.8, "n": 10},
    ], tie_break=["n:desc", "name:asc"])
    record = ltc.lint_document(ascending)
    assert record["findings"] == []
    assert record["chain"][-1] == {"key": "name", "order": "asc"}

    # the same board emitted name-descending now contradicts the declared chain
    inverted = board([
        {"name": "b", "score": 0.8, "n": 10},
        {"name": "a", "score": 0.8, "n": 10},
    ], tie_break=["n:desc", "name:asc"])
    assert "E5" in laws(ltc.lint_document(inverted))


def test_explicit_score_direction_in_the_chain_wins():
    doc = board([
        {"name": "fast", "score": 1.8},
        {"name": "slow", "score": 3.1},
    ], tie_break=["score:asc", "name"])
    record = ltc.lint_document(doc)
    assert record["findings"] == []
    assert record["higher_is_better"] is False
    assert record["chain"][0] == {"key": "score", "order": "asc"}


def test_bad_sort_chain_raises_input_error():
    with pytest.raises(ltc.InputError):
        ltc.lint_document(board([{"name": "a", "score": 1.0}], tie_break=["n:sideways"]))


def test_findings_are_sorted_and_stable():
    doc = board([
        {"name": "dup", "score": 0.9, "rank": 3},
        {"name": "dup", "score": 0.8, "rank": 1},
    ])
    first = ltc.lint_document(doc)
    second = ltc.lint_document(doc)
    assert first == second
    assert first["findings"] == sorted(
        first["findings"], key=lambda f: (f["law"], f["key"], f["detail"]))


# --- JSONL and files -------------------------------------------------------

def test_jsonl_aggregates_documents_and_reports_malformed_lines(tmp_path):
    path = tmp_path / "boards.jsonl"
    path.write_text(
        json.dumps(board([{"name": "a", "score": 0.9}, {"name": "b", "score": 0.9}]))
        + "\n\n# comment\n{not json}\n"
        + json.dumps(board([{"name": "c", "score": 1.0}])) + "\n",
        encoding="utf-8")
    record = ltc.lint_file(path)
    assert record["format"] == "jsonl"
    assert record["records"] == 2
    assert record["malformed_lines"] == [4]
    assert record["entries"] == 3
    assert "A0" in laws(record) and "E4" in laws(record)


def test_unparseable_json_file_yields_e0(tmp_path):
    path = tmp_path / "broken.json"
    path.write_text("{", encoding="utf-8")
    record = ltc.lint_file(path)
    assert record["in_scope"] is False
    assert laws(record) == ["E0"]


def test_unreadable_path_raises_input_error(tmp_path):
    with pytest.raises(ltc.InputError):
        ltc.lint_file(tmp_path / "missing.json")


def test_tree_scan_reports_in_and_out_of_scope_counts(tmp_path):
    write(tmp_path, "leaderboard_example.json",
          board([{"name": "a", "score": 0.9}, {"name": "b", "score": 0.9}]))
    write(tmp_path, "unrelated_example.json", {"title": "x"})
    report = ltc.lint_tree(tmp_path)
    assert report["counts"]["files"] == 2
    assert report["counts"]["in_scope"] == 1
    assert report["counts"]["out_of_scope"] == 1
    assert report["counts"]["errors"] == 1


def test_tree_scan_max_files_counts_overflow(tmp_path):
    for index in range(3):
        write(tmp_path, f"leaderboard-{index}-example.json",
              board([{"name": "a", "score": 0.9}]))
    report = ltc.lint_tree(tmp_path, max_files=1)
    assert report["counts"]["files"] == 1
    assert report["counts"]["overflow"] == 2


def test_protected_archive_root_is_refused(tmp_path):
    with pytest.raises(ltc.InputError) as excinfo:
        ltc.lint_tree("/home/jonathon/ZWork")
    assert "refused" in str(excinfo.value)


def test_render_text_names_the_law_and_the_file(tmp_path):
    write(tmp_path, "leaderboard_example.json",
          board([{"name": "a", "score": 0.9}, {"name": "b", "score": 0.9}]))
    text = ltc.render_text(ltc.lint_tree(tmp_path))
    assert "leaderboard_example.json" in text
    assert "E4 [error]" in text


# --- CLI -------------------------------------------------------------------

def run_cli(*args, cwd=None):
    return subprocess.run([sys.executable, str(TOOL), *args],
                          capture_output=True, text=True, cwd=cwd)


def test_cli_clean_tree_exits_zero(tmp_path):
    write(tmp_path, "leaderboard_example.json",
          board([{"name": "a", "score": 0.9}, {"name": "b", "score": 0.8}],
                tie_break=["name"]))
    result = run_cli("--root", str(tmp_path))
    assert result.returncode == 0, result.stderr
    assert "errors=0" in result.stdout


def test_cli_error_exits_one(tmp_path):
    write(tmp_path, "leaderboard_example.json",
          board([{"name": "a", "score": 0.9}, {"name": "b", "score": 0.9}]))
    result = run_cli("--root", str(tmp_path))
    assert result.returncode == 1


def test_cli_strict_advisories_turns_advisories_into_exit_one(tmp_path):
    write(tmp_path, "leaderboard_example.json",
          board([{"name": "a", "score": 0.91, "ci_low": 0.86, "ci_high": 0.96},
                 {"name": "b", "score": 0.89, "ci_low": 0.85, "ci_high": 0.94}]))
    assert run_cli("--root", str(tmp_path)).returncode == 0
    strict = run_cli("--root", str(tmp_path), "--strict-advisories")
    assert strict.returncode == 1


def test_cli_json_report_is_parseable_and_schema_tagged(tmp_path):
    write(tmp_path, "leaderboard_example.json",
          board([{"name": "a", "score": 0.9}, {"name": "b", "score": 0.9}]))
    result = run_cli("--root", str(tmp_path), "--json")
    report = json.loads(result.stdout)
    assert report["schema"] == ltc.SCHEMA
    assert report["counts"]["errors"] == 1


def test_cli_only_selects_a_single_fixture(tmp_path):
    write(tmp_path, "a_example.json", board([{"name": "a", "score": 0.9}]))
    write(tmp_path, "b_example.json",
          board([{"name": "x", "score": 0.9}, {"name": "y", "score": 0.9}]))
    result = run_cli("--root", str(tmp_path), "--only", "a_example.json")
    assert result.returncode == 0
    assert "b_example.json" not in result.stdout


def test_cli_missing_root_exits_two(tmp_path):
    result = run_cli("--root", str(tmp_path / "nope"))
    assert result.returncode == 2
    assert "not a directory" in result.stderr


def test_cli_bad_permutations_exits_two(tmp_path):
    assert run_cli("--root", str(tmp_path), "--permutations", "0").returncode == 2


def test_cli_refused_root_exits_three():
    result = run_cli("--root", "/home/jonathon/ZWork")
    assert result.returncode == 3
    assert "protected archive" in result.stderr


def test_cli_version_prints_schema():
    result = run_cli("--version")
    assert result.returncode == 0
    assert json.loads(result.stdout) == {"schema": ltc.SCHEMA, "version": ltc.VERSION}


def test_cli_quiet_suppresses_stdout(tmp_path):
    write(tmp_path, "leaderboard_example.json", board([{"name": "a", "score": 0.9}]))
    result = run_cli("--root", str(tmp_path), "--quiet")
    assert result.returncode == 0
    assert result.stdout == ""
