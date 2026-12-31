"""W1585: three lab pages — <90KB, zero external CDNs, clean heading outline, skip link."""
import re
from pathlib import Path

SITE = Path(__file__).resolve().parents[1] / "site"
PAGES = ["llm-serving-roofline-lab.html", "agent-eval-forensics-lab.html", "eval-tier-cards.html"]
OWN = "jonathonhendersonphd.com"


def _text(name: str) -> str:
    return (SITE / name).read_text(encoding="utf-8")


def test_all_pages_under_90kb():
    for name in PAGES:
        size = (SITE / name).stat().st_size
        assert size < 90 * 1024, f"{name}: {size} bytes >= 90KB"


def test_no_external_cdn_assets():
    for name in PAGES:
        text = _text(name)
        for attr in ("src", "href"):
            for url in re.findall(rf'{attr}="https?://([^"/]+)', text):
                assert url == OWN, f"{name}: external {attr} host {url!r} (canonical/og only)"
        assert "cdn." not in text.lower(), f"{name}: CDN host present"


def test_single_h1_and_no_heading_skips():
    for name in PAGES:
        levels = [int(n) for n in re.findall(r"<h([1-6])", _text(name))]
        assert levels.count(1) == 1, f"{name}: h1 count {levels.count(1)}"
        assert levels[0] == 1, f"{name}: first heading is h{levels[0]}"
        for prev, cur in zip(levels, levels[1:]):
            assert cur <= prev + 1, f"{name}: heading jumps h{prev} -> h{cur}"


def test_skip_link_targets_focusable_main():
    for name in PAGES:
        text = _text(name)
        assert '<html lang="en"' in text, f"{name}: missing lang=en"
        m = re.search(r'<a class="[^"]*skip[^"]*" href="#([^"]+)">', text)
        assert m, f"{name}: no skip link"
        assert f'<main id="{m.group(1)}" tabindex="-1">' in text, (
            f"{name}: skip target #{m.group(1)} is not a focusable <main>")
