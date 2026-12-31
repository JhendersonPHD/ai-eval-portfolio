import json, sys
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).parent))
from ece_adaptive import analyze, generate, main

ROWS = [(0.9, 1), (0.9, 0), (0.1, 1), (0.1, 0)]

def test_hand_computed_equal_width():
    r = analyze(ROWS, bins=2, binning="equal-width")
    assert r["ece"] == pytest.approx(0.4)
    assert r["mce"] == pytest.approx(0.4)
    assert r["brier"] == pytest.approx(0.41)
    assert r["accuracy"] == pytest.approx(0.5)

def test_perfect_calibration_and_equal_frequency_balance():
    perfect = [(0.0, 0), (1.0, 1), (0.0, 0), (1.0, 1)]
    assert analyze(perfect, bins=2, binning="equal-width")["ece"] == pytest.approx(0.0)
    rows = [(i / 10, i % 2) for i in range(10)]
    r = analyze(rows, bins=3, binning="equal-frequency")
    assert sorted(b["count"] for b in r["bins"]) == [3, 3, 4]
    with pytest.raises(ValueError, match="need >="):
        analyze(rows[:2], bins=5, binning="equal-frequency")

def test_generate_ordering_and_determinism():
    assert generate(50, 42, "calibrated") == generate(50, 42, "calibrated")
    cal = analyze(generate(2000, 42, "calibrated"), bins=10)["ece"]
    over = analyze(generate(2000, 42, "overconfident"), bins=10)["ece"]
    under = analyze(generate(2000, 42, "underconfident"), bins=10)["ece"]
    assert over > cal and under > cal

def test_cli_json_plain_threshold(tmp_path, capsys):
    p = tmp_path / "probs.jsonl"
    p.write_text("\n".join(json.dumps({"confidence": c, "label": y}) for c, y in ROWS) + "\n")
    assert main([str(p), "--bins", "2", "--binning", "equal-width", "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["schema"] == "continuous/ece-adaptive/v1" and out["ece"] == pytest.approx(0.4)
    assert main([str(p), "--bins", "2", "--binning", "equal-width"]) == 0
    assert "ece=0.4000" in capsys.readouterr().out
    assert main([str(p), "--bins", "2", "--binning", "equal-width", "--max-ece", "0.3"]) == 2
    assert main(["--generate", "500", "--mode", "calibrated"]) == 0
    assert main(["/nonexistent.jsonl"]) == 1
