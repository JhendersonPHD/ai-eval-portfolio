import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from mcnemar_paired import analyze, generate, load_jsonl

CLI = Path(__file__).parent / "mcnemar_paired.py"


def run_cli(*args, stdin=None):
    return subprocess.run([sys.executable, str(CLI), *args], capture_output=True,
                          text=True, input=stdin)


def test_hand_computed_exact_and_chi2():
    # 9 a-only, 1 b-only: exact p = 2*(C(10,0)+C(10,1))/1024 = 22/1024.
    pairs = [(1, 0)] * 9 + [(0, 1)] + [(1, 1)] * 5 + [(0, 0)] * 5
    r = analyze(pairs)
    assert (r["a_only"], r["b_only"], r["both_correct"], r["neither_correct"]) == (9, 1, 5, 5)
    assert r["accuracy_a"] == pytest.approx(14 / 20) and r["accuracy_b"] == pytest.approx(6 / 20)
    assert r["accuracy_diff_a_minus_b"] == pytest.approx(0.4)
    assert r["odds_ratio_a_only_over_b_only"] == pytest.approx(9.0)
    assert r["p_exact"] == pytest.approx(22 / 1024)
    assert r["chi2_statistic"] == pytest.approx(6.4)  # (9-1)^2/10
    assert r["chi2_corrected_statistic"] == pytest.approx(4.9)  # (8-1)^2/10
    assert r["p_chi2"] < r["p_chi2_corrected"] < r["p_exact"] or r["p_chi2"] < 0.05
    assert r["significant"] is True
    # No discordance -> p=1, chi2=0, odds ratio 1.0.
    r2 = analyze([(1, 1), (0, 0)])
    assert r2["p_exact"] == 1.0 and r2["chi2_statistic"] == 0.0 and r2["odds_ratio_a_only_over_b_only"] == 1.0
    # b_only=0, a_only>0 -> infinite odds ratio.
    assert analyze([(1, 0)])["odds_ratio_a_only_over_b_only"] == float("inf")
    with pytest.raises(ValueError):
        analyze([])
    with pytest.raises(ValueError):
        analyze(pairs, method="bogus")


def test_load_paired_and_long(tmp_path):
    paired = tmp_path / "paired.jsonl"
    paired.write_text('{"a": 1, "b": 0}\n{"model_a_correct": true, "correct_b": false}\n')
    assert load_jsonl(str(paired)) == ([(1, 0), (1, 0)], None)
    long = tmp_path / "long.jsonl"
    long.write_text('{"item_id": "q1", "model": "B", "correct": false}\n'
                    '{"item_id": "q1", "model": "A", "correct": true}\n'
                    '{"item_id": "q2", "model": "A", "correct": true}\n'
                    '{"item_id": "q2", "model": "B", "correct": true}\n')
    pairs, names = load_jsonl(str(long))
    assert names == ("A", "B") and pairs == [(1, 0), (1, 1)]
    incomplete = tmp_path / "incomplete.jsonl"
    incomplete.write_text('{"item_id": "q1", "model": "A", "correct": true}\n')
    with pytest.raises(ValueError, match="exactly 2 models"):
        load_jsonl(str(incomplete))
    mixed = tmp_path / "mixed.jsonl"
    mixed.write_text('{"a_correct": true, "b_correct": false}\n{"item_id": "q1", "model": "A", "correct": true}\n')
    with pytest.raises(ValueError, match="mixed"):
        load_jsonl(str(mixed))


def test_generate_deterministic_and_directional():
    rows = generate(2000, 42, "a_better")
    assert rows == generate(2000, 42, "a_better") and len(rows) == 2000
    assert analyze(rows)["accuracy_a"] > analyze(rows)["accuracy_b"]
    assert analyze(generate(2000, 42, "equal"))["accuracy_a"] == pytest.approx(
        analyze(generate(2000, 42, "equal"))["accuracy_b"], abs=0.05)
    with pytest.raises(ValueError):
        generate(0, 1, "equal")
    with pytest.raises(ValueError):
        generate(10, 1, "bogus")


def test_cli_json_methods_threshold_stdin_emit():
    stdin = '{"a_correct": true, "b_correct": false}\n' * 9 + '{"a_correct": false, "b_correct": true}\n'
    r = run_cli("--input", "-", "--json", stdin=stdin)
    assert r.returncode == 2 and json.loads(r.stdout)["p_exact"] == pytest.approx(22 / 1024)
    r = run_cli("--input", "-", "--method", "chi2", "--alpha", "0.01", stdin=stdin)
    assert r.returncode == 0  # chi2 p ~0.011 > 0.01
    r = run_cli("--input", "-", "--alpha", "0.5", stdin=stdin)
    assert r.returncode == 2
    r = run_cli("--generate", "20", "--seed", "42", "--emit-jsonl")
    assert r.returncode == 0 and len(r.stdout.strip().splitlines()) == 20
    r = run_cli("--generate", "2000", "--seed", "42", "--mode", "a_better", "--json")
    assert r.returncode == 2 and json.loads(r.stdout)["accuracy_a"] > json.loads(r.stdout)["accuracy_b"]
    assert run_cli("--input", "/nonexistent.jsonl").returncode == 1
