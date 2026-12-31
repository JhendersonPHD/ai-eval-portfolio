"""Wave 309: walkthrough exec summaries (BLUF + mobile table scroll).

Every *-walkthrough.html opens with exactly one exec-summary after the
<h1> and before the first <h2>, citing a number, with <=35-word
sentences and no bare tables. audit.html's 41-word exec sentence was
split; all other numbers and claims unchanged.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from check_walkthrough_exec import check_text  # noqa: E402
from check_exec_summary_sentences import long_sentences  # noqa: E402

GOOD = """<html><body><header><h1>Demo walkthrough</h1></header>
<section class="exec-summary" aria-labelledby="exec" id="exec-summary">
<h2 id="exec">Executive Summary</h2>
<p><strong>Bottom line:</strong> the fixture passes 8/8 checks.</p>
</section>
<section><h2>Step 1</h2><div class="tw"><table><tr><td>x</td></tr></table></div></section>
</body></html>"""


def test_good_walkthrough_passes():
    assert check_text(GOOD) == []


def test_missing_and_misplaced_exec_summary_flagged():
    assert any("exactly one" in i for i in check_text(GOOD.replace('class="exec-summary"', 'class="other"')))
    before_h1 = ('<html><body><section class="exec-summary"><h2 id="exec">Executive Summary</h2>'
                 "<p>8/8 checks pass.</p></section><header><h1>Demo walkthrough</h1></header>"
                 "<section><h2>Step 1</h2></section></body></html>")
    assert any("after the <h1>" in i for i in check_text(before_h1))

def test_no_number_long_sentence_and_bare_table_flagged():
    no_num = GOOD.replace("the fixture passes 8/8 checks.", "the fixture passes every check.")
    assert any("no number" in i for i in check_text(no_num))
    long_s = GOOD.replace("the fixture passes 8/8 checks.",
                          "the fixture passes 8/8 checks and also documents every single "
                          "edge case in exhaustive detail for every reader on every device "
                          "and every screen size and every browser version ever shipped, "
                          "plus every assistive technology configuration and print layout.")
    assert any("over 35" in i for i in check_text(long_s))
    bare = GOOD.replace('<div class="tw"><table>', "<table>")
    assert any("bare <table>" in i for i in check_text(bare))


def test_live_walkthrough_census_and_audit_split():
    pages = sorted((ROOT / "site").glob("*-walkthrough.html"))
    assert len(pages) == 7
    for page in pages:
        assert check_text(page.read_text(encoding="utf-8"), page.name) == [], page.name
    audit = (ROOT / "site" / "audit.html").read_text(encoding="utf-8")
    assert long_sentences(audit) == []
    assert "$4,500" in audit and "26 documented studies" in audit
