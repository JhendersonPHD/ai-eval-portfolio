import json
import subprocess
import sys
from decimal import Decimal
from pathlib import Path

from tools.metric_round_cli import InputError, _precision, audit_tables, main

CLI = Path(__file__).with_name("metric_round_cli.py")
GOOD = {"tables": [{"id": "leaderboard", "rows": [
    {"id": "model-a", "accuracy": Decimal("0.90"), "latency_ms": 42},
    {"id": "model-b", "accuracy": Decimal("0.85"), "latency_ms": 55},
]}]}


def test_precision_extraction():
    assert _precision(Decimal("0.90")) == 2 and _precision(Decimal("0.9")) == 1
    assert _precision(42) == 0 and _precision("94.0%") == 1
    assert _precision("42 ms") == 0 and _precision("n/a") is None
    assert _precision(True) is None and _precision(0.9) == 1


def test_parity_pass_and_mismatch():
    rows, summary = audit_tables(GOOD)
    assert summary["pass"] == 1 and rows[0]["columns"]["accuracy"]["expected_decimals"] == 2
    bad = {"tables": [{"id": "lb", "rows": [
        {"id": "a", "accuracy": Decimal("0.90")},
        {"id": "b", "accuracy": Decimal("0.85")},
        {"id": "c", "accuracy": Decimal("0.8")}]}]}
    rows, _ = audit_tables(bad)
    assert rows[0]["issues"] == [{"kind": "precision_mismatch", "row": "c",
                                  "column": "accuracy",
                                  "detail": "accuracy has 1 decimal(s), expected 2"}]
    # Bare row list is treated as one table; string metrics keep text precision.
    rows, _ = audit_tables([{"id": "a", "score": "94.0%"},
                            {"id": "b", "score": "91%"}])
    assert any(i["kind"] == "precision_mismatch" and i["row"] == "b"
               for i in rows[0]["issues"])


def test_expected_decimals_and_missing_cells():
    rows, _ = audit_tables(GOOD, expected_decimals=3)
    assert {i["kind"] for i in rows[0]["issues"]} == {"precision_mismatch"}
    rows, _ = audit_tables([{"id": "a", "accuracy": Decimal("0.90")},
                            {"id": "b"}])
    assert {i["kind"] for i in rows[0]["issues"]} == {"missing_metric"}
    rows, _ = audit_tables([{"id": "a", "accuracy": "high"},
                            {"id": "b", "accuracy": Decimal("0.90")}])
    assert any(i["kind"] == "non_numeric" and i["row"] == "a" for i in rows[0]["issues"])
    # Purely textual columns are not metrics and do not affect parity.
    rows, _ = audit_tables([{"id": "a", "notes": "fast", "accuracy": Decimal("0.90")},
                            {"id": "b", "notes": "slow", "accuracy": Decimal("0.85")}])
    assert rows[0]["ok"] and "notes" not in rows[0]["columns"]


def test_ids_air_gap_and_validation():
    rows, _ = audit_tables([{"id": "a", "accuracy": Decimal("0.90")},
                            {"id": "a", "accuracy": Decimal("0.85")},
                            {"accuracy": Decimal("0.80")}])
    assert {i["kind"] for i in rows[0]["issues"]} == {"duplicate_id", "missing_id"}
    rows, _ = audit_tables([{"id": "L2 model", "accuracy": Decimal("0.90")}])
    assert any(i["kind"] == "air_gap" for i in rows[0]["issues"])
    for bad in ([], {"tables": []}, {"tables": [{"id": "x", "rows": []}]}, 42):
        try:
            audit_tables(bad)
            raise AssertionError(f"expected InputError for {bad!r}")
        except InputError:
            pass
    try:
        audit_tables(GOOD, expected_decimals=7)
        raise AssertionError("expected InputError")
    except InputError:
        pass


def test_cli_preserves_trailing_zeros(tmp_path):
    src = tmp_path / "leaderboard.json"
    src.write_text('{"tables": [{"id": "lb", "rows": ['
                   '{"id": "a", "accuracy": 0.90}, {"id": "b", "accuracy": 0.8}]}]}')
    r = subprocess.run([sys.executable, str(CLI), str(src), "--json"],
                       capture_output=True, text=True)
    assert r.returncode == 1 and json.loads(r.stdout)["findings"] == 1
    out = tmp_path / "report.json"
    assert main([str(src), "--json", "--out", str(out)]) == 1
    assert json.loads(out.read_text())["results"][0]["issues"][0]["row"] == "b"
    assert main([str(src), "--expected-decimals", "2"]) == 1
    r = subprocess.run([sys.executable, str(CLI), "-"], input="[]",
                       capture_output=True, text=True)
    assert r.returncode == 2
    r = subprocess.run([sys.executable, str(CLI), str(src)], capture_output=True, text=True)
    assert r.returncode == 1 and "lb: FAIL" in r.stdout
