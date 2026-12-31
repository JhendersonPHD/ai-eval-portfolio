import json
import subprocess
import sys

import pytest

from roc_pr import analyze, generate, load_jsonl, main

HAND = [(0.9, 1), (0.4, 1), (0.8, 0), (0.1, 0)]


def test_hand_computed_roc_and_pr():
    r = analyze(HAND)
    assert r["n"] == 4 and r["n_pos"] == 2 and r["n_neg"] == 2
    assert r["roc_auc"] == pytest.approx(0.75)  # Mann-Whitney 3/4
    assert r["pr_auc"] == pytest.approx(0.9166666667)  # (0,1)->(0.5,1)->(1,2/3)
    assert r["average_precision"] == pytest.approx(0.8333333333)  # 0.5*1 + 0.5*(2/3)
    assert r["baseline_precision"] == pytest.approx(0.5)
    assert r["best_youden"]["threshold"] == 0.9  # J=0.5, ties broken by precision
    assert r["best_f1"]["threshold"] == 0.4  # F1=0.8 > 1.0? no: thr 0.9 F1=2/3
    assert r["best_f1"]["f1"] == pytest.approx(0.8)


def test_perfect_reversed_and_tied():
    assert analyze([(0.9, 1), (0.8, 1), (0.2, 0), (0.1, 0)])["roc_auc"] == pytest.approx(1.0)
    assert analyze([(0.1, 1), (0.2, 1), (0.8, 0), (0.9, 0)])["roc_auc"] == pytest.approx(0.0)
    tied = analyze([(0.5, 1), (0.5, 0), (0.5, 1), (0.5, 0)])
    assert tied["roc_auc"] == pytest.approx(0.5)
    assert tied["average_precision"] == pytest.approx(0.5)
    assert tied["pr_auc"] == pytest.approx(0.75)  # (0,1)->(1,0.5) trapezoid

def test_validation_and_aliases(tmp_path):
    with pytest.raises(ValueError):
        analyze([])
    with pytest.raises(ValueError, match="both classes"):
        analyze([(0.9, 1), (0.1, 1)])
    f = tmp_path / "in.jsonl"
    f.write_text('{"prob": 0.9, "correct": true}\n{"p": 0.1, "ok": 0}\n{"prediction": 0.8, "passed": false}\n')
    rows = load_jsonl(str(f))
    assert rows == [(0.9, 1), (0.1, 0), (0.8, 0)]
    bad = tmp_path / "bad.jsonl"
    bad.write_text('{"score": "high", "label": 1}\n')
    with pytest.raises(ValueError, match="line 1"):
        load_jsonl(str(bad))


def test_generate_ordering_and_determinism():
    good = analyze(generate(2000, 42, "good"))
    rand = analyze(generate(2000, 42, "random"))
    bad = analyze(generate(2000, 42, "bad"))
    assert good["roc_auc"] > 0.85 > rand["roc_auc"] > 0.35 > bad["roc_auc"]
    assert generate(10, 7, "good") == generate(10, 7, "good")
    assert all(0.0 <= s <= 1.0 for s, _ in generate(100, 1, "bad"))


def test_cli_json_plain_thresholds_stdin_emit(capsys, monkeypatch):
    assert main(["--generate", "2000", "--seed", "42", "--mode", "good",
                 "--min-auc", "0.8", "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["schema"] == "continuous/roc-pr/v1" and out["roc_auc"] > 0.85
    assert main(["--generate", "200", "--seed", "42", "--mode", "bad", "--min-auc", "0.8"]) == 2
    assert "roc_auc=" in capsys.readouterr().out
    assert main(["--generate", "5", "--seed", "1", "--emit-jsonl"]) == 0
    assert len(capsys.readouterr().out.strip().splitlines()) == 5
    monkeypatch.setattr(sys, "stdin", __import__("io").StringIO(
        '{"score": 0.9, "label": 1}\n{"score": 0.1, "label": 0}\n'))
    assert main(["--input", "-"]) == 0
    assert "roc_auc=1.0000" in capsys.readouterr().out
    assert main(["--input", "/nonexistent.jsonl"]) == 1
