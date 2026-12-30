import re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = (ROOT / "site" / "app.js").read_text(encoding="utf-8")
CSS = (ROOT / "site" / "style.css").read_text(encoding="utf-8")


def test_app_js_makes_main_focusable_and_focuses_on_skip():
    assert "document.querySelector('main#main')" in APP
    assert "setAttribute('tabindex','-1')" in APP
    assert "a.skip-link[href=\"#main\"]" in APP
    assert "mainEl.focus({preventScroll:true})" in APP


def test_css_main_focus_visible_both_themes():
    assert "main[id=main]:focus{outline:2px solid var(--accent)" in CSS
    assert "[data-theme=light] main[id=main]:focus{outline-color:var(--fg)}" in CSS


def test_every_skip_link_page_has_main_target():
    pages = [p for p in (ROOT / "site").glob("*.html")
             if 'class="skip-link" href="#main"' in p.read_text(encoding="utf-8", errors="ignore")]
    assert len(pages) >= 40, len(pages)
    for p in pages:
        assert '<main id="main"' in p.read_text(encoding="utf-8", errors="ignore"), p.name


def test_app_js_syntax_valid():
    r = subprocess.run(["node", "--check", str(ROOT / "site" / "app.js")],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
