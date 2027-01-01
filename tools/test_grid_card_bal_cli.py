import json
import subprocess
import sys
from pathlib import Path

from tools.grid_card_bal_cli import InputError, audit_grids, main

CLI = Path(__file__).with_name("grid_card_bal_cli.py")


def _cards(n, **extra):
    return [{"id": f"card-{i}", "title": f"Project {i}", **extra} for i in range(n)]


def test_clean_parity_2_and_3_columns():
    rows, summary = audit_grids({"grids": [
        {"id": "three", "columns": 3, "cards": _cards(6)},
        {"id": "two", "columns": 2, "cards": _cards(4)}]})
    assert summary["pass"] == 2 and all(r["ok"] for r in rows)
    assert rows[0]["rows"] == [["card-0", "card-1", "card-2"], ["card-3", "card-4", "card-5"]]


def test_orphan_last_row():
    rows, _ = audit_grids({"columns": 3, "cards": _cards(5)})
    assert any(i["kind"] == "orphan" for i in rows[0]["issues"])
    rows, _ = audit_grids({"columns": 3, "cards": _cards(5)}, allow_orphan=True)
    assert rows[0]["ok"]
    rows, _ = audit_grids({"columns": 2, "cards": _cards(3)})
    assert any(i["kind"] == "orphan" for i in rows[0]["issues"])


def test_span_packing():
    cards = [{"id": "wide", "title": "Wide", "span": 2},
             {"id": "a", "title": "A"}, {"id": "b", "title": "B"},
             {"id": "c", "title": "C"}, {"id": "d", "title": "D"}]
    rows, _ = audit_grids({"columns": 3, "cards": cards})
    assert rows[0]["ok"] and rows[0]["rows"] == [["wide", "a"], ["b", "c", "d"]]
    rows, _ = audit_grids({"columns": 2, "cards": [
        {"id": "w1", "title": "W1", "span": 2}, {"id": "w2", "title": "W2", "span": 2}]})
    assert rows[0]["ok"] and rows[0]["rows"] == [["w1"], ["w2"]]
    rows, _ = audit_grids({"columns": 2, "cards": [{"id": "x", "title": "X", "span": 3}]})
    assert any(i["kind"] in ("bad_span", "span_too_wide") for i in rows[0]["issues"])


def test_card_and_grid_validation():
    rows, _ = audit_grids({"columns": 3, "cards": [
        {"id": "dup", "title": "One"}, {"id": "dup", "title": "Two"},
        {"title": "No id"}, {"id": "notitle"}, {"id": "l2", "title": "L2 GlassThorn"}]})
    kinds = {i["kind"] for i in rows[0]["issues"]}
    assert {"duplicate_id", "missing_id", "missing_title", "air_gap"} <= kinds
    for bad in ([], {"grids": []}, {"columns": 4, "cards": _cards(1)},
                {"columns": 3, "cards": []}):
        try:
            audit_grids(bad)
            raise AssertionError(f"expected InputError for {bad!r}")
        except InputError:
            pass
    try:
        audit_grids(_cards(2))
        raise AssertionError("expected InputError for bare list without --columns")
    except InputError:
        pass


def test_cli_json_out_and_stdin(tmp_path):
    src = tmp_path / "grid.json"
    src.write_text(json.dumps({"columns": 3, "cards": _cards(6)}))
    r = subprocess.run([sys.executable, str(CLI), str(src), "--json"],
                       capture_output=True, text=True)
    assert r.returncode == 0 and json.loads(r.stdout)["pass"] == 1
    out = tmp_path / "report.json"
    assert main([str(src), "--json", "--out", str(out)]) == 0
    assert json.loads(out.read_text())["schema"] == "l3-portfolio/grid-card-bal/v1"
    r = subprocess.run([sys.executable, str(CLI), "-", "--columns", "2"],
                       input=json.dumps(_cards(3)), capture_output=True, text=True)
    assert r.returncode == 1  # orphan in 2-col
    r = subprocess.run([sys.executable, str(CLI), str(src)], capture_output=True, text=True)
    assert r.returncode == 0 and "grid: PASS" in r.stdout
