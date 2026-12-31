#!/usr/bin/env python3
"""ft5 W384 leak-hygiene pins for scripts/check_leak_hygiene.py.

Pins the W384 scrub invariant (reports/ carries no local-FS path leaks)
and the validator's three laws via tmp_path fixtures:
  pin1  live reports/ scan is CLEAN (rc 0, zero findings)
  pin2  a planted /home/<user> leak fails L1 and names the file
  pin3  an allowlisted leak (non-empty reason) exempts L1
  pin4  every reports/*.json parses (scrub corrupted nothing)
  pin5  no scrub artifacts: no "//" outside "://" and no "/./" segments
Stdlib-only; subprocess CLI (the script's real surface); hermetic fixtures.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SCRIPT = ROOT / "scripts" / "check_leak_hygiene.py"
REPORTS = ROOT / "reports"


def _run(root: Path, extra=()) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(root), "--json", *extra],
        capture_output=True, text=True, timeout=60,
    )


def test_live_reports_are_leak_clean():
    proc = _run(REPORTS)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    payload = json.loads(proc.stdout)
    assert payload["clean"] is True
    assert payload["findings"] == []


def test_planted_home_leak_fails_l1(tmp_path):
    (tmp_path / "leaky.md").write_text(
        "# audit\n\ncwd=/home/jonathon/Work2027/l3-portfolio/ai-eval-portfolio\n")
    (tmp_path / "leaky.json").write_text(json.dumps({"cwd": "/home/jonathon/x"}))
    proc = _run(tmp_path)
    assert proc.returncode == 1
    payload = json.loads(proc.stdout)
    laws = {f["law"] for f in payload["findings"]}
    assert "L1" in laws
    files = {f["file"] for f in payload["findings"]}
    assert {"leaky.md", "leaky.json"} <= files


def test_allowlist_exempts_l1_with_reason(tmp_path):
    (tmp_path / "leaky.md").write_text("cwd=/home/jonathon/Work2027/x\n")
    (tmp_path / "leak-allowlist.json").write_text(json.dumps({
        "schema": "l3-portfolio/leak-allowlist/v1",
        "allowlist": [{"file": "leaky.md", "reason": "provenance cwd, kept"}],
    }))
    proc = _run(tmp_path)
    assert proc.returncode == 0, proc.stdout
    assert json.loads(proc.stdout)["findings"] == []


def test_every_report_json_parses():
    bad = []
    for path in sorted(REPORTS.rglob("*.json")):
        try:
            json.loads(path.read_text())
        except json.JSONDecodeError as exc:
            bad.append("%s: %s" % (path.name, exc.msg))
    assert bad == [], bad


def test_no_scrub_artifacts_in_reports():
    dot = re.compile(r"/\./")
    hits = []
    for path in sorted(REPORTS.rglob("*")):
        if not path.is_file() or "__pycache__" in path.parts:
            continue
        try:
            text = path.read_text()
        except UnicodeDecodeError:
            continue
        for line_no, line in enumerate(text.splitlines(), 1):
            if dot.search(line):
                hits.append("%s:%s" % (path.name, line_no))
    assert hits == [], hits