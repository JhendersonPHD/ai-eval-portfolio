import pytest

from ft7_case_slug_ok import (
    CaseSlugError,
    check_cases,
    check_slug,
    check_slugs,
    is_case_slug_ok,
    render_markdown,
    slugify_case_title,
)


def test_clean_and_each_issue_code():
    assert check_slug("eval-lab-latency-audit") == []
    assert is_case_slug_ok("eval-lab-latency-audit")
    assert check_slug("Eval_Lab") == ["uppercase", "underscore", "invalid_char"]
    assert check_slug("-eval-lab-") == ["edge_hyphen"]
    assert check_slug("eval--lab") == ["double_hyphen"]
    assert check_slug("123-eval") == ["leading_digit"]
    assert check_slug("eval/lab") == ["has_path_separator", "invalid_char"]
    assert check_slug("index") == ["reserved"]
    assert check_slug("the-of") == ["stopword_only"]
    assert check_slug("glassthorn-art") == ["air_gap"]
    assert check_slug("ab") == ["too_short"]
    assert check_slug("x" * 81) == ["too_long"]
    assert check_slug("") == ["empty"]
    assert check_slug(42) == ["not_string"]


def test_slugify_title_and_batch_duplicates():
    assert slugify_case_title("Eval Lab: Latency & Cost!") == "eval-lab-latency-cost"
    with pytest.raises(CaseSlugError):
        slugify_case_title("!!!")
    report = check_slugs(["good-slug", "good-slug", "Bad Slug"])
    assert report["ok"] is False and report["duplicates"] == ["good-slug"]
    assert report["counts"] == {"uppercase": 1, "invalid_char": 1}
    cases = check_cases([{"id": "c1", "slug": "good-slug"},
                         {"id": "c2", "slug": "Bad_Slug"}])
    assert cases["cases"][1]["issues"] == ["uppercase", "underscore", "invalid_char"]
    assert "| c2 | `Bad_Slug` | False | uppercase, underscore, invalid_char |" in render_markdown(cases)
    with pytest.raises(CaseSlugError):
        check_slug("ok-slug", min_len=10, max_len=5)
