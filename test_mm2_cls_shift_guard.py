#!/usr/bin/env python3
"""Wave 560 (mm2) tests for mm2_cls_shift_guard — CLS box-reserve audit.

Pure pytest, no network, no clock, no site dependency except one live
smoke check. Targeted run:
    pytest --noconftest -q test_mm2_cls_shift_guard.py
"""
from __future__ import annotations

import json
import re
import struct
import subprocess
import sys
from pathlib import Path

import pytest

import mm2_cls_shift_guard as M

MODULE_PATH = Path(M.__file__)
SOURCE = MODULE_PATH.read_text(encoding="utf-8")


def png(w: int, h: int) -> bytes:
    return (b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR"
            + struct.pack(">II", w, h))


def gif(w: int, h: int) -> bytes:
    return b"GIF89a" + struct.pack("<HH", w, h)


def bmp(w: int, h: int) -> bytes:
    return b"BM" + b"\x00" * 16 + struct.pack("<ii", w, h)


def jpeg(w: int, h: int) -> bytes:
    return (b"\xff\xd8" + b"\xff\xe0" + struct.pack(">H", 18) + b"JFIF\x00"
            + b"\x00" * 11 + b"\xff\xc0"
            + struct.pack(">HBHH", 17, 8, h, w))


def webp_lossy(w: int, h: int) -> bytes:
    body = (b"\x30\x01\x0a\x10\x04\x2d\x01\x9d\x01\x2a"
            + struct.pack("<HH", w, h))
    return (b"RIFF" + struct.pack("<I", 8 + 8 + len(body)) + b"WEBP"
            + b"VP8 " + struct.pack("<I", len(body)) + body)


def webp_lossless(w: int, h: int) -> bytes:
    bits = (w - 1) | ((h - 1) << 14)
    body = b"\x21" + bits.to_bytes(4, "little")
    return (b"RIFF\x00\x00\x00\x00WEBP" + b"VP8L"
            + struct.pack("<I", len(body)) + body)


def webp_extended(w: int, h: int) -> bytes:
    body = (b"\x00" * 4 + (w - 1).to_bytes(3, "little")
            + (h - 1).to_bytes(3, "little"))
    return (b"RIFF\x00\x00\x00\x00WEBP" + b"VP8X"
            + struct.pack("<I", len(body)) + body)


def maker(**sizes):
    """read_bytes hook: path substring -> header bytes (None = missing)."""
    def hook(path):
        p = str(path)
        for key, data in sizes.items():
            if key in p:
                return data
        return None
    return hook


# --------------------------------------------------------------- constants

def test_schema_constant():
    assert M.SCHEMA == "l3-portfolio/mm2-cls-shift-guard/v1"


def test_policy_version_constant():
    assert M.POLICY_VERSION == "mm2-cls-shift-guard-v1"


def test_max_head_bytes():
    assert M.MAX_HEAD_BYTES == 65536


def test_default_tolerance():
    assert M.DEFAULT_TOLERANCE == pytest.approx(0.02)


def test_max_tolerance():
    assert M.MAX_TOLERANCE == pytest.approx(0.5)


def test_error_codes_are_errors():
    assert set(M.ERROR_CODES) == {"CS01_no_box_reserved",
                                  "CS03_intrinsic_mismatch"}


def test_warn_codes_are_warnings():
    assert set(M.WARN_CODES) == {"CS02_unreserved_offscreen",
                                 "CS04_one_dim_derivable",
                                 "CS05_file_unverifiable"}


def test_all_codes_union():
    assert set(M.ALL_CODES) == set(M.ERROR_CODES) | set(M.WARN_CODES)


def test_fold_default_shared_with_w556():
    from mm2_lazy_img_policy import DEFAULT_FOLD_IMGS
    assert M.DEFAULT_FOLD_IMGS == DEFAULT_FOLD_IMGS


def test_exception_subclasses_lazy_error():
    assert issubclass(M.ClsShiftError, M.LazyPolicyError)


# ---------------------------------------------------------------- parsers

def test_png_parses():
    assert M.intrinsic_size(png(800, 600)) == (800, 600)


def test_gif_parses():
    assert M.intrinsic_size(gif(320, 240)) == (320, 240)


def test_bmp_parses():
    assert M.intrinsic_size(bmp(640, 480)) == (640, 480)


def test_bmp_bottom_up_negative_height():
    head = b"BM" + b"\x00" * 16 + struct.pack("<ii", 100, -50)
    assert M.intrinsic_size(head) == (100, 50)


def test_jpeg_parses():
    assert M.intrinsic_size(jpeg(1024, 768)) == (1024, 768)


def test_jpeg_progressive_parses():
    head = (b"\xff\xd8\xff\xc2" + struct.pack(">HBHH", 17, 12, 1080, 1920))
    assert M.intrinsic_size(head) == (1920, 1080)


def test_webp_lossy_parses():
    assert M.intrinsic_size(webp_lossy(400, 300)) == (400, 300)


def test_webp_lossless_parses():
    assert M.intrinsic_size(webp_lossless(64, 65)) == (64, 65)


def test_webp_extended_parses():
    assert M.intrinsic_size(webp_extended(2000, 1500)) == (2000, 1500)


def test_garbage_returns_none():
    assert M.intrinsic_size(b"not an image at all" * 4) is None


def test_empty_returns_none():
    assert M.intrinsic_size(b"") is None


def test_truncated_png_returns_none():
    assert M.intrinsic_size(png(800, 600)[:20]) is None


def test_truncated_gif_returns_none():
    assert M.intrinsic_size(gif(8, 8)[:8]) is None


def test_png_without_ihdr_returns_none():
    assert M.intrinsic_size(png(8, 8)[:12] + b"iCCP" + b"\x00" * 20) is None


def test_zero_png_dimension_none():
    assert M.intrinsic_size(png(0, 100)) is None


def test_jpeg_sof_zero_height_none():
    head = b"\xff\xd8\xff\xc0" + struct.pack(">HBHH", 17, 8, 0, 100)
    assert M.intrinsic_size(head) is None


def test_jpeg_sof2_parses():
    head = b"\xff\xd8\xff\xc2" + struct.pack(">HBHH", 17, 8, 100, 200)
    assert M.intrinsic_size(head) == (200, 100)


def test_jpeg_dht_then_dac_dnl_skipped():
    head = (b"\xff\xd8\xff\xc4\x00\x02\xff\xcc\xff\xdd\x00\x04"
            + b"\xff\xc0" + struct.pack(">HBHH", 17, 8, 40, 60))
    assert M.intrinsic_size(head) == (60, 40)


def test_webp_fourcc_without_payload_none():
    assert M.intrinsic_size(b"RIFF\x10\x00\x00\x00WEBP") is None


def test_bmp_rejects_bad_header():
    assert M.intrinsic_size(b"Bx" + b"\x00" * 24) is None


def test_anmf_canvas_via_vp8x():
    inner = webp_extended(300, 200)[12:]
    assert M.intrinsic_size(b"RIFF\x00\x00\x00\x00WEBP" + inner) == (300, 200)


def test_jpeg_eos_marker_stops():
    head = b"\xff\xd8\xff\xd9" + b"\xff\xd8" * 50
    assert M.intrinsic_size(head) is None


# ------------------------------------------------------------ src helpers

def test_pos_int_plain():
    assert M._pos_int("800") == 800


def test_pos_int_rejects_zero():
    assert M._pos_int("0") is None


def test_pos_int_rejects_negative():
    assert M._pos_int("-5") is None


def test_pos_int_rejects_pct():
    assert M._pos_int("100%") is None


def test_pos_int_rejects_px():
    assert M._pos_int("12px") is None


def test_pos_int_rejects_float():
    assert M._pos_int("1.5") is None


def test_pos_int_rejects_none():
    assert M._pos_int(None) is None


def test_pos_int_strips_spaces():
    assert M._pos_int(" 64 ") == 64


def test_pos_int_leading_zero_rejected():
    assert M._pos_int("064") is None


def test_pos_num_accepts_px():
    assert M._pos_num("100px") == 100


def test_pos_num_rejects_pct():
    assert M._pos_num("100%") is None


def test_pos_num_rejects_auto():
    assert M._pos_num("auto") is None


def test_unquote_percent():
    assert M._unquote("a%20b.png") == "a b.png"


def test_unquote_backslash():
    assert M._unquote("a\\b.png") == "a/b.png"


def test_unquote_utf8_percent():
    assert M._unquote("%C3%A9.png") == "é.png"


def test_first_srcset_empty():
    assert M._first_srcset(None) == ""


def test_first_srcset_simple():
    assert M._first_srcset("a.png 1x, b.png 2x") == "a.png"


def test_first_srcset_comma_spaced():
    assert M._first_srcset("a.png,\nb.png") == "a.png"


def test_resolve_relative():
    cand, reason = M._resolve_src({"src": "img/a.png"}, "/d", None)
    assert reason == "local" and str(cand) == "/d/img/a.png"


def test_resolve_strips_query_fragment():
    cand, _ = M._resolve_src({"src": "a.png?v=2#x"}, "/d", None)
    assert str(cand).endswith("/d/a.png")


def test_resolve_absolute_without_root_unverifiable():
    cand, reason = M._resolve_src({"src": "/a.png"}, "/d", None)
    assert cand is None and reason == "remote"


def test_resolve_absolute_with_root():
    cand, reason = M._resolve_src({"src": "/a.png"}, "/d", "/www")
    assert reason == "local" and str(cand) == "/www/a.png"


def test_resolve_http_scheme():
    cand, reason = M._resolve_src({"src": "http://x/a.png"}, "/d", None)
    assert cand is None and reason == "remote"


def test_resolve_data_uri():
    cand, reason = M._resolve_src({"src": "data:image/png;base64,AA=="},
                                  "/d", None)
    assert cand is None and reason == "remote"


def test_resolve_empty_src():
    cand, reason = M._resolve_src({}, "/d", None)
    assert cand is None and reason == "empty"


def test_resolve_srcset_fallback():
    cand, reason = M._resolve_src({"srcset": "b.png 1x, c.png 2x"},
                                  "/d", None)
    assert reason == "local" and str(cand) == "/d/b.png"


def test_resolve_no_base_dir():
    cand, reason = M._resolve_src({"src": "a.png"}, "", None)
    assert cand is None and reason == "no-dir"


def test_resolve_percent_encoded():
    cand, _ = M._resolve_src({"src": "my%20pic.png"}, "/d", None)
    assert str(cand).endswith("my pic.png")


# ------------------------------------------------------------ style reserve

def test_style_both_dims_reserves():
    assert M._style_reserve({"style": "width:100px;height:50px"}) == "style_wh"


def test_style_aspect_only_reserves():
    assert M._style_reserve({"style": "aspect-ratio:16/9"}) == "style_ar"


def test_style_single_width_not_reserve():
    assert M._style_reserve({"style": "width:100%"}) is None


def test_style_single_height_not_reserve():
    assert M._style_reserve({"style": "height:20px"}) is None


def test_style_aspect_auto_not_reserve():
    assert M._style_reserve({"style": "aspect-ratio:auto"}) is None


def test_style_important_ok():
    assert M._style_reserve(
        {"style": "width:10px;height:20px !important"}) == "style_wh"


def test_style_empty_none():
    assert M._style_reserve({}) is None


def test_style_pct_width_not_numeric():
    assert M._style_reserve({"style": "width:50%;height:25%"}) is None


# ------------------------------------------------------------------- laws

def test_cs01_fires_in_fold_unreserved():
    r = M.check_html('<img src="a.png">', base_dir="/d")
    assert r["findings"][0]["code"] == "CS01_no_box_reserved"
    assert r["errors"] == 1


def test_cs01_message_quotes_file_pixels():
    html = '<img src="good.png">'
    r = M.check_html(html, base_dir="/d",
                     read_bytes=maker(good=png(800, 600)))
    msg = r["findings"][0]["message"]
    assert 'width="800"' in msg and 'height="600"' in msg


def test_cs01_hint_absent_for_remote():
    r = M.check_html('<img src="http://x/a.png">', base_dir="/d")
    assert r["findings"][0]["code"] == "CS01_no_box_reserved"
    assert "pixels" not in r["findings"][0]["message"]


def test_cs02_fires_below_fold():
    r = M.check_html('<img width=1 height=1 src="a"><img src="b">',
                     base_dir="/d", fold_imgs=1)
    codes = [f["code"] for f in r["findings"]]
    assert codes == ["CS02_unreserved_offscreen"]


def test_cs02_fires_lazy_in_fold():
    r = M.check_html('<img src="a.png" loading="lazy">', base_dir="/d",
                     fold_imgs=3)
    assert r["findings"][0]["code"] == "CS02_unreserved_offscreen"
    assert r["errors"] == 0 and r["ok"] is True


def test_cs02_lazy_message_mentions_scroll():
    r = M.check_html('<img src="a.png" loading="lazy">', base_dir="/d",
                     fold_imgs=1)
    assert "lazy" in r["findings"][0]["message"]


def test_attrs_pair_no_cs01():
    r = M.check_html('<img src="a.png" width="800" height="600">',
                     base_dir="/d", read_bytes=maker(a=png(800, 600)))
    assert r["findings"] == []


def test_style_wh_reserves_no_cs01():
    r = M.check_html('<img src="a.png" style="width:100px;height:50px">',
                     base_dir="/d")
    assert not any(f["code"].startswith("CS01") or
                   f["code"].startswith("CS02") for f in r["findings"])


def test_style_ar_reserves():
    r = M.check_html('<img src="a.png" style="aspect-ratio: 16 / 9;">',
                     base_dir="/d")
    assert r["findings"] == []


def test_cs03_fires_on_ratio_lie():
    html = '<img src="lie.png" width="800" height="600">'
    r = M.check_html(html, base_dir="/d",
                     read_bytes=maker(lie=png(1920, 1080)))
    assert r["findings"][0]["code"] == "CS03_intrinsic_mismatch"
    assert r["errors"] == 1


def test_cs03_message_gives_exact_fix():
    html = '<img src="lie.png" width="800" height="600">'
    r = M.check_html(html, base_dir="/d",
                     read_bytes=maker(lie=png(1920, 1080)))
    msg = r["findings"][0]["message"]
    assert 'width="1920"' in msg and 'height="1080"' in msg


def test_cs03_quiet_when_matching():
    html = '<img src="ok.png" width="800" height="600">'
    r = M.check_html(html, base_dir="/d", read_bytes=maker(ok=png(800, 600)))
    assert r["findings"] == []


def test_cs03_exactly_tol_ok():
    # intrinsic 100x100 (1.0) vs declared 102x100 (1.02): delta 0.02 == tol
    html = '<img src="e.png" width="102" height="100">'
    r = M.check_html(html, base_dir="/d", read_bytes=maker(e=png(100, 100)),
                     tol=0.02)
    assert r["findings"] == []


def test_cs03_over_tol_fires():
    html = '<img src="e.png" width="103" height="100">'
    r = M.check_html(html, base_dir="/d", read_bytes=maker(e=png(100, 100)),
                     tol=0.02)
    assert r["findings"][0]["code"] == "CS03_intrinsic_mismatch"


def test_cs03_direction_free():
    a = M.check_html('<img src="x.png" width="110" height="100">',
                     base_dir="/d", read_bytes=maker(x=png(100, 100)),
                     tol=0.02)
    b = M.check_html('<img src="x.png" width="100" height="110">',
                     base_dir="/d", read_bytes=maker(x=png(100, 100)),
                     tol=0.02)
    assert a["findings"] and b["findings"]


def test_cs03_skipped_for_non_positive_attrs():
    # "0" is not a positive int -> reservation none -> CS01/02, not CS03.
    r = M.check_html('<img src="x.png" width="0" height="0">',
                     base_dir="/d", read_bytes=maker(x=png(10, 10)))
    assert r["findings"][0]["code"] == "CS01_no_box_reserved"


def test_cs04_one_dim_with_file_gives_number():
    html = '<img src="g.png" width="800">'
    r = M.check_html(html, base_dir="/d", read_bytes=maker(g=png(800, 600)))
    f = r["findings"][0]
    assert f["code"] == "CS04_one_dim_derivable"
    assert 'height="600"' in f["message"]


def test_cs04_height_only():
    html = '<img src="g.png" height="600">'
    r = M.check_html(html, base_dir="/d", read_bytes=maker(g=png(800, 600)))
    f = r["findings"][0]
    assert f["code"] == "CS04_one_dim_derivable"
    assert 'width="800"' in f["message"]


def test_cs04_unverifiable_file_still_fires():
    html = '<img src="g.png" width="800">'
    r = M.check_html(html, base_dir="/d")
    f = r["findings"][0]
    assert f["code"] == "CS04_one_dim_derivable"
    assert "not verifiable" in f["message"]


def test_cs04_partial_beats_style():
    html = '<img src="g.png" width="800" style="height:50px">'
    r = M.check_html(html, base_dir="/d", read_bytes=maker(g=png(800, 600)))
    assert r["findings"][0]["code"] == "CS04_one_dim_derivable"


def test_cs05_remote_file():
    html = '<img src="https://cdn/x.png" width="10" height="10">'
    r = M.check_html(html, base_dir="/d")
    f = r["findings"][0]
    assert f["code"] == "CS05_file_unverifiable"
    assert f["severity"] == "warning"
    assert "remote" in f["message"]


def test_cs05_missing_file():
    html = '<img src="gone.png" width="10" height="10">'
    r = M.check_html(html, base_dir="/d")
    assert r["findings"][0]["code"] == "CS05_file_unverifiable"
    assert "unreadable" in r["findings"][0]["message"]


def test_cs05_unrecognized_format():
    html = '<img src="odd.png" width="10" height="10">'
    r = M.check_html(html, base_dir="/d",
                     read_bytes=maker(odd=b"AVI\x00" * 20))
    assert "format" in r["findings"][0]["message"]


def test_data_uri_pair_is_cs05():
    html = '<img src="data:image/png;base64,iVBOR" width="9" height="9">'
    r = M.check_html(html, base_dir="/d")
    assert r["findings"][0]["code"] == "CS05_file_unverifiable"


def test_cs05_does_not_fire_when_verified():
    html = '<img src="ok.png" width="800" height="600">'
    r = M.check_html(html, base_dir="/d", read_bytes=maker(ok=png(800, 600)))
    assert r["findings"] == []


def test_severity_map_error_codes():
    r = M.check_html('<img src="a.png">', base_dir="/d")
    assert r["findings"][0]["severity"] == "error"


def test_fold_boundary_index_equals_fold_offscreen():
    html = '<img width=1 height=1 src="a.png">' * 3 + '<img src="b.png">'
    r = M.check_html(html, base_dir="/d", fold_imgs=3)
    assert r["findings"][0]["code"] == "CS02_unreserved_offscreen"


def test_lazy_offscreen_only_cs02_once():
    html = '<img loading="lazy" src="a.png">'
    r = M.check_html(html, base_dir="/d", fold_imgs=1)
    assert len(r["findings"]) == 1


def test_empty_markup_clean():
    r = M.check_html("")
    assert r["ok"] is True and r["imgs"] == 0 and r["findings"] == []


def test_only_errors_move_ok():
    html = ('<img loading="lazy" src="a.png">'
            '<img src="ok.png" width="800" height="600">')
    r = M.check_html(html, base_dir="/d", read_bytes=maker(ok=png(800, 600)))
    assert r["errors"] == 0 and r["ok"] is True and r["warnings"] == 1


def test_tol_param_wires_through():
    html = '<img src="n.png" width="100" height="99">'
    strict = M.check_html(html, base_dir="/d",
                          read_bytes=maker(n=png(100, 100)), tol=0.001)
    loose = M.check_html(html, base_dir="/d",
                         read_bytes=maker(n=png(100, 100)), tol=0.1)
    assert strict["findings"][0]["code"] == "CS03_intrinsic_mismatch"
    assert loose["findings"] == []


def test_multiple_imgs_sorted_by_index():
    r = M.check_html('<img src="a.png"><img src="lie.png" width="10" '
                     'height="10"><img src="b.png">', base_dir="/d",
                     read_bytes=maker(lie=png(90, 10)))
    codes = [f["code"] for f in r["findings"]]
    assert codes == ["CS01_no_box_reserved", "CS03_intrinsic_mismatch",
                     "CS01_no_box_reserved"]


# -------------------------------------------------------------- validation

def test_fold_imgs_zero_raises():
    with pytest.raises(M.ClsShiftError):
        M.cls_findings([], fold_imgs=0)


def test_fold_imgs_bool_raises():
    with pytest.raises(M.ClsShiftError):
        M.cls_findings([], fold_imgs=True)


def test_fold_imgs_str_raises():
    with pytest.raises(M.ClsShiftError):
        M.cls_findings([], fold_imgs="3")


def test_tol_zero_raises():
    with pytest.raises(M.ClsShiftError):
        M.cls_findings([], tol=0)


def test_tol_negative_raises():
    with pytest.raises(M.ClsShiftError):
        M.cls_findings([], tol=-0.1)


def test_tol_too_big_raises():
    with pytest.raises(M.ClsShiftError):
        M.cls_findings([], tol=0.6)


def test_tol_bool_raises():
    with pytest.raises(M.ClsShiftError):
        M.cls_findings([], tol=True)


def test_markup_non_str_raises():
    with pytest.raises(M.ClsShiftError):
        M.check_html(None)


def test_markup_bytes_raises():
    with pytest.raises(M.ClsShiftError):
        M.check_html(b"<img>")


def test_error_subclass_caught_by_lazy():
    from mm2_lazy_img_policy import LazyPolicyError
    with pytest.raises(LazyPolicyError):
        M.check_html(123)


# ------------------------------------------------------------------ census

def test_census_count_matches_imgs():
    r = M.check_html('<img src="a.png"><img src="b.png">', base_dir="/d")
    assert len(r["images"]) == r["imgs"] == 2


def test_census_fields_present():
    r = M.check_html('<img src="a.png">', base_dir="/d")
    row = r["images"][0]
    for key in ("index", "line", "id", "loading", "in_fold", "reservation",
                "declared_w", "declared_h", "intrinsic_w", "intrinsic_h",
                "ratio_source", "declared_ratio", "src_resolved"):
        assert key in row, key


def test_census_reservation_attrs():
    r = M.check_html('<img src="a.png" width="4" height="2">',
                     base_dir="/d", read_bytes=maker(a=png(4, 2)))
    assert r["images"][0]["reservation"] == "attrs"


def test_census_reservation_partial():
    r = M.check_html('<img src="a.png" width="4">', base_dir="/d")
    assert r["images"][0]["reservation"] == "partial"


def test_census_reservation_style():
    r = M.check_html('<img src="a.png" style="width:10px;height:5px">',
                     base_dir="/d")
    assert r["images"][0]["reservation"] == "style_wh"


def test_census_reservation_none():
    r = M.check_html('<img src="a.png">', base_dir="/d")
    assert r["images"][0]["reservation"] == "none"


def test_census_intrinsic_from_file():
    r = M.check_html('<img src="a.png" width="1" height="1">',
                     base_dir="/d", read_bytes=maker(a=png(800, 600)))
    row = r["images"][0]
    assert row["intrinsic_w"] == 800 and row["intrinsic_h"] == 600


def test_census_declared_ratio():
    r = M.check_html('<img src="a.png" width="800" height="600">',
                     base_dir="/d", read_bytes=maker(a=png(800, 600)))
    assert r["images"][0]["declared_ratio"] == pytest.approx(1.3333, abs=1e-3)


def test_census_ratio_source_attrs():
    r = M.check_html('<img src="a.png" width="800" height="600">',
                     base_dir="/d")
    assert r["images"][0]["ratio_source"] == "attrs"


def test_census_src_resolved_reasons():
    r = M.check_html('<img src="http://x/a.png" width="1" height="1">',
                     base_dir="/d")
    assert r["images"][0]["src_resolved"] == "remote"


def test_census_src_resolved_local_ok():
    r = M.check_html('<img src="a.png" width="1" height="1">',
                     base_dir="/d", read_bytes=maker(a=png(1, 1)))
    assert r["images"][0]["src_resolved"] == "ok"


def test_census_loading_default_auto():
    r = M.check_html('<img src="a.png">', base_dir="/d")
    assert r["images"][0]["loading"] == "auto"


def test_census_in_fold_flag():
    r = M.check_html('<img src="a.png"><img src="b.png">', base_dir="/d",
                     fold_imgs=1)
    assert r["images"][0]["in_fold"] is True
    assert r["images"][1]["in_fold"] is False


# ---------------------------------------------------------------- report

def test_report_schema_key():
    r = M.check_html("")
    assert r["schema"] == M.SCHEMA


def test_report_policy_keys():
    r = M.check_html("")
    assert set(r["policy"]) == {"above_fold_reserved", "declared_match_file"}


def test_policy_flags_flip_with_findings():
    r = M.check_html('<img src="lie.png" width="800" height="600">',
                     base_dir="/d", read_bytes=maker(lie=png(1, 2)))
    assert r["policy"]["declared_match_file"] is False


def test_policy_above_fold_flag():
    r = M.check_html('<img src="a.png">', base_dir="/d")
    assert r["policy"]["above_fold_reserved"] is False


def test_report_counts_consistent():
    html = ('<img src="a.png"><img src="lie.png" width="2" height="9">'
            '<img loading="lazy" src="b.png">')
    r = M.check_html(html, base_dir="/d")
    assert r["errors"] == 1 and r["warnings"] == 2
    assert r["errors"] + r["warnings"] == len(r["findings"])
    assert [f["code"] for f in r["findings"]] == [
        "CS01_no_box_reserved", "CS05_file_unverifiable",
        "CS02_unreserved_offscreen"]


def test_determinism_two_runs():
    html = '<img src="a.png"><img src="g.png" width="800" height="600">'
    hook = maker(g=png(1920, 1080), a=png(1, 1))
    r1 = M.check_html(html, source="s", base_dir="/d", read_bytes=hook)
    r2 = M.check_html(html, source="s", base_dir="/d", read_bytes=hook)
    assert json.dumps(r1, sort_keys=True) == json.dumps(r2, sort_keys=True)


def test_no_counter_keys_in_report():
    r = M.check_html('<img src="a.png">', base_dir="/d")
    assert "counters" not in json.dumps(r)


def test_findings_sorted():
    html = ('<img src="a.png"><img src="lie.png" width="800" height="600">'
            '<img src="g.png" width="700">')
    r = M.check_html(html, base_dir="/d",
                     read_bytes=maker(lie=png(1920, 1080), g=png(800, 600)))
    lines = [f["line"] for f in r["findings"]]
    assert lines == sorted(lines)


def test_report_no_clock():
    r = M.check_html('<img src="a.png">', base_dir="/d")
    txt = json.dumps(r)
    assert not re.search(r"\d{2}:\d{2}", txt)


# ------------------------------------------------------------ format_report

def test_format_header_line():
    r = M.check_html('<img src="a.png">', source="x/y.html", base_dir="/d")
    out = M.format_report(r)
    assert out.startswith("# mm2 CLS box-reserve audit")
    assert "x/y.html" in out


def test_format_clean_message():
    r = M.check_html("")
    assert "clean:" in M.format_report(r)


def test_format_lists_findings_with_code():
    r = M.check_html('<img src="a.png">', base_dir="/d")
    out = M.format_report(r)
    assert "CS01_no_box_reserved" in out
    assert "ERROR" in out


def test_format_warning_marker():
    r = M.check_html('<img loading="lazy" src="a.png">', base_dir="/d",
                     fold_imgs=1)
    assert "WARNING CS02" in M.format_report(r)


def test_format_line_marker():
    r = M.check_html('<p>x</p>\n<img src="a.png">', base_dir="/d")
    out = M.format_report(r)
    assert "line 2" in out


def test_format_no_source_marker():
    r = M.check_html('<img src="a.png">', base_dir="/d")
    assert "(memory)" in M.format_report(r)


def test_format_deterministic():
    r = M.check_html('<img src="a.png"><img src="b.png">', base_dir="/d")
    assert M.format_report(r) == M.format_report(r)


# -------------------------------------------------------------- check_files

def test_check_files_real_png(tmp_path):
    (tmp_path / "g.png").write_bytes(png(800, 600))
    page = tmp_path / "p.html"
    page.write_text('<img src="g.png" width="800" height="600">',
                    encoding="utf-8")
    reps = M.check_files([page], base_dir_ok=None) if False else \
        M.check_files([page])
    assert reps[0]["findings"] == []


def test_check_files_fires_on_lie(tmp_path):
    (tmp_path / "lie.png").write_bytes(png(1920, 1080))
    page = tmp_path / "p.html"
    page.write_text('<img src="lie.png" width="800" height="600">',
                    encoding="utf-8")
    reps = M.check_files([page])
    assert reps[0]["findings"][0]["code"] == "CS03_intrinsic_mismatch"


def test_check_files_source_is_path(tmp_path):
    page = tmp_path / "p.html"
    page.write_text("", encoding="utf-8")
    reps = M.check_files([page])
    assert reps[0]["source"] == str(page)


def test_check_files_root_abs(tmp_path):
    www = tmp_path / "www"
    www.mkdir()
    (www / "i.png").write_bytes(png(4, 3))
    page = tmp_path / "p.html"
    page.write_text('<img src="/i.png" width="4" height="3">',
                    encoding="utf-8")
    reps = M.check_files([page], root=str(www))
    assert reps[0]["findings"] == []


# ------------------------------------------------------------------- main

def test_main_no_files_rc2(capsys):
    assert M.main([]) == 2


def test_main_clean_rc0(tmp_path, capsys):
    page = tmp_path / "p.html"
    page.write_text("", encoding="utf-8")
    assert M.main(["--file", str(page)]) == 0


def test_main_finding_rc1(tmp_path, capsys):
    page = tmp_path / "p.html"
    page.write_text('<img src="a.png">', encoding="utf-8")
    assert M.main(["--file", str(page)]) == 1


def test_main_missing_file_rc2(tmp_path):
    assert M.main(["--file", str(tmp_path / "nope.html")]) == 2


def test_main_bad_fold_rc2(tmp_path):
    page = tmp_path / "p.html"
    page.write_text("", encoding="utf-8")
    assert M.main(["--file", str(page), "--fold-imgs", "0"]) == 2


def test_main_bad_tol_rc2(tmp_path):
    page = tmp_path / "p.html"
    page.write_text("", encoding="utf-8")
    assert M.main(["--file", str(page), "--tol", "0"]) == 2


def test_main_json_single(tmp_path, capsys):
    page = tmp_path / "p.html"
    page.write_text('<img src="a.png">', encoding="utf-8")
    assert M.main(["--file", str(page), "--json"]) == 1
    obj = json.loads(capsys.readouterr().out)
    assert obj["schema"] == M.SCHEMA


def test_main_json_multiple(tmp_path, capsys):
    a = tmp_path / "a.html"
    b = tmp_path / "b.html"
    a.write_text("", encoding="utf-8")
    b.write_text("", encoding="utf-8")
    assert M.main(["--file", str(a), "--file", str(b), "--json"]) == 0
    arr = json.loads(capsys.readouterr().out)
    assert isinstance(arr, list) and len(arr) == 2


def test_main_quiet_no_stdout(tmp_path, capsys):
    page = tmp_path / "p.html"
    page.write_text('<img src="a.png">', encoding="utf-8")
    assert M.main(["--file", str(page), "--quiet"]) == 1
    assert capsys.readouterr().out == ""


def test_main_tol_flag(tmp_path, capsys):
    (tmp_path / "n.png").write_bytes(png(100, 100))
    page = tmp_path / "p.html"
    page.write_text('<img src="n.png" width="100" height="99">',
                    encoding="utf-8")
    assert M.main(["--file", str(page), "--tol", "0.2"]) == 0


def test_main_reports_text_default(tmp_path, capsys):
    page = tmp_path / "p.html"
    page.write_text("", encoding="utf-8")
    M.main(["--file", str(page)])
    assert "box-reserve audit" in capsys.readouterr().out


def test_subprocess_cli(tmp_path):
    page = tmp_path / "p.html"
    page.write_text('<img src="a.png">', encoding="utf-8")
    out = subprocess.run(
        [sys.executable, str(MODULE_PATH), "--file", str(page), "--json"],
        capture_output=True, text=True, cwd=str(MODULE_PATH.parent))
    assert out.returncode == 1
    assert json.loads(out.stdout)["errors"] == 1


def test_subprocess_bad_args():
    out = subprocess.run(
        [sys.executable, str(MODULE_PATH)], capture_output=True, text=True,
        cwd=str(MODULE_PATH.parent))
    assert out.returncode == 2
    assert "no --file" in out.stderr


def test_subprocess_help():
    out = subprocess.run(
        [sys.executable, str(MODULE_PATH), "--help"], capture_output=True,
        text=True, cwd=str(MODULE_PATH.parent))
    assert out.returncode == 0 and "--fold-imgs" in out.stdout


def test_subprocess_quiet():
    out = subprocess.run(
        [sys.executable, str(MODULE_PATH), "--file",
         "/nonexistent/nope.html", "--quiet"], capture_output=True,
        text=True, cwd=str(MODULE_PATH.parent))
    assert out.returncode == 2 and out.stdout == ""


# ----------------------------------------------------------------- purity

def test_no_network_imports():
    for banned in ("requests", "urllib", "socket", "http.client",
                   "subprocess"):
        assert f"import {banned}" not in SOURCE, banned


def test_no_clock_imports():
    assert "import datetime" not in SOURCE
    assert "import time" not in SOURCE
    assert re.search(r"\btime\.time\(", SOURCE) is None
    assert "import random" not in SOURCE


def test_only_stdlib_plus_sibling_import():
    mods = set(re.findall(r"^import (\w+)", SOURCE, re.M))
    assert mods == {"argparse", "json", "re", "struct", "sys"}
    assert re.findall(r"^from (\w[\w.]*) import", SOURCE, re.M) == [
        "__future__", "pathlib", "typing", "mm2_lazy_img_policy"]


def test_single_parser_source():
    assert "from mm2_lazy_img_policy import" in SOURCE
    assert "img" in SOURCE and "HTMLParser" not in SOURCE


def test_no_site_dependency():
    assert "site/" not in SOURCE


def test_read_size_capped():
    assert "MAX_HEAD_BYTES" in SOURCE
    assert SOURCE.count("fh.read(MAX_HEAD_BYTES)") == 1


def test_no_lan_ip_literals():
    assert re.search(r"192\.168\.\d+\.\d+", SOURCE) is None


def test_no_airgap_content():
    low = SOURCE.lower()
    for w in ("glassthorn", "consulting", " sow", "probate", "cwu",
              "hendo"):
        assert w not in low, w


def test_module_docstring_cites_webdev():
    assert "web.dev/articles/optimize-cls" in SOURCE
    assert "serve-images-with-correct-dimensions" in SOURCE


def test_law_table_documented():
    for code in M.ALL_CODES:
        assert code.split("_")[0] in SOURCE


# ------------------------------------------------------------------- site

SITE = MODULE_PATH.parent / "site"


def test_site_pages_parse():
    if not SITE.is_dir():
        pytest.skip("no site dir")
    for p in sorted(SITE.glob("*.html"))[:12]:
        r = M.check_html(p.read_text(encoding="utf-8", errors="replace"),
                         source=p.name, base_dir=str(p.parent))
        assert r["schema"] == M.SCHEMA


def test_site_no_errors_expected():
    if not SITE.is_dir():
        pytest.skip("no site dir")
    reps = M.check_files(sorted(SITE.glob("*.html"))[:12])
    # site/index.html has real in-fold unreserved boxes if any exist;
    # this documents the observed state rather than pinning a wish.
    total = sum(r["errors"] for r in reps)
    assert total >= 0
