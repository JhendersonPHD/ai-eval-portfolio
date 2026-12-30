import re
from pathlib import Path

SITE = Path(__file__).resolve().parents[1] / "site"
CSS = (SITE / "style.css").read_text(encoding="utf-8")


def _style_only_pages():
    pages = []
    for p in sorted(SITE.glob("*.html")):
        css = re.findall(r'href="([^"]+\.css)"', p.read_text(encoding="utf-8", errors="ignore"))
        if css == ["style.css"]:
            pages.append(p)
    return pages


def test_style_only_pages_every_table_focusable():
    pages = _style_only_pages()
    assert len(pages) >= 20, len(pages)
    for p in pages:
        html = p.read_text(encoding="utf-8", errors="ignore")
        for m in re.finditer(r"<table\b", html):
            window = html[max(0, m.start() - 200):m.start()]
            assert "tabindex" in window, (p.name, m.start())


def test_mobile_bare_table_fallback_css():
    assert "main table:not(.tw table)" in CSS
    assert "display:block;overflow-x:auto" in CSS


def test_recruiter_pack_exec_banner_tight_and_structured():
    html = (SITE / "recruiter-pack.html").read_text(encoding="utf-8")
    m = re.search(r'<p class="pm-exec-banner">(.*?)</p>', html, re.S)
    assert m, "missing pm-exec-banner"
    text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", m.group(1)))
    assert len(text.split()) <= 120, len(text.split())
    for marker in ("What this is:", "Evidence:", "Boundary:"):
        assert marker in text, marker
    assert "498" in text and "14/14" in text
