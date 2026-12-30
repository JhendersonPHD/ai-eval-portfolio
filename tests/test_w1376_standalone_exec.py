import glob, re
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
def _pages():
    out = []
    for p in glob.glob(str(ROOT / "site" / "**" / "*.html"), recursive=True):
        h = Path(p).read_text(errors="ignore")
        if '<section class="exec-summary"' in h and 'href="style.css"' not in h and 'href="../style.css"' not in h:
            out.append(Path(p))
    return out

def _css_text(page: Path) -> str:
    h = page.read_text()
    texts = [h]
    for href in re.findall(r'<link[^>]*href="([^"]+\.css)"', h):
        css = (page.parent / href).resolve()
        if css.exists(): texts.append(css.read_text(errors="ignore"))
    return "\n".join(texts)

def test_standalone_pages_have_scroll_margin_and_mobile_h2():
    pages = _pages()
    assert len(pages) >= 4, pages
    for p in pages:
        css = _css_text(p)
        assert ".exec-summary{scroll-margin-top:24px}" in css, p
        assert ".exec-summary h2{font-size:16px}" in css, p
