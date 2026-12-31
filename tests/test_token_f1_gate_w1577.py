"""W1577: token_f1_gate hardened like rouge_l_gate (W1573).

min_f1 range/finite (pre-existing), plus: non-empty prediction/gold,
token_f1() type guard, CWE-209 zero-leak parser. Demo unchanged:
mean token F1=0.8364 (n=3 pairs), PASS.
"""
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "site" / "oss-tools"))
import token_f1_gate as gate  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def run(*args):
    return subprocess.run([sys.executable, "site/oss-tools/token_f1_gate.py", *args],
                          cwd=ROOT, capture_output=True, text=True)


def test_demo_unchanged():
    r = run("--demo")
    assert r.returncode == 0
    assert "mean token F1=0.8364 (n=3 pairs) min_f1=0.8" in r.stdout
    assert "PASS" in r.stdout


def test_min_f1_range_and_finite():
    for bad in (1.5, -0.1, float("inf"), float("nan")):
        with pytest.raises(ValueError):
            gate.score_token_f1(gate.demo_data(), bad)
    with pytest.raises(ValueError):
        gate.score_token_f1(gate.demo_data(), True)  # bool is not a number here


def test_empty_and_whitespace_pairs_rejected():
    with pytest.raises(ValueError):
        gate.score_token_f1([{"prediction": "", "gold": "x"}])
    with pytest.raises(ValueError):
        gate.score_token_f1([{"prediction": "x", "gold": "   "}])
    with pytest.raises(ValueError):
        gate.score_token_f1([])


def test_token_f1_type_guard_and_multiset():
    with pytest.raises(TypeError):
        gate.token_f1(None, "x")
    with pytest.raises(TypeError):
        gate.token_f1("x", 3)
    # multiplicity: "a a b" vs "a b" -> common 2, P=2/3, R=1.0
    assert gate.token_f1("a a b", "a b")["common"] == 2


def test_cli_bad_min_f1_and_zero_leak():
    r = run("--demo", "--min-f1", "1.5")
    assert r.returncode == 2
    r = run("--demo", "--min-f1", "SECRET-TOKEN-9")
    assert r.returncode == 2
    assert "SECRET-TOKEN-9" not in r.stderr
    assert "withheld" in r.stderr
