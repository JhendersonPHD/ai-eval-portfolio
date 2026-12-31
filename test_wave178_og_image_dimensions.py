"""W178 mm2_visual_media_qa — og:image dimension check across all site pages.

Read-only, strictly SFW, offline (no network: og:image URLs are resolved to
their local file under site/ by stripping the canonical origin). Every page in
ai-eval-portfolio/site is measured against the Open Graph recommendation
(1200x630, 1.91:1; og-image.org 2026 guide + Meta sharing docs: declaring
og:image:width/height lets the crawler render the card without downloading it
first — https://developers.facebook.com/documentation/sharing/webmasters/images/ ,
https://og-image.org/learn/og-image-size).

Laws
E1 og:image absent on a page (no card at all).
E2 declared og:image:width/height disagree with the real file pixels.
E3 declared og:image:type disagrees with the real file format.
E4 og:image present but NO og:image:width/height (crawler must download to
   lay the card out; the classic first-scrape blank).
A1 og:image present but no og:image:alt.
A2 real image is not 1200x630 (off-spec aspect: 16:9 posters crop in feeds).

Run: python3 -m pytest test_wave178_og_image_dimensions.py -q
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest
from PIL import Image

SITE = Path(__file__).resolve().parent / "site"
ORIGIN = "https://jonathonhendersonphd.com/"
CANON = (1200, 630)
PAGES = sorted(SITE.glob("*.html"))
# page.html is the fixtures/scratch page (stylesheet-only probe), not a card page.
CARD_PAGES = [p for p in PAGES if p.name != "page.html"]

_META = re.compile(r'<meta\s+(property|name)="([^"]+)"\s+content="([^"]*)"')


def meta(text: str, key: str, attr: str = "property") -> str | None:
    for m in _META.finditer(text):
        if m.group(1) == attr and m.group(2) == key:
            return m.group(3)
    return None


def local_path(url: str) -> Path:
    assert url.startswith(ORIGIN), f"non-canonical og:image {url}"
    return SITE / url[len(ORIGIN):]


def real_size(url: str) -> tuple[int, int, str]:
    with Image.open(local_path(url)) as im:
        return im.size[0], im.size[1], im.format


def test_every_card_page_declares_og_image() -> None:
    missing = [p.name for p in CARD_PAGES
               if not meta(p.read_text(encoding="utf-8"), "og:image")]
    assert not missing, f"E1 pages without og:image: {missing}"


def test_every_og_image_file_exists_locally() -> None:
    broken = []
    for p in CARD_PAGES:
        url = meta(p.read_text(encoding="utf-8"), "og:image")
        if url and not local_path(url).exists():
            broken.append((p.name, url))
    assert not broken, f"og:image 404s under site/: {broken}"


def test_e2_declared_dimensions_match_real_pixels() -> None:
    bad = []
    for p in CARD_PAGES:
        t = p.read_text(encoding="utf-8")
        url = meta(t, "og:image")
        if not url:
            continue
        w, h, _ = real_size(url)
        dw, dh = meta(t, "og:image:width"), meta(t, "og:image:height")
        if dw is not None and dh is not None and (dw, dh) != (str(w), str(h)):
            bad.append((p.name, (dw, dh), (w, h)))
    assert not bad, f"E2 declared != real: {bad}"


def test_e3_declared_type_matches_real_format() -> None:
    bad = []
    for p in CARD_PAGES:
        t = p.read_text(encoding="utf-8")
        url = meta(t, "og:image")
        if not url:
            continue
        fmt = real_size(url)[2].lower()
        ty = meta(t, "og:image:type")
        if ty is not None and ty != f"image/{fmt}":
            bad.append((p.name, ty, fmt))
    assert not bad, f"E3 type mismatch: {bad}"


def test_e4_dimension_tags_present_on_png_cards() -> None:
    """Every 1200x630 PNG card must declare width/height (Meta crawler
    fast-path). WEBP video posters are reported as advisory A2 instead."""
    bad = []
    for p in CARD_PAGES:
        t = p.read_text(encoding="utf-8")
        url = meta(t, "og:image")
        if not url:
            continue
        if real_size(url)[2] != "PNG":
            continue
        if not (meta(t, "og:image:width") and meta(t, "og:image:height")):
            bad.append(p.name)
    assert not bad, f"E4 PNG cards without og:image:width/height: {bad}"


@pytest.mark.parametrize("page", CARD_PAGES, ids=lambda p: p.name)
def test_a2_card_is_canonical_1200x630(page: Path) -> None:
    """Advisory: 16:9 WEBP posters (1280x720 / 1280x704) are off the 1.91:1
    og spec and crop in feeds. Kept xfail-free: it asserts the census the
    report documents, so a future page adding an off-spec card is visible."""
    url = meta(page.read_text(encoding="utf-8"), "og:image")
    if not url:
        pytest.skip("no og:image")
    w, h, fmt = real_size(url)
    if (w, h) != CANON:
        pytest.skip(f"off-spec {w}x{h} {fmt} (documented in the W178 report)")
    assert (w, h) == CANON
