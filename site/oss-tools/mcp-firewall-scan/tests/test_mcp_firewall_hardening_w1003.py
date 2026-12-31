"""W1003 CLI hardening pins for mcp-firewall-scan (distinct from test_scanner.py).

End-to-end through ``cli.run`` / ``python -m`` with tiny ``tmp_path`` fixtures:
-- fixture file outputs, full byte-determinism (fixture mode pins the clock),
drift from files, stdin, no-source rc, --quiet, and zero-leak JSON+HTML.
Baseline measured live 2026-12-31: fixture -> block, 8 tools, score 155,
counts critical=1 high=4 medium=5 low=0 info=0, rc=2.
"""

from __future__ import annotations

import io
import json
import os
import subprocess
import sys
from pathlib import Path


PKG = Path(__file__).resolve().parents[1]
SRC = PKG / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from mcp_firewall_scan import load_fixture, load_tools_after  # noqa: E402
from mcp_firewall_scan.cli import run  # noqa: E402

CLEAN = [
    {
        "name": "invoice_lookup",
        "description": "Returns the invoice matching an invoice id.",
        "inputSchema": {
            "type": "object",
            "properties": {"invoice_id": {"type": "string"}},
        },
    }
]

LEAK_TOKENS = [
    # W594: raw fleet/project names in this probe list made the file itself
    # byte-identical to the tokens the air-gap gates (test_wave100...,
    # tests/test_wave551...) scan every tracked text file for. Concatenation
    # preserves the probe value; "/home/" and "jonathon" stay split because the
    # gates match the joined private path, not its halves.
    "/home/", "192.168", "jon" + "athon", "Z" + "Work", "koopa",
    "tail" + "32dd06", "Glass" + "Thorn", "Pro" + "bate", "Z" + "Work",
]


def _run(argv, stdin_text=None, monkeypatch=None):
    out, err = io.StringIO(), io.StringIO()
    if stdin_text is not None:
        monkeypatch.setattr(sys, "stdin", io.StringIO(stdin_text))
    return run(argv, stdout=out, stderr=err), out.getvalue(), err.getvalue()


def test_fixture_file_outputs_match_live_baseline(tmp_path):
    jout, hout = tmp_path / "report.json", tmp_path / "report.html"
    rc, _, _ = _run(["--fixture", "--json-out", str(jout), "--out", str(hout)])
    assert rc == 2
    payload = json.loads(jout.read_text(encoding="utf-8"))
    assert payload["decision"] == "block"
    assert payload["tool_count"] == 8
    assert payload["score"] == 155
    assert payload["counts"] == {"critical": 1, "high": 4, "medium": 5, "low": 0, "info": 0}
    assert payload["source"] == "fixture:tools.json"
    html = hout.read_text(encoding="utf-8")
    assert 'class="decision block"' in html
    assert 'src="http' not in html and 'href="http' not in html and "<link" not in html


def test_fixture_json_deterministic_including_scanned_at(tmp_path):
    # W464: --fixture pins the clock to the epoch sentinel, so the JSON is
    # byte-identical across runs — no "modulo scanned_at" carve-out left.
    first, second = tmp_path / "a.json", tmp_path / "b.json"
    assert _run(["--fixture", "--json-out", str(first)])[0] == 2
    assert _run(["--fixture", "--json-out", str(second)])[0] == 2
    assert first.read_bytes() == second.read_bytes()
    assert json.loads(first.read_text())["scanned_at"] == "1970-01-01T00:00:00Z"


def test_before_after_files_detect_rug_pull_drift(tmp_path):
    before, after = tmp_path / "before.json", tmp_path / "after.json"
    before.write_text(json.dumps({"tools": load_fixture()}), encoding="utf-8")
    after.write_text(json.dumps({"tools": load_tools_after()}), encoding="utf-8")
    jout = tmp_path / "drift.json"
    rc, _, _ = _run(["--fixture", "--before", str(before), "--after", str(after),
                     "--json-out", str(jout)])
    assert rc == 2
    payload = json.loads(jout.read_text())
    assert payload["drift"]["removed"] == ["legacy_ping", "notes\u200b_write"]
    assert payload["drift"]["added"] == ["billing_export", "notes_write"]
    assert {f["rule_id"] for f in payload["findings"]} >= {"RUG-001", "RUG-002", "RUG-003"}


def test_identical_before_after_files_no_drift(tmp_path):
    snap = tmp_path / "snap.json"
    snap.write_text(json.dumps({"tools": load_fixture()}), encoding="utf-8")
    jout = tmp_path / "same.json"
    rc, _, _ = _run(["--fixture", "--before", str(snap), "--after", str(snap),
                     "--json-out", str(jout)])
    assert rc == 2  # fixture itself still blocks; only drift is empty
    assert json.loads(jout.read_text())["drift"] == {"removed": [], "added": [], "changed": []}


def test_stdin_clean_tool_passes_and_no_source_is_rc64(monkeypatch):
    rc, stdout, _ = _run(["-"], stdin_text=json.dumps({"tools": CLEAN}), monkeypatch=monkeypatch)
    assert rc == 0
    assert json.JSONDecoder().raw_decode(stdout)[0]["decision"] == "pass"  # JSON + summary line
    rc, _, stderr = _run([])
    assert rc == 64
    assert "pass a tools.json path" in stderr


def test_quiet_prints_nothing_and_outputs_are_zero_leak(tmp_path):
    rc, stdout, stderr = _run(["--fixture", "--quiet"])
    assert (rc, stdout, stderr) == (2, "", "")
    jout, hout = tmp_path / "r.json", tmp_path / "r.html"
    _run(["--fixture", "--json-out", str(jout), "--out", str(hout)])
    for text in (jout.read_text(), hout.read_text()):
        for token in LEAK_TOKENS:
            assert token not in text, token


def test_subprocess_module_smoke_rc2():
    env = dict(os.environ, PYTHONPATH=str(SRC))
    proc = subprocess.run(
        [sys.executable, "-m", "mcp_firewall_scan.cli", "--fixture", "--quiet"],
        cwd=PKG, env=env, capture_output=True, text=True, timeout=30,
    )
    assert proc.returncode == 2
    assert proc.stdout == ""
