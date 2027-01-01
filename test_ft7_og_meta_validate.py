import pytest

from ft7_og_meta_validate import (
    OgMetaError,
    normalize_meta,
    render_markdown,
    validate_file,
    validate_html,
    validate_meta,
)

GOOD = {
    "og:title": "Benchmark Delta Lab",
    "og:description": "Compare baseline and current benchmark runs with a reproducible delta table and chart.",
    "og:image": "assets/og/benchmark-delta-lab.png",
    "twitter:card": "summary_large_image",
    "og:type": "website",
    "og:url": "https://example.com/benchmark-delta-lab/",
}


def _codes(report):
    return {(i["code"], i["field"]) for i in report["issues"]}


def test_good_meta_passes_and_aliases_normalize():
    assert validate_meta(GOOD)["ok"] is True
    assert validate_meta(GOOD)["issues"] == []
    aliased = {"title": GOOD["og:title"], "description": GOOD["og:description"],
               "image": GOOD["og:image"], "card": GOOD["twitter:card"]}
    assert validate_meta(aliased)["ok"] is True
    assert normalize_meta({"OG_Title": " X "}) == {"og:title": "X"}
    with pytest.raises(OgMetaError):
        validate_meta({"og:title": 42})
    with pytest.raises(OgMetaError):
        validate_meta("not a dict")


def test_title_and_description_bounds():
    bad = dict(GOOD, **{"og:title": "x" * 101, "og:description": "short"})
    report = validate_meta(bad)
    assert ("too_long", "og:title") in _codes(report)
    assert ("too_short", "og:description") in _codes(report)
    assert report["ok"] is False
    assert validate_meta(dict(GOOD, **{"og:title": "TBD"}))["ok"] is False
    assert validate_meta(dict(GOOD, **{"og:title": "GlassThorn showcase"}))["ok"] is False
    missing = validate_meta({"twitter:card": "summary"})
    assert ("missing", "og:title") in _codes(missing)
    assert ("missing", "og:description") in _codes(missing)


def test_image_path_hygiene():
    for bad_image in ("/abs/og.png", "../up/og.png", "assets/OG.PNG",
                      "assets/my og.png", "assets\\og.png", "assets/og",
                      "http://example.com/og.png", "assets/og.png?v=1"):
        report = validate_meta(dict(GOOD, **{"og:image": bad_image}))
        assert ("bad_image_path", "og:image") in _codes(report), bad_image
    assert validate_meta(dict(GOOD, **{"og:image": "https://example.com/og/og.webp"}))["ok"] is True
    no_image = dict(GOOD)
    del no_image["og:image"]
    assert ("missing", "og:image") in _codes(validate_meta(no_image))
    assert validate_meta(dict(no_image, **{"twitter:card": "summary"}), require_image=False)["ok"] is True


def test_card_type_url_consistency():
    assert ("bad_card", "twitter:card") in _codes(validate_meta(dict(GOOD, **{"twitter:card": "large"})))
    assert ("bad_type", "og:type") in _codes(validate_meta(dict(GOOD, **{"og:type": "page"})))
    assert validate_meta(dict(GOOD, **{"og:type": "video.movie"}))["ok"] is True
    assert ("bad_url", "og:url") in _codes(validate_meta(dict(GOOD, **{"og:url": "/relative"})))
    large_no_image = dict(GOOD)
    del large_no_image["og:image"]
    assert ("missing", "og:image") in _codes(validate_meta(large_no_image, require_image=False))


def test_validate_html_and_file(tmp_path):
    html = ('<html><head>'
            '<meta property="og:title" content="Benchmark Delta Lab">'
            '<meta property="og:title" content="Duplicate">'
            '<meta property="og:description" content="Compare baseline and current benchmark runs with a reproducible delta table and chart.">'
            '<meta property="og:image" content="assets/og/benchmark-delta-lab.png">'
            '<meta name="twitter:card" content="summary_large_image">'
            '</head></html>')
    report = validate_html(html)
    assert report["ok"] is True
    assert ("duplicate", "og:title") in _codes(report)
    assert report["issues"][0]["severity"] == "warning"
    path = tmp_path / "page.html"
    path.write_text(html, encoding="utf-8")
    assert validate_file(path)["ok"] is True
    assert validate_html("<head></head>")["ok"] is False
    assert "# OG meta validation: OK" in render_markdown(report)
    assert "- [warning] duplicate" in render_markdown(report)
