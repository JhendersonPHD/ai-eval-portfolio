import json
import sys

import pytest

from brier_calibration import analyze, generate, load_jsonl, main


def test_hand_computed_multiclass_brier_and_reliability():
    rows = [(0, [0.7, 0.2, 0.1]), (1, [0.1, 0.8, 0.1])]
    r = analyze(rows, [0, 1, 2], bins=2)
    assert r["brier"] == pytest.approx(0.10)  # (0.14 + 0.06) / 2
    assert r["per_class_brier"]["0"] == pytest.approx(0.05)  # (0.09 + 0.01) / 2
    assert r["accuracy"] == pytest.approx(1.0)
    # both confidences (0.7, 0.8) land in [0.5, 1]: mean_conf 0.75, acc 1.0
    assert r["ece"] == pytest.approx(0.25) and r["mce"] == pytest.approx(0.25)
    assert r["bin_detail"][1]["n"] == 2 and r["bin_detail"][0]["n"] == 0


def test_binary_scalar_and_equal_frequency():
    rows, classes = [(1, [0.1, 0.9]), (0, [0.9, 0.1])], [0, 1]
    assert analyze(rows, classes)["brier"] == pytest.approx(0.02)
    ef = analyze(generate(500, 42, "good", 3)[0], [0, 1, 2], bins=5, binning="equal-frequency")
    assert ef["bins"] <= 5 and sum(d["n"] for d in ef["bin_detail"]) == 500
    with pytest.raises(ValueError, match="sum to 1"):
        analyze([(0, [0.5, 0.4])], [0, 1])


def test_load_aliases_dict_probs(tmp_path):
    f = tmp_path / "in.jsonl"
    f.write_text('{"prob": 0.9, "correct": true}\n{"p": 0.1, "ok": 0}\n')
    rows, classes = load_jsonl(str(f))
    assert rows[0][0] == 1 and rows[0][1][1] == pytest.approx(0.9) and classes == [0, 1]
    d = tmp_path / "dict.jsonl"
    d.write_text('{"label": "cat", "probs": {"cat": 0.7, "dog": 0.3}}\n')
    rows, classes = load_jsonl(str(d))
    assert classes == ["cat", "dog"] and rows == [("cat", [0.7, 0.3])]


def test_generate_ordering_and_determinism():
    good = analyze(*generate(2000, 42, "good", 3))
    rand = analyze(*generate(2000, 42, "random", 3))
    bad = analyze(*generate(2000, 42, "bad", 3))
    assert good["brier"] < rand["brier"] < bad["brier"] and good["accuracy"] > 0.9
    assert generate(10, 7, "good", 2) == generate(10, 7, "good", 2)


def test_cli_json_plain_thresholds_stdin_emit(capsys, monkeypatch):
    assert main(["--generate", "2000", "--seed", "42", "--mode", "good", "--max-brier", "0.3", "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["schema"] == "continuous/brier-calibration/v1" and out["num_classes"] == 3
    assert main(["--generate", "200", "--seed", "42", "--mode", "bad", "--max-brier", "0.3"]) == 2
    assert "brier=" in capsys.readouterr().out
    assert main(["--generate", "5", "--seed", "1", "--emit-jsonl"]) == 0
    assert len(capsys.readouterr().out.strip().splitlines()) == 5
    monkeypatch.setattr(sys, "stdin", __import__("io").StringIO(
        '{"label": 1, "probs": [0.1, 0.9]}\n{"label": 0, "probs": [0.9, 0.1]}\n'))
    assert main(["--input", "-", "--bins", "2"]) == 0
    assert "brier=0.0200" in capsys.readouterr().out
    assert main(["--input", "/nonexistent.jsonl"]) == 1
