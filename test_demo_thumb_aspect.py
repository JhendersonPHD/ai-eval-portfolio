import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from demo_thumb_aspect import (  # noqa: E402
    ThumbError, aspect_ratio_str, build_thumbnail_tag, check_manifest,
    check_thumbnail, is_layout_shift_safe, parse_aspect, validate_thumbnail,
)

GOOD = {"title": "Eval demo", "alt": "Eval demo screenshot",
        "src": "site/media/demo-thumb.webp", "width": 1280, "height": 720,
        "aspect_ratio": "16:9"}


def test_good_thumbnail_is_shift_safe_and_renders_tag():
    assert is_layout_shift_safe(GOOD)
    assert validate_thumbnail(GOOD)["src"] == GOOD["src"]
    tag = build_thumbnail_tag(GOOD)
    assert 'width="1280" height="720"' in tag
    assert 'style="aspect-ratio: 16:9;"' in tag
    assert 'loading="lazy" decoding="async"' in tag
    assert 'alt="Eval demo screenshot"' in tag


def test_aspect_ratio_str_and_parse():
    assert aspect_ratio_str(1280, 720) == "16:9"
    assert aspect_ratio_str(800, 800) == "1:1"
    assert parse_aspect("16:9") == pytest.approx(16 / 9)
    assert parse_aspect(1.5) == 1.5
    for bad in ((0, 720), (1280, -1), (1280.0, 720)):
        with pytest.raises(ThumbError):
            aspect_ratio_str(*bad)
    for bad in ("16/9", "0:9", "x", 0, True):
        with pytest.raises(ThumbError):
            parse_aspect(bad)


def test_check_flags_mismatch_declared_and_missing_dims():
    _, issues = check_thumbnail({**GOOD, "height": 600})
    assert {i["code"] for i in issues} == {"aspect_mismatch", "declared_mismatch"}
    _, issues = check_thumbnail({**GOOD, "aspect_ratio": "4:3"})
    assert [i["code"] for i in issues] == ["declared_mismatch"]
    for bad in ({k: v for k, v in GOOD.items() if k != "height"},
                {**GOOD, "width": 0}, {**GOOD, "src": "demo.gif"},
                {**GOOD, "alt": "GlassThorn demo"}, {**GOOD, "title": "L2 demo"}):
        thumb, issues = check_thumbnail(bad)
        assert thumb is None and issues[0]["code"] == "invalid"
        assert not is_layout_shift_safe(bad)


def test_square_target_and_size_warnings():
    square = {"title": "Square demo", "alt": "Square demo",
              "src": "https://example.org/t.png", "width": 800, "height": 800}
    assert is_layout_shift_safe(square, target="square")
    assert not is_layout_shift_safe(square)  # default card target
    _, issues = check_thumbnail({**GOOD, "width": 160, "height": 90})
    assert issues[0]["code"] == "too_small" and issues[0]["severity"] == "warning"
    assert is_layout_shift_safe({**GOOD, "width": 160, "height": 90})  # warning only


def test_manifest_wrapper_and_tag_rejects_unsafe():
    report = check_manifest({"thumbnails": [GOOD, {**GOOD, "height": 600}]})
    assert report["schema"] == "l3-portfolio/demo-thumb-aspect/v1"
    assert report["ok"] is False and len(report["results"]) == 2
    assert check_manifest([GOOD])["ok"] is True
    with pytest.raises(ThumbError):
        check_manifest({"nope": []})
    with pytest.raises(ThumbError):
        build_thumbnail_tag({**GOOD, "height": 600})
    escaped = build_thumbnail_tag({**GOOD, "alt": 'A "quoted" <demo>'})
    assert "&quot;quoted&quot; &lt;demo&gt;" in escaped
