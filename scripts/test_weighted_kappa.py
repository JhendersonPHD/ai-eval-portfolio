import json
import sys

import pytest

from weighted_kappa import analyze, generate, load_jsonl, main

# (0,0),(0,1),(1,1),(2,2): quad kappa=0.8 (po_w=.9375, pe_w=.6875), linear=5/7, unweighted=7/11 (hand-computed)
HAND = [(0, 0), (0, 1), (1, 1), (2, 2)]


def test_hand_computed_all_weightings():
    q = analyze(HAND, weights="quadratic")
    assert q["kappa"] == pytest.approx(0.8) and q["po_weighted"] == pytest.approx(0.9375)
    assert q["pe_weighted"] == pytest.approx(0.6875) and q["po_unweighted"] == pytest.approx(0.75)
    assert q["confusion"]["0"]["1"] == 1 and q["marginals_a"]["0"] == 2
    assert analyze(HAND, weights="linear")["kappa"] == pytest.approx(5 / 7)
    assert analyze(HAND, weights="unweighted")["kappa"] == pytest.approx(7 / 11)


def test_perfect_and_single_label():
    assert analyze([(1, 1), (2, 2), (1, 1)], weights="quadratic")["kappa"] == pytest.approx(1.0)
    with pytest.raises(ValueError, match="at least 2"):
        analyze([(1, 1), (1, 1)])


def test_label_order_and_string_labels(tmp_path):
    rows = [("bad", "bad"), ("bad", "ok"), ("ok", "ok"), ("good", "good")]
    r = analyze(rows, weights="quadratic", label_order=["bad", "ok", "good"])
    assert r["labels"] == ["bad", "ok", "good"] and r["kappa"] == pytest.approx(0.8)
    with pytest.raises(ValueError, match="not in --label-order"):
        analyze(rows, label_order=["bad", "ok"])
    f = tmp_path / "in.jsonl"
    f.write_text('{"rater_a": "bad", "rater_b": "bad"}\n{"first": "ok", "second": "ok"}\n')
    assert load_jsonl(str(f)) == [("bad", "bad"), ("ok", "ok")]


def test_generate_ordering_and_bootstrap_determinism():
    agree = analyze(generate(2000, 42, "agree", 3), weights="quadratic")
    rand = analyze(generate(2000, 42, "random", 3), weights="quadratic")
    disagree = analyze(generate(2000, 42, "disagree", 3), weights="quadratic")
    assert agree["kappa"] > 0.6 > rand["kappa"] > disagree["kappa"]
    b1 = analyze(generate(200, 42, "agree", 3), bootstrap=200, seed=7)
    b2 = analyze(generate(200, 42, "agree", 3), bootstrap=200, seed=7)
    assert b1["bootstrap"] == b2["bootstrap"] and b1["bootstrap"]["ci"][0] <= b1["kappa"] <= b1["bootstrap"]["ci"][1]


def test_cli_json_plain_thresholds_stdin_emit(capsys, monkeypatch):
    assert main(["--generate", "2000", "--seed", "42", "--mode", "agree", "--min-kappa", "0.6", "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["schema"] == "continuous/weighted-kappa/v1" and out["kappa"] > 0.6
    assert main(["--generate", "200", "--seed", "42", "--mode", "disagree", "--min-kappa", "0.6"]) == 2
    assert "kappa=" in capsys.readouterr().out
    assert main(["--generate", "5", "--seed", "1", "--emit-jsonl"]) == 0
    assert len(capsys.readouterr().out.strip().splitlines()) == 5
    monkeypatch.setattr(sys, "stdin", __import__("io").StringIO(
        '{"a": 0, "b": 0}\n{"a": 1, "b": 1}\n{"a": 0, "b": 1}\n{"a": 2, "b": 2}\n'))
    assert main(["--input", "-", "--weights", "quadratic"]) == 0
    assert "kappa=0.8000" in capsys.readouterr().out
    assert main(["--input", "/nonexistent.jsonl"]) == 1
