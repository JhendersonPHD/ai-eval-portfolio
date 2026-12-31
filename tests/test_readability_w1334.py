import re
from pathlib import Path

SITE = Path(__file__).resolve().parents[1] / "site"


def _exec_banner(name):
    html = (SITE / name).read_text(encoding="utf-8")
    m = re.search(r'<p class="pm-exec-banner">(.*?)</p>', html, re.S)
    assert m, name
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", m.group(1)))


def test_index_exec_banner_structured_and_tight():
    text = _exec_banner("index.html")
    assert len(text.split()) <= 120, len(text.split())
    for marker in ("What this is:", "Evidence:", "Boundary:", "Next:"):
        assert marker in text, marker
    for fact in ("36 studies", "14/14", "498"):
        assert fact in text, fact


def test_oss_tools_hub_every_table_focusable():
    html = (SITE / "oss-tools-hub.html").read_text(encoding="utf-8")
    tables = list(re.finditer(r"<table\b", html))
    assert len(tables) >= 8, len(tables)
    for m in tables:
        assert "tabindex" in html[max(0, m.start() - 200):m.start()], m.start()


def test_core_pages_air_gap():
    for name in ("index.html", "oss-tools-hub.html"):
        html = (SITE / name).read_text(encoding="utf-8")
        assert "ZWork" not in html and "Probate" not in html, name
        assert not re.search(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b", html), name
