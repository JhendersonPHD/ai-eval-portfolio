"""Wave 377 — non-exec Bottom-line clarity: lede, <=120 words, grounded, .tw tables."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_non_exec_bottom_line_w377 import check_text  # noqa: E402

CLEAN = """<html><body><p class="kicker">Lab</p>
<p class="lede"><strong>Bottom line:</strong> this lab audits 36 case studies
and 231 JSON files.</p>
<div class="tw" tabindex="0" role="region" aria-label="t"><table><tr><td>x</td></tr></table></div>
</body></html>"""


def test_real_site_passes():
    from check_non_exec_bottom_line_w377 import check_dir
    root = Path(__file__).resolve().parents[1] / "site"
    assert check_dir(root) == []


def test_clean_fixture_passes():
    assert check_text("x.html", CLEAN) == []


def test_bottom_line_not_lede_flagged():
    bad = CLEAN.replace('<p class="lede">', '<p> filler one </p><p> filler two </p><p class="lede">')
    assert any("BOTTOM_LINE_NOT_LEDE" in f for f in check_text("x.html", bad))


def test_too_long_and_no_number_flagged():
    long_body = "Bottom line: " + "word " * 121 + "no digits here"
    bad = f"<html><body><p>{long_body}</p></body></html>"
    assert any("BOTTOM_LINE_TOO_LONG:126" in f for f in check_text("x.html", f"<p>{long_body}</p>"))
    assert any("BOTTOM_LINE_NO_NUMBER" in f for f in check_text("x.html", bad))


def test_bare_table_flagged():
    bad = CLEAN.replace('<div class="tw" tabindex="0" role="region" aria-label="t">', "").replace("</table></div>", "</table>")
    assert any("TABLE_NOT_WRAPPED" in f for f in check_text("x.html", bad))


def test_exec_summary_and_no_bottom_line_skipped():
    assert check_text("x.html", '<section class="exec-summary"><p>Bottom line: 1</p></section>') == []
    assert check_text("x.html", "<html><body><p>hello 2</p></body></html>") == []
