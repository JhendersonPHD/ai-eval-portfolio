import re
from pathlib import Path

SITE = Path(__file__).resolve().parents[1] / "site"


def test_every_site_table_has_focusable_wrapper():
    pages = sorted(SITE.glob("*.html"))
    assert len(pages) >= 100, len(pages)
    for p in pages:
        html = p.read_text(encoding="utf-8", errors="ignore")
        for m in re.finditer(r"<table\b", html):
            assert "tabindex" in html[max(0, m.start() - 200):m.start()], (p.name, m.start())


def test_generic_tw_wrappers_scroll_without_style_css():
    # Pages with no .tw overflow rule in their CSS must carry inline overflow-x.
    for p in sorted(SITE.glob("*.html")):
        html = p.read_text(encoding="utf-8", errors="ignore")
        if '<div class="tw" tabindex' not in html:
            continue
        cssfiles = re.findall(r'href="([^"]+\.css)"', html)
        has_tw = any(
            (SITE / c).is_file()
            and re.search(r"\.tw\s*\{[^}]*overflow-x", (SITE / c).read_text(encoding="utf-8", errors="ignore"))
            for c in cssfiles if not c.startswith("/")
        )
        if not has_tw:
            inline = any(re.search(r"\.tw\s*\{[^}]*overflow-x", s)
                         for s in re.findall(r"<style[^>]*>(.*?)</style>", html, re.S))
            assert inline or 'style="overflow-x:auto"' in html, p.name


def test_core_exec_banners_stay_structured():
    for name in ("index.html", "proof-matrix.html", "recruiter-pack.html"):
        html = (SITE / name).read_text(encoding="utf-8")
        m = re.search(r'<p class="pm-exec-banner">(.*?)</p>', html, re.S)
        assert m, name
        text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", m.group(1)))
        assert len(text.split()) <= 120, (name, len(text.split()))
        assert "What this is:" in text and "Evidence:" in text and "Boundary:" in text, name
