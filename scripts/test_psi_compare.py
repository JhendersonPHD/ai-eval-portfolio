import json, sys, math
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).parent))
from psi_compare import analyze, generate, main

def test_hand_computed_equal_width():
    # 2 bins [0,0.5),[0.5,1]: baseline 50/50, candidate 100/0 (eps floor)
    base = [0.25]*50 + [0.75]*50
    cand = [0.25]*100
    r = analyze(base, cand, bins=2, binning="equal-width", epsilon=1e-4)
    expected = (1.0-0.5)*math.log(1.0/0.5) + (1e-4-0.5)*math.log(1e-4/0.5)
    assert r["psi"] == pytest.approx(expected)
    assert r["verdict"] == "significant" and r["worst_bin"] == 1
    assert r["ks_statistic"] == pytest.approx(0.5)
    assert r["mean_shift"] == pytest.approx(-0.25)

def test_identical_and_quantile_binning():
    vals = [i/100 for i in range(1, 100)]
    r = analyze(vals, list(vals), bins=5, binning="quantile")
    assert r["psi"] == pytest.approx(0.0) and r["verdict"] == "stable"
    assert r["ks_statistic"] == pytest.approx(0.0)
    with pytest.raises(ValueError, match="--bins needs >=2"):
        analyze(vals, vals, bins=1)

def test_generate_ordering_and_determinism():
    assert generate(100, 42, "stable") == generate(100, 42, "stable")
    stable = analyze(*generate(2000, 42, "stable"))["psi"]
    shifted = analyze(*generate(2000, 42, "shifted"))["psi"]
    reversed_ = analyze(*generate(2000, 42, "reversed"))["psi"]
    assert shifted > stable and reversed_ > stable

def test_cli_json_plain_threshold(tmp_path, capsys):
    def write(name, vals):
        p = tmp_path / name
        p.write_text("\n".join(json.dumps({"score": v}) for v in vals) + "\n")
        return str(p)
    base = write("base.jsonl", [0.25]*50 + [0.75]*50)
    cand = write("cand.jsonl", [0.25]*100)
    assert main([base, cand, "--bins", "2", "--binning", "equal-width", "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["schema"] == "continuous/psi-compare/v1" and out["n_baseline"] == 100
    assert main([base, cand, "--bins", "2", "--binning", "equal-width"]) == 0
    assert "verdict=significant" in capsys.readouterr().out
    assert main([base, cand, "--bins", "2", "--binning", "equal-width", "--max-psi", "0.1"]) == 2
    assert main(["--generate", "200", "--mode", "shifted"]) == 0
    assert main(["--generate", "10", "--emit"]) == 0
    assert "---" in capsys.readouterr().out
    assert main([base]) == 1
