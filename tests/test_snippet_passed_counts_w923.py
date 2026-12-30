"""W923: site `# N passed` snippet comments match live collect counts."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import check_snippet_passed_counts as m  # noqa: E402


def test_site_snippets_aligned():
    assert m.check(ROOT) == []


def test_cli_rc_zero():
    r = subprocess.run([sys.executable, "scripts/check_snippet_passed_counts.py"],
                       cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout
    assert "SNIPPET_COUNTS_OK" in r.stdout


def test_golden_set_snippet_has_cd(tmp_path):
    page = (ROOT / "site/golden-set-construction.html").read_text(encoding="utf-8")
    block = page.split("<pre><code>cd runs/eval-pipeline-production", 1)[1]
    assert "python3 -m pytest test_gate_golden_set.py -v" in block
    assert "python3 -m pytest test_golden_set.py -v" in block


def test_cd_tracking_and_count(tmp_path):
    (tmp_path / "site").mkdir()
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "test_x.py").write_text(
        "def test_a(): pass\ndef test_b(): pass\n")
    (tmp_path / "site" / "p.html").write_text(
        "<pre><code>cd sub\n"
        "python3 -m pytest test_x.py -q  # 2 passed\n"
        "python3 -m pytest test_x.py -q  # 9 passed\n</code></pre>")
    found = list(m.find_snippets(tmp_path))
    assert len(found) == 2
    assert found[0][3] == (tmp_path / "sub").resolve()
    assert m.collect_count(tmp_path / "sub", "test_x.py") == 2
    issues = m.check(tmp_path)
    assert len(issues) == 1 and "claims 9 passed, collects 2" in issues[0]


def test_missing_cd_flagged(tmp_path):
    (tmp_path / "site").mkdir()
    (tmp_path / "site" / "p.html").write_text(
        "<pre><code>python3 -m pytest test_x.py -q  # 1 passed</code></pre>")
    assert "not under" in m.check(tmp_path)[0]
