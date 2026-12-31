"""W383 mm2 — index.html critical-asset fetch policy + zero-CLS invariants.

Wave 383 audit (live Chromium 149, 1366x768) measured: CLS is already 0 and
the LCP element is the H1 text, NOT an image. Two defects were fixed in
site/index.html and are pinned here so they cannot regress:

  1. The FIRST content <img> (reward_hacking_vs_verifier_tier.svg, ~51 KB)
     carried fetchpriority="high" with no loading attr while sitting at
     y=10260 — thirteen viewports below the fold (W376 f1d7924 placed it).
     Because the LCP is text, high priority only stole bandwidth; the tag
     must now be loading="lazy" with NO fetchpriority.
  2. Fourteen <video> embeds carried loading="lazy" decoding="async".
     Neither attribute is valid on <video> (HTML spec: loading is
     img/iframe-only, decoding is img-only) and they are no-ops — measured:
     all 15 webp posters still fetched at zero scroll. The invalid attrs are
     removed; the REAL poster-deferral fix (data-poster + IntersectionObserver
     in video-shell.js, plus the w381 poster= contract) is wave-384 next_wave
     item 1, so the poster-fetch census below pins TODAY'S honest count
     (15 on first load), not a wish.

Static pins run on the shipped HTML; live pins use Playwright with the same
skip-if-unavailable fixture pattern as test_w382mm2_card_motion_focus.py.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
INDEX = SITE / "index.html"
HTML = INDEX.read_text(encoding="utf-8")

FIRST_CHART_SRC = (
    "media/charts/coding-rl-eval/charts/reward_hacking_vs_verifier_tier.svg"
)

_TAG_RE = re.compile(r"<(img|video)\b([^>]*)>", re.I)


def _tags(tag: str) -> list[tuple[int, dict[str, str]]]:
    out = []
    for m in _TAG_RE.finditer(HTML):
        if m.group(1).lower() != tag:
            continue
        attrs = {}
        for a in re.finditer(r"([\w:.-]+)(?:\s*=\s*(?:\"([^\"]*)\"|'([^']*)'|([^\s>]+)))?", m.group(2)):
            k = a.group(1).lower()
            attrs[k] = next((g for g in a.groups()[1:] if g is not None), "")
        out.append((HTML[: m.start()].count("\n") + 1, attrs))
    return out


def _imgs() -> list[tuple[int, dict[str, str]]]:
    return _tags("img")


def _videos() -> list[tuple[int, dict[str, str]]]:
    return _tags("video")


# ----------------------------------------------------------- static pins


def test_s1_first_content_img_is_lazy_not_fetchpriority_high():
    """The below-fold first chart img must defer, never scream for priority."""
    imgs = [a for _, a in _imgs() if a.get("src") and not a["src"].startswith("data:")]
    assert imgs, "no content <img> found in index.html"
    first = imgs[0]
    assert FIRST_CHART_SRC in first.get("src", ""), (
        f"expected {FIRST_CHART_SRC} to remain the first content img, got {first.get('src')}"
    )
    assert first.get("loading") == "lazy", "first content img lost loading=lazy"
    assert "fetchpriority" not in first, "fetchpriority reappeared on the first img"


def test_s2_every_content_img_declares_box_and_decoding():
    """width+height on every img is the zero-CLS contract (measured Wave 383)."""
    for line, a in _imgs():
        if a.get("src", "").startswith("data:"):
            continue  # vp-lb-img lightbox placeholder, inside <dialog>
        assert a.get("width") and a.get("height"), f"line {line}: img without width/height"
        assert a.get("decoding"), f"line {line}: img without decoding hint"


def test_s3_no_video_carries_invalid_img_only_attributes():
    """loading/decoding are not <video> attributes (HTML spec); they are
    no-ops that read as lazy posters while doing nothing."""
    vids = _videos()
    assert len(vids) == 15, f"expected 15 video embeds, found {len(vids)}"
    for line, a in vids:
        assert "loading" not in a, f"line {line}: invalid loading= on <video>"
        assert "decoding" not in a, f"line {line}: invalid decoding= on <video>"
        # the CLS box contract must survive the cleanup
        assert a.get("width") == "1280" and a.get("height") == "720", f"line {line}: box lost"
        assert "aspect-ratio:1280/720" in a.get("style", ""), f"line {line}: ratio lost"
        assert a.get("preload") == "none", f"line {line}: preload no longer none"
        assert a.get("poster"), f"line {line}: poster lost (w381 contract)"


def test_s4_no_first_party_img_left_eager_and_unprioritised_below_hero():
    """No content img may combine fetchpriority=high with a below-fold src;
    high priority is reserved for the true LCP, which here is text."""
    for line, a in _imgs():
        if (a.get("fetchpriority") or "").lower() == "high":
            pytest.fail(f"line {line}: fetchpriority=high on an index.html img (LCP is the H1 text)")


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
    pw.stop()


CLS_OBS = """() => {
  window.__cls = 0;
  new PerformanceObserver((list) => {
    for (const e of list.getEntries()) if (!e.hadRecentInput) window.__cls += e.value;
  }).observe({type: 'layout-shift', buffered: true});
  window.__lcp = [];
  new PerformanceObserver((list) => {
    for (const e of list.getEntries()) window.__lcp.push(
      {value: e.value, tag: e.element ? e.element.tagName.toLowerCase() : '?'});
  }).observe({type: 'largest-contentful-paint', buffered: true});
}"""

SCROLL_ALL = """async () => {
  const h = document.body.scrollHeight;
  for (let y = 0; y <= h; y += 600) { window.scrollTo(0, y);
    await new Promise(r => setTimeout(r, 60)); }
  window.scrollTo(0, 0);
}"""


def _fresh_page(br):
    ctx = br.new_context(viewport={"width": 1366, "height": 768})
    page = ctx.new_page()
    page.goto(INDEX.resolve().as_uri(), wait_until="load")
    page.evaluate(CLS_OBS)
    page.wait_for_timeout(800)
    return ctx, page


def test_l1_zero_cls_across_full_scroll(live):
    """Measurable contract: scrolling the whole home page shifts nothing
    (every media box is pre-sized)."""
    ctx, page = _fresh_page(live)
    try:
        page.evaluate(SCROLL_ALL)
        page.wait_for_timeout(700)
        cls = page.evaluate("() => window.__cls")
        assert cls == pytest.approx(0.0, abs=0.001), f"CLS after full scroll = {cls}"
    finally:
        ctx.close()


def test_l2_lcp_is_text_not_an_image(live):
    """The first paint's largest element must be the hero text; if a chart
    ever becomes the LCP, the lazy policy above must be revisited."""
    ctx, page = _fresh_page(live)
    try:
        tags = page.evaluate("() => window.__lcp.map(e => e.tag)")
        assert tags, "no LCP entries recorded"
        assert "img" not in tags, f"an <img> entered the LCP census: {tags}"
        assert tags[-1] in ("h1", "span", "p", "div", "a", "h2", "strong"), tags
    finally:
        ctx.close()


@pytest.fixture(scope="module")
def http_origin():
    """file:// origins record no resource-timing entries (measured: 0 webp
    rows), so the fetch census runs against a loopback http.server."""
    import http.server
    import threading

    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):  # silence stderr spam
            pass

    def handler(*a, **k):
        return Quiet(*a, directory=str(SITE), **k)

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    yield f"http://127.0.0.1:{srv.server_address[1]}/index.html"
    srv.shutdown()


def test_l3_first_load_media_webp_census_is_honest(live, http_origin):
    """Wave 383 floor: posters still fetch eagerly (invalid lazy was a no-op;
    real deferral = IO fix, wave-384 next_wave 1). This pins the CURRENT count
    so the IO wave can only ever LOWER it, never raise it."""
    ctx = live.new_context(viewport={"width": 1366, "height": 768})
    page = ctx.new_page()
    try:
        page.goto(http_origin, wait_until="load")
        page.wait_for_timeout(1500)
        n = page.evaluate(
            "() => performance.getEntriesByType('resource')"
            ".filter(e => e.name.includes('/media/') && e.name.endsWith('.webp')).length"
        )
        assert n <= 16, f"first-load webp media fetches = {n} (floor was 15 posters + 1 skeleton probe)"
        assert n >= 1, "posters must still be present (skeleton contract)"
    finally:
        ctx.close()
