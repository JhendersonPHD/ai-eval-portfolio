import json

import pytest

from ft7_tag_slug_dedup import (
    TagSlugError,
    canonical_tag_slug,
    check_tags,
    dedup_card_tags,
    dedup_tags,
    find_duplicates,
    normalize_tags,
    render_markdown,
    slugify_tag,
    singularize_slug,
)


def test_plural_and_case_variants_collapse():
    assert normalize_tags(["LLM Eval", "llm-eval", "llm_evals", "LLM Evals"]) == ["llm-eval"]
    assert canonical_tag_slug("Benchmarks") == "benchmark"
    assert canonical_tag_slug("Categories") == "category"
    assert canonical_tag_slug("Classes") == "class"
    assert canonical_tag_slug("Boxes") == "box"
    assert canonical_tag_slug("Metrics") == "metric"


def test_ss_us_is_and_uncountables_preserved():
    assert singularize_slug("status") == "status"
    assert singularize_slug("analysis") == "analysis"
    assert singularize_slug("class") == "class"
    assert canonical_tag_slug("News") == "news"
    assert canonical_tag_slug("Data") == "data"
    assert canonical_tag_slug("LLM") == "llm"
    assert slugify_tag("Café / ML!") == "cafe-ml"


def test_string_dict_and_alias_inputs():
    assert normalize_tags("Benchmarks; llm-eval, Benchmark") == ["benchmark", "llm-eval"]
    assert normalize_tags([{"tag": "Evals"}, {"name": "eval"}, {"slug": "evaluation"}]) == ["eval", "evaluation"]
    assert normalize_tags(["LLM-as-judge", "llm judge"], aliases={"llm-judge": "llm-as-judge"}) == ["llm-as-judge"]
    with pytest.raises(TagSlugError):
        normalize_tags([42])


def test_dedup_report_and_find_duplicates():
    report = dedup_tags(["Benchmarks", "benchmark", "RAG", "rag"])
    assert report["tags"] == ["benchmark", "rag"]
    assert report["input_count"] == 4 and report["output_count"] == 2 and not report["ok"]
    assert [d["raw"] for d in report["duplicates"]] == ["benchmark", "rag"]
    assert find_duplicates(["Evals", "eval", "RAG"]) == {"eval": ["Evals", "eval"]}


def test_check_tags_air_gap_and_cards():
    report = check_tags(["GlassThorn", "eval"])
    assert not report["ok"] and report["issues"][0]["code"] == "air_gap"
    cards = [{"id": "a", "tags": ["Benchmarks", "benchmark"]}]
    out = dedup_card_tags(cards)
    assert out[0]["tags"] == ["benchmark"] and cards[0]["tags"] == ["Benchmarks", "benchmark"]
    assert "benchmark" in render_markdown(dedup_tags(["Benchmarks"]))
    assert check_tags(json.loads(json.dumps(["eval"])))["ok"]
