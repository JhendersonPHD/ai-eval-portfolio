import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import ter_chrfpp as tc  # noqa: E402

CLI = Path(__file__).parent / "ter_chrfpp.py"


def run_cli(tmp_path, records, *extra, stdin=False):
    if stdin:
        data = "".join(json.dumps(r) + "\n" for r in records)
        return subprocess.run([sys.executable, str(CLI), "--input", "-", "--json", *extra],
                              input=data, capture_output=True, text=True)
    path = tmp_path / "pairs.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
    return subprocess.run([sys.executable, str(CLI), "--input", str(path), "--json", *extra],
                          capture_output=True, text=True)


def test_ter_known_distances():
    assert tc.ter("the cat sat", "the cat sat") == pytest.approx(0.0)
    assert tc.ter("the dog sat", "the cat sat") == pytest.approx(1 / 3)  # 1 substitution
    assert tc.ter("the cat", "the cat sat") == pytest.approx(1 / 3)  # 1 deletion
    assert tc.ter("the cat sat now", "the cat sat") == pytest.approx(1 / 3)  # 1 insertion
    assert tc.ter("", "the cat sat") == pytest.approx(1.0)


def test_chrfpp_identical_and_disjoint():
    assert tc.chrfpp("hello world", "hello world") == pytest.approx(100.0)
    assert tc.chrfpp("abc", "xyz") == pytest.approx(0.0)
    assert 0.0 < tc.chrfpp("hello wurld", "hello world") < 100.0


def test_chrfpp_beta_weights_recall():
    # Hyp is a strict prefix of ref: recall < precision, beta=2 rewards recall.
    score = tc.chrfpp("hello", "hello world")
    assert 0.0 < score < 100.0


def test_analyze_corpus_aggregation():
    r = tc.analyze([("the cat sat", "the cat sat"), ("the dog sat", "the cat sat")])
    assert r["mean_ter"] == pytest.approx(1 / 6)
    assert r["corpus_ter"] == pytest.approx(1 / 6)  # 1 edit / 6 ref tokens
    assert r["corpus_chrfpp"] < 100.0 and r["pairs"] == 2
    assert r["schema"] == "continuous/ter-chrfpp/v1"


def test_cli_aliases_and_thresholds(tmp_path):
    data = [{"prediction": "the dog sat", "target": "the cat sat"}]
    assert run_cli(tmp_path, data, "--max-ter", "0.5", stdin=True).returncode == 0
    assert run_cli(tmp_path, data, "--max-ter", "0.2", stdin=True).returncode == 2
    assert run_cli(tmp_path, data, "--min-chrfpp", "100", stdin=True).returncode == 2


def test_cli_custom_fields(tmp_path):
    data = [{"cand": "hello world", "gold": "hello world"}]
    proc = run_cli(tmp_path, data, "--hyp-field", "cand", "--ref-field", "gold", stdin=True)
    assert proc.returncode == 0, proc.stderr
    out = json.loads(proc.stdout)
    assert out["corpus_ter"] == pytest.approx(0.0)
    assert out["corpus_chrfpp"] == pytest.approx(100.0)


def test_validation_errors(tmp_path):
    assert run_cli(tmp_path, [{"hypothesis": "x", "reference": ""}]).returncode == 1
    assert run_cli(tmp_path, [{"hypothesis": "x"}]).returncode == 1
    assert run_cli(tmp_path, [{"hypothesis": 1, "reference": "x"}]).returncode == 1
    assert run_cli(tmp_path, []).returncode == 1


def test_text_smoke(tmp_path):
    path = tmp_path / "pairs.jsonl"
    path.write_text(json.dumps({"hypothesis": "the cat sat", "reference": "the cat sat"}) + "\n",
                    encoding="utf-8")
    proc = subprocess.run([sys.executable, str(CLI), "--input", str(path)], capture_output=True, text=True)
    assert proc.returncode == 0 and "corpus_ter=0.0000" in proc.stdout and "corpus_chrfpp=100.0000" in proc.stdout
