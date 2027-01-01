import pytest

from ft7_poster_ratio_ok import (
    PosterRatioError,
    check_ratio,
    check_ratios,
    crop_to_ratio,
    letterbox_to_ratio,
    nearest_target,
    ratio_of,
    render_markdown,
)


def test_check_ratio_16_9_and_3_2():
    assert check_ratio(1920, 1080)["ok"] is True
    assert check_ratio(1200, 800, expected="3:2")["ok"] is True
    off = check_ratio(1200, 630)  # 1.91:1 OG card, not 16:9
    assert off["ok"] is False and off["relative_deviation"] == pytest.approx(0.0714, abs=1e-4)
    assert check_ratio(1200, 630, tolerance=0.08)["ok"] is True
    assert check_ratio(1920, 1080, expected=(16, 9))["expected"] == "16:9"
    with pytest.raises(PosterRatioError):
        check_ratio(0, 1080)
    with pytest.raises(PosterRatioError):
        check_ratio(1920, 1080, expected="16:0")


def test_crop_and_letterbox_geometry():
    crop = crop_to_ratio(1920, 1200, "16:9")
    assert crop["crop"] == {"x": 0, "y": 60, "width": 1920, "height": 1080}
    crop32 = crop_to_ratio(1920, 1080, "3:2")
    assert crop32["crop"] == {"x": 150, "y": 0, "width": 1620, "height": 1080}
    pad = letterbox_to_ratio(1200, 800, "16:9")  # 1.5 < 16:9: too tall, pad width
    assert pad["canvas"] == {"width": 1422, "height": 800}
    assert pad["pad_x"] == 111 and pad["pad_y"] == 0
    wide = letterbox_to_ratio(1920, 900, "16:9")  # 2.13 > 16:9: too wide, pad height
    assert wide["canvas"] == {"width": 1920, "height": 1080}
    assert wide["pad_y"] == 90 and wide["pad_x"] == 0
    tall = letterbox_to_ratio(800, 1200, "16:9")
    assert tall["canvas"] == {"width": 2133, "height": 1200}
    assert tall["pad_x"] == 666 and tall["source_x"] == 666
    assert crop_to_ratio(1920, 1080)["crop"]["height"] == 1080  # exact: no crop


def test_nearest_target_batch_and_markdown():
    assert nearest_target(1200, 800)["target"] == "3:2"
    assert nearest_target(1920, 1080)["target"] == "16:9"
    assert ratio_of(1920, 1080) == pytest.approx(16 / 9)
    results = check_ratios([{"width": 1920, "height": 1080},
                            {"width": 1200, "height": 800, "expected": "3:2"}])
    assert [r["ok"] for r in results] == [True, True]
    md = render_markdown(results)
    assert "- OK 1920x1080 vs 16:9" in md
    assert "_No ratio checks._" in render_markdown([])
    with pytest.raises(PosterRatioError):
        check_ratios([{"width": 1920}])
