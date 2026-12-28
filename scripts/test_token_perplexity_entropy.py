import json
import math
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import token_perplexity_entropy as tpe  # noqa: E402

CLI = Path(__file__).parent / "token_perplexity_entropy.py"


def run_cli(tmp_path, records, *extra, stdin=False):
    if stdin:
        data = "".join(json.dumps(r) + "\n" for r in records)
        return subprocess.run([sys.executable, str(CLI), "--input", "-", "--json", *extra],
                              input=data, capture_output=True, text=True)
    path = tmp_path / "tokens.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
    return subprocess.run([sys.executable, str(CLI), "--input", str(path), "--json", *extra],
                          capture_output=True, text=True)


def test_known_perplexity_and_nll():
    # probs 0.5, 0.25 -> mean logprob -(ln2+ln4)/2, perplexity sqrt(2*4)=2.828...
    r = tpe.analyze([("r1", [math.log(0.5), math.log(0.25)], None)])
    assert r["perplexity"] == pytest.approx(math.sqrt(8))
    assert r["per_record"][0]["total_nll"] == pytest.approx(math.log(8))
    assert r["schema"] == "continuous/token-perplexity-entropy/v1"


def test_entropy_mean_and_coverage():
    r = tpe.analyze([("r1", [-0.1, -0.2], [0.5, 1.5]), ("r2", [-0.3], None)])
    assert r["mean_entropy"] == pytest.approx(1.0)  # token-weighted over r1 only
    assert r["entropy_token_coverage"] == pytest.approx(2 / 3)
    assert r["per_record"][1]["mean_entropy"] is None


def test_aggregate_is_token_weighted_not_record_mean():
    # r1: 1 token ppl 2; r2: 3 tokens ppl 1 -> overall exp((ln2)/4), macro (2+1)/2
    r = tpe.analyze([("r1", [math.log(0.5)], None),
                     ("r2", [0.0, 0.0, 0.0], None)])
    assert r["perplexity"] == pytest.approx(2 ** 0.25)
    assert r["mean_per_record_perplexity"] == pytest.approx(1.5)


def test_tokens_form_and_aliases(tmp_path):
    rec = {"id": "t", "tokens": [{"logprob": math.log(0.5), "entropy": 0.7}]}
    proc = run_cli(tmp_path, [rec])
    assert proc.returncode == 0, proc.stderr
    assert json.loads(proc.stdout)["mean_entropy"] == pytest.approx(0.7)
    proc = run_cli(tmp_path, [{"id": "a", "log_probs": [math.log(0.5)]}], stdin=True)
    assert proc.returncode == 0 and json.loads(proc.stdout)["perplexity"] == pytest.approx(2.0)


def test_cli_threshold_exit_codes(tmp_path):
    good = [{"id": "g", "logprobs": [math.log(0.9)]}]  # ppl ~1.11
    bad = [{"id": "b", "logprobs": [math.log(0.1)]}]   # ppl 10
    assert run_cli(tmp_path, good, "--max-perplexity", "2").returncode == 0
    assert run_cli(tmp_path, bad, "--max-perplexity", "2").returncode == 2
    assert run_cli(tmp_path, [{"id": "e", "logprobs": [-0.1], "entropies": [3.0]}],
                   "--max-entropy", "1").returncode == 2


def test_validation_errors(tmp_path):
    assert run_cli(tmp_path, [{"id": "x", "logprobs": [0.5]}]).returncode == 1  # logprob > 0
    assert run_cli(tmp_path, [{"id": "x", "logprobs": [-0.1], "entropies": [0.1, 0.2]}]).returncode == 1
    assert run_cli(tmp_path, [{"id": "x", "logprobs": []}]).returncode == 1
    assert run_cli(tmp_path, [{"id": "x", "logprobs": ["-0.1"]}]).returncode == 1
    assert run_cli(tmp_path, []).returncode == 1  # empty file


def test_text_smoke_and_per_record_fields(tmp_path):
    path = tmp_path / "t.jsonl"
    path.write_text(json.dumps({"id": "r", "logprobs": [math.log(0.5)]}) + "\n", encoding="utf-8")
    proc = subprocess.run([sys.executable, str(CLI), "--input", str(path)],
                          capture_output=True, text=True)
    assert proc.returncode == 0 and "perplexity=2.0000" in proc.stdout
    r = tpe.analyze([("r", [math.log(0.5)], [0.25])])
    row = r["per_record"][0]
    assert row["n_tokens"] == 1 and row["has_entropy"] is True
    assert row["mean_entropy"] == pytest.approx(0.25)
