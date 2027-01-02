import pytest

from ft7_hero_lcp_hint import (
    build_preload_link,
    check_html,
    extract_images,
    render_markdown,
)

GOOD = """<html><head>
<link rel="preload" as="image" href="https://example.com/hero.webp" fetchpriority="high">
</head><body>
<header><img src="https://example.com/hero.webp" alt="Hero" width="1280" height="720" fetchpriority="high"></header>
<img src="https://example.com/below.webp" alt="Below" width="800" height="450" loading="lazy">
</body></html>"""


def test_good_hero_passes():
    report = check_html(GOOD)
    assert report["ok"] and report["issues"] == []
    assert report["hero_count"] == 1 and report["total_images"] == 2


def test_lazy_hero_and_missing_preload_flagged():
    bad = GOOD.replace('fetchpriority="high"></header>', 'loading="lazy"></header>')
    bad = bad.replace('<link rel="preload" as="image" href="https://example.com/hero.webp" fetchpriority="high">', "")
    codes = {i["code"] for i in check_html(bad)["issues"]}
    assert {"lazy_hero", "missing_fetchpriority", "missing_preload"} <= codes


def test_first_image_is_hero_even_without_markers():
    html = '<img src="https://example.com/first.webp" alt="x" width="1" height="1">'
    codes = {i["code"] for i in check_html(html)["issues"]}
    assert "missing_fetchpriority" in codes and "missing_preload" in codes


def test_below_fold_not_lazy_is_warning_only():
    html = ('<img src="https://example.com/hero.webp" alt="Hero" width="1280" height="720" fetchpriority="high">'
            '<img src="https://example.com/below.webp" alt="Below" width="800" height="450">')
    report = check_html(html, require_preload=False)
    assert report["ok"]  # only a warning
    assert any(i["code"] == "not_lazy" and i["severity"] == "warning" for i in report["issues"])


def test_preload_link_builder_and_extraction():
    assert build_preload_link("https://example.com/h.webp") == (
        '<link rel="preload" as="image" href="https://example.com/h.webp" fetchpriority="high">')
    parsed = extract_images(GOOD)
    assert len(parsed["images"]) == 2 and len(parsed["preloads"]) == 1
    assert "PASS" in render_markdown(check_html(GOOD))
    with pytest.raises(ValueError):
        build_preload_link("")
