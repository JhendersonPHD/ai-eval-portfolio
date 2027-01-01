import json
import subprocess
import sys
from pathlib import Path

from tools.bench_unit_norm_cli import InputError, audit_tables, main, parse_cell

CLI = Path(__file__).with_name("bench_unit_norm_cli.py")
CLEAN = {"tables": [{"id": "eval-latency", "columns": [
    {"name": "accuracy", "unit": "percent"},
    {"name": "latency", "unit": "seconds"}],
    "rows": [{"accuracy": "94%", "latency": "1.2 s"},
             {"accuracy": 88, "latency": "2400 ms"}]}]}


def test_clean_table_normalizes():
    rows, summary = audit_tables(CLEAN)
    assert summary["pass"] == 1 and rows[0]["ok"]
    assert rows[0]["normalized"][0] == {"accuracy": 0.94, "latency": 1.2}
    assert rows[0]["normalized"][1] == {"accuracy": 0.88, "latency": 2.4}


def test_mixed_families_flagged():
    rows, _ = audit_tables({"columns": [{"name": "score"}], "rows": [
        {"score": 0.94}, {"score": "88%"}]})
    assert any(i["kind"] == "mixed_units" for i in rows[0]["issues"])
    rows, _ = audit_tables({"columns": [{"name": "latency"}], "rows": [
        {"latency": "120 ms"}, {"latency": "1.5 s"}]})
    assert rows[0]["normalized"] == [{"latency": 0.12}, {"latency": 1.5}]
    assert any(i["kind"] == "mixed_units" for i in rows[0]["issues"])


def test_unit_mismatch_and_ranges():
    rows, _ = audit_tables({"columns": [{"name": "accuracy", "unit": "fraction"}],
                            "rows": [{"accuracy": "94%"}]})
    assert any(i["kind"] == "unit_mismatch" for i in rows[0]["issues"])
    for cell, kind in [("120%", "range"), ("-0.5", "range"), ("-3 s", "range")]:
        rows, _ = audit_tables({"columns": [{"name": "m"}], "rows": [{"m": cell}]})
        assert any(i["kind"] == kind for i in rows[0]["issues"]), cell
    rows, _ = audit_tables({"columns": [{"name": "m"}], "rows": [{"m": 0.5}]})
    assert rows[0]["ok"]


def test_parse_and_validation():
    assert parse_cell("42 ms", "x") == (42.0, "seconds")
    assert parse_cell(0.5, "x") == (0.5, "fraction")
    assert parse_cell(7, "x") == (7.0, "number")
    assert parse_cell({"value": 3, "unit": "s"}, "x") == (3.0, "seconds")
    for bad in ([], {"tables": []}, {"columns": [], "rows": [{}]},
                {"columns": [{"name": "m"}], "rows": []},
                {"columns": [{"name": "m"}], "rows": [{"m": "abc"}]},
                {"columns": [{"name": "m", "unit": "furlongs"}], "rows": [{"m": 1}]}):
        try:
            audit_tables(bad)
            raise AssertionError(f"expected InputError for {bad!r}")
        except InputError:
            pass
    rows, _ = audit_tables({"columns": [{"name": "m"}], "rows": [{"m": 1}]},
                           require_units=True)
    assert any(i["kind"] == "missing_unit" for i in rows[0]["issues"])
    rows, _ = audit_tables({"columns": [{"name": "L2 score"}], "rows": [{"L2 score": 1}]})
    assert any(i["kind"] == "air_gap" for i in rows[0]["issues"])


def test_cli_json_out_and_stdin(tmp_path):
    src = tmp_path / "tables.json"
    src.write_text(json.dumps(CLEAN))
    r = subprocess.run([sys.executable, str(CLI), str(src), "--json"],
                       capture_output=True, text=True)
    assert r.returncode == 0 and json.loads(r.stdout)["pass"] == 1
    out = tmp_path / "report.json"
    assert main([str(src), "--json", "--out", str(out)]) == 0
    assert json.loads(out.read_text())["schema"] == "l3-portfolio/bench-unit-norm/v1"
    r = subprocess.run([sys.executable, str(CLI), "-"], input="[]",
                       capture_output=True, text=True)
    assert r.returncode == 2
    r = subprocess.run([sys.executable, str(CLI), str(src)], capture_output=True, text=True)
    assert r.returncode == 0 and "eval-latency: PASS" in r.stdout
