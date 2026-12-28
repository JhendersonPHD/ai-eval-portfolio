#!/usr/bin/env python3
"""Offline tests for port_intro_chapter_timeline_cli.py (W458)."""
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

CLI = Path(__file__).with_name("port_intro_chapter_timeline_cli.py")
spec = importlib.util.spec_from_file_location("port_intro_timeline", CLI)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

CLEAN = {
    "intro_s": 6.5,
    "duration_s": 20.0,
    "chapters": [
        {"id": "intro", "start_s": 0.0, "end_s": 6.5, "duration_s": 6.5},
        {"id": "ch1", "start_s": 6.5, "end_s": 13.0, "duration_s": 6.5},
        {"id": "ch2", "start_s": 13.0, "end_s": 20.0, "duration_s": 7.0},
    ],
}


def laws(findings):
    return sorted(f["law"] for f in findings)


def write(tmp_path, doc, name="showcase-timeline.json"):
    path = tmp_path / name
    path.write_text(json.dumps(doc), encoding="utf-8")
    return path


def test_clean_timeline_has_no_findings_and_cli_exits_zero(tmp_path):
    findings, stats = mod.validate_timeline(CLEAN)
    assert findings == []
    assert stats == {"chapters": 3, "duration_s": 20.0, "measured_sum_s": 20.0}
    clean = write(tmp_path, CLEAN)
    proc = subprocess.run([sys.executable, str(CLI), "--timeline", str(clean), "--md"],
                          capture_output=True, text=True)
    assert proc.returncode == 0
    assert "errors=0" in proc.stdout


def test_duplicate_and_reversed_starts_fail_monotonicity():
    doc = json.loads(json.dumps(CLEAN))
    doc["chapters"][1]["start_s"] = 0.0
    doc["chapters"][1]["end_s"] = 6.5
    doc["chapters"][1]["duration_s"] = 6.5
    doc["chapters"][2]["start_s"] = 0.0
    doc["chapters"][2]["end_s"] = 7.0  # keeps the measured sum at 20.0
    doc["chapters"][2]["duration_s"] = 7.0
    findings, _ = mod.validate_timeline(doc)
    assert laws(findings) == ["M1", "M1"]
    assert all(f["drift_s"] == 0.0 for f in findings)


def test_intro_boundary_outside_tolerance_fails():
    doc = json.loads(json.dumps(CLEAN))
    doc["chapters"][0]["end_s"] = 9.0
    doc["chapters"][0]["duration_s"] = 9.0
    doc["chapters"][1]["start_s"] = 9.0
    doc["chapters"][1]["end_s"] = 13.0
    doc["chapters"][1]["duration_s"] = 4.0
    findings, _ = mod.validate_timeline(doc)
    assert "I1" in laws(findings)
    assert "S2" not in laws(findings)  # sum still reconciles to 20.0


def test_declared_duration_and_sum_are_both_judged():
    doc = json.loads(json.dumps(CLEAN))
    doc["chapters"][2]["duration_s"] = 5.0  # lies about a 7.0s beat
    doc["duration_s"] = 21.0               # and the timeline no longer sums
    findings, stats = mod.validate_timeline(doc)
    assert laws(findings) == ["S1", "S2"]
    assert stats["measured_sum_s"] == 20.0
    assert findings[1]["delta_s"] == -1.0


def test_unreadable_timelines_fail_closed_and_input_law_is_rc2(tmp_path):
    malformed = [
        "{not json",
        json.dumps({"duration_s": 20.0}),
        json.dumps({"chapters": []}),
        json.dumps({"duration_s": 0, "chapters": CLEAN["chapters"]}),
        json.dumps({"duration_s": 20.0,
                    "chapters": [{"id": "intro", "start_s": "0"}]}),
    ]
    for bad in malformed:
        assert laws(mod.validate_text(bad)[0]) == ["X1"]
    path = tmp_path / "bad-timeline.json"
    path.write_text(malformed[0], encoding="utf-8")
    proc = subprocess.run([sys.executable, str(CLI), "--timeline", str(path)],
                          capture_output=True, text=True)
    assert proc.returncode == 1
    assert "X1" in proc.stdout
    assert subprocess.run([sys.executable, str(CLI)],
                          capture_output=True, text=True).returncode == 2
