import json
import math
import sys

import pytest

from log_loss import analyze, generate, load_jsonl, main


def test_hand_computed_binary_scalar():
    # label 1, p=0.9 -> -ln(0.9); label 0, p=0.9 (P(y=1)) -> -ln(0.1)
    r = analyze([(1, [0.1, 0.9]), (0, [0.1, 0.9])], [0, 1])
    assert r["log_loss"] == pytest.approx(-(math.log(0.9) + math.log(0.1)) / 2)
    assert r["accuracy"] == pytest.approx(0.5)
    assert r["per_class"][1]["log_loss"] == pytest.approx(-math.log(0.9))
    assert r["per_class"][0]["log_loss"] == pytest.approx(-math.log(0.1))


def test_hand_computed_multiclass_and_clipping():
    rows = [(0, [0.7, 0.2, 0.1]), (1, [0.1, 0.8, 0.1]), (2, [0.2, 0.2, 0.6])]
    r = analyze(rows, [0, 1, 2])
    assert r["log_loss"] == pytest.approx(-(math.log(0.7) + math.log(0.8) + math.log(0.6)) / 3)
    assert r["accuracy"] == pytest.approx(1.0)
    # p_true = 0 clipped to eps
    assert analyze([(1, [1.0, 0.0])], [0, 1], eps=1e-15)["log_loss"] == pytest.approx(-math.log(1e-15))


def test_load_aliases_dict_probs_and_validation(tmp_path):
    f = tmp_path / "in.jsonl"
    f.write_text('{"prob": 0.9, "correct": true}\n{"p": 0.1, "ok": 0}\n')
    rows, classes = load_jsonl(str(f))
    assert rows[0][0] == 1 and rows[0][1][1] == pytest.approx(0.9) and rows[0][1][0] == pytest.approx(0.1)
    assert rows[1] == (0, [0.9, 0.1]) and classes == [0, 1]
    d = tmp_path / "dict.jsonl"
    d.write_text('{"label": "cat", "probs": {"cat": 0.7, "dog": 0.3}}\n'
                 '{"label": "dog", "probabilities": {"dog": 0.6, "cat": 0.4}}\n')
    rows, classes = load_jsonl(str(d))
    assert classes == ["cat", "dog"] and rows[1] == ("dog", [0.4, 0.6])
    assert analyze(rows, classes)["log_loss"] == pytest.approx(-(math.log(0.7) + math.log(0.6)) / 2)
    bad = tmp_path / "bad.jsonl"
    bad.write_text('{"label": 2, "probs": [0.5, 0.5]}\n')
    with pytest.raises(ValueError, match="line 1"):
        load_jsonl(str(bad))
    with pytest.raises(ValueError, match="sum"):
        analyze([(0, [0.5, 0.4])], [0, 1])
    assert analyze([(0, [0.5, 0.4])], [0, 1], renormalize=True)["renormalized"] == 1


def test_generate_ordering_and_determinism():
    good = analyze(*generate(2000, 42, "good", 3))
    rand = analyze(*generate(2000, 42, "random", 3))
    bad = analyze(*generate(2000, 42, "bad", 3))
    assert good["log_loss"] < rand["log_loss"] < bad["log_loss"]
    assert good["accuracy"] > 0.9
    assert generate(10, 7, "good", 2) == generate(10, 7, "good", 2)


def test_cli_json_plain_thresholds_stdin_emit(capsys, monkeypatch):
    assert main(["--generate", "2000", "--seed", "42", "--mode", "good", "--max-log-loss", "1.0", "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["schema"] == "continuous/log-loss/v1" and out["num_classes"] == 3 and out["log_loss"] < 1.0
    assert main(["--generate", "200", "--seed", "42", "--mode", "bad", "--max-log-loss", "1.0"]) == 2
    assert "log_loss=" in capsys.readouterr().out
    assert main(["--generate", "5", "--seed", "1", "--emit-jsonl"]) == 0
    assert len(capsys.readouterr().out.strip().splitlines()) == 5
    monkeypatch.setattr(sys, "stdin", __import__("io").StringIO(
        '{"label": 1, "probs": [0.1, 0.9]}\n{"label": 0, "probs": [0.9, 0.1]}\n'))
    assert main(["--input", "-", "--num-classes", "2"]) == 0
    assert "log_loss=0.1054" in capsys.readouterr().out
    assert main(["--input", "/nonexistent.jsonl"]) == 1
