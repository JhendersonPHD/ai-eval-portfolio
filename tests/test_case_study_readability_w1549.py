"""Wave 1549: case-study readability polish — reachable 15-second summary.

The #exec-summary anchor existed (W1523) but no page linked to it, so the
verdict block was only findable by scrolling. Every case study now carries
exactly one nav link to it. The Bottom line that link lands on must stay
within the 15-second claim (<=25 words, measured 15-23 at W1549), the
heading must stay the W1548 "In 15 seconds" tier, and every .tw wrapper
must keep a non-empty aria-label so keyboard/screen-reader scroll regions
are named. Air-gap: no consulting/SOW copy in any case study.
"""
import html
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CS = ROOT / "site" / "case-studies"


def _pages():
    pages = sorted(CS.glob("*.html"))
    assert len(pages) == 6
    return pages


def test_exactly_one_exec_summary_nav_link_per_page():
    for page in _pages():
        text = page.read_text(encoding="utf-8")
        assert text.count('href="#exec-summary"') == 1, page.name
        assert 'id="exec-summary"' in text, page.name


def test_bottom_line_within_15_second_word_budget():
    for page in _pages():
        text = page.read_text(encoding="utf-8")
        m = re.search(r"<p><strong>Bottom line:</strong>(.*?)</p>", text, re.S)
        assert m, page.name
        words = html.unescape(re.sub(r"<[^>]+>", "", m.group(1))).split()
        assert 1 <= len(words) <= 25, (page.name, len(words))


def test_exec_heading_tier_and_air_gap():
    for page in _pages():
        text = page.read_text(encoding="utf-8")
        assert '<h2 id="exec">In 15 seconds</h2>' in text, page.name
        lowered = text.lower()
        assert "consulting" not in lowered, page.name
        assert "scope of work" not in lowered, page.name


def test_every_tw_wrapper_has_named_region():
    for page in _pages():
        text = page.read_text(encoding="utf-8")
        wrappers = re.findall(r'<div class="tw"[^>]*>', text)
        assert wrappers, page.name
        for w in wrappers:
            assert 'tabindex="0"' in w and 'role="region"' in w, (page.name, w)
            label = re.search(r'aria-label="([^"]+)"', w)
            assert label and label.group(1).strip(), (page.name, w)
