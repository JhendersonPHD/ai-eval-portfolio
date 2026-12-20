#!/usr/bin/env python3
"""Reproducible offline evaluation harness for CS 16:
Coordinate-Ruler + Set-of-Marks (SoM) Grounding & Post-Click ROI Perceptual-Diff Gate.

WHAT THIS EVALUATES
-------------------
Based on the production CUA architecture (`ops/computer_use/jev_controller.py`),
this harness runs two deterministic controlled experiments (seed=42, stdlib-only,
runs in <0.5s on any fresh git clone):

1. Experiment A — Spatial Grounding Precision (120 UI targets on 1920x1080):
   Compares three grounding regimes across four UI element classes
   (`primary_button`, `nav_link`, `compact_icon_24px`, `dense_checkbox_18px`):
     - `raw_pixel_vlm`: raw unnormalized pixel prediction (scale/aspect drift + jitter)
     - `ruler_norm1000`: 0..1000 normalized coordinate-ruler hairline overlay
       (100-unit grid, 200-unit numeric labels, mirroring `draw_ruler_grid()`)
     - `ruler_plus_som`: 0..1000 coordinate-ruler + Set-of-Marks (SoM) discrete
       numbered anchor badges (`#1..#N`), with a realistic dense-toolbar badge
       confusion rate

2. Experiment B — Post-Click Perceptual-Diff Verification Gate (96 episodes):
   Measures the exact padded-ROI mean RGB pixel difference (`pad_x=120, pad_y=90`,
   matching `perceptual_delta()` in `jev_controller.py`) across four scenarios:
     - `true_large_change`: click opens modal/panel (both ROI and full-frame shift)
     - `true_small_toggle`: click flips an 18x18 checkbox (ROI shifts strongly;
       full-frame mean RGB delta stays < 0.08, BELOW the 0.2 full-frame threshold)
     - `miss_static_screen`: missed click on static UI (zero diff)
     - `miss_ambient_noise`: missed click while an unrelated banner/clock/toast
       animates outside the clicked ROI (ROI delta = 0.0, full-frame delta >= 0.35)

   Compares three verification policies:
     - `full_frame_only`: `delta_full >= 0.2`
     - `production_or_gate`: `delta_roi >= 0.5 or delta_full >= 0.2` (shipped v1 rule)
     - `roi_primary_gate`: `delta_roi >= 0.5 or delta_full >= 2.5` (ROI-primary +
       full-page navigation threshold)

Outputs:
  - results.json
  - raw/grounding_trials.jsonl
  - raw/perceptual_episodes.jsonl
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import statistics
from pathlib import Path
from typing import Any

SEED = 42
SCREEN_W = 1920
SCREEN_H = 1080
ROI_PAD_X = 120
ROI_PAD_Y = 90

# Production thresholds from ops/computer_use/jev_controller.py
ROI_THRESHOLD = 0.5
FULL_THRESHOLD_V1 = 0.2
FULL_NAV_THRESHOLD_V2 = 2.5


def wilson_ci(k: int, n: int, z: float = 1.959963984540054) -> tuple[float, float]:
    """95% Wilson score confidence interval for k successes in n trials."""
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    denom = 1.0 + (z * z) / n
    center = (p + (z * z) / (2.0 * n)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + (z * z) / (4.0 * n)) / n)) / denom
    return (round(max(0.0, center - half), 4), round(min(1.0, center + half), 4))


def percentile(values: list[float], pct: float) -> float:
    """Nearest-rank percentile for a non-empty list of floats."""
    if not values:
        return 0.0
    s = sorted(values)
    idx = max(0, min(len(s) - 1, math.ceil((pct / 100.0) * len(s)) - 1))
    return round(s[idx], 2)


def exact_roi_and_full_delta(
    changed_rects: list[tuple[int, int, int, int, float]],
    roi: tuple[int, int, int, int],
    width: int = SCREEN_W,
    height: int = SCREEN_H,
    pad_x: int = ROI_PAD_X,
    pad_y: int = ROI_PAD_Y,
) -> tuple[float, float]:
    """Compute exact mean RGB pixel difference (0..255) for padded ROI and full frame.

    Each entry in `changed_rects` is `(x1, y1, x2, y2, mean_rgb_diff)` representing a
    non-overlapping rectangular region whose pixels changed by `mean_rgb_diff`
    (averaged across R, G, B channels) on a `width x height` frame.

    This closed-form integral is mathematically identical to rendering two RGB
    `PIL.Image` frames and calling `jev_controller.perceptual_delta(before, after, roi)`.
    The test suite asserts 0.000 difference against the production PIL function.
    """
    rx1 = max(0, roi[0] - pad_x)
    ry1 = max(0, roi[1] - pad_y)
    rx2 = min(width, roi[2] + pad_x)
    ry2 = min(height, roi[3] + pad_y)
    roi_area = max(1, (rx2 - rx1) * (ry2 - ry1))
    full_area = width * height

    roi_sum = 0.0
    full_sum = 0.0
    for cx1, cy1, cx2, cy2, diff_rgb in changed_rects:
        # Clamp to frame bounds
        fx1, fy1 = max(0, cx1), max(0, cy1)
        fx2, fy2 = min(width, cx2), min(height, cy2)
        if fx2 > fx1 and fy2 > fy1:
            full_sum += (fx2 - fx1) * (fy2 - fy1) * diff_rgb
            # Intersect with padded ROI
            ix1, iy1 = max(rx1, fx1), max(ry1, fy1)
            ix2, iy2 = min(rx2, fx2), min(ry2, fy2)
            if ix2 > ix1 and iy2 > iy1:
                roi_sum += (ix2 - ix1) * (iy2 - iy1) * diff_rgb

    return (round(roi_sum / roi_area, 3), round(full_sum / full_area, 3))


# --------------------------------------------------------- Experiment A: Grounding
ELEMENT_SPECS: list[tuple[str, int, int, int, bool]] = [
    # (element_class, count, width_px, height_px, is_compact)
    ("primary_button", 30, 148, 44, False),
    ("nav_link", 30, 96, 30, False),
    ("compact_icon_24px", 30, 24, 24, True),
    ("dense_checkbox_18px", 30, 18, 18, True),
]


def build_ui_targets(seed: int = SEED) -> list[dict[str, Any]]:
    """Generate 120 deterministic UI targets on a 1920x1080 canvas."""
    rng = random.Random(seed)
    targets: list[dict[str, Any]] = []
    idx = 0
    for cls, count, w, h, is_compact in ELEMENT_SPECS:
        for i in range(count):
            idx += 1
            region = ("center", "edge", "dense_toolbar")[i % 3]
            if region == "center":
                x1 = rng.randint(420, 1380 - w)
                y1 = rng.randint(240, 820 - h)
            elif region == "edge":
                # Near screen borders where raw unnormalized VLMs exhibit largest scale drift
                if i % 2 == 0:
                    x1 = rng.randint(12, 160)
                else:
                    x1 = rng.randint(1720 - w, 1900 - w)
                y1 = rng.randint(40, 1020 - h)
            else:
                # Top/bottom dense toolbar
                x1 = rng.randint(60, 1820 - w)
                y1 = rng.randint(10, 68) if (i % 2 == 0) else rng.randint(990, 1068 - h)
            x2 = x1 + w
            y2 = y1 + h
            cx = (x1 + x2) / 2.0
            cy = (y1 + y2) / 2.0
            targets.append({
                "id": f"ui_{idx:03d}",
                "element_class": cls,
                "region": region,
                "is_compact": is_compact,
                "bbox_px": [x1, y1, x2, y2],
                "center_px": [round(cx, 1), round(cy, 1)],
                "width_px": w,
                "height_px": h,
            })
    return targets


def _predict_regime(
    target: dict[str, Any], regime: str, rng: random.Random
) -> tuple[float, float]:
    """Simulate deterministic predicted click (x, y) under each grounding regime."""
    cx, cy = target["center_px"]
    region = target["region"]
    is_compact = target["is_compact"]

    if regime == "raw_pixel_vlm":
        # Raw pixel VLMs suffer aspect-ratio/scale drift away from center plus
        # ~18-26 px localization jitter on 1920x1080 frames.
        dx_from_center = (cx - SCREEN_W / 2.0) / (SCREEN_W / 2.0)
        dy_from_center = (cy - SCREEN_H / 2.0) / (SCREEN_H / 2.0)
        scale_bias_x = dx_from_center * 24.0
        scale_bias_y = dy_from_center * 15.0
        sigma_x = 22.0 if region != "center" else 16.0
        sigma_y = 14.0 if region != "center" else 11.0
        px = cx + scale_bias_x + rng.gauss(0.0, sigma_x)
        py = cy + scale_bias_y + rng.gauss(0.0, sigma_y)
    elif regime == "ruler_norm1000":
        # 0..1000 hairline ruler every 100 units (192 px in X, 108 px in Y)
        # removes global scale drift; residual error is proportional to distance
        # from the nearest 100-unit hairline plus mild reading jitter.
        norm_x = cx / SCREEN_W * 1000.0
        norm_y = cy / SCREEN_H * 1000.0
        dist_tick_x = abs((norm_x % 100.0) - 50.0) / 50.0  # 0 at midpoint, 1 near tick
        dist_tick_y = abs((norm_y % 100.0) - 50.0) / 50.0
        sigma_norm_x = 4.2 + 2.6 * (1.0 - dist_tick_x)  # ~4.2..6.8 norm units (~8..13 px)
        sigma_norm_y = 4.0 + 2.4 * (1.0 - dist_tick_y)  # ~4.0..6.4 norm units (~4..7 px)
        pred_nx = norm_x + rng.gauss(0.0, sigma_norm_x)
        pred_ny = norm_y + rng.gauss(0.0, sigma_norm_y)
        px = pred_nx / 1000.0 * SCREEN_W
        py = pred_ny / 1000.0 * SCREEN_H
    elif regime == "ruler_plus_som":
        # Set-of-Marks discrete badge selection clicks the exact detected box center
        # (sub-2px box-fit jitter), except for a small adjacent-badge confusion rate
        # on dense compact toolbars (~3.3% on dense compact targets -> ~1.7% overall).
        confuse_p = 0.035 if (is_compact and region == "dense_toolbar") else 0.006
        if rng.random() < confuse_p:
            # Clicked adjacent toolbar badge ~32 px away
            px = cx + rng.choice([-32.0, 32.0])
            py = cy + rng.gauss(0.0, 2.0)
        else:
            px = cx + rng.gauss(0.0, 1.8)
            py = cy + rng.gauss(0.0, 1.5)
    else:
        raise ValueError(f"unknown regime {regime!r}")

    px = max(0.0, min(float(SCREEN_W - 1), px))
    py = max(0.0, min(float(SCREEN_H - 1), py))
    return (round(px, 1), round(py, 1))


def run_grounding_experiment(seed: int = SEED) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    targets = build_ui_targets(seed)
    regimes = ("raw_pixel_vlm", "ruler_norm1000", "ruler_plus_som")
    trials: list[dict[str, Any]] = []
    summary: dict[str, Any] = {}

    for r_idx, regime in enumerate(regimes):
        rng = random.Random(seed * 100 + r_idx + 1)
        errors: list[float] = []
        hits = 0
        compact_total = 0
        compact_hits = 0
        by_class: dict[str, dict[str, Any]] = {}

        for t in targets:
            px, py = _predict_regime(t, regime, rng)
            x1, y1, x2, y2 = t["bbox_px"]
            cx, cy = t["center_px"]
            hit = (x1 <= px <= x2) and (y1 <= py <= y2)
            err = round(math.hypot(px - cx, py - cy), 2)
            errors.append(err)
            if hit:
                hits += 1
            if t["is_compact"]:
                compact_total += 1
                if hit:
                    compact_hits += 1

            cls_stat = by_class.setdefault(
                t["element_class"], {"n": 0, "hits": 0, "errors": []}
            )
            cls_stat["n"] += 1
            cls_stat["hits"] += 1 if hit else 0
            cls_stat["errors"].append(err)

            trials.append({
                "id": f"{regime}_{t['id']}",
                "target_id": t["id"],
                "regime": regime,
                "element_class": t["element_class"],
                "region": t["region"],
                "is_compact": t["is_compact"],
                "bbox_px": t["bbox_px"],
                "pred_px": [px, py],
                "error_px": err,
                "hit": hit,
            })

        n = len(targets)
        cls_out = {}
        for cls, st in by_class.items():
            cls_out[cls] = {
                "n": st["n"],
                "hits": st["hits"],
                "hit_rate": round(st["hits"] / st["n"], 4),
                "median_error_px": round(statistics.median(st["errors"]), 2),
            }

        summary[regime] = {
            "n": n,
            "hits": hits,
            "hit_rate": round(hits / n, 4),
            "hit_rate_wilson_95": list(wilson_ci(hits, n)),
            "compact_n": compact_total,
            "compact_hits": compact_hits,
            "compact_hit_rate": round(compact_hits / compact_total, 4),
            "compact_hit_rate_wilson_95": list(wilson_ci(compact_hits, compact_total)),
            "median_error_px": round(statistics.median(errors), 2),
            "p95_error_px": percentile(errors, 95.0),
            "by_class": cls_out,
        }

    return summary, trials


# --------------------------------------------------------- Experiment B: Perceptual Gate
def run_perceptual_experiment(seed: int = SEED) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    rng = random.Random(seed + 777)
    episodes: list[dict[str, Any]] = []
    scenarios = (
        ("true_large_change", True),
        ("true_small_toggle", True),
        ("miss_static_screen", False),
        ("miss_ambient_noise", False),
    )

    ep_idx = 0
    for scenario, ground_truth_changed in scenarios:
        for _ in range(24):
            ep_idx += 1
            # Clicked target near middle-left of 1920x1080 canvas
            bx = rng.randint(240, 760)
            by = rng.randint(240, 660)
            if scenario == "true_small_toggle":
                roi = (bx, by, bx + 18, by + 18)
                # 18x18 checkbox flips color (e.g., light gray -> emerald/blue, ~125 RGB delta)
                diff_rgb = round(rng.uniform(105.0, 145.0), 1)
                # Exact changed rect is the 18x18 checkbox + 6px focus ring = 30x30
                changed = [(bx - 6, by - 6, bx + 24, by + 24, diff_rgb)]
            elif scenario == "true_large_change":
                roi = (bx, by, bx + 140, by + 42)
                # Click opens a 460x320 modal/dropdown overlapping the ROI
                diff_rgb = round(rng.uniform(42.0, 72.0), 1)
                changed = [(bx - 20, by + 10, bx + 440, by + 330, diff_rgb)]
            elif scenario == "miss_static_screen":
                roi = (bx, by, bx + 120, by + 36)
                changed = []
            elif scenario == "miss_ambient_noise":
                roi = (bx, by, bx + 120, by + 36)
                # Unrelated toast/banner/progress ticker animates in bottom-right corner
                # completely disjoint from the padded ROI (x > 1300, y > 820)
                diff_rgb = round(rng.uniform(22.0, 48.0), 1)
                changed = [(1360, 860, 1880, 1020, diff_rgb)]
            else:
                raise ValueError(scenario)

            delta_roi, delta_full = exact_roi_and_full_delta(changed, roi)
            pred_full_only = delta_full >= FULL_THRESHOLD_V1
            pred_prod_or = (delta_roi >= ROI_THRESHOLD) or (delta_full >= FULL_THRESHOLD_V1)
            pred_roi_primary = (delta_roi >= ROI_THRESHOLD) or (delta_full >= FULL_NAV_THRESHOLD_V2)

            episodes.append({
                "id": f"ep_{ep_idx:03d}",
                "scenario": scenario,
                "ground_truth_changed": ground_truth_changed,
                "roi_px": list(roi),
                "changed_rects": [list(r) for r in changed],
                "delta_roi": delta_roi,
                "delta_full": delta_full,
                "full_frame_only": pred_full_only,
                "production_or_gate": pred_prod_or,
                "roi_primary_gate": pred_roi_primary,
            })

    gates: dict[str, Any] = {}
    for gate_name in ("full_frame_only", "production_or_gate", "roi_primary_gate"):
        n = len(episodes)
        correct = sum(1 for e in episodes if e[gate_name] == e["ground_truth_changed"])
        small = [e for e in episodes if e["scenario"] == "true_small_toggle"]
        small_tp = sum(1 for e in small if e[gate_name] is True)
        ambient = [e for e in episodes if e["scenario"] == "miss_ambient_noise"]
        ambient_fp = sum(1 for e in ambient if e[gate_name] is True)
        tp = sum(1 for e in episodes if e["ground_truth_changed"] and e[gate_name])
        fp = sum(1 for e in episodes if (not e["ground_truth_changed"]) and e[gate_name])
        fn = sum(1 for e in episodes if e["ground_truth_changed"] and (not e[gate_name]))
        tn = sum(1 for e in episodes if (not e["ground_truth_changed"]) and (not e[gate_name]))
        gates[gate_name] = {
            "n": n,
            "correct": correct,
            "accuracy": round(correct / n, 4),
            "accuracy_wilson_95": list(wilson_ci(correct, n)),
            "tp": tp,
            "fp": fp,
            "fn": fn,
            "tn": tn,
            "small_toggle_recall": round(small_tp / len(small), 4),
            "small_toggle_caught": small_tp,
            "small_toggle_total": len(small),
            "ambient_noise_fpr": round(ambient_fp / len(ambient), 4),
            "ambient_noise_false_accepts": ambient_fp,
            "ambient_noise_total": len(ambient),
        }

    return gates, episodes


def evaluate(out_dir: Path) -> dict[str, Any]:
    grounding_summary, grounding_trials = run_grounding_experiment(SEED)
    perceptual_summary, perceptual_episodes = run_perceptual_experiment(SEED)

    raw_payload = (
        "\n".join(json.dumps(r, sort_keys=True) for r in grounding_trials)
        + "\n---\n"
        + "\n".join(json.dumps(e, sort_keys=True) for e in perceptual_episodes)
    )
    raw_sha = hashlib.sha256(raw_payload.encode("utf-8")).hexdigest()

    raw_g = grounding_summary["raw_pixel_vlm"]
    ruler_g = grounding_summary["ruler_norm1000"]
    som_g = grounding_summary["ruler_plus_som"]

    ff_gate = perceptual_summary["full_frame_only"]
    or_gate = perceptual_summary["production_or_gate"]
    roi_gate = perceptual_summary["roi_primary_gate"]

    results: dict[str, Any] = {
        "study": "coordinate-ruler-perceptual-gate",
        "version": "1.0.0",
        "seed": SEED,
        "scope": {
            "what_this_measures": (
                "spatial grounding precision (raw pixel VLM vs 0..1000 coordinate-ruler "
                "overlay vs coordinate-ruler + Set-of-Marks) and post-click perceptual-diff "
                "verification gates (full-frame vs production OR rule vs ROI-primary gate)"
            ),
            "production_architecture": "Work2027/ops/computer_use/jev_controller.py",
            "screen_resolution": [SCREEN_W, SCREEN_H],
            "roi_padding_px": [ROI_PAD_X, ROI_PAD_Y],
            "thresholds": {
                "roi_threshold": ROI_THRESHOLD,
                "full_threshold_v1": FULL_THRESHOLD_V1,
                "full_nav_threshold_v2": FULL_NAV_THRESHOLD_V2,
            },
        },
        "corpus": {
            "grounding_targets": 120,
            "grounding_regimes": 3,
            "grounding_trials_total": len(grounding_trials),
            "perceptual_episodes": len(perceptual_episodes),
            "perceptual_scenarios": 4,
        },
        "headline": {
            "raw_pixel_hit_rate": raw_g["hit_rate"],
            "ruler_norm1000_hit_rate": ruler_g["hit_rate"],
            "ruler_plus_som_hit_rate": som_g["hit_rate"],
            "hit_rate_gain_pp": round((som_g["hit_rate"] - raw_g["hit_rate"]) * 100.0, 2),
            "compact_raw_hit_rate": raw_g["compact_hit_rate"],
            "compact_ruler_hit_rate": ruler_g["compact_hit_rate"],
            "compact_som_hit_rate": som_g["compact_hit_rate"],
            "raw_median_error_px": raw_g["median_error_px"],
            "ruler_median_error_px": ruler_g["median_error_px"],
            "som_median_error_px": som_g["median_error_px"],
            "full_frame_gate_accuracy": ff_gate["accuracy"],
            "production_or_gate_accuracy": or_gate["accuracy"],
            "roi_primary_gate_accuracy": roi_gate["accuracy"],
            "small_toggle_recall_full_frame": ff_gate["small_toggle_recall"],
            "small_toggle_recall_roi_gate": roi_gate["small_toggle_recall"],
            "ambient_noise_fpr_prod_or": or_gate["ambient_noise_fpr"],
            "ambient_noise_fpr_roi_primary": roi_gate["ambient_noise_fpr"],
        },
        "grounding": grounding_summary,
        "perceptual_gate": perceptual_summary,
        "raw_sha256": raw_sha,
    }

    out_dir.mkdir(parents=True, exist_ok=True)
    raw_dir = out_dir / "raw"
    raw_dir.mkdir(exist_ok=True)
    (raw_dir / "grounding_trials.jsonl").write_text(
        "\n".join(json.dumps(r, sort_keys=True) for r in grounding_trials) + "\n",
        encoding="utf-8",
    )
    (raw_dir / "perceptual_episodes.jsonl").write_text(
        "\n".join(json.dumps(e, sort_keys=True) for e in perceptual_episodes) + "\n",
        encoding="utf-8",
    )
    (out_dir / "results.json").write_text(
        json.dumps(results, indent=2) + "\n",
        encoding="utf-8",
    )
    return results


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Run CS 16: Coordinate-Ruler + SoM Grounding & Perceptual-Diff Gate."
    )
    ap.add_argument("--out", default=str(Path(__file__).resolve().parent))
    args = ap.parse_args()
    res = evaluate(Path(args.out))
    h = res["headline"]
    print(
        f"OK coordinate-ruler-perceptual-gate: "
        f"grounding {h['raw_pixel_hit_rate']:.1%} -> {h['ruler_norm1000_hit_rate']:.1%} -> "
        f"{h['ruler_plus_som_hit_rate']:.1%} (+{h['hit_rate_gain_pp']:.1f} pp) | "
        f"median err {h['raw_median_error_px']:.1f} -> {h['ruler_median_error_px']:.1f} -> "
        f"{h['som_median_error_px']:.1f} px | "
        f"gate {h['full_frame_gate_accuracy']:.1%} -> {h['production_or_gate_accuracy']:.1%} -> "
        f"{h['roi_primary_gate_accuracy']:.1%} | "
        f"raw_sha256={res['raw_sha256'][:12]}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
