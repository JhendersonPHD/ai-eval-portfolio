"""W951: case-study exec paragraph budget (<=30 words each, <=120 total, Next links)."""
import subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from check_case_study_exec_paragraph_budget import check_page  # noqa: E402

GOOD = """<section class="exec-summary"><h2 id="exec">In 15 seconds</h2>
<p><strong>Bottom line:</strong> Short claim.</p>
<p><strong>What:</strong> Short description.</p>
<p><strong>Evidence:</strong> 42 measured.</p>
<p><strong>Boundary:</strong> Lab only.</p>
<p><strong>So what:</strong> It matters.</p>
<p><strong>Next:</strong> <a href="x.html">Reproduce it</a>.</p></section>"""


def test_real_case_studies_clean():
    for p in sorted((ROOT / "site" / "case-studies").glob("*.html")):
        assert check_page(p.read_text()) == [], p.name


def test_good_fixture_clean():
    assert check_page(GOOD) == []


def test_overlong_paragraph_flagged():
    bad = GOOD.replace("Short claim.", " ".join(["word"] * 30))
    assert any("words > 30" in i for i in check_page(bad))
def test_next_without_link_flagged():
    bad = GOOD.replace('<a href="x.html">Reproduce it</a>', "Reproduce it")
    assert any("Next paragraph has no link" in i for i in check_page(bad))


def test_total_over_120_flagged():
    # 6 paragraphs x 25 words = 150 > 120, each under the 30 cap.
    paras = "".join(
        f'<p><strong>{label}:</strong> ' + " ".join(["w"] * 24) + "</p>"
        for label in ["Bottom line", "What", "Evidence", "Boundary", "So what", "Next"]
    )
    page = f'<section class="exec-summary">{paras}</section>'
    assert any("exec total" in i and "> 120" in i for i in check_page(page))


def test_cli_rc_zero():
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "check_case_study_exec_paragraph_budget.py")],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    assert r.stdout.count("OK  ") == 6
