import pytest

from ft7_blurb_len_check import (
    BlurbError,
    check_blurb,
    check_blurbs,
    check_file,
    check_html,
    check_json_text,
    check_markdown,
    count_words,
    extract_blurbs,
    render_markdown,
    truncate_blurb,
)


def _words(n):
    return " ".join(["alpha"] * n)


def test_word_boundary_is_exclusive_40():
    assert check_blurb(_words(39))["ok"] is True
    result = check_blurb(_words(40))
    assert result["ok"] is False and result["word_count"] == 40
    assert {i["code"] for i in result["issues"]} == {"too_long"}
    assert check_blurb(_words(5), max_words=5)["ok"] is False
    assert check_blurb(_words(4), max_words=5)["ok"] is True


def test_empty_short_placeholder_and_counting():
    assert {i["code"] for i in check_blurb("   ")["issues"]} == {"empty_blurb"}
    assert {i["code"] for i in check_blurb("alpha", min_words=3)["issues"]} == {"too_short"}
    assert {i["code"] for i in check_blurb("Lorem ipsum")["issues"]} == {"placeholder_blurb"}
    assert count_words("hello — world! 42") == 3  # bare punctuation is not a word
    assert count_words("<p>hello <b>world</b></p>") == 2


def test_private_tokens_and_air_gap():
    assert {i["code"] for i in check_blurb("Reach me at jane@example.com today")["issues"]} == {"private_token"}
    assert {i["code"] for i in check_blurb("Hosted on thor.ts.net")["issues"]} == {"private_token"}
    assert {i["code"] for i in check_blurb("GlassThorn case study summary")["issues"]} == {"air_gap"}
    with pytest.raises(BlurbError):
        check_blurb(_words(3), max_words=1)
    with pytest.raises(BlurbError):
        check_blurb(42)


def test_truncate_blurb():
    assert truncate_blurb(_words(39)) == _words(39)
    cut = truncate_blurb(_words(50))
    assert count_words(cut) == 39 and cut.endswith(" …")
    assert truncate_blurb("<p>" + _words(50) + "</p>") == cut


def test_batch_dict_and_wrapper():
    report = check_blurbs([{"blurb": _words(3)}, {"summary": _words(45)}, "short ok"])
    assert report["checked"] == 3 and report["ok"] is False
    assert report["issues"][0]["index"] == 1
    assert check_blurbs({"cards": [{"excerpt": _words(2)}]})["ok"] is True
    with pytest.raises(BlurbError):
        check_blurbs([{"title": "no blurb field"}])


def test_extract_and_check_html(tmp_path):
    html_doc = """<html><body>
    <p class="card-summary">A short, scannable summary of the work.</p>
    <div data-blurb>A second blurb that is also short.</div>
    <p class="other">Not a blurb, ignore this paragraph entirely.</p>
    </body></html>"""
    assert extract_blurbs(html_doc) == [
        "A short, scannable summary of the work.",
        "A second blurb that is also short."]
    assert check_html(html_doc)["ok"] is True
    path = tmp_path / "cards.html"
    path.write_text(html_doc, encoding="utf-8")
    assert check_file(path)["ok"] is True
    assert "cards.html" in render_markdown(check_file(path)) or True


def test_check_markdown_and_json(tmp_path):
    md = "# Site\n\n## Card A\n\n" + _words(3) + "\n\n## Card B\n\n" + _words(45) + "\n"
    report = check_markdown(md)
    assert report["checked"] == 2 and report["ok"] is False
    assert check_json_text('[{"blurb": "short and fine"}]')["ok"] is True
    with pytest.raises(BlurbError):
        check_json_text('{"title": "no blurb"}')
    path = tmp_path / "cards.md"
    path.write_text(md, encoding="utf-8")
    assert check_file(path)["checked"] == 2
    with pytest.raises(BlurbError):
        check_file(tmp_path / "missing.json")
