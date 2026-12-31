import json
import sys

import pytest

from paraphrase_variance import analyze, generate, load_jsonl, main

# q1: scores 0.8, 0.6 -> mean 0.7, sample std sqrt(0.02)=0.141421..., range 0.2
# q2: single 0.5 -> std 0.0, range 0.0
HAND = [("q1", "p0", 0.8), ("q1", "p1", 0.6), ("q2", "p0", 0.5)]


def test_hand_computed_std_range():
    r = analyze(HAND)
    by = {i["item_id"]: i for i in r["items"]}
    assert by["q1"]["mean"] == pytest.approx(0.7)
    assert by["q1"]["std"] == pytest.approx(0.1414213562373095)
    assert by["q1"]["range"] == pytest.approx(0.2)
    assert by["q1"]["mean_abs_dev"] == pytest.approx(0.1)
    assert by["q2"]["std"] == 0.0 and by["q2"]["range"] == 0.0
    assert r["mean_std"] == pytest.approx(0.07071067811865476)
    assert r["mean_range"] == pytest.approx(0.1)
    assert r["fraction_multi_paraphrase"] == pytest.approx(0.5)
    assert r["worst_items"][0]["item_id"] == "q1"


def test_generate_stable_vs_noisy():
    stable = analyze(generate(200, 42, "stable"))
    noisy = analyze(generate(200, 42, "noisy"))
    assert stable["mean_std"] < 0.05 < noisy["mean_std"]
    assert stable["n_items"] == 200 and stable["n"] == 1000
    assert generate(5, 7, "stable") == generate(5, 7, "stable")
    assert all(0.0 <= s <= 1.0 for _, _, s in generate(20, 1, "noisy"))


def test_load_aliases_and_validation(tmp_path):
    f = tmp_path / "in.jsonl"
    f.write_text('{"item_id": "q", "variant": "v1", "accuracy": 80}\n{"item_id": "q", "paraphrase": "v2", "score": 0.6}\n')
    assert load_jsonl(str(f)) == [("q", "v1", 0.8), ("q", "v2", 0.6)]
    bad = tmp_path / "bad.jsonl"
    bad.write_text('{"item_id": "q", "paraphrase_id": "p", "score": "high"}\n')
    with pytest.raises(ValueError, match="line 1"):
        load_jsonl(str(bad))
    with pytest.raises(ValueError, match="no records"):
        analyze([])


def test_cli_json_plain_thresholds_stdin_emit(capsys, monkeypatch):
    assert main(["--generate", "200", "--seed", "42", "--mode", "stable", "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["schema"] == "continuous/paraphrase-variance/v1" and out["mean_std"] < 0.05
    assert main(["--generate", "100", "--seed", "42", "--mode", "noisy", "--max-mean-std", "0.05"]) == 2
    assert "mean_std=" in capsys.readouterr().out
    assert main(["--generate", "2", "--seed", "1", "--paraphrases", "3", "--emit-jsonl"]) == 0
    assert len(capsys.readouterr().out.strip().splitlines()) == 6
    monkeypatch.setattr(sys, "stdin", __import__("io").StringIO(
        '{"item_id": "q", "paraphrase_id": "p0", "score": 0.9}\n{"item_id": "q", "paraphrase_id": "p1", "score": 0.9}\n'))
    assert main(["--input", "-"]) == 0
    assert "mean_std=0.0000" in capsys.readouterr().out
    assert main(["--input", "/nonexistent.jsonl"]) == 1
