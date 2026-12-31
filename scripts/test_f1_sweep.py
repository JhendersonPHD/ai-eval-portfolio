import json
import sys

import pytest

from f1_sweep import analyze, generate, load_jsonl, main

# pos 0.9, 0.4; neg 0.8, 0.1. F1 by threshold: 0.9->2/3, 0.8->0.5, 0.4->0.8, 0.1->2/3.
HAND = [(0.9, 1), (0.4, 1), (0.8, 0), (0.1, 0)]


def test_hand_computed_best_and_sweep():
    r = analyze(HAND)
    assert r["best"]["threshold"] == 0.4
    assert r["best"]["f1"] == pytest.approx(0.8)
    assert r["best"]["precision"] == pytest.approx(2 / 3) and r["best"]["recall"] == pytest.approx(1.0)
    by_thr = {m["threshold"]: m for m in r["sweep"]}
    assert by_thr[0.9]["f1"] == pytest.approx(2 / 3)
    assert by_thr[None]["tp"] == 0 and by_thr[None]["fn"] == 2
    assert r["at_0_5"]["threshold"] == 0.4  # nearest swept threshold <= 0.5


def test_constrained_selection():
    r = analyze(HAND, min_precision=0.9)
    assert r["best_constrained"]["threshold"] == 0.9
    assert r["best_constrained"]["f1"] == pytest.approx(2 / 3)
    assert analyze(HAND, min_precision=1.0, min_recall=1.0)["best_constrained"] is None
    assert analyze(HAND, min_recall=1.0)["best_constrained"]["threshold"] == 0.4


def test_validation_and_aliases(tmp_path):
    with pytest.raises(ValueError, match="both classes"):
        analyze([(0.9, 1), (0.1, 1)])
    f = tmp_path / "in.jsonl"
    f.write_text('{"prob": 0.9, "correct": true}\n{"p": 0.1, "ok": 0}\n')
    assert load_jsonl(str(f)) == [(0.9, 1), (0.1, 0)]
    bad = tmp_path / "bad.jsonl"
    bad.write_text('{"score": "hi", "label": 1}\n')
    with pytest.raises(ValueError, match="line 1"):
        load_jsonl(str(bad))


def test_generate_ordering_and_determinism():
    good = analyze(generate(2000, 42, "good"))
    rand = analyze(generate(2000, 42, "random"))
    bad = analyze(generate(2000, 42, "bad"))
    assert good["best"]["f1"] > 0.85 > rand["best"]["f1"] > bad["best"]["f1"]
    assert generate(10, 7, "good") == generate(10, 7, "good")


def test_cli_json_plain_thresholds_stdin_emit(capsys, monkeypatch):
    assert main(["--generate", "2000", "--seed", "42", "--mode", "good", "--min-f1", "0.8", "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["schema"] == "continuous/f1-sweep/v1" and out["best"]["f1"] > 0.85
    assert main(["--generate", "200", "--seed", "42", "--mode", "bad", "--min-f1", "0.8"]) == 2
    assert "best_thr=" in capsys.readouterr().out
    assert main(["--generate", "5", "--seed", "1", "--emit-jsonl"]) == 0
    assert len(capsys.readouterr().out.strip().splitlines()) == 5
    monkeypatch.setattr(sys, "stdin", __import__("io").StringIO(
        '{"score": 0.9, "label": 1}\n{"score": 0.1, "label": 0}\n'))
    assert main(["--input", "-"]) == 0
    assert "best_thr=0.9" in capsys.readouterr().out
    assert main(["--input", "/nonexistent.jsonl"]) == 1
