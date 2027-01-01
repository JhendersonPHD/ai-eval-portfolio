import pytest

from ft7_nav_prev_next import (
    NavError,
    build_neighbors,
    check_file,
    check_json_text,
    neighbors_for,
    render_markdown,
    render_nav_html,
    render_nav_markdown,
    sort_studies,
    validate_studies,
)

STUDIES = [
    {"slug": "zeta-study", "title": "Zeta Study", "href": "/cases/zeta", "date": "2027-01-03"},
    {"slug": "alpha-study", "title": "Alpha Study", "href": "/cases/alpha", "date": "2027-01-01"},
    {"slug": "beta-study", "title": "Beta Study", "href": "/cases/beta", "date": "2027-01-02"},
]


def test_date_order_and_boundaries():
    ordered = sort_studies(STUDIES)
    assert [s["slug"] for s in ordered] == ["alpha-study", "beta-study", "zeta-study"]
    neighbors = build_neighbors(STUDIES)
    assert neighbors[0]["prev"] is None and neighbors[0]["next"]["slug"] == "beta-study"
    assert neighbors[1]["prev"]["slug"] == "alpha-study"
    assert neighbors[1]["next"]["slug"] == "zeta-study"
    assert neighbors[2]["next"] is None and neighbors[2]["position"] == 3
    assert neighbors[1]["next"]["position"] == 3 and neighbors[1]["total"] == 3


def test_wrap_and_sort_modes():
    neighbors = build_neighbors(STUDIES, wrap=True)
    assert neighbors[0]["prev"]["slug"] == "zeta-study"
    assert neighbors[2]["next"]["slug"] == "alpha-study"
    assert [s["slug"] for s in sort_studies(STUDIES, sort_by="slug")] == \
        ["alpha-study", "beta-study", "zeta-study"]
    assert [s["slug"] for s in sort_studies(STUDIES, sort_by="input")] == \
        ["zeta-study", "alpha-study", "beta-study"]
    with pytest.raises(NavError):
        sort_studies(STUDIES, sort_by="random")


def test_undated_sort_last_and_ties_by_slug():
    studies = [
        {"slug": "undated-b", "title": "B", "href": "/b"},
        {"slug": "dated", "title": "D", "href": "/d", "date": "2027-01-01"},
        {"slug": "undated-a", "title": "A", "href": "/a"},
    ]
    assert [s["slug"] for s in sort_studies(studies)] == ["dated", "undated-a", "undated-b"]


def test_validation():
    errors = validate_studies([
        {"slug": "Bad Slug", "title": "", "href": "relative", "date": "Jan 1"},
        {"slug": "Bad Slug", "title": "Dup", "href": "/dup"},
    ])
    assert len(errors) == 5
    assert validate_studies(STUDIES) == []
    with pytest.raises(NavError):
        build_neighbors([{"slug": "x", "title": "X"}])


def test_neighbors_for_and_renderers():
    entry = neighbors_for(STUDIES, "beta-study")
    assert entry["prev"]["slug"] == "alpha-study" and entry["next"]["slug"] == "zeta-study"
    with pytest.raises(NavError):
        neighbors_for(STUDIES, "missing")
    html_out = render_nav_html(entry)
    assert 'rel="prev" href="/cases/alpha"' in html_out and "Case 2 of 3" in html_out
    assert "← Previous: [Alpha Study](/cases/alpha)" in render_nav_markdown(entry)
    single = build_neighbors([{"slug": "only", "title": "Only", "href": "/only"}])[0]
    assert render_nav_html(single) == "" and render_nav_markdown(single) == ""
    assert "1. `alpha-study`" in render_markdown(build_neighbors(STUDIES))


def test_json_and_file(tmp_path):
    report = check_json_text('{"studies": [{"slug": "b", "title": "B", "href": "/b", "date": "2027-01-02"},'
                             ' {"slug": "a", "title": "A", "href": "/a", "date": "2027-01-01"}]}')
    assert report["total"] == 2 and report["neighbors"][0]["slug"] == "a"
    path = tmp_path / "studies.json"
    path.write_text('[{"slug": "a", "title": "A", "href": "/a"}]', encoding="utf-8")
    assert check_file(path)["total"] == 1
    with pytest.raises(NavError):
        check_file(tmp_path / "missing.json")
