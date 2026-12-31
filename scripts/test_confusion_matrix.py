import json
import sys
import pytest

from confusion_matrix import analyze, generate, load_jsonl, main

HAND = [("a", "a"), ("b", "a"), ("b", "b"), ("a", "b"), ("c", "c"), ("c", "c")]


def test_hand_computed_matrix_and_averages():
    r = analyze(HAND)
    assert r["labels"] == ["a", "b", "c"]
    assert r["matrix"] == [[1, 1, 0], [1, 1, 0], [0, 0, 2]]
    assert r["accuracy"] == pytest.approx(2 / 3)
    assert r["micro_f1"] == pytest.approx(2 / 3) == pytest.approx(r["accuracy"])
    assert r["macro_f1"] == pytest.approx(2 / 3)
    by = {c["label"]: c for c in r["per_class"]}
    assert by["a"]["tp"] == 1 and by["a"]["fp"] == 1 and by["a"]["fn"] == 1
    assert r["weighted_f1"] == pytest.approx(2 / 3)
    assert by["c"]["f1"] == pytest.approx(1.0) and by["c"]["support"] == 2


def test_labels_order_and_absent_class(tmp_path):
    r = analyze(HAND, labels=["c", "a", "b", "d"])
    assert r["labels"] == ["c", "a", "b", "d"]
    assert r["matrix"][3] == [0, 0, 0, 0]
    assert r["per_class"][3]["f1"] == 0.0 and r["per_class"][3]["support"] == 0
    assert r["macro_f1"] == pytest.approx(0.5)  # (1 + 0.5 + 0.5 + 0) / 4
    with pytest.raises(ValueError, match="not in --labels"):
        analyze([("x", "a")], labels=["a", "b"])
    f = tmp_path / "in.jsonl"
    f.write_text('{"prediction": 1, "label": 1}\n{"predicted": 0, "actual": 1}\n')
    assert load_jsonl(str(f)) == [(1, 1), (0, 1)]
    assert analyze(load_jsonl(str(f)))["labels"] == [0, 1]


def test_generate_ordering_and_determinism():
    good = analyze(generate(3000, 42, "good", ["a", "b", "c"]))
    rand = analyze(generate(3000, 42, "random", ["a", "b", "c"]))
    bad = analyze(generate(3000, 42, "bad", ["a", "b", "c"]))
    assert good["accuracy"] > 0.7 > rand["accuracy"] > 0.1 > bad["accuracy"]
    assert bad["macro_f1"] == pytest.approx(0.0)
    assert generate(10, 7, "good", ["a", "b"]) == generate(10, 7, "good", ["a", "b"])


def test_cli_json_plain_threshold_stdin_emit(capsys, monkeypatch):
    assert main(["--generate", "3000", "--seed", "42", "--mode", "good", "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["schema"] == "continuous/confusion-matrix/v1" and out["accuracy"] > 0.7
    assert main(["--generate", "100", "--seed", "42", "--mode", "bad", "--min-macro-f1", "0.5"]) == 2
    assert "macro_f1=" in capsys.readouterr().out
    assert main(["--generate", "3", "--seed", "1", "--emit-jsonl"]) == 0
    assert len(capsys.readouterr().out.strip().splitlines()) == 3
    monkeypatch.setattr(sys, "stdin", __import__("io").StringIO(
        '{"pred": "a", "gold": "a"}\n{"pred": "b", "gold": "b"}\n'))
    assert main(["--input", "-"]) == 0
    assert "accuracy=1.0000" in capsys.readouterr().out
    assert main(["--input", "/nonexistent.jsonl"]) == 1
