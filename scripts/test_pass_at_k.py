import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import pass_at_k as pk  # noqa: E402

CLI = Path(__file__).parent / "pass_at_k.py"


def run_cli(tmp_path, records, *extra, stdin=False):
    if stdin:
        data = "".join(json.dumps(r) + "\n" for r in records)
        return subprocess.run([sys.executable, str(CLI), "--input", "-", "--json", *extra],
                              input=data, capture_output=True, text=True)
    path = tmp_path / "trials.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
    return subprocess.run([sys.executable, str(CLI), "--input", str(path), "--json", *extra],
                          capture_output=True, text=True)


def test_pass_at_1_equals_c_over_n():
    assert pk.pass_at_k(10, 3, 1) == pytest.approx(0.3)
    assert pk.pass_at_k(10, 0, 1) == pytest.approx(0.0)
    assert pk.pass_at_k(10, 10, 1) == pytest.approx(1.0)


def test_known_pass_at_k_values():
    # n=10, c=1, k=2: 1 - C(9,2)/C(10,2) = 1 - 36/45 = 0.2
    assert pk.pass_at_k(10, 1, 2) == pytest.approx(0.2)
    # n=4, c=2, k=2: 1 - C(2,2)/C(4,2) = 1 - 1/6 = 5/6
    assert pk.pass_at_k(4, 2, 2) == pytest.approx(5 / 6)
    # n=10, c=1, k=9: 1 - C(9,9)/C(10,9) = 1 - 1/10 = 0.9
    assert pk.pass_at_k(10, 1, 9) == pytest.approx(0.9)


def test_k_beyond_failures_gives_one():
    assert pk.pass_at_k(10, 1, 10) == pytest.approx(1.0)  # C(9,10)=0
    assert pk.pass_at_k(10, 5, 6) == pytest.approx(1.0)  # C(5,6)=0


def test_analyze_means_across_problems():
    r = pk.analyze([(10, 10), (10, 0)], [1, 10])
    assert r["mean_pass_at_k"]["1"] == pytest.approx(0.5)
    assert r["mean_pass_at_k"]["10"] == pytest.approx(0.5)
    assert r["problems"] == 2
    assert r["schema"] == "continuous/pass-at-k/v1"


def test_cli_aliases_and_ks(tmp_path):
    proc = run_cli(tmp_path, [{"total": 10, "correct": 1}, {"trials": 10, "passed": 10}],
                   "--ks", "1,2", stdin=True)
    assert proc.returncode == 0, proc.stderr
    out = json.loads(proc.stdout)
    assert out["mean_pass_at_k"]["1"] == pytest.approx(0.55)  # (0.1 + 1.0)/2
    assert out["mean_pass_at_k"]["2"] == pytest.approx(0.6)  # (0.2 + 1.0)/2


def test_cli_custom_fields_and_threshold(tmp_path):
    data = [{"trials_total": 10, "num_correct": 3}]
    base = ("--n-field", "trials_total", "--c-field", "num_correct")
    assert run_cli(tmp_path, data, *base, "--min-pass-at-k", "0.3", stdin=True).returncode == 0
    assert run_cli(tmp_path, data, *base, "--min-pass-at-k", "0.4", stdin=True).returncode == 2


def test_validation_errors(tmp_path):
    assert run_cli(tmp_path, [{"n": 10, "c": 11}]).returncode == 1
    assert run_cli(tmp_path, [{"n": 0, "c": 0}]).returncode == 1
    assert run_cli(tmp_path, [{"n": 10.5, "c": 1}]).returncode == 1
    assert run_cli(tmp_path, [{"n": 10, "c": 1}], "--ks", "11").returncode == 1
    assert run_cli(tmp_path, []).returncode == 1
    with pytest.raises(ValueError):
        pk.pass_at_k(5, 1, 0)


def test_text_smoke(tmp_path):
    path = tmp_path / "t.jsonl"
    path.write_text(json.dumps({"n": 10, "c": 10}) + "\n", encoding="utf-8")
    proc = subprocess.run([sys.executable, str(CLI), "--input", str(path)], capture_output=True, text=True)
    assert proc.returncode == 0 and "pass@1=1.0000" in proc.stdout
