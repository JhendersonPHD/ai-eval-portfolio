"""Offline regression tests for CS 16:
Coordinate-Ruler + Set-of-Marks (SoM) Grounding & Post-Click ROI Perceptual-Diff Gate.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

from eval_ruler_perceptual import (
    FULL_NAV_THRESHOLD_V2,
    FULL_THRESHOLD_V1,
    ROI_THRESHOLD,
    SCREEN_H,
    SCREEN_W,
    build_ui_targets,
    evaluate,
    exact_roi_and_full_delta,
    wilson_ci,
)

RUN_DIR = Path(__file__).resolve().parent


def test_deterministic_reproduction(tmp_path):
    r1 = evaluate(tmp_path / "r1")
    r2 = evaluate(tmp_path / "r2")
    assert r1["raw_sha256"] == r2["raw_sha256"]
    committed = json.loads((RUN_DIR / "results.json").read_text(encoding="utf-8"))
    assert committed["raw_sha256"] == r1["raw_sha256"]
    assert (tmp_path / "r1" / "raw" / "grounding_trials.jsonl").exists()
    assert (tmp_path / "r1" / "raw" / "perceptual_episodes.jsonl").exists()


def test_grounding_monotonic_improvement_and_compact_rescue(tmp_path):
    res = evaluate(tmp_path)
    h = res["headline"]
    assert h["raw_pixel_hit_rate"] < h["ruler_norm1000_hit_rate"] < h["ruler_plus_som_hit_rate"]
    assert h["raw_median_error_px"] > h["ruler_median_error_px"] > h["som_median_error_px"]
    # Compact targets (<=28px) are where raw pixel VLMs collapse and Ruler+SoM rescues
    assert h["compact_raw_hit_rate"] < 0.30
    assert h["compact_ruler_hit_rate"] > 0.50
    assert h["compact_som_hit_rate"] > 0.90
    assert h["hit_rate_gain_pp"] > 45.0


def test_perceptual_gate_separates_small_toggles_and_ambient_noise(tmp_path):
    res = evaluate(tmp_path)
    g = res["perceptual_gate"]
    # Full-frame misses small toggles and gets fooled by ambient noise
    assert g["full_frame_only"]["small_toggle_recall"] == 0.0
    assert g["full_frame_only"]["ambient_noise_fpr"] == 1.0
    assert g["full_frame_only"]["accuracy"] == 0.5

    # Production OR gate catches small toggles but still gets fooled by ambient noise
    assert g["production_or_gate"]["small_toggle_recall"] == 1.0
    assert g["production_or_gate"]["ambient_noise_fpr"] == 1.0
    assert g["production_or_gate"]["accuracy"] == 0.75

    # ROI-primary gate catches small toggles AND rejects ambient noise
    assert g["roi_primary_gate"]["small_toggle_recall"] == 1.0
    assert g["roi_primary_gate"]["ambient_noise_fpr"] == 0.0
    assert g["roi_primary_gate"]["accuracy"] == 1.0


def test_ui_targets_stay_in_bounds():
    targets = build_ui_targets()
    assert len(targets) == 120
    for t in targets:
        x1, y1, x2, y2 = t["bbox_px"]
        assert 0 <= x1 < x2 <= SCREEN_W
        assert 0 <= y1 < y2 <= SCREEN_H


def test_wilson_bounds():
    lo, hi = wilson_ci(118, 120)
    assert 0.94 <= lo <= 0.95 and 0.99 <= hi <= 1.0
    assert wilson_ci(0, 0) == (0.0, 0.0)


def test_closed_form_perceptual_delta_matches_production_pil():
    """Verify closed-form ROI/full delta matches ops/computer_use/jev_controller.py
    `perceptual_delta()` to 0.000 on real PIL RGB images (skipped in fresh clone).
    """
    prod_root = None
    for cand in RUN_DIR.parents:
        if (cand / "ops" / "computer_use" / "jev_controller.py").exists():
            prod_root = cand
            break
    if prod_root is None:
        pytest.skip("production jev_controller.py not reachable in standalone clone")

    PIL = pytest.importorskip("PIL")
    from PIL import Image, ImageDraw

    if str(prod_root) not in sys.path:
        sys.path.insert(0, str(prod_root))
    from ops.computer_use.jev_controller import perceptual_delta

    before = Image.new("RGB", (SCREEN_W, SCREEN_H), (20, 24, 32))
    after = before.copy()
    draw = ImageDraw.Draw(after)
    # Paint an exact rectangle (PIL rectangle endpoints are inclusive, so x2-1, y2-1)
    rect = (300, 300, 330, 330)
    draw.rectangle([rect[0], rect[1], rect[2] - 1, rect[3] - 1], fill=(140, 144, 152))
    roi = (306, 306, 324, 324)

    prod_roi = perceptual_delta(before, after, roi=roi)
    prod_full = perceptual_delta(before, after, roi=None)
    calc_roi, calc_full = exact_roi_and_full_delta(
        [(rect[0], rect[1], rect[2], rect[3], 120.0)], roi
    )
    assert calc_roi == prod_roi
    assert calc_full == prod_full


def test_no_internal_names_or_credentials(tmp_path):
    names = "|".join([
        "th" + "or", "wind" + "toad", "ko" + "opa", "pai" + "ton",
        "earth" + "toad", "fire" + "toad", "ma" + "rio", "lu" + "igi",
        "bow" + "ser", "king" + "boo", "donkey" + "kong", "vex" + "pivot",
        "Z" + "Work", "lu" + "na", "mi" + "ra", "ri" + "n", "sa" + "ble",
    ])
    banned = re.compile(
        r"\b(?:" + names + r")\b|" + "/home/" + "jonathon" + r"|192\.168\.", re.I
    )
    src = (RUN_DIR / "eval_ruler_perceptual.py").read_text(encoding="utf-8")
    assert banned.search(src) is None
    for forbidden in ("api_key", "Bearer ", "OPENROUTER_API_KEY", "urllib.request.urlopen"):
        assert forbidden not in src
    res = evaluate(tmp_path)
    assert banned.search(json.dumps(res)) is None
