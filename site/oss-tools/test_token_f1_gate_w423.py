import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from token_f1_gate import demo_data, main, score_token_f1, token_f1, tokenize  # noqa: E402


def test_tokenize_squad_style():
    assert tokenize("The cat's SAT, on the mat!") == ["the", "cat", "s", "sat", "on", "the", "mat"]


def test_exact_match_and_partial_overlap():
    assert token_f1("the cat sat on the mat", "the cat sat on the mat")["f1"] == 1.0
    r = token_f1("paris is capital of france", "paris is the capital of france")
    assert r == {"precision": 1.0, "recall": 0.8333, "f1": 0.9091,
                 "common": 5, "pred_tokens": 5, "gold_tokens": 6}
    assert token_f1("a quick brown fox leaps", "the quick brown fox jumps")["f1"] == 0.6


def test_multiset_overlap_counts_repeats():
    # "the the the" vs "the the": common=2, P=2/3, R=1.0, F1=0.8
    r = token_f1("the the the", "the the")
    assert r["common"] == 2 and r["f1"] == 0.8


def test_empty_conventions():
    assert token_f1("", "")["f1"] == 1.0
    assert token_f1("", "gold answer")["f1"] == 0.0
    assert token_f1("some answer", "")["f1"] == 0.0


def test_demo_macro_mean_and_floor():
    r = score_token_f1(demo_data())
    assert r["n"] == 3 and r["mean_f1"] == 0.8364 and r["passes"] is True
    assert score_token_f1(demo_data(), min_f1=0.9)["passes"] is False
    # Zero-leak: no answer text in the result.
    assert "cat" not in json.dumps(r) and "paris" not in json.dumps(r)


def test_single_pair_and_bad_inputs():
    r = score_token_f1({"prediction": "a b", "gold": "a b"})
    assert r["n"] == 1 and r["mean_f1"] == 1.0
    for bad in ([], {"prediction": "x"}, {"prediction": 1, "gold": "x"}, "nope", [{"gold": "x"}]):
        try:
            score_token_f1(bad)
        except ValueError:
            pass
        else:
            raise AssertionError(f"expected ValueError for {bad}")


def test_main_demo_and_json(tmp_path):
    assert main(["--demo"]) == 0
    assert main(["--demo", "--min-f1", "0.9"]) == 1
    assert main(["--demo", "--input", str(tmp_path / "x.json")]) == 2
    assert main(["--demo", "--json"]) == 0
