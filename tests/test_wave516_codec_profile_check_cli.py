#!/usr/bin/env python3
"""W516 mm4: codec_profile_check_cli — ffprobe-shaped H.264/AV1 web-delivery gate.

Offline, tmp_path-only + committed fixtures. No network, no clock, no ffmpeg run.
Every law fires through the real CLI entrypoint, and every negative case asserts
that law is ABSENT, not that the run merely succeeded.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import codec_profile_check_cli as cli  # noqa: E402

FIX = ROOT / "fixtures" / "codec-profile"


# --------------------------------------------------------------------------
# builders
# --------------------------------------------------------------------------
def vstream(**kw):
    s = {"codec_type": "video", "codec_name": "h264", "codec_tag_string": "avc1 (0x31637661)",
         "width": 1920, "height": 1080, "pix_fmt": "yuv420p", "profile": "High",
         "level": 40, "avg_frame_rate": "30/1", "bit_rate": "7400000"}
    s.update(kw)
    return {k: x for k, x in s.items() if x is not None}


def astream(**kw):
    s = {"codec_type": "audio", "codec_name": "aac", "bit_rate": "128000"}
    s.update(kw)
    return {k: x for k, x in s.items() if x is not None}


def probe(*streams, faststart=True, fmt=None, **env):
    doc = {"streams": list(streams) or [vstream()],
           "format": fmt or {"format_name": "mp4", "bit_rate": "7528123"}}
    body = {"probe": doc}
    if faststart is not None:
        body["faststart"] = faststart
    body.update(env)
    return body


def check(tmp_path, doc, name="p.json", argv=()):
    path = tmp_path / name
    path.write_text(json.dumps(doc), encoding="utf-8")
    out = tmp_path / (name + ".out.json")
    rc = cli.main([str(path), "--json-out", str(out), "-q", *argv])
    return rc, (json.loads(out.read_text(encoding="utf-8")) if out.exists() else None)


def laws(rep):
    return {f["law"] for f in rep["findings"]} if rep else set()


# --------------------------------------------------------------------------
# clean baseline — no ERROR law fires on a conformant clip
# --------------------------------------------------------------------------
def test_conformant_h264_is_clean(tmp_path):
    rc, rep = check(tmp_path, probe(vstream(), astream()))
    assert rc == 0 and rep["error_count"] == 0 and rep["advisory_count"] == 0
    assert rep["schema"] == "l3-portfolio/codec-profile-check/v1"
    clip = rep["clips_detail"][0]
    assert clip["class"] == "1080p" and clip["faststart"] is True


def test_declared_defaults_are_reported(tmp_path):
    _rc, rep = check(tmp_path, probe(vstream(), astream()))
    assert rep["policy"]["codec_caps_kbps"]["1080p"] == 8000
    assert rep["policy"]["bitrate_tolerance"] == 0.25


# --------------------------------------------------------------------------
# E1 probe_shape
# --------------------------------------------------------------------------
def test_e1_audio_only_probe(tmp_path):
    rc, rep = check(tmp_path, probe(astream()))
    assert rc == 1 and "E1" in laws(rep)
    assert rep["clips_detail"][0]["streams"] == 1


def test_e1_absent_for_real_probe(tmp_path):
    _rc, rep = check(tmp_path, probe(vstream(), astream()))
    assert "E1" not in laws(rep)


def test_e1_format_only_envelope(tmp_path):
    rc, rep = check(tmp_path, {"id": "ffprobe-failed",
                               "probe": {"format": {"format_name": "mp4"}}})
    assert rc == 1 and "E1" in laws(rep)


# --------------------------------------------------------------------------
# E2 required_field_absent
# --------------------------------------------------------------------------
def test_e2_missing_bitrate(tmp_path):
    rc, rep = check(tmp_path, probe(vstream(bit_rate=None),
                                    fmt={"format_name": "mp4"}))
    assert rc == 1 and "E2" in laws(rep)


def test_e2_missing_pix_fmt(tmp_path):
    rc, rep = check(tmp_path, probe(vstream(pix_fmt=None)))
    assert "E2" in laws(rep)


def test_e2_missing_dimensions(tmp_path):
    rc, rep = check(tmp_path, probe(vstream(width=None, height=None)))
    assert "E2" in laws(rep) and "E8" not in laws(rep)


def test_e2_absent_when_fields_present(tmp_path):
    _rc, rep = check(tmp_path, probe(vstream(), astream()))
    assert "E2" not in laws(rep)


# --------------------------------------------------------------------------
# E3 non_web_video_codec
# --------------------------------------------------------------------------
def test_e3_mpeg4_is_never_web(tmp_path):
    rc, rep = check(tmp_path, probe(vstream(codec_name="mpeg4",
                                            codec_tag_string="mp4v (0x7634706d)")))
    assert rc == 1 and "E3" in laws(rep)


def test_e3_prores(tmp_path):
    _rc, rep = check(tmp_path, probe(vstream(codec_name="prores",
                                             codec_tag_string="apch (0x68637061)")))
    assert "E3" in laws(rep)


def test_e3_absent_for_h264_and_av1(tmp_path):
    _rc, rep = check(tmp_path, probe(vstream(), astream()))
    assert "E3" not in laws(rep)


# --------------------------------------------------------------------------
# E4 codec_tag_mismatch
# --------------------------------------------------------------------------
def test_e4_tag_says_hev1_name_says_h264(tmp_path):
    rc, rep = check(tmp_path, probe(vstream(codec_tag_string="hev1 (0x31766568)")))
    assert rc == 1 and "E4" in laws(rep)


def test_e4_av01_tag_on_h264_name(tmp_path):
    _rc, rep = check(tmp_path, probe(vstream(codec_tag_string="av01")))
    assert "E4" in laws(rep)


def test_e4_absent_for_matching_tag(tmp_path):
    _rc, rep = check(tmp_path, probe(vstream(codec_tag_string="avc1 (0x31637661)")))
    assert "E4" not in laws(rep)


def test_e4_alias_tag_accepted(tmp_path):
    """h264 under codec_name=avc + tag avc3 is the same stream, not a lie."""
    _rc, rep = check(tmp_path, probe(vstream(codec_name="avc", codec_tag_string="avc3")))
    assert "E4" not in laws(rep) and "E3" not in laws(rep)


# --------------------------------------------------------------------------
# E5 non_web_pix_fmt
# --------------------------------------------------------------------------
def test_e5_yuv444_on_h264(tmp_path):
    rc, rep = check(tmp_path, probe(vstream(pix_fmt="yuv444p")))
    assert rc == 1 and "E5" in laws(rep)


def test_e5_nv12_is_a_decoder_surface_not_a_sample_format(tmp_path):
    _rc, rep = check(tmp_path, probe(vstream(pix_fmt="nv12")))
    assert "E5" in laws(rep)


def test_e5_absent_for_yuv420p(tmp_path):
    _rc, rep = check(tmp_path, probe(vstream(pix_fmt="yuv420p")))
    assert "E5" not in laws(rep)


# --------------------------------------------------------------------------
# E6 h264_profile_unsafe
# --------------------------------------------------------------------------
def test_e6_high10(tmp_path):
    rc, rep = check(tmp_path, probe(vstream(profile="High 10")))
    assert rc == 1 and "E6" in laws(rep)


def test_e6_profile_by_idc_only(tmp_path):
    """FFmpeg prints profile_name or numeric profile; 122 is High 10 either way."""
    _rc, rep = check(tmp_path, probe(vstream(profile=None, profile_idc=122)))
    assert "E6" in laws(rep)


def test_e6_web_safe_profiles(tmp_path):
    for prof in ("Baseline", "Constrained Baseline", "Main", "High", "Progressive High"):
        _rc, rep = check(tmp_path, probe(vstream(profile=prof)), name="p-%s.json" % prof.lower())
        assert "E6" not in laws(rep), prof


# --------------------------------------------------------------------------
# E7 h264_level_under_provisioned
# --------------------------------------------------------------------------
def test_e7_1080p60_needs_42(tmp_path):
    rc, rep = check(tmp_path, probe(vstream(level=40, avg_frame_rate="60/1")))
    assert rc == 1 and "E7" in laws(rep)
    d = [f for f in rep["findings"] if f["law"] == "E7"][0]["detail"]
    assert "4.2" in d


def test_e7_level_30_cannot_hold_1080p(tmp_path):
    _rc, rep = check(tmp_path, probe(vstream(level=30)))
    assert "E7" in laws(rep)


def test_e7_beyond_annex_a(tmp_path):
    _rc, rep = check(tmp_path, probe(vstream(width=7680, height=4320, level=62,
                                             avg_frame_rate="240/1", bit_rate="19000000")))
    assert "E7" in laws(rep)


def test_e7_absent_when_level_is_adequate(tmp_path):
    _rc, rep = check(tmp_path, probe(vstream(level=40, avg_frame_rate="30/1")))
    assert "E7" not in laws(rep)


def test_e7_framerate_fallback_from_avg(tmp_path):
    _rc, rep = check(tmp_path, probe(vstream(avg_frame_rate="0/0", r_frame_rate="60/1", level=40)))
    assert "E7" in laws(rep)


def test_non_annex_a_level_idc(tmp_path):
    _rc, rep = check(tmp_path, probe(vstream(level=43)))
    assert "E7" in laws(rep)


# --------------------------------------------------------------------------
# E8 odd_dimensions
# --------------------------------------------------------------------------
def test_e8_odd_width(tmp_path):
    rc, rep = check(tmp_path, probe(vstream(width=1921, bit_rate="7000000")))
    assert rc == 1 and "E8" in laws(rep)


def test_e8_absent_for_even_dimensions(tmp_path):
    _rc, rep = check(tmp_path, probe(vstream(width=1920, height=1080)))
    assert "E8" not in laws(rep)


# --------------------------------------------------------------------------
# E9 bitrate_over_cap
# --------------------------------------------------------------------------
def test_e9_over_1080p_cap(tmp_path):
    rc, rep = check(tmp_path, probe(vstream(bit_rate="12000000")))
    assert rc == 1 and "E9" in laws(rep)


def test_e9_under_cap(tmp_path):
    _rc, rep = check(tmp_path, probe(vstream(bit_rate="7400000")))
    assert "E9" not in laws(rep)


def test_e9_band_switches_with_height(tmp_path):
    _rc, rep = check(tmp_path, probe(vstream(height=720, width=1280, bit_rate="6000000",
                                             level=31)))
    assert "E9" in laws(rep)
    _rc, rep = check(tmp_path, probe(vstream(height=720, width=1280, bit_rate="4800000",
                                             level=31)), name="ok720.json")
    assert "E9" not in laws(rep)


def test_e9_format_bitrate_used_when_stream_silent(tmp_path):
    """A single-video-stream probe: format bit_rate is the video bitrate."""
    _rc, rep = check(tmp_path, {"faststart": True, "streams": [vstream(bit_rate=None)],
                                "format": {"format_name": "mp4", "bit_rate": "12000000"}})
    assert "E9" in laws(rep)


# --------------------------------------------------------------------------
# E10 not_faststart / A4 faststart_unverified
# --------------------------------------------------------------------------
def test_e10_faststart_false(tmp_path):
    rc, rep = check(tmp_path, probe(vstream(), astream(), faststart=False))
    assert rc == 1 and "E10" in laws(rep)


def test_e10_moov_after_mdat(tmp_path):
    _rc, rep = check(tmp_path, probe(vstream(), astream(), faststart=None,
                                     fmt={"format_name": "mp4", "bit_rate": "7528123",
                                          "moov_offset": 4096, "mdat_offset": 48}))
    assert "E10" in laws(rep) and "A4" not in laws(rep)


def test_e10_tag_string_signal(tmp_path):
    _rc, rep = check(tmp_path, probe(vstream(), astream(), faststart=None,
                                     fmt={"format_name": "mp4", "bit_rate": "7528123",
                                          "tags": {"movflags": "+faststart"}}))
    assert "E10" not in laws(rep) and "A4" not in laws(rep)


def test_a4_when_silent(tmp_path):
    _rc, rep = check(tmp_path, probe(vstream(), astream(), faststart=None))
    assert "A4" in laws(rep) and "E10" not in laws(rep)


def test_a5_matroska_disables_e10(tmp_path):
    _rc, rep = check(tmp_path, {"faststart": False, "streams": [vstream()],
                                "format": {"format_name": "matroska,webm", "bit_rate": "7528123"}})
    assert "A5" in laws(rep) and "E10" not in laws(rep)


# --------------------------------------------------------------------------
# A1 / A2 / A3 / A6 / A7 / A8
# --------------------------------------------------------------------------
def test_a1_deprecated_full_range(tmp_path):
    _rc, rep = check(tmp_path, probe(vstream(pix_fmt="yuvj420p")))
    assert "A1" in laws(rep) and "E5" not in laws(rep)


def test_a2_declared_bitrate_drift(tmp_path):
    _rc, rep = check(tmp_path, probe(vstream(bit_rate="3000000"), astream(),
                                     declared_video_bitrate_bps=7400000))
    assert "A2" in laws(rep)


def test_a2_within_tolerance(tmp_path):
    _rc, rep = check(tmp_path, probe(vstream(bit_rate="7000000"), astream(),
                                     declared_video_bitrate_bps=7400000))
    assert "A2" not in laws(rep)


def test_a3_silent_and_exotic_audio(tmp_path):
    _rc, rep = check(tmp_path, probe(vstream()))
    assert "A3" in laws(rep)
    _rc, rep = check(tmp_path, probe(vstream(), astream(codec_name="pcm_s16le")))
    assert "A3" in laws(rep)
    _rc, rep = check(tmp_path, probe(vstream(), astream(codec_name="aac")))
    assert "A3" not in laws(rep)


def test_a6_lone_av1(tmp_path):
    av1 = vstream(codec_name="av1", codec_tag_string="av01 (0x31307661)",
                  bit_rate="3600000", profile="Main", level=None)
    _rc, rep = check(tmp_path, probe(av1, astream()))
    assert "A6" in laws(rep) and rep["error_count"] == 0


def test_a6_suppressed_by_stem_pair(tmp_path):
    """Same clip, both codecs -> the pair is compliant, no A6."""
    base = tmp_path / "pair.json"
    av1 = vstream(codec_name="av1", codec_tag_string="av01", bit_rate="3600000", profile="Main")
    base.write_text(json.dumps({"videos": {
        "hero-30s": probe(vstream(), astream()),
        "hero-30s-av1": probe(av1, astream())}}), encoding="utf-8")
    out = tmp_path / "pair.out.json"
    rc = cli.main([str(base), "--json-out", str(out), "-q"])
    rep = json.loads(out.read_text(encoding="utf-8"))
    assert rc == 0 and "A6" not in laws(rep) and rep["clips"] == 2


def test_a6_envelope_declaration_counts(tmp_path):
    av1 = vstream(codec_name="av1", codec_tag_string="av01", bit_rate="3600000", profile="Main")
    _rc, rep = check(tmp_path, probe(av1, astream(), fallback_h264=True))
    assert "A6" not in laws(rep)


def test_a7_hevc_and_vp8(tmp_path):
    _rc, rep = check(tmp_path, probe(vstream(codec_name="hevc", codec_tag_string="hvc1")))
    assert "A7" in laws(rep) and "E3" not in laws(rep)
    _rc, rep = check(tmp_path, probe(vstream(codec_name="vp8", codec_tag_string="vp08",
                                             pix_fmt="yuv420p")))
    assert "A7" in laws(rep)


def test_a8_unknown_level_sentinel(tmp_path):
    """FFmpeg reports level -1 / -99 when it cannot parse; that is not a pass."""
    _rc, rep = check(tmp_path, probe(vstream(level=-99)))
    assert "A8" in laws(rep) and "E7" not in laws(rep)


def test_a8_missing_profile(tmp_path):
    _rc, rep = check(tmp_path, probe(vstream(profile=None)))
    assert "A8" in laws(rep) and "E6" not in laws(rep)


def test_a8_no_framerate(tmp_path):
    _rc, rep = check(tmp_path, probe(vstream(avg_frame_rate=None, r_frame_rate=None)))
    assert "A8" in laws(rep)


# --------------------------------------------------------------------------
# input shapes
# --------------------------------------------------------------------------
def test_raw_ffprobe_shape(tmp_path):
    doc = {"streams": [vstream(width=1280, height=720, level=31, bit_rate="4800000"), astream()],
           "format": {"format_name": "mp4", "bit_rate": "4928000", "tags": {"faststart": "true"}}}
    rc, rep = check(tmp_path, doc)
    assert rc == 0 and rep["clips"] == 1 and rep["error_count"] == 0


def test_flat_single_stream_shape(tmp_path):
    doc = {"id": "bare-720p", "codec_type": "video", "codec_name": "h264", "codec_tag_string": "avc1",
           "width": 1280, "height": 720, "pix_fmt": "yuv420p", "profile": "Main", "level": 31,
           "avg_frame_rate": "30/1", "bit_rate": "4800000",
           "format": {"format_name": "mp4", "bit_rate": "4900000"}}
    _rc, rep = check(tmp_path, doc)
    assert "E2" not in laws(rep) and "E9" not in laws(rep)
    assert rep["clips_detail"][0]["id"] == "bare-720p"


def test_kv_list_shape_matches_review_pack(tmp_path):
    doc = {"videos": {"intro-90s.mp4": ["codec_name=h264", "profile=High", "pix_fmt=yuv420p",
                                         "level=40", "width=1920", "height=1080",
                                         "avg_frame_rate=30/1", "bit_rate=7400000"]}}
    _rc, rep = check(tmp_path, doc)
    clip = rep["clips_detail"][0]
    assert clip["class"] == "1080p" and clip["video_bitrate_bps"] == 7400000
    assert "E2" not in laws(rep) and "A4" in laws(rep)


def test_kv_list_detects_defect(tmp_path):
    doc = {"videos": {"bad.mp4": ["codec_name=hevc", "pix_fmt=yuv420p", "width=1080",
                                  "height=1920", "level=150"]}}
    _rc, rep = check(tmp_path, doc)
    assert "E2" in laws(rep) or "A7" in laws(rep)


def test_list_of_envelopes(tmp_path):
    doc = [probe(vstream(), astream()), probe(vstream(pix_fmt="yuv444p"))]
    _rc, rep = check(tmp_path, doc)
    assert rep["clips"] == 2 and "E5" in laws(rep)


# --------------------------------------------------------------------------
# policy override
# --------------------------------------------------------------------------
def test_policy_caps_override(tmp_path):
    pol = tmp_path / "policy.json"
    pol.write_text(json.dumps({"codec_caps_kbps": {"1080p": 6000}, "bitrate_tolerance": 0.1}),
                   encoding="utf-8")
    path = tmp_path / "clip.json"
    path.write_text(json.dumps(probe(vstream(bit_rate="7400000"), astream())), encoding="utf-8")
    out = tmp_path / "o.json"
    rc = cli.main([str(path), "--policy", str(pol), "--json-out", str(out), "-q"])
    rep = json.loads(out.read_text(encoding="utf-8"))
    assert rc == 1 and "E9" in laws(rep)
    assert rep["policy"]["codec_caps_kbps"]["1080p"] == 6000
    assert rep["policy"]["bitrate_tolerance"] == 0.1


def test_policy_per_envelope_wins(tmp_path):
    doc = probe(vstream(bit_rate="7400000"), astream(), faststart=True)
    doc["probe_policy"] = None
    doc["policy"] = {"codec_caps_kbps": {"1080p": 20000}}
    _rc, rep = check(tmp_path, doc)
    assert "E9" not in laws(rep)


# --------------------------------------------------------------------------
# exit codes / flags
# --------------------------------------------------------------------------
def test_strict_advisories_exit_code(tmp_path):
    path = tmp_path / "adv.json"
    path.write_text(json.dumps(probe(vstream())), encoding="utf-8")
    out = tmp_path / "adv.out.json"
    assert cli.main([str(path), "--json-out", str(out), "-q"]) == 0
    assert cli.main([str(path), "--json-out", str(out), "-q", "--strict-advisories"]) == 1


def test_markdown_report_written(tmp_path):
    md = tmp_path / "r.md"
    path = tmp_path / "clip.json"
    path.write_text(json.dumps(probe(vstream(bit_rate="12000000"), astream())), encoding="utf-8")
    rc = cli.main([str(path), "--md", str(md), "-q"])
    text = md.read_text(encoding="utf-8")
    assert rc == 1 and "l3-portfolio/codec-profile-check/v1" in text
    assert "bitrate_over_cap" in text and "1080p" in text


def test_dir_walk_skips_policy_sibling(tmp_path):
    d = tmp_path / "probes"
    d.mkdir()
    (d / "clip.json").write_text(json.dumps(probe(vstream(), astream())), encoding="utf-8")
    (d / "policy.json").write_text(json.dumps({"codec_caps_kbps": {"1080p": 8000}}), encoding="utf-8")
    out = tmp_path / "w.json"
    rc = cli.main(["--root", str(d), "--json-out", str(out), "-q"])
    rep = json.loads(out.read_text(encoding="utf-8"))
    assert rc == 0 and rep["files_read"] == 1


def test_max_files_guard(tmp_path):
    d = tmp_path / "many"
    d.mkdir()
    for i in range(3):
        (d / ("c%d.json" % i)).write_text(json.dumps(probe(vstream(), astream())), encoding="utf-8")
    out = tmp_path / "m.json"
    rc = cli.main(["--root", str(d), "--max-files", "2", "--json-out", str(out), "-q"])
    assert rc == 2 and not out.exists()


# --------------------------------------------------------------------------
# input errors, not findings
# --------------------------------------------------------------------------
def test_garbage_is_input_error(tmp_path):
    path = tmp_path / "junk.json"
    path.write_text("{\"note\": \"not a probe at all\"}", encoding="utf-8")
    assert cli.main([str(path), "-q"]) == 2


def test_malformed_json_is_input_error(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text("{\"streams\": [", encoding="utf-8")
    assert cli.main([str(path), "-q"]) == 2


def test_missing_file_is_input_error(tmp_path):
    assert cli.main([str(tmp_path / "nope.json"), "-q"]) == 2


def test_banned_history_path_refused(tmp_path):
    assert cli.main(["/home/jonathon/ZWork/L2-GlassThorn/probe.json", "-q"]) == 2


def test_no_input_is_usage_error():
    assert cli.main([]) == 2


# --------------------------------------------------------------------------
# committed fixtures + law coverage
# --------------------------------------------------------------------------
def test_clean_fixture_has_no_errors(tmp_path):
    out = tmp_path / "clean.out.json"
    assert cli.main([str(FIX / "clean.json"), "--json-out", str(out), "-q"]) == 0
    rep = json.loads(out.read_text(encoding="utf-8"))
    assert rep["error_count"] == 0
    assert "A6" not in {f["law"] for f in rep["findings"]}


def test_defects_fixture_fires_every_error_law(tmp_path):
    out = tmp_path / "defects.out.json"
    rc = cli.main([str(FIX / "defects.json"), "--json-out", str(out), "-q"])
    rep = json.loads(out.read_text(encoding="utf-8"))
    fired = {f["law"] for f in rep["findings"]}
    assert rc == 1 and set(cli.ERROR_LAWS) <= fired, sorted(set(cli.ERROR_LAWS) - fired)


def test_policy_fixture_is_loadable():
    pol = json.loads((FIX / "policy.json").read_text(encoding="utf-8"))
    assert pol["codec_caps_kbps"]["480p"] == 1800


# --------------------------------------------------------------------------
# table helpers (pure)
# --------------------------------------------------------------------------
def test_required_level_matches_annex_a_geometry():
    assert cli.required_level(1920, 1080, 30.0)[0] == 40
    assert cli.required_level(1920, 1080, 60.0)[0] == 42
    assert cli.required_level(1280, 720, 60.0)[0] == 32
    assert cli.required_level(3840, 2160, 30.0)[0] == 51
    assert cli.required_level(7680, 4320, 240.0)[0] == 0


def test_pair_stem_strips_codec_tokens():
    assert cli.pair_stem("hero-30s-av1") == cli.pair_stem("hero-30s")
    assert cli.pair_stem("intro_90s_h264.mp4") == "intro-90s-mp4"
    assert cli.pair_stem("av1-only-loose") != cli.pair_stem("hero-30s")


def test_norm_helpers():
    assert cli.norm_tag("avc1 (0x31637661)") == "avc1"
    assert cli.norm_tag(None) is None
    assert cli.norm_codec("H.264") == "h264"
    assert cli.as_int_idc("4.2") == 42 and cli.as_int_idc(-1) is None
    assert abs(cli.frac("30000/1001") - 30000 / 1001) < 1e-12
    assert cli.res_class(2160) == "4k" and cli.res_class(480) == "480p"
    assert cli.res_class(640) == "720p" and cli.res_class(3840) == "larger"
