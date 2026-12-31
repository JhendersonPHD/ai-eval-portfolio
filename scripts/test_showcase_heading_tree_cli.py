import json, subprocess, sys
from pathlib import Path

CLI = Path(__file__).with_name("showcase_heading_tree_cli.py")


def run(tmp_path, name, text, *extra):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    r = subprocess.run([sys.executable, str(CLI), str(p), "--json", *extra],
                       capture_output=True, text=True)
    return r, json.loads(r.stdout)[0] if r.stdout else None


def test_clean_md_outline_passes(tmp_path):
    r, d = run(tmp_path, "doc.md", "# Title\n\n## Section\n\n### Detail\n\n## Other\n")
    assert r.returncode == 0 and d["errors"] == []
    assert d["outline"][0]["children"][0]["text"] == "Section"


def test_md_skip_first_not_h1_and_dup(tmp_path):
    r, d = run(tmp_path, "doc.md", "## Start\n\n#### Deep\n\n## Start\n")
    laws = {e["law"] for e in d["errors"]}
    assert r.returncode == 1
    assert {"H1", "H2", "H5", "H8"} <= laws


def test_md_fence_and_frontmatter_ignored(tmp_path):
    text = "---\ntitle: x\n---\n\n# Real\n\n```md\n# Fake\n## Also fake\n```\n\n## Real section\n"
    r, d = run(tmp_path, "doc.md", text)
    assert r.returncode == 0 and d["headings"] == 2 and d["errors"] == []


def test_md_setext_headings(tmp_path):
    r, d = run(tmp_path, "doc.md", "Title\n=====\n\nSection\n-------\n")
    assert r.returncode == 0 and d["headings"] == 2
    assert d["outline"][0]["children"][0]["text"] == "Section"


def test_html_headings_script_ignored(tmp_path):
    html = ('<h1>Site</h1><script>var s = "<h2>fake</h2>";</script>'
            '<h2>Section</h2><h1>Second</h1><h3></h3>')
    r, d = run(tmp_path, "page.html", html)
    laws = {e["law"] for e in d["errors"]}
    assert r.returncode == 1 and d["headings"] == 4
    assert {"H3", "H4"} <= laws


def test_no_headings_and_short_text(tmp_path):
    r, d = run(tmp_path, "doc.md", "Just prose, no headings.\n")
    assert any(e["law"] == "H6" for e in d["errors"])
    r, d = run(tmp_path, "doc.md", "# ?\n")
    assert any(e["law"] == "H7" for e in d["errors"])


def test_format_override_and_rc2(tmp_path):
    r, d = run(tmp_path, "page.txt", "# Title\n\n## Section\n", "--format", "md")
    assert r.returncode == 0 and d["format"] == "md"
    r = subprocess.run([sys.executable, str(CLI), str(tmp_path / "nope.md")],
                       capture_output=True, text=True)
    assert r.returncode == 2 and "error:" in r.stderr
