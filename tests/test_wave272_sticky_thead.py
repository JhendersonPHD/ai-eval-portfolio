"""Wave 272 — every scroll-wrapped table keeps its header visible: each
wrapper class used in site HTML has a sticky thead th rule in its CSS."""
import re
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent / "site"
WRAPS = {
    "bro-table-scroll": "benchmark-repro-oss-lab.css",
    "ck-table-wrap": "client-kit.css",
    "table-wrap": "oss-tools/status.html",
}


def _css_for(html: Path) -> str:
    text = html.read_text(errors="ignore")
    css = " ".join(re.findall(r"<style[^>]*>(.*?)</style>", text, re.S | re.I))
    for href in re.findall(r'<link[^>]*href="([^"]+\.css[^"]*)"', text):
        fp = (html.parent / href.split("?")[0]).resolve()
        if fp.exists():
            css += "\n" + fp.read_text(errors="ignore")
    return css


def test_all_scroll_wrappers_have_sticky_thead():
    used = set()
    for p in sorted(SITE.rglob("*.html")):
        text = p.read_text(errors="ignore")
        for cls in WRAPS:
            if f'class="{cls}"' in text or f'class="...{cls}' in text or cls in text:
                used.add(cls)
    assert used == set(WRAPS), used
    for cls, css_file in WRAPS.items():
        css = (SITE / css_file).read_text(errors="ignore")
        assert re.search(r"\." + re.escape(cls) + r"\s+thead\s+th\s*\{[^}]*position\s*:\s*sticky", css), cls
        assert re.search(r"\." + re.escape(cls) + r"\s*\{[^}]*overflow-x\s*:\s*auto", css), cls
