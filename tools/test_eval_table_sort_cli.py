import json
import math
import subprocess
import sys
from pathlib import Path

from tools.eval_table_sort_cli import InputError, audit_rows

CLI = Path(__file__).with_name("eval_table_sort_cli.py")


def _kinds(rows, **kw):
    findings, _ = audit_rows(rows, **kw)
    return [f["kind"] for f in findings]


def test_clean_descending_and_asc():
    rows = [{"model": "a", "score": 0.9}, {"model": "b", "score": 0.8}]
    assert _kinds(rows) == []
    assert _kinds(list(reversed(rows)), direction="asc") == []


def test_order_nan_tie_duplicate():
    rows = [
        {"model": "a", "score": 0.8},
        {"model": "b", "score": 0.9},
        {"model": "c", "score": math.nan},
        {"model": "c", "score": 0.7},
    ]
    assert _kinds(rows) == ["nan-score", "duplicate", "out-of-order"]
    assert _kinds([{"model": "a", "score": 0.8}, {"model": "b", "score": 0.8}]) == ["tied-rank"]
    assert _kinds([{"model": "a", "score": 0.8}, {"model": "b", "score": 0.8}],
                  allow_ties=True) == []


def test_unit_and_scale_mismatch():
    rows = [{"model": "a", "score": 0.9, "unit": "fraction"},
            {"model": "b", "score": 0.8, "unit": "percent"}]
    assert _kinds(rows) == ["unit-mismatch"]
    assert _kinds([{"model": "a", "score": 0.87}, {"model": "b", "score": 87.0}]) == ["out-of-order", "scale-mix"]

def test_validation():
    for bad in ([], [{"score": 1.0}], [{"model": "a"}], ["not-a-dict"]):
        try:
            audit_rows(bad)
            assert False, bad
        except InputError:
            pass


def test_cli_csv_and_json(tmp_path):
    csv_file = tmp_path / "board.csv"
    csv_file.write_text("model,score\nbad,0.8\ngood,0.9\n")
    r = subprocess.run([sys.executable, str(CLI), str(csv_file)], capture_output=True, text=True)
    assert r.returncode == 1 and "out-of-order" in r.stdout
    json_file = tmp_path / "board.json"
    json_file.write_text(json.dumps({"leaderboard": [{"model": "a", "score": 0.9}]}))
    r = subprocess.run([sys.executable, str(CLI), str(json_file), "--json"], capture_output=True, text=True)
    assert json.loads(r.stdout)["clean"] is True
    r = subprocess.run([sys.executable, str(CLI), "-"], input="[]", capture_output=True, text=True)
    assert r.returncode == 2
