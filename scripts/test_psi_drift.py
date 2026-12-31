import json, sys
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).parent))
from psi_drift import analyze, generate, main

def test_hand_computed_two_bins():
    # Expected [0,1,2,3]: median edge 1.5 -> expected 0.5/0.5.
    # Actual [0,0,1,1]: 1.0 / 0 (floored 1e-4).
    # PSI = 0.5*ln(2) + (1e-4-0.5)*ln(1e-4/0.5) ~= 4.605.
    r = analyze([0, 1, 2, 3], [0, 0, 1, 1], bins=2)
    assert r["edges"] == pytest.approx([1.5])
    assert r["psi"] == pytest.approx(4.605, abs=0.01)
    assert r["band"] == "significant"
    assert r["bins"][0]["actual_pct"] == 1.0 and r["bins"][1]["actual_pct"] == 1e-4

def test_identical_is_zero_and_errors():
    assert analyze([1, 2, 3, 4, 5], [1, 2, 3, 4, 5], bins=2)["psi"] == pytest.approx(0.0)
    with pytest.raises(ValueError, match="no spread"):
        analyze([1, 1, 1, 1], [1, 1], bins=2)
    with pytest.raises(ValueError, match="no actual"):
        analyze([1, 2, 3, 4], [], bins=2)
    with pytest.raises(ValueError, match="need >="):
        analyze([1, 2], [1, 2], bins=10)

def test_generate_ordering_and_determinism():
    assert generate(50, 42, "shifted") == generate(50, 42, "shifted")
    stable = analyze(*generate(500, 42, "stable"), bins=10)["psi"]
    shifted = analyze(*generate(500, 42, "shifted"), bins=10)["psi"]
    scaled = analyze(*generate(500, 42, "scaled"), bins=10)["psi"]
    assert shifted > 0.25 and scaled > stable and stable < shifted

def test_cli_two_files_and_split(tmp_path, capsys):
    exp = tmp_path / "exp.jsonl"; act = tmp_path / "act.jsonl"
    exp.write_text("\n".join(json.dumps({"score": v}) for v in [0, 1, 2, 3, 4, 5, 6, 7, 8, 9]) + "\n")
    act.write_text("\n".join(json.dumps({"value": v}) for v in [0, 0, 1, 1, 2, 2, 3, 3, 4, 4]) + "\n")
    assert main([str(exp), "--expected", str(exp), "--actual", str(act), "--bins", "2"]) == 0
    assert "band=significant" in capsys.readouterr().out
    assert main(["--expected", str(exp), "--actual", str(act), "--bins", "2", "--max-psi", "0.1"]) == 2
    assert main(["--expected", str(exp), "--actual", str(act), "--bins", "2", "--max-psi", "0.1"]) == 2
    capsys.readouterr()
    split = tmp_path / "split.jsonl"
    split.write_text("\n".join(json.dumps({"split": s, "score": v}) for s, v in
        [("expected", v) for v in range(10)] + [("actual", v) for v in [0, 0, 1, 1, 2, 2, 3, 3, 4, 4]]) + "\n")
    assert main([str(split), "--bins", "2", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["schema"] == "continuous/psi-drift/v1"
    assert main(["--generate", "200", "--mode", "shifted", "--bins", "10"]) == 0
    assert main(["--generate", "200", "--mode", "stable", "--bins", "10", "--max-psi", "0.1"]) in (0, 2)
