import pytest

from ft7_poster_r19 import (
    PosterR19Error, check_dimensions, check_img_tags, check_posters,
    render_markdown,
)


def test_dual_window_matching():
    assert check_dimensions(1920, 1080)["matched_target"] == "16:9"
    assert check_dimensions(1200, 800)["matched_target"] == "3:2"
    # 1% tolerance: 1920x1070 deviates ~0.93% from 16:9 -> pass.
    assert check_dimensions(1920, 1070)["ok"] is True
    # Square matches neither; nearest is 3:2 (deviation 1/3 < 7/9).
    result = check_dimensions(1000, 1000)
    assert result["ok"] is False and result["nearest_target"] == "3:2"
    assert result["matched_target"] is None
    # Looser tolerance rescues a near miss.
    assert check_dimensions(1920, 1000, tolerance=0.1)["ok"] is True
    with pytest.raises(PosterR19Error):
        check_dimensions(0, 100)
    with pytest.raises(PosterR19Error):
        check_dimensions(100, 100, tolerance=1.0)


def test_check_posters_entries():
    report = check_posters([
        {"id": "cs13", "width": 1920, "height": 1080},
        {"id": "cs10", "dimensions": "1200x800"},
        {"id": "bad", "dimensions": "800x800"},
    ])
    assert report["total"] == 3 and report["passed"] == 2 and report["ok"] is False
    assert report["results"][1]["matched_target"] == "3:2"
    assert "cs13" in render_markdown(report)
    with pytest.raises(PosterR19Error):
        check_posters([{"id": "x"}])
    with pytest.raises(PosterR19Error):
        check_posters([{"id": "x", "dimensions": "big"}])


def test_check_img_tags():
    html = ('<img src="ok.png" width="1920" height="1080">'
            '<img src="nodims.png">'
            '<img src="bad.png" width="100" height="100">')
    report = check_img_tags(html)
    assert report["total"] == 3 and report["passed"] == 1
    assert report["results"][1]["missing_dims"] is True
    assert report["results"][2]["ok"] is False
    with pytest.raises(PosterR19Error):
        check_img_tags(None)
    with pytest.raises(PosterR19Error):
        render_markdown({"schema": "nope"})
