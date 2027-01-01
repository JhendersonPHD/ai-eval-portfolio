import json
import subprocess
import sys
from pathlib import Path

from tools.readme_toc_sync_cli import (
    audit_paths, audit_text, extract_headings, fix_text, github_slug, main,
)

CLI = Path(__file__).with_name("readme_toc_sync_cli.py")
CLEAN = """# Case Study

- [Results](#results)
- [Method](#method)

## Results

Body.

## Method

Body.
"""
DRIFT = """# Case Study

- [Results](#result)
- [Method](#method)

## Results

Body.

## Method

Body.

## Missing Section

Body.
"""


def test_clean_and_drift():
    issues, headings, links = audit_text(CLEAN)
    assert issues == [] and len(headings) == 2 and len(links) == 2
    issues, _, _ = audit_text(DRIFT)
    kinds = {i["kind"] for i in issues}
    assert {"unresolved_anchor", "missing_heading"} <= kinds
    assert any(i["anchor"] == "missing-section" for i in issues)


def test_slug_duplicates_and_code_fence():
    seen = {}
    assert github_slug("Hello, World!", seen) == "hello-world"
    assert github_slug("Hello World", seen) == "hello-world-1"
    text = "# T\n\n```\n## Fake Heading\n```\n\n## Real Heading\n"
    headings = extract_headings(text)
    assert [h["text"] for h in headings] == ["Real Heading"]


def test_order_text_and_custom_id():
    text = ("- [Method](#method)\n- [Results](#results)\n\n"
            "## Results\n\n## Method {#custom-method}\n")
    issues, _, _ = audit_text(text)
    kinds = {i["kind"] for i in issues}
    assert "unresolved_anchor" in kinds  # #method is now {#custom-method}
    text2 = ("- [Wrong Text](#results)\n- [Method](#method)\n\n"
             "## Results\n\n## Method\n")
    issues, _, _ = audit_text(text2)
    assert {i["kind"] for i in issues} == {"text_mismatch"}
    text3 = ("- [Method](#method)\n- [Results](#results)\n\n"
             "## Results\n\n## Method\n")
    assert {i["kind"] for i in audit_text(text3)[0]} == {"out_of_order"}


def test_fix_regenerates_toc_block():
    text = ("# T\n\n<!-- TOC -->\n- [Stale](#stale)\n<!-- /TOC -->\n\n"
            "## Results\n\n## Method\n")
    fixed, changed = fix_text(text)
    assert changed and "[Results](#results)" in fixed and "[Stale](#stale)" not in fixed
    assert audit_text(fixed)[0] == []
    assert fix_text("## Results\n")[1] is False


def test_air_gap_and_require_toc():
    issues, _, _ = audit_text("## GlassThorn Results\n")
    assert any(i["kind"] == "air_gap" for i in issues)
    assert audit_text("## Results\n", require_toc=True)[0][0]["kind"] == "no_toc"
    assert audit_text("## Results\n")[0] == []  # no TOC -> nothing to sync


def test_directory_audit_and_cli(tmp_path):
    (tmp_path / "clean.md").write_text(CLEAN)
    (tmp_path / "drift.md").write_text(DRIFT)
    (tmp_path / "skip.txt").write_text("## Ignored\n")
    rows, summary = audit_paths(tmp_path)
    assert summary["files"] == 2 and summary["pass"] == 1 and summary["fail"] == 1
    r = subprocess.run([sys.executable, str(CLI), str(tmp_path / "clean.md"), "--json"],
                       capture_output=True, text=True)
    assert r.returncode == 0 and json.loads(r.stdout)["pass"] == 1
    r = subprocess.run([sys.executable, str(CLI), str(tmp_path / "drift.md")],
                       capture_output=True, text=True)
    assert r.returncode == 1
    assert main([str(tmp_path / "missing")]) == 2
    assert main([str(tmp_path / "clean.md"), "--fix"]) == 0
