"""Wave 401 pins — walkthrough hook parity (VideoObject/preload/poster, 8 surfaces).

Covers scripts/check_walkthrough_hook_parity.py:
  1. the real repo passes all four laws across all 8 hook surfaces;
  2. a fixture page missing player + VideoObject is repaired by --inject
     (preload=none + PT12S VideoObject with BASE thumbnailUrl/contentUrl)
     and the repair is idempotent;
  3. a wrong duration (PT30S) is caught as videoobject_duration.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCRIPTS = REPO / "scripts"
sys.path.insert(0, str(SCRIPTS))

import check_walkthrough_hook_parity as parity  # noqa: E402

HOOK_ENTRY = {
    "slug": "cua-ruler-bench-hook-12s",
    "title": "cua-ruler-bench",
    "eyebrow": "Open-source CUA grounding bench",
    "mp4": "cua-ruler-bench-hook-12s.mp4",
    "mp4_bytes": 1,
    "poster": "cua-ruler-bench-hook-12s.webp",
    "poster_bytes": 1,
    "duration_s": 12.0,
    "width": 1280,
    "height": 720,
    "deep_dive": "../coordinate-ruler-perceptual-gate.html",
    "gates": {"h264": True},
}

PAGE_TEMPLATE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>t</title>
<script type="application/ld+json">
{
  "@context": "https://schema.org",
  "@graph": [
    {"@type": "SoftwareApplication", "name": "t"}
  ]
}
</script></head>
<body>
<section class="x"><h1>t</h1></section>
</body></html>
"""


def _fixture_site(tmp_path: Path, page_text: str | None = None) -> Path:
    root = tmp_path / "site"
    hooks_dir = root / "media" / "hooks"
    hooks_dir.mkdir(parents=True)
    (hooks_dir / HOOK_ENTRY["mp4"]).write_bytes(b"\x00")
    (hooks_dir / HOOK_ENTRY["poster"]).write_bytes(b"\x00")
    (hooks_dir / "hooks.json").write_text(json.dumps([HOOK_ENTRY]))
    (root / "cua-ruler-bench-walkthrough.html").write_text(
        page_text if page_text is not None else PAGE_TEMPLATE)
    return root


def test_real_repo_eight_surfaces_zero_violations() -> None:
    assert len(parity.PAGE_MAP) == 8
    violations = parity.check_site(REPO / "site")
    assert violations == [], violations


def test_fixture_inject_repairs_and_is_idempotent(tmp_path) -> None:
    root = _fixture_site(tmp_path)
    kinds = {v["kind"] for v in parity.check_site(root)}
    assert kinds == {"video_missing_or_preload", "videoobject_missing"}

    # Three repairs now: the W401 inject shipped the player + VideoObject but
    # never the hook12.css link, so an injected page rendered its .hk12-v at
    # the literal 1280px attribute width (216px overflow @1280, 961px @375).
    changes = parity.inject_site(root)
    assert len(changes) == 3, changes
    assert parity.check_site(root) == []

    page = (root / "cua-ruler-bench-walkthrough.html").read_text()
    assert 'preload="none"' in page
    assert 'class="hk12-v"' in page
    assert '<link rel="stylesheet" href="hook12.css">' in page
    assert "PT12S" in page
    assert ("https://jonathonhendersonphd.com/media/hooks/"
            "cua-ruler-bench-hook-12s.webp") in page

    # Idempotent: a second inject changes nothing.
    assert parity.inject_site(root) == []
    assert parity.check_site(root) == []


def test_fixture_player_without_css_link_flagged(tmp_path) -> None:
    """L5: an injected page whose hook12.css link was stripped is caught, and
    --inject restores exactly that link."""
    root = _fixture_site(tmp_path)
    parity.inject_site(root)
    p = root / "cua-ruler-bench-walkthrough.html"
    p.write_text(p.read_text().replace(
        '<link rel="stylesheet" href="hook12.css">', ""), encoding="utf-8")
    v = parity.check_site(root)
    assert {x["kind"] for x in v} == {"hook12_css_missing"}, v
    assert parity.inject_site(root) == [
        "cua-ruler-bench-walkthrough.html: added hook12.css stylesheet link"]
    assert parity.check_site(root) == []


def test_fixture_wrong_duration_flagged(tmp_path) -> None:
    bad = PAGE_TEMPLATE.replace(
        '{"@type": "SoftwareApplication", "name": "t"}',
        '{"@type": "SoftwareApplication", "name": "t"},\n'
        '    {"@type": "VideoObject", "name": "cua-ruler-bench 12s Social Hook",'
        ' "duration": "PT30S",'
        ' "thumbnailUrl": "https://jonathonhendersonphd.com/media/hooks/'
        'cua-ruler-bench-hook-12s.webp",'
        ' "contentUrl": "https://jonathonhendersonphd.com/media/hooks/'
        'cua-ruler-bench-hook-12s.mp4"}',
    )
    root = _fixture_site(tmp_path, page_text=bad)
    kinds = {v["kind"] for v in parity.check_site(root)}
    assert kinds == {"videoobject_duration", "video_missing_or_preload"}