#!/usr/bin/env python3
"""Targeted pins for ops/qa/check_asset_closure.py (wave 483, w483).

5 pins: golden rc 0 + law->rel rows + schema on the checked-in fixture;
InputLaw rc 2 (missing fixture, ghost tool); DRIFT rc 3 (added orphan);
island-removal reclassification (A2->A1 flips the golden, proves the
canary catches law migration); double-run byte-identical --json.
tmp_path copies only; the checked-in fixture is never mutated.
"""
from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOL = HERE / "check_asset_closure.py"


def run(*args) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(TOOL), *args],
                          capture_output=True, text=True, timeout=120)


def load_tool():
    spec = importlib.util.spec_from_file_location("cac_w483", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_1_golden_census():
    p = run("--json")
    assert p.returncode == 0, p.stderr
    d = json.loads(p.stdout)
    assert d["schema"] == "l3-portfolio/asset-reachability-closure/v1"
    assert d["golden_ok"] is True and d["drift"] == []
    assert d["counts"] == {"A1": 1, "A2": 1, "A3": 1, "C1": 1, "C2": 1}
    assert d["law_rel"] == {
        "A1": ["media/orphan.png"],
        "A2": ["media/island-only.png"],
        "A3": ["media/archive/dep.mp4"],
        "C1": ["site/island.css"],
        "C2": ["site/archive/parked.css"]}
    # detector itself still exits 1 on the fixture (it HAS findings)
    assert d["detector_rc"] == 1
    assert d["summary"]["reached"] == 2 and d["summary"]["assets"] == 5


def test_2_inputlaw_rc2(tmp_path, monkeypatch, capsys):
    mod = load_tool()
    monkeypatch.setattr(mod, "FIXTURE", tmp_path / "ghost")
    assert mod.main(["--json"]) == 2
    out = json.loads(capsys.readouterr().out)
    assert out["golden_ok"] is False
    assert any("fixture missing" in x for x in out["problems"])
    monkeypatch.setattr(mod, "FIXTURE", HERE / "closure_fixture")
    monkeypatch.setattr(mod, "TOOL", tmp_path / "gone.py")
    assert mod.main([]) == 2          # text mode: tool missing -> rc 2


def test_3_drift_added_orphan_rc3(tmp_path, monkeypatch, capsys):
    fx = tmp_path / "fx"
    shutil.copytree(HERE / "closure_fixture", fx)
    (fx / "media" / "extra.png").write_text("NEW-unreferenced\n", encoding="utf-8")
    mod = load_tool()
    monkeypatch.setattr(mod, "FIXTURE", fx)
    assert mod.main(["--json"]) == 3  # A1 1->2 must not pass silently
    out = json.loads(capsys.readouterr().out)
    assert out["golden_ok"] is False and out["rc"] == 3
    assert out["counts"]["A1"] == 2
    assert out["law_rel"]["A1"] == ["media/extra.png", "media/orphan.png"]
    assert any("counts" in d for d in out["drift"])


def test_4_island_removal_reclassifies(tmp_path, monkeypatch, capsys):
    """Deleting the island turns A2/C1 rows into pure A1 — golden must drift.

    This is the separation proof: island-only.png was A2 while island.css
    existed (reachable but doomed); once the island goes the asset is a
    true unreached orphan, and a detector that conflated A1/A2 would keep
    the golden row count and PASS, hiding the semantic move.
    """
    fx = tmp_path / "fx"
    shutil.copytree(HERE / "closure_fixture", fx)
    (fx / "site" / "island.css").unlink()
    mod = load_tool()
    monkeypatch.setattr(mod, "FIXTURE", fx)
    assert mod.main(["--json"]) == 3
    out = json.loads(capsys.readouterr().out)
    assert out["law_rel"]["A1"] == ["media/island-only.png", "media/orphan.png"]
    assert out["counts"] == {"A1": 2, "A2": 0, "A3": 1, "C1": 0, "C2": 1}
    assert "A2" not in out["law_rel"] and "C1" not in out["law_rel"]

def test_5_determinism():
    a, b = run("--json"), run("--json")
    assert a.stdout == b.stdout and a.returncode == b.returncode == 0
    q, r = run(), run()
    assert q.stdout == r.stdout and q.returncode == r.returncode == 0
    assert "golden census OK" in q.stdout
