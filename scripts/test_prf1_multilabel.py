import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import prf1_multilabel as pf  # noqa: E402

CLI = Path(__file__).parent / "prf1_multilabel.py"


def run_cli(tmp_path, records, *extra):
    path = tmp_path / "preds.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
    return subprocess.run([sys.executable, str(CLI), "--input", str(path), "--json", *extra],
                          capture_output=True, text=True)


def test_perfect_predictions_all_ones():
    r = pf.analyze([({"a", "b"}, {"a", "b"}), (set(), set())])
    assert r["micro"]["f1"] == pytest.approx(1.0)
    assert r["macro"]["f1"] == pytest.approx(1.0)


def test_known_micro_and_macro():
    # rec1: a TP, b FN, c FP ; rec2: b TP. a: P=R=F1=1 ; b: P 1 R .5 F1 2/3 ; c: F1 0
    # micro: TP2 FP1 FN1 -> 2/3 ; macro F1 = (1 + 2/3 + 0)/3 = 5/9
    r = pf.analyze([({"a", "b"}, {"a", "c"}), ({"b"}, {"b"})])
    assert r["per_label"]["a"]["f1"] == pytest.approx(1.0)
    assert r["per_label"]["b"]["recall"] == pytest.approx(0.5)
    assert r["per_label"]["c"]["fn"] == 0 and r["per_label"]["c"]["fp"] == 1
    assert r["micro"]["f1"] == pytest.approx(2 / 3)
    assert r["macro"]["f1"] == pytest.approx(5 / 9)


def test_macro_differs_from_micro_on_imbalanced_labels():
    # frequent label perfect, rare label missed entirely
    records = [({"common"}, {"common"})] * 9 + [({"rare"}, set())]
    r = pf.analyze(records)
    assert r["micro"]["f1"] == pytest.approx(18 / 19)  # TP9 FN1
    assert r["macro"]["f1"] == pytest.approx(0.5)  # (1.0 + 0.0) / 2


def test_duplicates_collapse_and_int_labels_coerced(tmp_path):
    proc = run_cli(tmp_path, [{"y_true": [1, 1, "x"], "y_pred": [1, "x"]}])
    assert proc.returncode == 0, proc.stderr
    assert json.loads(proc.stdout)["micro"]["f1"] == pytest.approx(1.0)


def test_cli_min_f1_exit_codes(tmp_path):
    assert run_cli(tmp_path, [{"gold": ["a"], "pred": ["a"]}], "--min-f1", "0.9").returncode == 0
    assert run_cli(tmp_path, [{"gold": ["a"], "pred": ["b"]}], "--min-f1", "0.9").returncode == 2


def test_cli_rejects_non_list_and_empty(tmp_path):
    assert run_cli(tmp_path, [{"gold": "a", "pred": []}]).returncode == 1
    empty = tmp_path / "empty.jsonl"
    empty.write_text("", encoding="utf-8")
    proc = subprocess.run([sys.executable, str(CLI), "--input", str(empty)], capture_output=True, text=True)
    assert proc.returncode == 1
