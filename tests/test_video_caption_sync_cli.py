"""Behavioral pins for scripts/video_caption_sync_cli.py.

Every fixture is built under tmp_path: no repo asset is touched, no media is
written, no clock or RNG is read. Tests assert observable CLI facts (rc,
finding codes, measured overshoot) rather than internal state.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "scripts" / "video_caption_sync_cli.py"

CLEAN_VTT = """WEBVTT

00:00:00.000 --> 00:00:08.000
first beat

00:00:08.000 --> 00:00:30.000
last beat
"""


def _run(manifest: Path, *extra: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--manifest", str(manifest), *extra],
        capture_output=True, text=True, timeout=60)


def _manifest(tmp: Path, vtt: str | None, **entry) -> Path:
    if vtt is not None:
        (tmp / "clip.vtt").write_text(vtt, encoding="utf-8")
    body = {"slug": "clip", "duration_s": 30.0, "source": "clip.vtt"}
    body.update(entry)
    path = tmp / "manifest.json"
    path.write_text(json.dumps({"entries": [body]}), encoding="utf-8")
    return path


def test_clean_track_exits_zero_with_no_findings(tmp_path: Path):
    res = _run(_manifest(tmp_path, CLEAN_VTT), "--json")
    assert res.returncode == 0, res.stderr
    payload = json.loads(res.stdout)
    assert payload["schema"] == "l3-portfolio/video-caption-sync/v1"
    assert payload["counts"]["findings_total"] == 0
    assert payload["rows"][0]["overshoot_s"] == 0.0


def test_cue_ending_past_duration_is_severe_with_measured_overshoot(tmp_path: Path):
    res = _run(_manifest(tmp_path, CLEAN_VTT, duration_s=20.0), "--json")
    assert res.returncode == 1
    payload = json.loads(res.stdout)
    codes = {f["code"] for f in payload["findings"]}
    # overshooting the end must not also be reported as "ends early"
    assert codes == {"S1_cue_end_past_duration"}
    assert payload["rows"][0]["overshoot_s"] == 10.0
    detail = next(f["detail"] for f in payload["findings"]
                  if f["code"] == "S1_cue_end_past_duration")
    assert "10.000s past" in detail


def test_cue_starting_at_or_after_duration_is_unshowable(tmp_path: Path):
    vtt = "WEBVTT\n\n00:00:31.000 --> 00:00:35.000\ntoo late\n"
    res = _run(_manifest(tmp_path, vtt), "--json")
    assert res.returncode == 1
    codes = {f["code"] for f in json.loads(res.stdout)["findings"]}
    assert "S2_cue_start_past_duration" in codes
    assert "S1_cue_end_past_duration" not in codes


def test_track_ending_early_is_advisory_only_and_keeps_rc_zero(tmp_path: Path):
    vtt = "WEBVTT\n\n00:00:00.000 --> 00:00:20.000\npartial\n"
    res = _run(_manifest(tmp_path, vtt), "--json")
    assert res.returncode == 0
    findings = json.loads(res.stdout)["findings"]
    assert [f["code"] for f in findings] == ["A1_track_ends_early"]


def test_early_threshold_suppresses_the_advisory(tmp_path: Path):
    vtt = "WEBVTT\n\n00:00:00.000 --> 00:00:29.500\nalmost full\n"
    # 0.5 s of uncaptioned tail is under the default 1.0 s advisory threshold
    assert _run(_manifest(tmp_path, vtt), "--json").returncode == 0
    res = _run(_manifest(tmp_path, vtt), "--early-s", "0.1", "--json")
    assert [f["code"] for f in json.loads(res.stdout)["findings"]] == [
        "A1_track_ends_early"]


def test_tolerance_absorbs_a_subframe_overshoot(tmp_path: Path):
    vtt = "WEBVTT\n\n00:00:00.000 --> 00:00:30.040\none frame over\n"
    assert _run(_manifest(tmp_path, vtt), "--json").returncode == 0
    res = _run(_manifest(tmp_path, vtt), "--tolerance-s", "0", "--json")
    assert res.returncode == 1


def test_fail_closed_laws_on_missing_header_and_absent_caption(tmp_path: Path):
    res = _run(_manifest(tmp_path, "00:00:00.000 --> 00:00:01.000\nno header\n"),
               "--json")
    assert res.returncode == 1
    assert "S4_missing_header" in {f["code"] for f in
                                   json.loads(res.stdout)["findings"]}

    (tmp_path / "manifest.json").write_text(
        json.dumps({"entries": [{"slug": "clip", "duration_s": 30.0,
                                 "source": "gone.vtt"}]}), encoding="utf-8")
    res = _run(tmp_path / "manifest.json", "--json")
    assert res.returncode == 1
    assert "S6_caption_missing" in {f["code"] for f in
                                    json.loads(res.stdout)["findings"]}


def test_bad_timing_and_zero_cues_are_reported_not_skipped(tmp_path: Path):
    res = _run(_manifest(tmp_path, "WEBVTT\n\n00:00:XX.000 --> 00:00:01.000\nx\n"),
               "--json")
    assert res.returncode == 1
    codes = {f["code"] for f in json.loads(res.stdout)["findings"]}
    assert codes == {"S3_bad_timing", "S5_zero_cues"}

    res = _run(_manifest(tmp_path, "WEBVTT\n\n"), "--json")
    assert "S5_zero_cues" in {f["code"] for f in json.loads(res.stdout)["findings"]}


def test_bare_array_manifest_matches_the_shipped_video_manifest_shape(
        tmp_path: Path):
    (tmp_path / "clip.vtt").write_text(CLEAN_VTT, encoding="utf-8")
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps([{"slug": "clip", "duration_s": 30.0,
                                 "source": "clip.vtt"}]), encoding="utf-8")
    res = _run(path, "--json")
    assert res.returncode == 0
    assert json.loads(res.stdout)["counts"]["cues_total"] == 2


def test_entry_without_duration_or_caption_is_flagged(tmp_path: Path):
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps({"entries": [
        {"slug": "no-dur", "source": "clip.vtt"},
        {"slug": "no-cap", "duration_s": 12.0},
    ]}), encoding="utf-8")
    res = _run(path, "--json")
    payload = json.loads(res.stdout)
    assert res.returncode == 1
    assert {f["code"] for f in payload["findings"]} == {
        "S7_duration_invalid", "A2_entry_without_caption"}


def test_malformed_manifest_and_negative_tolerance_exit_two(tmp_path: Path):
    path = tmp_path / "manifest.json"
    path.write_text("{ not json", encoding="utf-8")
    res = _run(path)
    assert res.returncode == 2
    assert "l3-portfolio/video-caption-sync/v1" in res.stderr

    res = _run(_manifest(tmp_path, CLEAN_VTT), "--tolerance-s", "-1")
    assert res.returncode == 2
    assert res.stdout == ""


def test_output_is_deterministic_across_runs(tmp_path: Path):
    man = _manifest(tmp_path, CLEAN_VTT, duration_s=20.0)
    first, second = _run(man, "--json"), _run(man, "--json")
    assert first.stdout == second.stdout
    assert first.returncode == second.returncode
