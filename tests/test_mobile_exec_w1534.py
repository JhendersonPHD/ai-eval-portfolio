"""Wave 1534: exec-summary div blocks + order-insensitive scroll regions."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from check_exec_summary_sentences import long_sentences, exec_summary_issues  # noqa: E402
from check_mobile_tables import issues_for  # noqa: E402

LONG = " ".join(["word"] * 40) + "."


def test_div_exec_summary_is_checked():
    text = f'<div class="exec-summary"><p>{LONG}</p></div>'
    assert long_sentences(text)[0]["words"] == 40
    assert len(exec_summary_issues(text)) == 1  # LONG has no digit
    text2 = '<div class="exec-summary"><p>All good, 8 of 8 passed.</p></div>'
    assert exec_summary_issues(text2) == []

def test_div_exec_summary_without_number_flagged():
    text = '<div class="exec-summary"><p>All packages are launch-ready.</p></div>'
    assert len(exec_summary_issues(text)) == 1


def test_section_exec_summary_still_checked():
    text = f'<section class="exec-summary"><p>{LONG}</p></section>'
    assert long_sentences(text)[0]["words"] == 40


def test_scroll_region_any_attribute_order():
    text = ('<div aria-label="Results table" role="region" tabindex="0" '
            'class="tw"><table><tr><td>x</td></tr></table></div>')
    assert not [i for i in issues_for(text, "site/index.html") if "bare <table>" in i]


def test_scroll_region_missing_aria_label_flagged():
    text = '<div class="tw" tabindex="0" role="region"><table></table></div>'
    assert any("bare <table>" in i for i in issues_for(text, "site/index.html"))


def test_real_pages_still_pass():
    for page in ["site/index.html", "site/proof-matrix.html",
                 "site/recruiter-pack.html", "site/eval-reproduction-guide.html",
                 "site/recruiter-benchmark-card.html"]:
        assert issues_for((ROOT / page).read_text(), page) == [], page
    status = (ROOT / "site/oss-tools/status.html").read_text()
    assert long_sentences(status) == [] and exec_summary_issues(status) == []
