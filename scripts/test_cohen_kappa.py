import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import cohen_kappa as ck  # noqa: E402

CLI = Path(__file__).parent / "cohen_kappa.py"


def run_cli(tmp_path, records, *extra):
    path = tmp_path / "pairs.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
    return subprocess.run([sys.executable, str(CLI), "--input", str(path), "--json", *extra],
                          capture_output=True, text=True)


def test_perfect_agreement_kappa_one():
    r = ck.analyze([("yes", "yes"), ("no", "no"), ("yes", "yes")])
    assert r["kappa"] == pytest.approx(1.0)
    assert r["confusion_matrix"] == [[1, 0], [0, 2]]  # labels sorted: no, yes


def test_known_kappa_value():
    # 20 pairs: 8 agree on A, 8 agree on B, 2 A->B, 2 B->A => po=0.8, pe=0.5, kappa=0.6
    pairs = [("A", "A")] * 8 + [("B", "B")] * 8 + [("A", "B")] * 2 + [("B", "A")] * 2
    r = ck.analyze(pairs)
    assert r["observed_agreement"] == pytest.approx(0.8)
    assert r["expected_agreement"] == pytest.approx(0.5)
    assert r["kappa"] == pytest.approx(0.6)
    assert r["confusion_matrix"] == [[8, 2], [2, 8]]


def test_quadratic_weights_penalize_far_disagreements_less_than_linear():
    # 3 labels, only 1-step (low<->mid) disagreements: quadratic weight 8/9 > linear 2/3
    pairs = [("low", "low")] * 5 + [("mid", "mid")] * 5 + [("high", "high")] * 5 \
        + [("low", "mid")] * 2 + [("mid", "low")] * 2
    lin = ck.analyze(pairs, weights="linear")["kappa"]
    quad = ck.analyze(pairs, weights="quadratic")["kappa"]
    unweighted = ck.analyze(pairs)["kappa"]
    assert quad > lin > unweighted


def test_single_label_edge_pe_one():
    # single-label edge: pe == 1 -> kappa 1.0, no division by zero
    assert ck.analyze([("x", "x"), ("x", "x")])["kappa"] == pytest.approx(1.0)


def test_cli_min_kappa_exit_codes_and_aliases(tmp_path):
    ok = run_cli(tmp_path, [{"gold": "yes", "pred": "yes"}, {"gold": "no", "pred": "no"}], "--min-kappa", "0.5")
    assert ok.returncode == 0, ok.stderr
    assert json.loads(ok.stdout)["schema"] == "continuous/cohen-kappa/v1"
    bad = run_cli(tmp_path, [{"a": "yes", "b": "no"}], "--min-kappa", "0.5")
    assert bad.returncode == 2, bad.stderr


def test_cli_rejects_missing_key_and_empty(tmp_path):
    missing = run_cli(tmp_path, [{"a": "yes"}])
    assert missing.returncode == 1 and "missing" in missing.stderr
    empty = tmp_path / "empty.jsonl"
    empty.write_text("", encoding="utf-8")
    proc = subprocess.run([sys.executable, str(CLI), "--input", str(empty)], capture_output=True, text=True)
    assert proc.returncode == 1
