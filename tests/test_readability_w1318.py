import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
PAGES = {n: (SITE / n).read_text(encoding="utf-8")
         for n in ("index.html", "proof-matrix.html", "recruiter-pack.html")}


def test_every_table_in_focusable_scroll_wrapper():
    for name, html in PAGES.items():
        for m in re.finditer(r"<table\b", html):
            ctx = html[max(0, m.start() - 300):m.start()]
            assert re.search(r'class="[^"]*\btw\b[^"]*" tabindex="0"', ctx), \
                f"{name}: bare table at {m.start()}"


def test_plain_language_exec_summary_all_pages():
    # index: exec-summary section; proof-matrix/recruiter-pack: pm-exec-banner
    assert "In 15 seconds" in PAGES["index.html"]
    for name, html in PAGES.items():
        assert "Evidence:" in html and "Boundary:" in html, name
        assert "36" in html and "14/14" in html and "498" in html, name


def test_tw_scroll_css_present():
    css = (SITE / "style.css").read_text(encoding="utf-8")
    assert ".tw{overflow-x:auto" in css
    assert ".tw:focus-visible" in css
    assert ".tw table{min-width:min(560px,100%)}" in css  # W404 clamp


def test_air_gap_clean():
    for name, html in PAGES.items():
        assert "ZWork" not in html and "Probate" not in html, name
        assert not re.search(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b", html), name
