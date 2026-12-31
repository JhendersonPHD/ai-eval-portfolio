import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from ablation_sort_cli import (  # noqa: E402
    AblationError,
    main,
    parse_markdown_table,
    pareto_optimal,
    process,
    sort_rows,
)

TABLE = """\
# Ablation

| Variant | Accuracy | Latency ms |
|---|---|---|
| baseline | 0.80 | 120 |
| no-retry | 0.85 | 90 |
| no-cache | 0.85 | 200 |
| full | 0.90 | 150 |
| broken |  | 50 |
"""

HEADER = ["Variant", "Accuracy", "Latency ms"]


def _rows():
    return parse_markdown_table(TABLE)[1]


def test_multi_metric_sort_desc_then_asc():
    sorted_rows = sort_rows(HEADER, _rows(),
                            [("Accuracy", "desc"), ("Latency ms", "asc")])
    assert [r[0] for r in sorted_rows] == [
        "full", "no-retry", "no-cache", "baseline", "broken"]


def test_tiebreak_is_name_not_input_order():
    reversed_table = TABLE.replace(
        "| no-retry | 0.85 | 90 |", "| TMP | 0.85 | 90 |").replace(
        "| no-cache | 0.85 | 200 |", "| no-retry | 0.85 | 90 |").replace(
        "| TMP | 0.85 | 90 |", "| no-cache | 0.85 | 200 |")
    header, rows = parse_markdown_table(reversed_table)
    sorted_rows = sort_rows(header, rows, [("Accuracy", "desc")])
    # Equal accuracy: name ascending, regardless of input order.
    assert [r[0] for r in sorted_rows if r[1] == "0.85"] == ["no-cache", "no-retry"]


def test_missing_last_in_both_directions():
    for direction in ("asc", "desc"):
        names = [r[0] for r in sort_rows(HEADER, _rows(),
                                         [("Accuracy", direction)])]
        assert names[-1] == "broken"


def test_percent_and_comma_numbers_sort_numerically():
    header, rows = parse_markdown_table(
        "| V | Score |\n|---|---|\n| a | 9% |\n| b | 1,000 |\n| c | 10% |\n")
    assert [r[0] for r in sort_rows(header, rows, [("Score", "desc")])] == ["b", "c", "a"]


def test_pareto_front_max_accuracy_min_latency():
    optimal = pareto_optimal(HEADER, _rows(),
                             [("Accuracy", "max"), ("Latency ms", "min")])
    # no-retry dominates baseline & no-cache; full trades latency for accuracy.
    assert { _rows()[i][0] for i in optimal } == {"no-retry", "full"}


def test_pareto_duplicates_do_not_dominate_each_other():
    header, rows = parse_markdown_table(
        "| V | Score |\n|---|---|\n| a | 1 |\n| b | 1 |\n| c | 0 |\n")
    assert pareto_optimal(header, rows, [("Score", "max")]) == {0, 1}


def test_pareto_missing_metric_never_optimal():
    optimal = pareto_optimal(HEADER, _rows(), [("Accuracy", "max")])
    assert "broken" not in {_rows()[i][0] for i in optimal}


def test_process_renders_pareto_column_and_preserves_cells():
    rendered, _ = process(TABLE, [("Accuracy", "desc")],
                          [("Accuracy", "max"), ("Latency ms", "min")])
    lines = rendered.strip().splitlines()
    assert lines[0] == "| Variant | Accuracy | Latency ms | Pareto |"
    assert lines[2] == "| full | 0.90 | 150 | ★ |"
    assert lines[3] == "| no-cache | 0.85 | 200 |  |"
    assert lines[4] == "| no-retry | 0.85 | 90 | ★ |"
    assert "| broken |  | 50 |  |" in lines


def test_parse_skips_fenced_table_and_escaped_pipes():
    header, rows = parse_markdown_table(
        "```\n| fake | 1 |\n|---|---|\n| x | 2 |\n```\n\n"
        "| V | Note |\n|---|---|\n| a \\| b | ok |\n")
    assert header == ["V", "Note"]
    assert rows == [["a | b", "ok"]]


def test_errors_unknown_column_and_no_table():
    with pytest.raises(AblationError):
        sort_rows(HEADER, _rows(), [("Nope", "asc")])
    with pytest.raises(AblationError):
        parse_markdown_table("no table here\n")
    with pytest.raises(AblationError):
        process(TABLE, ["Accuracy"], [])


def test_cli_file_json_and_stdin(tmp_path):
    table = tmp_path / "ablation.md"
    table.write_text(TABLE)
    assert main([str(table), "--sort", "Accuracy:desc", "--json"]) == 0
    # stdin path via subprocess (main reads sys.stdin; test file path above
    # plus a subprocess stdin run for the '-' branch)
    result = subprocess.run(
        [sys.executable, str(Path(__file__).parent / "ablation_sort_cli.py"),
         "-", "--sort", "Latency ms:asc"],
        input=TABLE, capture_output=True, text=True)
    assert result.returncode == 0
    assert result.stdout.splitlines()[2].startswith("| broken |")


def test_cli_bad_input_exit_2(tmp_path):
    table = tmp_path / "bad.md"
    table.write_text("no table\n")
    assert main([str(table)]) == 2
    assert main([str(tmp_path / "missing.md")]) == 2


def test_json_output_shape(tmp_path, capsys):
    table = tmp_path / "ablation.md"
    table.write_text(TABLE)
    assert main([str(table), "--sort", "Accuracy:desc", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload[0]["Variant"] == "full"
    assert payload[-1]["Variant"] == "broken"
