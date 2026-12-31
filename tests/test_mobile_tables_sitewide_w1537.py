"""Wave 1537: site-wide mobile table scroll coverage.

The 5-page checker missed 12 tables: 10 wrapped with single-quoted
class='tw' (double-quote-only match) and 2 truly bare in
golden-set-construction.html. This pins the whole site tree.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from check_mobile_tables import _has_scroll_region  # noqa: E402


def _bare_tables(page):
    text = (ROOT / "site" / page).read_text(encoding="utf-8")
    return [m.start() for m in re.finditer(r"<table\b", text)
            if not _has_scroll_region(text[max(0, m.start() - 400):m.start()])]


def test_single_quoted_wrapper_accepted():
    text = ("<div class='tw' tabindex='0' role='region' "
            "aria-label='Scrollable table'><table></table></div>")
    assert _has_scroll_region(text[:text.index("<table")]) is True


def test_no_bare_tables_site_wide():
    pages = sorted(p.relative_to(ROOT / "site").as_posix()
                   for p in (ROOT / "site").rglob("*.html"))
    assert pages, "site tree missing"
    bad = {p: _bare_tables(p) for p in pages}
    bad = {p: offs for p, offs in bad.items() if offs}
    assert bad == {}, f"bare tables remain: {bad}"


def test_golden_set_tables_wrapped():
    assert _bare_tables("golden-set-construction.html") == []
