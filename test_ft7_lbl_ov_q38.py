import pytest

from ft7_lbl_ov_q38 import (
    LblOvError, check_labels, check_svg, estimate_text_width,
    extract_text_labels, render_markdown, suggest_stride,
)


def test_width_model_and_even_spacing():
    assert estimate_text_width("") == 0.0
    assert estimate_text_width("iii") < estimate_text_width("mmm")
    assert estimate_text_width("123") == pytest.approx(3 * 0.55 * 12)
    # 100px plot, 3 labels -> 50px spacing; long labels collide.
    report = check_labels(["long-category-name", "another-long-name",
                           "third-long-label"], plot_width=100)
    assert report["ok"] is False
    assert all(p["status"] == "overlap" for p in report["pairs"])
    # Short labels on a wide plot pass.
    assert check_labels(["a", "b", "c"], plot_width=1000)["ok"] is True


def test_explicit_positions_and_anchors():
    # middle anchor: 100px apart, 12px font -> "mmmm" ~51px wide, boxes
    # span +-25.5px, gap ~49px -> ok.
    assert check_labels(["mmmm", "mmmm"], positions=[0, 100],
                        anchor="middle")["ok"] is True
    # end anchor: left box ends at 0, right box ends at 10 -> overlap.
    tight = check_labels(["mmmm", "mmmm"], positions=[0, 10], anchor="end")
    assert tight["pairs"][0]["status"] == "overlap"
    with pytest.raises(LblOvError):
        check_labels(["a", "b"], positions=[0], plot_width=100)
    with pytest.raises(LblOvError):
        check_labels(["a", "b"], plot_width=100, anchor="center")


def test_suggest_stride_thins_until_ok():
    labels = ["long-category-name", "another-long-name",
              "third-long-label", "fourth-long-label"]
    result = suggest_stride(labels, plot_width=300)
    assert result["stride"] == 2
    assert result["kept"] == labels[::2] and result["dropped"] == 2
    assert suggest_stride(["a", "b"], plot_width=1000)["stride"] == 1


def test_check_svg_extracts_and_flags():
    svg = ('<svg xmlns="http://www.w3.org/2000/svg">'
           '<text x="10" text-anchor="middle" font-size="12">long-category-name</text>'
           '<text x="60" text-anchor="middle" font-size="12">another-long-name</text>'
           '<text x="500" text-anchor="start">far-away</text></svg>')
    items = extract_text_labels(svg)
    assert [i["text"] for i in items] == ["long-category-name",
                                          "another-long-name", "far-away"]
    report = check_svg(svg)
    assert report["ok"] is False
    assert report["pairs"][0]["status"] == "overlap"
    assert report["pairs"][1]["status"] == "ok"
    assert "FAIL" in render_markdown(report)
