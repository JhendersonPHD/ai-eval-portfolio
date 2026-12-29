import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from bootstrap_delta import _norm_ppf, analyze, generate, load_jsonl

CLI = Path(__file__).parent / "bootstrap_delta.py"


def run_cli(*args, stdin=None):
    return subprocess.run([sys.executable, str(CLI), *args], capture_output=True,
                          text=True, input=stdin)


def test_norm_ppf_known_values():
    assert _norm_ppf(0.5) == pytest.approx(0.0, abs=1e-9)
    assert _norm_ppf(0.975) == pytest.approx(1.959964, abs=1e-6)
    assert _norm_ppf(0.025) == pytest.approx(-1.959964, abs=1e-6)
    assert _norm_ppf(0.001) == pytest.approx(-3.090232, abs=1e-6)


def test_constant_delta_ci_collapses():
    # Every delta exactly +0.2 -> all intervals collapse to 0.2, SE 0.
    pairs = [(0.5, 0.7)] * 20
    r = analyze(pairs, resamples=200, seed=42)
    assert r["observed_delta_b_minus_a"] == pytest.approx(0.2)
    assert r["bootstrap_se"] == 0.0 and r["fraction_resamples_positive"] == 1.0
    assert r["percentile_ci"]["low"] == pytest.approx(0.2)
    assert r["bca_ci"]["low"] == pytest.approx(0.2) and r["bca_ci"]["high"] == pytest.approx(0.2)
    with pytest.raises(ValueError):
        analyze([(0.5, 0.7)], resamples=200)
    with pytest.raises(ValueError):
        analyze(pairs, resamples=50)


def test_deterministic_and_interval_sanity():
    rows = generate(200, 42, "b_better")
    r1 = analyze(rows, resamples=500, seed=7)
    assert r1 == analyze(rows, resamples=500, seed=7)
    assert r1["observed_delta_b_minus_a"] > 0.05
    assert r1["percentile_ci"]["low"] > 0  # clearly better at n=200
    assert r1["bca_ci"]["low"] > 0
    assert r1["bootstrap_se"] > 0
    # Equal mode: CI should straddle 0 at n=200.
    r_eq = analyze(generate(200, 42, "equal"), resamples=500, seed=7)
    assert r_eq["percentile_ci"]["low"] < 0 < r_eq["percentile_ci"]["high"]


def test_load_aliases_and_errors(tmp_path):
    path = tmp_path / "rows.jsonl"
    path.write_text('{"a": 0.5, "b": 0.9}\n{"score_a": 1, "score_b": 0}\n')
    assert load_jsonl(str(path)) == [(0.5, 0.9), (1.0, 0.0)]
    bad = tmp_path / "bad.jsonl"
    bad.write_text('{"a_score": "high", "b_score": 0.5}\n')
    with pytest.raises(ValueError, match="finite number"):
        load_jsonl(str(bad))


def test_generate_directional_and_cli():
    assert analyze(generate(500, 42, "a_better"), resamples=200, seed=1)["observed_delta_b_minus_a"] < -0.05
    with pytest.raises(ValueError):
        generate(0, 1, "equal")
    stdin = '{"a_score": 0.5, "b_score": 0.7}\n' * 20
    r = run_cli("--input", "-", "--resamples", "200", "--json", stdin=stdin)
    assert r.returncode == 0 and json.loads(r.stdout)["observed_delta_b_minus_a"] == pytest.approx(0.2)
    r = run_cli("--input", "-", "--resamples", "200", "--interval", "bca", stdin=stdin)
    assert r.returncode == 0 and "bca_ci=" in r.stdout
    r = run_cli("--generate", "10", "--seed", "42", "--emit-jsonl")
    assert r.returncode == 0 and len(r.stdout.strip().splitlines()) == 10
    r = run_cli("--generate", "200", "--seed", "42", "--mode", "b_better", "--resamples", "200", "--json")
    assert r.returncode == 0 and json.loads(r.stdout)["percentile_ci"]["low"] > 0
    assert run_cli("--input", "/nonexistent.jsonl").returncode == 1
