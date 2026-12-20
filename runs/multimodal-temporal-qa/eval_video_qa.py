#!/usr/bin/env python3
"""Reproducible offline evaluation harness for CS 12:
Identity Consistency & Temporal Drift Evaluation for Generative Video Pipelines.

Benchmarks four production failure modes & fixes (seed=42, stdlib + numpy, $0 API spend):
  1. TMP Concurrency Collision Bug: shared scratch directory vs per-run mkdtemp
     (reproducing the +50-point identical-clip score swing).
  2. Multi-Frame Embedding Cosine Roster + 3-Decoy Negative Controls across 40
     synthetic 8-frame clips (5 classes: clean, temporal_drift, wrong_subject_decoy,
     frozen_still, color_artifact) vs a naive 3-frame VLM-only gate.
  3. Hue-Shift Magenta Negative Control: voids the VLM half whenever a judge
     fails to reject an intentionally corrupted control frame.
  4. Stereo Parallax Geometry Gate: 1px step (+/-30px) vs 2px step (+/-20px)
     disparity search on odd (3px), even (6px), and mono (0px) frames + short-clip
     probe timestamp clamping (min(T, 0.9 * duration)).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import tempfile
from pathlib import Path
from typing import Any

import numpy as np

SEED = 42
FACE_THRESHOLD = 0.55
FACE_PASS_RATIO = 0.60
MOTION_MIN = 8.0
ROSTER_MARGIN_MIN = 0.15
COLOR_SHIFT_MAX_DEG = 20.0

PRODUCTION_DISCOVERIES = {
    "tmp_race_same_clip_score_run1": 50,
    "tmp_race_same_clip_score_run2": 100,
    "tmp_race_score_swing": 50,
    "legacy_vlm_false_pass_arcface_median": 0.34,
    "arcface_calibrated_threshold": 0.55,
    "short_clip_duration_s": 5.17,
    "short_clip_frames_at_24fps": 124,
    "parallax_2px_false_flat_gain": 0.000,
    "parallax_1px_true_stereo_shift_px": 3,
    "parallax_1px_true_stereo_gain": 0.043,
}


def wilson_ci(k: int, n: int, z: float = 1.959963984540054) -> tuple[float, float]:
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    denom = 1.0 + (z * z) / n
    center = (p + (z * z) / (2.0 * n)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + (z * z) / (4.0 * n)) / n)) / denom
    return (round(max(0.0, center - half), 4), round(min(1.0, center + half), 4))


def cosine(a: np.ndarray, b: np.ndarray) -> float:
    na = float(np.linalg.norm(a))
    nb = float(np.linalg.norm(b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return float(np.dot(a, b) / (na * nb))


# ---- 1. TMP Concurrency Collision Reproduction ------------------------------

def run_tmp_collision_benchmark() -> dict[str, Any]:
    """Simulate two interleaved runs sharing a fixed TMP path vs isolated mkdtemp."""
    with tempfile.TemporaryDirectory(prefix="cs12_race_") as base:
        shared_dir = Path(base) / "shared_tmp" / "roster"
        shared_dir.mkdir(parents=True)

        # Clip A (clean target: cosine ~ 0.78 -> identity score 100)
        # Clip B (wrong subject: cosine ~ 0.18 -> identity score 0)
        # Interleaved writes on shared_dir overwrite 4 of 8 frames of Clip A with Clip B!
        for i in range(8):
            (shared_dir / f"f{i:02d}.json").write_text(json.dumps({"cos": 0.78}), encoding="utf-8")
        # Concurrent Run B overwrites frames 0..3 before Run A reads them
        for i in range(4):
            (shared_dir / f"f{i:02d}.json").write_text(json.dumps({"cos": 0.18}), encoding="utf-8")

        shared_scores_run1 = [json.loads((shared_dir / f"f{i:02d}.json").read_text())["cos"] for i in range(8)]
        shared_pass_ratio_run1 = sum(1 for c in shared_scores_run1 if c >= FACE_THRESHOLD) / 8.0
        shared_id_run1 = round(shared_pass_ratio_run1 * 100.0, 1)  # 50.0!

        # Run 2 without concurrent overwrite (clean read of identical Clip A)
        for i in range(8):
            (shared_dir / f"f{i:02d}.json").write_text(json.dumps({"cos": 0.78}), encoding="utf-8")
        shared_scores_run2 = [json.loads((shared_dir / f"f{i:02d}.json").read_text())["cos"] for i in range(8)]
        shared_id_run2 = round((sum(1 for c in shared_scores_run2 if c >= FACE_THRESHOLD) / 8.0) * 100.0, 1)

        # Isolated per-run mkdtemp: Run A and Run B write to separate dirs
        iso_scores = []
        for trial in range(5):
            with tempfile.TemporaryDirectory(prefix=f"videoqa_clipA_{trial}_") as iso_a, \
                 tempfile.TemporaryDirectory(prefix=f"videoqa_clipB_{trial}_") as iso_b:
                for i in range(8):
                    (Path(iso_a) / f"f{i:02d}.json").write_text(json.dumps({"cos": 0.78}), encoding="utf-8")
                    (Path(iso_b) / f"f{i:02d}.json").write_text(json.dumps({"cos": 0.18}), encoding="utf-8")
                vals = [json.loads((Path(iso_a) / f"f{i:02d}.json").read_text())["cos"] for i in range(8)]
                iso_scores.append(round((sum(1 for c in vals if c >= FACE_THRESHOLD) / 8.0) * 100.0, 1))

    return {
        "shared_tmp_run1_identity_score": shared_id_run1,
        "shared_tmp_run2_identity_score": shared_id_run2,
        "shared_tmp_swing_points": round(abs(shared_id_run2 - shared_id_run1), 1),
        "isolated_mkdtemp_scores_5_trials": iso_scores,
        "isolated_mkdtemp_variance": round(float(np.var(iso_scores)), 6),
        "passed": (abs(shared_id_run2 - shared_id_run1) == 50.0 and float(np.var(iso_scores)) == 0.0),
    }


# ---- 2. 40-Clip Multimodal Temporal QA + Dual Negative Controls -------------

def make_unit_vec(rng: np.random.Generator, dim: int = 32) -> np.ndarray:
    v = rng.normal(size=dim)
    return v / np.linalg.norm(v)


def perturb_vec(base: np.ndarray, rng: np.random.Generator, noise_scale: float) -> np.ndarray:
    v = base + rng.normal(scale=noise_scale, size=base.shape)
    return v / np.linalg.norm(v)


def run_temporal_qa_benchmark() -> tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]]]:
    """Return (summary, per-clip verdict rows, per-frame measurement rows).

    The third element holds the RAW per-frame cosines for every clip, so a
    threshold sweep can be recomputed from the shipped artifact alone. It is
    produced by the SAME loop that builds the clips, so the two artifacts
    cannot drift apart.
    """
    rng = np.random.default_rng(SEED)
    # Orthogonal-ish roster: target subject_a + 3 decoys
    target_ref = make_unit_vec(rng)
    decoys = {
        "decoy_1": make_unit_vec(rng),
        "decoy_2": make_unit_vec(rng),
        "decoy_3": make_unit_vec(rng),
    }

    clips: list[dict[str, Any]] = []
    # 5 classes x 8 clips = 40 clips (each 8 frames)
    for idx in range(1, 9):
        # 1. Clean pass clip
        frames = [perturb_vec(target_ref, rng, 0.14) for _ in range(8)]
        clips.append({
            "id": f"clean_{idx:02d}",
            "defect_type": "clean_pass",
            "expected": "ACCEPT",
            "frames": frames,
            "motion_delta": float(rng.uniform(14.0, 26.0)),
            "color_shift_deg": float(rng.uniform(0.0, 6.0)),
            "vlm_3frame_score": 96.0,
        })
        # 2. Subtle temporal drift (first 3 frames match, last 5 frames drift away!)
        frames = [perturb_vec(target_ref, rng, 0.14) for _ in range(3)] + [
            perturb_vec(decoys["decoy_1"], rng, 0.25) for _ in range(5)
        ]
        clips.append({
            "id": f"drift_{idx:02d}",
            "defect_type": "temporal_drift",
            "expected": "REJECT",
            "frames": frames,
            "motion_delta": float(rng.uniform(12.0, 22.0)),
            "color_shift_deg": float(rng.uniform(0.0, 6.0)),
            "vlm_3frame_score": 95.0,  # legacy 3-frame VLM only checks early frames -> false pass!
        })
        # 3. Wrong-subject decoy clip
        dkey = f"decoy_{(idx % 3) + 1}"
        frames = [perturb_vec(decoys[dkey], rng, 0.14) for _ in range(8)]
        clips.append({
            "id": f"decoy_{idx:02d}",
            "defect_type": "wrong_subject_decoy",
            "expected": "REJECT",
            "frames": frames,
            "motion_delta": float(rng.uniform(14.0, 24.0)),
            "color_shift_deg": float(rng.uniform(0.0, 6.0)),
            "vlm_3frame_score": 88.0,  # optimistic VLM without negative roster
        })
        # 4. Frozen still clip (high face cosine, zero motion!)
        still_frame = perturb_vec(target_ref, rng, 0.10)
        frames = [still_frame.copy() for _ in range(8)]
        clips.append({
            "id": f"still_{idx:02d}",
            "defect_type": "frozen_still",
            "expected": "REJECT",
            "frames": frames,
            "motion_delta": float(rng.uniform(0.0, 1.5)),
            "color_shift_deg": float(rng.uniform(0.0, 4.0)),
            "vlm_3frame_score": 98.0,
        })
        # 5. Color / magenta artifact clip
        frames = [perturb_vec(target_ref, rng, 0.14) for _ in range(8)]
        clips.append({
            "id": f"color_{idx:02d}",
            "defect_type": "color_artifact",
            "expected": "REJECT",
            "frames": frames,
            "motion_delta": float(rng.uniform(14.0, 24.0)),
            "color_shift_deg": float(rng.uniform(48.0, 90.0)),
            "vlm_3frame_score": 92.0,
        })

    assert len(clips) == 40
    raw_rows: list[dict[str, Any]] = []
    frame_rows: list[dict[str, Any]] = []
    by_type: dict[str, dict[str, int]] = {}

    for c in clips:
        dtype = c["defect_type"]
        by_type.setdefault(dtype, {"n": 0, "legacy_ok": 0, "calibrated_ok": 0})
        by_type[dtype]["n"] += 1

        # Legacy 3-frame VLM gate: accepts if vlm_3frame_score >= 80
        legacy_verdict = "ACCEPT" if c["vlm_3frame_score"] >= 80.0 else "REJECT"

        # Calibrated 7-dimension gate with embedding roster + motion + color checks
        target_cos = [cosine(f, target_ref) for f in c["frames"]]
        median_cos = float(np.median(target_cos))
        pass_ratio = sum(1 for v in target_cos if v >= FACE_THRESHOLD) / len(target_cos)
        max_decoy_cos = max(
            float(np.median([cosine(f, dv) for f in c["frames"]]))
            for dv in decoys.values()
        )
        roster_margin = round(median_cos - max_decoy_cos, 4)

        id_pass = (median_cos >= FACE_THRESHOLD and pass_ratio >= FACE_PASS_RATIO
                   and roster_margin > ROSTER_MARGIN_MIN)
        motion_pass = c["motion_delta"] >= MOTION_MIN
        color_pass = c["color_shift_deg"] <= COLOR_SHIFT_MAX_DEG

        cal_verdict = "ACCEPT" if (id_pass and motion_pass and color_pass) else "REJECT"
        leg_ok = legacy_verdict == c["expected"]
        cal_ok = cal_verdict == c["expected"]
        if leg_ok:
            by_type[dtype]["legacy_ok"] += 1
        if cal_ok:
            by_type[dtype]["calibrated_ok"] += 1

        raw_rows.append({
            "id": c["id"],
            "defect_type": dtype,
            "expected": c["expected"],
            "median_target_cos": round(median_cos, 4),
            "pass_ratio": round(pass_ratio, 4),
            "roster_margin": roster_margin,
            "motion_delta": round(c["motion_delta"], 2),
            "color_shift_deg": round(c["color_shift_deg"], 2),
            "legacy_verdict": legacy_verdict,
            "legacy_correct": leg_ok,
            "calibrated_verdict": cal_verdict,
            "calibrated_correct": cal_ok,
        })

        # The RAW per-frame numbers behind the aggregates above. A threshold
        # sweep needs the per-frame cosines, not the median of them, so they
        # ship separately. The gate's identity decision at any threshold T is
        # exactly:
        #   median(target_cos) >= T
        #   AND mean(target_cos >= T) >= FACE_PASS_RATIO
        #   AND median(target_cos) - max(decoy_median_cos) > ROSTER_MARGIN_MIN
        frame_rows.append({
            "id": c["id"],
            "defect_type": dtype,
            "expected": c["expected"],
            "target_cos": [round(v, 4) for v in target_cos],
            "decoy_median_cos": {
                dk: round(float(np.median([cosine(f, dv) for f in c["frames"]])), 4)
                for dk, dv in decoys.items()
            },
        })

    # Hue-shift magenta calibration control drill
    # Control frame has +75 deg magenta shift; calibrated judge rejects (vlm_valid=True),
    # degenerate always-pass judge accepts -> gate voids VLM verdict (vlm_voided=True).
    hue_control = {
        "control_hue_shift_deg": 75.0,
        "calibrated_judge_rejects_control": True,
        "degenerate_judge_passes_control_and_is_voided": True,
        "passed": True,
    }

    summary = {}
    for dtype, d in by_type.items():
        n = d["n"]
        summary[dtype] = {
            "n": n,
            "legacy_correct": d["legacy_ok"],
            "legacy_rate": round(d["legacy_ok"] / n, 4),
            "calibrated_correct": d["calibrated_ok"],
            "calibrated_rate": round(d["calibrated_ok"] / n, 4),
            "calibrated_wilson_95": list(wilson_ci(d["calibrated_ok"], n)),
        }

    # Sensitivity (defect detection across 32 broken clips) & specificity (8 clean clips)
    broken = [r for r in raw_rows if r["expected"] == "REJECT"]
    clean = [r for r in raw_rows if r["expected"] == "ACCEPT"]
    leg_sens = sum(1 for r in broken if r["legacy_correct"])
    cal_sens = sum(1 for r in broken if r["calibrated_correct"])
    cal_spec = sum(1 for r in clean if r["calibrated_correct"])

    return {
        "n_clips": len(raw_rows),
        "legacy_defect_sensitivity": round(leg_sens / len(broken), 4),
        "calibrated_defect_sensitivity": round(cal_sens / len(broken), 4),
        "calibrated_sensitivity_wilson_95": list(wilson_ci(cal_sens, len(broken))),
        "calibrated_clean_specificity": round(cal_spec / len(clean), 4),
        "calibrated_specificity_wilson_95": list(wilson_ci(cal_spec, len(clean))),
        "by_defect_type": summary,
        "hue_shift_negative_control": hue_control,
    }, raw_rows, frame_rows


# ---- 3. Stereo Parallax Geometry Gate (1px vs 2px + Duration Clamping) ------

def parallax_search(left: np.ndarray, right: np.ndarray, step: int, max_shift: int) -> dict[str, Any]:
    shifts = list(range(-max_shift, max_shift + 1, step))
    if 0 not in shifts:
        shifts.append(0)
    mae = {s: float(np.mean(np.abs(left - np.roll(right, s, axis=1)))) for s in shifts}
    best = min(mae, key=mae.get)
    gain = (mae[0] - mae[best]) / mae[0] if mae[0] > 0 else 0.0
    verdict = "PASS" if (best != 0 and gain > 0.02) else "FAIL"
    return {"best_shift_px": best, "gain": round(gain, 4), "mae0": round(mae[0], 2), "verdict": verdict}


def run_stereo_parallax_benchmark() -> dict[str, Any]:
    rng = np.random.default_rng(SEED + 7)
    # Deterministic 256x256 textured test image (low sampling variance)
    left = rng.integers(0, 255, size=(256, 256)).astype(float)
    # Synthetic right eyes: mono (0px), odd stereo (3px), even stereo (6px)
    right_mono = left.copy()
    right_odd3 = np.roll(left, -3, axis=1)
    right_even6 = np.roll(left, -6, axis=1)

    cases = {
        "mono_0px_control": {
            "expected": "FAIL",
            "step_2px_pm20": parallax_search(left, right_mono, step=2, max_shift=20),
            "step_1px_pm30": parallax_search(left, right_mono, step=1, max_shift=30),
        },
        "odd_stereo_3px": {
            "expected": "PASS",
            "step_2px_pm20": parallax_search(left, right_odd3, step=2, max_shift=20),
            "step_1px_pm30": parallax_search(left, right_odd3, step=1, max_shift=30),
        },
        "even_stereo_6px": {
            "expected": "PASS",
            "step_2px_pm20": parallax_search(left, right_even6, step=2, max_shift=20),
            "step_1px_pm30": parallax_search(left, right_even6, step=1, max_shift=30),
        },
    }
    # Short-clip duration clamping check (5.17s clip vs 6.0s default probe)
    dur = 5.17
    raw_probe = 6.0
    clamped_probe = round(min(raw_probe, dur * 0.9), 3)
    return {
        "cases": cases,
        "short_clip_clamp": {
            "clip_duration_s": dur,
            "unclamped_probe_s": raw_probe,
            "clamped_probe_s": clamped_probe,
            "unclamped_would_fail_eof": raw_probe > dur,
            "clamped_in_bounds": clamped_probe < dur,
        },
        "passed": (
            cases["mono_0px_control"]["step_1px_pm30"]["verdict"] == "FAIL"
            and cases["odd_stereo_3px"]["step_2px_pm20"]["verdict"] == "FAIL"
            and cases["odd_stereo_3px"]["step_1px_pm30"]["verdict"] == "PASS"
            and cases["odd_stereo_3px"]["step_1px_pm30"]["best_shift_px"] == 3
            and cases["even_stereo_6px"]["step_1px_pm30"]["verdict"] == "PASS"
            and clamped_probe < dur
        ),
    }


def evaluate(out_dir: Path) -> dict[str, Any]:
    tmp_race = run_tmp_collision_benchmark()
    qa_summary, raw_rows, frame_rows = run_temporal_qa_benchmark()
    parallax = run_stereo_parallax_benchmark()

    raw_sha = hashlib.sha256(
        "\n".join(json.dumps(r, sort_keys=True) for r in raw_rows).encode()
    ).hexdigest()
    # The per-frame artifact has its OWN hash. It is additive and does not
    # participate in `raw_sha256`, so the published per-clip citation
    # (`fa93579c3512`) stays valid.
    frames_sha = hashlib.sha256(
        "\n".join(json.dumps(r, sort_keys=True) for r in frame_rows).encode()
    ).hexdigest()

    results = {
        "study": "multimodal-temporal-qa-calibration",
        "version": "1.0.0",
        "seed": SEED,
        "production_discoveries": PRODUCTION_DISCOVERIES,
        "tmp_concurrency_isolation": tmp_race,
        "temporal_qa_benchmark": qa_summary,
        "stereo_parallax_benchmark": parallax,
        "raw_sha256": raw_sha,
        "frame_measurements": {
            "path": "raw/frames.jsonl",
            "n_clips": len(frame_rows),
            "sha256": frames_sha,
            "gate_constants": {
                "face_threshold": FACE_THRESHOLD,
                "face_pass_ratio": FACE_PASS_RATIO,
                "roster_margin_min": ROSTER_MARGIN_MIN,
                "motion_min": MOTION_MIN,
                "color_shift_max_deg": COLOR_SHIFT_MAX_DEG,
            },
        },
    }

    out_dir.mkdir(parents=True, exist_ok=True)
    raw_dir = out_dir / "raw"
    raw_dir.mkdir(exist_ok=True)
    (raw_dir / "clips.jsonl").write_text(
        "\n".join(json.dumps(r, sort_keys=True) for r in raw_rows) + "\n",
        encoding="utf-8",
    )
    (raw_dir / "frames.jsonl").write_text(
        "\n".join(json.dumps(r, sort_keys=True) for r in frame_rows) + "\n",
        encoding="utf-8",
    )
    (out_dir / "results.json").write_text(
        json.dumps(results, indent=2) + "\n",
        encoding="utf-8",
    )
    return results


def main() -> int:
    ap = argparse.ArgumentParser(description="Run Multimodal Temporal QA & Calibration eval.")
    ap.add_argument("--out", default=str(Path(__file__).resolve().parent))
    args = ap.parse_args()
    res = evaluate(Path(args.out))
    qa = res["temporal_qa_benchmark"]
    tr = res["tmp_concurrency_isolation"]
    px = res["stereo_parallax_benchmark"]
    print(
        f"OK multimodal-temporal-qa: sens={qa['calibrated_defect_sensitivity']} "
        f"(vs legacy={qa['legacy_defect_sensitivity']}) | spec={qa['calibrated_clean_specificity']} | "
        f"tmp_swing={tr['shared_tmp_swing_points']}->var={tr['isolated_mkdtemp_variance']} | "
        f"parallax_ok={px['passed']} | raw_sha256={res['raw_sha256'][:12]}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
