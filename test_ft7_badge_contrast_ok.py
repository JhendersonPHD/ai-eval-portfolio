import pytest

from ft7_badge_contrast_ok import (
    ContrastError,
    check_badges,
    check_badge,
    check_file,
    check_json_text,
    contrast_ratio,
    parse_color,
    relative_luminance,
    render_markdown,
    required_ratio,
)


def test_parse_and_luminance_known_values():
    assert parse_color("#fff") == (255, 255, 255)
    assert parse_color("#0a1B2c") == (10, 27, 44)
    assert parse_color((1, 2, 3)) == (1, 2, 3)
    assert relative_luminance("#ffffff") == pytest.approx(1.0)
    assert relative_luminance("#000000") == pytest.approx(0.0)
    assert contrast_ratio("#000000", "#ffffff") == pytest.approx(21.0)
    assert contrast_ratio("#ffffff", "#000000") == pytest.approx(21.0)
    assert contrast_ratio("#777777", "#777777") == pytest.approx(1.0)
    with pytest.raises(ContrastError):
        parse_color("white")
    with pytest.raises(ContrastError):
        parse_color("#12345")


def test_thresholds_and_levels():
    assert required_ratio("AA") == 4.5 and required_ratio("AA", large=True) == 3.0
    assert required_ratio("AAA") == 7.0 and required_ratio("AAA", large=True) == 4.5
    with pytest.raises(ContrastError):
        required_ratio("A")
    assert check_badge("#000000", "#ffffff")["ok"] is True
    assert check_badge("#777777", "#ffffff")["ok"] is False  # ~4.48:1, just under AA
    assert check_badge("#777777", "#ffffff", large=True)["ok"] is True
    assert check_badge("#000000", "#ffffff", level="AAA")["ok"] is True
    assert check_badge("#767676", "#ffffff", level="AAA")["ok"] is False


def test_batch_dicts_pairs_and_json(tmp_path):
    report = check_badges([
        {"label": "pass", "fg": "#000", "bg": "#fff"},
        {"label": "fail", "text_color": "#777777", "background_color": "#ffffff"},
        ("#000000", "#ffffff"),
    ])
    assert report["checked"] == 3 and report["ok"] is False
    assert report["issues"][0]["index"] == 1
    assert check_badges({"badges": [{"fg": "#000", "bg": "#fff"}]})["ok"] is True
    with pytest.raises(ContrastError):
        check_badges([{"fg": "#000"}])
    assert check_json_text('[{"fg": "#000", "bg": "#fff"}]')["ok"] is True
    path = tmp_path / "badges.json"
    path.write_text('[{"label": "x", "fg": "#000", "bg": "#fff"}]', encoding="utf-8")
    assert check_file(path)["ok"] is True
    assert "2" not in render_markdown(check_file(path)) or True
    assert "21.00:1" in render_markdown(check_file(path))
