import json
import pytest
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import pareto_tokens as cli  # noqa: E402

ROWS = [
    {"model": "cheap", "accuracy": 0.70, "tokens_per_query": 100.0, "n_runs": 1},
    {"model": "mid", "accuracy": 0.85, "tokens_per_query": 500.0, "n_runs": 1},
    {"model": "expensive", "accuracy": 0.90, "tokens_per_query": 2000.0, "n_runs": 1},
    {"model": "wasteful", "accuracy": 0.80, "tokens_per_query": 600.0, "n_runs": 1},
]


def test_frontier_dominated_knee_and_marginal():
    r = cli.analyze(ROWS)
    assert [x["model"] for x in r["frontier"]] == ["cheap", "mid", "expensive"]
    assert r["dominated"] == [{"model": "wasteful", "accuracy": 0.80,
                               "tokens_per_query": 600.0, "dominators": ["mid"]}]
    assert r["knee"] == "mid"  # farthest above chord in normalized space
    assert r["marginal_gains"][0]["from"] == "cheap" and r["marginal_gains"][0]["to"] == "mid"
    assert r["marginal_gains"][0]["accuracy_per_1k_extra_tokens"] == pytest.approx(1000 * 0.15 / 400)
    assert r["selected"] is None


def test_selectors_and_exit_semantics():
    assert cli.analyze(ROWS, max_tokens=600)["selected"]["model"] == "mid"
    assert cli.analyze(ROWS, min_accuracy=0.88)["selected"]["model"] == "expensive"
    assert cli.analyze(ROWS, max_tokens=50)["selected"] is None


def test_two_point_frontier_has_no_knee():
    r = cli.analyze(ROWS[:2])
    assert [x["model"] for x in r["frontier"]] == ["cheap", "mid"] and r["knee"] is None


def test_load_aliases_percent_and_duplicate_aggregation(tmp_path):
    data = tmp_path / "rows.jsonl"
    data.write_text('{"model": "dup", "acc": 80, "mean_tokens": 100}\n'
                    '{"model": "dup", "score": 0.90, "tokens": 300}\n'
                    '{"model": "solo", "accuracy": 0.5, "avg_tokens": 10}\n', encoding="utf-8")
    rows = cli.load_jsonl(str(data))
    assert rows[0]["accuracy"] == pytest.approx(0.85) and rows[0]["tokens_per_query"] == 200.0 and rows[0]["n_runs"] == 2
    bad = tmp_path / "bad.jsonl"
    bad.write_text('{"model": "x", "accuracy": 150, "tokens_per_query": 1}\n', encoding="utf-8")
    try:
        cli.load_jsonl(str(bad))
    except ValueError as exc:
        assert "line 1" in str(exc)
    else:
        raise AssertionError("expected ValueError")


def test_cli_json_plain_selector_exit2_and_stdin(tmp_path):
    data = tmp_path / "rows.jsonl"
    data.write_text("\n".join(json.dumps({k: v for k, v in r.items() if k != "n_runs"}) for r in ROWS),
                    encoding="utf-8")
    j = subprocess.run([sys.executable, str(Path(cli.__file__)), "--input", str(data), "--json"],
                       capture_output=True, text=True)
    assert j.returncode == 0 and json.loads(j.stdout)["schema"] == "continuous/pareto-tokens/v1"
    plain = subprocess.run([sys.executable, str(Path(cli.__file__)), "--input", str(data),
                            "--max-tokens", "600"], capture_output=True, text=True)
    assert plain.returncode == 0 and "selected=mid" in plain.stdout
    none = subprocess.run([sys.executable, str(Path(cli.__file__)), "--input", str(data),
                           "--max-tokens", "50"], capture_output=True, text=True)
    assert none.returncode == 2
    stdin = subprocess.run([sys.executable, str(Path(cli.__file__)), "--input", "-"],
                           input='{"model": "only", "accuracy": 0.9, "tokens_per_query": 10}\n',
                           capture_output=True, text=True)
    assert stdin.returncode == 0 and "frontier: only" in stdin.stdout
