import json, sys
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).parent))
from mcnemar_slices import analyze, generate, main

def rows(b, c, both=0, neither=0, slice_=None):
    out, i = [], 0
    for a, bb in [(1, 0)] * b + [(0, 1)] * c + [(1, 1)] * both + [(0, 0)] * neither:
        for model, correct in (("model-a", a), ("model-b", bb)):
            r = {"item_id": f"i{i}", "model": model, "correct": correct}
            if slice_ is not None:
                r["slice"] = slice_
            out.append(r)
        i += 1
    return out

def test_hand_computed_b9_c1():
    r = analyze(rows(9, 1, both=5, neither=2))
    o = r["overall"]
    assert o["p_exact"] == pytest.approx(22 / 1024)
    assert o["chi2"] == pytest.approx(6.4)
    assert o["chi2_corrected"] == pytest.approx(4.9)
    assert o["odds_ratio"] == pytest.approx(9.0)
    assert o["odds_ratio_ci95"][0] == pytest.approx(1.15, rel=0.02)
    assert o["odds_ratio_ci95"][1] == pytest.approx(70.4, rel=0.02)
    assert o["significant"] is True
    assert r["n_items"] == 17 and r["n_a_correct"] == 14 and r["n_b_correct"] == 6

def test_zero_discordant_and_zero_count():
    r = analyze(rows(0, 0, both=3))
    assert r["overall"]["p_exact"] == 1.0 and r["overall"]["chi2"] == 0.0
    assert r["overall"]["odds_ratio"] == pytest.approx(1.0)
    r2 = analyze(rows(5, 0))
    assert r2["overall"]["p_exact"] == pytest.approx(2 / 32)

def test_slices_and_errors():
    mixed = rows(9, 1, slice_="hard") + rows(1, 9, slice_="easy")
    for chunk_idx, start in enumerate(range(20, len(mixed), 2)):
        for r in mixed[start:start + 2]:
            r["item_id"] = f"e{100 + chunk_idx}"
    r = analyze(mixed)
    assert r["slices"]["hard"]["b"] == 9 and r["slices"]["hard"]["c"] == 1
    assert r["slices"]["easy"]["b"] == 1 and r["slices"]["easy"]["c"] == 9
    with pytest.raises(ValueError, match="exactly 2 models"):
        analyze([{"item_id": "x", "model": "only", "correct": 1}])
    with pytest.raises(ValueError, match="duplicate"):
        analyze(rows(1, 1) + [rows(1, 1)[0]])
    with pytest.raises(ValueError, match="missing a model"):
        analyze([{"item_id": "x", "model": "model-a", "correct": 1},
                 {"item_id": "y", "model": "model-a", "correct": 1},
                 {"item_id": "y", "model": "model-b", "correct": 0}])

def test_generate_determinism_and_direction():
    assert generate(50, 42, "a_better") == generate(50, 42, "a_better")
    a = analyze(generate(400, 42, "a_better"))["overall"]
    e = analyze(generate(400, 42, "equal"))["overall"]
    assert a["b"] > a["c"] and a["p_exact"] < e["p_exact"]
    assert {r["slice"] for r in generate(20, 1, "equal")} <= {"hard", "easy"}

def test_cli_json_plain_threshold(tmp_path, capsys):
    p = tmp_path / "labels.jsonl"
    p.write_text("\n".join(json.dumps(r) for r in rows(9, 1)) + "\n")
    assert main([str(p), "--json"]) == 2
    out = json.loads(capsys.readouterr().out)
    assert out["schema"] == "continuous/mcnemar-slices/v1" and out["overall"]["b"] == 9
    assert main([str(p)]) == 2
    assert "p_exact=0.0215" in capsys.readouterr().out
    assert main(["--generate", "200", "--mode", "a_better"]) == 2
    assert main(["--generate", "200", "--mode", "equal"]) in (0, 2)
    assert main(["/nonexistent.jsonl"]) == 1
