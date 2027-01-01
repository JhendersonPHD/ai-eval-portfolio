import pytest

from hero_preload_plan import (
    HeroError,
    build_preload_plan,
    extract_hero_candidates,
    render_preload_links,
    select_lcp_candidate,
    validate_candidate,
)

CANDIDATES = [
    {"url": "media/hero.jpg", "width": 1280, "bytes": 900_000},
    {"url": "media/hero.webp", "width": 1280, "bytes": 180_000},
    {"url": "media/hero-small.webp", "width": 640, "bytes": 40_000},
]


def test_select_prefers_hero_flag_then_webp():
    assert select_lcp_candidate(CANDIDATES)["url"] == "media/hero.webp"
    flagged = [{"url": "media/flagged.jpg", "is_hero": True},
               {"url": "media/hero.webp", "width": 1280, "bytes": 180_000}]
    assert select_lcp_candidate(flagged)["url"] == "media/flagged.jpg"


def test_max_bytes_budget():
    assert select_lcp_candidate(CANDIDATES, max_bytes=100_000)["url"] == \
        "media/hero-small.webp"
    # All over budget: highest score wins instead of failing.
    assert select_lcp_candidate(CANDIDATES, max_bytes=10)["url"] == \
        "media/hero.webp"


def test_build_plan_with_variants_and_render():
    plan = build_preload_plan([
        {"url": "media/hero.webp", "width": 1280, "bytes": 180_000,
         "variants": [{"url": "media/hero-640.webp", "width": 640},
                      {"url": "media/hero-1280.webp", "width": 1280}]},
    ])
    assert plan["warnings"] == []
    assert plan["descriptors"][0]["imagesrcset"] == \
        "media/hero-640.webp 640w, media/hero-1280.webp 1280w"
    rendered = render_preload_links(plan)
    assert 'rel="preload" as="image" fetchpriority="high"' in rendered
    assert 'imagesizes="(max-width: 768px) 100vw, 1280px"' in rendered


def test_build_plan_warnings_and_validation():
    plan = build_preload_plan([{"url": "media/hero.jpg", "bytes": 900_000}])
    assert plan["warnings"] == ["hero poster over 300 KiB budget",
                                "hero poster is not .webp"]
    assert "imagesrcset" not in plan["descriptors"][0]
    with pytest.raises(HeroError):
        validate_candidate({"url": "media/hero.gif"})
    with pytest.raises(HeroError):
        validate_candidate({"url": "data:image/webp;base64,AAAA"})
    with pytest.raises(HeroError):
        select_lcp_candidate([])


def test_extract_hero_candidates_from_html():
    found = extract_hero_candidates(
        '<video poster="media/v-30s.webp" preload="none"></video>'
        '<img src="media/hero.webp" fetchpriority="high">'
        '<img src="media/lazy.webp" loading="lazy">')
    assert [c["url"] for c in found] == [
        "media/v-30s.webp", "media/hero.webp", "media/lazy.webp"]
    assert found[0]["is_hero"] is True and found[1]["is_hero"] is True
    assert found[2]["is_hero"] is False
