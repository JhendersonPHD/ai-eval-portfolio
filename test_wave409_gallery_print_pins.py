"""Wave-409 pins: print-safe @media layout on the H3 social gallery.

The screen page keeps its dark palette; printing must switch to a light,
page-break-safe layout where every card prints its own absolute URL and the
screen-only chrome (play button, kbd hint, skip link) disappears. These pins
fail if either direction regresses (dark-on-print, light-on-screen, missing
URL, LAN leak).
"""
import importlib.util
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BUILDER_PATH = ROOT / "scripts" / "build_h3_social_gallery.py"
LIVE_PATH = ROOT / "site" / "h3-social-gallery.html"
BASE = "https://jonathonhendersonphd.com"


def _load_builder():
    spec = importlib.util.spec_from_file_location(
        "h3_social_gallery_w409", BUILDER_PATH
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


B = _load_builder()

# W243 (30aa5b8) made build_html raise on a playable slug missing a pinned
# uploadDate — the production VideoObject law, untouched for the 10 real clips.
# This W409 fixture (849edf7) predates that law; register its synthetic clip so
# collection succeeds without weakening the production check.
B.UPLOAD_DATES.setdefault("beta_clip", "2026-12-23T12:00:00-08:00")

# One poster-only render (above the 3 MiB gate) and one playable render, so
# both card branches and both URL extensions are exercised.
FIXTURE = [
    {
        "slug": "alpha_clip",
        "title": "Alpha Clip",
        "duration_s": 12.25,
        "mp4_bytes": 4 * 1024 * 1024,
        "mp4_src": "",
    },
    {
        "slug": "beta_clip",
        "title": "Beta Clip",
        "duration_s": 8.0,
        "mp4_bytes": 2 * 1024 * 1024,
        "mp4_src": "beta_clip.mp4",
    },
]

HTML = B.build_html(FIXTURE)
STYLE = HTML.split("<style>")[1].split("</style>")[0]
SCREEN, PRINT = STYLE.split("@media print", 1)
LIVE = LIVE_PATH.read_text(encoding="utf-8")


def test_p1_dark_screen_light_print_parity():
    """Screen keeps the dark palette; print flips to light."""
    assert "color-scheme: dark" in SCREEN
    assert "background: #0b1120" in SCREEN
    assert "color-scheme: light" in PRINT
    assert "background: #fff" in PRINT


def test_p2_print_page_laws():
    """Print layout: single column, no card splitting, exact color adjust."""
    assert "grid-template-columns: 1fr" in PRINT
    assert re.search(
        r"\.sg-card\s*\{[^}]*break-inside:\s*avoid[^}]*"
        r"page-break-inside:\s*avoid[^}]*\}",
        PRINT,
    ), "print .sg-card rule must carry BOTH break-inside spellings"
    assert "print-color-adjust: exact" in PRINT
    assert "-webkit-print-color-adjust: exact" in PRINT


def test_p3_print_url_visibility_swaps():
    """URL line hidden on screen, block on paper."""
    assert ".sg-print-url { display: none; }" in SCREEN
    assert re.search(r"\.sg-print-url\s*\{[^}]*display:\s*block", PRINT)


def test_p4_every_card_prints_its_own_absolute_url():
    urls = re.findall(r'<p class="sg-print-url">([^<]+)</p>', HTML)
    assert urls == [
        f"{BASE}/media/social/alpha_clip.webp",
        f"{BASE}/media/social/beta_clip.mp4",
    ]


def test_p5_air_gap_holds():
    """Only the canonical host, no LAN IPs, print URLs follow the media law."""
    hosts = set(re.findall(r'(?:href|src)="https?://([^/"]+)', HTML))
    assert hosts == {"jonathonhendersonphd.com"}
    assert "192.168." not in HTML
    for u in re.findall(r'<p class="sg-print-url">([^<]+)</p>', HTML):
        assert re.fullmatch(
            r"https://jonathonhendersonphd\.com/media/social/[a-z0-9_]+\.(?:mp4|webp)",
            u,
        )


def test_p6_live_page_synced_and_deterministic():
    """The shipped page carries the print block and the builder is deterministic."""
    assert "@media print" in LIVE
    assert LIVE.count('<p class="sg-print-url">') >= 1
    clips = B.discover()
    assert B.build_html(clips) == B.build_html(clips)
    for c in clips:
        assert c["slug"] in LIVE, c["slug"]


def test_p7_print_hides_screen_chrome():
    assert re.search(r"\.sg-play[^}]*display:\s*none", PRINT)