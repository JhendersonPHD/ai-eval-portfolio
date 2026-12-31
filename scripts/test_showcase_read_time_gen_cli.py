import json, subprocess, sys
from pathlib import Path

CLI = Path(__file__).with_name("showcase_read_time_gen_cli.py")
BODY = " ".join(["word"] * 450)  # 450 words -> 3 min @ 200 wpm


def run(tmp_path, text, *extra, name="case.md"):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    r = subprocess.run([sys.executable, str(CLI), str(p), "--json", *extra],
                       capture_output=True, text=True)
    return r, (json.loads(r.stdout)[0] if r.stdout else None), p


def test_dry_run_counts_and_badge(tmp_path):
    r, d, _ = run(tmp_path, f"# Case\n\n{BODY}\n")
    assert r.returncode == 0 and d["words"] == 451 and d["reading_time_minutes"] == 3
    assert d["badge"] == "<!-- reading-time: 3 min | words: 451 -->"
    assert d["written"] is False


def test_excludes_fences_comments_frontmatter(tmp_path):
    text = ("---\ntitle: x\nword_count: 999\n---\n\n# Case\n\n"
            f"{BODY}\n\n```python\n{'code ' * 100}\n```\n\n<!-- hidden words here -->\n")
    r, d, _ = run(tmp_path, text)
    assert d["words"] == 451  # fence + comment + frontmatter excluded
    assert d["declared"] == {"word_count": 999}
    assert d["drift"] == ["word_count=999 != computed 451"]
    r, d, _ = run(tmp_path, text, "--include-code")
    assert d["words"] == 551  # 100 code tokens now counted


def test_write_inserts_badge_and_syncs_frontmatter(tmp_path):
    text = "---\ntitle: Case Study\n---\n\n# Case\n\n" + BODY + "\n"
    r, d, p = run(tmp_path, text, "--write")
    assert r.returncode == 0 and d["written"] is True
    out = p.read_text()
    assert "word_count: 451" in out and "reading_time_minutes: 3" in out
    assert out.index("<!-- reading-time: 3 min | words: 451 -->") > out.index("---\ntitle")
    # second --write replaces, does not duplicate
    r, d, _ = run(tmp_path, p.read_text(), "--write")
    assert p.read_text().count("reading-time:") == 1


def test_write_without_frontmatter_prepends_badge(tmp_path):
    r, d, p = run(tmp_path, f"# Case\n\n{BODY}\n", "--write")
    assert p.read_text().startswith("<!-- reading-time: 3 min | words: 451 -->")


def test_check_drift_rc(tmp_path):
    ok = "---\nword_count: 451\nreading_time_minutes: 3\n---\n\n# Case\n\n" + BODY + "\n"
    r, d, _ = run(tmp_path, ok, "--check")
    assert r.returncode == 0 and d["drift"] == []
    bad = ok.replace("word_count: 451", "word_count: 452")
    r, d, _ = run(tmp_path, bad, "--check")
    assert r.returncode == 1 and d["drift"]


def test_wpm_override_and_empty(tmp_path):
    r, d, _ = run(tmp_path, f"# Case\n\n{BODY}\n", "--wpm", "451")
    assert d["reading_time_minutes"] == 1
    r, d, _ = run(tmp_path, "")
    assert d["words"] == 0 and d["reading_time_minutes"] == 0


def test_missing_file_rc2(tmp_path):
    r = subprocess.run([sys.executable, str(CLI), str(tmp_path / "nope.md")],
                       capture_output=True, text=True)
    assert r.returncode == 2 and "error:" in r.stderr
