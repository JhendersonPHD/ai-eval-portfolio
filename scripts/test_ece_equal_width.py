import json
import sys

import pytest

from ece_equal_width import analyze, generate, load_jsonl, main


def test_hand_computed_two_bins():
    # bin [0,0.5): mean 0.1 acc 0.5 gap 0.4; bin [0.5,1]: mean 0.9 acc 0.5 gap 0.4
    r = analyze([(0.9, 1), (0.9, 0), (0.1, 0), (0.1, 1)], bins=2)
    assert r["ece"] == pytest.approx(0.4) and r["mce"] == pytest.approx(0.4)
    assert r["worst_bin"]["bin"] in (0, 1) and r["worst_bin"]["gap"] == pytest.approx(0.4)
    assert r["bin_detail"][0]["bias"] == pytest.approx(0.4)
    assert r["bin_detail"][1]["bias"] == pytest.approx(-0.4)
    # perfect-ish: (0.9,1),(0.1,0) -> ECE 0.1
    assert analyze([(0.9, 1), (0.1, 0)], bins=2)["ece"] == pytest.approx(0.1)


def test_empty_and_sparse_bins():
    r = analyze([(0.9, 1)], bins=10, min_bin_count=2)
    assert r["empty_bins"] == 9 and r["sparse_bins"] == [9]
    assert r["bin_detail"][9]["n"] == 1 and r["bin_detail"][9]["sparse"] is True
    assert analyze([(1.0, 1)], bins=2)["bin_detail"][1]["n"] == 1  # 1.0 in last bin


def test_load_aliases_and_validation(tmp_path):
    f = tmp_path / "in.jsonl"
    f.write_text('{"confidence": 0.9, "correct": true}\n{"p": 0.1, "ok": 0}\n')
    assert load_jsonl(str(f)) == [(0.9, 1), (0.1, 0)]
    bad = tmp_path / "bad.jsonl"
    bad.write_text('{"score": 1.5, "label": 1}\n')
    with pytest.raises(ValueError, match="line 1"):
        load_jsonl(str(bad))


def test_generate_ordering_and_determinism():
    cal = analyze(generate(2000, 42, "calibrated"), bins=10)
    over = analyze(generate(2000, 42, "overconfident"), bins=10)
    under = analyze(generate(2000, 42, "underconfident"), bins=10)
    assert cal["ece"] < over["ece"] and cal["ece"] < under["ece"]
    assert generate(10, 7, "calibrated") == generate(10, 7, "calibrated")

def test_cli_json_plain_thresholds_stdin_emit(capsys, monkeypatch):
    assert main(["--generate", "2000", "--seed", "42", "--mode", "calibrated", "--max-ece", "0.15", "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["schema"] == "continuous/ece-equal-width/v1" and out["ece"] < 0.15
    assert main(["--generate", "2000", "--seed", "42", "--mode", "overconfident", "--max-ece", "0.15"]) == 2
    assert "ece=" in capsys.readouterr().out
    assert main(["--generate", "5", "--seed", "1", "--emit-jsonl"]) == 0
    assert len(capsys.readouterr().out.strip().splitlines()) == 5
    monkeypatch.setattr(sys, "stdin", __import__("io").StringIO(
        '{"score": 0.9, "label": 1}\n{"score": 0.9, "label": 0}\n'
        '{"score": 0.1, "label": 0}\n{"score": 0.1, "label": 1}\n'))
    assert main(["--input", "-", "--bins", "2"]) == 0
    assert "ece=0.4000" in capsys.readouterr().out
    assert main(["--input", "/nonexistent.jsonl"]) == 1
