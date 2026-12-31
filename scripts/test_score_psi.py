import json
import math
import sys

import pytest

from score_psi import analyze, generate, load_jsonl, main


def test_hand_computed_two_bins():
    # baseline [.5,.5] vs current [.75,.25] over [0,1] 2 bins: psi = 0.25*ln(3)
    r = analyze([0.1, 0.1, 0.9, 0.9], [0.1, 0.1, 0.1, 0.9], bins=2)
    assert r["psi"] == pytest.approx(0.25 * math.log(3))
    assert r["verdict"] == "significant" and r["bins"] == 2
    assert r["bin_detail"][0]["expected"] == pytest.approx(0.5)
    assert r["bin_detail"][0]["actual"] == pytest.approx(0.75)
    assert analyze([0.5, 0.5], [0.5, 0.5], bins=2)["psi"] == pytest.approx(0.0)


def test_epsilon_floor_and_quantile_binning():
    r = analyze([0.1, 0.9], [0.1, 0.1], bins=2)  # current empty in bin 1
    assert r["psi"] > 0 and all(d["actual"] > 0 for d in r["bin_detail"])
    q = analyze([i / 100 for i in range(1, 100)], [i / 100 for i in range(1, 100)],
                bins=10, binning="quantile")
    assert q["psi"] == pytest.approx(0.0) and q["bins"] <= 10
    with pytest.raises(ValueError, match="outside"):
        analyze([0.5], [1.5], bins=2)


def test_load_aliases_and_validation(tmp_path):
    f = tmp_path / "in.jsonl"
    f.write_text('{"set": "base", "value": 0.2}\n{"period": "prod", "prob": 0.8}\n')
    assert load_jsonl(str(f)) == ([0.2], [0.8])
    bad = tmp_path / "bad.jsonl"
    bad.write_text('{"split": "middle", "score": 0.5}\n')
    with pytest.raises(ValueError, match="line 1"):
        load_jsonl(str(bad))


def test_generate_ordering_and_determinism():
    stable = analyze(*generate(2000, 42, "stable"), bins=10)
    shifted = analyze(*generate(2000, 42, "shifted"), bins=10)
    reversed_ = analyze(*generate(2000, 42, "reversed"), bins=10)
    assert stable["psi"] < 0.1 < shifted["psi"] and reversed_["psi"] > 0.25
    assert generate(10, 7, "stable") == generate(10, 7, "stable")


def test_cli_json_plain_thresholds_stdin_emit(capsys, monkeypatch):
    assert main(["--generate", "2000", "--seed", "42", "--mode", "stable", "--max-psi", "0.1", "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["schema"] == "continuous/score-psi/v1" and out["verdict"] == "stable"
    assert main(["--generate", "200", "--seed", "42", "--mode", "shifted", "--max-psi", "0.1"]) == 2
    assert "psi=" in capsys.readouterr().out
    assert main(["--generate", "5", "--seed", "1", "--emit-jsonl"]) == 0
    assert len(capsys.readouterr().out.strip().splitlines()) == 10  # 5 per split
    monkeypatch.setattr(sys, "stdin", __import__("io").StringIO(
        '{"split": "baseline", "score": 0.1}\n{"split": "baseline", "score": 0.9}\n'
        '{"split": "current", "score": 0.1}\n{"split": "current", "score": 0.9}\n'))
    assert main(["--input", "-", "--bins", "2"]) == 0
    assert "psi=0.0000" in capsys.readouterr().out
    assert main(["--input", "/nonexistent.jsonl"]) == 1
