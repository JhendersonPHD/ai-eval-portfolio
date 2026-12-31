import re
from pathlib import Path

SITE = Path(__file__).resolve().parents[1] / "site"


def test_every_th_has_scope():
    pages = sorted(SITE.glob("*.html"))
    assert len(pages) >= 100, len(pages)
    for p in pages:
        html = p.read_text(encoding="utf-8", errors="ignore")
        for m in re.finditer(r"<th\b[^>]*>", html):
            assert "scope=" in m.group(0), (p.name, m.group(0)[:80])


def test_scope_values_are_col_or_row():
    for p in sorted(SITE.glob("*.html")):
        html = p.read_text(encoding="utf-8", errors="ignore")
        for m in re.finditer(r'<th\b[^>]*scope="([^"]*)"', html):
            assert m.group(1) in ("col", "row"), (p.name, m.group(1))
