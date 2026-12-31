import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import kappa_w as kw  # noqa: E402

CLI = Path(__file__).parent / "kappa_w.py"


def run_cli(tmp_path, records, *extra, stdin=False):
    if stdin:
        data = "".join(json.dumps(r) + "\n" for r in records)
        return subprocess.run([sys.executable, str(CLI), "--input", "-", "--json", *extra],
                              input=data, capture_output=True, text=True)
    path = tmp_path / "ratings.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
    return subprocess.run([sys.executable, str(CLI), "--input", str(path), "--json", *extra],
                          capture_output=True, text=True)


def test_cohen_perfect_and_chance():
    assert kw.analyze([("1", ["A", "A"]), ("2", ["B", "B"])])["kappa"] == pytest.approx(1.0)
    r = kw.analyze([("1", ["A", "A"]), ("2", ["A", "B"]), ("3", ["B", "B"]), ("4", ["B", "A"])])
    assert r["mode"] == "cohen" and r["po"] == pytest.approx(0.5) and r["kappa"] == pytest.approx(0.0)


def test_cohen_unweighted_known():
    recs = [("1", [1, 1]), ("2", [2, 2]), ("3", [3, 3]), ("4", [1, 3])]
    r = kw.analyze(recs)
    assert r["kappa"] == pytest.approx(7 / 11)  # po .75, pe 5/16 (b marginal 1,1,2)


def test_cohen_quadratic_known():
    recs = [("1", [1, 1]), ("2", [2, 2]), ("3", [3, 3]), ("4", [1, 3])]
    r = kw.analyze(recs, weights="quadratic")
    assert r["kappa"] == pytest.approx(5 / 13)  # po .75, pe .59375
    assert kw.analyze(recs, weights="linear")["kappa"] > r["kappa"]


def test_fleiss_known():
    recs = [("1", ["A", "A", "A"]), ("2", ["B", "B", "B"]), ("3", ["A", "B", "B"])]
    r = kw.analyze(recs)
    assert r["mode"] == "fleiss" and r["kappa"] == pytest.approx(0.55)  # Pbar 7/9, Pe 41/81


def test_fleiss_perfect_and_single_label():
    assert kw.analyze([("1", ["A", "A", "A"]), ("2", ["B", "B", "B"])])["kappa"] == pytest.approx(1.0)
    assert kw.analyze([("1", ["A", "A", "A"])])["kappa"] == pytest.approx(1.0)  # pe == 1


def test_cli_dict_ratings_and_min_kappa(tmp_path):
    rec = [{"id": "1", "ratings": {"r2": "A", "r1": "A"}}, {"id": "2", "ratings": {"r1": "B", "r2": "B"}}]
    proc = run_cli(tmp_path, rec, "--min-kappa", "0.9", stdin=True)
    assert proc.returncode == 0 and json.loads(proc.stdout)["kappa"] == pytest.approx(1.0)
    assert run_cli(tmp_path, [{"ratings": ["A", "B"]}], "--min-kappa", "0.5").returncode == 2


def test_validation_errors(tmp_path):
    assert run_cli(tmp_path, [{"ratings": ["A"]}]).returncode == 1
    assert run_cli(tmp_path, [{"ratings": ["A", "A"]}, {"ratings": ["A", "A", "A"]}]).returncode == 1
    assert run_cli(tmp_path, []).returncode == 1
    assert run_cli(tmp_path, [{"ratings": ["A", ""]}]).returncode == 1


def test_text_smoke_and_label_order(tmp_path):
    path = tmp_path / "r.jsonl"
    path.write_text(json.dumps({"ratings": ["A", "A"]}) + "\n", encoding="utf-8")
    proc = subprocess.run([sys.executable, str(CLI), "--input", str(path)], capture_output=True, text=True)
    assert proc.returncode == 0 and "mode=cohen" in proc.stdout and "kappa=1.0000" in proc.stdout
    with pytest.raises(ValueError, match="label-order"):
        kw.analyze([("1", [1, 2])], weights="quadratic", label_order=[1, 2, 3])
