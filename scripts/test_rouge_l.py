import json
import pytest
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import rouge_l as cli  # noqa: E402


def test_rouge_l_hand_computed():
    # pred 3 tokens, ref 5, LCS 3 -> P=1.0, R=0.6, F1=0.75
    r = cli.rouge_l("the cat sat", "the cat sat on mat")
    assert r["precision"] == 1.0 and r["recall"] == 0.6 and r["lcs"] == 3
    assert r["f1"] == pytest.approx(0.75)
    assert cli.rouge_l("same text", "same text")["f1"] == 1.0
    assert cli.rouge_l("alpha beta", "gamma delta")["f1"] == 0.0
    # order matters: LCS of reversed pair is 1, not 2
    assert cli.rouge_l("a b", "b a")["lcs"] == 1


def test_empty_and_exact_match_normalization():
    assert cli.rouge_l("", "")["f1"] == 1.0
    assert cli.rouge_l("", "hello")["f1"] == 0.0
    assert cli.rouge_l("hello", "")["f1"] == 0.0
    assert cli.exact_match("The Cat, sat!", "the cat sat") is True
    assert cli.exact_match("cat sat", "cat sat down") is False


def test_analyze_multi_reference_best_wins():
    recs = [
        {"id": "x", "prediction": "the cat sat", "references": ["dog runs", "the cat sat on mat"]},
        {"id": "y", "prediction": "nope", "references": ["nope"]},
    ]
    r = cli.analyze(recs)
    assert r["n"] == 2 and r["records"][0]["f1"] == pytest.approx(0.75) and r["records"][1]["f1"] == 1.0
    assert r["mean_f1"] == pytest.approx(0.875) and r["exact_match_rate"] == 0.5
    try:
        cli.analyze([])
    except ValueError:
        pass
    else:
        raise AssertionError("empty must raise")


def _run(args, **kw):
    return subprocess.run([sys.executable, str(Path(cli.__file__)), *args],
                          capture_output=True, text=True, **kw)


def test_cli_json_plain_stdin_and_errors(tmp_path):
    f = tmp_path / "pairs.jsonl"
    f.write_text(
        json.dumps({"prediction": "the cat sat", "reference": "the cat sat on mat"}) + "\n"
        + json.dumps({"prediction": "nope", "reference": "nope"}) + "\n",
        encoding="utf-8")
    j = _run(["--input", str(f), "--json"])
    assert j.returncode == 0, j.stderr
    payload = json.loads(j.stdout)
    assert payload["schema"] == "continuous/rouge-l/v1"
    assert payload["mean_f1"] == pytest.approx(0.875) and payload["exact_match_rate"] == 0.5
    plain = _run(["--input", str(f)])
    assert plain.returncode == 0 and "mean_f1: 0.8750" in plain.stdout
    assert _run(["--input", str(f), "--min-f1", "0.9"]).returncode == 2
    assert _run(["--input", str(f), "--min-f1", "0.8"]).returncode == 0
    assert _run(["--input", str(tmp_path / "nope.jsonl")]).returncode == 1
    stdin = _run(["--input", "-", "--json"], input=f.read_text())
    assert stdin.returncode == 0 and json.loads(stdin.stdout)["n"] == 2


def test_cli_bad_records(tmp_path):
    for text in ('{"prediction": "x"}\n', '{"prediction": 1, "reference": "x"}\n',
                 '{"prediction": "x", "references": []}\n', 'not json\n'):
        f = tmp_path / "bad.jsonl"
        f.write_text(text, encoding="utf-8")
        assert _run(["--input", str(f)]).returncode == 1, text
