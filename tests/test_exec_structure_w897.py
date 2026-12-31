"""W897: every exec section is structured (What + Evidence + So what/Bottom
line) and scannable (<= 320 words); site-wide checker passes."""
import subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from check_all_tables_scroll import issues_for  # noqa: E402


def test_checker_passes_site_wide():
    r = subprocess.run([sys.executable, "scripts/check_all_tables_scroll.py"],
                       cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout
    assert "exec sections checked" in r.stdout


def test_missing_evidence_flagged():
    html = '<section id="exec"><p><strong>What:</strong> x</p>' \
           '<p><strong>So what:</strong> y</p></section>'
    assert any("Evidence:" in i for i in issues_for(html, "t.html"))


def test_missing_so_what_and_bottom_line_flagged():
    html = '<section id="exec"><p><strong>What:</strong> x</p>' \
           '<p><strong>Evidence:</strong> y</p></section>'
    assert any("So what:" in i for i in issues_for(html, "t.html"))


def test_bottom_line_satisfies_so_what():
    html = '<section id="exec"><p><strong>Bottom line:</strong> x</p>' \
           '<p><strong>What:</strong> x</p><p><strong>Evidence:</strong> y</p></section>'
    assert issues_for(html, "t.html") == []


def test_wall_of_text_flagged():
    html = '<section id="exec"><p><strong>What:</strong> ' + ("word " * 330) + \
           '</p><p><strong>Evidence:</strong> y</p><p><strong>So what:</strong> z</p></section>'
    assert any("320 words" in i for i in issues_for(html, "t.html"))
