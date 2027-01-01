import pytest

from ft7_meta_title_fit import (
    MetaTitleError,
    check_meta_title,
    check_meta_titles,
    estimate_title_width,
    render_markdown,
)


def test_short_title_fits():
    result = check_meta_title("Eval harness with verifiable rewards")
    assert result["ok"] is True and result["fits_chars"] and result["fits_pixels"]
    assert estimate_title_width("iiii") < estimate_title_width("WWWW")
    assert estimate_title_width("WWWW") == pytest.approx(44.0)


def test_char_and_pixel_ceilings():
    long_title = "W" * 61
    result = check_meta_title(long_title)
    assert result["ok"] is False and result["fits_chars"] is False
    assert result["fits_pixels"] is False
    assert {i["kind"] for i in result["issues"]} == {"too_long_chars", "too_long_pixels"}
    assert result["truncated_preview"].endswith("…")
    assert check_meta_title("Short")["issues"][0]["kind"] == "too_short"
    assert check_meta_title("   ")["issues"][0]["kind"] == "empty"
    with pytest.raises(MetaTitleError):
        check_meta_title(42)

def test_batch_and_markdown():
    results = check_meta_titles(["Eval harness with verifiable rewards", "W" * 61])
    assert [r["ok"] for r in results] == [True, False]
    assert [r["index"] for r in results] == [0, 1]
    md = render_markdown(results)
    assert "- OK title 0" in md and "- FAIL title 1" in md
    assert "_No titles._" in render_markdown([])
