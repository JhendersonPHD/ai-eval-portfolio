"""Pins for tools/prompt_complexity_buckets.py — wave 196 (prompt-complexity
bucket scorer CLI, JSON->MD). Schema l3-portfolio/prompt-complexity-buckets/v1.

Discipline: importlib.util.spec_from_file_location (no sys.path), tmp_path
fixtures only, subprocess for CLI rc pins. Every law in the tool docstring
has at least one pin here.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TOOL = ROOT / "tools" / "prompt_complexity_buckets.py"
PY = sys.executable

_spec = importlib.util.spec_from_file_location("prompt_complexity_buckets", TOOL)
pcb = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pcb)


def _write(tmp_path, payload, name="in.json"):
    p = tmp_path / name
    p.write_text(json.dumps(payload), encoding="utf-8")
    return p


def _run(path, *args):
    r = subprocess.run([PY, str(TOOL), str(path), *args],
                       capture_output=True, text=True)
    return r.returncode, r.stdout, r.stderr


T3 = {"title": "T", "tasks": [
    {"name": "a", "steps": 1, "constraints": 0},
    {"name": "b", "steps": 5, "constraints": 3},
    {"name": "c", "steps": 10, "constraints": 6}]}


def test_01_schema_and_constants():
    assert pcb.SCHEMA == "l3-portfolio/prompt-complexity-buckets/v1"
    assert pcb.DEFAULT_TITLE == "Benchmark prompt-complexity coverage"
    assert pcb.STEP_BANDS == ((1, 3, "1-3"), (4, 8, "4-8"), (9, None, "9+"))
    assert pcb.CON_BANDS == ((0, 1, "0-1"), (2, 4, "2-4"), (5, None, "5+"))
    assert pcb.SCORE_WEIGHT == 2 and pcb.TOP_N == 3


def test_02_band_law_boundaries():
    assert pcb.band_of(1, pcb.STEP_BANDS) == "1-3"
    assert pcb.band_of(3, pcb.STEP_BANDS) == "1-3"
    assert pcb.band_of(4, pcb.STEP_BANDS) == "4-8"
    assert pcb.band_of(8, pcb.STEP_BANDS) == "4-8"
    assert pcb.band_of(9, pcb.STEP_BANDS) == "9+"
    assert pcb.band_of(99, pcb.STEP_BANDS) == "9+"
    assert pcb.band_of(0, pcb.CON_BANDS) == "0-1"
    assert pcb.band_of(1, pcb.CON_BANDS) == "0-1"
    assert pcb.band_of(2, pcb.CON_BANDS) == "2-4"
    assert pcb.band_of(4, pcb.CON_BANDS) == "2-4"
    assert pcb.band_of(5, pcb.CON_BANDS) == "5+"
    assert pcb.band_of(99, pcb.CON_BANDS) == "5+"


def test_03_score_law():
    assert pcb.score_of({"steps": 6, "constraints": 2}) == 10  # 6 + 2*2
    assert pcb.score_of({"steps": 0, "constraints": 5}) == 10  # constraints weigh double
    assert pcb.score_of({"steps": 12, "constraints": 0}) == 12


def test_04_matrix_and_totals_laws(tmp_path):
    p = _write(tmp_path, T3)
    rc, out, _ = _run(p, "--json")
    assert rc == 0
    d = json.loads(out)
    assert d["matrix"]["1-3"]["0-1"] == 1 and d["matrix"]["4-8"]["2-4"] == 1
    assert d["matrix"]["9+"] == {"0-1": 0, "2-4": 0, "5+": 1}
    assert d["row_totals"] == {"1-3": 1, "4-8": 1, "9+": 1}
    assert d["col_totals"] == {"0-1": 1, "2-4": 1, "5+": 1}
    assert d["grand_total"] == 3 == d["n"]  # TOTALS LAW


def test_05_coverage_and_uncovered_laws(tmp_path):
    p = _write(tmp_path, T3)
    rc, out, _ = _run(p, "--json")
    d = json.loads(out)
    assert d["total_cells"] == 9 and d["covered_cells"] == 3
    assert d["coverage_pct"] == 33.3
    # uncovered ascending: row-major, all except the three filled cells
    assert ["9+", "0-1"] in d["uncovered"] and ["1-3", "5+"] in d["uncovered"]
    assert d["uncovered"] == sorted(d["uncovered"], key=lambda rc_: (
        [s[2] for s in pcb.STEP_BANDS].index(rc_[0]),
        [c[2] for c in pcb.CON_BANDS].index(rc_[1])))
    full = {"tasks": [{"name": f"t{i}", "steps": s, "constraints": c}
                      for i, (s, c) in enumerate(
                          [(1, 0), (2, 2), (3, 5), (5, 0), (6, 2), (7, 5),
                           (9, 0), (10, 2), (11, 5)])]}
    p2 = _write(tmp_path, full, name="full.json")
    rc2, out2, _ = _run(p2, "--json")
    d2 = json.loads(out2)
    assert d2["coverage_pct"] == 100.0 and d2["uncovered"] == []


def test_06_zero_cell_and_md_laws(tmp_path):
    p = _write(tmp_path, T3)
    rc, md, _ = _run(p)
    assert rc == 0
    assert md.startswith("# T — prompt-complexity coverage\n")
    assert "| steps | 0-1 | 2-4 | 5+ | row total |" in md
    assert "| --- | ---: | ---: | ---: | ---: |" in md
    assert "<" not in md and "http" not in md  # MD LAW: no HTML, no refs
    # ZERO-CELL law: empty cells render the numeral 0
    assert "| 4-8 | 0 | 1 | 0 | 1 |" in md
    assert "| col total | 1 | 1 | 1 | 3 |" in md
    assert "coverage: 3/9 cells (33.3%)" in md
    assert "(9+, 0-1)" in md  # uncovered pairs listed

def test_07_top_law_and_tiebreak(tmp_path):
    tasks = [
        {"name": "zeta", "steps": 4, "constraints": 3},   # score 10
        {"name": "alpha", "steps": 4, "constraints": 3},  # score 10, tie
        {"name": "mid", "steps": 9, "constraints": 1},    # score 11
        {"name": "low", "steps": 1, "constraints": 0},    # score 1
    ]
    p = _write(tmp_path, {"tasks": tasks})
    rc, md, _ = _run(p)
    assert rc == 0
    md_top = md.split("## Top 3 tasks by complexity score")[1]
    assert md_top.index("| mid |") < md_top.index("| alpha |") < md_top.index("| zeta |")
    assert "| low |" not in md_top  # top-3 window excludes the 4th task


def test_08_pipe_escape_law(tmp_path):
    p = _write(tmp_path, {"tasks": [
        {"name": "a|b", "steps": 1, "constraints": 0},
        {"name": "c", "steps": 2, "constraints": 1}]})
    rc, md, _ = _run(p)
    assert rc == 0
    assert "a\\|b" in md and "| a|b |" not in md


def test_09_bad_steps_constraints(tmp_path):
    for bad in (0, 2.5, True, "3", -1):
        p = _write(tmp_path, {"tasks": [
            {"name": "a", "steps": bad, "constraints": 0},
            {"name": "b", "steps": 1, "constraints": 0}]})
        rc, _, err = _run(p)
        assert rc == 2 and "bad_steps" in err, bad
    for bad in (-1, 2.5, float("nan")):
        p2 = _write(tmp_path, {"tasks": [
            {"name": "a", "steps": 1, "constraints": bad},
            {"name": "b", "steps": 1, "constraints": 0}]}, name=f"c{bad}.json")
        rc2, _, err2 = _run(p2)
        assert rc2 == 2 and "bad_constraints" in err2, bad
    # integral floats accepted
    p3 = _write(tmp_path, {"tasks": [
        {"name": "a", "steps": 4.0, "constraints": 1.0},
        {"name": "b", "steps": 2, "constraints": 0}]})
    rc3, _, _ = _run(p3)
    assert rc3 == 0


def test_10_bad_task_shape(tmp_path):
    p = _write(tmp_path, {"tasks": [{"name": "a", "steps": 1}]})
    rc, _, err = _run(p)
    assert rc == 2 and "bad_task" in err
    p2 = _write(tmp_path, {"tasks": [{"name": " ", "steps": 1, "constraints": 0},
                                     {"name": "b", "steps": 1, "constraints": 0}]})
    rc2, _, err2 = _run(p2)
    assert rc2 == 2 and "bad_name" in err2
    p3 = _write(tmp_path, {"tasks": "nope"})
    rc3, _, err3 = _run(p3)
    assert rc3 == 2 and "bad_tasks" in err3
    p4 = _write(tmp_path, {"tasks": []})
    rc4, _, err4 = _run(p4)
    assert rc4 == 2 and "empty_tasks" in err4


def test_11_synthetic_laws(tmp_path):
    p = _write(tmp_path, {"seed": 20261221, "n_tasks": 40})
    rc, out, _ = _run(p, "--json")
    assert rc == 0
    d = json.loads(out)
    assert d["mode"] == "synthetic" and d["n"] == 40 and d["grand_total"] == 40
    tasks = pcb.synth_tasks(20261221, 40)
    assert tasks[0]["name"] == "task_0000" and tasks[39]["name"] == "task_0039"
    assert all(1 <= t["steps"] <= 12 for t in tasks)
    assert all(0 <= t["constraints"] <= 6 for t in tasks)


def test_12_synthetic_determinism():
    assert pcb.synth_tasks(7, 50) == pcb.synth_tasks(7, 50)
    assert pcb.synth_tasks(7, 50) != pcb.synth_tasks(8, 50)


def test_13_synthetic_incomplete_and_bad(tmp_path):
    p = _write(tmp_path, {"seed": 1})
    rc, _, err = _run(p)
    assert rc == 2 and "synthetic_incomplete" in err
    p2 = _write(tmp_path, {"n_tasks": 5})
    rc2, _, err2 = _run(p2)
    assert rc2 == 2 and "synthetic_incomplete" in err2
    p3 = _write(tmp_path, {"seed": -1, "n_tasks": 5})
    rc3, _, err3 = _run(p3)
    assert rc3 == 2 and "bad_seed" in err3
    p4 = _write(tmp_path, {"seed": 1, "n_tasks": 0})
    rc4, _, err4 = _run(p4)
    assert rc4 == 2 and "bad_n_tasks" in err4


def test_14_cli_rc_kinds(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text("{oops", encoding="utf-8")
    rc, _, err = _run(bad)
    assert rc == 2 and "bad_json" in err
    rc2, _, err2 = _run(tmp_path / "missing.json")
    assert rc2 == 2 and "io" in err2
    p3 = _write(tmp_path, [1, 2], name="arr.json")
    rc3, _, err3 = _run(p3)
    assert rc3 == 2 and "not_object" in err3


def test_15_json_payload_law(tmp_path):
    p = _write(tmp_path, T3)
    rc, out, _ = _run(p, "--json")
    d = json.loads(out)
    assert d["schema"] == pcb.SCHEMA and d["mode"] == "explicit"
    assert d["title"] == "T"
    _, md, _ = _run(p)
    assert d["bytes"] == len(md.encode("utf-8"))
    assert d["top"][0]["score"] == max(t["score"] for t in d["top"])


def test_16_out_atomic_and_receipt(tmp_path):
    p = _write(tmp_path, T3)
    _, md, _ = _run(p)
    outp = tmp_path / "cov.md"
    rc, stdout, _ = _run(p, "--out", str(outp))
    assert rc == 0 and stdout.startswith("wrote ")
    assert outp.read_text(encoding="utf-8") == md
    assert not (tmp_path / "cov.md.tmp").exists()


def test_17_title_laws(tmp_path):
    p = _write(tmp_path, {"title": "  ", "seed": 3, "n_tasks": 5})
    rc, _, err = _run(p)
    assert rc == 2 and "bad_title" in err
    p2 = _write(tmp_path, {"seed": 3, "n_tasks": 5})
    rc2, md2, _ = _run(p2, "--title", "Override")
    assert rc2 == 0 and md2.startswith("# Override — prompt-complexity")
    rc3, _, err3 = _run(p2, "--title", " ")
    assert rc3 == 2 and "bad_title" in err3


def test_18_determinism_and_no_leak_literals():
    d = Path(tempfile.mkdtemp(prefix="pcb-det-"))
    p = d / "in.json"
    p.write_text(json.dumps({"seed": 42, "n_tasks": 25}), encoding="utf-8")
    _, a, _ = _run(p)
    _, b, _ = _run(p)
    assert a == b  # byte-deterministic across runs
    src = TOOL.read_text(encoding="utf-8")
    assert "/home/jonathon" not in src  # w100 leak scanner law
