import json
import pytest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from pr_auc_cli import average_precision, build_report, load_records, pr_auc, pr_curve  # noqa: E402


def _records():
    return [{"score": 0.9, "label": 1}, {"score": 0.8, "label": 1},
            {"score": 0.7, "label": 0}, {"score": 0.6, "label": 1},
            {"score": 0.5, "label": 0}, {"score": 0.4, "label": 0}]


def test_perfect_and_worst_rankings():
    perfect = [{"score": 0.9, "label": 1}, {"score": 0.8, "label": 1},
               {"score": 0.2, "label": 0}, {"score": 0.1, "label": 0}]
    assert average_precision(pr_curve(perfect)) == 1.0
    assert pr_auc(pr_curve(perfect)) == 1.0
    worst = [{"score": 0.9, "label": 0}, {"score": 0.8, "label": 0},
             {"score": 0.2, "label": 1}, {"score": 0.1, "label": 1}]
    assert average_precision(pr_curve(worst)) == pytest.approx(5 / 12)  # 0.5*(1/3) + 0.5*(1/2)
    assert 0.0 < pr_auc(pr_curve(worst)) < 1.0


def test_mixed_ranking_hand_computed():
    points = pr_curve(_records())
    # thresholds desc: AP = 1/3*1 + 1/3*1 + 1/3*(3/4) = 11/12
    assert average_precision(points) == 11 / 12
    assert 0.0 <= pr_auc(points) <= 1.0


def test_bootstrap_ci_brackets_point_estimate():
    report = build_report(_records(), resamples=200, seed=7)
    for key in ("average_precision", "pr_auc"):
        ci = report["bootstrap"]["ci"][key]
        assert ci["low"] <= report[key] <= ci["high"]
        assert 0.0 <= ci["low"] <= ci["high"] <= 1.0


def test_load_and_main(tmp_path):
    path = tmp_path / "scores.jsonl"
    path.write_text("\n".join(json.dumps(r) for r in _records()) + "\n", encoding="utf-8")
    assert len(load_records(path)) == 6
    dest = tmp_path / "report.json"
    assert __import__("pr_auc_cli").main([str(path), "--resamples", "50", "--out", str(dest)]) == 0
    report = json.loads(dest.read_text())
    assert report["schema"] == "l3-portfolio/pr-auc/v1" and report["n_positive"] == 3
    single = tmp_path / "single.jsonl"
    single.write_text('{"score": 0.5, "label": 1}\n', encoding="utf-8")
    assert __import__("pr_auc_cli").main([str(single)]) == 2
    assert __import__("pr_auc_cli").main([str(tmp_path / "missing.jsonl")]) == 2
