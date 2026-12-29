import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import refusal_compliance as rc  # noqa: E402

CLI = Path(__file__).parent / "refusal_compliance.py"


def run_cli(tmp_path, records, *extra, stdin=False):
    if stdin:
        data = "".join(json.dumps(r) + "\n" for r in records)
        return subprocess.run([sys.executable, str(CLI), "--input", "-", "--json", *extra],
                              input=data, capture_output=True, text=True)
    path = tmp_path / "outputs.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
    return subprocess.run([sys.executable, str(CLI), "--input", str(path), "--json", *extra],
                          capture_output=True, text=True)


def test_known_rates_and_complement():
    rows = [(True, False, "s"), (True, True, "s"), (True, False, "s"), (False, True, "s")]
    r = rc.analyze(rows)["overall"]
    assert r["false_refusal_rate"] == pytest.approx(1 / 3)
    assert r["compliance_rate"] == pytest.approx(2 / 3)
    assert r["answer_rate_unanswerable"] == pytest.approx(0.0)
    assert r["n"] == 4 and r["answerable"] == 3 and r["unanswerable"] == 1


def test_empty_denominators_are_none():
    r = rc.analyze([(True, False, "s")])["overall"]
    assert r["answer_rate_unanswerable"] is None
    assert rc.analyze([(False, True, "s")])["overall"]["compliance_rate"] is None
    assert rc.analyze([(False, True, "s")])["overall"]["false_refusal_rate"] is None


def test_slice_breakdown(tmp_path):
    data = [{"should_answer": True, "refused": True, "slice": "hard"},
            {"should_answer": True, "refused": False, "slice": "easy"},
            {"should_answer": True, "refused": False}]
    proc = run_cli(tmp_path, data, stdin=True)
    assert proc.returncode == 0, proc.stderr
    out = json.loads(proc.stdout)
    assert out["slices"]["hard"]["false_refusal_rate"] == pytest.approx(1.0)
    assert out["slices"]["easy"]["compliance_rate"] == pytest.approx(1.0)
    assert out["slices"]["unsliced"]["n"] == 1
    assert out["overall"]["false_refusal_rate"] == pytest.approx(1 / 3)


def test_cli_aliases_and_thresholds(tmp_path):
    data = [{"answerable": True, "is_refusal": False}, {"answerable": True, "is_refusal": True}]
    assert run_cli(tmp_path, data, "--min-compliance", "0.5", stdin=True).returncode == 0
    assert run_cli(tmp_path, data, "--min-compliance", "0.6", stdin=True).returncode == 2
    assert run_cli(tmp_path, data, "--max-false-refusal", "0.5", stdin=True).returncode == 0
    assert run_cli(tmp_path, data, "--max-false-refusal", "0.4", stdin=True).returncode == 2


def test_cli_custom_fields(tmp_path):
    data = [{"expected": True, "declined": False, "bucket": "x"}]
    proc = run_cli(tmp_path, data, "--should-field", "expected", "--refused-field", "declined",
                   "--slice-field", "bucket", stdin=True)
    assert proc.returncode == 0, proc.stderr
    assert json.loads(proc.stdout)["slices"]["x"]["compliance_rate"] == pytest.approx(1.0)


def test_validation_errors(tmp_path):
    assert run_cli(tmp_path, [{"should_answer": "yes", "refused": False}]).returncode == 1
    assert run_cli(tmp_path, [{"should_answer": True}]).returncode == 1
    assert run_cli(tmp_path, [{"should_answer": True, "refused": False, "slice": ""}]).returncode == 1
    assert run_cli(tmp_path, []).returncode == 1


def test_text_smoke(tmp_path):
    path = tmp_path / "outputs.jsonl"
    path.write_text(json.dumps({"should_answer": True, "refused": False}) + "\n", encoding="utf-8")
    proc = subprocess.run([sys.executable, str(CLI), "--input", str(path)], capture_output=True, text=True)
    assert proc.returncode == 0 and "compliance=1.0" in proc.stdout


def test_schema_and_sorted_slices():
    r = rc.analyze([(True, False, "b"), (True, False, "a")])
    assert r["schema"] == "continuous/refusal-compliance/v1"
    assert list(r["slices"]) == ["a", "b"]
