"""W880: recruiter-pack.html gains a 4-part exec-summary (distinct from et1 base spec).

The page already had a one-line pm-exec-banner (What/Evidence/Boundary, no
Next). This locks a proper exec-summary section after the hero, using only
numbers already on the page, plus the .tw scroll-region law.
"""
import re
from pathlib import Path

PAGE = Path(__file__).resolve().parents[1] / "site" / "recruiter-pack.html"
HTML = PAGE.read_text(encoding="utf-8")


def _exec_summary():
    m = re.search(r'<section class="exec-summary"[^>]*>(.*?)</section>', HTML, re.S)
    assert m, "recruiter-pack.html has no exec-summary section"
    return m.group(1)


def test_exec_summary_four_parts_in_order():
    body = _exec_summary()
    positions = [body.index(f"<strong>{k}:</strong>") for k in ("What", "Evidence", "Boundary", "Next")]
    assert positions == sorted(positions), positions
    assert 'aria-labelledby="exec"' in HTML
    assert HTML.index('</header>') < HTML.index('<section class="exec-summary"'), "exec-summary must follow the hero header"


def test_exec_summary_numbers_are_page_verified():
    body = _exec_summary()
    # W437: census + date tokens derive from the live page footnote, not frozen
    # literals — ops/update_benchmark_counts.py re-stamps them on every sibling
    # wave, and literals turned this test red on each bump.
    m = re.search(r"\(([\d,]+) in tests/ \+ (\d+) in matcher-bench/tests, "
                  r"measured (\d{4}-\d{2}-\d{2})\)", HTML)
    assert m, "recruiter-pack.html has no collect-census footnote"
    for token in ("36", "14/14", "498", m.group(1), m.group(3)):
        assert token in body, token
        assert token in HTML, f"{token} must already appear on the page"
    assert 'href="proof-matrix.html"' in body


def test_exec_summary_air_gap_and_tw_regions():
    body = _exec_summary()
    for banned in ("ZWork", "Probate", "koopa"):
        assert banned not in body, banned
    assert "L2 media" in body  # air-gap stated explicitly, not leaked content
    for m in re.finditer(r'<div[^>]*class="[^"]*\btw\b[^>]*>', HTML):
        assert 'tabindex="0"' in m.group(0) and 'role="region"' in m.group(0) and "aria-label" in m.group(0), m.group(0)
