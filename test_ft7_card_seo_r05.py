import pytest

from ft7_card_seo_r05 import (
    CardSeoError, build_cases, build_meta, render_markdown, render_meta_tags,
    slugify_title, validate_slug,
)

GOOD_DESC = "x" * 130  # inside 120-160 bounds


def test_slugify_and_validate():
    assert slugify_title("Café Latency: Fixing P95!") == "cafe-latency-fixing-p95"
    assert validate_slug("eval-latency-p95") == []
    codes = [i["code"] for i in validate_slug("Bad_Slug--x")]
    assert codes == ["uppercase", "underscore", "double_hyphen", "invalid_char"]
    assert validate_slug("ab")[0]["code"] == "too_short"
    with pytest.raises(CardSeoError):
        slugify_title("!!!")
    with pytest.raises(CardSeoError):
        slugify_title("")


def test_build_meta_good_and_derived_slug():
    report = build_meta({"title": "Fixing Eval Latency P95",
                         "description": GOOD_DESC},
                        base_url="https://example.com/cases/")
    assert report["ok"] is True
    assert report["meta"]["slug"] == "fixing-eval-latency-p95"
    assert report["meta"]["canonical_url"] == \
        "https://example.com/cases/fixing-eval-latency-p95"
    assert report["meta"]["og_type"] == "article"
    tags = render_meta_tags(report["meta"])
    assert "<title>Fixing Eval Latency P95</title>" in tags
    assert 'rel="canonical" href="https://example.com/cases/fixing-eval-latency-p95"' in tags


def test_build_meta_flags_bounds_and_airgap():
    report = build_meta({"title": "Short", "description": "too short",
                         "slug": "Bad Slug"})
    codes = [i["code"] for i in report["issues"]]
    assert "title_too_short" in codes and "description_too_short" in codes
    assert "uppercase" in codes and "invalid_char" in codes
    assert report["ok"] is False
    air = build_meta({"title": "GlassThorn Eval Case Study Here",
                      "description": GOOD_DESC, "slug": "ok-slug"})
    assert any(i["code"] == "air_gap" for i in air["issues"])
    with pytest.raises(CardSeoError):
        build_meta({"title": "Valid Title Here", "description": GOOD_DESC},
                   base_url="http://example.com")


def test_batch_and_markdown():
    batch = build_cases([
        {"id": "good", "title": "Fixing Eval Latency P95",
         "description": GOOD_DESC},
        {"id": "bad", "title": "Short", "description": "x"},
    ])
    assert batch["total"] == 2 and batch["ok"] is False
    assert batch["cases"][0]["id"] == "good"
    assert "FAIL" in render_markdown(batch)
    assert "PASS" in render_markdown(build_meta(
        {"title": "Fixing Eval Latency P95", "description": GOOD_DESC}))
