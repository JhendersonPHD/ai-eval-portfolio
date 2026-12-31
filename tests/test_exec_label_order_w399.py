import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_exec_label_order_w399 import check_page, main  # noqa: E402

GOOD = ('<section class="exec-summary"><p><strong>Bottom line:</strong> 5 pillars, 498 checks.</p>'
        '<p><strong>What:</strong> pillars.</p><p><strong>Evidence:</strong> 498 checks.</p>'
        '<p><strong>Boundary:</strong> offline only.</p><p><strong>So what:</strong> re-runs in 90s.</p>'
        '<p><strong>Next:</strong> run it.</p></section>'
        '<div class="tw" tabindex="0" role="region" aria-label="t"><table><tr><td>x</td></tr></table></div>')


def test_good_page_passes():
    assert check_page(GOOD) == []


def test_swapped_evidence_and_boundary_drifts():
    ev = '<p><strong>Evidence:</strong> 498 checks.</p>'
    bo = '<p><strong>Boundary:</strong> offline only.</p>'
    bad = GOOD.replace(ev + bo, bo + ev)
    assert any("label order" in i for i in check_page(bad))


def test_missing_boundary_drifts():
    bad = GOOD.replace("<p><strong>Boundary:</strong> offline only.</p>", "")
    assert check_page(bad) == ["exec-summary missing labels: Boundary:"]


def test_inline_overflow_override_drifts():
    bad = GOOD.replace('class="tw"', 'class="tw" style="overflow:visible"')
    assert any("overrides overflow inline" in i for i in check_page(bad))


def test_real_site_ok():
    assert main([]) == 0
