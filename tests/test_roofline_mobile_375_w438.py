"""Wave 438: roofline lab 375px mobile viewport, contrast, tab order."""
import re
from pathlib import Path

import pytest
pytest.importorskip("playwright")
from playwright.sync_api import sync_playwright  # noqa: E402

HERE = Path(__file__).resolve().parent.parent  # ai-eval-portfolio/
HTML = HERE / "site" / "llm-serving-roofline-lab.html"


def _parse(s):
    m = re.match(r"rgba?\(([^)]+)\)", s)
    v = [float(x) for x in m.group(1).split(",")]
    return v[:3] + ([v[3]] if len(v) > 3 else [1.0])


def _comp(fg, bg):
    a = fg[3]
    return tuple(a * fg[i] + (1 - a) * bg[i] for i in range(3))


def _lum(rgb):
    def f(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(rgb[0]) + 0.7152 * f(rgb[1]) + 0.0722 * f(rgb[2])


def _ratio(a, b):
    la, lb = _lum(a), _lum(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


@pytest.fixture(scope="module")
def page():
    with sync_playwright() as p:
        browser = p.chromium.launch()
        pg = browser.new_page(viewport={"width": 375, "height": 800})
        pg.goto(HTML.as_uri())
        pg.wait_for_timeout(400)
        yield pg
        browser.close()


def test_no_positive_tabindex():
    html = HTML.read_text(encoding="utf-8")
    assert not re.search(r'tabindex="\s*[1-9]', html)


def test_375px_no_page_overflow(page):
    assert page.evaluate("document.documentElement.scrollWidth") <= 375


def test_375px_table_contained_in_scroll_region(page):
    # The wide comparison table may overflow its scroll region, never the page.
    assert page.evaluate(
        "document.querySelector('#rf-table-wrap').scrollWidth "
        ">= document.querySelector('#rf-table-wrap').clientWidth") is True
    assert page.evaluate(
        "document.querySelector('#rf-table-wrap').getBoundingClientRect().right <= 375.5") is True


def test_375px_contrast(page):
    rows = page.evaluate(
        """[...document.querySelectorAll('p,li,a,button,h1,h2,h3,span,td,th,label')]
          .filter(e=>e.offsetParent!==null && e.innerText && e.innerText.trim().length>2)
          .slice(0,500).map(e=>{const cs=getComputedStyle(e); const chain=[];
          let el=e; while(el){const c=getComputedStyle(el).backgroundColor;
          if(c!=='rgba(0, 0, 0, 0)') chain.push(c); el=el.parentElement}
          return {t:e.innerText.trim().slice(0,30), fg:cs.color, chain,
                  fs:cs.fontSize, fw:cs.fontWeight}})""")
    bad = []
    for r in rows:
        try:
            bg = (0, 0, 0)
            for c in reversed(r["chain"]):
                bg = _comp(_parse(c), bg)
            cr = _ratio(_parse(r["fg"])[:3], bg)
        except Exception:
            continue
        fs = float(r["fs"].replace("px", ""))
        large = fs >= 24 or (fs >= 18.66 and r["fw"] in ("bold", "700", "800", "900"))
        if cr < (3.0 if large else 4.5):
            bad.append((round(cr, 2), r["t"]))
    assert bad == []


def test_tab_order_skip_link_first_then_nav(page):
    seq = []
    for _ in range(3):
        page.keyboard.press("Tab")
        seq.append(page.evaluate(
            "document.activeElement ? document.activeElement.tagName + ' ' + "
            "(document.activeElement.className||'').toString().slice(0,20) + ' ' + "
            "(document.activeElement.getAttribute('aria-label')||'').slice(0,30) : 'none'"))
    assert "rf-skip" in seq[0]
    assert any("rf-nav" in s or s.startswith("A ") for s in seq[1:])
