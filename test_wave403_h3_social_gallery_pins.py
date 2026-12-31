"""Wave 403 (2026-12-24) — H3 social-hook gallery: count/badge/SEO/keyboard/responsive pins.

Laws (all derived from the render lane + disk at test time — nothing
hardcoded except the page contract):
  P1 Count parity: the gallery's cards are exactly the canonical render
     set in ../h3-clips/output (<slug>.mp4 + <slug>_poster.webp pairs,
     _social re-encodes excluded), and the playable/poster-only split
     matches the 3.00 MiB social-gate law recomputed from disk.
  P2 Badge law: every card's data-mib equals the on-disk MiB of its
     playable MP4 (w77 law: bytes from disk, never a manifest);
     data-playable="1" iff media/social/<slug>.mp4 exists under the
     gate; poster WebP exists for every card; data-duration equals the
     qa_summary duration_s when present.
  P3 SEO + registration: canonical/og meta, VideoObject JSON-LD graph
     count == playable count with contentUrl parity, sitemap.xml loc,
     and the h3-clip-showcase footer inbound link.
  P4 Keyboard: roving tabindex — exactly one tabbable card; ArrowRight
     moves focus and swaps tabindex exclusively; End jumps to the last
     card; Enter on a focused playable card navigates to its MP4; every
     request on load is file:// (zero CDN).
  P5 Responsive: 390px viewport renders one grid column; 1280px renders
     >= 2; duration/size badges are visible on cards.
"""
from __future__ import annotations

import importlib.util
import json
import re
from pathlib import Path

import pytest
sync_playwright = pytest.importorskip("playwright.sync_api").sync_playwright

REPO = Path(__file__).resolve().parent
SITE = REPO / "site"
PAGE = SITE / "h3-social-gallery.html"
MEDIA = SITE / "media" / "social"
BASE = "https://jonathonhendersonphd.com"

_spec = importlib.util.spec_from_file_location(
    "build_h3_social_gallery", REPO / "scripts" / "build_h3_social_gallery.py"
)
builder = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(builder)

PAGE_TEXT = PAGE.read_text(encoding="utf-8")
CARD_RE = re.compile(r'<article class="sg-card"[^>]*>')


def _cards():
    """Parse (attrs, block) for every card, in DOM order."""
    out = []
    parts = PAGE_TEXT.split('<article class="sg-card"')
    for chunk in parts[1:]:
        block = chunk.split("</article>")[0]
        head = chunk[: chunk.index(">") + 1]
        attrs = dict(re.findall(r'(data-[a-z]+|tabindex|id)="([^"]*)"', head))
        out.append((attrs, block))
    return out


def _lane_pairs():
    """Canonical render set recomputed from the lane, independently."""
    out_dir = builder.OUT_DIR
    pairs = []
    for poster in sorted(out_dir.glob("*_poster.webp")):
        slug = poster.name[: -len("_poster.webp")]
        if slug.endswith("_social"):
            continue
        mp4 = out_dir / f"{slug}.mp4"
        if mp4.is_file():
            pairs.append(slug)
    return pairs


def test_p1_count_parity():
    renders = builder.discover()
    lane = _lane_pairs()
    cards = _cards()
    assert [r["slug"] for r in renders] == lane
    assert [a["data-slug"] for a, _ in cards] == lane
    assert len(lane) >= 2  # sanity: the lane really shipped a set
    playable = [r for r in renders if r["mp4_src"]]
    n_play_html = sum(1 for a, _ in cards if a["data-playable"] == "1")
    assert n_play_html == len(playable)
    for r in renders:
        if r["mp4_src"]:
            assert r["mp4_src"].stat().st_size < builder.GATE_BYTES
        else:
            # poster-only: NO candidate under the gate exists
            assert r["plain_bytes"] >= builder.GATE_BYTES
            social = builder.OUT_DIR / f"{r['slug']}_social.mp4"
            assert not (social.is_file() and social.stat().st_size < builder.GATE_BYTES)


def test_p2_badge_law():
    renders = {r["slug"]: r for r in builder.discover()}
    for attrs, block in _cards():
        slug = attrs["data-slug"]
        r = renders[slug]
        # mib badge == disk bytes of the playable (or canonical) mp4
        disk_mib = f"{r['mp4_bytes'] / 1048576:.2f}"
        assert attrs["data-mib"] == disk_mib.split()[0]
        assert f'<span class="sg-badge sg-size">{disk_mib} MiB</span>' in block
        assert f'data-mib="{disk_mib.split()[0]}"' in PAGE_TEXT
        # poster exists on disk AND in the copied media dir
        assert (r["poster_src"]).is_file()
        assert (MEDIA / f"{slug}.webp").is_file()
        assert f'src="media/social/{slug}.webp"' in block
        if r["mp4_src"]:
            assert attrs["data-playable"] == "1"
            mp4 = MEDIA / f"{slug}.mp4"
            assert mp4.is_file() and mp4.stat().st_size < builder.GATE_BYTES
            assert f'href="media/social/{slug}.mp4"' in block
        else:
            assert attrs["data-playable"] == "0"
            assert "sg-play" not in block
        # duration parity with the qa summary (when the lane has one)
        if r["duration_s"] is not None:
            assert float(attrs["data-duration"]) == pytest.approx(r["duration_s"])
            assert f"{r['duration_s']:g}s" in block


def test_p3_seo_registration_jsonld():
    assert f'<link rel="canonical" href="{BASE}/h3-social-gallery.html">' in PAGE_TEXT
    for prop in ("og:title", "og:description", "og:url", "og:type"):
        assert f'<meta property="{prop}"' in PAGE_TEXT
    graphs = [
        json.loads(m)
        for m in re.findall(
            r'<script type="application/ld\+json">(.*?)</script>', PAGE_TEXT, re.S
        )
    ]
    vobjs = [n for g in graphs for n in ([g] if g.get("@type") == "VideoObject" else g.get("@graph", [])) if n.get("@type") == "VideoObject"]
    n_play = sum(1 for a, _ in _cards() if a["data-playable"] == "1")
    assert len(vobjs) == n_play
    play_slugs = {a["data-slug"] for a, _ in _cards() if a["data-playable"] == "1"}
    assert {v["contentUrl"].rsplit("/", 1)[-1][:-4] for v in vobjs} == play_slugs
    sitemap = (SITE / "sitemap.xml").read_text(encoding="utf-8")
    assert f"<loc>{BASE}/h3-social-gallery.html</loc>" in sitemap
    showcase = (SITE / "h3-clip-showcase.html").read_text(encoding="utf-8")
    assert 'href="h3-social-gallery.html"' in showcase


@pytest.fixture()
def page_and_requests():
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 900})
        reqs: list[str] = []
        page.on("request", lambda r: reqs.append(r.url))
        page.goto(PAGE.as_uri())
        yield page, reqs
        browser.close()


def test_p4_keyboard_roving(page_and_requests):
    page, reqs = page_and_requests
    assert reqs and all(u.startswith("file://") for u in reqs), "zero-CDN violated"
    tab0 = page.locator('.sg-card[tabindex="0"]')
    assert tab0.count() == 1
    cards = page.locator(".sg-card")
    n = cards.count()
    cards.nth(0).focus()
    page.keyboard.press("ArrowRight")
    assert page.evaluate("document.activeElement === document.querySelectorAll('.sg-card')[1]")
    assert cards.nth(1).get_attribute("tabindex") == "0"
    assert cards.nth(0).get_attribute("tabindex") == "-1"
    assert page.locator('.sg-card[tabindex="0"]').count() == 1
    page.keyboard.press("End")
    assert page.evaluate(
        "document.activeElement === document.querySelectorAll('.sg-card')[%d]" % (n - 1)
    )
    page.keyboard.press("Home")
    assert page.evaluate("document.activeElement === document.querySelectorAll('.sg-card')[0]")
    # Enter on the first (playable) card navigates to its MP4
    assert cards.nth(0).get_attribute("data-playable") == "1"
    page.keyboard.press("Enter")
    page.wait_for_url(re.compile(r".*\.mp4$"))
    assert page.url.endswith(".mp4")


def test_p5_responsive(page_and_requests):
    page, _ = page_and_requests
    cols = page.evaluate(
        "getComputedStyle(document.getElementById('sg-grid')).gridTemplateColumns.split(' ').length"
    )
    assert cols >= 2, f"1280px must render >=2 columns, got {cols}"
    page.set_viewport_size({"width": 390, "height": 844})
    cols390 = page.evaluate(
        "getComputedStyle(document.getElementById('sg-grid')).gridTemplateColumns.split(' ').length"
    )
    assert cols390 == 1, f"390px must render one column, got {cols390}"
    badge = page.locator(".sg-card").first.locator(".sg-dur")
    assert badge.is_visible()
    assert re.match(r"^\d+(\.\d+)?s$", badge.inner_text())
    size = page.locator(".sg-card").first.locator(".sg-size")
    assert size.is_visible()
    assert re.match(r"^\d+\.\d\d MiB$", size.inner_text())
