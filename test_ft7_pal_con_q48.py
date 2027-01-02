import pytest

from ft7_pal_con_q48 import (
    PalConError,
    check_palette,
    is_palette_ok,
    pair_delta_e,
    parse_color,
    render_markdown,
)


def test_parse_color_forms():
    assert parse_color("#f00") == (255, 0, 0)
    assert parse_color("#FF0000") == (255, 0, 0)
    assert parse_color("#ff000080") == (255, 0, 0)
    assert parse_color("rgb(0, 128, 255)") == (0, 128, 255)
    assert parse_color("rgba(0,128,255,0.5)") == (0, 128, 255)
    with pytest.raises(PalConError):
        parse_color("red")
    with pytest.raises(PalConError):
        parse_color("rgb(0, 256, 0)")


def test_delta_e_known_values():
    assert pair_delta_e("#000000", "#ffffff") == pytest.approx(100.0, abs=0.5)
    assert pair_delta_e("#123456", "#123456") == 0.0
    # Adjacent reds too close; red vs blue far apart.
    assert pair_delta_e("#ff0000", "#ee0000") < 10.0
    assert pair_delta_e("#ff0000", "#0000ff") > 50.0


def test_check_palette_adjacent_only():
    report = check_palette(["#ff0000", "#ee0000", "#0000ff"])
    assert [p["ok"] for p in report["pairs"]] == [False, True]
    assert report["ok"] is False
    assert is_palette_ok(["#ff0000", "#0000ff"])
    assert check_palette(["#ff0000"])["ok"] is True  # vacuous
    assert check_palette(["#ff0000", "#ee0000"], min_delta_e=5.0)["ok"] is True
    assert "| 0 | `#ff0000` | `#ee0000` |" in render_markdown(report)


def test_validation():
    with pytest.raises(PalConError):
        check_palette("#ff0000")
    with pytest.raises(PalConError):
        check_palette(["#ff0000", "#0000ff"], min_delta_e=-1)
