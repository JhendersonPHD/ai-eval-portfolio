"""W384 mm2 — case-study readability: focusable mobile tables + exec summaries.

Wave 384 audit (live Chromium, 390x844) on site/case-studies/*.html found two
defects, both fixed and pinned here:

  1. Fifteen <div class="tw"> table wrappers across six pages scrolled with
     touch but were keyboard-dead: overflow-x:auto with no tabindex means a
     keyboard-only user cannot reach the clipped columns at all (axe-core
     rule scrollable-region-focusable, WCAG 2.1.1). Every wrapper now carries
     tabindex="0", and site/style.css:407 already paints a focus ring.
  2. The six newest case studies jumped from the lede straight into the
     architecture SVG / video explainer with no plain-language bottom line.
     Each now opens with an "In 15 seconds" exec-summary section (What /
     Evidence / Boundary / Next) matching the eleven older pages, placed
     after the title block and BEFORE any figure or video section.

Static pins run on the shipped HTML; live pins use Playwright with the same
skip-if-unavailable fixture pattern as test_w383mm2_critical_asset_lazy.py.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CS_DIR = ROOT / "site" / "case-studies"
PAGES = sorted(CS_DIR.glob("*.html"))

assert len(PAGES) == 6, f"expected 6 case studies, found {len(PAGES)}"

MOBILE_W = 390
VIEWPORT = {"width": MOBILE_W, "height": 844}

# W416: shipped pages name the block aria-labelledby="exec" (h2 text), not the
# old aria-label form; accept either so the pin sees the real block.
EXEC_RE = re.compile(
    r'<section\b[^>]*\bclass="[^"]*\bexec-summary\b[^"]*"'
    r'[^>]*\baria-(?:label|labelledby)="[^"]+"[^>]*>(.*?)</section>',
    re.S,
)


def _text(html_fragment: str) -> str:
    return re.sub(r"<[^>]+>", " ", html_fragment)


# ----------------------------------------------------------- static pins


def test_s1_every_case_study_table_wrapper_is_focusable():
    """No <div class="tw"> may ship without tabindex (axe scrollable-region-focusable)."""
    bare = 0
    focusable = 0
    for f in PAGES:
        t = f.read_text(encoding="utf-8")
        for m in re.finditer(r'<div class="tw"[^>]*>', t):
            bare += 1
            if 'tabindex="0"' in m.group(0):
                focusable += 1
            else:
                pytest.fail(f"{f.name}: bare <div class=\"tw\"> at offset {m.start()}")
    assert focusable == 15, f"expected 15 focusable wrappers, got {focusable}/{bare}"


def test_s2_no_horizontal_page_overflow_declared_in_css_contract():
    """The .tw wrapper contract itself: overflow-x:auto, never clip/hidden."""
    css = (ROOT / "site" / "style.css").read_text(encoding="utf-8")
    rule = re.search(r"\.tw\{([^}]*)\}", css)
    assert rule, ".tw rule missing from site/style.css"
    body = rule.group(1)
    assert "overflow-x:auto" in body
    assert "clip" not in body and "hidden" not in body
    assert ".tw:focus-visible" in css, "focus ring for tabbable wrappers missing"


def test_s3_each_case_study_has_one_exec_summary():
    """Exactly one exec-summary section per page (older pages carry one; the
    six new pages had zero before Wave 384)."""
    for f in PAGES:
        t = f.read_text(encoding="utf-8")
        n = len(EXEC_RE.findall(t))
        assert n == 1, f"{f.name}: {n} exec-summary sections (expected 1)"


def test_s4_exec_summary_structure_and_length():
    """What/Evidence/Boundary/Next present, <=110 words, links the guide +
    proof matrix with site-root-relative ../ hrefs."""
    for f in PAGES:
        t = f.read_text(encoding="utf-8")
        m = EXEC_RE.search(t)
        assert m, f"{f.name}: exec-summary block unparsable"
        block = m.group(1)
        words = len(_text(block).split())
        assert words <= 110, f"{f.name}: exec-summary {words} words (>110)"
        # W416: shipped heading carries id="exec" (it names the section via
        # aria-labelledby); pin the text, tolerate attributes.
        assert re.search(r'<h2[^>]*>In 15 seconds</h2>', block), f"{f.name}: heading missing"
        for label in ("What:", "Evidence:", "Boundary:", "Next:"):
            assert f"<strong>{label}</strong>" in block, f"{f.name}: {label} missing"
        assert "../eval-reproduction-guide.html" in block, f"{f.name}: guide link missing"
        assert "../proof-matrix.html" in block, f"{f.name}: proof-matrix link missing"
        assert "http://" not in block and "https://" not in block, f"{f.name}: external link in exec-summary"


def test_s5_exec_summary_precedes_figures_and_videos():
    """The plain-language bottom line lands before the architecture figure or
    video explainer, never buried at the page tail."""
    for f in PAGES:
        t = f.read_text(encoding="utf-8")
        epos = t.find('class="exec-summary"')
        h1 = t.find("<h1")
        assert 0 <= h1 < epos, f"{f.name}: exec-summary not after the <h1>"
        for marker in ('<figure class="arch-box">', '<section class="video-explainer"'):
            mpos = t.find(marker)
            if mpos != -1:
                assert epos < mpos, f"{f.name}: exec-summary sits after {marker}"


def test_s6_no_duplicate_ids_or_banned_content():
    """Section insertion must not collide with anchor ids; L2 air-gap stays clean."""
    banned = re.compile(
        r"ZWork|Probate|glassthorn|nvdam|onlyfans|\bLoRA\b|192\.168\.\d{1,3}\.\d{1,3}",
    )
    secret = re.compile(r"(?i)\b(api[_-]?key|secret|passwd|password|token)\s*[:=]\s*['\"][^'\"]{8,}")
    for f in PAGES:
        t = f.read_text(encoding="utf-8")
        ids = re.findall(r'\bid="([^"]+)"', t)
        dups = {i for i in ids if ids.count(i) > 1}
        assert not dups, f"{f.name}: duplicate ids {sorted(dups)}"
        m = banned.search(t)
        assert not m, f"{f.name}: banned token {m.group(0)!r}"
        s = secret.search(t)
        assert not s, f"{f.name}: literal secret assignment {s.group(0)[:30]!r}"

def test_s7_mobile_bare_table_rule_contains_scroll_chain():
    """Bare tables under 640px scroll themselves (Wave 197) and must not hand
    the horizontal scroll chain to the page — overscroll-behavior-x:contain
    matches the .tw contract at style.css:406 and stops the rubber-band pass-
    through that made one flick swipe jump the whole document on touch."""
    css = (ROOT / "site" / "style.css").read_text(encoding="utf-8")
    block = css[css.index("main table:not(.tw table)"):css.index(".exec-summary{padding:12px 14px")]
    assert "overflow-x:auto" in block
    assert "overscroll-behavior-x:contain" in block, \
        "mobile bare-table rule lost its scroll-chain containment"


def test_s8_benchmark_card_test_counts_match_collected_suite():
    """The four audit-90s cards print the pytest -q tests/ collected count;
    a stale number is a false claim to a recruiter, so all four must print
    the same count, at or above the floor measured when the cards shipped."""
    counts = set()
    for rel in ("site/index.html", "site/proof-matrix.html",
                "site/recruiter-pack.html", "site/eval-reproduction-guide.html"):
        t = (ROOT / rel).read_text(encoding="utf-8")
        m = re.search(r"\((\d,\d{3}) in tests/ \+ 5 in matcher-bench/tests", t)
        assert m, f"{rel}: collected-count footnote missing"
        counts.add(m.group(1))
    assert len(counts) == 1, f"cards disagree: {sorted(counts)}"
    card = counts.pop()
    assert int(card.replace(",", "")) >= 5127, \
        f"card count {card} below the 2026-12-30 measured floor"


# ------------------------------------------------------------- live pins

_PW_ERR = ["ok"]


def _browser():
    try:
        from playwright.sync_api import sync_playwright

        pw = sync_playwright().start()
        br = pw.chromium.launch()
        return pw, br
    except BaseException as e:  # pragma: no cover - CI guard path
        _PW_ERR[0] = f"{type(e).__name__}: {str(e)[:200]}"
        return None, None


@pytest.fixture(scope="module")
def live():
    pw, br = _browser()
    if br is None:
        pytest.skip(f"playwright unavailable: {_PW_ERR[0]}")
    yield br
    br.close()
    if pw is not None:
        pw.stop()


def _measure(page, uri):
    page.goto(Path(uri).as_uri(), wait_until="load")
    page.wait_for_timeout(400)
    return page.evaluate(
        """() => {
          const tws = [...document.querySelectorAll('.tw')].map(el => {
            el.focus();
            return {
              tabIndex: el.tabIndex,
              focused: document.activeElement === el,
              overflowX: getComputedStyle(el).overflowX,
              scrollable: el.scrollWidth > el.clientWidth,
              canScroll: (() => { const before = el.scrollLeft;
                el.scrollLeft = 120; const moved = el.scrollLeft !== before;
                el.scrollLeft = before; return moved; })(),
            };
          });
          const es = document.querySelector('.exec-summary');
          let exec = null;
          if (es) { es.scrollIntoView();
            const b = es.getBoundingClientRect();
            exec = { visible: b.width > 200 && b.height > 60,
                     inViewport: b.height <= innerHeight };
          }
          return { pageScrollWidth: document.documentElement.scrollWidth,
                   tws, exec };
        }"""
    )


BASELINE = {
    # measured Wave 384, live Chromium 390x844, post-fix
    "qwen4-3toad-mtp-cache-agent914.html": 5,
    "rdna4-moe-speculative-inference-failover.html": 2,
    "realtime-multimodal-agent-chat-and-fleet-orchestration.html": 2,
    "streaming-voice-vision-taint-a11y-verification.html": 3,
    "unified-kv-vulkan-inference-recovery.html": 1,
    "zero-flicker-viseme-motion-graph-avatar.html": 2,
}


@pytest.mark.parametrize("name", sorted(BASELINE))
def test_l1_tables_focusable_and_page_fits_mobile(live, name):
    ctx = live.new_context(viewport=VIEWPORT)
    page = ctx.new_page()
    try:
        r = _measure(page, CS_DIR / name)
        assert r["pageScrollWidth"] <= MOBILE_W, f"{name}: page overflows at 390px ({r['pageScrollWidth']})"
        tws = r["tws"]
        assert len(tws) == BASELINE[name], f"{name}: {len(tws)} wrappers, baseline {BASELINE[name]}"
        for i, t in enumerate(tws):
            assert t["tabIndex"] == 0, f"{name} wrapper {i}: not tabbable (tabIndex={t['tabIndex']})"
            assert t["focused"], f"{name} wrapper {i}: focus() did not land"
            assert t["overflowX"] == "auto", f"{name} wrapper {i}: overflow-x={t['overflowX']}"
        scrollable = [t for t in tws if t["scrollable"]]
        # W416 UPDATE: dropped the "at least one wrapper must overflow" pin.
        # Since 2e839dbe/W404 gave .tw `max-width: min(560px, 100%)`, well-built
        # narrow tables FIT 390px, so overflow-by-design is zero — measured live
        # 2026-12-30: 5/6 pages report 0 overflowing wrappers (realtime: 1).
        # The pin asserted the mobile bug we fixed. The real law remains: page
        # fits 390px, every wrapper is a tabbable auto-overflow scrollport, and
        # any wrapper that DOES overflow scrolls programmatically.
        for t in scrollable:
            assert t["canScroll"], "overflowing wrapper refuses programmatic scroll"
    finally:
        ctx.close()


@pytest.mark.parametrize("name", sorted(BASELINE))
def test_l2_exec_summary_renders_on_mobile(live, name):
    ctx = live.new_context(viewport=VIEWPORT)
    page = ctx.new_page()
    try:
        r = _measure(page, CS_DIR / name)
        assert r["exec"] and r["exec"]["visible"], f"{name}: exec-summary not rendered/visible at 390px"
    finally:
        ctx.close()
