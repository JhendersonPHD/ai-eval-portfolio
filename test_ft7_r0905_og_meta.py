import pytest

from ft7_r0905_og_meta import (
    OgMetaError, build_meta_tags, canonical_url, render_meta_tags,
    truncate_text,
)

GOOD = dict(title="Eval demo & walkthrough",
            description="A short, safe description of the demo.",
            canonical_url_value="https://EXAMPLE.com:443/demo/?q=1#top")


def test_truncate_word_boundary_and_cap():
    long_desc = "word " * 50  # 250 chars
    out = truncate_text(long_desc, 160)
    assert len(out) <= 160 and out.endswith("…")
    assert not out.endswith(" …") and "  " not in out
    assert truncate_text("short text", 160) == "short text"
    assert len(truncate_text("x" * 100, 60)) <= 60


def test_build_and_render_escaped():
    tags = build_meta_tags(**GOOD, image_url="https://example.com/og.png",
                           image_width=1200, image_height=630)
    assert tags["canonical"] == "https://example.com/demo/"
    assert tags["og:url"] == tags["canonical"]
    assert tags["twitter:card"] == "summary_large_image"
    assert tags["og:image:width"] == "1200"
    rendered = render_meta_tags(tags)
    assert "<title>Eval demo &amp; walkthrough</title>" in rendered
    assert 'property="og:image:width" content="1200"' in rendered
    assert 'rel="canonical" href="https://example.com/demo/"' in rendered
    no_image = build_meta_tags(**GOOD)
    assert no_image["twitter:card"] == "summary"
    assert "og:image" not in no_image


def test_description_truncated_to_160():
    tags = build_meta_tags(title="T", description="word " * 50,
                           canonical_url_value="https://example.com/")
    assert len(tags["og:description"]) <= 160
    assert tags["og:description"].endswith("…")
    assert tags["description"] == tags["og:description"]


def test_validation_errors():
    with pytest.raises(OgMetaError):
        build_meta_tags(title="T", description="D",
                        canonical_url_value="http://example.com/")
    with pytest.raises(OgMetaError):
        build_meta_tags(title="GlassThorn", description="D",
                        canonical_url_value="https://example.com/")
    with pytest.raises(OgMetaError):
        build_meta_tags(**{**GOOD, "type": "book"})
    with pytest.raises(OgMetaError):
        build_meta_tags(**{**GOOD, "image_url": "https://example.com/og.txt"})
    with pytest.raises(OgMetaError):
        build_meta_tags(**{**GOOD, "image_url": "https://example.com/og.png",
                           "image_width": 1200})  # height missing
    assert canonical_url("https://example.com:443/a") == "https://example.com/a"
