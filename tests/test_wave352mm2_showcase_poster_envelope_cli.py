#!/usr/bin/env python3
"""Offline tests for showcase_poster_envelope_cli.py (W352, mm2_visual_media_qa).

Every fixture is synthetic and written into ``tmp_path`` — no site scan, no
network, no image decode, no clock. Run:
    python3 -m pytest tests/test_wave352mm2_showcase_poster_envelope_cli.py -q
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "showcase_poster_envelope_cli.py"
sys.path.insert(0, str(SCRIPT.parent))

from showcase_poster_envelope_cli import (  # noqa: E402
    DEFAULT_BUDGET_BYTES,
    SURFACES,
    cover_crop,
    main,
    parse_records,
)


def rec(**kw):
    base = {
        "id": "r1",
        "file": "media/videos/r1.webp",
        "format": "webp",
        "width": 1280,
        "height": 720,
        "bytes": 31400,
        "surfaces": ["video_poster"],
    }
    base.update(kw)
    return base


def write_jsonl(path: Path, records, extra_lines=()) -> Path:
    lines = [json.dumps(r) for r in records] + list(extra_lines)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def run(tmp_path, records, extra_lines=(), *argv):
    path = write_jsonl(tmp_path / "assets.jsonl", records, extra_lines)
    return main(["--jsonl", str(path), *argv])


def payload(tmp_path, records, *argv):
    path = write_jsonl(tmp_path / "assets.jsonl", records)
    out = tmp_path / "p.json"
    rc = main(["--jsonl", str(path), "--json-out", str(out), "--json", *argv])
    return rc, json.loads(out.read_text(encoding="utf-8"))


def laws(p):
    return sorted(f["law"] for f in p["findings"])


def laws_for(p, rid):
    return sorted(f["law"] for f in p["findings"] if f["id"] == rid)


# ---------------------------------------------------------------- crop maths
def test_cover_crop_exact_ratio_loses_nothing():
    c = cover_crop(1280, 720, 16 / 9)
    assert c["loss_axis"] == "none"
    assert c["lost_px"] == 0 and c["loss_frac"] == 0.0
    assert (c["visible_w"], c["visible_h"]) == (1280, 720)


def test_cover_crop_wide_source_cuts_width():
    # 2:1 asset shown at 1.91:1 -> the sides are cropped.
    c = cover_crop(1280, 640, 1.91)
    assert c["loss_axis"] == "width"
    assert c["visible_h"] == 640
    assert c["visible_w"] == pytest.approx(640 * 1.91)
    assert c["lost_px"] == pytest.approx(1280 - 640 * 1.91)
    assert c["loss_frac"] == pytest.approx(c["lost_px"] / 1280)


def test_cover_crop_tall_source_cuts_height():
    # 16:9 asset shown at 2:1 -> top/bottom are cropped.
    c = cover_crop(1280, 720, 2.0)
    assert c["loss_axis"] == "height"
    assert c["visible_w"] == 1280
    assert c["visible_h"] == pytest.approx(640)
    assert c["loss_frac"] == pytest.approx(80 / 720)


def test_cover_crop_loss_frac_is_one_axis_fraction():
    # Sanity: the fraction is of the cut axis, never of the surviving area.
    c = cover_crop(1000, 1000, 2.0)
    assert c["loss_axis"] == "height"
    assert c["loss_frac"] == pytest.approx(0.5)
    assert c["visible_w"] == 1000 and c["visible_h"] == pytest.approx(500)


# ------------------------------------------------------------------- E1 / E2
def test_clean_video_poster_record_has_no_findings(tmp_path):
    rc, p = payload(tmp_path, [rec()])
    assert rc == 0
    assert p["findings"] == []
    assert p["totals"] == {"records": 1, "errors": 0, "advisories": 0, "by_law": {}}


@pytest.mark.parametrize(
    "surface,width,height",
    [
        ("og_image", 199, 400),
        ("linkedin_image", 1200, 626),
        ("twitter_large_image", 299, 400),
        ("twitter_large_image", 400, 156),
    ],
)
def test_e1_below_hard_min(tmp_path, surface, width, height):
    rc, p = payload(tmp_path, [rec(surfaces=[surface], width=width, height=height)])
    assert rc == 1
    assert "E1" in laws_for(p, "r1")


def test_e1_not_fired_at_the_hard_minimum_boundary(tmp_path):
    rc, p = payload(tmp_path, [rec(surfaces=["og_image"], width=200, height=200)])
    assert "E1" not in laws_for(p, "r1")


def test_e2_og_recommended_and_large_preview_floor_both_fire(tmp_path):
    rc, p = payload(tmp_path, [rec(surfaces=["og_image"], width=500, height=300)])
    e2 = [f for f in p["findings"] if f["law"] == "E2"]
    assert rc == 1 and len(e2) == 2
    assert {tuple(f["detail"]["recommended"]) for f in e2} == {(1200, 630), (600, 315)}


def test_e2_silent_when_og_recommended_is_met(tmp_path):
    rc, p = payload(tmp_path, [rec(surfaces=["og_image"], width=1200, height=630, bytes=50000)])
    assert "E2" not in laws_for(p, "r1")


def test_e2_github_recommended_is_advisory_only(tmp_path):
    # GitHub states no hard minimum -> below 1280x640 is E2 (advisory) alone.
    rc, p = payload(tmp_path, [rec(surfaces=["github_social_preview"], width=640, height=320, format="png", bytes=1000)])
    assert rc == 0
    assert laws(p) == ["E2"]
    assert p["findings"][0]["kind"] == "advisory"


# ------------------------------------------------------------------- E3 / A1
def test_e3_crop_loss_over_tol(tmp_path):
    # 16:9 asset on a 2:1 surface loses 11.1% of height > 5% default tol.
    rc, p = payload(tmp_path, [rec(surfaces=["twitter_large_image"], bytes=1000)])
    assert rc == 1
    f = next(f for f in p["findings"] if f["law"] == "E3")
    assert f["surface"] == "twitter_large_image"
    assert f["detail"]["loss_axis"] == "height"
    assert f["detail"]["lost_px"] == pytest.approx(80.0)
    assert f["detail"]["loss_frac"] == pytest.approx(0.1111, abs=1e-4)


def test_a1_minor_crop_is_advisory(tmp_path):
    # 1280x640 (2:1) on 1.91:1 loses 4.5% of width -> under the 5% tol.
    rc, p = payload(tmp_path, [rec(surfaces=["og_image"], width=1280, height=640, bytes=50000)])
    assert rc == 0
    f = next(f for f in p["findings"] if f["law"] == "A1")
    assert f["kind"] == "advisory"
    assert f["detail"]["loss_axis"] == "width"
    assert f["detail"]["loss_frac"] < 0.05


def test_max_crop_knob_promotes_a1_to_e3(tmp_path):
    rc, p = payload(tmp_path, [rec(surfaces=["og_image"], width=1280, height=640, bytes=50000)], "--max-crop", "0.01")
    assert rc == 1
    assert "E3" in laws(p) and "A1" not in laws(p)


def test_zero_crop_tolerance_flags_any_loss(tmp_path):
    rc, p = payload(tmp_path, [rec(surfaces=["og_image"], width=1280, height=640, bytes=50000)], "--max-crop", "0")
    assert rc == 1 and "E3" in laws(p)


# ----------------------------------------------------------------------- E4
def test_e4_above_max_dims(tmp_path):
    rc, p = payload(tmp_path, [rec(surfaces=["twitter_large_image"], width=4097, height=1000, bytes=1000)])
    assert rc == 1 and "E4" in laws(p)


def test_e4_boundary_exact_max_is_clean(tmp_path):
    rc, p = payload(tmp_path, [rec(surfaces=["twitter_large_image"], width=4096, height=4096, bytes=1000)])
    assert "E4" not in laws(p)


# ------------------------------------------------------------------- E5 / E6
def test_e5_tightest_platform_cap_is_github_1mb(tmp_path):
    # 1.5 MB passes og (8 MB) and X (5 MB) but not GitHub (1 MB).
    rc, p = payload(
        tmp_path,
        [rec(surfaces=["og_image", "twitter_large_image", "github_social_preview"], format="png", bytes=1_500_000)],
        "--budget-bytes", "5000000",
    )
    e5 = [f for f in p["findings"] if f["law"] == "E5"]
    assert rc == 1 and len(e5) == 1
    assert e5[0]["surface"] == "github_social_preview"
    assert e5[0]["detail"]["cap"] == 1_000_000
    assert p["records"][0]["tightest_cap_bytes"] == 1_000_000


def test_e6_owner_budget_default(tmp_path):
    rc, p = payload(tmp_path, [rec(bytes=DEFAULT_BUDGET_BYTES + 1)])
    assert rc == 1
    f = next(f for f in p["findings"] if f["law"] == "E6")
    assert f["detail"]["budget"] == DEFAULT_BUDGET_BYTES
    assert f["detail"]["over_by"] == 1


def test_e6_record_budget_overrides_the_flag(tmp_path):
    rc, p = payload(tmp_path, [rec(bytes=70000, budget_bytes=80000)], "--budget-bytes", "1000")
    assert "E6" not in laws(p)
    assert p["records"][0]["owner_budget_bytes"] == 80000
    assert p["records"][0]["tightest_cap_bytes"] == 80000


def test_tightest_cap_is_the_minimum_of_platform_and_owner(tmp_path):
    rc, p = payload(tmp_path, [rec(surfaces=["og_image"], bytes=100)])
    assert p["records"][0]["platform_caps"] == [{"surface": "og_image", "cap": 8_000_000}]
    assert p["records"][0]["tightest_cap_bytes"] == DEFAULT_BUDGET_BYTES


# ----------------------------------------------------------------------- E7
def test_e7_webp_refused_by_github(tmp_path):
    rc, p = payload(tmp_path, [rec(surfaces=["github_social_preview"], bytes=1000)])
    assert rc == 1
    f = next(f for f in p["findings"] if f["law"] == "E7")
    assert f["surface"] == "github_social_preview"
    assert f["detail"]["format"] == "webp"
    assert f["detail"]["allowed"] == ["png", "jpg", "jpeg", "gif"]


def test_e7_svg_refused_by_x(tmp_path):
    rc, p = payload(tmp_path, [rec(surfaces=["twitter_large_image"], format="svg", bytes=1000)])
    assert rc == 1 and "E7" in laws(p)


def test_e7_png_accepted_by_x(tmp_path):
    rc, p = payload(tmp_path, [rec(surfaces=["twitter_large_image"], format="png", width=300, height=157, bytes=1000)])
    assert "E7" not in laws(p)


def test_format_is_normalised(tmp_path):
    rc, p = payload(tmp_path, [rec(surfaces=["github_social_preview"], format=".PNG", bytes=1000)])
    assert "E7" not in laws(p)
    assert p["records"][0]["format"] == "png"


# ------------------------------------------------------------------ A2 / A3
def test_a2_bytes_near_cap(tmp_path):
    # 60 KiB of a 64 KiB owner budget -> within the 10% band.
    rc, p = payload(tmp_path, [rec(bytes=60000)])
    assert rc == 0
    f = next(f for f in p["findings"] if f["law"] == "A2")
    assert f["detail"]["cap"] == DEFAULT_BUDGET_BYTES
    assert f["detail"]["headroom"] == DEFAULT_BUDGET_BYTES - 60000


def test_a2_silent_when_headroom_is_large(tmp_path):
    rc, p = payload(tmp_path, [rec(bytes=1000)])
    assert "A2" not in laws(p)


def test_a3_linkedin_thumbnail_width(tmp_path):
    rc, p = payload(tmp_path, [rec(surfaces=["linkedin_image"], width=400, height=400, bytes=1000)])
    assert "A3" in laws(p)
    assert next(f for f in p["findings"] if f["law"] == "A3")["detail"]["thumb_below"] == 401


# ------------------------------------------------------------------ safe box
def test_safe_box_is_the_intersection_of_every_crop(tmp_path):
    # 1280x720 consumed by video (16:9) + X (2:1) + og (1.91:1).
    rc, p = payload(tmp_path, [rec(surfaces=["video_poster", "twitter_large_image", "og_image"], bytes=1000)])
    row = p["records"][0]
    # X cuts height to 640; og cuts width to 720*1.91 = 1375.2 > 1280 (no cut).
    assert row["safe_box"]["height"] == 640
    assert row["safe_box"]["width"] == 1280
    assert row["safe_box"]["margin_y"] == pytest.approx(40.0)
    assert row["safe_box"]["margin_x"] == pytest.approx(0.0)
    assert row["safe_box"]["retained_frac"] == pytest.approx(640 / 720, abs=1e-4)


def test_safe_box_takes_the_tightest_axis_from_each_surface(tmp_path):
    # A wide asset: og cuts width, X cuts height -> both margins survive.
    rc, p = payload(tmp_path, [rec(surfaces=["og_image", "twitter_large_image"], width=2000, height=1000, bytes=1000)])
    sb = p["records"][0]["safe_box"]
    assert sb["width"] == int(1000 * 1.91)  # og cuts the sides
    assert sb["height"] == 1000  # 2000/2 == 1000 -> X cuts nothing
    assert sb["retained_frac"] < 1.0


def test_safe_box_full_when_only_a_non_cropping_surface_consumes(tmp_path):
    rc, p = payload(tmp_path, [rec(surfaces=["gallery_thumb"], bytes=1000)])
    sb = p["records"][0]["safe_box"]
    assert (sb["width"], sb["height"], sb["margin_x"], sb["margin_y"]) == (1280, 720, 0.0, 0.0)
    assert sb["retained_frac"] == 1.0
    assert p["records"][0]["crops"] == []


# ------------------------------------------------------------- rc semantics
def test_advisory_only_run_exits_zero_and_strict_exits_one(tmp_path):
    rc, _ = payload(tmp_path, [rec(bytes=60000)])
    assert rc == 0
    rc, _ = payload(tmp_path, [rec(bytes=60000)], "--strict")
    assert rc == 1


def test_comments_and_blank_lines_are_ignored(tmp_path):
    path = tmp_path / "assets.jsonl"
    path.write_text(
        "# showcase corpus\n\n" + json.dumps(rec()) + "\n\n# trailing note\n", encoding="utf-8"
    )
    rc = main(["--jsonl", str(path)])
    assert rc == 0


def test_multiple_jsonl_inputs_merge(tmp_path):
    a = write_jsonl(tmp_path / "a.jsonl", [rec(id="a")])
    b = write_jsonl(tmp_path / "b.jsonl", [rec(id="b", bytes=99999)])
    out = tmp_path / "p.json"
    rc = main(["--jsonl", str(a), "--jsonl", str(b), "--json-out", str(out), "--json"])
    assert rc == 1
    p = json.loads(out.read_text(encoding="utf-8"))
    assert [r["id"] for r in p["records"]] == ["a", "b"]  # sorted, deterministic
    assert laws_for(p, "b") == ["E6"]


def test_findings_are_sorted_deterministically(tmp_path):
    records = [rec(id="b", surfaces=["og_image", "twitter_large_image"], bytes=99999), rec(id="a", bytes=99999)]
    rc, p = payload(tmp_path, records)
    ids = [f["id"] for f in p["findings"]]
    assert ids == sorted(ids)
    assert [r["id"] for r in p["records"]] == ["a", "b"]


def test_two_runs_are_byte_identical(tmp_path):
    path = write_jsonl(tmp_path / "assets.jsonl", [rec(surfaces=["og_image", "twitter_large_image"])])
    first, second = tmp_path / "1.json", tmp_path / "2.json"
    main(["--jsonl", str(path), "--json-out", str(first), "--json"])
    main(["--jsonl", str(path), "--json-out", str(second), "--json"])
    assert first.read_bytes() == second.read_bytes()


def test_top_truncates_the_reported_findings(tmp_path):
    rc, p = payload(tmp_path, [rec(surfaces=["og_image", "twitter_large_image"], bytes=99999)], "--top", "1")
    assert len(p["findings"]) == 1
    assert p["totals"]["errors"] >= 2  # totals stay honest


def test_out_and_json_out_are_written_and_stdout_carries_the_report(tmp_path, capsys):
    path = write_jsonl(tmp_path / "assets.jsonl", [rec()])
    md, js = tmp_path / "r.md", tmp_path / "r.json"
    rc = main(["--jsonl", str(path), "--out", str(md), "--json-out", str(js)])
    assert rc == 0
    assert md.read_text(encoding="utf-8") == capsys.readouterr().out
    assert json.loads(js.read_text(encoding="utf-8"))["schema"] == "l3-portfolio/showcase-poster-envelope/v1"


def test_markdown_report_names_the_safe_box_and_sources(tmp_path, capsys):
    path = write_jsonl(tmp_path / "assets.jsonl", [rec(surfaces=["og_image"])])
    main(["--jsonl", str(path)])
    out = capsys.readouterr().out
    assert "safe box (px)" in out
    assert "developers.facebook.com/docs/sharing/webmasters/images" in out
    assert "linkedin.com/help/linkedin/answer/a521928" in out


def test_payload_publishes_every_surface_envelope(tmp_path):
    rc, p = payload(tmp_path, [rec()])
    assert sorted(p["surfaces"]) == sorted(SURFACES)
    assert p["surfaces"]["og_image"]["hard_min"] == [200, 200]
    assert p["surfaces"]["og_image"]["byte_cap"] == 8_000_000
    assert p["surfaces"]["github_social_preview"]["formats"] == ["png", "jpg", "jpeg", "gif"]
    assert p["surfaces"]["video_poster"]["hard_min"] is None


# ------------------------------------------------------------------- rc 2
@pytest.mark.parametrize(
    "bad_line",
    [
        "not json",
        "[1, 2, 3]",
        json.dumps({"file": "x", "format": "png", "width": 1, "height": 1, "bytes": 1, "surfaces": ["og_image"]}),
        json.dumps(rec(id="  ")),
        json.dumps(rec(surfaces=[])),
        json.dumps(rec(surfaces=["facebook_card"])),
        json.dumps(rec(surfaces=["og_image", "og_image"])),
        json.dumps(rec(width=0)),
        json.dumps(rec(height=-4)),
        json.dumps(rec(width=True)),
        json.dumps(rec(bytes=-1)),
        json.dumps(rec(bytes=False)),
        json.dumps(rec(format="")),
        json.dumps(rec(format=7)),
        json.dumps(rec(budget_bytes=0)),
        json.dumps(rec(budget_bytes=True)),
    ],
)
def test_rc2_input_law(tmp_path, bad_line):
    path = tmp_path / "assets.jsonl"
    path.write_text(bad_line + "\n", encoding="utf-8")
    out = tmp_path / "should-not-exist.json"
    rc = main(["--jsonl", str(path), "--json-out", str(out)])
    assert rc == 2
    assert not out.exists()


def test_rc2_duplicate_id(tmp_path):
    rc = run(tmp_path, [rec(id="dup"), rec(id="dup")])
    assert rc == 2


def test_rc2_vacuous_input(tmp_path):
    path = tmp_path / "assets.jsonl"
    path.write_text("# only a comment\n\n", encoding="utf-8")
    assert main(["--jsonl", str(path)]) == 2


def test_rc2_unreadable_file(tmp_path):
    assert main(["--jsonl", str(tmp_path / "nope.jsonl")]) == 2


@pytest.mark.parametrize(
    "argv",
    [
        ("--budget-bytes", "0"),
        ("--max-crop", "1.0"),
        ("--max-crop", "-0.1"),
        ("--near-frac", "1.5"),
        ("--top", "-1"),
    ],
)
def test_rc2_bad_knobs(tmp_path, argv):
    path = write_jsonl(tmp_path / "assets.jsonl", [rec()])
    assert main(["--jsonl", str(path), *argv]) == 2


def test_missing_required_jsonl_flag_exits_two(tmp_path):
    proc = subprocess.run([sys.executable, str(SCRIPT)], capture_output=True, text=True)
    assert proc.returncode == 2


# ------------------------------------------------------------------- rc 3
@pytest.mark.parametrize(
    "text",
    [
        "/home/jonathon/ZWork/media/poster.webp",
        "/home/jonathon/Probate/scan.png",
        "koopa:/mnt/backup/poster.webp",
        "http://192.168.1.20:8188/poster.webp",
        "http://10.0.0.7/poster.webp",
        "http://172.20.3.9/poster.webp",
    ],
)
def test_rc3_boundary_fail_closed(tmp_path, capsys, text):
    path = tmp_path / "assets.jsonl"
    path.write_text(json.dumps(rec(file=text)) + "\n", encoding="utf-8")
    out = tmp_path / "should-not-exist.json"
    rc = main(["--jsonl", str(path), "--json-out", str(out)])
    assert rc == 3
    assert not out.exists()
    err = capsys.readouterr().err
    assert "boundary" in err
    # the offending content is never echoed back
    assert "poster.webp" not in err and "8188" not in err


def test_loopback_literal_is_legal(tmp_path):
    # The corpus documents 127.0.0.1; only RFC1918 trips rc 3 (W351 law).
    rc, p = payload(tmp_path, [rec(file="http://127.0.0.1:8082/poster.webp")])
    assert rc == 0
    assert p["findings"] == []


def test_protected_prefix_names_only_in_the_error(tmp_path, capsys):
    path = tmp_path / "assets.jsonl"
    path.write_text(
        json.dumps(rec(file="/home/jonathon/ZWork/secret-dir/poster.webp")) + "\n", encoding="utf-8"
    )
    assert main(["--jsonl", str(path)]) == 3
    err = capsys.readouterr().err
    assert "/home/jonathon/ZWork" in err
    assert "secret-dir" not in err


def test_parse_records_reports_the_offending_line(tmp_path):
    path = tmp_path / "assets.jsonl"
    path.write_text(json.dumps(rec()) + "\n{oops\n", encoding="utf-8")
    with pytest.raises(Exception) as exc:
        parse_records([str(path)])
    assert "assets.jsonl:2" in str(exc.value)
