import pytest

from ft7_canonical_chk import (
    CanonicalChkError,
    check_canonical,
    is_canonical_ok,
    render_markdown,
)

GOOD = ('<html><head><link rel="canonical" href="https://example.com/case-study">'
        '<meta property="og:url" content="https://example.com/case-study"></head></html>')


def test_clean_canonical_with_og_parity():
    report = check_canonical(GOOD)
    assert report["ok"] and report["canonical"] == "https://example.com/case-study"
    assert is_canonical_ok(GOOD)


def test_missing_and_multiple():
    assert check_canonical("<html><head></head></html>")["issues"][0]["kind"] == "missing"
    dup = ('<link rel="canonical" href="https://example.com/a">'
           '<link rel="canonical" href="https://example.com/b">')
    assert [i["kind"] for i in check_canonical(dup)["issues"]] == ["multiple"]


def test_url_hygiene_and_parity():
    junk = ('<link rel="canonical" href="http://EXAMPLE.com/page/?utm=x#top">'
            '<meta property="og:url" content="https://example.com/other">')
    kinds = [i["kind"] for i in check_canonical(junk)["issues"]]
    assert kinds == ["scheme", "host_case", "query", "fragment",
                     "trailing_slash", "og_parity"]
    assert not is_canonical_ok(junk)
    assert is_canonical_ok(junk, require_og_parity=False) is False  # hygiene still fails
    assert check_canonical('<link rel="canonical" href="https://example.com/">')["ok"]


def test_render_and_errors():
    md = render_markdown(check_canonical(GOOD))
    assert "OK: single clean HTTPS canonical" in md
    with pytest.raises(CanonicalChkError):
        check_canonical("")
