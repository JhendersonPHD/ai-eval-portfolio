import json

import pytest

from ft7_r0930z_jsonld_article_bld import (
    ArticleLdError, build_article, build_articles, normalize_date,
    render_markdown, to_json_ld_script,
)


def test_build_article_minimal_and_defaults():
    node = build_article("Eval case study", date_published="2027-01-02")
    assert node["@type"] == "TechArticle"
    assert node["datePublished"] == "2027-01-02T00:00:00Z"
    assert node["dateModified"] == node["datePublished"]
    assert node["inLanguage"] == "en"
    assert "timeRequired" not in node and "author" not in node


def test_build_article_full():
    node = build_article(
        "RAG faithfulness eval", date_published="2027-01-02T10:00:00+02:00",
        date_modified="2027-01-03", description="Grounded metrics.",
        author="private_brand", publisher={"name": "private_brand",
                                           "@type": "Organization"},
        url="https://example.com/case", image="https://example.com/poster.png",
        article_section="case-studies", keywords=["rag", "faithfulness"],
        reading_minutes=2.5, word_count=1200)
    assert node["datePublished"] == "2027-01-02T08:00:00Z"  # UTC-normalized
    assert node["author"] == {"@type": "Person", "name": "private_brand"}
    assert node["publisher"]["@type"] == "Organization"
    assert node["mainEntityOfPage"] == {"@type": "WebPage",
                                        "@id": "https://example.com/case"}
    assert node["timeRequired"] == "PT2M30S"
    assert node["wordCount"] == 1200
    assert node["keywords"] == ["rag", "faithfulness"]


def test_validation_errors():
    with pytest.raises(ArticleLdError):
        build_article("x" * 111, date_published="2027-01-02")
    with pytest.raises(ArticleLdError):
        build_article("ok", date_published="not-a-date")
    with pytest.raises(ArticleLdError):
        build_article("ok", date_published="2027-01-02", url="http://example.com/x")
    with pytest.raises(ArticleLdError):
        build_article("ok", date_published="2027-01-02", reading_minutes=0)
    with pytest.raises(ArticleLdError):
        build_article("ok", date_published="2027-01-02", word_count=-1)
    with pytest.raises(ArticleLdError):
        build_article("GlassThorn study", date_published="2027-01-02")
    with pytest.raises(ArticleLdError):
        build_articles([])


def test_script_render_and_batch():
    nodes = build_articles([{"headline": "One", "date_published": "2027-01-02"},
                            {"headline": "Two", "date_published": "2027-01-03"}])
    script = to_json_ld_script(nodes)
    assert script.startswith('<script type="application/ld+json">')
    assert json.loads(script.split("\n", 1)[1].rsplit("\n", 1)[0]) == nodes
    assert "One" in render_markdown(nodes)
    assert normalize_date("2027-01-02") == "2027-01-02T00:00:00Z"
