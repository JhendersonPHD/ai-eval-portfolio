import struct

import pytest

from poster_aspect_audit import (audit_dimensions, audit_entry,
                                 audit_file, audit_manifest, read_image_dims)


def _write(tmp_path, data, name="bad.bin"):
    path = tmp_path / name
    path.write_bytes(data)
    return path


def test_exact_og_dims_pass():
    result = audit_dimensions(1200, 630, target="og")
    assert result["ok"] is True and result["deviation"] == 0.0
    assert result["crop_fraction"] == 0.0


def test_16_9_card_and_crop_fraction():
    assert audit_dimensions(1920, 1080, target="card")["ok"] is True
    # 4:3 source cropped to 16:9 loses 1 - (4/3)/(16/9) = 25% of area.
    result = audit_dimensions(1200, 900, target="card")
    assert result["ok"] is False
    assert result["crop_fraction"] == pytest.approx(0.25)
    assert audit_entry({"name": "p", "width": 1200, "height": 900,
                        "target": "card"})[1][0]["code"] == "ratio_mismatch"


def test_manifest_wrapper_and_missing_dims():
    report = audit_manifest({"posters": [
        {"name": "ok", "dimensions": "1200x630", "target": "og"},
        {"name": "bad", "target": "square"},
    ]})
    assert report["checked"] == 2 and report["ok"] is False
    assert report["issues"][0]["code"] == "missing_dims"
    assert report["results"][0]["ok"] is True


def test_custom_aspect_and_unknown_target():
    assert audit_dimensions(900, 1600, aspect="9:16")["ok"] is True
    result, issues = audit_entry({"name": "x", "width": 10, "height": 10})
    assert result is None and issues[0]["code"] == "unknown_target"


def test_read_png_and_gif_dims(tmp_path):
    png = tmp_path / "p.png"
    png.write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00\x00\x00\x0dIHDR"
                    + struct.pack(">II", 1200, 630) + b"\x00" * 9)
    assert read_image_dims(png) == (1200, 630)
    assert audit_file(png, target="og")["ok"] is True
    gif = tmp_path / "g.gif"
    gif.write_bytes(b"GIF89a" + struct.pack("<HH", 800, 800))
    assert read_image_dims(gif) == (800, 800)
    with pytest.raises(ValueError):
        read_image_dims(_write(tmp_path, b"not an image"))
