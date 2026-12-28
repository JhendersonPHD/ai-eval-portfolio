import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import pareto_frontier as cli  # noqa: E402

ROWS = [
    {"model": "cheap", "accuracy": 0.70, "cost_per_1m_tokens": 1.0},
    {"model": "mid", "accuracy": 0.85, "cost_per_1m_tokens": 5.0},
    {"model": "expensive", "accuracy": 0.90, "cost_per_1m_tokens": 20.0},
    {"model": "dominated", "accuracy": 0.80, "cost_per_1m_tokens": 6.0},   # mid: cheaper + better
    {"model": "same-cost-worse", "accuracy": 0.60, "cost_per_1m_tokens": 1.0},
    {"model": "same-acc-pricey", "accuracy": 0.85, "cost_per_1m_tokens": 9.0},
]


def test_frontier_membership_and_order():
    front, dominated = cli.frontier(ROWS)
    assert [r["model"] for r in front] == ["cheap", "mid", "expensive"]
    assert {r["model"] for r in dominated} == {"dominated", "same-cost-worse", "same-acc-pricey"}


def test_identical_cost_and_accuracy_both_frontier():
    rows = [{"model": "a", "accuracy": 0.8, "cost_per_1m_tokens": 2.0},
            {"model": "b", "accuracy": 0.8, "cost_per_1m_tokens": 2.0}]
    front, dominated = cli.frontier(rows)
    assert len(front) == 2 and dominated == []


def test_selectors():
    assert cli.select(cli.frontier(ROWS)[0], max_cost=5.0, min_accuracy=None)["model"] == "mid"
    assert cli.select(cli.frontier(ROWS)[0], max_cost=0.5, min_accuracy=None) is None
    assert cli.select(cli.frontier(ROWS)[0], max_cost=None, min_accuracy=0.85)["model"] == "expensive"
    assert cli.select(cli.frontier(ROWS)[0], max_cost=5.0, min_accuracy=0.85)["model"] == "mid"
    assert cli.select(cli.frontier(ROWS)[0], max_cost=5.0, min_accuracy=0.99) is None


def _write(tmp_path, rows):
    f = tmp_path / "models.jsonl"
    f.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    return f


def test_cli_json_and_plain(tmp_path):
    f = _write(tmp_path, ROWS)
    j = subprocess.run([sys.executable, str(Path(cli.__file__)), "--input", str(f),
                        "--max-cost", "5", "--json"], capture_output=True, text=True)
    assert j.returncode == 0, j.stderr
    payload = json.loads(j.stdout)
    assert payload["schema"] == "continuous/pareto-frontier/v1"
    assert [r["model"] for r in payload["frontier"]] == ["cheap", "mid", "expensive"]
    assert payload["selected"]["model"] == "mid"
    plain = subprocess.run([sys.executable, str(Path(cli.__file__)), "--input", str(f)],
                           capture_output=True, text=True)
    assert plain.returncode == 0 and "FRONTIER mid" in plain.stdout
    assert "selected: None" in plain.stdout


def test_cli_no_match_exit_2_and_errors(tmp_path):
    f = _write(tmp_path, ROWS)
    r = subprocess.run([sys.executable, str(Path(cli.__file__)), "--input", str(f),
                        "--max-cost", "0.5"], capture_output=True, text=True)
    assert r.returncode == 2
    assert subprocess.run([sys.executable, str(Path(cli.__file__)), "--input",
                           str(tmp_path / "nope.jsonl")], capture_output=True, text=True).returncode == 1
    for rows in ([{"model": "x", "accuracy": 1.2, "cost_per_1m_tokens": 1.0}],
                 [{"model": "x", "accuracy": 0.5, "cost_per_1m_tokens": -1.0}],
                 [{"model": "x", "accuracy": 0.5}],
                 [{"model": "x", "accuracy": 0.5, "cost_per_1m_tokens": 1.0},
                  {"model": "x", "accuracy": 0.6, "cost_per_1m_tokens": 2.0}]):
        assert subprocess.run([sys.executable, str(Path(cli.__file__)), "--input",
                               str(_write(tmp_path, rows))], capture_output=True, text=True).returncode == 1
