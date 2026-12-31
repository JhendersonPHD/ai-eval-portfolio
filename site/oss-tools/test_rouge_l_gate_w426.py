import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from rouge_l_gate import demo_data, lcs_length, main, rouge_l, score_rouge_l, tokenize  # noqa: E402

HERE = Path(__file__).parent


def test_tokenize_lowercase_alnum():
    assert tokenize("The Cat! sat-on 42.") == ["the", "cat", "sat", "on", "42"]


def test_lcs_length():
    assert lcs_length(["a", "b", "c", "d"], ["b", "d", "a"]) == 2
    assert lcs_length([], ["a"]) == 0
    assert lcs_length(["x"], ["x"]) == 1


def test_rouge_l_hand_computed():
    r = rouge_l("the cat sat", "the cat sat on mat")
    assert r == {"precision": 1.0, "recall": 0.6, "f1": 0.75, "lcs": 3,
                 "pred_tokens": 3, "ref_tokens": 5}
    assert rouge_l("dog runs fast", "cat sleeps")["f1"] == 0.0
    assert rouge_l("", "cat")["f1"] == 0.0


def test_demo_macro_mean_hand_computed():
    result = score_rouge_l(demo_data())
    assert result["mean_f1"] == 0.5833 and result["passes"] and result["n_pairs"] == 3


def test_threshold_and_validation():
    assert not score_rouge_l(demo_data(), min_f1=0.9)["passes"]
    with pytest.raises(ValueError):
        score_rouge_l([])
    with pytest.raises(ValueError):
        score_rouge_l([{"prediction": 1, "reference": "x"}])
    with pytest.raises(ValueError):
        score_rouge_l(demo_data(), min_f1=float("nan"))


def test_zero_leak_output():
    out = json.dumps(score_rouge_l(demo_data()))
    for word in ("cat", "dog", "sleeps", "mat"):
        assert word not in out


def test_cli_demo_exit_0():
    p = subprocess.run([sys.executable, str(HERE / "rouge_l_gate.py"), "--demo"],
                       capture_output=True, text=True)
    assert p.returncode == 0 and p.stdout.startswith("PASS"), p.stdout + p.stderr


def test_cli_input_and_usage_errors(tmp_path):
    f = tmp_path / "pairs.json"
    f.write_text(json.dumps([{"prediction": "a b", "reference": "a b"}]))
    assert main(["--input", str(f)]) == 0
    # W1573 made an out-of-domain threshold a usage error, not a verdict.
    assert main(["--input", str(f), "--min-f1", "1.1"]) == 2
    assert main([]) == 2
    assert main(["--input", str(tmp_path / "missing.json")]) == 2
