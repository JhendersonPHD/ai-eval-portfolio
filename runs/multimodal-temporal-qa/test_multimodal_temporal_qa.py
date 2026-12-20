"""Offline regression tests for CS 12: Multimodal Temporal Consistency & Judge Calibration."""
import json
from pathlib import Path

from eval_video_qa import evaluate, run_stereo_parallax_benchmark, run_tmp_collision_benchmark

RUN_DIR = Path(__file__).resolve().parent


def test_deterministic_reproduction(tmp_path):
    r1 = evaluate(tmp_path / "r1")
    r2 = evaluate(tmp_path / "r2")
    assert r1["raw_sha256"] == r2["raw_sha256"]
    committed = json.loads((RUN_DIR / "results.json").read_text(encoding="utf-8"))
    assert committed["raw_sha256"] == r1["raw_sha256"]


def test_tmp_collision_reproduction_and_isolation():
    tr = run_tmp_collision_benchmark()
    assert tr["shared_tmp_swing_points"] == 50.0
    assert tr["isolated_mkdtemp_variance"] == 0.0
    assert tr["passed"] is True


def test_temporal_qa_sensitivity_specificity(tmp_path):
    res = evaluate(tmp_path)
    qa = res["temporal_qa_benchmark"]
    assert qa["n_clips"] == 40
    assert qa["legacy_defect_sensitivity"] == 0.0
    assert qa["calibrated_defect_sensitivity"] == 1.0
    assert qa["calibrated_clean_specificity"] == 1.0
    assert qa["hue_shift_negative_control"]["passed"] is True


def test_stereo_parallax_1px_vs_2px_and_short_clip_clamp():
    px = run_stereo_parallax_benchmark()
    assert px["passed"] is True
    assert px["cases"]["odd_stereo_3px"]["step_2px_pm20"]["verdict"] == "FAIL"
    assert px["cases"]["odd_stereo_3px"]["step_1px_pm30"]["verdict"] == "PASS"
    assert px["cases"]["odd_stereo_3px"]["step_1px_pm30"]["best_shift_px"] == 3
    assert px["cases"]["mono_0px_control"]["step_1px_pm30"]["verdict"] == "FAIL"
    assert px["short_clip_clamp"]["clamped_in_bounds"] is True


def test_frame_measurements_join_the_per_clip_verdicts(tmp_path):
    """The per-frame artifact must cover every clip and be able to
    REPRODUCE the committed per-clip aggregates from its own raw numbers.

    This is the invariant the site's threshold slider depends on: the slider
    recomputes verdicts at a different threshold, so the per-frame file has
    to contain enough to re-derive the aggregates rather than just the
    already-rounded medians.
    """
    res = evaluate(tmp_path)
    frames = [json.loads(l) for l in (tmp_path / "raw" / "frames.jsonl").read_text().splitlines()]
    clips = [json.loads(l) for l in (tmp_path / "raw" / "clips.jsonl").read_text().splitlines()]

    assert len(frames) == 40 == len(clips)
    assert {f["id"] for f in frames} == {c["id"] for c in clips}

    by_id = {f["id"]: f for f in frames}
    for c in clips:
        f = by_id[c["id"]]
        cos = f["target_cos"]
        assert len(cos) == 8
        # the median of the raw per-frame cosines must reproduce the
        # committed aggregate to the committed precision
        assert abs(round(sorted(cos)[3:5][0] / 2 + sorted(cos)[3:5][1] / 2, 4)
                   - c["median_target_cos"]) < 0.001
        # the pass ratio must also re-derive from the same raw numbers
        ratio = sum(1 for v in cos if v >= 0.55) / len(cos)
        assert abs(ratio - c["pass_ratio"]) < 0.001
        # the roster margin must re-derive from the decoy medians
        margin = c["median_target_cos"] - max(f["decoy_median_cos"].values())
        assert abs(margin - c["roster_margin"]) < 0.002

    # the shipped artifact's hash must match the committed one
    committed = json.loads((RUN_DIR / "results.json").read_text(encoding="utf-8"))
    assert committed["frame_measurements"]["sha256"] == res["frame_measurements"]["sha256"]
    assert committed["frame_measurements"]["n_clips"] == 40
    # and the per-clip citation must NOT have moved
    assert committed["raw_sha256"] == res["raw_sha256"]
    assert committed["raw_sha256"].startswith("fa93579c3512")
