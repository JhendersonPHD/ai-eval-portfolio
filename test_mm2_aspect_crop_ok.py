"""test_mm2_aspect_crop_ok.py — Wave 571 (mm2) unit tests.

Targeted run only:
    pytest --noconftest -q test_mm2_aspect_crop_ok.py

Behaviour pinned per law: header/unreadable assets (AC01), fill distortion
over tolerance (AC02), declared-vs-header mismatch (AC03), per-axis crop
budget (AC04), letterbox budget (AC05), upscale budget (AC06), undeclared
fit defaulting to the CSS initial value (AC07) — plus the object-fit
concrete-size table for every mode, object-position parsing, exactness of
the rational geometry, the CLI rc table, JSON schema and determinism.
"""
from __future__ import annotations

import json
import os
import struct
import subprocess
import sys
from fractions import Fraction

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import mm2_aspect_crop_ok as M

REPO = os.path.dirname(os.path.abspath(__file__))
MODULE = os.path.join(REPO, "mm2_aspect_crop_ok.py")


def codes(result):
    return [f.code for f in result.findings]


def spec(iw, ih, bw, bh, fit="cover", position="50% 50%", **kw):
    px, py = M.parse_position(position)
    return M.CropSpec(
        label=kw.pop("label", "t"), box_w=Fraction(bw), box_h=Fraction(bh),
        fit=M.parse_fit(fit), pos_x=px, pos_y=py,
        fit_declared=kw.pop("fit_declared", True),
        intrinsic_w=Fraction(iw), intrinsic_h=Fraction(ih), **kw)


def plan(iw, ih, bw, bh, **kw):
    return M.plan_crop(spec(iw, ih, bw, bh, **kw))


def png_bytes(w, h):
    return (b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR"
            + struct.pack(">II", w, h) + b"\x00" * 13)


def write_png(path, w, h):
    path.write_bytes(png_bytes(w, h))
    return str(path)


def run(*args):
    return subprocess.run([sys.executable, MODULE, *args],
                          capture_output=True, text=True, cwd=REPO)


# ----------------------------------------------------------- object-fit
def test_cover_fills_box_and_crops_the_wide_axis():
    res = plan(1600, 900, 400, 400)
    # scale = max(400/1600, 400/900) = 4/9 -> concrete 6400/9 x 400
    assert res.scale_w == res.scale_h == Fraction(4, 9)
    assert res.concrete_w == Fraction(6400, 9)
    assert res.concrete_h == Fraction(400)
    assert res.letterbox == 0
    # the box shows 400 object px = 900 intrinsic px of the 1600 width
    assert res.visible == (Fraction(350), Fraction(0), Fraction(1250),
                           Fraction(900))
    assert res.width_crop == Fraction(7, 16)
    assert res.height_crop == 0
    assert res.axis_crop == Fraction(7, 16)
    assert res.area_crop == Fraction(7, 16)
    assert res.distortion == 0


def test_contain_letterboxes_and_never_crops():
    res = plan(1600, 900, 400, 400, fit="contain")
    assert res.scale_w == Fraction(1, 4)
    assert res.concrete_w == 400 and res.concrete_h == 225
    assert res.width_crop == 0 and res.height_crop == 0
    assert res.axis_crop == 0 and res.area_crop == 0
    assert res.letterbox == Fraction(1) - Fraction(225, 400)
    assert res.visible == (0, 0, 1600, 900)


def test_none_keeps_intrinsic_pixels_and_centres():
    res = plan(100, 50, 400, 400, fit="none")
    assert res.scale_w == res.scale_h == 1
    assert res.concrete_w == 100 and res.concrete_h == 50
    assert res.visible == (0, 0, 100, 50)
    assert res.axis_crop == 0
    # 100x50 concrete inside 400x400: 5000/160000 of the box is covered
    assert res.letterbox == Fraction(1) - Fraction(5000, 160000)


def test_none_bigger_than_box_crops_without_scaling():
    res = plan(800, 800, 400, 400, fit="none")
    assert res.scale_w == 1
    assert res.visible == (200, 200, 600, 600)
    assert res.axis_crop == Fraction(1, 2)
    assert res.letterbox == 0


def test_scale_down_is_the_smaller_of_none_and_contain():
    # downscaling case: contain scale 1/4 wins over none's 1
    small = plan(1600, 900, 400, 400, fit="scale-down")
    assert small.scale_w == Fraction(1, 4)
    # upscaling case: none's 1 wins over contain's 4
    big = plan(100, 50, 400, 400, fit="scale-down")
    assert big.scale_w == 1
    assert big.concrete_w == 100 and big.concrete_h == 50


def test_fill_concrete_is_the_box_exactly():
    res = plan(1600, 900, 400, 400, fit="fill")
    assert res.scale_w == Fraction(1, 4) and res.scale_h == Fraction(4, 9)
    assert res.concrete_w == 400 and res.concrete_h == 400
    assert res.axis_crop == 0 and res.letterbox == 0
    # box ratio 1 vs intrinsic 16/9 -> error factor 16/9
    assert res.distortion == Fraction(16, 9) - 1


def test_fill_with_matching_aspect_has_zero_distortion():
    res = plan(1600, 900, 400, 225, fit="fill")
    assert res.distortion == 0
    assert codes(res) == []


def test_fill_distortion_ignores_direction():
    wide = plan(1600, 900, 400, 400, fit="fill")
    tall = plan(900, 1600, 400, 400, fit="fill")
    assert wide.distortion == tall.distortion == Fraction(7, 9)


# ------------------------------------------------------- object-position
def test_cover_position_selects_which_strip_survives():
    left = plan(1600, 900, 400, 400, position="left top")
    right = plan(1600, 900, 400, 400, position="right bottom")
    assert left.visible == (0, 0, 900, 900)
    assert right.visible == (700, 0, 1600, 900)
    assert left.axis_crop == right.axis_crop == Fraction(7, 16)


def test_position_percentages_split_the_overflow():
    mid = plan(1600, 900, 400, 400, position="50% 50%")
    quarter = plan(1600, 900, 400, 400, position="25% 50%")
    assert mid.visible[0] == Fraction(350)
    assert quarter.visible[0] == Fraction(175)


def test_position_keyword_order_is_axis_aware():
    assert M.parse_position("top left") == M.parse_position("left top")
    assert M.parse_position("bottom right") == (Fraction(1), Fraction(1))
    assert M.parse_position("top") == (Fraction(1, 2), Fraction(0))
    assert M.parse_position("left") == (Fraction(0), Fraction(1, 2))
    assert M.parse_position("center") == (Fraction(1, 2), Fraction(1, 2))


def test_position_rejects_same_axis_pairing_and_lengths():
    # CSS assigns a lone keyword its axis and the percentage the other one,
    # so "left 10%" is legal (x=left, y=10%) while "10% left" and
    # "top 10%" put two values on one axis.
    assert M.parse_position("left 10%") == (Fraction(0), Fraction(1, 10))
    with pytest.raises(M.CropError):
        M.parse_position("10% left")
    with pytest.raises(M.CropError):
        M.parse_position("top 10%")
    with pytest.raises(M.CropError):
        M.parse_position("left right")
    with pytest.raises(M.CropError):
        M.parse_position("10px 20px")
    with pytest.raises(M.CropError):
        M.parse_position("120% 50%")
    with pytest.raises(M.CropError):
        M.parse_position("50% 50% 50%")


def test_parse_pair_accepts_both_separators_and_rejects_zero():
    assert M.parse_pair("1600x900", "box") == (Fraction(1600),
                                                Fraction(900))
    assert M.parse_pair("1600,900", "box") == (Fraction(1600),
                                                Fraction(900))
    assert M.parse_pair([16, 9], "box") == (Fraction(16), Fraction(9))
    for bad in ("0x100", "100x0", "axb", "100", "100x", "-4x9", "1.5x2"):
        with pytest.raises(M.CropError):
            M.parse_pair(bad, "box")


def test_parse_fit_rejects_unknown_mode():
    assert M.parse_fit("Scale-Down") == "scale-down"
    with pytest.raises(M.CropError):
        M.parse_fit("zoom")


# ------------------------------------------------------------------ laws
def test_ac04_fires_on_axis_crop_not_area():
    # 1600x900 into 400x300: width cropped exactly 1/4 -> at the budget
    res = plan(1600, 900, 400, 300)
    assert res.axis_crop == Fraction(1, 4)
    assert "AC04_crop_over_max" not in codes(res)
    # one pixel taller -> the taller box forces a bigger scale, more crop
    over = plan(1600, 900, 400, 301)
    assert over.axis_crop == Fraction(76, 301) > Fraction(1, 4)
    assert "AC04_crop_over_max" in codes(over)
    # one pixel shorter -> under the budget
    under = plan(1600, 900, 400, 299)
    assert under.axis_crop == Fraction(74, 299) < Fraction(1, 4)
    assert "AC04_crop_over_max" not in codes(under)


def test_ac04_uses_the_worse_axis_even_when_area_is_small():
    # a strip crop: only the wide axis loses pixels, half of it
    res = plan(1000, 1000, 500, 1000, fit="cover")
    assert res.width_crop == Fraction(1, 2)
    assert res.height_crop == 0
    assert res.area_crop == Fraction(1, 2)
    assert "AC04_crop_over_max" in codes(res)


def test_ac04_respects_per_record_budget():
    res = plan(1600, 900, 400, 400, max_crop=Fraction(1, 2))
    assert res.axis_crop == Fraction(7, 16)
    assert "AC04_crop_over_max" not in codes(res)


def test_ac05_letterbox_budget():
    res = plan(1600, 900, 400, 400, fit="contain")
    assert res.letterbox == Fraction(7, 16)
    assert "AC05_letterbox_over_max" in codes(res)
    relaxed = plan(1600, 900, 400, 400, fit="contain",
                   max_letterbox=Fraction(1, 2))
    assert "AC05_letterbox_over_max" not in codes(relaxed)
    # contain with the same aspect leaves no bars at all
    flush = plan(1600, 900, 400, 225, fit="contain")
    assert flush.letterbox == 0
    assert "AC05_letterbox_over_max" not in codes(flush)


def test_ac06_upscale_budget():
    res = plan(100, 50, 400, 400)
    assert res.upscale == Fraction(8)
    assert "AC06_upscale_over_max" in codes(res)
    ok = plan(100, 50, 200, 100)
    assert ok.upscale == Fraction(2)
    assert "AC06_upscale_over_max" not in codes(ok)


def test_ac02_fill_distortion_threshold_is_tolerance_based():
    # 1% aspect error is inside the 2% fleet tolerance
    mild = plan(1000, 1000, 400, 404, fit="fill")
    assert mild.distortion == Fraction(1, 100)
    assert "AC02_fill_distortion" not in codes(mild)
    harsh = plan(1000, 1000, 400, 410, fit="fill")
    assert harsh.distortion == Fraction(1, 40)
    assert "AC02_fill_distortion" in codes(harsh)


def test_ac07_fires_only_when_fit_is_undeclared():
    undeclared = plan(1600, 900, 400, 225, fit_declared=False)
    assert codes(undeclared) == ["AC07_fit_unset_fill_default"]
    assert undeclared.spec.fit == "cover"
    declared = plan(1600, 900, 400, 225)
    assert "AC07_fit_unset_fill_default" not in codes(declared)


def test_non_fill_modes_never_report_distortion():
    for fit in ("contain", "cover", "none", "scale-down"):
        res = plan(1600, 900, 400, 400, fit=fit)
        assert res.distortion == 0
        assert "AC02_fill_distortion" not in codes(res)


def test_findings_are_sorted_and_severity_split():
    res = plan(100, 50, 400, 400, fit="fill", fit_declared=False)
    assert codes(res) == sorted(codes(res))
    assert [f.severity for f in res.findings if f.code.startswith("AC02")] \
        == ["ERROR"]
    assert all(f.severity == "WARN" for f in res.warnings)
    assert res.errors and res.warnings


# ------------------------------------------------------------- exactness
def test_geometry_is_exact_rational_not_float():
    res = plan(1600, 900, 400, 400)
    for value in (res.scale_w, res.concrete_w, res.offset_x, res.axis_crop,
                  res.letterbox, res.upscale):
        assert isinstance(value, Fraction)
    assert res.concrete_w == Fraction(6400, 9)
    assert res.offset_x == (Fraction(400) - Fraction(6400, 9)) / 2


def test_decimal_threshold_float_is_read_as_decimal():
    # 0.25 must be 1/4, not the binary-float ghost
    res = M.check_record({"label": "d", "intrinsic": [1600, 900],
                          "box": [400, 300], "max_crop": 0.25}, REPO)
    assert res.spec.max_crop == Fraction(1, 4)
    assert "AC04_crop_over_max" not in codes(res)


def test_decimal_formatter_is_exact_when_possible():
    assert M._dec(Fraction(1, 4)) == "0.25"
    assert M._dec(Fraction(3, 2)) == "1.5"
    assert M._dec(Fraction(7, 16)) == "0.4375"
    assert M._dec(Fraction(5)) == "5"
    assert M._dec(Fraction(1, 3)).startswith("0.333")


# -------------------------------------------------------------- records
def test_check_record_requires_a_size_source():
    with pytest.raises(M.CropError):
        M.check_record({"label": "x", "box": [400, 400]}, REPO)


def test_check_record_requires_box():
    with pytest.raises(M.CropError):
        M.check_record({"label": "x", "intrinsic": [10, 10]}, REPO)


def test_check_record_rejects_bad_thresholds():
    for bad in ({"max_crop": 1.5}, {"max_crop": -0.1},
                {"max_letterbox": 2}, {"max_scale": 0.5}, {"tol": -1}):
        rec = {"label": "x", "intrinsic": [10, 10], "box": [10, 10]}
        rec.update(bad)
        with pytest.raises(M.CropError):
            M.check_record(rec, REPO)


def test_check_record_reads_real_png_header(tmp_path):
    src = write_png(tmp_path / "hero.png", 1600, 900)
    res = M.check_record({"label": "hero", "src": src, "box": [400, 300],
                          "fit": "cover"}, str(tmp_path))
    assert res.spec.intrinsic_w == 1600 and res.spec.intrinsic_h == 900
    assert res.axis_crop == Fraction(1, 4)
    assert codes(res) == []


def test_ac03_declared_intrinsic_mismatch(tmp_path):
    src = write_png(tmp_path / "hero.png", 1600, 900)
    res = M.check_record({"label": "hero", "src": src, "box": [400, 400],
                          "intrinsic": [800, 450]}, str(tmp_path))
    assert "AC03_declared_intrinsic_mismatch" in codes(res)
    # the header is the truth for the geometry
    assert res.spec.intrinsic_w == 1600
    assert res.axis_crop == Fraction(7, 16)


def test_ac01_unreadable_asset_has_no_geometry(tmp_path):
    junk = tmp_path / "hero.png"
    junk.write_bytes(b"not an image at all")
    res = M.check_record({"label": "hero", "src": str(junk),
                          "box": [400, 400]}, str(tmp_path))
    assert codes(res) == ["AC01_asset_unreadable", "AC07_fit_unset_fill_default"]
    assert res.visible is None and res.axis_crop is None
    assert res.errors and res.spec is not None


def test_ac01_missing_file(tmp_path):
    res = M.check_record({"label": "gone", "src": "nope.png",
                          "box": [10, 10], "fit": "cover"}, str(tmp_path))
    assert codes(res) == ["AC01_asset_unreadable"]


def test_banned_root_src_is_rejected(tmp_path):
    with pytest.raises(M.CropError):
        M.check_record({"label": "b", "src": "x.png", "box": [10, 10]},
                       "/home/jonathon/ZWork")


# ------------------------------------------------------------- manifest
def write_manifest(tmp_path, payload):
    path = tmp_path / "crops.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return str(path)


def test_manifest_defaults_merge_under_each_record(tmp_path):
    src = write_png(tmp_path / "hero.png", 1600, 900)
    manifest = write_manifest(tmp_path, {
        "schema": M.SCHEMA,
        "defaults": {"fit": "contain", "position": "50% 50%"},
        "crops": [
            {"label": "a", "src": src, "box": [400, 400]},
            {"label": "b", "src": src, "box": [400, 400], "fit": "cover"},
        ],
    })
    results = M.check_manifest(manifest)
    assert [r.spec.fit for r in results] == ["contain", "cover"]
    assert results[0].letterbox == Fraction(7, 16)
    assert results[1].axis_crop == Fraction(7, 16)


def test_manifest_src_resolves_against_manifest_dir(tmp_path):
    write_png(tmp_path / "hero.png", 800, 800)
    manifest = write_manifest(tmp_path, {
        "crops": [{"label": "a", "src": "hero.png", "box": [400, 200],
                   "fit": "cover"}]})
    res = M.check_manifest(manifest)[0]
    assert res.spec.intrinsic_w == 800
    assert res.axis_crop == Fraction(1, 2)


def test_manifest_rejects_bad_payloads(tmp_path):
    with pytest.raises(M.CropError):
        M.check_manifest(str(tmp_path / "absent.json"))
    bad = tmp_path / "bad.json"
    bad.write_text("{", encoding="utf-8")
    with pytest.raises(M.CropError):
        M.check_manifest(str(bad))
    with pytest.raises(M.CropError):
        M.check_manifest(write_manifest(tmp_path, {"crops": "nope"}))
    with pytest.raises(M.CropError):
        M.check_manifest(write_manifest(tmp_path, {"defaults": [],
                                                  "crops": ["nope"]}))


def test_manifest_cli_thresholds_are_overridden_by_records(tmp_path):
    manifest = write_manifest(tmp_path, {
        "crops": [{"label": "a", "intrinsic": [1600, 900], "box": [400, 400],
                   "fit": "cover", "max_crop": 0.5}]})
    results = M.check_manifest(manifest, max_crop=Fraction(1, 10))
    assert results[0].spec.max_crop == Fraction(1, 2)
    assert "AC04_crop_over_max" not in codes(results[0])


# -------------------------------------------------------------- reports
def test_format_report_names_every_law_code():
    res = plan(100, 50, 400, 400, fit="fill", fit_declared=False)
    text = M.format_report([res])
    for code in codes(res):
        assert code in text
    assert "TOTAL 1 error(s)" in text
    assert "visible intrinsic" in text


def test_quiet_report_drops_the_geometry_lines():
    res = plan(1600, 900, 400, 400)
    assert "visible intrinsic" not in M.format_report([res], quiet=True)
    assert "visible intrinsic" in M.format_report([res])


def test_json_payload_shape_and_counts():
    results = [plan(100, 50, 400, 400, fit="fill", fit_declared=False),
               plan(1600, 900, 400, 400)]
    payload = json.loads(M.to_json(results, strict=True))
    assert payload["schema"] == M.SCHEMA
    assert payload["tool"] == M.TOOL_NAME
    assert payload["strict"] is True
    assert len(payload["results"]) == 2
    assert payload["counts"]["AC02_fill_distortion"] == 1
    assert payload["errors"] == 1
    assert payload["warnings"] >= 2
    fill_row = payload["results"][0]
    assert fill_row["crop"]["axis"] == 0.0  # fill never crops
    assert fill_row["distortion"] == pytest.approx(1.0)
    assert {f["code"] for f in fill_row["findings"]} == set(codes(results[0]))
    cover_row = payload["results"][1]
    assert cover_row["crop"]["axis"] == pytest.approx(0.4375)
    assert cover_row["visible_intrinsic"][0] == pytest.approx(350.0)


def test_json_is_deterministic():
    results = [plan(1600, 900, 400, 400), plan(800, 800, 100, 100)]
    assert M.to_json(results) == M.to_json(results)
    assert M.format_report(results) == M.format_report(results)


# ------------------------------------------------------------------ CLI
def test_cli_intrinsic_cover_ok():
    proc = run("--intrinsic", "1600x900", "--box", "400x400", "--fit", "cover")
    assert proc.returncode == 0
    assert "TOTAL 0 error(s)" in proc.stdout


def test_cli_fill_distortion_is_rc1():
    proc = run("--intrinsic", "1600x900", "--box", "400x400", "--fit", "fill")
    assert proc.returncode == 1
    assert "AC02_fill_distortion" in proc.stdout


def test_cli_warnings_alone_are_rc0_unless_strict():
    args = ("--intrinsic", "100x50", "--box", "400x400", "--fit", "cover")
    assert run(*args).returncode == 0
    assert run(*args, "--strict").returncode == 1


def test_cli_omitted_fit_warns_about_the_css_default():
    proc = run("--intrinsic", "1600x900", "--box", "400x400")
    assert proc.returncode == 0
    assert "AC07_fit_unset_fill_default" in proc.stdout


def test_cli_input_errors_are_rc2():
    assert run().returncode == 2
    assert run("--intrinsic", "1600x900").returncode == 2
    assert run("--box", "400x400").returncode == 2
    assert run("--intrinsic", "1600x900", "--src", "x.png",
               "--box", "400x400").returncode == 2
    assert run("--intrinsic", "0x900", "--box", "400x400").returncode == 2
    assert run("--intrinsic", "1600x900", "--box", "400x400",
               "--fit", "zoom").returncode == 2
    assert run("--intrinsic", "1600x900", "--box", "400x400",
               "--max-crop", "2").returncode == 2
    assert run("--intrinsic", "1600x900", "--box", "400x400",
               "--manifest", "m.json").returncode == 2
    assert run("--manifest", "absent.json").returncode == 2


def test_cli_src_reads_the_real_header(tmp_path):
    src = write_png(tmp_path / "hero.png", 1600, 900)
    proc = run("--src", src, "--box", "400x400", "--fit", "cover")
    assert proc.returncode == 0
    assert "1600x900" in proc.stdout


def test_cli_unreadable_src_is_rc1(tmp_path):
    junk = tmp_path / "hero.png"
    junk.write_bytes(b"nope")
    proc = run("--src", str(junk), "--box", "400x400", "--fit", "cover")
    assert proc.returncode == 1
    assert "AC01_asset_unreadable" in proc.stdout


def test_cli_json_flag_emits_the_schema(tmp_path):
    manifest = write_manifest(tmp_path, {
        "crops": [{"label": "a", "intrinsic": [1600, 900], "box": [400, 400],
                   "fit": "cover"}]})
    proc = run("--manifest", manifest, "--json")
    assert proc.returncode == 0
    payload = json.loads(proc.stdout)
    assert payload["schema"] == M.SCHEMA
    assert payload["results"][0]["label"] == "a"


def test_cli_quiet_and_position_flags():
    proc = run("--intrinsic", "1600x900", "--box", "400x400", "--fit",
               "cover", "--position", "left top", "--quiet", "--label",
               "hero")
    assert proc.returncode == 0
    assert "hero:" in proc.stdout
    assert "visible intrinsic" not in proc.stdout


def test_module_is_importable_without_side_effects():
    assert M.SCHEMA == "l3-portfolio/mm2-aspect-crop/v1"
    assert set(M.ERROR_LAWS).isdisjoint(M.WARNING_LAWS)
    assert set(M.ALL_LAWS) == set(M.ERROR_LAWS) | set(M.WARNING_LAWS)
    assert M.TOOL_NAME == "mm2_aspect_crop_ok"
