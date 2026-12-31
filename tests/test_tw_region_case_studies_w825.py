"""W825: .tw scroll regions in site/case-studies/ match the W819 law.

W819's glob covered only site/*.html, so 15 wrappers in 6 case-study
pages kept tabindex="0" but no role="region" / aria-label. This test
walks the whole site tree recursively so the subdir cannot drift again.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"


def _tw_tags(path):
    return re.findall(r'<div[^>]*class="[^"]*\btw\b[^"]*"[^>]*>',
                      path.read_text(encoding="utf-8", errors="ignore"))


def test_every_tw_sitewide_is_focusable_region_with_label():
    offenders = []
    for f in sorted(SITE.rglob("*.html")):
        for tag in _tw_tags(f):
            if ('tabindex="0"' not in tag or 'role="region"' not in tag
                    or 'aria-label' not in tag):
                offenders.append((str(f.relative_to(SITE)), tag[:120]))
    assert offenders == [], offenders


def test_case_studies_tw_use_shared_label_and_stylesheet():
    # W387: labels are page-UNIQUE ("Scrollable data table: <topic>"); a page with 15
    # same-named regions is unreadable to screen readers (axe region-name quality —
    # MDN region_role, accessible-data-interfaces keyboard-scrollable containers).
    files = sorted((SITE / "case-studies").glob("*.html"))
    assert files, "case-studies dir missing"
    tw_files = 0
    for f in files:
        text = f.read_text(encoding="utf-8", errors="ignore")
        tags = _tw_tags(f)
        if tags:
            tw_files += 1
            assert 'style.css' in text, f.name  # .tw overflow rules live there
            labels = []
            for tag in tags:
                m = re.search(r'aria-label="(Scrollable data table[^"]*)"', tag)
                assert m, (f.name, tag)
                labels.append(m.group(1))
            if len(tags) > 1:
                assert len(set(labels)) == len(labels), (f.name, labels)
    assert tw_files >= 6, f"expected >=6 case-study pages with .tw, got {tw_files}"
