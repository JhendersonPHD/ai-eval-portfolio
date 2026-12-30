import re
from pathlib import Path

SITE = Path(__file__).resolve().parents[1] / "site"
PAGES = ("index.html", "proof-matrix.html", "recruiter-pack.html",
         "eval-reproduction-guide.html")
HTML = {n: (SITE / n).read_text(encoding="utf-8") for n in PAGES}
CSS = (SITE / "style.css").read_text(encoding="utf-8")


def test_every_table_in_focusable_scroll_wrapper():
    for name in PAGES:
        html = HTML[name]
        for m in re.finditer(r"<table\b", html):
            window = html[max(0, m.start() - 200):m.start()]
            assert re.search(r'class="[^"]*\btw\b[^"]*"[^>]*tabindex="0"[^>]*aria-label="[^"]+"', window), (name, m.start())
        assert '<div class=tw><div class="tw"' not in html, name
        assert html.count("<table") == len(re.findall(r'class="[^"]*\btw\b[^"]*"[^>]*tabindex="0"', html)), name


def test_tw_css_mobile_scroll_and_sticky_header():
    assert ".tw{overflow-x:auto" in CSS
    assert ".tw thead th{position:sticky;top:0" in CSS
    assert "@media (max-width:640px)" in CSS
    assert ".tw table{min-width:min(480px,100%)}" in CSS  # W404 clamp


def test_exec_summary_tight_and_structured():
    for name in ("index.html", "eval-reproduction-guide.html"):
        m = re.search(r'<section class="exec-summary".*?</section>', HTML[name], re.S)
        assert m, name
        text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", m.group(0)))
        words = text.split()
        assert len(words) <= 120, (name, len(words))
        assert "What:" in text, name
        assert re.search(r"Next:|Start with", text), name
        assert "498" in text and "14" in text, name
