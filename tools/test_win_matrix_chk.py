import json, subprocess, sys
from pathlib import Path
import pytest
from tools.win_matrix_chk import audit, ingest

CLI = Path(__file__).with_name("win_matrix_chk.py")

def run(obj, *extra):
    return subprocess.run([sys.executable, str(CLI), "-", *extra],
                          input=json.dumps(obj), capture_output=True, text=True)

SYM = {"labels": ["A", "B", "C"],
       "matrix": [[0, 5, 5], [5, 0, 5], [5, 5, 0]],
       "ties": [[0, 0, 0], [0, 0, 0], [0, 0, 0]]}
BIASED = {"labels": ["A", "B"],
          "matrix": [[0, 9], [1, 0]], "ties": [[0, 0], [0, 0]]}

def test_symmetric_passes_zero_skew():
    r = audit(*ingest(json.dumps(SYM)))
    assert r["ok"] and r["overall_skew"] == 0.0 and r["max_abs_skew"] == 0.0

def test_position_bias_detected():
    r = audit(*ingest(json.dumps(BIASED)))
    assert not r["ok"] and r["pairs"][0]["skew"] == 0.8 and r["overall_skew"] == 0.8

def test_ties_dilute_skew_and_min_n_excludes():
    obj = {"labels": ["A", "B"], "matrix": [[0, 9], [1, 0]], "ties": [[0, 8], [0, 0]]}
    r = audit(*ingest(json.dumps(obj)))
    assert r["pairs"][0]["skew"] == pytest.approx(8 / 18)
    assert audit(*ingest(json.dumps(BIASED)), min_n=11)["ok"] is True

def test_cli_exit_codes_and_validation():
    assert run(SYM).returncode == 0
    assert run(BIASED).returncode == 1
    assert run(BIASED, "--max-skew", "0.9").returncode == 0
    assert run({"labels": ["A", "A"], "matrix": [[0, 1], [1, 0]]}).returncode == 2
    assert run({"labels": ["A", "B"], "matrix": [[1, 1], [1, 0]]}).returncode == 2
    assert run({"labels": ["A", "B"], "matrix": [[0, -1], [1, 0]]}).returncode == 2
