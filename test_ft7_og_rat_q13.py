import pytest

from ft7_og_rat_q13 import (
    OgRatError, aspect_ratio, check_dimensions, check_html, check_images,
    check_og_image, crop_to_og, parse_dimension, render_markdown,
    resize_to_og,
)


def test_exact_and_same_ratio_pass_but_wrong_ratio_fails():
    assert check_dimensions(1200, 630)["ok"] is True
    assert check_dimensions(600, 315)["ok"] is True  # same 40:21 ratio
    bad = check_dimensions(1200, 600)
    assert bad["ok"] is False
    assert [i["code"] for i in bad["issues"]] == ["ratio_mismatch"]
    assert check_dimensions(1200, 600, tolerance=0.10)["ok"] is True
    assert check_dimensions(600, 315, require_exact_size=True)["ok"] is False
    assert aspect_ratio(1200, 630) == pytest.approx(40 / 21)


def test_parse_dimension_rejects_bad_values():
    assert parse_dimension("1200") == 1200
    assert parse_dimension(630.0) == 630
    for bad in (0, -1, True, 1.5, "12.5", "", None, "1200px"):
        with pytest.raises(OgRatError):
            parse_dimension(bad)
    with pytest.raises(OgRatError):
        check_dimensions(1200, 630, tolerance=1.0)


def test_meta_and_html_extraction():
    report = check_og_image({"og:image": "https://example.com/og.png",
                             "og:image:width": "1200",
                             "og:image:height": "630"})
    assert report["ok"] is True
    missing = check_og_image({"og:image": "https://example.com/og.png"})
    assert [i["code"] for i in missing["issues"]] == ["missing_width", "missing_height"]
    alias = check_og_image({"image": "https://example.com/og.png",
                            "image:width": 600, "image:height": 315})
    assert alias["ok"] is True
    html = ('<meta property="og:image" content="https://example.com/og.png">'
            '<meta property="og:image:width" content="1200">'
            '<meta property="og:image:height" content="600">')
    assert check_html(html)["ok"] is False
    assert check_html(html)["issues"][0]["code"] == "ratio_mismatch"


def test_crop_resize_and_batch():
    crop = crop_to_og(1600, 900)  # 16:9 -> trim height to 840
    assert crop == {"width": 1600, "height": 840, "source_x": 0, "source_y": 30}
    wide = crop_to_og(2000, 630)  # trim width to 1200
    assert wide["width"] == 1200 and wide["height"] == 630
    assert resize_to_og(600, 315) == {
        "width": 1200, "height": 630, "scale_x": 2.0, "scale_y": 2.0}
    results = check_images([{"id": "good", "width": 1200, "height": 630},
                            {"id": "bad", "width": 800, "height": 600}])
    assert [r["ok"] for r in results] == [True, False]
    md = render_markdown(results)
    assert "[PASS] good" in md and "[FAIL] bad" in md
