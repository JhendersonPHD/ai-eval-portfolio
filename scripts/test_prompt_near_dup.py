import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import prompt_near_dup as cli  # noqa: E402


def test_jaccard_and_normalize():
    assert cli.jaccard({"a", "b", "c"}, {"a", "b", "d"}) == pytest.approx(0.5)
    assert cli.jaccard(set(), set()) == 1.0
    assert cli.jaccard({"a"}, set()) == 0.0
    assert cli.normalize("Hello, WORLD! 42") == "hello world 42"


def test_identical_and_disjoint():
    records = [
        {"id": "a", "prompt": "Explain photosynthesis simply"},
        {"id": "b", "prompt": "explain photosynthesis simply!"},
        {"id": "c", "prompt": "Quantum tunneling in semiconductors"},
    ]
    r = cli.score(records)
    assert r["n_flagged"] == 1 and r["pairs"][0]["similarity"] == 1.0
    assert r["unique_normalized"] == 2 and r["n_pairs"] == 3


def test_threshold_boundary_and_partial():
    # {alpha,beta,gamma,delta} vs {alpha,beta,gamma,epsilon} = 3/5 = 0.6
    records = [
        {"id": "a", "prompt": "alpha beta gamma delta"},
        {"id": "b", "prompt": "alpha beta gamma epsilon"},
    ]
    assert cli.score(records, threshold=0.6)["n_flagged"] == 1
    assert cli.score(records, threshold=0.61)["n_flagged"] == 0
    assert cli.score(records)["n_flagged"] == 0  # default 0.80


def test_skips_and_fallback_keys():
    records = [
        {"id": "a", "text": "what is two plus two"},
        {"id": "b", "question": "what is two plus two"},
        {"id": "c", "prompt": "   "},
        {"id": "d"},
    ]
    r = cli.score(records)
    assert r["total"] == 4 and r["usable"] == 2 and r["skipped"] == 2
    assert r["n_flagged"] == 1


def test_cli_json_plain_missing_and_fail_on_dup(tmp_path):
    p = tmp_path / "suite.jsonl"
    p.write_text(json.dumps({"id": "a", "prompt": "same prompt here"}) + "\n"
                 + json.dumps({"id": "b", "prompt": "same prompt here"}) + "\n",
                 encoding="utf-8")
    script = str(Path(cli.__file__))
    j = subprocess.run([sys.executable, script, "--input", str(p), "--json"],
                       capture_output=True, text=True)
    assert j.returncode == 0, j.stderr
    assert json.loads(j.stdout)["schema"] == "continuous/prompt-near-dup/v1"
    plain = subprocess.run([sys.executable, script, "--input", str(p)],
                           capture_output=True, text=True)
    assert plain.returncode == 0 and "n_flagged: 1" in plain.stdout
    dup = subprocess.run([sys.executable, script, "--input", str(p), "--fail-on-dup"],
                         capture_output=True, text=True)
    assert dup.returncode == 2
    missing = subprocess.run([sys.executable, script, "--input",
                              str(tmp_path / "nope.jsonl")], capture_output=True, text=True)
    assert missing.returncode == 1
