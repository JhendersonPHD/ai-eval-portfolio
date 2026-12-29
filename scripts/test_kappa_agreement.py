import json, subprocess, sys
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).parent))
from kappa_agreement import analyze, cohen_kappa, generate, main

ROWS = [
    {"item_id": "i1", "rater": "r1", "label": "A"},
    {"item_id": "i1", "rater": "r2", "label": "A"},
    {"item_id": "i1", "rater": "r3", "label": "B"},
    {"item_id": "i2", "rater": "r1", "label": "A"},
    {"item_id": "i2", "rater": "r2", "label": "B"},
    {"item_id": "i2", "rater": "r3", "label": "B"},
]

def test_fleiss_hand_computed():
    # Each item: 2-1 split -> P_i=(2*1+1*0)/6=1/3; Pbar=1/3. Marginals A=B=0.5 -> Pe=0.5.
    # kappa=(1/3-1/2)/(1/2-0.5 denom 0.5) = -1/3.
    r = analyze(ROWS)
    assert r["fleiss"]["kappa"] == pytest.approx(-1/3)
    assert r["fleiss"]["p_bar"] == pytest.approx(1/3)
    assert r["fleiss"]["p_e"] == pytest.approx(0.5)
    assert r["fleiss"]["interpretation"] == "poor"
    assert r["n_items"] == 2 and r["n_ratings"] == 6

def test_cohen_hand_computed_and_pairwise():
    # r1 vs r2: (A,A),(A,B) Po=0.5; r1 marginal A=1.0, r2 A=0.5/B=0.5 -> Pe=0.5, kappa=0.
    assert cohen_kappa([("A","A"),("A","B")])["kappa"] == pytest.approx(0.0)
    r = analyze(ROWS)
    pairs = {tuple(p["raters"]): p for p in r["pairwise_cohen"]}
    assert pairs[("r1","r2")]["kappa"] == pytest.approx(0.0)
    assert pairs[("r2","r3")]["p_o"] == pytest.approx(0.5)
    assert len(pairs) == 3  # all 3 rater pairs

def test_perfect_and_degenerate():
    perfect = [{"item_id": f"i{k}", "rater": f"r{j}", "label": "A"} for k in range(3) for j in range(3)]
    r = analyze(perfect)
    assert r["fleiss"]["kappa"] == pytest.approx(1.0) or r["fleiss"]["kappa"] == 1.0
    assert r["per_item"][0]["unanimous"] is True
    assert r["per_item"][0]["majority_fraction"] == 1.0

def test_errors_unequal_duplicate_empty():
    with pytest.raises(ValueError, match="equal ratings"):
        analyze(ROWS[:4])  # i2 only 1 rating
    with pytest.raises(ValueError, match="duplicate"):
        analyze(ROWS + [ROWS[0]])
    with pytest.raises(ValueError, match="no items"):
        analyze([])

def test_generate_determinism_and_modes():
    a = generate(20, 42, "perfect"); b = generate(20, 42, "perfect")
    assert a == b and analyze(a)["fleiss"]["kappa"] == 1.0
    assert analyze(generate(200, 42, "noisy"))["fleiss"]["kappa"] > analyze(generate(200, 42, "random"))["fleiss"]["kappa"]
    with pytest.raises(ValueError):
        generate(0, 1, "perfect")

def test_cli_json_plain_threshold(tmp_path, capsys):
    p = tmp_path / "labels.jsonl"
    p.write_text("\n".join(json.dumps(r) for r in ROWS) + "\n")
    assert main([str(p), "--json"]) == 0
    out = json.loads(capsys.readonly().read() if False else capsys.readouterr().out)
    assert out["schema"] == "continuous/kappa-agreement/v1"
    assert main([str(p)]) == 0
    assert "fleiss_kappa=-0.3333" in capsys.readouterr().out
    assert main([str(p), "--min-kappa", "0.5"]) == 2
    assert main(["--generate", "10", "--mode", "perfect", "--min-kappa", "0.9"]) == 0
    assert main(["/nonexistent.jsonl"]) == 1

def test_cli_stdin_aliases(monkeypatch, capsys):
    data = "\n".join(json.dumps({"id": "x", "judge": "j1", "prediction": "A"}) for _ in range(1)) + "\n"
    # need >=2 raters per item: two judges, same item
    data = "\n".join(json.dumps({"id": "x", "judge": j, "prediction": "A"}) for j in ("j1", "j2")) + "\n"
    monkeypatch.setattr(sys, "stdin", __import__("io").StringIO(data))
    assert main(["-"]) == 0
    assert "fleiss_kappa=1.0000" in capsys.readouterr().out
