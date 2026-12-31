"""W1530: classless-table mobile scroll hygiene at <=720px.

The W342 `table:not([class])` rule (<=720px) scrolled but lacked the
hygiene .tw / bare tables already carry at <=640px: touch-action
(vertical page swipes were captured by the scrollport), thin scrollbar,
overscroll containment, and the right-edge fade signalling more columns.
Pin the strengthened rule and re-assert all 6 case studies still carry
exactly the six labelled exec-summary moves.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSS = (ROOT / "site" / "style.css").read_text(encoding="utf-8")
LABELS = ["Bottom line", "What", "Evidence", "Boundary", "So what", "Next"]


def test_classless_table_720px_scroll_hygiene():
    rule = re.search(r"@media \(max-width: 720px\)\{\s*table:not\(\[class\]\)\{([^}]+)\}",
                     CSS)
    assert rule, "W342 720px classless-table rule missing"
    body = rule.group(1)
    for prop in ("overflow-x:auto", "touch-action:pan-x pan-y",
                 "scrollbar-width:thin", "overscroll-behavior-x:contain",
                 "box-shadow:inset -14px 0 14px -14px var(--muted)",
                 "max-width:100%"):
        assert prop in body, f"720px rule missing {prop}"


def test_case_studies_still_six_labelled_moves():
    pages = sorted((ROOT / "site" / "case-studies").glob("*.html"))
    assert len(pages) == 6
    for page in pages:
        blk = re.search(r'<section class="exec-summary".*?</section>',
                        page.read_text(encoding="utf-8"), re.S)
        assert blk, page.name
        strongs = re.findall(r"<strong>([^<]+)</strong>", blk.group(0))
        assert strongs == [f"{label}:" for label in LABELS], page.name
