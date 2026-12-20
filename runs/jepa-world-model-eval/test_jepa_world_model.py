"""Offline verification suite for CS 27 JEPA world-model benchmark."""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pytest

import sys

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import eval_jepa_world_model as bench

RESULTS_PATH = HERE / "results.json"


def _strip_ms(obj):
    if isinstance(obj, dict):
        return {k: _strip_ms(v) for k, v in obj.items() if not k.endswith("_ms")}
    if isinstance(obj, list):
        return [_strip_ms(v) for v in obj]
    return obj


def test_vicreg_analytic_gradient_matches_finite_difference():
    """Falsifies hand-derived VICReg variance and covariance gradients."""
    rng = np.random.default_rng(7)
    z = rng.normal(0.0, 0.45, size=(24, 6))
    v_loss, c_loss, g_v, g_c = bench.vicreg_var_cov_loss_and_grad(z, gamma=1.0, eps=1e-4)
    assert v_loss > 0.0
    assert c_loss > 0.0

    eps_fd = 1e-6
    for i, j in [(0, 0), (5, 2), (17, 4), (23, 5)]:
        z_pos = z.copy()
        z_neg = z.copy()
        z_pos[i, j] += eps_fd
        z_neg[i, j] -= eps_fd
        vp, cp, _, _ = bench.vicreg_var_cov_loss_and_grad(z_pos, gamma=1.0, eps=1e-4)
        vn, cn, _, _ = bench.vicreg_var_cov_loss_and_grad(z_neg, gamma=1.0, eps=1e-4)
        fd_v = (vp - vn) / (2.0 * eps_fd)
        fd_c = (cp - cn) / (2.0 * eps_fd)
        assert math.isclose(g_v[i, j], fd_v, rel_tol=1e-4, abs_tol=1e-6)
        assert math.isclose(g_c[i, j], fd_c, rel_tol=1e-4, abs_tol=1e-6)


def test_dataset_subspaces_are_strictly_orthogonal():
    """Causal signal and distractor noise must live in orthogonal subspaces."""
    data = bench.generate_dataset(seed=20261218, sigma_dist=1.0, occ_rate=0.25, rho_dist=0.9)
    p_c = data["p_causal"]
    p_d = data["p_dist"]
    assert np.allclose(p_c.T @ p_c, np.eye(bench.D_CAUSAL), atol=1e-10)
    assert np.allclose(p_d.T @ p_d, np.eye(bench.D_DIST), atol=1e-10)
    assert np.allclose(p_c.T @ p_d, np.zeros((bench.D_CAUSAL, bench.D_DIST)), atol=1e-10)


def test_rankme_detects_rank_one_collapse_and_isotropic_full_rank():
    """RankMe must approach 1.0 on collapsed embeddings and d_z on isotropic ones."""
    collapsed = np.tile(np.array([[1.0, -0.5, 0.25, 0.1]]), (64, 1))
    collapsed += 1e-10 * np.arange(64)[:, None]
    assert bench.compute_rankme(collapsed) < 1.05
    diag_col = bench.compute_collapse_diagnostics(collapsed)
    assert diag_col["collapsed"] is True

    rng = np.random.default_rng(123)
    iso = rng.standard_normal((512, 8))
    diag_iso = bench.compute_collapse_diagnostics(iso)
    assert diag_iso["rankme"] > 7.2
    assert diag_iso["collapsed"] is False


def test_committed_results_schema_and_chart_artifacts_exist():
    """Verify committed results.json matches expected schema and charts exist."""
    assert RESULTS_PATH.is_file(), "results.json is missing"
    doc = json.loads(RESULTS_PATH.read_text(encoding="utf-8"))
    assert doc["study"] == bench.STUDY_SLUG
    assert len(doc["raw_sha256"]) == 64
    assert len(doc["noise_sweep"]) == 6
    assert len(doc["correlated_sweep"]) == 5
    assert len(doc["occ_sweep"]) == 4
    assert len(doc["ema_ablation"]) == 7

    for name in (
        "chart_jepa_vs_recon.svg",
        "chart_jepa_vs_recon.png",
        "chart_occlusion_and_flops.svg",
        "chart_occlusion_and_flops.png",
    ):
        p = HERE / name
        assert p.is_file() and p.stat().st_size > 1000, f"missing/tiny chart: {p}"


def test_benchmark_reproduces_committed_sha256_deterministically():
    """Re-running the benchmark must reproduce every non-timing number byte-for-byte."""
    committed = json.loads(RESULTS_PATH.read_text(encoding="utf-8"))
    fresh = bench.run_benchmark(seed=committed["config"]["seed"])
    assert fresh["raw_sha256"] == committed["raw_sha256"]
    assert _strip_ms(fresh["headline"]) == _strip_ms(committed["headline"])
    assert _strip_ms(fresh["noise_sweep"]) == _strip_ms(committed["noise_sweep"])
    assert _strip_ms(fresh["correlated_sweep"]) == _strip_ms(committed["correlated_sweep"])
    assert _strip_ms(fresh["occ_sweep"]) == _strip_ms(committed["occ_sweep"])
    assert _strip_ms(fresh["ema_ablation"]) == _strip_ms(committed["ema_ablation"])


def test_collapse_guard_and_compute_invariants():
    """Verify scientific invariants measured in the committed artifact."""
    doc = json.loads(RESULTS_PATH.read_text(encoding="utf-8"))
    h = doc["headline"]

    # VICReg + EMA must never collapse across the IID sweep
    assert h["jepa_vicreg_collapsed_count_iid"] == 0
    # Naive JEPA (no VICReg, no EMA) must trigger the collapse diagnostic
    assert h["jepa_naive_collapsed_count_iid"] >= 1
    assert h["jepa_naive_var_std_iid_1"] < bench.COLLAPSE_STD_THRESH
    assert h["jepa_var_std_iid_1"] > 0.7

    # Latent prediction head must be strictly cheaper in FLOPs than pixel decoder,
    # while total forward FLOPs accurately accounts for the EMA target-encoder pass.
    jepa_f = bench.estimate_step_flops("jepa_vicreg_ema")
    pix_f = bench.estimate_step_flops("pixel_recon")
    assert jepa_f["head_flops_per_sample"] < pix_f["head_flops_per_sample"]
    assert jepa_f["head_flops_per_sample"] == 2048
    assert pix_f["head_flops_per_sample"] == 5120
    assert jepa_f["total_forward_flops_per_sample"] == (
        jepa_f["encoder_flops_per_sample"]
        + jepa_f["head_flops_per_sample"]
        + jepa_f["target_encoder_flops_per_sample"]
    )
    assert jepa_f["total_forward_flops_per_sample"] > pix_f["total_forward_flops_per_sample"]

    # Frozen target encoder (m=1.0) must underperform active EMA (m=0.95) on cosine alignment
    ema = {r["momentum"]: r for r in doc["ema_ablation"]}
    assert ema[1.0]["pred_cosine_sim"] < ema[0.95]["pred_cosine_sim"]
