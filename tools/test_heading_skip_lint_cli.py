import json
import subprocess
import sys
from pathlib import Path

from tools.heading_skip_lint_cli import lint_text

CLI = Path(__file__).with_name("heading_skip_lint_cli.py")


def _kinds(text, source="case.md"):
    findings, _ = lint_text(text, source=source)
    return [f["kind"] for f in findings]


def test_markdown_clean_and_skip():
    assert _kinds("# Case Study\n## Methods\n### Details\n## Results\n") == []
    assert _kinds("# Case Study\n### Details\n") == ["level-skip"]


def test_markdown_h1_laws():
    assert _kinds("## Subsection first\n") == ["h1-count", "first-not-h1"]
    assert _kinds("# One\n# Two\n") == ["h1-count"]
    assert _kinds("# Untitled\n## Sub\n") == ["generic-h1"]
    assert _kinds("# \n") == ["empty-heading", "generic-h1"]
    assert _kinds("No headings here.\n") == ["no-headings", "h1-count"]


def test_markdown_fenced_code_ignored():
    assert _kinds("# Real Title\n```\n# fake\n### fake skip\n```\n## Real Sub\n") == []


def test_html_headings_and_aria_label():
    html = "<h1>Case Study</h1><h2>Methods</h2><h3 aria-label='Details'></h3>"
    assert _kinds(html, source="case.html") == []
    assert _kinds("<h1>Case Study</h1><h3>Skip</h3>", source="case.html") == ["level-skip"]
    assert _kinds("<h2>First</h2>", source="case.html") == ["h1-count", "first-not-h1"]


def test_cli_exit_codes_and_json(tmp_path):
    page = tmp_path / "case.md"
    page.write_text("# Case Study\n## Methods\n")
    r = subprocess.run([sys.executable, str(CLI), str(page)], capture_output=True, text=True)
    assert r.returncode == 0 and "0 findings" in r.stdout
    r = subprocess.run([sys.executable, str(CLI), str(page), "--json"], capture_output=True, text=True)
    assert json.loads(r.stdout)["clean"] is True
    r = subprocess.run([sys.executable, str(CLI), "-"], input="# Untitled\n", capture_output=True, text=True)
    assert r.returncode == 1
    r = subprocess.run([sys.executable, str(CLI), str(tmp_path / "missing.md")], capture_output=True, text=True)
    assert r.returncode == 2
