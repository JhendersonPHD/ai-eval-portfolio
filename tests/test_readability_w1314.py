import re
from pathlib import Path

SITE = Path(__file__).resolve().parents[1] / "site"
PAGES = {n: (SITE / n).read_text(encoding="utf-8")
         for n in ("proof-matrix.html", "recruiter-pack.html")}


def test_all_tables_wrapped_in_scroll_regions():
    for name, html in PAGES.items():
        tables = len(re.findall(r"<table\b", html))
        wrapped = len(re.findall(r'class="tw" tabindex="0"', html))
        assert wrapped == tables, f"{name}: {wrapped} wrapped of {tables} tables"


def test_exec_summary_banner_plain_language():
    for name, html in PAGES.items():
        assert "pm-exec-banner" in html, name
        assert "What this is:" in html and "Evidence:" in html and "Boundary:" in html, name


def test_air_gap_clean():
    for name, html in PAGES.items():
        assert "ZWork" not in html and "Probate" not in html, name
        assert not re.search(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b", html), name
