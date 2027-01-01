import json, subprocess, sys
from pathlib import Path
from tools.jsonl_drift_chk import compare, load_jsonl

CLI = Path(__file__).with_name("jsonl_drift_chk.py")

BASE = [{"id": 1, "score": 0.9, "label": "ok", "note": None},
        {"id": 2, "score": 0.1, "label": "bad", "note": "x"}]

def run(tmp_path, base, cand, *extra):
    b, c = tmp_path / "base.jsonl", tmp_path / "cand.jsonl"
    b.write_text("\n".join(json.dumps(r) for r in base))
    c.write_text("\n".join(json.dumps(r) for r in cand))
    return subprocess.run([sys.executable, str(CLI), str(b), str(c), *extra],
                          capture_output=True, text=True)

def test_identical_no_drift():
    assert compare(load_jsonl(json.dumps(BASE[0]) + "\n" + json.dumps(BASE[1]), "b"),
                   load_jsonl(json.dumps(BASE[0]) + "\n" + json.dumps(BASE[1]), "c"))["ok"]

def test_type_change_and_null_rate_drift():
    cand = [{"id": "1", "score": 0.9, "label": "ok", "note": None},
            {"id": "2", "score": 0.1, "label": "bad", "note": None}]
    r = compare(BASE, cand)
    by = {f["field"]: f for f in r["fields"]}
    assert by["id"]["drift"] and by["id"]["baseline_types"] == ["number"]
    assert by["note"]["drift"] and by["note"]["null_rate_delta"] == 0.5
    assert by["score"]["status"] == "ok"

def test_added_removed_and_allow_flags():
    cand = [{"id": 1, "score": 0.9, "label": "ok", "extra": True}]
    r = compare(BASE, cand)
    assert {f["field"] for f in r["drifted"]} == {"note", "extra"}
    assert compare(BASE, cand, allow_added=True, allow_removed=True)["ok"]

def test_cli_exit_codes(tmp_path):
    assert run(tmp_path, BASE, BASE).returncode == 0
    assert run(tmp_path, BASE, [{"id": 1, "score": "high", "label": "ok", "note": None}]).returncode == 1
    assert run(tmp_path, BASE, [{"id": 1, "score": "high", "label": "ok", "note": None}],
               "--json").returncode == 1
    bad = tmp_path / "bad.jsonl"; bad.write_text("not json\n")
    r = subprocess.run([sys.executable, str(CLI), str(bad), str(bad)], capture_output=True, text=True)
    assert r.returncode == 2
