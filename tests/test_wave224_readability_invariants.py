"""Wave 224 — site-wide readability invariants: every <table> sits in a
scroll/wrap div, exactly one <h1> per page, no heading-level skips."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGES = [
    p for p in sorted((ROOT / "site").glob("*.html")) + sorted((ROOT / "site" / "case-studies").glob("*.html"))
    if p.name != "page.html"
]


def test_every_table_has_a_scroll_wrapper():
    for p in PAGES:
        t = p.read_text(encoding="utf-8", errors="ignore")
        tables = len(re.findall(r"<table\b", t))
        if not tables:
            continue
        wraps = len(re.findall(r'<div class="[^"]*(?:wrap|tw|scroll)[^"]*"', t))
        assert wraps >= tables, (p.name, tables, wraps)


def test_one_h1_and_no_heading_skips():
    for p in PAGES:
        t = p.read_text(encoding="utf-8", errors="ignore")
        assert len(re.findall(r"<h1[\s>]", t)) == 1, p.name
        levels = [int(x) for x in re.findall(r"<h([1-6])[\s>]", t)]
        for prev, cur in zip(levels, levels[1:]):
            assert cur <= prev + 1, (p.name, prev, cur)
