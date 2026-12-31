"""Wave 1573 (et1): rouge_l_gate hardening — min_f1 range, zero-leak, empty pairs."""
import json, subprocess, sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "site" / "oss-tools"))
from rouge_l_gate import rouge_l, score_rouge_l  # noqa: E402

GOOD = [{"prediction": "the cat sat on the mat",
         "reference": "the cat sat on the mat"}]


def test_demo_still_passes():
    r = subprocess.run([sys.executable, "site/oss-tools/rouge_l_gate.py", "--demo", "--json"],
                       cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0
    assert json.loads(r.stdout)["mean_f1"] == 0.5833


def test_min_f1_range_enforced():
    for bad in (-0.1, 1.1, float("nan"), float("inf"), True, "0.5"):
        with pytest.raises(ValueError):
            score_rouge_l(GOOD, bad)
    assert score_rouge_l(GOOD, 1.0)["passes"] is True
    assert score_rouge_l(GOOD, 0.0)["passes"] is True


def test_empty_and_whitespace_pairs_rejected():
    for pair in ({"prediction": "", "reference": "x"},
                 {"prediction": "   ", "reference": "x"},
                 {"prediction": "x", "reference": ""},
                 {"prediction": 42, "reference": "x"}):
        with pytest.raises(ValueError):
            score_rouge_l([pair])


def test_rouge_l_type_guard():
    with pytest.raises(ValueError):
        rouge_l(None, "x")  # type: ignore[arg-type]


def test_cli_min_f1_out_of_range_exit_2(tmp_path):
    p = tmp_path / "pairs.json"
    p.write_text(json.dumps(GOOD))
    r = subprocess.run([sys.executable, "site/oss-tools/rouge_l_gate.py",
                        "--input", str(p), "--min-f1", "1.5"],
                       cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 2 and "min_f1" in r.stderr


def test_cli_bad_flag_value_withheld(tmp_path):
    r = subprocess.run([sys.executable, "site/oss-tools/rouge_l_gate.py",
                        "--demo", "--min-f1", "SECRETVALUE"],
                       cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 2
    assert "SECRETVALUE" not in r.stdout + r.stderr


def test_cli_json_output_zero_leak(tmp_path):
    p = tmp_path / "pairs.json"
    p.write_text(json.dumps([{"prediction": "canary-token-xyz",
                              "reference": "canary-token-xyz"}]))
    r = subprocess.run([sys.executable, "site/oss-tools/rouge_l_gate.py",
                        "--input", str(p), "--json"],
                       cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0
    assert "canary-token-xyz" not in r.stdout
    assert json.loads(r.stdout)["mean_f1"] == 1.0
