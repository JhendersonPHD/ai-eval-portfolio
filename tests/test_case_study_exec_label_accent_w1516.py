"""W1516: every exec-summary label scans as one accent pattern.

Only the Bottom-line paragraph's <strong> was accent; What/Evidence/
Boundary/So what/Next were plain bold. The Wave 1516 block accents all
label strongs, appended last in style.css.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSS = (ROOT / "site" / "style.css").read_text(encoding="utf-8")
CS = ROOT / "site" / "case-studies"
LABELS = ["Bottom line", "What", "Evidence", "Boundary", "So what", "Next"]


def test_all_labels_accented_last_in_cascade():
    assert ".exec-summary p>strong{color:var(--accent)}" in CSS
    assert CSS.rindex(".exec-summary p>strong{color:var(--accent)}") > \
        CSS.rindex(".exec-summary>p:first-of-type>strong{color:var(--accent)}")


def test_every_case_study_has_all_six_labels():
    pages = sorted(CS.glob("*.html"))
    assert len(pages) == 6
    for page in pages:
        blk = re.search(r'<section class="exec-summary".*?</section>',
                        page.read_text(encoding="utf-8"), re.S)
        assert blk, page.name
        assert re.findall(r"<strong>([^<]+):</strong>", blk.group(0)) == LABELS, page.name


def test_tw_first_column_still_pinned():
    assert ".tw tbody th{position:sticky;left:0" in CSS
    for page in sorted(CS.glob("*.html")):
        h = page.read_text(encoding="utf-8")
        for m in re.finditer(r'<div class="tw".*?<tbody>\s*<tr>\s*<(th|td)\b', h, re.S):
            assert m.group(1) == "th", page.name
