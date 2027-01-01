import json

import pytest

from breadcrumb_builder import (
    build_breadcrumbs,
    build_from_path,
    humanize_slug,
    normalize_base_url,
    render_html,
    to_json_ld,
    to_json_ld_script,
    validate_trail,
)


def test_build_from_path_relative_trail():
    trail = build_from_path("/case-studies/rag-faithfulness-lab?ref=x#top")
    assert trail == [
        {"name": "Home", "url": "/", "position": 1, "is_current": False},
        {"name": "Case Studies", "url": "/case-studies",
         "position": 2, "is_current": False},
        {"name": "RAG Faithfulness Lab", "url": None,
         "position": 3, "is_current": True},
    ]
    assert validate_trail(trail) == []


def test_build_with_base_url_and_label_override():
    trail = build_breadcrumbs(
        ["case-studies", "cs-26"],
        base_url="https://example.com/docs/",
        labels={"cs-26": "Realtime Multimodal Agent Chat"},
    )
    assert trail[0]["url"] == "https://example.com/docs/"
    assert trail[1]["url"] == "https://example.com/docs/case-studies"
    assert trail[2]["name"] == "Realtime Multimodal Agent Chat"
    assert trail[2]["url"] is None and trail[2]["is_current"] is True


def test_index_segments_and_root():
    trail = build_from_path("/case-studies/index.html")
    assert [t["name"] for t in trail] == ["Home", "Case Studies"]
    assert trail[-1]["is_current"] is True
    root = build_from_path("/")
    assert root == [{"name": "Home", "url": None, "position": 1,
                     "is_current": True}]


def test_dict_segments_and_no_home():
    trail = build_breadcrumbs(
        [{"slug": "case-studies"}, {"name": "My Study"}],
        include_home=False)
    assert [t["name"] for t in trail] == ["Case Studies", "My Study"]
    assert trail[0]["url"] == "/case-studies"
    assert validate_trail(trail) == []


def test_invalid_inputs_raise():
    for bad in ([], [""], [".."], ["case studies"], ["a", "a"], "  "):
        with pytest.raises(ValueError):
            build_breadcrumbs(bad)
    with pytest.raises(ValueError):
        build_from_path("/case-studies/../secret")
    with pytest.raises(ValueError):
        normalize_base_url("ftp://example.com")
    with pytest.raises(ValueError):
        normalize_base_url("https://example.com/?x=1")


def test_humanize_slug_acronyms():
    assert humanize_slug("rag-faithfulness-lab") == "RAG Faithfulness Lab"
    assert humanize_slug("llm_eval") == "LLM Eval"
    assert humanize_slug("cs-26") == "Cs 26"
    with pytest.raises(ValueError):
        humanize_slug("index.html")


def test_json_ld_omits_item_for_current_page():
    trail = build_from_path("/case-studies/rag-faithfulness-lab")
    data = to_json_ld(trail)
    assert data["@context"] == "https://schema.org"
    assert data["@type"] == "BreadcrumbList"
    items = data["itemListElement"]
    assert items[0] == {"@type": "ListItem", "position": 1,
                        "name": "Home", "item": "/"}
    assert items[-1] == {"@type": "ListItem", "position": 3,
                         "name": "RAG Faithfulness Lab"}
    script = to_json_ld_script(trail)
    assert 'type="application/ld+json"' in script
    assert json.loads(script.split("\n", 1)[1].rsplit("\n", 1)[0]) == data


def test_render_html_escapes_and_marks_current():
    trail = build_breadcrumbs(
        [{"slug": "case-studies", "name": "Case & Studies"},
         {"slug": "x", "name": "A <B>"}])
    markup = render_html(trail)
    assert '<nav aria-label="Breadcrumb">' in markup
    assert 'href="/case-studies"' in markup
    assert "Case &amp; Studies" in markup
    assert '<li aria-current="page">A &lt;B&gt;</li>' in markup
    assert 'href="/case-studies/x"' not in markup


def test_validate_trail_flags_defects():
    trail = build_from_path("/case-studies/x")
    trail[0]["position"] = 9
    trail[1]["url"] = None
    assert "entry_1_position" in validate_trail(trail)
    assert "entry_2_missing_url" in validate_trail(trail)
    assert validate_trail([]) == ["empty_trail"]
