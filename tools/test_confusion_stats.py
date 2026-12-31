import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from confusion_stats import StatsError, compute_stats, load_pairs, main  # noqa: E402


def test_binary_known_values():
    # 8 pairs: 3 TP, 1 FP, 1 FN, 3 TN for positive class.
    pairs = ([("positive", "positive")] * 3 + [("negative", "positive")]
             + [("positive", "negative")] + [("negative", "negative")] * 3)
    stats = compute_stats(pairs)
    pos = stats["per_class"]["positive"]
    assert pos["precision"] == pytest.approx(0.75)
    assert pos["recall"] == pytest.approx(0.75)
    assert pos["f1"] == pytest.approx(0.75)
    assert pos["support"] == 4
    assert stats["accuracy"] == pytest.approx(6 / 8)
    assert stats["micro"]["precision"] == pytest.approx(6 / 8)
    assert stats["macro"]["f1"] == pytest.approx(0.75)
    assert stats["mcc"] == pytest.approx(0.5)


def test_perfect_and_single_class():
    perfect = compute_stats([("a", "a"), ("b", "b")])
    assert perfect["accuracy"] == 1.0 and perfect["mcc"] == pytest.approx(1.0)
    single = compute_stats([("a", "a"), ("a", "a")])
    assert single["mcc"] is None  # denominator 0: no variation
    assert single["per_class"]["a"]["precision"] == 1.0


def test_pred_map_and_load_errors(tmp_path):
    path = tmp_path / "r.jsonl"
    path.write_text('{"class": "positive", "verdict": "SAME"}\n'
                    '{"class": "negative", "verdict": "CLOSE"}\n')
    pairs = load_pairs(path, pred_map={"SAME": "positive", "CLOSE": "negative"})
    assert pairs == [("positive", "positive"), ("negative", "negative")]
    bad = tmp_path / "bad.jsonl"
    bad.write_text('{"class": "positive"}\n')
    with pytest.raises(StatsError, match="missing"):
        load_pairs(bad)
    assert main([str(path), "--pred-map", '{"SAME": "positive", "CLOSE": "negative"}',
                 "--json"]) == 0


def test_main_live_shape(tmp_path, capsys):
    path = tmp_path / "r.jsonl"
    path.write_text('{"class": "positive", "verdict": "positive"}\n'
                    '{"class": "negative", "verdict": "positive"}\n')
    assert main([str(path), "--json"]) == 0
    stats = json.loads(capsys.readouterr().out)
    assert stats["per_class"]["negative"]["recall"] == 0.0
    assert stats["per_class"]["negative"]["precision"] is None  # never predicted
