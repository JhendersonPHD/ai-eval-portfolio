import re
from pathlib import Path

SITE = Path(__file__).resolve().parents[1] / "site"


def test_every_site_page_has_exactly_one_h1():
    pages = [p for p in sorted(SITE.glob("*.html")) if p.name != "page.html"]
    assert len(pages) >= 100, len(pages)
    for p in pages:
        html = p.read_text(encoding="utf-8", errors="ignore")
        assert len(re.findall(r"<h1[\s>]", html)) == 1, (p.name, len(re.findall(r"<h1[\s>]", html)))


def test_card_heading_promotions_keep_class_and_text():
    expectations = {
        "h3-seam-lipsync-explorer.html": ("h3sl-h", "Seam flicker"),
        "kv-slo-cliff-explorer.html": ("kvsl-h", "KV latency cliff explorer"),
        "rag-fuzz-payload-matrix-explorer.html": ("rifpm-h", "RAG injection fuzz"),
    }
    for name, (cls, text) in expectations.items():
        html = (SITE / name).read_text(encoding="utf-8")
        assert f'<h1 class="{cls}">' in html, name
        assert text in html, name
        assert f'<p class="{cls}">' not in html and f'<h3 class="{cls}">' not in html, name
