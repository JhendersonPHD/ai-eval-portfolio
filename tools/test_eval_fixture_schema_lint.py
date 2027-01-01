"""Laws for tools/eval_fixture_schema_lint.py.

Every test states a fixture that a reviewer could plausibly ship and the
verdict the linter must return. Fixture payloads are inline dicts written
to ``tmp_path`` so nothing here depends on the live corpus.
"""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from eval_fixture_schema_lint import (  # noqa: E402
    SCHEMA,
    lint_document,
    lint_file,
    lint_jsonl,
    lint_tree,
    main,
)

CLEAN = {
    "schema": "l3-portfolio/demo/v1",
    "seed": 20270102,
    "runs": [
        {"name": "a", "pass_rate": 0.87, "latency_ms": 120.5, "n": 200},
        {"name": "b", "pass_rate": 0.79, "latency_ms": 98.0, "n": 200},
    ],
}


def laws(record):
    return sorted(f["law"] for f in record["findings"])


def write(tmp_path, name, payload):
    path = tmp_path / name
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


# --- scope ---------------------------------------------------------------


def test_fixture_without_metric_leaves_is_out_of_scope():
    record = lint_document({"title": "nav", "links": [{"href": "/a", "text": "A"}]})
    assert record["in_scope"] is False
    assert record["findings"] == []


def test_metric_bearing_fixture_is_in_scope():
    assert lint_document(CLEAN)["in_scope"] is True


def test_weights_and_thresholds_are_not_metrics():
    record = lint_document({"seed": 1, "n": 10, "weights": {"accuracy": 2.0}, "threshold": 0.7})
    assert record["in_scope"] is False
    assert record["findings"] == []


# --- seed ---------------------------------------------------------------


def test_missing_seed_is_an_error():
    record = lint_document({"runs": [{"pass_rate": 0.5, "n": 10}]})
    assert "E1" in laws(record)


def test_non_empty_seed_policy_satisfies_the_seed_law():
    record = lint_document({"seed_policy": "deterministic; no RNG", "runs": [{"pass_rate": 0.5, "n": 10}]})
    assert "E1" not in laws(record)


@pytest.mark.parametrize("bad", [True, -1, 1.5, "", None])
def test_malformed_seed_is_reported_as_malformed_not_missing(bad):
    record = lint_document({"seed": bad, "runs": [{"pass_rate": 0.5, "n": 10}]})
    assert "E4" in laws(record)


# --- units --------------------------------------------------------------


def test_sibling_unit_field_determines_the_unit():
    record = lint_document({"seed": 1, "n": 10, "metrics": [{"value": 128, "unit": "tests"}]})
    assert "E2" not in laws(record)


def test_empty_sibling_unit_is_an_undetermined_unit():
    record = lint_document({"seed": 1, "n": 10, "metrics": [{"value": 128, "unit": ""}]})
    assert "E2" in laws(record)


def test_unit_suffix_in_the_key_name_determines_the_unit():
    record = lint_document({"seed": 1, "n": 10, "points": [{"latency_ms": 1018.1}]})
    assert "E2" not in laws(record)


def test_proportion_in_unit_interval_is_dimensionless():
    record = lint_document({"seed": 1, "n": 10, "runs": [{"pass_rate": 0.87}]})
    assert "E2" not in laws(record)


def test_ratio_named_key_outside_unit_interval_has_no_determinable_unit():
    record = lint_document({"seed": 1, "n": 10, "levels": [{"score": 3}]})
    assert "E2" in laws(record)


def test_prose_label_downgrades_an_undetermined_unit_to_advisory():
    record = lint_document(
        {"seed": 1, "n": 10, "metrics": [{"key": "pytest_passed", "label": "pytest tests passed", "value": 81}]}
    )
    assert "E2" not in laws(record)
    assert "A2" in laws(record)


def test_undetermined_units_are_grouped_per_key_not_per_leaf():
    record = lint_document({"seed": 1, "n": 10, "rows": [{"cost": 1.0}, {"cost": 2.0}, {"cost": 3.0}]})
    undetermined = [f for f in record["findings"] if f["law"] == "E2"]
    assert len(undetermined) == 1
    assert undetermined[0]["count"] == 3


# --- sample size --------------------------------------------------------


def test_missing_sample_size_is_an_error():
    record = lint_document({"seed": 1, "runs": [{"pass_rate": 0.87}]})
    assert "E3" in laws(record)


@pytest.mark.parametrize("bad", [0, -5, "200", 12.5, True])
def test_malformed_sample_size_is_reported_as_malformed(bad):
    record = lint_document({"seed": 1, "runs": [{"pass_rate": 0.87, "n": bad}]})
    assert "E4" in laws(record)


def test_partial_sample_size_coverage_is_advisory():
    record = lint_document(
        {"seed": 1, "runs": [{"pass_rate": 0.87, "n": 200}, {"pass_rate": 1.0}]}
    )
    assert "E3" not in laws(record)
    assert "A1" in laws(record)


def test_empty_histogram_bin_is_data_not_a_malformed_count():
    # reliability_overlay_example.json ships bins with n: 0 — an empty bin is a
    # measured result, not a malformed sample size.
    record = lint_document({
        "seed": 1,
        "n": 240,
        "bin_records": [
            {"index": 0, "lower": 0.0, "upper": 0.1, "n": 0, "accuracy": 0.0},
            {"index": 1, "lower": 0.1, "upper": 0.2, "n": 19, "accuracy": 0.0},
        ],
    })
    assert "E4" not in laws(record)
    assert record["findings"] == []


def test_zero_count_outside_a_bin_stays_malformed():
    record = lint_document({"seed": 1, "runs": [{"pass_rate": 0.5, "n": 0}]})
    assert "E4" in laws(record)


def test_negative_count_inside_a_bin_stays_malformed():
    record = lint_document({
        "seed": 1,
        "n": 240,
        "bin_records": [{"index": 0, "lower": 0.0, "upper": 0.1, "n": -3, "accuracy": 0.0}],
    })
    assert "E4" in laws(record)


def test_bin_without_declared_geometry_does_not_excuse_a_zero_count():
    record = lint_document({"seed": 1, "n": 240, "bin_records": [{"index": 0, "n": 0, "accuracy": 0.0}]})
    assert "E4" in laws(record)


# --- JSONL --------------------------------------------------------------


def test_jsonl_row_count_is_the_declared_sample_size():
    text = "\n".join(json.dumps({"latency_ms": 10.0 + i}) for i in range(5))
    record = lint_jsonl(text)
    assert record["format"] == "jsonl"
    assert record["records"] == 5
    assert "E3" not in laws(record)
    assert "E1" in laws(record)


def test_jsonl_comments_and_blank_lines_are_not_records():
    text = '# header\n{"accuracy": 0.9, "seed": 7}\n\n{"accuracy": 0.8, "seed": 7}\n'
    record = lint_jsonl(text)
    assert record["records"] == 2
    assert record["findings"] == []


def test_jsonl_with_no_records_is_out_of_scope():
    record = lint_jsonl("# nothing here\n")
    assert record["in_scope"] is False


def test_jsonl_malformed_line_is_advisory_not_an_error():
    # A linter's own example fixture deliberately carries an unparseable row
    # ({oops) to exercise its per-line error path. That is not a defect.
    text = '{"accuracy": 0.9, "seed": 7}\n{oops\n{"accuracy": 0.8, "seed": 7}\n'
    record = lint_jsonl(text)
    assert record["records"] == 2
    assert record["malformed_lines"] == [2]
    assert laws(record) == ["A0"]
    assert record["findings"][0]["severity"] == "advisory"


def test_jsonl_all_lines_malformed_is_still_advisory():
    record = lint_jsonl("{oops\n{nope\n")
    assert record["records"] == 0
    assert record["malformed_lines"] == [1, 2]
    assert laws(record) == ["A0"]


# --- tree, determinism, exit codes --------------------------------------


def test_tree_report_is_deterministic_and_sorted(tmp_path):
    write(tmp_path, "b_example.json", {"runs": [{"cost": 1.0}]})
    write(tmp_path, "a_example.json", {"runs": [{"pass_rate": 2.0}]})
    first = lint_tree(tmp_path)
    second = lint_tree(tmp_path)
    assert first == second
    assert [r["file"] for r in first["files"]] == ["a_example.json", "b_example.json"]
    assert first["schema"] == SCHEMA


def test_tree_counts_out_of_scope_files_without_findings(tmp_path):
    write(tmp_path, "nav_example.json", {"links": []})
    report = lint_tree(tmp_path)
    assert report["counts"]["out_of_scope"] == 1
    assert report["counts"]["errors"] == 0


def test_main_exit_codes(tmp_path, capsys):
    clean = write(tmp_path, "clean_example.json", CLEAN)
    dirty = write(tmp_path, "dirty_example.json", {"runs": [{"cost": 1.0}]})
    assert main(["--root", str(tmp_path), "--json"]) == 1
    capsys.readouterr()
    assert main(["--root", str(clean.parent), "--only", clean.name, "--json"]) == 0
    capsys.readouterr()
    assert main(["--root", str(dirty.parent), "--only", dirty.name, "--json"]) == 1
    capsys.readouterr()
    assert main(["--root", str(tmp_path / "missing")]) == 2
    assert main(["--root", str(tmp_path), "--only", "nope.json"]) == 2


def test_advisories_alone_pass_unless_strict(tmp_path, capsys):
    write(tmp_path, "adv_example.json", {"seed": 1, "n": 10, "runs": [{"pass_rate": 0.5}, {"pass_rate": 0.4, "n": 10}]})
    assert main(["--root", str(tmp_path), "--json"]) == 0
    capsys.readouterr()
    assert main(["--root", str(tmp_path), "--json", "--strict-advisories"]) == 1


def test_banned_tree_is_refused_before_any_read():
    assert main(["--root", "/home/jonathon/ZWork"]) == 3
    assert main(["--root", "/home/jonathon/Probate"]) == 3


def test_unparseable_json_is_reported_not_skipped(tmp_path):
    path = tmp_path / "broken_example.json"
    path.write_text("{not json", encoding="utf-8")
    record = lint_file(path)
    assert record["in_scope"] is False
    assert record["findings"][0]["law"] == "E0"
