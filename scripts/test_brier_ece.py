import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from brier_ece import analyze, generate, load_jsonl

CLI = Path(__file__).parent / "brier_ece.py"


def run_cli(*args, stdin=None):
    return subprocess.run([sys.executable, str(CLI), *args], capture_output=True,
                          text=True, input=stdin)


def test_hand_computed_brier_logloss_ece():
    # (0.9,1),(0.1,0): Brier = (0.01+0.01)/2 = 0.01; log-loss = -ln(0.9).
    result = analyze([(0.9, 1), (0.1, 0)], bins=10)
    assert result["brier_score"] == pytest.approx(0.01)
    assert result["log_loss"] == pytest.approx(-__import__("math").log(0.9))
    assert result["accuracy"] == 1.0 and result["mean_confidence"] == pytest.approx(0.5)
    # Each row alone in its bin: gaps 0.1 each -> ECE 0.1, MCE 0.1.
    assert result["ece"] == pytest.approx(0.1) and result["mce"] == pytest.approx(0.1)
    assert sum(b["n"] for b in result["bins_detail"]) == 2
    assert result["bins_detail"][9]["n"] == 1 and result["bins_detail"][1]["n"] == 1
    # Perfectly calibrated single bin (bins=1): mean conf 0.5 == freq 0.5.
    assert analyze([(0.5, 1), (0.5, 0)], bins=1)["ece"] == 0.0
    # Confidence 1.0 lands in last bin, not out of range.
    assert analyze([(1.0, 1)], bins=10)["bins_detail"][9]["n"] == 1
    with pytest.raises(ValueError):
        analyze([])
    with pytest.raises(ValueError):
        analyze([(0.5, 1)], bins=0)


def test_load_aliases_and_errors(tmp_path):
    path = tmp_path / "rows.jsonl"
    path.write_text('{"prob": 0.8, "correct": true}\n{"p": 0.2, "ok": 0}\n'
                    '{"probability": 0.6, "passed": "yes"}\n')
    assert load_jsonl(str(path)) == [(0.8, 1), (0.2, 0), (0.6, 1)]
    for bad, match in [('{"confidence": 1.2, "label": 1}', "confidence"),
                       ('{"confidence": 0.5, "label": 2}', "label"),
                       ('{"label": 1}', "confidence")]:
        p = tmp_path / "bad.jsonl"
        p.write_text(bad + "\n")
        with pytest.raises(ValueError, match=match):
            load_jsonl(str(p))


def test_generate_deterministic_and_calibration_ordering():
    rows = generate(2000, 42, "calibrated")
    assert rows == generate(2000, 42, "calibrated") and len(rows) == 2000
    assert all(0.0 <= c <= 1.0 and y in (0, 1) for c, y in rows)
    ece_cal = analyze(generate(2000, 42, "calibrated"))["ece"]
    ece_over = analyze(generate(2000, 42, "overconfident"))["ece"]
    ece_under = analyze(generate(2000, 42, "underconfident"))["ece"]
    assert ece_cal < ece_over and ece_cal < ece_under
    with pytest.raises(ValueError):
        generate(0, 1, "calibrated")
    with pytest.raises(ValueError):
        generate(10, 1, "bogus")


def test_cli_json_plain_thresholds_stdin_emit():
    stdin = '{"confidence": 0.9, "label": 1}\n{"confidence": 0.1, "label": 0}\n'
    r = run_cli("--input", "-", "--json", stdin=stdin)
    assert r.returncode == 0
    assert json.loads(r.stdout)["brier_score"] == pytest.approx(0.01)
    r = run_cli("--input", "-", "--max-ece", "0.05", stdin=stdin)
    assert r.returncode == 2 and "brier=0.0100" in r.stdout
    r = run_cli("--input", "-", "--max-brier", "0.02", "--max-ece", "0.2", stdin=stdin)
    assert r.returncode == 0
    r = run_cli("--generate", "20", "--seed", "42", "--emit-jsonl")
    assert r.returncode == 0 and len(r.stdout.strip().splitlines()) == 20
    r = run_cli("--generate", "500", "--seed", "42", "--mode", "overconfident", "--json")
    assert r.returncode == 0 and json.loads(r.stdout)["n"] == 500
    assert run_cli("--input", "/nonexistent.jsonl").returncode == 1
