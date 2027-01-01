import pytest

from external_rel_lint import (
    is_external,
    lint_html,
    normalize_rel,
    parse_rel,
    validate_link,
    validate_links,
    with_safe_rel,
)


def test_blank_external_requires_noopener_noreferrer():
    result = validate_link({"href": "https://example.com/x",
                            "target": "_blank", "rel": "noopener"})
    assert result["ok"] is False
    assert [i["code"] for i in result["issues"]] == ["missing_rel"]
    assert result["normalized"]["rel"] == ["noopener", "noreferrer"]
    assert result["normalized"]["external"] is True


def test_safe_external_and_internal_links_pass():
    assert validate_link({"href": "https://example.com/x",
                          "target": "_blank",
                          "rel": "noreferrer noopener"})["ok"] is True
    assert validate_link({"href": "/case-studies/x"})["ok"] is True
    assert validate_link({"href": "/case-studies/x",
                          "target": "_blank"})["ok"] is False


def test_base_url_makes_same_host_internal():
    assert is_external("https://example.com/x",
                       base_url="https://example.com") is False
    assert is_external("https://other.example/x",
                       base_url="https://example.com") is True
    assert is_external("//other.example/x") is True
    assert is_external("mailto:a@example.com") is False


def test_parse_and_normalize_rel():
    assert parse_rel("NoOpener noopener  NOFOLLOW") == ["noopener", "nofollow"]
    assert parse_rel(["ugc", "noopener"]) == ["ugc", "noopener"]
    assert normalize_rel(["ugc", "noopener"]) == ["noopener", "noreferrer", "ugc"]
    assert normalize_rel(None, require=()) == []


def test_validate_links_wrapper_and_with_safe_rel():
    report = validate_links({"links": [
        {"href": "https://example.com", "target": "_blank"},
        {"href": "/local"},
    ]})
    assert report["checked"] == 2 and report["ok"] is False
    assert report["issues"][0]["index"] == 0
    fixed = with_safe_rel({"href": "https://example.com", "target": "_blank",
                           "rel": "nofollow"})
    assert fixed["rel"] == "noopener noreferrer nofollow"


def test_lint_html_and_bad_hrefs():
    report = lint_html('<a href="https://example.com" target="_blank">x</a>'
                       '<a href="/local">y</a>')
    assert report["checked"] == 2 and report["ok"] is False
    assert validate_link({})["issues"][0]["code"] == "missing_href"
    http = validate_link({"href": "http://example.com",
                          "rel": "noopener noreferrer"})
    assert http["ok"] is True  # warning only
    assert http["issues"][0]["code"] == "insecure_http"
    with pytest.raises(ValueError):
        validate_link("not-a-dict")
