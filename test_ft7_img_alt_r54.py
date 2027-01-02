import pytest

from ft7_img_alt_r54 import ImgAltError, check_alt, classify_img, coverage, render_markdown

HTML = """<html><body>
<img src="grounding-chart.png" alt="Grounding accuracy by case type">
<img src="poster-hero.jpg">
<img src="decor.png" alt="" role="presentation">
<img src="empty.png" alt="">
<img src="runs/my_chart.png" alt="my_chart">
<img src="x.webp" alt="x.webp">
</body></html>"""


def test_classify_statuses():
    assert classify_img({"src": "a.png", "alt": "A chart"})["status"] == "ok"
    assert classify_img({"src": "a.png"})["status"] == "missing"
    assert classify_img({"src": "a.png", "alt": ""})["status"] == "empty"
    assert classify_img({"src": "a.png", "alt": "", "aria-hidden": "true"})["status"] == "decorative"
    assert classify_img({"src": "runs/my-chart.png", "alt": "My Chart"})["status"] == "filename_like"
    assert classify_img({"src": "a.png", "alt": "a.png"})["status"] == "filename_like"
    assert classify_img({"alt": "No src"})["issues"] == ["missing_src"]


def test_coverage_census():
    report = check_alt(HTML)
    assert report["total"] == 6
    assert report["counts"] == {"ok": 1, "decorative": 1, "missing": 1,
                                "empty": 1, "filename_like": 2}
    assert report["coverage_percent"] == 33.3
    assert report["ok"] is False
    assert report["images"][1]["line"] == 3 and report["images"][1]["status"] == "missing"
    assert coverage(HTML) == 33.3
    assert coverage("<p>no images</p>") == 100.0
    assert check_alt("<p>no images</p>")["ok"] is True
    assert "33.3%" in render_markdown(report)


def test_validation():
    with pytest.raises(ImgAltError):
        check_alt(None)
    with pytest.raises(ImgAltError):
        render_markdown({"schema": "nope"})
