import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import auc_roc_pr as au  # noqa: E402

CLI = Path(__file__).parent / "auc_roc_pr.py"


def run_cli(tmp_path, records, *extra):
    path = tmp_path / "scores.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
    return subprocess.run([sys.executable, str(CLI), "--input", str(path), "--json", *extra],
                          capture_output=True, text=True)


def test_perfect_and_reversed_ranking():
    perfect = [(1, 0.9), (1, 0.8), (0, 0.2), (0, 0.1)]
    assert au.analyze(perfect)["roc_auc"] == pytest.approx(1.0)
    assert au.analyze([(1 - y, s) for y, s in perfect])["roc_auc"] == pytest.approx(0.0)
    assert au.analyze(perfect)["pr_auc"] == pytest.approx(1.0)


def test_ties_count_half():
    # one positive and one negative tied -> AUC 0.5
    assert au.analyze([(1, 0.5), (0, 0.5)])["roc_auc"] == pytest.approx(0.5)


def test_known_partial_auc():
    # pos scores 0.9, 0.4 ; neg 0.6, 0.1 -> 3 of 4 pairs correct
    r = au.analyze([(1, 0.9), (1, 0.4), (0, 0.6), (0, 0.1)])
    assert r["roc_auc"] == pytest.approx(0.75)
    assert 0.0 < r["pr_auc"] < 1.0


def test_sweep_rows_descending_and_consistent():
    r = au.analyze([(1, 0.9), (1, 0.4), (0, 0.6), (0, 0.1)])
    thresholds = [row["threshold"] for row in r["sweep"]]
    assert thresholds == sorted(thresholds, reverse=True)
    top = r["sweep"][0]
    assert top == {"threshold": 0.9, "tp": 1, "fp": 0, "fn": 1, "tn": 2,
                   "precision": 1.0, "recall": 0.5, "fpr": 0.0}


def test_cli_min_roc_auc_and_single_class(tmp_path):
    good = [{"label": 1, "score": 0.9}, {"label": 0, "score": 0.1}]
    assert run_cli(tmp_path, good, "--min-roc-auc", "0.9").returncode == 0
    assert run_cli(tmp_path, [{"label": 1, "score": 0.8}, {"label": 0, "score": 0.9}],
                   "--min-roc-auc", "0.9").returncode == 2
    single = run_cli(tmp_path, [{"label": 1, "score": 0.9}, {"label": 1, "score": 0.2}])
    assert single.returncode == 1 and "both classes" in single.stderr


def test_cli_aliases_and_bad_label(tmp_path):
    proc = run_cli(tmp_path, [{"y": 1, "prob": 0.9}, {"y": 0, "prob": 0.1}])
    assert proc.returncode == 0 and json.loads(proc.stdout)["roc_auc"] == pytest.approx(1.0)
    assert run_cli(tmp_path, [{"label": 2, "score": 0.5}, {"label": 0, "score": 0.1}]).returncode == 1
