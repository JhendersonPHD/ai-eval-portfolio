import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_exec_evidence_link_w396 import check_page, main  # noqa: E402

GOOD = ('<section class="exec-summary"><p><strong>Bottom line:</strong> 5 pillars, '
        'proven — see <a href="proof-matrix.html">proof</a>.</p></section>'
        '<div class="tw" tabindex="0" role="region" aria-label="t"><table><tr><td>x</td></tr></table></div>')


def test_good_page_passes():
    assert check_page(GOOD) == []


def test_exec_without_link_drifts():
    bad = GOOD.replace('<a href="proof-matrix.html">proof</a>', "proof")
    assert "exec-summary has no relative .html evidence link" in check_page(bad)


def test_bare_table_drifts():
    bad = GOOD.replace('<div class="tw" tabindex="0" role="region" aria-label="t">', "").replace("</table></div>", "</table>")
    assert any("bare <table>" in i for i in check_page(bad))

def test_real_site_ok():
    assert main([]) == 0
