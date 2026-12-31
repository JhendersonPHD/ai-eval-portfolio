"""W1011: every exec summary carries a Next link to an existing target."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import check_exec_link_w1011 as w1011  # noqa: E402


def test_missing_link_flagged(tmp_path):
    page = tmp_path / "p.html"
    issues = w1011.exec_link_issues(
        '<section class="exec-summary"><p>Bottom line: 42 things.</p></section>',
        page, tmp_path)
    assert issues == [f"{page}: exec summary has no link"]


def test_missing_target_flagged(tmp_path):
    page = tmp_path / "p.html"
    issues = w1011.exec_link_issues(
        '<section class="exec-summary"><p><a href="nope.html">x</a></p></section>',
        page, tmp_path)
    assert issues == [f"{page}: exec link target missing: nope.html"]


def test_live_site_clean():
    rc = subprocess.run([sys.executable, "scripts/check_exec_link_w1011.py"],
                        cwd=ROOT, capture_output=True, text=True)
    assert rc.returncode == 0, rc.stdout
    assert "0 issue(s)" in rc.stdout
