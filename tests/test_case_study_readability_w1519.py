"""Wave 1519: case-study readability pins — exec-summary clarity + mobile
table scroll, re-verified after W1516 (label accent) and W1518 (counts).

Every case-study page must carry exactly the six labelled exec-summary
moves (no stray bold), every data table must sit in a focusable .tw
wrapper with a caption, and the shared CSS must keep the mobile scroll
hygiene (clamp, touch-action, sticky header + pinned first column).
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSS = (ROOT / "site" / "style.css").read_text(encoding="utf-8")
CS = ROOT / "site" / "case-studies"
LABELS = ["Bottom line", "What", "Evidence", "Boundary", "So what", "Next"]


def test_exec_summary_exactly_six_labelled_moves():
    pages = sorted(CS.glob("*.html"))
    assert len(pages) == 6
    for page in pages:
        blk = re.search(r'<section class="exec-summary".*?</section>',
                        page.read_text(encoding="utf-8"), re.S)
        assert blk, page.name
        strongs = re.findall(r"<strong>([^<]+)</strong>", blk.group(0))
        assert strongs == [f"{label}:" for label in LABELS], page.name


def test_every_case_study_table_wrapped_with_caption():
    for page in sorted(CS.glob("*.html")):
        text = page.read_text(encoding="utf-8")
        assert text.count("<table") == text.count('<div class="tw"'), page.name
        assert text.count("<table") == text.count("<caption"), page.name
        for m in re.finditer(r'<div class="tw"[^>]*>', text):
            assert 'tabindex="0"' in m.group(0), page.name
            assert 'role="region"' in m.group(0), page.name


def test_tw_mobile_scroll_hygiene_in_css():
    assert ".tw{overflow-x:auto;-webkit-overflow-scrolling:touch;max-width:100%" in CSS
    assert ".tw{max-width:100%;touch-action:pan-x pan-y;" in CSS
    assert ".tw thead th{position:sticky;top:0" in CSS
    assert ".tw tbody th{position:sticky;left:0" in CSS
    assert ".exec-summary p>strong{color:var(--accent)}" in CSS


def test_oss_tools_status_table_wrap_mobile_clamp():
    text = (ROOT / "site" / "oss-tools" / "status.html").read_text(encoding="utf-8")
    rule = re.search(r"\.table-wrap \{[^}]+\}", text)
    assert rule, "no .table-wrap rule"
    assert "max-width: 100%" in rule.group(0)
    assert "touch-action: pan-x pan-y" in rule.group(0)
    assert ".table-wrap thead th { position: sticky" in text
