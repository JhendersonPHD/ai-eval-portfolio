"""Wave 437 — the static-pin currency sweep's own contract.

Tiny tmp_path trees, injected run(): no real collect. Cases mirror the two
failure modes learned this wave: (a) an absolute literal asserted against a
MODULE-level variable sourced from site/ is a live pin and must be flagged;
(b) the same literal inside function-local fixtures, canned dicts, or
comments is synthetic and must NOT be flagged. Case of the variable name is
irrelevant — only the provenance of its module-level binding counts.
"""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import scripts.check_static_pin_currency_w437 as gate  # noqa: E402


class R:
    def __init__(self, stdout, returncode=0):
        self.stdout, self.returncode = stdout, returncode


LIVE = {"tests/": 6255, "matcher-bench/tests": 5}


def run(cmd, cwd):
    if "--summary" in cmd:
        return R("SUMMARY: 5 not-reproducible · 14 reproduced\n")
    return R(f"{LIVE[cmd[-1]]} tests collected in 4.00s\n")


CURRENT = '''
import json
from pathlib import Path
ROOT = Path(".")
html = (ROOT / "site/x.html").read_text(encoding="utf-8")
DATA = json.loads((ROOT / "site/x.json").read_text(encoding="utf-8"))
def test_ok():
    assert f'{DATA["footnote"]["tests_collected"]:,} in tests/ + 5 in ' \\
        'matcher-bench/tests" in html
    assert "SUMMARY: 5 not-reproducible" in out.stdout
'''
STALE = '''
import json
from pathlib import Path
ROOT = Path(".")
HTML = (ROOT / "site/x.html").read_text(encoding="utf-8")
DATA = json.loads((ROOT / "site/x.json").read_text(encoding="utf-8"))
def test_rotted():
    assert DATA["footnote"]["tests_collected"] == 6107
    assert "6,107 in tests/ + 5 in matcher-bench/tests, measured 2026-12-31" in HTML
'''
STALE_STREAM = '''
import subprocess
r = subprocess.run(["x"], capture_output=True)
def test_stdout_pin():
    assert "SUMMARY: 9 not-reproducible" in r.stdout
'''
FIXTURE = '''
def test_sync():
    text = updater.sync_page("collects (5,999 in tests/ + 5 in matcher-bench/tests)")
    assert "5,999 in tests/ + 5 in matcher-bench/tests" in text
    canned["run_all_benchmarks"] = ("SUMMARY: 9 not-reproducible\\n", 0)
    assert "SUMMARY: 9 not-reproducible" in canned["run_all_benchmarks"][0]
    # Footnote: (5,599 in tests/ + 5 in matcher-bench/tests, measured 2026-12-30)
'''
LOWER_STALE = STALE.replace("HTML", "html").replace("DATA", "data")
GRACE_PIN = '''
ROOT = Path(".")
HTML = (ROOT / "site/x.html").read_text()
def test_t():
    assert "6,160 in tests/ + 5 in matcher-bench/tests" in HTML
'''


@pytest.fixture
def tree(tmp_path):
    (tmp_path / "tests").mkdir()
    (tmp_path / "scripts").mkdir()
    (tmp_path / "tests/test_good.py").write_text(CURRENT, encoding="utf-8")
    (tmp_path / "tests/test_fixture.py").write_text(FIXTURE, encoding="utf-8")
    return tmp_path


def test_clean_tree_passes(tree):
    assert gate.check(tree, run=run) == []


def test_absolute_live_pins_flagged(tree):
    (tree / "tests/test_stale.py").write_text(STALE, encoding="utf-8")
    issues = gate.check(tree, run=run)
    assert len(issues) == 2, issues
    assert all("6107" in i for i in issues)


def test_lowercase_source_var_also_flagged(tree):
    (tree / "tests/test_lower.py").write_text(LOWER_STALE, encoding="utf-8")
    assert len(gate.check(tree, run=run)) == 2


def test_stream_stdout_pin_flagged(tree):
    (tree / "tests/test_stream.py").write_text(STALE_STREAM, encoding="utf-8")
    issues = gate.check(tree, run=run)
    assert any("SUMMARY" in i and "9" in i for i in issues)


def test_fixture_strings_never_flagged(tree):
    assert gate.check(tree, run=run) == []


def test_grace_window_tolerates_recent_growth(tree):
    (tree / "tests/test_grace.py").write_text(GRACE_PIN, encoding="utf-8")
    assert gate.check(tree, run=run) == []  # 6160 vs 6255: within GRACE 120


def test_beyond_grace_flagged(tree):
    (tree / "tests/test_grace.py").write_text(GRACE_PIN, encoding="utf-8")

    def big_run(cmd, cwd):
        if "--summary" in cmd:
            return R("SUMMARY: 5 not-reproducible\n")
        return R("6300 tests collected in 4.00s\n")
    assert len(gate.check(tree, run=big_run)) == 1  # 6300-6160=140 > GRACE 120


def test_real_repo_current():
    assert gate.check(ROOT) == []
