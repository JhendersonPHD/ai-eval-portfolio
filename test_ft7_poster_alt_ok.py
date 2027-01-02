import pytest

from ft7_poster_alt_ok import (
    PosterAltError,
    check_html,
    check_poster_alt,
    check_posters,
    is_poster_alt_ok,
    render_markdown,
)

_GOOD = {"id": "eval-lab", "src": "posters/eval-lab.webp",
         "alt": "Latency and cost chart for 12 eval runs across model sizes"}


def test_good_and_generic_filename_and_redundant():
    assert check_poster_alt(_GOOD) == []
    assert is_poster_alt_ok(_GOOD)
    assert check_poster_alt({"src": "x.webp", "alt": "cover image"}) == ["too_short", "generic"]
    assert check_poster_alt({"src": "x.webp", "alt": "poster image"}) == ["too_short", "generic"]
    assert check_poster_alt({"src": "x.webp", "alt": "Image of a latency chart"}) == [
        "redundant_prefix"]
    assert check_poster_alt({"src": "posters/eval-lab.webp",
                             "alt": "eval-lab.webp"}) == ["too_short", "filename_like"]
    assert check_poster_alt({"src": "x.webp", "alt": "Bad chart"}) == ["too_short"]


def test_missing_empty_title_airgap_and_options():
    assert check_poster_alt({"src": "x.webp"}) == ["missing_alt"]
    assert check_poster_alt({"src": "x.webp", "alt": "  "}) == ["empty_alt"]
    assert check_poster_alt({"src": "x.webp", "alt": "", "decorative": True}) == []
    assert check_poster_alt({"src": "x.webp", "title": "Eval Lab",
                             "alt": "Eval Lab"}) == ["too_short", "repeats_title"]
    assert "air_gap" in check_poster_alt(
        {"src": "x.webp", "alt": "GlassThorn character poster art for the showcase"})
    assert check_poster_alt({"src": "x.webp", "alt": "x" * 201}) == ["too_long", "too_short"]
    with pytest.raises(PosterAltError):
        check_poster_alt({"src": "x.webp", "alt": "ok alt text here"}, min_words=0)
    with pytest.raises(PosterAltError):
        check_poster_alt("not a dict")


def test_batch_and_html_extraction():
    report = check_posters([_GOOD, {"id": "bad", "src": "b.webp", "alt": "poster"}])
    assert report["ok"] is False and report["total"] == 2
    assert report["counts"] == {"generic": 1, "too_short": 1}
    assert check_posters({"cards": [_GOOD]})["ok"] is True
    html = ('<img class="poster" src="posters/a.webp" alt="Latency chart for eval runs">'
            '<img src="posters/b.webp" alt="cover image">'
            '<img src="photo.jpg" alt="A perfectly descriptive alt text here">')
    html_report = check_html(html)
    assert html_report["total"] == 2  # non-poster img ignored
    assert [p["ok"] for p in html_report["posters"]] == [True, False]
    assert "| bad | `b.webp` | poster | False | too_short, generic |" in render_markdown(
        check_posters([{"id": "bad", "src": "b.webp", "alt": "poster"}]))
