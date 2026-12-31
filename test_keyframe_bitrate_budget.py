#!/usr/bin/env python3
"""W193 pins for ``tools/keyframe_bitrate_budget.py``.

Loaded by path with importlib, exactly like ``test_route_weight_budget.py``, so
the suite runs with no installed package and no conftest on ``sys.path``.

Every pin is a behaviour a consumer would notice: a law that fires, a law that
stays silent at an inclusive boundary, a resolution chain that names the level
it resolved at, an advisory that does NOT move the exit code, and the absence
of a clock.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
TOOL = HERE / "tools" / "keyframe_bitrate_budget.py"
FIX = HERE / "fixtures" / "keyframe-bitrate-budget"
EXAMPLE = HERE / "tools" / "keyframe_bitrate_budget_example.json"


def _load():
    spec = importlib.util.spec_from_file_location("kfb", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


KFB = _load()


def _clip(**over):
    """A clip that is clean on every law AND every advisory.

    720p/30fps -> builtin band [2.5, 5.0] Mbps; declared total 3.128 Mbps sits
    at 62.6% of the ceiling. 1.0 s GOP over 30.0 s with 30 declared keyframes is
    frame-aligned (30 frames) and below 80% of the 2 s cap. bytes * 8 / duration
    reproduces the declared bitrate within 0.2%.
    """
    base = {
        "id": "c", "path": "media/c.mp4", "profile": "explainer-30s",
        "duration_s": 30.0, "width": 1280, "height": 720, "fps": 30.0,
        "video_bitrate_bps": 3_000_000, "audio_bitrate_bps": 128_000,
        "keyframe_interval_s": 1.0, "keyframe_count": 30,
        "bytes": 11_775_000, "faststart": True, "hero_frame_bytes": 40_000,
    }
    base.update(over)
    return base


def _audit(videos, **manifest_over):
    manifest = {"schema": KFB.SCHEMA, "videos": videos}
    manifest.update(manifest_over)
    return KFB.audit_manifest(manifest)


def _laws(report, bucket="findings"):
    return {(f["video"], f["law"], f["kind"]) for f in report[bucket]}


def _one(report, law, bucket="findings"):
    hits = [f for f in report[bucket] if f["law"] == law]
    assert len(hits) == 1, f"expected exactly one {law}, got {len(hits)}: {hits}"
    return hits[0]


def _rc_on(path):
    return KFB.main(["--manifest", str(path), "--quiet"])


# ---------------------------------------------------------------------------
# P1-P3 shape and exit codes
# ---------------------------------------------------------------------------
def test_schema_constant():
    assert KFB.SCHEMA == "l3-portfolio/keyframe-bitrate-budget/v1"


def test_default_clip_is_clean_on_every_law_and_advisory():
    r = _audit([_clip()])
    assert r["findings"] == [], r["findings"]
    assert r["advisories"] == [], r["advisories"]
    assert r["videos_seen"] == 1
    assert r["error"] is None


def test_fixture_exit_codes():
    assert _rc_on(FIX / "clean.json") == 0
    assert _rc_on(FIX / "defects.json") == 2
    assert _rc_on(FIX / "resolution.json") == 2
    assert _rc_on(FIX / "broken.json") == 1


def test_advisories_never_move_the_exit_code():
    """The whole point of A1-A6 being a separate bucket."""
    r = _audit([_clip(keyframe_interval_s=1.9, fps=29.97)])
    assert r["findings"] == []
    assert r["advisories"], "A1/A3 expected"
    assert _rc_on(FIX / "advisories.json") == 0


def test_missing_manifest_is_rc1(tmp_path):
    assert KFB.main(["--manifest", str(tmp_path / "nope.json"), "--quiet"]) == 1


def test_bad_json_is_rc1(tmp_path):
    p = tmp_path / "bad.json"
    p.write_text("{ not json", encoding="utf-8")
    assert _rc_on(p) == 1


def test_top_level_not_an_object_is_rc1(tmp_path):
    p = tmp_path / "arr.json"
    p.write_text("[]", encoding="utf-8")
    assert _rc_on(p) == 1


def test_videos_not_a_list_reports_an_error(tmp_path):
    p = tmp_path / "broken.json"
    p.write_text(json.dumps({"videos": {"id": "x"}}), encoding="utf-8")
    assert _rc_on(p) == 1
    r = KFB.audit_manifest({"videos": {"id": "x"}})
    assert r["error"] == "videos is not a list"


def test_videos_absent_reports_an_error():
    r = KFB.audit_manifest({"schema": KFB.SCHEMA})
    assert r["error"] == "manifest has no videos list"


# ---------------------------------------------------------------------------
# P4-P13 the ten laws, each with its inclusive boundary
# ---------------------------------------------------------------------------
def test_k1_fires_when_the_gop_exceeds_the_cap():
    r = _audit([_clip(keyframe_interval_s=4.0, keyframe_count=8)])
    f = _one(r, "K1")
    assert f["kind"] == "keyframe_interval_over_cap"
    assert "4s exceeds the cap 2s" in f["detail"]


def test_k1_is_silent_exactly_on_the_cap():
    """Inclusive: a 2.0 s GOP against a 2.0 s cap is on budget."""
    r = _audit([_clip(keyframe_interval_s=2.0, keyframe_count=15)])
    assert not [f for f in r["findings"] if f["law"] == "K1"]


def test_k2_fires_when_the_declared_count_is_short():
    r = _audit([_clip(keyframe_interval_s=2.0, keyframe_count=5)])
    f = _one(r, "K2")
    assert f["kind"] == "keyframe_count_short"
    assert "implies >= 15" in f["detail"]
    assert "the real average interval is 6s" in f["detail"]


def test_k2_is_silent_when_the_count_matches():
    r = _audit([_clip(keyframe_interval_s=2.0, keyframe_count=15)])
    assert not [f for f in r["findings"] if f["law"] == "K2"]


def test_k3_fires_over_the_ceiling():
    r = _audit([_clip(video_bitrate_bps=9_000_000, bytes=34_275_000)])
    f = _one(r, "K3")
    assert f["kind"] == "bitrate_over_ceiling"
    assert "builtin LADDER.720p.fps30" in f["detail"]


def test_k3_is_silent_exactly_on_the_ceiling():
    r = _audit([_clip(video_bitrate_bps=4_872_000, bytes=18_270_000)])
    assert not [f for f in r["findings"] if f["law"] == "K3"]


def test_k4_fires_under_the_floor():
    r = _audit([_clip(video_bitrate_bps=1_200_000, bytes=4_980_000)])
    f = _one(r, "K4")
    assert f["kind"] == "bitrate_under_floor"
    assert "2.50 Mbps floor" in f["detail"]


def test_k4_is_silent_exactly_on_the_floor():
    r = _audit([_clip(video_bitrate_bps=2_372_000, bytes=9_375_000)])
    assert not [f for f in r["findings"] if f["law"] == "K4"]


def test_k5_fires_when_bytes_and_bitrate_disagree():
    r = _audit([_clip(bytes=120_000_000)])
    f = _one(r, "K5")
    assert f["kind"] == "declared_bytes_mismatch"
    assert "one of the two is wrong" in f["detail"]


def test_k5_is_silent_within_tolerance():
    """11,775,000 B over 30 s implies 3.133 Mbps against 3.128 declared."""
    r = _audit([_clip(bytes=11_780_000)])
    assert not [f for f in r["findings"] if f["law"] == "K5"]


def test_k5_needs_both_bytes_and_a_positive_duration():
    r = _audit([_clip(bytes=None)])
    assert not [f for f in r["findings"] if f["law"] == "K5"]


def test_k6_fires_when_faststart_is_false():
    r = _audit([_clip(faststart=False)])
    f = _one(r, "K6")
    assert f["kind"] == "hero_frame_not_faststart"
    assert "moov atom sits at the END" in f["detail"]


def test_k7_fires_when_the_hero_frame_is_unmeasured():
    r = _audit([_clip(hero_frame_bytes=None)])
    f = _one(r, "K7")
    assert f["kind"] == "hero_frame_unmeasured"


def test_k8_fires_past_the_top_of_the_ladder():
    r = _audit([_clip(width=4096, height=2304, duration_s=90.0,
                      profile="showcase-90s")])
    f = _one(r, "K8")
    assert f["kind"] == "off_the_bitrate_ladder"
    assert "4096x2304" in f["detail"]


def test_k8_fires_past_sixty_frames_per_second():
    r = _audit([_clip(fps=120.0)])
    assert ("c", "K8", "off_the_bitrate_ladder") in _laws(r)


def test_k9_fires_outside_the_profile_duration_band():
    r = _audit([_clip(duration_s=60.0, keyframe_count=60,
                      bytes=23_460_000)])  # 60 s > the explainer-30s band [15s,45s]
    f = _one(r, "K9")
    assert f["kind"] == "duration_out_of_profile_band"
    assert "[15s, 45s]" in f["detail"]


def test_k10_fires_on_an_undeclared_profile():
    r = _audit([_clip(profile="explainer-60s")])
    f = _one(r, "K10")
    assert f["kind"] == "profile_unknown"
    assert "'explainer-60s'" in f["detail"]


def test_k10_does_not_double_up_with_e0_on_a_missing_profile_key():
    """A clip with no ``profile`` key is E0's business, not K10's."""
    clip = _clip()
    del clip["profile"]
    r = _audit([clip])
    assert ("c", "E0", "entry_incomplete") in _laws(r)
    assert not [f for f in r["findings"] if f["law"] == "K10"]


def test_e0_names_a_non_object_entry():
    r = _audit(["not-an-object"])
    f = _one(r, "E0")
    assert f["detail"] == "entry is not an object"
    assert f["video"] == "videos[0]"


def test_e0_is_one_finding_listing_every_reason():
    clip = _clip()
    del clip["hero_frame_bytes"]          # optional: not a reason
    del clip["faststart"]                 # required: a reason
    clip["duration_s"] = "thirty"         # required but non-numeric: a reason
    r = _audit([clip])
    es = [f for f in r["findings"] if f["law"] == "E0"]
    assert len(es) == 1, es
    assert "missing required key(s): faststart" in es[0]["detail"]
    assert "non-numeric or absent: duration_s" in es[0]["detail"]


def test_unreadable_entries_are_not_counted_as_seen():
    r = _audit([_clip(), "junk", {}, _clip(id="ok2")])
    assert r["videos_seen"] == 2
    assert r["videos_declared"] == 4


# ---------------------------------------------------------------------------
# P14-P16 resolution chains — the finding must name the level it came from
# ---------------------------------------------------------------------------
def test_bitrate_band_resolution_chain():
    builtin = KFB._resolve_bitrate_band({}, {}, {}, "1080p", "fps30")
    assert (builtin["floor_mbps"], builtin["ceiling_mbps"]) == (5.0, 8.0)
    assert builtin["source"] == "builtin LADDER.1080p.fps30"

    defs = KFB._resolve_bitrate_band(
        {}, {}, {"defaults": {"bitrate_band_mbps": {"1080p": [1.0, 9.0]}}},
        "1080p", "fps30")
    assert defs["source"] == "defaults.bitrate_band_mbps.1080p"

    prof = KFB._resolve_bitrate_band(
        {}, {"band_ov": {"1080p": [1.0, 9.0]}},
        {"defaults": {"bitrate_band_mbps": {"1080p": [2.0, 3.0]}}},
        "1080p", "fps30")
    assert prof["source"] == "profile bitrate_band_mbps.1080p"

    clip = KFB._resolve_bitrate_band(
        {"bitrate_band_mbps": [1.0, 2.0]},
        {"band_ov": {"1080p": [1.0, 9.0]}}, {}, "1080p", "fps30")
    assert clip["source"] == "clip bitrate_band_mbps"


def test_bitrate_band_unresolved_when_the_class_is_off_the_ladder():
    r = KFB._resolve_bitrate_band({}, {}, {}, None, None)
    assert r["source"] == "unresolved"
    assert (r["floor_mbps"], r["ceiling_mbps"]) == (0.0, 0.0)


def test_bitrate_band_rejects_a_malformed_pair():
    """A clip band must be two positive numbers with ceiling >= floor."""
    for bad in ([1.0], [1.0, 2.0, 3.0], ["a", "b"], [3.0, 1.0], [0.0, 2.0]):
        r = KFB._resolve_bitrate_band({"bitrate_band_mbps": bad}, {}, {},
                                      "720p", "fps30")
        assert r["source"] == "builtin LADDER.720p.fps30", bad


def test_keyframe_cap_resolution_chain():
    assert KFB._resolve_keyframe_cap({}, {}, {})["source"] == \
        "builtin DEFAULT_KEYFRAME_MAX_S"
    assert KFB._resolve_keyframe_cap({}, {"keyframe_max_s": 3.0}, {})["source"] == \
        "profile keyframe_max_s"
    assert KFB._resolve_keyframe_cap(
        {}, {"keyframe_max_s": 3.0},
        {"defaults": {"keyframe_max_s": 6.0}})["source"] == "profile keyframe_max_s"
    assert KFB._resolve_keyframe_cap(
        {}, {}, {"defaults": {"keyframe_max_s": 6.0}})["source"] == \
        "defaults.keyframe_max_s"
    assert KFB._resolve_keyframe_cap(
        {"keyframe_max_s": 4.0}, {}, {"defaults": {"keyframe_max_s": 6.0}})[
        "source"] == "clip keyframe_max_s"


def test_a_manifest_may_declare_a_new_profile():
    """`profiles` adds profiles, it does not only override built-ins."""
    prof = KFB._resolve_profile(
        {"profile": "custom-60s"},
        {"profiles": {"custom-60s": {"band_s": [30.0, 90.0]}}})
    assert prof["known"] is True
    assert prof["band_s"] == (30.0, 90.0)
    assert prof["keyframe_max_s"] is None   # falls through to defaults/cap chain


def test_a_manifest_override_beats_the_builtin_profile():
    prof = KFB._resolve_profile(
        {"profile": "showcase-90s"},
        {"profiles": {"showcase-90s": {"band_s": [10.0, 20.0],
                                       "keyframe_max_s": 4.0}}})
    assert prof["band_s"] == (10.0, 20.0)
    assert prof["keyframe_max_s"] == 4.0


def test_resolution_fixture_names_every_level():
    report = KFB.audit_manifest(json.loads((FIX / "resolution.json").read_text()))
    by_id = {v["id"]: v for v in report["videos"]}
    assert by_id["r1-clip-band-wins"]["band_source"] == "clip bitrate_band_mbps"
    assert by_id["r2-profile-band"]["band_source"] == \
        "profile bitrate_band_mbps.1080p"
    assert by_id["r3-defaults-band"]["band_source"] == \
        "defaults.bitrate_band_mbps.720p"
    assert by_id["r4-declared-profile-and-defaults-cap"]["kf_cap_source"] == \
        "defaults.keyframe_max_s"
    assert by_id["r4-declared-profile-and-defaults-cap"]["band_source"] == \
        "builtin LADDER.1080p.fps30"
    assert len(report["findings"]) == 1
    assert report["findings"][0]["law"] == "K10"


# ---------------------------------------------------------------------------
# P17 the six advisories
# ---------------------------------------------------------------------------
def test_a1_fires_near_the_cap_and_a3_fires_on_an_unaligned_gop():
    r = _audit([_clip(keyframe_interval_s=1.9, fps=29.97,
                      keyframe_count=47)])
    assert ("c", "A1", "keyframe_interval_near_cap") in _laws(r, "advisories")
    assert ("c", "A3", "gop_not_frame_aligned") in _laws(r, "advisories")


def test_a1_is_silent_below_eighty_percent_of_the_cap():
    r = _audit([_clip(keyframe_interval_s=1.5)])
    assert not [a for a in r["advisories"] if a["law"] == "A1"]


def test_a2_fires_near_the_ceiling_and_is_silent_under_the_floor():
    near = _audit([_clip(video_bitrate_bps=4_472_000, bytes=17_270_000)])
    assert ("c", "A2", "bitrate_near_ceiling") in _laws(near, "advisories")
    # 2.4 Mbps is under the 2.5 floor: telling it it is "near the ceiling"
    # would name the wrong problem.
    under = _audit([_clip(video_bitrate_bps=2_000_000, bytes=7_875_000)])
    assert not [a for a in under["advisories"] if a["law"] == "A2"]
    assert ("c", "K4", "bitrate_under_floor") in _laws(under)


def test_a3_is_silent_on_a_whole_frame_gop():
    r = _audit([_clip(keyframe_interval_s=2.0, fps=30.0, keyframe_count=15)])
    assert not [a for a in r["advisories"] if a["law"] == "A3"]


def test_a4_fires_when_audio_dominates():
    r = _audit([_clip(audio_bitrate_bps=1_500_000, bytes=17_437_500)])
    a = _one(r, "A4", "advisories")
    assert a["kind"] == "audio_bitrate_dominant"
    assert "33.3%" in a["detail"]


def test_a5_fires_when_the_poster_frame_is_oversized():
    r = _audit([_clip(hero_frame_bytes=4_000_000)])
    a = _one(r, "A5", "advisories")
    assert a["kind"] == "hero_frame_oversized"
    assert "34.0%" in a["detail"]


def test_a6_fires_when_one_clip_is_declared_under_two_profiles():
    r = _audit([_clip(id="shared"),
                _clip(id="shared", profile="showcase-90s", duration_s=90.0,
                      keyframe_count=90)])
    a = _one(r, "A6", "advisories")
    assert a["kind"] == "video_shared_across_profiles"
    assert "explainer-30s, showcase-90s" in a["detail"]


def test_a6_does_not_fire_for_one_profile():
    r = _audit([_clip(id="solo")])
    assert not [a for a in r["advisories"] if a["law"] == "A6"]


# ---------------------------------------------------------------------------
# P18-P21 classification, formatting, determinism, Markdown
# ---------------------------------------------------------------------------
def test_resolution_class_uses_the_long_edge():
    """Portrait short-form must classify, not fall off the ladder."""
    assert KFB._res_class(1920, 1080) == "1080p"
    assert KFB._res_class(1080, 1920) == "1080p"
    assert KFB._res_class(1280, 720) == "720p"
    assert KFB._res_class(3840, 2160) == "4k"
    assert KFB._res_class(4096, 2304) is None
    assert KFB._res_class(0, 1080) is None
    assert KFB._res_class("1920", "1080") == "1080p"


def test_fps_band_boundaries():
    assert KFB._fps_band(23.976) == "fps30"
    assert KFB._fps_band(29.97) == "fps30"
    assert KFB._fps_band(30.0) == "fps30"
    assert KFB._fps_band(30.001) == "fps60"
    assert KFB._fps_band(60.0) == "fps60"
    assert KFB._fps_band(60.1) is None
    assert KFB._fps_band(0) is None
    assert KFB._fps_band(None) is None


def test_num_never_uses_exponent_notation():
    """W192 defect: %g rendered 1476659 as 1.47666e+06."""
    for v in (1_476_659, 34_980_000, 86_007_400, 0.5, 1.25, 2.0):
        assert "e" not in KFB._num(v).lower(), v
    assert KFB._num(1_476_659) == "1,476,659"
    assert KFB._num(2.0) == "2"
    assert KFB._num(1.25) == "1.2"  # round-half-even: deterministic, not "1.3"
    assert KFB._num(-4.0) == "-4"


def test_cell_escapes_pipes_and_collapses_whitespace():
    assert KFB._cell("a|b") == "a\\|b"
    assert KFB._cell("a\n  b") == "a b"
    assert KFB._cell("`x|y`") == "`x\\|y`"


def test_fmt_mbps_matches_the_cited_unit_precision():
    assert KFB._fmt_mbps(5.0) == "5.00 Mbps"
    assert KFB._fmt_mbps(9.328) == "9.33 Mbps"
    assert KFB._fmt_mbps(40.128) == "40.1 Mbps"


def test_two_runs_on_the_same_manifest_are_identical():
    """No clock, no dict-ordering luck, no set iteration in the output."""
    manifest = json.loads(EXAMPLE.read_text(encoding="utf-8"))
    a = json.dumps(KFB.audit_manifest(manifest), sort_keys=True, indent=2)
    b = json.dumps(KFB.audit_manifest(manifest), sort_keys=True, indent=2)
    assert a == b
    assert "1.47666e+06" not in a


def test_findings_and_advisories_are_deterministically_ordered():
    r = _audit([_clip(id="z"), _clip(id="a", video_bitrate_bps=9_000_000,
                      bytes=34_275_000, keyframe_interval_s=4.0,
                      keyframe_count=7)])
    vids = [f["video"] for f in r["findings"]]
    assert vids == sorted(vids)
    for key in ("video", "law", "kind", "detail"):
        assert key in r["findings"][0]


def test_markdown_renders_every_table_and_section():
    report = KFB.audit_manifest(json.loads(EXAMPLE.read_text(encoding="utf-8")))
    md = KFB._render_md(report, "tools/keyframe_bitrate_budget_example.json")
    for needle in ("# Hero-frame bitrate & GOP keyframe audit (W193)",
                   "## Caps in force", "## Bitrate ladder (Mbps)",
                   "## Clips", "## Findings", "## Advisories (rc-neutral)",
                   "| clip | profile | dur (s) | class | fps | total | band |",
                   "| `720p/fps30` |", "| `case-study-01-explainer` |",
                   "_No findings._" if not report["findings"] else "| K1 |"):
        assert needle in md, needle
    # every row must have the same number of cells as the header
    header = next(l for l in md.splitlines()
                  if l.startswith("| clip | profile | dur (s)"))
    ncol = header.count("|") - 1
    body = [l for l in md.splitlines()
            if l.startswith("| `") and l.count("|") - 1 == ncol]
    assert body, "no clip rows rendered"
    for line in body:
        assert line.count("|") - 1 == ncol, line


def test_markdown_says_no_findings_when_there_are_none():
    md = KFB._render_md(_audit([_clip()]), "m.json")
    assert "_No findings._" in md
    assert "## Advisories" not in md


def test_example_manifest_exercises_every_law_and_every_advisory():
    """The shipped example must render real tables, not empty ones."""
    report = KFB.audit_manifest(json.loads(EXAMPLE.read_text(encoding="utf-8")))
    found = {f["law"] for f in report["findings"]}
    advised = {a["law"] for a in report["advisories"]}
    assert found == {f"K{i}" for i in range(1, 11)}, sorted(found)
    assert advised == {f"A{i}" for i in range(1, 7)}, sorted(advised)
    assert report["videos_seen"] == 6


def test_merged_defaults_reports_the_builtin_ladder():
    bands = KFB._merged_defaults({})["bitrate_bands"]
    assert bands["1080p/fps30"] == {"floor_mbps": 5.0, "ceiling_mbps": 8.0,
                                    "source": "builtin"}
    assert bands["720p/fps60"] == {"floor_mbps": 4.0, "ceiling_mbps": 7.5,
                                   "source": "builtin"}
    assert KFB._merged_defaults({})["keyframe_max_s"] == 2.0


def test_merged_defaults_honours_a_per_class_and_per_row_override():
    bands = KFB._merged_defaults({"defaults": {"bitrate_band_mbps": {
        "720p": [1.0, 2.0], "720p.fps60": [3.0, 4.0]}}})["bitrate_bands"]
    assert bands["720p/fps30"] == {"floor_mbps": 1.0, "ceiling_mbps": 2.0,
                                   "source": "defaults"}
    assert bands["720p/fps60"] == {"floor_mbps": 3.0, "ceiling_mbps": 4.0,
                                   "source": "defaults"}
    assert bands["1080p/fps30"]["source"] == "builtin"


def test_md_flag_writes_both_report_files(tmp_path):
    original = KFB.REPO
    # monkeypatch REPO so the test does not write into the repo
    KFB.REPO = tmp_path
    try:
        rc = KFB.main(["--manifest", str(EXAMPLE), "--md", "--quiet"])
        assert rc == 2
        assert (tmp_path / "reports" / "keyframe-bitrate-budget-audit.md").is_file()
        data = json.loads(
            (tmp_path / "reports" / "keyframe-bitrate-budget-audit.json")
            .read_text(encoding="utf-8"))
        assert data["schema"] == KFB.SCHEMA
        assert len(data["findings"]) == 11
    finally:
        KFB.REPO = original


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))