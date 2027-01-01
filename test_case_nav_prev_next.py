import pytest

from case_nav_prev_next import (
    NavError,
    build_prev_next,
    prev_next_for,
    render_prev_next_html,
    render_prev_next_markdown,
    validate_cases,
)

CASES = [
    {"id": "eval-monitor", "title": "Eval Monitor", "href": "/cases/eval-monitor", "category": "tools"},
    {"id": "rubric-audit", "title": "Rubric Audit", "href": "/cases/rubric-audit", "category": "tools"},
    {"id": "prompt-diff", "title": "Prompt Diff", "href": "/cases/prompt-diff", "category": "research"},
    {"id": "latency-tbl", "title": "Latency Table", "href": "/cases/latency-table", "category": "tools"},
]


def test_global_boundaries_and_category_preference():
    nav = build_prev_next(CASES)
    assert nav["eval-monitor"]["prev"] is None
    assert nav["eval-monitor"]["next"]["id"] == "rubric-audit"
    assert nav["eval-monitor"]["next"]["scope"] == "category"
    # prompt-diff is alone in research: both sides fall back to global.
    assert nav["prompt-diff"]["prev"]["id"] == "rubric-audit"
    assert nav["prompt-diff"]["prev"]["scope"] == "global"
    assert nav["prompt-diff"]["next"]["id"] == "latency-tbl"
    assert nav["prompt-diff"]["next"]["scope"] == "global"
    # latency-tbl's prev skips prompt-diff (different category).
    assert nav["latency-tbl"]["prev"]["id"] == "rubric-audit"
    assert nav["latency-tbl"]["prev"]["scope"] == "category"
    assert nav["latency-tbl"]["next"] is None


def test_order_field_and_validation():
    ordered = [
        {"id": "b", "title": "B", "href": "/b", "order": 2},
        {"id": "a", "title": "A", "href": "/a", "order": 1},
    ]
    nav = build_prev_next(ordered)
    assert nav["a"]["next"]["id"] == "b" and nav["b"]["prev"]["id"] == "a"
    with pytest.raises(NavError):
        build_prev_next([{"id": "a", "title": "A", "href": "/a", "order": 1},
                         {"id": "b", "title": "B", "href": "/b"}])
    assert validate_cases([{"id": "a", "title": "A", "href": "a"}]) == [
        "case a: href must start with /, http://, or https://"
    ]
    assert prev_next_for(CASES, "rubric-audit")["prev"]["id"] == "eval-monitor"
    with pytest.raises(NavError):
        prev_next_for(CASES, "missing")


def test_render_html_and_markdown():
    entry = prev_next_for(CASES, "rubric-audit")
    html_out = render_prev_next_html(entry)
    assert '<nav class="case-prev-next" aria-label="Case study navigation">' in html_out
    assert '<a rel="prev" href="/cases/eval-monitor">&larr; Previous: Eval Monitor</a>' in html_out
    assert '<a rel="next" href="/cases/latency-table">Next: Latency Table &rarr;</a>' in html_out
    markdown = render_prev_next_markdown(entry)
    assert "← Previous: [Eval Monitor](/cases/eval-monitor)" in markdown
    assert "Next: [Latency Table](/cases/latency-table) →" in markdown
    single = build_prev_next([{"id": "only", "title": "Only", "href": "/only"}])
    assert render_prev_next_html(single["only"]) == ""
    assert render_prev_next_markdown(single["only"]) == ""
