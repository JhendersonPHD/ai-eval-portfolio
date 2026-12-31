#!/usr/bin/env python3
"""Deterministic offline benchmark: JEPA latent prediction vs pixel reconstruction.

Compares five matched-encoder self-supervised world-model objectives on a
controlled synthetic visual-dynamics testbed with orthogonal stochastic/
correlated background distractors and partial spatial block occlusion:

  1. jepa_vicreg_ema      -- Latent-space EMA target predictor + VICReg
                             variance-covariance collapse guard
                             (Bardes et al. 2021; Assran et al. 2023;
                             Bardes et al. 2024).
  2. jepa_no_ema_vicreg   -- Latent-space online self-predictor with VICReg
                             but WITHOUT EMA / stop-gradient target.
  3. jepa_no_reg_ema      -- Latent-space EMA target predictor WITHOUT
                             VICReg variance/covariance regularization.
  4. jepa_naive_collapse  -- Latent-space online self-predictor with NEITHER
                             VICReg NOR EMA/stop-gradient (classic collapse
                             negative control).
  5. pixel_recon          -- Next-frame pixel reconstruction autoencoder
                             baseline predicting raw future frame x_{t+1}.

Every model sees the EXACT same inputs, train/test splits, encoder width
(64 -> 32 tanh -> 16), optimizer, learning rate, epochs, and RNG seed.
Offline, CPU-only, pure NumPy (+ matplotlib for SVG/PNG charts).
Zero network, zero external weights, zero credentials.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import time
from pathlib import Path
from typing import Any

import numpy as np

STUDY_SLUG = "jepa-world-model-latent-prediction-eval"
DEFAULT_SEED = 20261218
D_OBS = 64        # 8x8 visual patch
D_HIDDEN = 32     # shared encoder hidden width
D_LATENT = 16     # latent embedding width
D_CAUSAL = 6      # true physical/semantic causal state dimensionality
D_DIST = 32       # orthogonal uncontrollable background distractor subspace
N_CLASSES = 6     # discrete dynamical modes (action/object regimes)
N_TRAIN = 720
N_TEST = 360
EPOCHS = 40
BATCH_SIZE = 72
LR = 0.018
LAMBDA_VAR = 1.0
LAMBDA_COV = 0.25
VAR_GAMMA = 1.0
EPS = 1e-8
COLLAPSE_RANK_THRESH = 2.5
COLLAPSE_STD_THRESH = 0.05

MODELS = (
    "jepa_vicreg_ema",
    "jepa_no_ema_vicreg",
    "jepa_no_reg_ema",
    "jepa_naive_collapse",
    "pixel_recon",
)


def wilson_ci_95(k: int, n: int) -> tuple[float, float]:
    """95% Wilson score confidence interval for binomial proportion k/n."""
    if n <= 0:
        return (0.0, 0.0)
    z = 1.959963984540054
    p = k / n
    denom = 1.0 + (z * z) / n
    center = (p + (z * z) / (2.0 * n)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + (z * z) / (4.0 * n)) / n)) / denom
    return (round(max(0.0, center - half), 4), round(min(1.0, center + half), 4))


def orthonormal_basis(rng: np.random.Generator, rows: int, cols: int) -> np.ndarray:
    """Return an orthonormal matrix with shape (rows, cols), rows >= cols."""
    q, _ = np.linalg.qr(rng.standard_normal((rows, cols)))
    return q[:, :cols].astype(np.float64)


def make_rotation_matrix(dim: int, angle: float, plane_a: int, plane_b: int) -> np.ndarray:
    """Givens rotation in plane (plane_a, plane_b) of R^dim."""
    mat = np.eye(dim, dtype=np.float64)
    c, s = math.cos(angle), math.sin(angle)
    mat[plane_a, plane_a] = c
    mat[plane_a, plane_b] = -s
    mat[plane_b, plane_a] = s
    mat[plane_b, plane_b] = c
    return mat


def generate_dataset(
    seed: int,
    sigma_dist: float,
    occ_rate: float,
    rho_dist: float = 0.0,
    n_train: int = N_TRAIN,
    n_test: int = N_TEST,
    sigma_dyn: float = 0.06,
    sigma_pixel: float = 0.02,
) -> dict[str, np.ndarray]:
    """Generate paired transitions (x_t_masked, x_{t+1}) with orthogonal distractors.

    Causal state s_t in R^6 evolves per dynamical mode k:
        s_{t+1} = 0.94 * R_k @ s_t + sigma_dyn * eta
    Background distractor d_t in R^32 is strictly orthogonal to P_causal and
    evolves as an AR(1) process with temporal autocorrelation rho_dist:
        d_{t+1} = rho_dist * d_t + sqrt(1 - rho_dist^2) * eps_dist
    rho_dist = 0.0 models unpredictable white clutter; rho_dist = 0.90 models
    temporally persistent irrelevant background motion (e.g., drifting texture).
    """
    rng = np.random.default_rng(seed)

    full_q = orthonormal_basis(rng, D_OBS, D_CAUSAL + D_DIST)
    p_causal = full_q[:, :D_CAUSAL]
    p_dist = full_q[:, D_CAUSAL:]

    proto_raw = rng.standard_normal((N_CLASSES, D_CAUSAL))
    proto_raw /= np.linalg.norm(proto_raw, axis=1, keepdims=True)
    prototypes = proto_raw * 2.2

    rotations = []
    for k in range(N_CLASSES):
        pa = k % D_CAUSAL
        pb = (k + 1) % D_CAUSAL
        angle = 0.35 + 0.14 * k
        rotations.append(0.94 * make_rotation_matrix(D_CAUSAL, angle, pa, pb))

    innov_scale = math.sqrt(max(0.0, 1.0 - rho_dist * rho_dist))

    def _split(n: int) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        y = np.repeat(np.arange(N_CLASSES), n // N_CLASSES)
        rem = n - len(y)
        if rem > 0:
            y = np.concatenate([y, np.arange(rem) % N_CLASSES])
        rng.shuffle(y)

        s_t = prototypes[y] + rng.normal(0.0, 0.42, size=(n, D_CAUSAL))
        s_tp1 = np.empty_like(s_t)
        for k in range(N_CLASSES):
            mask_k = y == k
            s_tp1[mask_k] = s_t[mask_k] @ rotations[k].T
        s_tp1 += rng.normal(0.0, sigma_dyn, size=(n, D_CAUSAL))

        d_t = rng.normal(0.0, sigma_dist, size=(n, D_DIST))
        d_tp1 = rho_dist * d_t + innov_scale * rng.normal(0.0, sigma_dist, size=(n, D_DIST))

        x_t_full = (s_t @ p_causal.T) + (d_t @ p_dist.T) + rng.normal(0.0, sigma_pixel, size=(n, D_OBS))
        x_tp1 = (s_tp1 @ p_causal.T) + (d_tp1 @ p_dist.T) + rng.normal(0.0, sigma_pixel, size=(n, D_OBS))

        x_t_masked = x_t_full.copy()
        if occ_rate > 0.0:
            n_mask = int(round(occ_rate * D_OBS))
            for i in range(n):
                grid = np.zeros((8, 8), dtype=bool)
                while int(grid.sum()) < n_mask:
                    r0 = int(rng.integers(0, 7))
                    c0 = int(rng.integers(0, 7))
                    grid[r0:r0 + 2, c0:c0 + 2] = True
                flat_idx = np.flatnonzero(grid)
                if len(flat_idx) > n_mask:
                    flat_idx = rng.choice(flat_idx, size=n_mask, replace=False)
                x_t_masked[i, flat_idx] = 0.0

        return x_t_masked, x_tp1, s_t, s_tp1, d_tp1, y

    xt_tr, xtp1_tr, st_tr, stp1_tr, dtp1_tr, y_tr = _split(n_train)
    xt_te, xtp1_te, st_te, stp1_te, dtp1_te, y_te = _split(n_test)

    return {
        "x_t_train": xt_tr,
        "x_tp1_train": xtp1_tr,
        "s_t_train": st_tr,
        "s_tp1_train": stp1_tr,
        "d_tp1_train": dtp1_tr,
        "y_train": y_tr,
        "x_t_test": xt_te,
        "x_tp1_test": xtp1_te,
        "s_t_test": st_te,
        "s_tp1_test": stp1_te,
        "d_tp1_test": dtp1_te,
        "y_test": y_te,
        "p_causal": p_causal,
        "p_dist": p_dist,
    }


def init_mlp_params(rng: np.random.Generator, dims: list[int]) -> dict[str, np.ndarray]:
    """Xavier-uniform initialization for a 2-layer tanh MLP."""
    params: dict[str, np.ndarray] = {}
    for idx in range(len(dims) - 1):
        d_in, d_out = dims[idx], dims[idx + 1]
        limit = math.sqrt(6.0 / (d_in + d_out))
        params[f"W{idx}"] = rng.uniform(-limit, limit, size=(d_in, d_out)).astype(np.float64)
        params[f"b{idx}"] = np.zeros(d_out, dtype=np.float64)
    return params


def enc_forward(x: np.ndarray, params: dict[str, np.ndarray]) -> tuple[np.ndarray, dict[str, np.ndarray]]:
    """2-layer encoder: Linear -> tanh -> Linear (unbounded latent for VICReg)."""
    h = np.tanh(x @ params["W0"] + params["b0"])
    z = h @ params["W1"] + params["b1"]
    return z, {"x": x, "h": h}


def enc_backward(dz: np.ndarray, cache: dict[str, np.ndarray], params: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
    h = cache["h"]
    x = cache["x"]
    dw1 = h.T @ dz
    db1 = dz.sum(axis=0)
    dh = dz @ params["W1"].T
    dh_pre = dh * (1.0 - h * h)
    dw0 = x.T @ dh_pre
    db0 = dh_pre.sum(axis=0)
    return {"W0": dw0, "b0": db0, "W1": dw1, "b1": db1}


def head_forward(z: np.ndarray, params: dict[str, np.ndarray]) -> tuple[np.ndarray, dict[str, np.ndarray]]:
    """2-layer MLP head (latent predictor OR pixel decoder)."""
    h = np.tanh(z @ params["W0"] + params["b0"])
    out = h @ params["W1"] + params["b1"]
    return out, {"z": z, "h": h}


def head_backward(
    dout: np.ndarray,
    cache: dict[str, np.ndarray],
    params: dict[str, np.ndarray],
) -> tuple[np.ndarray, dict[str, np.ndarray]]:
    h = cache["h"]
    z = cache["z"]
    dw1 = h.T @ dout
    db1 = dout.sum(axis=0)
    dh = dout @ params["W1"].T
    dh_pre = dh * (1.0 - h * h)
    dw0 = z.T @ dh_pre
    db0 = dh_pre.sum(axis=0)
    dz = dh_pre @ params["W0"].T
    return dz, {"W0": dw0, "b0": db0, "W1": dw1, "b1": db1}


def vicreg_var_cov_loss_and_grad(
    z: np.ndarray,
    gamma: float = VAR_GAMMA,
    eps: float = 1e-4,
) -> tuple[float, float, np.ndarray, np.ndarray]:
    """Exact VICReg variance hinge + off-diagonal covariance penalty and grads."""
    n, d = z.shape
    z_centered = z - z.mean(axis=0, keepdims=True)
    var = np.mean(z_centered * z_centered, axis=0)
    std = np.sqrt(var + eps)

    hinge = np.maximum(0.0, gamma - std)
    var_loss = float(hinge.mean())
    active = (std < gamma).astype(np.float64)
    grad_var = -z_centered * (active / (d * n * std))

    denom = max(n - 1, 1)
    cov = (z_centered.T @ z_centered) / denom
    cov_off = cov.copy()
    np.fill_diagonal(cov_off, 0.0)
    cov_loss = float((cov_off * cov_off).sum() / d)
    grad_cov = (4.0 / (d * denom)) * (z_centered @ cov_off)

    return var_loss, cov_loss, grad_var, grad_cov


class AdamState:
    """Minimal deterministic Adam optimizer over nested dict of NumPy arrays."""

    def __init__(self, groups: dict[str, dict[str, np.ndarray]], lr: float = LR) -> None:
        self.lr = lr
        self.b1 = 0.9
        self.b2 = 0.999
        self.eps = 1e-8
        self.t = 0
        self.m: dict[str, dict[str, np.ndarray]] = {
            g: {k: np.zeros_like(v) for k, v in params.items()}
            for g, params in groups.items()
        }
        self.v: dict[str, dict[str, np.ndarray]] = {
            g: {k: np.zeros_like(v) for k, v in params.items()}
            for g, params in groups.items()
        }

    def step(
        self,
        groups: dict[str, dict[str, np.ndarray]],
        grads: dict[str, dict[str, np.ndarray]],
    ) -> None:
        self.t += 1
        bc1 = 1.0 - self.b1 ** self.t
        bc2 = 1.0 - self.b2 ** self.t
        for g, params in groups.items():
            for k, p in params.items():
                gr = np.clip(grads[g][k], -5.0, 5.0)
                m_k = self.m[g][k]
                v_k = self.v[g][k]
                m_k[:] = self.b1 * m_k + (1.0 - self.b1) * gr
                v_k[:] = self.b2 * v_k + (1.0 - self.b2) * (gr * gr)
                p -= self.lr * (m_k / bc1) / (np.sqrt(v_k / bc2) + self.eps)


def compute_rankme(z: np.ndarray, eps: float = 1e-12) -> float:
    """RankMe effective rank (Garrido et al., arXiv:2210.02885v3)."""
    zc = z - z.mean(axis=0, keepdims=True)
    sv = np.linalg.svd(zc, compute_uv=False)
    total = float(sv.sum())
    if total <= eps:
        return 1.0
    p = sv / total
    p = p[p > eps]
    entropy = -float(np.sum(p * np.log(p)))
    return float(math.exp(entropy))


def compute_collapse_diagnostics(z: np.ndarray) -> dict[str, float | bool]:
    """Effective rank + VICReg variance/covariance diagnostics on embeddings Z."""
    rankme = compute_rankme(z)
    var_loss, cov_loss, _, _ = vicreg_var_cov_loss_and_grad(z)
    zc = z - z.mean(axis=0, keepdims=True)
    stds = np.sqrt(np.mean(zc * zc, axis=0) + 1e-8)
    mean_std = float(stds.mean())
    min_std = float(stds.min())
    denom = max(z.shape[0] - 1, 1)
    cov = (zc.T @ zc) / denom
    np.fill_diagonal(cov, 0.0)
    offdiag_rms = float(math.sqrt(np.mean(cov * cov)))
    collapsed = bool(rankme < COLLAPSE_RANK_THRESH or mean_std < COLLAPSE_STD_THRESH)
    return {
        "rankme": round(rankme, 4),
        "rankme_ratio": round(rankme / z.shape[1], 4),
        "var_std_mean": round(mean_std, 4),
        "var_std_min": round(min_std, 4),
        "var_hinge_loss": round(var_loss, 4),
        "cov_offdiag_loss": round(cov_loss, 4),
        "cov_offdiag_rms": round(offdiag_rms, 4),
        "collapsed": collapsed,
    }


def linear_probe_accuracy(
    z_train: np.ndarray,
    y_train: np.ndarray,
    z_test: np.ndarray,
    y_test: np.ndarray,
    reg: float = 1e-2,
) -> dict[str, Any]:
    """Closed-form standardized ridge linear probe (zero randomness)."""
    mu = z_train.mean(axis=0, keepdims=True)
    sd = np.maximum(z_train.std(axis=0, keepdims=True), 1e-6)
    zt_b = np.hstack([(z_train - mu) / sd, np.ones((z_train.shape[0], 1))])
    ze_b = np.hstack([(z_test - mu) / sd, np.ones((z_test.shape[0], 1))])
    y_oh = np.eye(N_CLASSES, dtype=np.float64)[y_train]

    eye = np.eye(zt_b.shape[1], dtype=np.float64)
    eye[-1, -1] = 0.0
    w = np.linalg.solve(zt_b.T @ zt_b + reg * eye, zt_b.T @ y_oh)
    preds = np.argmax(ze_b @ w, axis=1)
    correct = int(np.sum(preds == y_test))
    n = int(len(y_test))
    lo, hi = wilson_ci_95(correct, n)
    return {
        "accuracy": round(correct / n, 4),
        "correct": correct,
        "total": n,
        "wilson_95_ci": [lo, hi],
    }


def ridge_r2(
    z_train: np.ndarray,
    target_train: np.ndarray,
    z_test: np.ndarray,
    target_test: np.ndarray,
    reg: float = 1e-1,
) -> float:
    """Mean variance-weighted R^2 from frozen embeddings to continuous targets."""
    mu = z_train.mean(axis=0, keepdims=True)
    sd = np.maximum(z_train.std(axis=0, keepdims=True), 1e-6)
    zt_b = np.hstack([(z_train - mu) / sd, np.ones((z_train.shape[0], 1))])
    ze_b = np.hstack([(z_test - mu) / sd, np.ones((z_test.shape[0], 1))])
    eye = np.eye(zt_b.shape[1], dtype=np.float64)
    eye[-1, -1] = 0.0
    w = np.linalg.solve(zt_b.T @ zt_b + reg * eye, zt_b.T @ target_train)
    pred = ze_b @ w
    ss_res = float(np.sum((target_test - pred) ** 2))
    ss_tot = float(np.sum((target_test - target_test.mean(axis=0, keepdims=True)) ** 2))
    if ss_tot <= 1e-12:
        return 0.0
    return round(float(1.0 - ss_res / ss_tot), 4)


def estimate_step_flops(mode: str) -> dict[str, int]:
    """Analytical per-sample forward-pass FLOPs (2 * MACs per dense layer)."""
    enc_flops = 2 * (D_OBS * D_HIDDEN + D_HIDDEN * D_LATENT)
    if mode == "pixel_recon":
        head_flops = 2 * (D_LATENT * D_HIDDEN + D_HIDDEN * D_OBS)
        target_enc_flops = 0
        param_count = (
            D_OBS * D_HIDDEN + D_HIDDEN + D_HIDDEN * D_LATENT + D_LATENT
            + D_LATENT * D_HIDDEN + D_HIDDEN + D_HIDDEN * D_OBS + D_OBS
        )
    else:
        head_flops = 2 * (D_LATENT * D_HIDDEN + D_HIDDEN * D_LATENT)
        target_enc_flops = enc_flops if mode in {"jepa_vicreg_ema", "jepa_no_reg_ema"} else 0
        param_count = (
            D_OBS * D_HIDDEN + D_HIDDEN + D_HIDDEN * D_LATENT + D_LATENT
            + D_LATENT * D_HIDDEN + D_HIDDEN + D_HIDDEN * D_LATENT + D_LATENT
        )
    return {
        "encoder_flops_per_sample": enc_flops,
        "head_flops_per_sample": head_flops,
        "target_encoder_flops_per_sample": target_enc_flops,
        "total_forward_flops_per_sample": enc_flops + head_flops + target_enc_flops,
        "trainable_params": param_count,
    }


def train_and_evaluate(
    data: dict[str, np.ndarray],
    mode: str,
    seed: int = DEFAULT_SEED,
    momentum: float = 0.95,
    lambda_var: float = LAMBDA_VAR,
    lambda_cov: float = LAMBDA_COV,
    epochs: int = EPOCHS,
    batch_size: int = BATCH_SIZE,
    lr: float = LR,
) -> dict[str, Any]:
    """Train one model end-to-end deterministically and evaluate frozen embeddings."""
    if mode not in MODELS:
        raise ValueError(f"Unknown mode: {mode}")

    rng = np.random.default_rng(seed)
    enc = init_mlp_params(rng, [D_OBS, D_HIDDEN, D_LATENT])

    if mode == "pixel_recon":
        head = init_mlp_params(rng, [D_LATENT, D_HIDDEN, D_OBS])
        target_enc = None
        use_var_cov = False
        use_ema = False
    else:
        head = init_mlp_params(rng, [D_LATENT, D_HIDDEN, D_LATENT])
        use_var_cov = mode in {"jepa_vicreg_ema", "jepa_no_ema_vicreg"}
        use_ema = mode in {"jepa_vicreg_ema", "jepa_no_reg_ema"}
        target_enc = {k: v.copy() for k, v in enc.items()} if use_ema else None

    groups = {"enc": enc, "head": head}
    opt = AdamState(groups, lr=lr)

    x_t_tr = data["x_t_train"]
    x_tp1_tr = data["x_tp1_train"]
    n_tr = x_t_tr.shape[0]
    loss_curve: list[float] = []

    t0 = time.perf_counter()
    for _epoch in range(epochs):
        perm = rng.permutation(n_tr)
        ep_loss = 0.0
        n_batches = 0
        for start in range(0, n_tr, batch_size):
            idx = perm[start:start + batch_size]
            xb = x_t_tr[idx]
            yb_obs = x_tp1_tr[idx]

            z_ctx, enc_cache = enc_forward(xb, enc)
            pred, head_cache = head_forward(z_ctx, head)

            if mode == "pixel_recon":
                diff = pred - yb_obs
                pred_loss = float(np.mean(diff * diff))
                d_pred = (2.0 / diff.size) * diff
                d_z_ctx, head_grads = head_backward(d_pred, head_cache, head)
                enc_grads = enc_backward(d_z_ctx, enc_cache, enc)
                total_loss = pred_loss
            else:
                if use_ema and target_enc is not None:
                    z_tgt, _ = enc_forward(yb_obs, target_enc)
                    diff = pred - z_tgt
                    pred_loss = float(np.mean(diff * diff))
                    d_pred = (2.0 / diff.size) * diff
                    d_z_ctx, head_grads = head_backward(d_pred, head_cache, head)
                    tgt_cache = None
                    d_z_tgt = None
                else:
                    z_tgt, tgt_cache = enc_forward(yb_obs, enc)
                    diff = pred - z_tgt
                    pred_loss = float(np.mean(diff * diff))
                    d_pred = (2.0 / diff.size) * diff
                    d_z_ctx, head_grads = head_backward(d_pred, head_cache, head)
                    d_z_tgt = -d_pred

                if use_var_cov:
                    v_loss, c_loss, g_v, g_c = vicreg_var_cov_loss_and_grad(z_ctx)
                    d_z_ctx = d_z_ctx + lambda_var * g_v + lambda_cov * g_c
                    total_loss = pred_loss + lambda_var * v_loss + lambda_cov * c_loss
                else:
                    total_loss = pred_loss

                enc_grads = enc_backward(d_z_ctx, enc_cache, enc)
                if not use_ema and tgt_cache is not None and d_z_tgt is not None:
                    tgt_grads = enc_backward(d_z_tgt, tgt_cache, enc)
                    for k in enc_grads:
                        enc_grads[k] = enc_grads[k] + tgt_grads[k]

            opt.step(groups, {"enc": enc_grads, "head": head_grads})

            if use_ema and target_enc is not None:
                for k in enc:
                    target_enc[k] = momentum * target_enc[k] + (1.0 - momentum) * enc[k]

            ep_loss += total_loss
            n_batches += 1

        loss_curve.append(round(ep_loss / max(n_batches, 1), 5))
    wall_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    z_train, _ = enc_forward(data["x_t_train"], enc)
    z_test, _ = enc_forward(data["x_t_test"], enc)
    z_tp1_test, _ = enc_forward(data["x_tp1_test"], enc)

    probe = linear_probe_accuracy(z_train, data["y_train"], z_test, data["y_test"])
    causal_r2 = ridge_r2(z_train, data["s_tp1_train"], z_test, data["s_tp1_test"])
    distractor_r2 = ridge_r2(z_train, data["d_tp1_train"], z_test, data["d_tp1_test"])
    diag = compute_collapse_diagnostics(z_test)

    pred_test, _ = head_forward(z_test, head)
    if mode == "pixel_recon":
        z_pred_test, _ = enc_forward(pred_test, enc)
    else:
        z_pred_test = pred_test
    denom = (np.linalg.norm(z_pred_test, axis=1) * np.linalg.norm(z_tp1_test, axis=1)) + EPS
    cos_sim = float(np.mean(np.sum(z_pred_test * z_tp1_test, axis=1) / denom))

    return {
        "mode": mode,
        "momentum": momentum if use_ema else None,
        "probe_accuracy": probe["accuracy"],
        "probe_correct": probe["correct"],
        "probe_total": probe["total"],
        "probe_wilson_95_ci": probe["wilson_95_ci"],
        "causal_state_r2": causal_r2,
        "distractor_leakage_r2": distractor_r2,
        "pred_cosine_sim": round(cos_sim, 4),
        "collapse": diag,
        "final_loss": loss_curve[-1],
        "initial_loss": loss_curve[0],
        "compute": estimate_step_flops(mode),
        "train_wall_ms": wall_ms,
    }


def _strip_ms(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {k: _strip_ms(v) for k, v in obj.items() if not k.endswith("_ms")}
    if isinstance(obj, list):
        return [_strip_ms(v) for v in obj]
    return obj


def run_benchmark(seed: int = DEFAULT_SEED) -> dict[str, Any]:
    """Execute full deterministic benchmark suite."""
    t_total = time.perf_counter()

    # 1. IID stochastic distractor sweep (rho=0.0, occ=0.25)
    iid_levels = [0.0, 0.25, 0.5, 1.0, 1.5, 2.0]
    noise_sweep: list[dict[str, Any]] = []
    for sigma_dist in iid_levels:
        data = generate_dataset(seed=seed, sigma_dist=sigma_dist, occ_rate=0.25, rho_dist=0.0)
        row: dict[str, Any] = {"sigma_dist": sigma_dist, "rho_dist": 0.0, "occ_rate": 0.25, "models": {}}
        for m in MODELS:
            row["models"][m] = train_and_evaluate(data, m, seed=seed)
        noise_sweep.append(row)

    # 2. Temporally correlated background clutter sweep (rho=0.90, occ=0.25)
    corr_levels = [0.0, 0.5, 1.0, 1.5, 2.0]
    correlated_sweep: list[dict[str, Any]] = []
    for sigma_dist in corr_levels:
        data = generate_dataset(seed=seed, sigma_dist=sigma_dist, occ_rate=0.25, rho_dist=0.90)
        row = {"sigma_dist": sigma_dist, "rho_dist": 0.90, "occ_rate": 0.25, "models": {}}
        for m in MODELS:
            row["models"][m] = train_and_evaluate(data, m, seed=seed)
        correlated_sweep.append(row)

    # 3. Partial spatial occlusion sweep (sigma_dist=1.0, rho=0.0)
    occ_levels = [0.0, 0.20, 0.40, 0.55]
    occ_sweep: list[dict[str, Any]] = []
    for occ_rate in occ_levels:
        data = generate_dataset(seed=seed, sigma_dist=1.0, occ_rate=occ_rate, rho_dist=0.0)
        row = {"sigma_dist": 1.0, "rho_dist": 0.0, "occ_rate": occ_rate, "models": {}}
        for m in MODELS:
            row["models"][m] = train_and_evaluate(data, m, seed=seed)
        occ_sweep.append(row)

    # 4. EMA momentum ablation (jepa_vicreg_ema, sigma_dist=1.0, occ=0.25, rho=0.0)
    momenta = [0.0, 0.5, 0.85, 0.95, 0.99, 0.999, 1.0]
    data_ref = generate_dataset(seed=seed, sigma_dist=1.0, occ_rate=0.25, rho_dist=0.0)
    ema_ablation: list[dict[str, Any]] = []
    for mom in momenta:
        res = train_and_evaluate(data_ref, "jepa_vicreg_ema", seed=seed, momentum=mom)
        ema_ablation.append({
            "momentum": mom,
            "probe_accuracy": res["probe_accuracy"],
            "probe_wilson_95_ci": res["probe_wilson_95_ci"],
            "causal_state_r2": res["causal_state_r2"],
            "pred_cosine_sim": res["pred_cosine_sim"],
            "rankme": res["collapse"]["rankme"],
            "var_std_mean": res["collapse"]["var_std_mean"],
            "cov_offdiag_rms": res["collapse"]["cov_offdiag_rms"],
            "collapsed": res["collapse"]["collapsed"],
            "train_wall_ms": res["train_wall_ms"],
        })

    op_iid = next(r for r in noise_sweep if r["sigma_dist"] == 1.0)
    op_iid_05 = next(r for r in noise_sweep if r["sigma_dist"] == 0.5)
    op_corr_15 = next(r for r in correlated_sweep if r["sigma_dist"] == 1.5)
    op_occ_55 = next(r for r in occ_sweep if r["occ_rate"] == 0.55)

    j_op = op_iid["models"]["jepa_vicreg_ema"]
    ne_op = op_iid["models"]["jepa_no_ema_vicreg"]
    nr_op = op_iid["models"]["jepa_no_reg_ema"]
    nc_op = op_iid["models"]["jepa_naive_collapse"]
    px_op = op_iid["models"]["pixel_recon"]

    headline = {
        "jepa_probe_acc_iid_1": j_op["probe_accuracy"],
        "jepa_no_ema_probe_acc_iid_1": ne_op["probe_accuracy"],
        "jepa_no_reg_probe_acc_iid_1": nr_op["probe_accuracy"],
        "jepa_naive_probe_acc_iid_1": nc_op["probe_accuracy"],
        "pixel_recon_probe_acc_iid_1": px_op["probe_accuracy"],
        "jepa_rankme_iid_1": j_op["collapse"]["rankme"],
        "jepa_var_std_iid_1": j_op["collapse"]["var_std_mean"],
        "jepa_no_reg_rankme_iid_1": nr_op["collapse"]["rankme"],
        "jepa_no_reg_var_std_iid_1": nr_op["collapse"]["var_std_mean"],
        "jepa_naive_rankme_iid_1": nc_op["collapse"]["rankme"],
        "jepa_naive_var_std_iid_1": nc_op["collapse"]["var_std_mean"],
        "jepa_naive_collapsed_iid_1": nc_op["collapse"]["collapsed"],
        "jepa_naive_collapsed_count_iid": sum(
            1 for r in noise_sweep if r["models"]["jepa_naive_collapse"]["collapse"]["collapsed"]
        ),
        "jepa_vicreg_collapsed_count_iid": sum(
            1 for r in noise_sweep if r["models"]["jepa_vicreg_ema"]["collapse"]["collapsed"]
        ),
        "jepa_naive_acc_iid_05": op_iid_05["models"]["jepa_naive_collapse"]["probe_accuracy"],
        "jepa_vicreg_acc_iid_05": op_iid_05["models"]["jepa_vicreg_ema"]["probe_accuracy"],
        "corr_15_jepa_vicreg_acc": op_corr_15["models"]["jepa_vicreg_ema"]["probe_accuracy"],
        "corr_15_jepa_no_ema_acc": op_corr_15["models"]["jepa_no_ema_vicreg"]["probe_accuracy"],
        "corr_15_pixel_recon_acc": op_corr_15["models"]["pixel_recon"]["probe_accuracy"],
        "corr_15_jepa_vs_pixel_pp": round(
            (op_corr_15["models"]["jepa_vicreg_ema"]["probe_accuracy"]
             - op_corr_15["models"]["pixel_recon"]["probe_accuracy"]) * 100.0,
            2,
        ),
        "occ_55_jepa_vicreg_acc": op_occ_55["models"]["jepa_vicreg_ema"]["probe_accuracy"],
        "occ_55_jepa_no_ema_acc": op_occ_55["models"]["jepa_no_ema_vicreg"]["probe_accuracy"],
        "occ_55_ema_stability_gain_pp": round(
            (op_occ_55["models"]["jepa_vicreg_ema"]["probe_accuracy"]
             - op_occ_55["models"]["jepa_no_ema_vicreg"]["probe_accuracy"]) * 100.0,
            2,
        ),
        "jepa_forward_flops": j_op["compute"]["total_forward_flops_per_sample"],
        "pixel_recon_forward_flops": px_op["compute"]["total_forward_flops_per_sample"],
        "jepa_vs_pixel_total_flops_reduction_pct": round(
            (1.0 - j_op["compute"]["total_forward_flops_per_sample"]
             / px_op["compute"]["total_forward_flops_per_sample"]) * 100.0,
            2,
        ),
        "jepa_head_vs_decoder_flops_ratio": round(
            j_op["compute"]["head_flops_per_sample"]
            / px_op["compute"]["head_flops_per_sample"],
            4,
        ),
        "ema_m_095_acc": next(r["probe_accuracy"] for r in ema_ablation if r["momentum"] == 0.95),
        "ema_m_100_acc": next(r["probe_accuracy"] for r in ema_ablation if r["momentum"] == 1.0),
        "ema_m_100_cos_sim": next(r["pred_cosine_sim"] for r in ema_ablation if r["momentum"] == 1.0),
    }

    config = {
        "seed": seed,
        "d_obs": D_OBS,
        "d_hidden": D_HIDDEN,
        "d_latent": D_LATENT,
        "d_causal": D_CAUSAL,
        "d_dist": D_DIST,
        "n_classes": N_CLASSES,
        "n_train": N_TRAIN,
        "n_test": N_TEST,
        "epochs": EPOCHS,
        "batch_size": BATCH_SIZE,
        "lr": LR,
        "lambda_var": LAMBDA_VAR,
        "lambda_cov": LAMBDA_COV,
        "var_gamma": VAR_GAMMA,
        "collapse_rank_thresh": COLLAPSE_RANK_THRESH,
        "collapse_std_thresh": COLLAPSE_STD_THRESH,
        "iid_levels": iid_levels,
        "corr_levels": corr_levels,
        "occ_levels": occ_levels,
        "momenta": momenta,
    }

    canonical = json.dumps(
        _strip_ms({
            "config": config,
            "headline": headline,
            "noise_sweep": noise_sweep,
            "correlated_sweep": correlated_sweep,
            "occ_sweep": occ_sweep,
            "ema_ablation": ema_ablation,
        }),
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    raw_sha256 = hashlib.sha256(canonical).hexdigest()

    return {
        "study": STUDY_SLUG,
        "version": "1.0.0",
        "date": "2026-12-18",
        "description": (
            "Deterministic offline benchmark comparing JEPA latent-space EMA prediction "
            "(VICReg+EMA, VICReg no-EMA, no-VICReg EMA, naive collapse control) against "
            "next-frame pixel reconstruction under i.i.d. stochastic noise, temporally "
            "correlated background clutter, and partial spatial block occlusion."
        ),
        "raw_sha256": raw_sha256,
        "config": config,
        "headline": headline,
        "noise_sweep": noise_sweep,
        "correlated_sweep": correlated_sweep,
        "occ_sweep": occ_sweep,
        "ema_ablation": ema_ablation,
        "total_wall_ms": round((time.perf_counter() - t_total) * 1000.0, 2),
    }


def generate_charts(results: dict[str, Any], out_dir: Path) -> list[str]:
    """Generate publication-grade SVG and PNG benchmark charts."""
    import re as _re
    from xml.sax.saxutils import escape as _xml_escape
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "font.size": 9.2,
        "axes.titlesize": 10.2,
        "axes.titleweight": "bold",
        "axes.labelsize": 9.2,
        "axes.edgecolor": "#2f3947",
        "axes.labelcolor": "#c2cbda",
        "axes.titlecolor": "#e9edf4",
        "axes.facecolor": "#141922",
        "text.color": "#e9edf4",
        "xtick.color": "#98a6bc",
        "ytick.color": "#98a6bc",
        "axes.linewidth": 0.9,
        "axes.grid": True,
        "grid.color": "#242c38",
        "grid.linewidth": 0.7,
        "grid.linestyle": "--",
        "patch.edgecolor": "#2f3947",
        "legend.frameon": True,
        "legend.facecolor": "#1a2029",
        "legend.edgecolor": "#2f3947",
        "legend.labelcolor": "#e9edf4",
        "figure.facecolor": "#0f1319",
        "savefig.facecolor": "#0f1319",
        "savefig.edgecolor": "#2f3947",
        "svg.fonttype": "none",
        "svg.hashsalt": "jepa-world-model-eval-20261218",
    })

    def _annotate_svg_a11y(svg_path: Path, title: str, desc: str) -> None:
        text = svg_path.read_text(encoding="utf-8")
        slug = _re.sub(r"[^a-z0-9]+", "-", svg_path.stem.lower()).strip("-") or "chart"
        tid, did = f"{slug}-title", f"{slug}-desc"
        et = _xml_escape(title, {'"': "&quot;"})
        ed = _xml_escape(desc, {'"': "&quot;"})
        text = _re.sub(rf'<title id="{_re.escape(tid)}">.*?</title>\s*', "", text, flags=_re.S)
        text = _re.sub(rf'<desc id="{_re.escape(did)}">.*?</desc>\s*', "", text, flags=_re.S)

        def _inject(m):
            tag = m.group(0)
            for attr in ("role", "aria-label", "aria-labelledby"):
                tag = _re.sub(rf'\s+{attr}="[^"]*"', "", tag)
            return tag[:-1] + f' role="img" aria-label="{et}" aria-labelledby="{tid} {did}">'

        text = _re.sub(r"<svg\b[^>]*>", _inject, text, count=1)
        block = f'\n <title id="{tid}">{et}</title>\n <desc id="{did}">{ed}</desc>'
        text = _re.sub(r"(<svg\b[^>]*>)", lambda m: m.group(1) + block, text, count=1)
        text = _re.sub(r"<dc:date>[^<]*</dc:date>", "<dc:date/>", text)
        svg_path.write_text(text, encoding="utf-8")

    colors = {
        "jepa_vicreg_ema": "#3ddc97",
        "jepa_no_ema_vicreg": "#a78bfa",
        "jepa_no_reg_ema": "#ffb454",
        "jepa_naive_collapse": "#94a3b8",
        "pixel_recon": "#f87171",
    }
    labels = {
        "jepa_vicreg_ema": "JEPA + VICReg + EMA",
        "jepa_no_ema_vicreg": "JEPA (VICReg, no EMA)",
        "jepa_no_reg_ema": "JEPA (no VICReg, EMA)",
        "jepa_naive_collapse": "Naive JEPA (collapse ctrl)",
        "pixel_recon": "Pixel Recon. Baseline",
    }
    markers = {
        "jepa_vicreg_ema": "o",
        "jepa_no_ema_vicreg": "^",
        "jepa_no_reg_ema": "s",
        "jepa_naive_collapse": "x",
        "pixel_recon": "D",
    }

    fig, axes = plt.subplots(2, 2, figsize=(12.0, 8.2), dpi=180)
    fig.suptitle(
        "CS 27: JEPA Latent Prediction vs Pixel Reconstruction (Offline Deterministic Eval, n=360 test, seed=20261218)",
        fontsize=11.8,
        fontweight="bold",
        color="#e9edf4",
        y=0.98,
    )

    # Panel A: Linear-probe accuracy vs i.i.d. distractor noise
    ax = axes[0, 0]
    ns = results["noise_sweep"]
    xs = [r["sigma_dist"] for r in ns]
    for m in MODELS:
        ys = [r["models"][m]["probe_accuracy"] * 100.0 for r in ns]
        ls = "--" if m == "jepa_naive_collapse" else "-"
        ax.plot(xs, ys, color=colors[m], marker=markers[m], linestyle=ls, linewidth=2.0, markersize=5.5, label=labels[m])
    ax.axhline(100.0 / N_CLASSES, color="#94a3b8", linestyle=":", linewidth=1.0, label="Chance (16.7%)")
    ax.set_title("A. Linear-Probe Accuracy vs. IID Distractor (rho=0.0, occ=0.25)")
    ax.set_xlabel("Distractor Noise Std (sigma_dist)")
    ax.set_ylabel("Test Linear-Probe Accuracy (%)")
    ax.set_ylim(0, 105)
    ax.legend(loc="lower left", fontsize=7.0)

    # Panel B: Representation Variance Std (collapse diagnostic) vs IID noise
    ax = axes[0, 1]
    for m in MODELS:
        ys = [r["models"][m]["collapse"]["var_std_mean"] for r in ns]
        ls = "--" if m == "jepa_naive_collapse" else "-"
        ax.plot(xs, ys, color=colors[m], marker=markers[m], linestyle=ls, linewidth=2.0, markersize=5.5, label=labels[m])
    ax.axhline(COLLAPSE_STD_THRESH, color="#b91c1c", linestyle="--", linewidth=1.1, label="Collapse gate (std < 0.05)")
    ax.axhline(VAR_GAMMA, color="#0f766e", linestyle=":", linewidth=1.0, label="VICReg target (gamma=1.0)")
    ax.set_title("B. Collapse Diagnostic: Mean Embedding Std (vs. Scale Drift)")
    ax.set_xlabel("Distractor Noise Std (sigma_dist)")
    ax.set_ylabel("Mean Per-Dimension Std (var_std_mean)")
    ax.set_ylim(-0.08, max(2.2, max(r["models"]["jepa_no_reg_ema"]["collapse"]["var_std_mean"] for r in ns) * 1.15))
    ax.legend(loc="upper left", fontsize=7.0)

    # Panel C: Correlated background clutter (rho=0.90) accuracy
    ax = axes[1, 0]
    cs = results["correlated_sweep"]
    cxs = [r["sigma_dist"] for r in cs]
    for m in MODELS:
        ys = [r["models"][m]["probe_accuracy"] * 100.0 for r in cs]
        ls = "--" if m == "jepa_naive_collapse" else "-"
        ax.plot(cxs, ys, color=colors[m], marker=markers[m], linestyle=ls, linewidth=2.0, markersize=5.5, label=labels[m])
    ax.axhline(100.0 / N_CLASSES, color="#94a3b8", linestyle=":", linewidth=1.0, label="Chance (16.7%)")
    ax.set_title("C. Correlated Background Clutter (AR(1) rho=0.90, occ=0.25)")
    ax.set_xlabel("Clutter Std (sigma_dist)")
    ax.set_ylabel("Test Linear-Probe Accuracy (%)")
    ax.set_ylim(0, 105)
    ax.legend(loc="lower left", fontsize=7.0)

    # Panel D: EMA Momentum Ablation (accuracy + cosine similarity)
    ax = axes[1, 1]
    ema = results["ema_ablation"]
    m_labels = [str(r["momentum"]) for r in ema]
    x_idx = np.arange(len(ema))
    accs = [r["probe_accuracy"] * 100.0 for r in ema]
    cos_vals = [r["pred_cosine_sim"] for r in ema]
    bars = ax.bar(x_idx, accs, width=0.58, color="#3ddc97", alpha=0.84, label="Probe Accuracy (%)")
    ax.set_xticks(x_idx)
    ax.set_xticklabels(m_labels)
    ax.set_ylim(0, 110)
    ax.set_title("D. EMA Momentum Ablation (JEPA+VICReg, sigma=1.0, occ=0.25)")
    ax.set_xlabel("Target Encoder EMA Momentum (m)")
    ax.set_ylabel("Linear-Probe Accuracy (%)", color="#3ddc97")
    for b, val in zip(bars, accs):
        ax.text(b.get_x() + b.get_width() / 2.0, val + 1.8, f"{val:.1f}", ha="center", va="bottom", fontsize=7.3, color="#e9edf4")
    ax2 = ax.twinx()
    ax2.plot(x_idx, cos_vals, color="#ffb454", marker="o", linewidth=2.0, markersize=5.2, label="Pred. Cosine Sim.")
    ax2.set_ylim(-0.05, 0.55)
    ax2.set_ylabel("One-Step Latent Cosine Sim.", color="#ffb454")
    ax2.grid(False)
    h1, l1 = ax.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, loc="upper right", fontsize=7.2)

    plt.tight_layout(rect=[0.0, 0.01, 1.0, 0.945])
    svg_path = out_dir / "chart_jepa_vs_recon.svg"
    png_path = out_dir / "chart_jepa_vs_recon.png"
    fig.savefig(svg_path, format="svg", metadata={"Date": None})
    fig.savefig(png_path, format="png", dpi=180, metadata={"Software": None})
    plt.close(fig)
    _annotate_svg_a11y(
        svg_path,
        "CS 27 — JEPA latent prediction vs pixel reconstruction benchmark",
        "Four-panel figure comparing JEPA variants and pixel reconstruction across IID distractor accuracy, embedding std collapse diagnostic, correlated clutter accuracy, and EMA momentum ablation.",
    )

    # Secondary chart: Occlusion robustness & FLOPs breakdown
    fig2, (ax_l, ax_r) = plt.subplots(1, 2, figsize=(11.2, 4.2), dpi=180)
    fig2.suptitle(
        "CS 27: Partial Spatial Occlusion Robustness & Compute Efficiency (sigma_dist=1.0, seed=20261218)",
        fontsize=11.4,
        fontweight="bold",
        color="#e9edf4",
        y=0.98,
    )
    osweep = results["occ_sweep"]
    ox = [r["occ_rate"] * 100.0 for r in osweep]
    for m in MODELS:
        oy = [r["models"][m]["probe_accuracy"] * 100.0 for r in osweep]
        ls = "--" if m == "jepa_naive_collapse" else "-"
        ax_l.plot(ox, oy, color=colors[m], marker=markers[m], linestyle=ls, linewidth=2.0, markersize=5.5, label=labels[m])
    ax_l.set_title("A. Linear-Probe Accuracy vs. Context Masking Ratio")
    ax_l.set_xlabel("Context Frame Spatial Occlusion (%)")
    ax_l.set_ylabel("Test Linear-Probe Accuracy (%)")
    ax_l.set_ylim(0, 105)
    ax_l.legend(loc="lower left", fontsize=7.1)

    op_row = next(r for r in ns if r["sigma_dist"] == 1.0)
    m_order = list(MODELS)
    short_labels = ["JEPA+\nVICReg+EMA", "JEPA\n(no EMA)", "JEPA\n(no VICReg)", "Naive JEPA\n(collapse)", "Pixel\nRecon."]
    x_pos = np.arange(len(m_order))
    flops_enc = [op_row["models"][m]["compute"]["encoder_flops_per_sample"] for m in m_order]
    flops_head = [op_row["models"][m]["compute"]["head_flops_per_sample"] for m in m_order]
    flops_tgt = [op_row["models"][m]["compute"]["target_encoder_flops_per_sample"] for m in m_order]
    ax_r.bar(x_pos, flops_enc, width=0.56, color="#3ddc97", label="Online Encoder")
    ax_r.bar(x_pos, flops_head, width=0.56, bottom=flops_enc, color="#38bdf8", label="Predictor / Pixel Decoder")
    bottom2 = [e + h for e, h in zip(flops_enc, flops_head)]
    ax_r.bar(x_pos, flops_tgt, width=0.56, bottom=bottom2, color="#ffb454", label="EMA Target Enc. (no grad)")
    for i, (e, h, t) in enumerate(zip(flops_enc, flops_head, flops_tgt)):
        tot = e + h + t
        ax_r.text(i, tot + 250, f"{tot:,}\n(head {h:,})", ha="center", va="bottom", fontsize=6.8, color="#e9edf4")
    ax_r.set_xticks(x_pos)
    ax_r.set_xticklabels(short_labels, fontsize=7.8)
    ax_r.set_ylim(0, max(e + h + t for e, h, t in zip(flops_enc, flops_head, flops_tgt)) * 1.38)
    ax_r.set_title("B. Per-Sample Forward FLOPs Breakdown (Matched Encoder)")
    ax_r.set_ylabel("Analytical Forward FLOPs (2 × MACs)")
    ax_r.legend(loc="upper center", ncol=3, fontsize=6.7, columnspacing=0.9, handletextpad=0.4)

    plt.tight_layout(rect=[0.0, 0.01, 1.0, 0.93])
    occ_svg = out_dir / "chart_occlusion_and_flops.svg"
    occ_png = out_dir / "chart_occlusion_and_flops.png"
    fig2.savefig(occ_svg, format="svg", metadata={"Date": None})
    fig2.savefig(occ_png, format="png", dpi=180, metadata={"Software": None})
    plt.close(fig2)
    _annotate_svg_a11y(
        occ_svg,
        "CS 27 — Spatial occlusion robustness and forward FLOPs breakdown",
        "Two-panel figure showing linear-probe accuracy versus context frame spatial occlusion ratio and stacked per-sample analytical forward FLOPs breakdown across five models.",
    )

    return [svg_path.name, png_path.name, occ_svg.name, occ_png.name]


def main() -> int:
    parser = argparse.ArgumentParser(description="Run JEPA vs pixel reconstruction offline benchmark.")
    parser.add_argument("--out", type=Path, default=Path(__file__).resolve().parent, help="Output directory")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED, help="Deterministic RNG seed")
    parser.add_argument("--no-charts", action="store_true", help="Skip chart rendering")
    args = parser.parse_args()

    out_dir = args.out.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    results = run_benchmark(seed=args.seed)

    if not args.no_charts:
        results["charts"] = generate_charts(results, out_dir)

    out_json = out_dir / "results.json"
    out_json.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")

    h = results["headline"]
    print(f"[CS 27] raw_sha256={results['raw_sha256'][:12]} total_wall_ms={results['total_wall_ms']}")
    print(
        f"  IID  s=1.0 occ=0.25 | VICReg+EMA={h['jepa_probe_acc_iid_1']:.4f} "
        f"| no_EMA={h['jepa_no_ema_probe_acc_iid_1']:.4f} "
        f"| no_VICReg={h['jepa_no_reg_probe_acc_iid_1']:.4f} "
        f"| naive={h['jepa_naive_probe_acc_iid_1']:.4f} (col={h['jepa_naive_collapsed_iid_1']}, std={h['jepa_naive_var_std_iid_1']:.4f}) "
        f"| pix={h['pixel_recon_probe_acc_iid_1']:.4f}"
    )
    print(
        f"  CORR s=1.5 r=0.90   | VICReg+EMA={h['corr_15_jepa_vicreg_acc']:.4f} "
        f"| no_EMA={h['corr_15_jepa_no_ema_acc']:.4f} "
        f"| pix={h['corr_15_pixel_recon_acc']:.4f} "
        f"(VICReg+EMA vs pix={h['corr_15_jepa_vs_pixel_pp']:+.2f} pp)"
    )
    print(
        f"  OCC  55% s=1.0      | VICReg+EMA={h['occ_55_jepa_vicreg_acc']:.4f} "
        f"| no_EMA={h['occ_55_jepa_no_ema_acc']:.4f} "
        f"(EMA gain={h['occ_55_ema_stability_gain_pp']:+.2f} pp)"
    )
    print(
        f"  FLOPs per sample    | JEPA={h['jepa_forward_flops']:,} vs pix={h['pixel_recon_forward_flops']:,} "
        f"(-{h['jepa_vs_pixel_total_flops_reduction_pct']:.2f}% total, head ratio={h['jepa_head_vs_decoder_flops_ratio']:.4f}x)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
