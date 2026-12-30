import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"

WRAPPER = re.compile(
    r"<div[^>]*class=(['\"])[^'\"]*(?:\btw\b|table-scroll|table-wrap)[^'\"]*\1[^>]*>")


def _style_pages():
    return [p for p in sorted(SITE.glob("*.html"))
            if 'href="style.css"' in p.read_text(encoding="utf-8")
            or "href='style.css'" in p.read_text(encoding="utf-8")]


def test_all_scroll_wrappers_focusable_on_style_pages():
    pages = _style_pages()
    assert pages, "expected pages loading style.css"
    checked = 0
    for p in pages:
        for m in WRAPPER.finditer(p.read_text(encoding="utf-8")):
            checked += 1
            assert 'tabindex="0"' in m.group(0), f"{p.name}: {m.group(0)[:120]}"
    assert checked > 100, f"only {checked} wrappers checked"


def test_generic_table_scroll_focus_ring_css():
    css = (SITE / "style.css").read_text(encoding="utf-8")
    assert '[class$="-table-scroll"]:focus-visible' in css
    assert '[class$="-table-wrap"]:focus-visible' in css
    assert ".tw{overflow-x:auto" in css


def test_main_pages_exec_summary_and_air_gap():
    for name in ("index.html", "proof-matrix.html", "recruiter-pack.html"):
        html = (SITE / name).read_text(encoding="utf-8")
        assert "Evidence:" in html and "Boundary:" in html, name
        assert "36" in html and "14/14" in html and "498" in html, name
        assert "ZWork" not in html and "Probate" not in html, name
        assert not re.search(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b", html), name
