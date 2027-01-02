import pytest

from wt4_act_seq_r05 import (canonical_step, evaluate_pairs, levenshtein,
                             levenshtein_ratio, score_pair)


def test_distance_and_ratio():
    assert levenshtein([], []) == 0 and levenshtein_ratio([], []) == 1.0
    assert levenshtein(["click:a"], ["click:a"]) == 0
    assert levenshtein(["click:a", "type:x"], ["click:a"]) == 1  # deletion
    assert levenshtein(["click:a"], ["click:b"]) == 1  # substitution
    assert levenshtein(["click:a", "type:x"], ["type:x", "click:a"]) == 2
    assert levenshtein_ratio(["click:a"], []) == 0.0
    assert levenshtein_ratio(["click:a", "type:x"], ["click:a"]) == pytest.approx(0.5)


def test_canonicalization():
    assert canonical_step({"action": " Click ", "target": " Submit "}) == "click:submit"
    assert canonical_step({"type": "type", "text": "Hello"}) == "type:hello"
    assert canonical_step(" CLICK:Submit ") == "click:submit"
    assert levenshtein([{"action": "click", "target": "a"}], ["click:a"]) == 0
    with pytest.raises(ValueError):
        canonical_step({"target": "a"})
    with pytest.raises(ValueError):
        canonical_step("")


def test_score_and_batch():
    r = score_pair(["click:a", "type:x"], ["click:a", "type:x"], thresholds=(1.0,))
    assert r["distance"] == 0 and r["ratio"] == 1.0 and r["exact_match"]
    assert r["passes"] == {"1.0": True}
    entries, report = evaluate_pairs([
        (["click:a"], ["click:a"]),
        (["click:a", "type:x"], ["click:a"]),
    ])
    assert report["checked"] == 2 and report["mean_ratio"] == pytest.approx(0.75)
    assert report["exact_match_rate"] == 0.5 and report["pass@1.0"] == 0.5
    assert entries[1]["distance"] == 1
    assert evaluate_pairs([])[1]["mean_ratio"] == 0.0
