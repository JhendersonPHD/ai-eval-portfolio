"""W1591: print rules hide nav chrome and force light ink on index + tier-cards."""
import re
from pathlib import Path

SITE = Path(__file__).resolve().parents[1] / "site"


def _print_blocks(css: str) -> str:
    """Concatenate every @media print block body (brace-balanced)."""
    out, i = [], 0
    while True:
        m = re.search(r"@media\s+print\s*\{", css[i:])
        if not m:
            return "\n".join(out)
        start = i + m.end()
        depth, j = 1, start
        while j < len(css) and depth:
            depth += css[j] == "{" and 1 or css[j] == "}" and -1 or 0
            j += 1
        out.append(css[start:j - 1])
        i = j


def _page_print(page: str) -> str:
    text = (SITE / page).read_text(encoding="utf-8")
    parts = [_print_blocks(text)]
    for href in re.findall(r'<link rel="stylesheet" href="([^"]+)"', text):
        if not href.startswith(("http", "//")):
            parts.append(_print_blocks((SITE / href).read_text(encoding="utf-8")))
    return "\n".join(parts)


def test_index_print_hides_nav_and_forces_light():
    css = _page_print("index.html")
    assert ".nav-shell" in css and "display:none" in css, "nav shell not hidden in print"
    assert ".skip-link" in css, "skip link not hidden in print"
    assert "background:#fff" in css.replace(" ", ""), "print bg not forced white"
    assert "color:#111" in css.replace(" ", ""), "print ink not forced dark"


def test_tier_cards_print_hides_chrome_and_avoids_card_splits():
    css = _page_print("eval-tier-cards.html")
    assert ".vaultnav" in css and ".backlinks" in css, "vault nav/backlinks not hidden"
    assert ".tc-filter" in css, "filter controls not hidden"
    assert "break-inside:avoid" in css, "cards may split across pages"
    assert "background:#fff" in css.replace(" ", ""), "print bg not forced white"
