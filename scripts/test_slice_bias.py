import json, sys
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).parent))
from slice_bias import analyze, generate, main, wilson

def test_wilson_hand_computed():
    lo, hi = wilson(90, 100, 95.0)
    assert lo == pytest.approx(0.8256, abs=1e-3) and hi == pytest.approx(0.9448, abs=1e-3)
    assert wilson(0, 10, 95.0)[0] == pytest.approx(0.0)
    assert wilson(10, 10, 95.0)[1] == pytest.approx(1.0)

def test_disparity_hand_computed():
    rows = [("A", 1)]*90 + [("A", 0)]*10 + [("B", 1)]*50 + [("B", 0)]*50
    r = analyze(rows)
    assert r["overall"]["accuracy"] == pytest.approx(0.7)
    d = r["disparity"]
    assert d["best"] == "A" and d["worst"] == "B"
    assert d["gap"] == pytest.approx(0.4) and d["ratio"] == pytest.approx(1.8)
    assert d["z"] == pytest.approx(0.4 / (0.7*0.3*(1/100+1/100))**0.5, rel=1e-9)
    assert d["p_value"] < 1e-4

def test_generate_ordering():
    assert generate(50, 42, "fair") == generate(50, 42, "fair")
    fair = analyze(generate(2000, 42, "fair"))["disparity"]["gap"]
    biased = analyze(generate(2000, 42, "biased"))["disparity"]["gap"]
    assert biased > 0.3 and fair < 0.1

def test_cli_json_plain_threshold(tmp_path, capsys):
    p = tmp_path / "bench.jsonl"
    p.write_text("\n".join(json.dumps({"slice": "A", "correct": i < 90}) for i in range(100)) +
                 "\n" + "\n".join(json.dumps({"slice": "B", "correct": i < 50}) for i in range(100)) + "\n")
    assert main([str(p), "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["schema"] == "continuous/slice-bias/v1" and out["disparity"]["gap"] == pytest.approx(0.4)
    assert main([str(p)]) == 0
    assert "A: accuracy=0.9000" in capsys.readouterr().out
    assert main([str(p), "--max-gap", "0.3"]) == 2
    capsys.readouterr()
    assert main(["--generate", "100", "--mode", "biased"]) == 0
    capsys.readouterr()
    assert main(["--generate", "5", "--emit"]) == 0
    assert json.loads(capsys.readouterr().out.splitlines()[0])["slice"] == "A"
    assert main(["/nonexistent.jsonl"]) == 1
