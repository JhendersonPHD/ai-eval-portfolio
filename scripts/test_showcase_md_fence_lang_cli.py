import json, subprocess, sys
from pathlib import Path

CLI = Path(__file__).with_name("showcase_md_fence_lang_cli.py")


def run(tmp_path, text, *extra):
    p = tmp_path / "doc.md"
    p.write_text(text, encoding="utf-8")
    r = subprocess.run([sys.executable, str(CLI), str(p), "--json", *extra],
                       capture_output=True, text=True)
    return r, json.loads(r.stdout)[0] if r.stdout else None


def test_clean_tagged_blocks_pass(tmp_path):
    r, d = run(tmp_path, "# Doc\n\n```python\nprint(1)\n```\n\n~~~bash\nls\n~~~~\n")
    assert r.returncode == 0 and d["errors"] == []


def test_missing_unknown_and_alias(tmp_path):
    r, d = run(tmp_path, "```\nx\n```\n\n```py\nprint(1)\n```\n\n```klingon\nx\n```\n")
    laws = [(e["law"], e["line"]) for e in d["errors"]]
    assert r.returncode == 1
    assert ("F1", 1) in laws and ("F2", 9) in laws
    assert all(e["law"] != "F2" for e in d["errors"] if e["line"] == 5)  # py alias ok


def test_unclosed_and_closer_info(tmp_path):
    r, d = run(tmp_path, "```python title=\"x\"\ncode\n``` python\nmore\n")
    assert r.returncode == 1
    assert any(e["law"] == "F5" and e["line"] == 3 for e in d["errors"])
    assert not any(e["law"] == "F4" for e in d["errors"])  # info-bearing line still closes
    r, d = run(tmp_path, "```ruby\nputs 1\n")
    assert any(e["law"] == "F4" and e["line"] == 1 for e in d["errors"])


def test_empty_block_and_backtick_in_info(tmp_path):
    r, d = run(tmp_path, "```python\n\n```\n\n```py`thon\nx\n```\n")
    assert any(e["law"] == "F6" and e["line"] == 1 for e in d["errors"])
    assert any(e["law"] == "F3" and e["line"] == 5 for e in d["errors"])


def test_shorter_closer_is_content_and_frontmatter_skipped(tmp_path):
    text = "---\ntitle: x\n---\n\n````python\ncode\n```\nmore\n````\n"
    r, d = run(tmp_path, text)
    assert r.returncode == 0 and d["errors"] == []  # 3-backtick line is content


def test_relax_flags_and_allowed_set(tmp_path):
    r, d = run(tmp_path, "```\nx\n```\n\n```klingon\ny\n```\n", "--allow-untagged", "--allow-unknown")
    assert r.returncode == 0 and d["errors"] == []
    r, d = run(tmp_path, "```klingon\ny\n```\n", "--allowed", "klingon")
    assert r.returncode == 0 and d["errors"] == []
    r, d = run(tmp_path, "```python\nx\n```\n", "--allowed", "klingon")
    assert any(e["law"] == "F2" for e in d["errors"])


def test_missing_file_rc2(tmp_path):
    r = subprocess.run([sys.executable, str(CLI), str(tmp_path / "nope.md")],
                       capture_output=True, text=True)
    assert r.returncode == 2 and "error:" in r.stderr
