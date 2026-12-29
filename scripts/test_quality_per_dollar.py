import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from quality_per_dollar import analyze, generate, load_jsonl

CLI = Path(__file__).parent / "quality_per_dollar.py"


def run_cli(*args, stdin=None):
    return subprocess.run([sys.executable, str(CLI), *args], capture_output=True,
                          text=True, input=stdin)


def _rows():
    return [
        {"model": "cheap", "quality": 0.5, "cost": 0.001, "latency_s": 0.1},
        {"model": "premium", "quality": 0.95, "cost": 0.01, "latency_s": 2.0},
        {"model": "mid", "quality": 0.8, "cost": 0.002, "latency_s": 0.5},
    ]


def test_hand_computed_metrics_and_ranking():
    result = analyze(_rows())
    by = {r["model"]: r for r in result["ranked"]}
    assert by["cheap"]["quality_per_dollar"] == pytest.approx(500.0)
    assert by["cheap"]["quality_per_second"] == pytest.approx(5.0)
    assert by["premium"]["quality_per_dollar"] == pytest.approx(95.0)
    # qpd ranking: cheap > mid (400) > premium (95), despite premium quality.
    assert [r["model"] for r in result["ranked"]] == ["cheap", "mid", "premium"]
    assert [r["model"] for r in analyze(_rows(), "qps")["ranked"]] == ["cheap", "mid", "premium"]
    assert [r["model"] for r in analyze(_rows(), "quality")["ranked"]] == ["premium", "mid", "cheap"]
    with pytest.raises(ValueError):
        analyze(_rows(), "bogus")
    with pytest.raises(ValueError):
        analyze([])


def test_duplicate_rows_averaged():
    rows = _rows() + [{"model": "cheap", "quality": 0.7, "cost": 0.003, "latency_s": 0.3}]
    by = {r["model"]: r for r in analyze(rows)["ranked"]}
    assert by["cheap"]["n"] == 2
    assert by["cheap"]["quality"] == pytest.approx(0.6)
    assert by["cheap"]["cost_per_query"] == pytest.approx(0.002)
    assert by["cheap"]["quality_per_dollar"] == pytest.approx(300.0)


def test_load_aliases_and_validation(tmp_path):
    path = tmp_path / "rows.jsonl"
    path.write_text('{"system": "a", "accuracy": 0.9, "cost_per_query": 0.01, "latency": 1.5}\n'
                    '{"name": "b", "score": 0.5, "cost_usd": 0.001, "seconds": 0.2}\n')
    assert load_jsonl(str(path)) == [
        {"model": "a", "quality": 0.9, "cost": 0.01, "latency_s": 1.5},
        {"model": "b", "quality": 0.5, "cost": 0.001, "latency_s": 0.2},
    ]
    for bad, match in [('{"model": "a", "quality": 1.2, "cost": 1, "latency_s": 1}', "quality"),
                       ('{"model": "a", "quality": 0.5, "cost": 0, "latency_s": 1}', "cost"),
                       ('{"model": "a", "quality": 0.5, "cost": 1, "latency_s": -1}', "latency"),
                       ('{"model": "a", "quality": 0.5, "cost": 1}', "latency")]:
        p = tmp_path / "bad.jsonl"
        p.write_text(bad + "\n")
        with pytest.raises(ValueError, match=match):
            load_jsonl(str(p))

def test_generate_deterministic_and_ordering():
    rows = generate(100, 42)
    assert rows == generate(100, 42) and len(rows) == 300
    result = analyze(rows)
    assert [r["model"] for r in result["ranked"]] == ["cheap-fast", "balanced", "premium-slow"]
    assert result["ranked"][0]["model"] == "cheap-fast"  # qpd ~3000 vs ~400 vs ~47
    with pytest.raises(ValueError):
        generate(0, 1)


def test_cli_json_plain_threshold_stdin_emit():
    stdin = ('{"model": "cheap", "quality": 0.5, "cost": 0.001, "latency_s": 0.1}\n'
             '{"model": "premium", "quality": 0.95, "cost": 0.01, "latency_s": 2.0}\n')
    r = run_cli("--input", "-", "--json", stdin=stdin)
    assert r.returncode == 0 and json.loads(r.stdout)["ranked"][0]["model"] == "cheap"
    r = run_cli("--input", "-", "--min-qpd", "1000", stdin=stdin)
    assert r.returncode == 2 and "#1 cheap:" in r.stdout
    r = run_cli("--input", "-", "--min-qpd", "100", stdin=stdin)
    assert r.returncode == 0
    r = run_cli("--generate", "10", "--seed", "42", "--emit-jsonl")
    assert r.returncode == 0 and len(r.stdout.strip().splitlines()) == 30
    r = run_cli("--generate", "100", "--seed", "42", "--rank-by", "quality", "--json")
    assert json.loads(r.stdout)["ranked"][0]["model"] == "premium-slow"
    assert run_cli("--input", "/nonexistent.jsonl").returncode == 1
