#!/usr/bin/python3
"""Real-weights JEPA evaluation (V-JEPA 2, I-JEPA, DINOv2, CLIP) on Workstation-a.

Four falsifiable experiments with bootstrap 95% CIs (n_boot >= 1000, seed 42):
  Exp 1  semantic sensitivity vs stochastic-clutter invariance (SNR, k-NN / linear probe under clutter)
  Exp 2  temporal arrow / physics test (forward vs reversed vs frame-shuffled)
  Exp 3  progressive spatial occlusion, RankMe, cone anisotropy, retrieval stability
  Exp 4  centering / whitening and probe-masking trap audit

Usage
  HF_HOME=/cache/huggingface /usr/bin/python3 run_jepa_real_eval.py            # full run
  HF_HOME=/cache/huggingface /usr/bin/python3 run_jepa_real_eval.py --smoke    # tiny end-to-end run
  /usr/bin/python3 run_jepa_real_eval.py --reuse-cache      # re-run the analysis from cached features
  /usr/bin/python3 run_jepa_real_eval.py --charts-only      # redraw charts from results JSON

Everything is deterministic (seed 42). Model weights stay in the HF cache (never /dev/shm);
extracted stimuli live in ./data (git-ignored), features in ./cache (git-ignored).
"""
from __future__ import annotations

import argparse
import colorsys
import hashlib
import json
import math
import os
import platform
import shutil
import subprocess
import sys
import threading
import time
import warnings
from pathlib import Path

import numpy as np

os.environ.setdefault("HF_HOME", "/cache/huggingface")
# The host is shared and heavily loaded (load avg ~40 on 14 cores): multi-threaded BLAS makes the tiny sklearn
# probes ~7x slower through oversubscription (measured 2.0 s with 1 thread vs 13.8 s with 4). GPU work is unaffected.
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

HERE = Path(__file__).resolve().parent
ROOT = Path("/workspace")
MEDIA = ROOT / "l3-portfolio/ai-eval-portfolio/media"
VIDEOS = {
    "dewey": MEDIA / "dewey-highlight-reel-20261129.mp4",
    "intro": MEDIA / "PORTFOLIO-INTRO-VIDEO-2026-12-10.mp4",
}
SEED = 42
SEED_POLICY = "seeded-deterministic-benchmark-over-frozen-model-weights"
ARTIFACT_METADATA_FIELDS = ("seed", "seed_policy", "config", "config_sha256")
T = 16  # frames per clip
H = W = 256
REPOS = {
    "vjepa2": "facebook/vjepa2-vitl-fpc64-256",
    "ijepa": "facebook/ijepa_vith14_1k",
    "dinov2": "facebook/dinov2-base",
    "clip": "openai/clip-vit-base-patch16",
}
MODEL_ORDER = ["vjepa2", "ijepa", "dinov2", "clip"]
MODEL_LABEL = {
    "vjepa2": "V-JEPA 2 (ViT-L, video)",
    "ijepa": "I-JEPA (ViT-H/14)",
    "dinov2": "DINOv2-base",
    "clip": "CLIP ViT-B/16",
    "dinov2_cls": "DINOv2 [CLS] (ablation)",
    "clip_pooled": "CLIP pooled-CLS (ablation)",
}
CLASSES = [
    "damped_bounce", "friction_slide", "damped_pendulum", "collide_stick",  # arrow-bearing (irreversible)
    "uniform_orbit", "elastic_pingpong", "sinusoid_oscillation", "constant_velocity",  # time-symmetric control
]
N_ARROW_CLASSES = 4
NUIS = ["static", "texture", "noise", "jpeg"]
CONDS = ["clean"] + NUIS + ["rev", "shuf", "occ25", "occ50", "occ75"]
OCC_LEVELS = [0, 25, 50, 75]
KIND_CODE = {c: i + 1 for i, c in enumerate(CONDS)}
KIND_CODE.update({"build": 50, "occ_perm": 51, "tok": 52})
DOM_CODE = {"synth": 1, "real": 2}
NUISANCE_SPEC = {
    "static": "synth: background replaced by iid per-frame uniform TV static (object kept); real: 0.6*frame + 0.4*iid TV static",
    "texture": "synth: background replaced by drifting blurred colour texture (object kept); real: 0.6*frame + 0.4*drifting texture",
    "noise": "additive Gaussian pixel noise sigma=25/255 on the whole frame",
    "jpeg": "per-frame JPEG compression, quality=10",
}


# --- provenance API (prompt-cache repro gate) --------------------------------
# The gate (verify_prompt_cache_repro.py) re-derives each committed artifact's
# metadata from its harness: SEED_POLICY states what "seed=42" means,
# benchmark_config() is the exact committed configuration, and
# config_sha256() is its RFC 8785 canonical digest. Stdlib-only on purpose:
# the gate imports this module, and it must stay cheap to import.


def benchmark_config() -> dict:
    """The configuration that determines the committed real-weights run.

    Only measurement-determining values belong here: the stimulus,
    bootstrap and occlusion budget plus the strict fp32 precision contract.
    Frozen backbone revisions are pinned separately in
    results/model_revisions.json.
    """
    return {
        "n_inst": 12,
        "n_real_per_video": 24,
        "n_boot": 1000,
        "n_splits": 4,
        "k_white": 16,
        "seed": SEED,
        "batch": 4,
        "dtype": "fp32",
        "smoke": False,
        "n_tok_keep": N_TOK_KEEP,
    }


def _canonical_json(value):
    """RFC 8785 (JCS) canonical JSON: UTF-16 key order, no whitespace,
    integral floats as integers. Byte-identical to the gate's canonical_json.
    """

    def ordered(node):
        if isinstance(node, dict):
            return {k: ordered(v) for k, v in sorted(
                node.items(), key=lambda kv: kv[0].encode("utf-16-be"))}
        if isinstance(node, list):
            return [ordered(item) for item in node]
        if isinstance(node, float) and node.is_integer():
            return int(node)
        return node

    return json.dumps(
        ordered(value), sort_keys=False, separators=(",", ":"), ensure_ascii=False)


def config_sha256() -> str:
    """Canonical SHA-256 of benchmark_config(); the gate re-derives it."""
    payload = _canonical_json(benchmark_config())
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


# =====================================================================================
# 1. Metric math (pure numpy; unit-tested offline)
# =====================================================================================
def l2n(x, eps=1e-12):
    x = np.asarray(x, dtype=np.float64)
    return x / np.maximum(np.linalg.norm(x, axis=-1, keepdims=True), eps)


def cosine_rows(a, b):
    """Row-wise cosine similarity of two (n, d) matrices."""
    return np.sum(l2n(a) * l2n(b), axis=-1)


def cosine_divergence(a, b):
    """1 - cos(a_i, b_i) per row."""
    return 1.0 - cosine_rows(a, b)


def rankme_from_singular_values(s, eps=1e-12):
    """RankMe (Garrido et al. 2023): exp(-sum p_i log p_i), p_i = sigma_i / ||sigma||_1."""
    s = np.asarray(s, dtype=np.float64)
    s = np.clip(s, 0, None)
    p = s / (s.sum() + eps) + eps
    return float(np.exp(-np.sum(p * np.log(p))))


def rankme(X, center=False):
    X = np.asarray(X, dtype=np.float64)
    if center:
        X = X - X.mean(0, keepdims=True)
    return rankme_from_singular_values(np.linalg.svd(X, compute_uv=False))


def offdiag_mean_cos(Z, groups=None):
    """Mean off-diagonal cosine (cone / anisotropy). `groups`: ids whose equal-id pairs are excluded
    (needed under bootstrap resampling where a clip can appear twice)."""
    U = l2n(Z)
    C = U @ U.T
    n = len(U)
    mask = ~np.eye(n, dtype=bool)
    if groups is not None:
        mask &= groups[:, None] != groups[None, :]
    return float(C[mask].mean())


def offdiag_mean_cos_fast(Z):
    U = l2n(Z)
    n = len(U)
    s = U.sum(0)
    return float((s @ s - n) / (n * (n - 1)))


def snr(d_semantic, d_nuisance, eps=1e-12):
    return float(d_semantic / max(d_nuisance, eps))


def hubness_skew(Z, k=5):
    """Skewness of the k-occurrence distribution N_k (Radovanovic et al. 2010)."""
    from scipy.stats import skew

    U = l2n(Z)
    S = U @ U.T
    np.fill_diagonal(S, -np.inf)
    k = max(1, min(k, len(U) - 1))
    nn = np.argsort(-S, axis=1)[:, :k]
    counts = np.bincount(nn.ravel(), minlength=len(U))
    if counts.std() == 0:  # perfectly uniform k-occurrence: skewness is 0 by convention
        return 0.0, int(counts.max())
    return float(skew(counts)), int(counts.max())


def fit_whitener(X, k):
    """PCA-whitening fit on (n, d): returns (mean, W) so that (x-mean)@W has ~identity covariance in k dims."""
    X = np.asarray(X, dtype=np.float64)
    mu = X.mean(0)
    _, s, vt = np.linalg.svd(X - mu, full_matrices=False)
    k = int(min(k, len(s)))
    scale = s[:k] / math.sqrt(max(len(X) - 1, 1))
    W = vt[:k].T / np.maximum(scale, 1e-12)
    return mu, W


def apply_whitener(X, mu, W):
    return (np.asarray(X, dtype=np.float64) - mu) @ W


def time_reverse(clip):
    return clip[::-1]


def mean_pool_frames(frame_emb):
    """Order-invariant pooling over the frame axis (axis=-2) of (…, T, D)."""
    return np.asarray(frame_emb, dtype=np.float64).mean(axis=-2)


def half_pool_frames(frame_emb):
    """Order-aware pooling: concat(mean of first half, mean of second half) of (…, T, D)."""
    f = np.asarray(frame_emb, dtype=np.float64)
    h = f.shape[-2] // 2
    return np.concatenate([f[..., :h, :].mean(-2), f[..., h:, :].mean(-2)], axis=-1)


def occlusion_block_mask(rng_perm, frac, grid=8, size=H):
    """Boolean (size,size) mask, True = occluded. Uses the first round(frac*grid^2) blocks of a fixed
    permutation, so masks are nested across levels (25 subset of 50 subset of 75)."""
    n_blocks = grid * grid
    k = int(round(frac * n_blocks))
    sel = np.zeros(n_blocks, dtype=bool)
    sel[rng_perm[:k]] = True
    m = sel.reshape(grid, grid)
    return np.kron(m, np.ones((size // grid, size // grid), dtype=bool))


# ---- bootstrap ---------------------------------------------------------------------
def boot_indices(n, n_boot, seed=SEED):
    return np.random.default_rng(seed).integers(0, n, size=(n_boot, n))


def summarize(point, boots, method="percentile", alpha=0.05):
    boots = np.asarray(boots, dtype=np.float64)
    lo_q, hi_q = np.quantile(boots, [alpha / 2, 1 - alpha / 2])
    if method == "basic":  # reverse-percentile interval: corrects first-order bootstrap bias
        lo, hi = 2 * point - hi_q, 2 * point - lo_q
    else:
        lo, hi = lo_q, hi_q
    return {
        "point": float(point), "ci_lo": float(lo), "ci_hi": float(hi),
        "boot_mean": float(boots.mean()), "boot_sd": float(boots.std(ddof=1)),
        "n_boot": int(len(boots)), "ci_method": method,
    }


def half_indices(n, n_boot, seed=SEED):
    """n_boot random half-samples (without replacement) of range(n)."""
    rng = np.random.default_rng(seed)
    return np.stack([rng.choice(n, n // 2, replace=False) for _ in range(n_boot)])


def summarize_half(full_value, sub_values, m):
    """Interval of an estimator evaluated on random half-samples. Used for RankMe, where resampling WITH replacement
    is invalid: duplicated clips reduce the effective sample size, biasing the estimator (measured: -30% at n=144,
    d=1024, so the bootstrap interval excluded the point estimate). Half-sampling without replacement keeps rows
    distinct. `point` is the mean RankMe at size m; the full-sample value is kept in `full_sample_value`."""
    v = np.asarray(sub_values, dtype=np.float64)
    lo, hi = np.quantile(v, [0.025, 0.975])
    return {"point": float(v.mean()), "ci_lo": float(lo), "ci_hi": float(hi), "boot_mean": float(v.mean()),
            "boot_sd": float(v.std(ddof=1)), "n_boot": int(len(v)), "ci_method": "half_sample_percentile",
            "subsample_size": int(m), "full_sample_value": float(full_value)}


def bootstrap_ci(values, n_boot=1000, seed=SEED, stat=np.mean):
    """Percentile bootstrap 95% CI of `stat` over 1-d `values` (resampling observations)."""
    v = np.asarray(values, dtype=np.float64)
    idx = boot_indices(len(v), n_boot, seed)
    boots = np.array([stat(v[i]) for i in idx])
    return summarize(stat(v), boots)


def bootstrap_dict(fn, n, n_boot, seed=SEED, basic_keys=()):
    """fn(idx)->dict of scalars. Returns {key: summary}; point = fn(arange(n))."""
    point = fn(np.arange(n))
    bidx = boot_indices(n, n_boot, seed)
    acc = {k: np.empty(n_boot) for k in point}
    for b in range(n_boot):
        r = fn(bidx[b])
        for k in point:
            acc[k][b] = r[k]
    # draws where a statistic is undefined (e.g. empty pair set when n is tiny, only in --smoke) are dropped;
    # `n_boot` in the summary is the number of finite draws actually used.
    return {k: summarize(point[k], acc[k][np.isfinite(acc[k])], "basic" if any(k.startswith(p) for p in basic_keys) else "percentile")
            for k in point}


def auc_score(y, s):
    from sklearn.metrics import roc_auc_score

    return float(roc_auc_score(y, s))


# ---- probes ------------------------------------------------------------------------
def knn_predict(Ztr, ytr, Zte, k=5):
    A, B = l2n(Ztr), l2n(Zte)
    S = B @ A.T
    k = min(k, len(A))
    nn = np.argsort(-S, axis=1)[:, :k]
    classes = np.unique(ytr)
    pred = np.empty(len(B), dtype=ytr.dtype)
    for i in range(len(B)):
        votes = {c: 0.0 for c in classes}
        for j in nn[i]:
            votes[ytr[j]] += S[i, j]
        pred[i] = max(votes, key=votes.get)
    return pred


class LinearProbe:
    """Standardise -> L2-regularised multinomial logistic regression (C=1).

    Because n_train << d, the solution lies in the row space of the standardised training matrix, so we fit in
    the n-dimensional coordinates (X_s V) of that subspace. This is mathematically identical for an L2 penalty
    (rotation invariant) and ~50x faster on a loaded host."""

    def __init__(self, Ztr, ytr, C=1.0):
        from sklearn.linear_model import LogisticRegression
        from sklearn.preprocessing import StandardScaler

        self.sc = StandardScaler().fit(Ztr)
        Xs = self.sc.transform(Ztr)
        _, s, vt = np.linalg.svd(Xs, full_matrices=False)
        self.V = vt[s > 1e-9 * s.max()].T
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            self.clf = LogisticRegression(C=C, max_iter=5000, tol=1e-7).fit(Xs @ self.V, ytr)

    def _z(self, Z):
        return self.sc.transform(Z) @ self.V

    def predict(self, Z):
        return self.clf.predict(self._z(Z))

    def decision(self, Z):
        return self.clf.decision_function(self._z(Z))


def linear_probe_fit(Ztr, ytr, C=1.0):
    return LinearProbe(Ztr, ytr, C)


def linear_probe_predict(model, Zte):
    return model.predict(Zte)


# =====================================================================================
# 2. Stimulus dataset (deterministic): synthetic physics clips + real SFW video clips
# =====================================================================================
def rng_for(kind, domain, i):
    return np.random.default_rng([SEED, KIND_CODE[kind], DOM_CODE[domain], int(i)])


def _rand_color(rng):
    h = rng.uniform(0, 1)
    r, g, b = colorsys.hsv_to_rgb(h, 1.0, 1.0)
    return (int(r * 255), int(g * 255), int(b * 255))


def _draw(img, mask, cx, cy, r, shape, color):
    import cv2

    cx, cy = float(cx), float(cy)
    if shape == "circle":
        c = (int(round(cx)), int(round(cy)))
        cv2.circle(img, c, int(round(r)), color, -1)
        cv2.circle(mask, c, int(round(r)), 255, -1)
        return
    if shape == "square":
        pts = [(cx + 1.25 * r * math.cos(math.pi / 4 + k * math.pi / 2),
                cy + 1.25 * r * math.sin(math.pi / 4 + k * math.pi / 2)) for k in range(4)]
    else:  # triangle
        pts = [(cx + 1.3 * r * math.cos(-math.pi / 2 + k * 2 * math.pi / 3),
                cy + 1.3 * r * math.sin(-math.pi / 2 + k * 2 * math.pi / 3)) for k in range(3)]
    pts = np.round(np.array(pts)).astype(np.int32)
    cv2.fillPoly(img, [pts], color)
    cv2.fillPoly(mask, [pts], 255)


def _shape(rng):
    return str(rng.choice(["circle", "square", "triangle"]))


# each trajectory returns a list (len T) of list-of-objects (cx, cy, r, shape, color) and optional lines
def traj_damped_bounce(rng):
    r = rng.uniform(13, 20); shape = _shape(rng); col = _rand_color(rng)
    x0 = rng.uniform(70, 186); vx = rng.uniform(-4, 4)
    h0 = rng.uniform(110, 150); t1 = rng.uniform(4.5, 5.5); g = 2 * h0 / t1 ** 2
    e = rng.uniform(0.55, 0.68); yf = 236 - r
    y = yf - h0; vy = 0.0; nsub = 20; dt = 1.0 / nsub
    frames = []
    for t in range(T):
        frames.append(dict(objs=[(x0 + vx * t, y, r, shape, col)], lines=[]))
        for _ in range(nsub):
            vy += g * dt; y += vy * dt
            if y >= yf:
                y = yf - (y - yf); vy = -e * vy
    return frames


def traj_friction_slide(rng):
    r = rng.uniform(13, 20); shape = _shape(rng); col = _rand_color(rng)
    th = rng.uniform(0, 2 * math.pi); d = np.array([math.cos(th), math.sin(th)])
    v0 = rng.uniform(16, 22); Ts = rng.uniform(10, 12)
    D = v0 * Ts / 2
    c = np.array([128, 128]) + rng.uniform(-20, 20, 2)
    p0 = c - d * D / 2
    frames = []
    for t in range(T):
        tt = min(t, Ts)
        s = v0 * (tt - tt * tt / (2 * Ts))
        p = p0 + d * s
        frames.append(dict(objs=[(p[0], p[1], r, shape, col)], lines=[]))
    return frames


def traj_damped_pendulum(rng):
    r = rng.uniform(13, 18); shape = _shape(rng); col = _rand_color(rng)
    px = rng.uniform(110, 146); py = rng.uniform(30, 50); L = rng.uniform(100, 130)
    th0 = rng.choice([-1, 1]) * rng.uniform(0.7, 1.0); P = rng.uniform(10, 14); gam = rng.uniform(0.10, 0.16)
    frames = []
    for t in range(T):
        th = th0 * math.exp(-gam * t) * math.cos(2 * math.pi * t / P)
        bx, by = px + L * math.sin(th), py + L * math.cos(th)
        frames.append(dict(objs=[(bx, by, r, shape, col)], lines=[((px, py), (bx, by))]))
    return frames


def traj_collide_stick(rng):
    r1, r2 = rng.uniform(12, 20), rng.uniform(12, 20)
    s1, s2 = _shape(rng), _shape(rng)
    c1, c2 = _rand_color(rng), _rand_color(rng)
    m1, m2 = r1 ** 2, r2 ** 2
    v1, v2 = rng.uniform(9, 12), rng.uniform(9, 12)  # approach speeds (px/frame)
    tc = rng.uniform(5, 7); m = 128.0; b = 128 + rng.uniform(-30, 30)
    u = (m1 * v1 - m2 * v2) / (m1 + m2)  # common post-collision velocity (inelastic)
    horiz = bool(rng.integers(0, 2)); flip = bool(rng.integers(0, 2))
    frames = []
    for t in range(T):
        if t <= tc:
            a1 = m - r1 - v1 * (tc - t); a2 = m + r2 + v2 * (tc - t)
        else:
            a1 = m - r1 + u * (t - tc); a2 = m + r2 + u * (t - tc)
        objs = []
        for a, r, sh, c in ((a1, r1, s1, c1), (a2, r2, s2, c2)):
            aa = 256 - a if flip else a
            objs.append((aa, b, r, sh, c) if horiz else (b, aa, r, sh, c))
        frames.append(dict(objs=objs, lines=[]))
    return frames


def traj_uniform_orbit(rng):
    r = rng.uniform(12, 18); shape = _shape(rng); col = _rand_color(rng)
    c = np.array([128, 128]) + rng.uniform(-25, 25, 2); R = rng.uniform(45, 75)
    w = rng.choice([-1, 1]) * 2 * math.pi / rng.uniform(14, 20); ph = rng.uniform(0, 2 * math.pi)
    return [dict(objs=[(c[0] + R * math.cos(ph + w * t), c[1] + R * math.sin(ph + w * t), r, shape, col)], lines=[])
            for t in range(T)]


def traj_elastic_pingpong(rng):
    r = rng.uniform(12, 18); shape = _shape(rng); col = _rand_color(rng)
    lo, hi = r + 4, 256 - r - 4
    for _ in range(200):
        th = rng.uniform(0, 2 * math.pi); s = rng.uniform(10, 14)
        p = rng.uniform(lo, hi, 2); v = s * np.array([math.cos(th), math.sin(th)])
        pts = []; bounces = 0
        for t in range(T):
            pts.append(p.copy())
            p = p + v
            for ax in (0, 1):
                if p[ax] < lo: p[ax] = 2 * lo - p[ax]; v[ax] = -v[ax]; bounces += 1
                if p[ax] > hi: p[ax] = 2 * hi - p[ax]; v[ax] = -v[ax]; bounces += 1
        if bounces >= 1:
            break
    return [dict(objs=[(q[0], q[1], r, shape, col)], lines=[]) for q in pts]


def traj_sinusoid(rng):
    r = rng.uniform(12, 18); shape = _shape(rng); col = _rand_color(rng)
    al = rng.uniform(0, math.pi); A = rng.uniform(50, 80); P = rng.uniform(9, 13); ph = rng.uniform(0, 2 * math.pi)
    c = np.array([128, 128]) + rng.uniform(-30, 30, 2); d = np.array([math.cos(al), math.sin(al)])
    out = []
    for t in range(T):
        p = c + d * A * math.sin(2 * math.pi * t / P + ph)
        out.append(dict(objs=[(p[0], p[1], r, shape, col)], lines=[]))
    return out


def traj_const_velocity(rng):
    r = rng.uniform(12, 18); shape = _shape(rng); col = _rand_color(rng)
    th = rng.uniform(0, 2 * math.pi); s = rng.uniform(7, 10)
    c = np.array([128, 128]) + rng.uniform(-28, 28, 2); d = np.array([math.cos(th), math.sin(th)])
    return [dict(objs=[(*(c + d * s * (t - 7.5)), r, shape, col)], lines=[]) for t in range(T)]


TRAJ = [traj_damped_bounce, traj_friction_slide, traj_damped_pendulum, traj_collide_stick,
        traj_uniform_orbit, traj_elastic_pingpong, traj_sinusoid, traj_const_velocity]


def render_synth_clip(class_idx, seed_idx):
    """Return (clean composite uint8 (T,H,W,3), foreground mask bool (T,H,W))."""
    import cv2

    rng = np.random.default_rng([SEED, 1000 + class_idx, seed_idx])
    frames = TRAJ[class_idx](rng)
    g = int(rng.integers(40, 80))
    yy = np.linspace(-10, 10, H, dtype=np.float32)[:, None, None]
    bg = np.clip(g + yy + np.zeros((H, W, 3), np.float32), 0, 255).astype(np.uint8)
    out = np.empty((T, H, W, 3), np.uint8)
    masks = np.empty((T, H, W), bool)
    for t, fr in enumerate(frames):
        img = bg.copy(); m = np.zeros((H, W), np.uint8)
        for (p0, p1) in fr["lines"]:
            cv2.line(img, (int(round(p0[0])), int(round(p0[1]))), (int(round(p1[0])), int(round(p1[1]))), (220, 220, 220), 2)
            cv2.line(m, (int(round(p0[0])), int(round(p0[1]))), (int(round(p1[0])), int(round(p1[1]))), 255, 2)
        for (cx, cy, r, shape, col) in fr["objs"]:
            _draw(img, m, cx, cy, r, shape, col)
        out[t] = img; masks[t] = m > 0
    return out, masks, bg


def texture_field(rng):
    import cv2

    base = rng.standard_normal((H, W, 3)).astype(np.float32)
    base = cv2.GaussianBlur(base, (0, 0), sigmaX=3.0)
    base = (base - base.mean()) / (base.std() + 1e-6)
    base = np.clip(128 + 60 * base, 0, 255)
    dx, dy = 0, 0
    while dx == 0 and dy == 0:
        dx, dy = (int(v) for v in rng.integers(-3, 4, 2))
    return np.stack([np.roll(base, (dy * t, dx * t), (0, 1)) for t in range(T)]).astype(np.uint8)


def tv_static(rng):
    return rng.integers(0, 256, size=(T, H, W, 3), dtype=np.uint8)


def jpeg_roundtrip(frames, quality=10):
    import cv2

    out = np.empty_like(frames)
    for t in range(len(frames)):
        ok, buf = cv2.imencode(".jpg", frames[t][..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, quality])
        out[t] = cv2.imdecode(buf, cv2.IMREAD_COLOR)[..., ::-1]
    return out


def gaussian_noise(frames, rng, sigma=25.0):
    n = rng.standard_normal(frames.shape).astype(np.float32) * sigma
    return np.clip(frames.astype(np.float32) + n, 0, 255).astype(np.uint8)


def alpha_blend(frames, other, a=0.4):
    return np.clip((1 - a) * frames.astype(np.float32) + a * other.astype(np.float32), 0, 255).astype(np.uint8)


def make_variant(cond, domain, i, ds):
    """Deterministically render condition `cond` of base clip i. Returns uint8 (T,H,W,3)."""
    clean = ds[f"{domain}_clean"][i]
    if cond == "clean":
        return clean
    rng = rng_for(cond if cond in KIND_CODE else "clean", domain, i)
    if cond in ("static", "texture"):
        bgn = tv_static(rng) if cond == "static" else texture_field(rng)
        if domain == "synth":
            return np.where(ds["synth_mask"][i][..., None], clean, bgn)
        return alpha_blend(clean, bgn, 0.4)
    if cond == "noise":
        return gaussian_noise(clean, rng)
    if cond == "jpeg":
        return jpeg_roundtrip(clean, 10)
    if cond == "rev":
        return time_reverse(clean).copy()
    if cond == "shuf":
        while True:
            p = rng.permutation(T)
            if not np.array_equal(p, np.arange(T)) and not np.array_equal(p, np.arange(T)[::-1]):
                break
        return clean[p]
    if cond.startswith("occ"):
        frac = int(cond[3:]) / 100.0
        perm = rng_for("occ_perm", domain, i).permutation(64)
        m = occlusion_block_mask(perm, frac)
        out = clean.copy(); out[:, m] = 128
        return out
    raise ValueError(cond)


def _read_video_square(path, size=H):
    import cv2

    cap = cv2.VideoCapture(str(path))
    fps = cap.get(cv2.CAP_PROP_FPS)
    frames = []
    while True:
        ok, f = cap.read()
        if not ok:
            break
        h, w = f.shape[:2]; s = min(h, w); y0, x0 = (h - s) // 2, (w - s) // 2
        f = cv2.resize(f[y0:y0 + s, x0:x0 + s], (size, size), interpolation=cv2.INTER_AREA)
        frames.append(f[..., ::-1])
    cap.release()
    return np.stack(frames), fps


def extract_real_clips(n_per_video, strides=(2, 1), cut_thresh=25.0, motion_min=0.3, distinct_min=4.0, min_per_video=8):
    """Non-overlapping 16-frame windows, evenly spread over each video, subject to three quality gates:
      1. no hard cut inside the window (max consecutive-frame mean-abs-diff on 64x64 gray <= cut_thresh)
      2. non-static: mean consecutive-frame diff >= motion_min (else forward == reversed and the clip carries no dynamics)
      3. distinct: mean-frame mean-abs-diff to every already-selected clip >= distinct_min (the dewey reel holds many
         pixel-identical static slides; a first run without gates 2-3 contained 14/48 static + duplicate windows).
    Tries strides in order and keeps the first that yields >= n_per_video clips per video, else the best available
    (>= min_per_video)."""
    import cv2

    clips, meta = [], []
    shortfall = 0  # the dewey reel is mostly static slides; the intro video makes up the difference
    for vname, path in VIDEOS.items():
        target = n_per_video + shortfall
        frames, fps = _read_video_square(path)
        small = np.stack([cv2.resize(cv2.cvtColor(f, cv2.COLOR_RGB2GRAY), (64, 64), interpolation=cv2.INTER_AREA)
                          for f in frames]).astype(np.float32)
        best = None
        for stride in strides:
            span = T * stride
            starts = np.arange(0, len(frames) - span + 1, span)  # non-overlapping grid
            valid, n_cut, n_static = [], 0, 0
            for s0 in starts:
                idx = s0 + stride * np.arange(T)
                d = np.abs(np.diff(small[idx], axis=0)).mean(axis=(1, 2))
                if d.max() > cut_thresh:
                    n_cut += 1
                elif d.mean() < motion_min:
                    n_static += 1
                else:
                    valid.append((int(s0), float(d.mean())))
            order = [int(round(v)) for v in np.linspace(0, len(valid) - 1, max(len(valid), 1))] if valid else []
            spread = list(dict.fromkeys(
                [int(round(v)) for v in np.linspace(0, len(valid) - 1, target)] + list(range(len(valid)))))
            got, means = [], []
            for k in spread:
                s0, mo = valid[k]
                idx = s0 + stride * np.arange(T)
                mf = small[idx].mean(0)
                if all(np.abs(mf - m2).mean() >= distinct_min for m2 in means):
                    got.append((s0, mo)); means.append(mf)
                if len(got) == target:
                    break
            log(f"  {vname}: stride={stride} windows={len(starts)} cut={n_cut} static={n_static} valid={len(valid)} selected={len(got)}")
            if best is None or len(got) > len(best[0]):
                best = (got, stride, len(starts), n_cut, n_static)
            if len(got) >= target:
                break
        got, chosen_stride, nwin, ncut, nstat = best
        shortfall += max(0, n_per_video - len(got))
        if len(got) < min_per_video:
            raise RuntimeError(f"only {len(got)} usable windows in {vname}")
        for s0, mo in sorted(got):
            idx = s0 + chosen_stride * np.arange(T)
            clips.append(frames[idx])
            meta.append(dict(video=vname, start_frame=int(s0), stride=int(chosen_stride), fps=float(fps),
                             t_start_s=float(s0 / fps), span_s=float(T * chosen_stride / fps), motion=mo,
                             windows_total=int(nwin), cut_rejected=int(ncut), static_rejected=int(nstat)))
    return np.stack(clips), meta


def build_dataset(data_dir, n_inst, n_real_per_video, manifest_path):
    data_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    n_cls = len(CLASSES)
    sc, sm, smeta, labels = [], [], [], []
    for c in range(n_cls):
        for k in range(n_inst):
            clip, mask, _ = render_synth_clip(c, k)
            sc.append(clip); sm.append(mask); labels.append(c)
            smeta.append(dict(cls=CLASSES[c], inst=k, seed=[SEED, 1000 + c, k]))
    ds = dict(synth_clean=np.stack(sc), synth_mask=np.stack(sm), synth_label=np.array(labels), synth_meta=smeta)
    log(f"synthetic clips: {ds['synth_clean'].shape} in {time.time() - t0:.1f}s")
    real, rmeta = extract_real_clips(n_real_per_video)
    ds["real_clean"] = real; ds["real_meta"] = rmeta
    log(f"real clips: {real.shape}")
    # write to disk (git-ignored) + manifest (committed)
    np.save(data_dir / "synth_clean.npy", ds["synth_clean"])
    np.save(data_dir / "synth_mask.npy", ds["synth_mask"])
    np.save(data_dir / "real_clean.npy", ds["real_clean"])
    manifest = {
        "seed": SEED, "frames_per_clip": T, "resolution": [H, W], "classes": CLASSES,
        "arrow_classes": CLASSES[:N_ARROW_CLASSES], "symmetric_control_classes": CLASSES[N_ARROW_CLASSES:],
        "n_synth": len(sc), "n_real": len(real), "instances_per_class": n_inst,
        "nuisance_spec": NUISANCE_SPEC, "videos": {k: str(v) for k, v in VIDEOS.items()},
        "sha256": {n: hashlib.sha256(np.ascontiguousarray(ds[n]).tobytes()).hexdigest()
                   for n in ("synth_clean", "synth_mask", "real_clean")},
        "synth_meta": smeta, "real_meta": rmeta,
    }
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=1))
    return ds


# =====================================================================================
# 3. Real pretrained encoders + feature extraction
# =====================================================================================
N_TOK = {"vjepa2": (T // 2) * 16 * 16, "ijepa": T * 256, "dinov2": T * 256, "clip": T * 196}
N_TOK_KEEP = 64  # sampled patch tokens per clip, for token-level RankMe / anisotropy


def load_revisions():
    p = HERE / "results" / "model_revisions.json"
    return json.loads(p.read_text())


class Encoders:
    def __init__(self, names, dtype="fp32", device="cuda"):
        import torch
        from transformers import CLIPVisionModel, Dinov2Model, IJepaModel, VJEPA2Model

        self.torch = torch
        self.device = device
        self.dtype = {"fp32": torch.float32, "bf16": torch.bfloat16, "fp16": torch.float16}[dtype]
        rev = load_revisions()
        cls = {"vjepa2": VJEPA2Model, "ijepa": IJepaModel, "dinov2": Dinov2Model, "clip": CLIPVisionModel}
        self.models, self.res, self.mean, self.std, self.sha = {}, {}, {}, {}, {}
        for n in names:
            info = rev[REPOS[n]]
            path = info["path"]
            self.sha[n] = info["sha"]
            m = cls[n].from_pretrained(path, torch_dtype=self.dtype).to(device).eval()
            self.models[n] = m
            pc = json.loads(next(Path(path).glob("*preprocessor_config.json")).read_text())
            self.mean[n] = torch.tensor(pc["image_mean"], device=device).view(1, 3, 1, 1)
            self.std[n] = torch.tensor(pc["image_std"], device=device).view(1, 3, 1, 1)
            self.res[n] = 256 if n == "vjepa2" else 224
            nparam = sum(p.numel() for p in m.parameters()) / 1e6
            log(f"loaded {n} ({REPOS[n]}@{info['sha'][:8]}) params={nparam:.0f}M res={self.res[n]} "
                f"mean={pc['image_mean']} std={pc['image_std']}")

    def embed(self, name, clips_u8, tok_idx=None):
        """clips_u8: (B,T,H,W,3) uint8. Returns dict of float64/float16 numpy arrays."""
        torch = self.torch
        F = torch.nn.functional
        m = self.models[name]
        res = self.res[name]
        with torch.inference_mode():
            x = torch.from_numpy(np.ascontiguousarray(clips_u8)).to(self.device)
            B = x.shape[0]
            x = x.permute(0, 1, 4, 2, 3).reshape(B * T, 3, H, W).float() / 255.0
            if res != H:
                x = F.interpolate(x, size=(res, res), mode="bilinear", antialias=True, align_corners=False)
            x = ((x - self.mean[name]) / self.std[name]).to(self.dtype)
            out = {}
            if name == "vjepa2":
                x = x.view(B, T, 3, res, res)
                h = m(pixel_values_videos=x, skip_predictor=True).last_hidden_state.float()  # (B, N, D)
                N = h.shape[1]
                assert N == N_TOK["vjepa2"], N
                out["clip"] = h.double().mean(1).cpu().numpy()
                # tokens are time-major (tubelet index slowest): first half of tokens = first 8 frames
                out["seq2"] = torch.cat([h[:, : N // 2].double().mean(1), h[:, N // 2:].double().mean(1)], -1).cpu().numpy()
                tokens = h
            else:
                o = m(pixel_values=x)
                hs = o.last_hidden_state.float()
                patches = hs if name == "ijepa" else hs[:, 1:]
                fe = patches.double().mean(1).view(B, T, -1)  # per-frame mean patch token
                out["clip"] = fe.mean(1).cpu().numpy()
                out["seq2"] = torch.cat([fe[:, : T // 2].mean(1), fe[:, T // 2:].mean(1)], -1).cpu().numpy()
                if name == "dinov2":
                    out["alt"] = hs[:, 0].double().view(B, T, -1).mean(1).cpu().numpy()  # CLS
                if name == "clip":
                    out["alt"] = o.pooler_output.float().double().view(B, T, -1).mean(1).cpu().numpy()  # post-LN CLS
                tokens = patches.reshape(B, T * patches.shape[1], -1)
            if tok_idx is not None:
                ti = torch.from_numpy(tok_idx).to(self.device)
                g = torch.gather(tokens, 1, ti[:, :, None].expand(-1, -1, tokens.shape[-1]))
                out["tok"] = g.half().cpu().numpy()
        return out


class GpuSampler(threading.Thread):
    """Samples nvidia-smi once every 10 s (best effort; Workstation-a reports some fields as N/A)."""

    def __init__(self):
        super().__init__(daemon=True)
        self.samples, self._stop_evt = [], threading.Event()

    def run(self):
        while not self._stop_evt.is_set():
            try:
                r = subprocess.run(["nvidia-smi", "--query-gpu=utilization.gpu,power.draw,temperature.gpu,clocks.sm",
                                    "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=8)
                vals = [v.strip() for v in r.stdout.strip().split(",")]
                self.samples.append(vals)
            except Exception:
                pass
            self._stop_evt.wait(10)

    def stop(self):
        self._stop_evt.set()

    def summary(self):
        cols = ["util_pct", "power_w", "temp_c", "sm_clock_mhz"]
        res = {"n_samples": len(self.samples)}
        for j, c in enumerate(cols):
            v = []
            for s in self.samples:
                try:
                    v.append(float(s[j]))
                except Exception:
                    pass
            res[c] = {"mean": float(np.mean(v)), "max": float(np.max(v)), "min": float(np.min(v))} if v else "N/A"
        return res


def shm_free_gb():
    return shutil.disk_usage("/dev/shm").free / 1e9


def hardware_info():
    import torch

    d = {"python": sys.version.split()[0], "platform": platform.platform(), "torch": torch.__version__,
         "cuda_available": bool(torch.cuda.is_available()), "numpy": np.__version__}
    try:
        import transformers, sklearn, scipy
        d.update(transformers=transformers.__version__, sklearn=sklearn.__version__, scipy=scipy.__version__)
    except Exception:
        pass
    if torch.cuda.is_available():
        p = torch.cuda.get_device_properties(0)
        d.update(gpu_name=p.name, gpu_total_memory_gb=round(p.total_memory / 1e9, 2),
                 gpu_capability=list(torch.cuda.get_device_capability(0)), cuda_runtime=torch.version.cuda)
    try:
        d["nvidia_smi_head"] = subprocess.run(["nvidia-smi"], capture_output=True, text=True, timeout=8).stdout.splitlines()[:4]
    except Exception:
        pass
    return d


def extract_features(ds, names, dtype, batch, n_tok_keep, cache_path, domains_n, domains=("synth", "real"), base_feats=None):
    """For each model (loaded one at a time: Workstation-a's 128 GB unified memory is shared with other services),
    render every condition of every clip deterministically and embed it. Returns flat dict of arrays."""
    import torch

    feats, sha, per_model_time = dict(base_feats or {}), {}, {}
    tok_conds = {"clean", "occ25", "occ50", "occ75"}
    t0 = time.time()
    peak = 0.0
    for name in names:
        enc = Encoders([name], dtype)
        sha[name] = enc.sha[name]
        per_model_time[name] = 0.0
        for domain in domains:
            n = domains_n[domain]
            for cond in CONDS:
                store = {}
                for s in range(0, n, batch):
                    ids = list(range(s, min(s + batch, n)))
                    clips = np.stack([make_variant(cond, domain, i, ds) for i in ids])
                    ti = None
                    if cond in tok_conds:
                        ti = np.stack([np.sort(np.random.default_rng([SEED, KIND_CODE["tok"], DOM_CODE[domain], i, MODEL_ORDER.index(name)])
                                               .choice(N_TOK[name], n_tok_keep, replace=False)) for i in ids])
                    t1 = time.time()
                    o = enc.embed(name, clips, ti)
                    torch.cuda.synchronize()
                    per_model_time[name] += time.time() - t1
                    for k, v in o.items():
                        store.setdefault(k, []).append(v)
                for k, v in store.items():
                    feats[f"{name}|{domain}|{cond}|{k}"] = np.concatenate(v)
            log(f"  {name}: {domain} done  gpu_s={per_model_time[name]:.0f}  elapsed={time.time() - t0:.0f}s")
        peak = max(peak, torch.cuda.max_memory_allocated() / 1e9)
        del enc
        torch.cuda.empty_cache()
    meta = {"model_sha": sha, "dtype": dtype, "gpu_time_s": per_model_time,
            "extract_wall_s": time.time() - t0, "gpu_peak_mem_gb": float(peak)}
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    np.savez(cache_path, **feats)
    (cache_path.parent / (cache_path.stem + "_meta.json")).write_text(json.dumps(meta, indent=1))
    return feats, meta


def precision_audit(ds, n=4):
    """Numerical audit on V-JEPA 2: how much do fwd/rev divergences move with arithmetic precision?"""
    import torch

    clips = np.ascontiguousarray(ds["synth_clean"][[i * (len(ds["synth_clean"]) // n) for i in range(n)]])
    rev = np.ascontiguousarray(clips[:, ::-1])
    out = {"n_clips": n, "model": "vjepa2"}
    feats = {}
    for tag, dt, tf in (("fp32_strict", "fp32", False), ("fp32_tf32", "fp32", True), ("bf16", "bf16", False)):
        torch.backends.cuda.matmul.allow_tf32 = tf; torch.backends.cudnn.allow_tf32 = tf
        enc = Encoders(["vjepa2"], dt)
        f = enc.embed("vjepa2", clips)["clip"]; r = enc.embed("vjepa2", rev)["clip"]
        f1 = np.concatenate([enc.embed("vjepa2", clips[i:i + 1])["clip"] for i in range(n)])
        feats[tag] = (f, r)
        out[tag] = {"div_rev_per_clip": cosine_divergence(f, r).tolist(),
                    "batch_size_noise_floor_1mcos_max": float(cosine_divergence(f, f1).max())}
        del enc; torch.cuda.empty_cache()
    torch.backends.cuda.matmul.allow_tf32 = False; torch.backends.cudnn.allow_tf32 = False
    ref = feats["fp32_strict"]
    for tag in ("fp32_tf32", "bf16"):
        out[tag]["1mcos_vs_fp32_fwd_max"] = float(cosine_divergence(feats[tag][0], ref[0]).max())
        out[tag]["1mcos_vs_fp32_rev_max"] = float(cosine_divergence(feats[tag][1], ref[1]).max())
    return out


# =====================================================================================
# 4. Experiments
# =====================================================================================
ABLATION = {"dinov2_cls": ("dinov2", "alt"), "clip_pooled": ("clip", "alt")}


def getter(feats, mname):
    model, kind = ABLATION.get(mname, (mname, "clip"))
    return lambda dom, cond, kind=kind: feats[f"{model}|{dom}|{cond}|{kind}"]


def _pair_mask(labels):
    return labels[:, None] != labels[None, :]


def clutter_probe(Zc, Zv, y, n_splits, mode, kind, seed=SEED):
    """Stratified k-fold over base clips. mode='clean': train on clean clips only; 'aug': clean + all clutter
    variants of the training clips. Each base clip is tested exactly once per variant."""
    from sklearn.model_selection import StratifiedKFold

    skf = StratifiedKFold(n_splits, shuffle=True, random_state=seed)
    names = ["clean"] + list(Zv)
    allZ = {"clean": Zc, **Zv}
    correct = {k: np.zeros(len(y)) for k in names}
    for tr, te in skf.split(Zc, y):
        if mode == "clean":
            Xtr, ytr = Zc[tr], y[tr]
        else:
            Xtr = np.concatenate([Zc[tr]] + [Zv[k][tr] for k in Zv]); ytr = np.tile(y[tr], 1 + len(Zv))
        if kind == "linear":
            mdl = linear_probe_fit(Xtr, ytr)
            pred = lambda Z, mdl=mdl: linear_probe_predict(mdl, Z)
        else:
            pred = lambda Z, Xtr=Xtr, ytr=ytr: knn_predict(Xtr, ytr, Z)
        for k in names:
            correct[k][te] = (pred(allZ[k][te]) == y[te])
    return correct


def exp1_model(get, labels, n_boot, n_splits):
    out = {}
    # ---------------- synthetic: semantic = motion class -----------------
    Zc = l2n(get("synth", "clean")); Zv = {k: l2n(get("synth", k)) for k in NUIS}
    n = len(labels)
    Dm = 1 - Zc @ Zc.T
    diff = _pair_mask(labels); same = ~diff
    dn = {k: 1 - np.sum(Zc * Zv[k], 1) for k in NUIS}

    def stat(idx):
        dup = idx[:, None] == idx[None, :]
        sub = Dm[np.ix_(idx, idx)]
        d_sem = sub[diff[np.ix_(idx, idx)]].mean()
        d_within = sub[same[np.ix_(idx, idx)] & ~dup].mean()
        r = {"d_semantic": d_sem, "d_within_class": d_within}
        dn_mean = []
        for k in NUIS:
            v = dn[k][idx].mean(); r[f"d_nuisance_{k}"] = v; r[f"snr_{k}"] = snr(d_sem, v); dn_mean.append(v)
        r["d_nuisance_mean"] = float(np.mean(dn_mean)); r["snr_mean"] = snr(d_sem, r["d_nuisance_mean"])
        r["snr_worst"] = min(r[f"snr_{k}"] for k in NUIS)
        return r

    out["synth"] = {"n_clips": n, "n_classes": int(labels.max() + 1), "chance": 1.0 / (labels.max() + 1),
                    "distance": bootstrap_dict(stat, n, n_boot)}
    probes = {}
    for mode in ("clean", "aug"):
        for kind in ("knn", "linear"):
            corr = clutter_probe(Zc, Zv, labels, n_splits, mode, kind)
            probes[f"{kind}_train_{mode}"] = {k: bootstrap_ci(v, n_boot) for k, v in corr.items()}
    out["synth"]["probe_accuracy"] = probes
    # ---------------- real: semantic = distinct clip -----------------
    Rc = l2n(get("real", "clean")); Rv = {k: l2n(get("real", k)) for k in NUIS}
    m = len(Rc)
    Dr = 1 - Rc @ Rc.T
    rn = {k: 1 - np.sum(Rc * Rv[k], 1) for k in NUIS}

    def rstat(idx):
        dup = idx[:, None] == idx[None, :]
        sub = Dr[np.ix_(idx, idx)]
        d_sem = sub[~dup].mean()
        r = {"d_semantic": d_sem}
        dn_mean = []
        for k in NUIS:
            v = rn[k][idx].mean(); r[f"d_nuisance_{k}"] = v; r[f"snr_{k}"] = snr(d_sem, v); dn_mean.append(v)
        r["d_nuisance_mean"] = float(np.mean(dn_mean)); r["snr_mean"] = snr(d_sem, r["d_nuisance_mean"])
        r["snr_worst"] = min(r[f"snr_{k}"] for k in NUIS)
        return r

    out["real"] = {"n_clips": m, "distance": bootstrap_dict(rstat, m, n_boot)}
    ret = {}
    for k in NUIS:
        S = Rv[k] @ Rc.T
        ret[k] = bootstrap_ci((S.argmax(1) == np.arange(m)).astype(float), n_boot)
    out["real"]["instance_retrieval_top1_clutter_query_vs_clean_gallery"] = ret
    out["real"]["retrieval_chance"] = 1.0 / m
    return out


def _oof_scores(X, y, groups, n_splits=5):
    from sklearn.model_selection import GroupKFold

    s = np.zeros(len(y))
    for tr, te in GroupKFold(n_splits=n_splits).split(X, y, groups):
        mdl = linear_probe_fit(X[tr], y[tr])
        s[te] = mdl.decision(X[te])
    return s


def _arrow_auc(Zf, Zo, n_boot):
    """Probe forward(0) vs other(1); returns unpaired AUC and paired accuracy with bootstrap CIs."""
    n = len(Zf)
    X = np.concatenate([Zf, Zo]); y = np.r_[np.zeros(n), np.ones(n)]; g = np.r_[np.arange(n), np.arange(n)]
    s = _oof_scores(X, y, g, n_splits=min(5, n))
    sf, so = s[:n], s[n:]

    def stat(idx):
        yy = np.r_[np.zeros(len(idx)), np.ones(len(idx))]
        ss = np.r_[sf[idx], so[idx]]
        paired = np.mean((so[idx] > sf[idx]) + 0.5 * (so[idx] == sf[idx]))
        return {"auc": auc_score(yy, ss), "paired_acc": paired}

    return bootstrap_dict(stat, n, n_boot)


def exp2_model(get, get_seq, labels, n_boot):
    subsets = {
        "synth_arrow_classes": ("synth", np.where(labels < N_ARROW_CLASSES)[0]),
        "synth_symmetric_control": ("synth", np.where(labels >= N_ARROW_CLASSES)[0]),
        "real": ("real", None),
    }
    out = {}
    for name, (dom, sel) in subsets.items():
        f, r, s = get(dom, "clean"), get(dom, "rev"), get(dom, "shuf")
        fs, rs, ss_ = get_seq(dom, "clean"), get_seq(dom, "rev"), get_seq(dom, "shuf")
        if sel is not None:
            f, r, s, fs, rs, ss_ = f[sel], r[sel], s[sel], fs[sel], rs[sel], ss_[sel]
        n = len(f)
        d_rev = cosine_divergence(f, r); d_shuf = cosine_divergence(f, s)
        Fn = l2n(f); Dm = 1 - Fn @ Fn.T

        def stat(idx):
            dup = idx[:, None] == idx[None, :]
            d_sem = Dm[np.ix_(idx, idx)][~dup].mean()
            return {"div_rev": d_rev[idx].mean(), "div_shuf": d_shuf[idx].mean(), "d_semantic_ref": d_sem,
                    "div_rev_over_dsem": d_rev[idx].mean() / d_sem, "div_shuf_over_dsem": d_shuf[idx].mean() / d_sem}

        o = {"n_clips": n, "divergence": bootstrap_dict(stat, n, n_boot)}
        o["max_abs_cos_deviation_rev"] = float(np.abs(d_rev).max())
        o["probe_clip_pooled"] = {"fwd_vs_rev": _arrow_auc(f, r, n_boot), "fwd_vs_shuf": _arrow_auc(f, s, n_boot)}
        o["probe_half_pooled"] = {"fwd_vs_rev": _arrow_auc(fs, rs, n_boot), "fwd_vs_shuf": _arrow_auc(fs, ss_, n_boot)}
        out[name] = o
    return out


def _sv_from_gram(G):
    ev = np.linalg.eigvalsh(G)
    return np.sqrt(np.clip(ev, 0, None))


def token_boot(tok, n_boot, seed=SEED, chunk=50):
    """Token-level RankMe (uncentered; half-sample interval) and off-diagonal cosine (bootstrap), via per-clip
    D x D Gram matrices on the GPU."""
    import torch

    n, m, D = tok.shape
    X = torch.from_numpy(tok.astype(np.float32)).cuda()
    G = torch.einsum("nmd,nme->nde", X, X).reshape(n, D * D)
    U = X / X.norm(dim=-1, keepdim=True).clamp_min(1e-12)
    sc = U.sum(1)  # (n, D)
    hidx = half_indices(n, n_boot, seed)
    W = np.zeros((n_boot + 1, n), np.float32)
    W[0] = 1.0  # row 0: full sample
    for b, ix in enumerate(hidx):
        W[b + 1, ix] = 1.0

    def run(Wb):
        Wb = torch.from_numpy(Wb).cuda()
        ev = torch.linalg.eigvalsh((Wb @ G).reshape(len(Wb), D, D)).double().clamp_min(0)
        sv = ev.sqrt(); p = sv / sv.sum(-1, keepdim=True) + 1e-12
        return torch.exp(-(p * p.log()).sum(-1)).cpu().numpy()

    rk = np.concatenate([run(W[s0:s0 + chunk]) for s0 in range(0, len(W), chunk)])
    # off-diagonal cosine over all token pairs: ordinary bootstrap over clips (cheap, no eigendecomposition)
    scn = sc.double().cpu().numpy()
    bidx = boot_indices(n, n_boot, seed)
    Wb = np.stack([np.bincount(b, minlength=n) for b in bidx]).astype(np.float64)
    Sb = Wb @ scn; Nb = m * Wb.sum(1)
    od_boot = ((Sb * Sb).sum(1) - Nb) / (Nb * (Nb - 1))
    S1 = scn.sum(0); N1 = m * n
    od_point = (S1 @ S1 - N1) / (N1 * (N1 - 1))
    del X, G, U, sc
    torch.cuda.empty_cache()
    return {"rankme_token": summarize_half(rk[0], rk[1:], n // 2), "offdiag_cos_token": summarize(od_point, od_boot, "percentile")}


def exp3_model(get, gettok, labels, n_boot, use_gpu=True):
    n_s = len(labels)
    conds = {0: "clean", 25: "occ25", 50: "occ50", 75: "occ75"}
    Z = {L: np.concatenate([get("synth", c), get("real", c)]) for L, c in conds.items()}
    n = len(Z[0])
    Zc = l2n(Z[0])
    Sc = Zc @ Zc.T; np.fill_diagonal(Sc, -np.inf)
    nn_clean = Sc.argmax(1)
    synth_only = Sc[:n_s, :n_s]
    out = {}
    for L in OCC_LEVELS:
        ZL = Z[L]; UL = l2n(ZL)
        Gram = ZL @ ZL.T
        Cfull = UL @ UL.T

        def stat(idx):
            r = {}
            C = Cfull[np.ix_(idx, idx)]
            mask = ~(idx[:, None] == idx[None, :])
            r["offdiag_cos_clip"] = C[mask].mean()
            return r

        o = {"occlusion_pct": L, "n_clips": n}
        o["clip_level"] = bootstrap_dict(stat, n, n_boot)
        Hn = np.eye(n // 2) - 1.0 / (n // 2)
        full_raw = rankme_from_singular_values(_sv_from_gram(Gram))
        Hf = np.eye(n) - 1.0 / n
        full_cen = rankme_from_singular_values(_sv_from_gram(Hf @ Gram @ Hf))
        sub_raw, sub_cen = [], []
        for ix in half_indices(n, n_boot):
            Gs = Gram[np.ix_(ix, ix)]
            sub_raw.append(rankme_from_singular_values(_sv_from_gram(Gs)))
            sub_cen.append(rankme_from_singular_values(_sv_from_gram(Hn @ Gs @ Hn)))
        o["clip_level"]["rankme_clip_raw"] = summarize_half(full_raw, sub_raw, n // 2)
        o["clip_level"]["rankme_clip_centered"] = summarize_half(full_cen, sub_cen, n // 2)
        cos_clean = np.sum(UL * Zc, 1)
        o["cos_to_clean_version"] = bootstrap_ci(cos_clean, n_boot)
        Sq = UL @ Zc.T
        o["retrieval_top1_instance"] = bootstrap_ci((Sq.argmax(1) == np.arange(n)).astype(float), n_boot)
        Sq2 = Sq.copy(); np.fill_diagonal(Sq2, -np.inf)
        o["top1_neighbor_stability"] = bootstrap_ci((Sq2.argmax(1) == nn_clean).astype(float), n_boot)
        Sqs = Sq2[:n_s, :n_s]
        o["synth_class_1nn_accuracy"] = bootstrap_ci((labels[Sqs.argmax(1)] == labels).astype(float), n_boot)
        tok = np.concatenate([gettok("synth", conds[L]), gettok("real", conds[L])])
        o["token_level"] = token_boot(tok, n_boot)
        o["token_level"]["n_tokens_total"] = int(tok.shape[0] * tok.shape[1])
        out[str(L)] = o
    return out


def exp4_domain(get, dom, labels, n_boot, k_white):
    Z0 = l2n(get(dom, "clean")); Zv = {k: l2n(get(dom, k)) for k in NUIS}
    n = len(Z0)
    fit = (np.arange(n) % 2 == 0); ev = ~fit
    fit_X = np.concatenate([Z0[fit]] + [Zv[k][fit] for k in NUIS])
    mu = fit_X.mean(0)
    mu_w, W = fit_whitener(fit_X, k_white)
    tf = {"raw": lambda X: X, "centered": lambda X: X - mu, "whitened": lambda X: apply_whitener(X, mu_w, W)}
    lab = labels if labels is not None else np.arange(n)
    ev_idx = np.where(ev)[0]; fit_idx = np.where(fit)[0]
    ne = len(ev_idx)
    diff = _pair_mask(lab[ev_idx])
    res = {"n_fit_clips": int(fit.sum()), "n_eval_clips": int(ne), "whitening_k": int(W.shape[1]),
           "fit_samples": int(len(fit_X)), "spaces": {}}
    pre = {}
    for sp, f in tf.items():
        A0 = l2n(f(Z0[ev_idx])); Av = {k: l2n(f(Zv[k][ev_idx])) for k in NUIS}
        C = A0 @ A0.T
        pc = {k: np.sum(A0 * Av[k], 1) for k in NUIS}
        skew, mx = hubness_skew(f(Z0[ev_idx]), k=5)
        res["spaces"][sp] = {"hubness_skew_N5": skew, "hubness_max_N5": mx}
        pre[sp] = (C, pc)
        # probes: train even-clean, test odd variants
        if labels is not None:
            Xtr = f(Z0[fit_idx]); ytr = labels[fit_idx]; yte = labels[ev_idx]
            mdl = linear_probe_fit(Xtr, ytr)
            pk = {}
            for k in ["clean"] + NUIS:
                Zt = f((Z0 if k == "clean" else Zv[k])[ev_idx])
                pk[k] = {"knn": bootstrap_ci((knn_predict(Xtr, ytr, Zt) == yte).astype(float), n_boot),
                         "linear": bootstrap_ci((linear_probe_predict(mdl, Zt) == yte).astype(float), n_boot)}
            res["spaces"][sp]["probe_acc_train_even_clean_test_odd"] = pk

    def stat(idx):
        dup = idx[:, None] == idx[None, :]
        mk = diff[np.ix_(idx, idx)] & ~dup
        r = {}
        for sp, (C, pc) in pre.items():
            cu = C[np.ix_(idx, idx)][mk].mean()
            r[f"{sp}_cos_unrelated"] = cu
            rets, dn = [], []
            for k in NUIS:
                cp = pc[k][idx].mean()
                r[f"{sp}_cos_clean_vs_{k}"] = cp
                rets.append((cp - cu) / (1 - cu)); dn.append(1 - cp)
            r[f"{sp}_retention_mean"] = float(np.mean(rets))
            r[f"{sp}_snr_mean"] = snr(1 - cu, float(np.mean(dn)))
        for sp in ("centered", "whitened"):
            for q in ("cos_unrelated", "retention_mean", "snr_mean"):
                r[f"delta_{sp}_minus_raw_{q}"] = r[f"{sp}_{q}"] - r[f"raw_{q}"]
        return r

    res["pair_stats"] = bootstrap_dict(stat, ne, n_boot)
    return res


def null_arrow_calibration(n_sims=100, n=48, d=256, seed=SEED):
    """No-signal calibration of the Exp 2 probe pipeline. Per-frame features are iid noise, so forward and reversed
    clips are statistically identical; the true AUC is 0.5. Mean-pooled features give exactly identical fwd/rev rows
    (AUC 0.5 by construction); half-pooled features are [a,b] vs [b,a]. Reports the out-of-fold AUC distribution the
    grouped-CV probe produces under this null (cross-validated linear probes are known to be anti-learning on
    pure noise when the two classes are mirrored pairs)."""
    rng = np.random.default_rng(seed)
    aucs = []
    for _ in range(n_sims):
        fe = rng.standard_normal((n, T, d))
        fwd, rev = half_pool_frames(fe), half_pool_frames(fe[:, ::-1])
        X = np.concatenate([fwd, rev]); y = np.r_[np.zeros(n), np.ones(n)]; g = np.r_[np.arange(n), np.arange(n)]
        sc_ = _oof_scores(X, y, g, 5)
        aucs.append(auc_score(y, sc_))
    a = np.array(aucs)
    return {"n_sims": n_sims, "n_clips": n, "dim": d, "half_pooled_null_auc_mean": float(a.mean()),
            "half_pooled_null_auc_sd": float(a.std(ddof=1)),
            "half_pooled_null_auc_q025": float(np.quantile(a, 0.025)), "half_pooled_null_auc_q975": float(np.quantile(a, 0.975)),
            "fraction_below_0p5": float((a < 0.5).mean())}


def run_analysis(feats, labels, cfg, models):
    res = {"exp1": {}, "exp2": {}, "exp3": {}, "exp4": {}}
    nb = cfg["n_boot"]
    names = list(models) + [a for a in ABLATION if ABLATION[a][0] in models]
    for mname in names:
        t0 = time.time()
        get = getter(feats, mname)
        res["exp1"][mname] = exp1_model(get, labels, nb, cfg["n_splits"])
        log(f"exp1 {mname} done ({time.time() - t0:.0f}s)")
    for mname in models:
        t0 = time.time()
        get = getter(feats, mname)
        get_seq = lambda dom, cond, m=mname: feats[f"{m}|{dom}|{cond}|seq2"]
        res["exp2"][mname] = exp2_model(get, get_seq, labels, nb)
        log(f"exp2 {mname} done ({time.time() - t0:.0f}s)")
        t0 = time.time()
        gettok = lambda dom, cond, m=mname: feats[f"{m}|{dom}|{cond}|tok"]
        res["exp3"][mname] = exp3_model(get, gettok, labels, nb)
        log(f"exp3 {mname} done ({time.time() - t0:.0f}s)")
        t0 = time.time()
        res["exp4"][mname] = {"synth": exp4_domain(get, "synth", labels, nb, cfg["k_white"]),
                              "real": exp4_domain(get, "real", None, nb, cfg["k_white"])}
        log(f"exp4 {mname} done ({time.time() - t0:.0f}s)")
    return res


# =====================================================================================
# 5. Charts
# =====================================================================================
PALETTE = {"vjepa2": "#f87171", "ijepa": "#ffb454", "dinov2": "#5b9dff", "clip": "#3ddc97"}
SHORT = {"vjepa2": "V-JEPA 2", "ijepa": "I-JEPA", "dinov2": "DINOv2", "clip": "CLIP"}


def _err(s):
    return [[s["point"] - s["ci_lo"]], [s["ci_hi"] - s["point"]]]


def _grouped(ax, groups, models, getter_fn, ylabel, title, log_y=False, hline=None, hl_label=None, legend=False):
    w = 0.8 / len(models)
    x = np.arange(len(groups))
    for j, m in enumerate(models):
        pts, lo, hi = [], [], []
        for g in groups:
            s = getter_fn(m, g)
            pts.append(max(s["point"], 1e-9) if log_y else s["point"])
            lo.append(max(s["point"] - s["ci_lo"], 0)); hi.append(max(s["ci_hi"] - s["point"], 0))
        ax.bar(x + (j - (len(models) - 1) / 2) * w, pts, w, yerr=[lo, hi], capsize=2, color=PALETTE[m],
               label=SHORT[m], error_kw={"lw": 0.8, "ecolor": "#c2cbda"})
    if hline is not None:
        ax.axhline(hline, color="#94a3b8", ls="--", lw=0.9, label=hl_label)
    ax.set_xticks(x); ax.set_xticklabels(groups, fontsize=8)
    ax.set_ylabel(ylabel); ax.set_title(title, fontsize=9.5, loc="left")
    if log_y:
        ax.set_yscale("log")
    ax.grid(axis="y", alpha=0.65)
    if legend:
        ax.legend(fontsize=7, frameon=False)


def make_charts(R, charts_dir, stem1="jepa_clutter_temporal_comparison", stem2="jepa_occlusion_rankme_anisotropy"):
    import re as _re
    from xml.sax.saxutils import escape as _xml_escape
    from cycler import cycler
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({
        "font.size": 9,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "figure.dpi": 150,
        "svg.fonttype": "none",
        "svg.hashsalt": "jepa-real-weights-eval-20261218",
        "figure.facecolor": "#0f1319",
        "axes.facecolor": "#141922",
        "savefig.facecolor": "#0f1319",
        "savefig.edgecolor": "#2f3947",
        "axes.edgecolor": "#2f3947",
        "axes.labelcolor": "#c2cbda",
        "axes.titlecolor": "#e9edf4",
        "text.color": "#e9edf4",
        "xtick.color": "#98a6bc",
        "ytick.color": "#98a6bc",
        "grid.color": "#242c38",
        "patch.edgecolor": "#2f3947",
        "legend.facecolor": "#1a2029",
        "legend.edgecolor": "#2f3947",
        "legend.labelcolor": "#e9edf4",
        "axes.prop_cycle": cycler(color=["#5b9dff", "#ffb454", "#3ddc97", "#f87171", "#a78bfa", "#38bdf8"]),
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

    charts_dir.mkdir(parents=True, exist_ok=True)
    res = R["results"]
    models = [m for m in MODEL_ORDER if m in res["exp1"]]
    # ---------------- figure 1 ----------------
    fig, axs = plt.subplots(2, 3, figsize=(15, 8.2))
    _grouped(axs[0, 0], NUIS, models, lambda m, g: res["exp1"][m]["synth"]["distance"][f"snr_{g}"],
             "SNR = D_semantic / D_nuisance", "(a) Exp 1 - synthetic motion-class SNR per nuisance (log)", log_y=True,
             hline=1.0, hl_label="SNR = 1", legend=True)
    var = ["clean"] + NUIS
    _grouped(axs[0, 1], var, models, lambda m, g: res["exp1"][m]["synth"]["probe_accuracy"]["linear_train_clean"][g],
             "8-way linear-probe accuracy", "(b) Exp 1 - probe trained on CLEAN, tested under clutter",
             hline=1 / 8, hl_label="chance 1/8")
    _grouped(axs[0, 2], NUIS, models,
             lambda m, g: res["exp1"][m]["real"]["instance_retrieval_top1_clutter_query_vs_clean_gallery"][g],
             "Top-1 clip retrieval", "(c) Exp 1 - real video clips: cluttered query vs clean gallery")
    sub = ["synth_arrow_classes", "synth_symmetric_control", "real"]
    subl = ["synthetic\narrow-bearing", "synthetic\nsymmetric ctrl", "real\nvideo"]
    w = 0.8 / len(models)
    for ax, key, title, ylab, logy in (
        (axs[1, 0], None, "(d) Exp 2 - 1 - cos(fwd, reversed), clip embedding (log; 1e-12 = floor)", "cosine divergence", True),
        (axs[1, 1], "probe_clip_pooled", "(e) Exp 2 - fwd-vs-reversed linear probe, clip embedding", "AUC", False),
        (axs[1, 2], "probe_half_pooled", "(f) Exp 2 - same probe, order-aware half-pooled embedding", "AUC", False),
    ):
        for j, m in enumerate(models):
            pts, lo, hi = [], [], []
            for sname in sub:
                e2 = res["exp2"][m][sname]
                s = e2["divergence"]["div_rev"] if key is None else e2[key]["fwd_vs_rev"]["auc"]
                p = max(s["point"], 1e-12) if logy else s["point"]
                pts.append(p); lo.append(max(p - s["ci_lo"], 0) if not logy else max(p - max(s["ci_lo"], 1e-12), 0)); hi.append(max(s["ci_hi"] - s["point"], 0))
            ax.bar(np.arange(3) + (j - (len(models) - 1) / 2) * w, pts, w, yerr=[lo, hi], capsize=2, color=PALETTE[m],
                   label=SHORT[m], error_kw={"lw": 0.8, "ecolor": "#c2cbda"})
        ax.set_xticks(range(3)); ax.set_xticklabels(subl, fontsize=8)
        ax.set_ylabel(ylab); ax.set_title(title, fontsize=9.5, loc="left"); ax.grid(axis="y", alpha=0.65)
        if logy:
            ax.set_yscale("log")
        else:
            ax.axhline(0.5, color="#94a3b8", ls="--", lw=0.9, label="chance"); ax.set_ylim(0.0, 1.05)
    fig.suptitle("Real pretrained weights on Workstation-a: clutter invariance and temporal arrow  (error bars: bootstrap 95%% CI, n_boot=%d, seed 42)"
                 % res["exp1"][models[0]]["synth"]["distance"]["snr_mean"]["n_boot"], fontsize=11, y=0.995, color="#e9edf4")
    fig.tight_layout()
    for ext in ("png", "svg"):
        p = charts_dir / f"{stem1}.{ext}"
        fig.savefig(p, bbox_inches="tight", metadata={"Software": None} if ext == "png" else {"Date": None})
        if ext == "svg":
            _annotate_svg_a11y(
                p,
                "Real-weights JEPA evaluation — Clutter invariance and temporal arrow",
                "Six-panel grouped bar chart with 95% bootstrap confidence intervals comparing V-JEPA 2, I-JEPA, DINOv2, and CLIP on synthetic and real clutter SNR, probe accuracy, retrieval, and temporal forward-vs-reversed discrimination.",
            )
    plt.close(fig)
    # ---------------- figure 2 ----------------
    fig, axs = plt.subplots(2, 3, figsize=(15, 8.2))
    lv = [0, 25, 50, 75]

    def line(ax, fn, title, ylab, logy=False, ls="-"):
        for m in models:
            ss = [fn(m, L) for L in lv]
            y = np.array([s["point"] for s in ss]); lo = np.array([s["ci_lo"] for s in ss]); hi = np.array([s["ci_hi"] for s in ss])
            ax.plot(lv, y, marker="o", color=PALETTE[m], label=SHORT[m], ms=4, ls=ls)
            ax.fill_between(lv, lo, hi, color=PALETTE[m], alpha=0.18)
        ax.set_xlabel("occluded area (%)"); ax.set_ylabel(ylab); ax.set_title(title, fontsize=9.5, loc="left")
        ax.set_xticks(lv); ax.grid(alpha=0.65)
        if logy:
            ax.set_yscale("log")

    line(axs[0, 0], lambda m, L: res["exp3"][m][str(L)]["clip_level"]["rankme_clip_raw"], "(a) Exp 3 - clip-level RankMe, raw (half-sample n/2=%d)" % (res["exp3"][models[0]]["0"]["n_clips"] // 2), "RankMe @ n/2 clips")
    axs[0, 0].legend(fontsize=7, frameon=False)
    line(axs[0, 1], lambda m, L: res["exp3"][m][str(L)]["token_level"]["rankme_token"], "(b) Exp 3 - patch-token RankMe, raw (half-sample)", "RankMe @ n/2 clips")
    line(axs[0, 2], lambda m, L: res["exp3"][m][str(L)]["clip_level"]["offdiag_cos_clip"],
         "(c) Exp 3 - mean off-diagonal cosine of clip embeddings (cone)", "mean cos")
    line(axs[1, 0], lambda m, L: res["exp3"][m][str(L)]["retrieval_top1_instance"],
         "(d) Exp 3 - occluded-query Top-1 instance retrieval", "Top-1")
    spaces = ["raw", "centered", "whitened"]
    sp_col = {"raw": "#94a3b8", "centered": "#5b9dff", "whitened": "#ffb454"}
    for ax, dom, title in ((axs[1, 1], "synth", "(e) Exp 4 - mean cosine of UNRELATED clips (synthetic)"),
                           (axs[1, 2], "synth", "(f) Exp 4 - SNR in each space (synthetic, log)")):
        for j, sp in enumerate(spaces):
            pts, lo, hi = [], [], []
            for m in models:
                ps = res["exp4"][m][dom]["pair_stats"]
                s = ps[f"{sp}_cos_unrelated"] if ax is axs[1, 1] else ps[f"{sp}_snr_mean"]
                pts.append(s["point"]); lo.append(max(s["point"] - s["ci_lo"], 0)); hi.append(max(s["ci_hi"] - s["point"], 0))
            xs = np.arange(len(models)) + (j - 1) * 0.26
            ax.bar(xs, pts, 0.26, yerr=[lo, hi], capsize=2, color=sp_col[sp], label=sp, error_kw={"lw": 0.8, "ecolor": "#c2cbda"})
        ax.set_xticks(range(len(models))); ax.set_xticklabels([SHORT[m] for m in models])
        ax.set_title(title, fontsize=9.5, loc="left"); ax.grid(axis="y", alpha=0.65)
        if ax is axs[1, 2]:
            ax.set_yscale("log"); ax.set_ylabel("SNR (mean over 4 nuisances)")
        else:
            ax.set_ylabel("mean cos"); ax.axhline(0, color="#94a3b8", lw=0.7)
    axs[1, 1].legend(fontsize=7, frameon=False)
    fig.suptitle("Real pretrained weights on Workstation-a: occlusion, effective dimensionality and anisotropy  (bands/bars: bootstrap 95% CI; RankMe panels: 95% half-sample interval)",
                 fontsize=11, y=0.995, color="#e9edf4")
    fig.tight_layout()
    for ext in ("png", "svg"):
        p = charts_dir / f"{stem2}.{ext}"
        fig.savefig(p, bbox_inches="tight", metadata={"Software": None} if ext == "png" else {"Date": None})
        if ext == "svg":
            _annotate_svg_a11y(
                p,
                "Real-weights JEPA evaluation — Occlusion, RankMe effective dimensionality, and anisotropy",
                "Six-panel figure plotting RankMe dimensionality, cone cosine, occluded Top-1 retrieval across 0–75% occlusion, and raw vs centered vs whitened unrelated-pair cosine and SNR across V-JEPA 2, I-JEPA, DINOv2, and CLIP.",
            )
    plt.close(fig)


# =====================================================================================
# 6. Main
# =====================================================================================
def headline(res, models):
    h = {}
    for m in models:
        e1 = res["exp1"][m]["synth"]; e2 = res["exp2"][m]; e3 = res["exp3"][m]
        h[m] = {
            "synth_snr_mean": e1["distance"]["snr_mean"]["point"],
            "synth_linear_acc_clean": e1["probe_accuracy"]["linear_train_clean"]["clean"]["point"],
            "synth_linear_acc_static_train_clean": e1["probe_accuracy"]["linear_train_clean"]["static"]["point"],
            "synth_linear_acc_static_train_aug": e1["probe_accuracy"]["linear_train_aug"]["static"]["point"],
            "arrow_div_rev": e2["synth_arrow_classes"]["divergence"]["div_rev"]["point"],
            "arrow_auc_clip_pooled": e2["synth_arrow_classes"]["probe_clip_pooled"]["fwd_vs_rev"]["auc"]["point"],
            "arrow_auc_half_pooled": e2["synth_arrow_classes"]["probe_half_pooled"]["fwd_vs_rev"]["auc"]["point"],
            "control_auc_clip_pooled": e2["synth_symmetric_control"]["probe_clip_pooled"]["fwd_vs_rev"]["auc"]["point"],
            "rankme_clip_0_full_sample": e3["0"]["clip_level"]["rankme_clip_raw"]["full_sample_value"],
            "rankme_clip_75_full_sample": e3["75"]["clip_level"]["rankme_clip_raw"]["full_sample_value"],
            "rankme_token_0_full_sample": e3["0"]["token_level"]["rankme_token"]["full_sample_value"],
            "offdiag_cos_clip_0": e3["0"]["clip_level"]["offdiag_cos_clip"]["point"],
            "top1_instance_75": e3["75"]["retrieval_top1_instance"]["point"],
        }
    return h


def find_nonfinite(o, path=""):
    if isinstance(o, dict):
        return [p for k, v in o.items() for p in find_nonfinite(v, f"{path}/{k}")]
    if isinstance(o, (list, tuple)):
        return [p for i, v in enumerate(o) for p in find_nonfinite(v, f"{path}[{i}]")]
    if isinstance(o, (float, np.floating)) and not math.isfinite(float(o)):
        return [path]
    return []


def parse_args():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--smoke", action="store_true", help="tiny end-to-end run, writes under results/smoke and charts/smoke")
    ap.add_argument("--models", nargs="+", default=MODEL_ORDER, choices=MODEL_ORDER)
    ap.add_argument("--dtype", default=None, choices=["fp32", "bf16", "fp16"], help="default: fp32 (strict, TF32 off); bf16 in --smoke")
    ap.add_argument("--n-boot", type=int, default=None, help="default 1000 (100 in --smoke)")
    ap.add_argument("--batch", type=int, default=4)
    ap.add_argument("--reuse-cache", action="store_true", help="skip dataset rendering + GPU extraction if cache exists")
    ap.add_argument("--only-exp3", action="store_true", help="recompute only Exp 3 (+ null calibration) from cached features and merge into the results JSON")
    ap.add_argument("--refresh-real", action="store_true", help="rebuild real clips + re-embed ONLY them, reusing cached synthetic features")
    ap.add_argument("--charts-only", action="store_true", help="only redraw charts from the existing results JSON")
    ap.add_argument("--skip-audit", action="store_true", help="skip the V-JEPA 2 fp32/tf32/bf16 precision audit")
    ap.add_argument("--out", default=None, help="results JSON path")
    return ap.parse_args()


def main():
    a = parse_args()
    smoke = a.smoke
    a.dtype = a.dtype or ("bf16" if smoke else "fp32")
    sub = "smoke" if smoke else ""
    res_dir = HERE / "results" / sub; chart_dir = HERE / "charts" / sub
    out_json = Path(a.out) if a.out else res_dir / ("jepa_real_results_smoke.json" if smoke else "jepa_real_results.json")
    if a.charts_only:
        make_charts(json.loads(out_json.read_text()), chart_dir)
        log("charts redrawn ->", chart_dir)
        return
    if a.only_exp3:
        R0 = json.loads(out_json.read_text())
        z = np.load(HERE / ("cache_smoke" if smoke else "cache") / "features.npz"); feats = {k: z[k] for k in z.files}
        labels = np.repeat(np.arange(len(CLASSES)), R0["config"]["n_inst"])
        t0 = time.time()
        for m in R0["models"]:
            get = getter(feats, m)
            gettok = lambda dom, cond, m=m: feats[f"{m}|{dom}|{cond}|tok"]
            R0["results"]["exp3"][m] = exp3_model(get, gettok, labels, R0["n_boot"])
            log(f"exp3 {m} recomputed ({time.time() - t0:.0f}s)")
        R0["calibration"] = {"null_arrow_probe": null_arrow_calibration()}
        R0["headline"] = headline(R0["results"], list(R0["models"]))
        R0["runtime"]["exp3_recompute_s"] = time.time() - t0
        bad = find_nonfinite(R0)
        if bad:
            sys.exit(f"non-finite: {bad[:5]}")
        out_json.write_text(json.dumps(R0, indent=1, allow_nan=False))
        make_charts(R0, chart_dir)
        log("exp3 merged into", out_json)
        return
    n_boot = a.n_boot or (100 if smoke else 1000)
    cfg = dict(n_inst=4 if smoke else 12, n_real_per_video=4 if smoke else 24, n_boot=n_boot,
               n_splits=2 if smoke else 4, k_white=8 if smoke else 16, seed=SEED, batch=a.batch, dtype=a.dtype,
               smoke=smoke, n_tok_keep=N_TOK_KEEP)
    if shm_free_gb() < 40:
        sys.exit(f"/dev/shm free {shm_free_gb():.1f} GB < 40 GB - aborting")
    shm_before = shm_free_gb()
    np.random.seed(SEED)
    import torch
    torch.manual_seed(SEED)
    torch.backends.cuda.matmul.allow_tf32 = False  # strict fp32 matmuls (Exp 2 effect sizes are ~1e-3 in 1-cos)
    torch.backends.cudnn.allow_tf32 = False
    torch.set_float32_matmul_precision("highest")
    t_start = time.time(); stage = {}
    sampler = GpuSampler(); sampler.start()
    data_dir = HERE / ("data_smoke" if smoke else "data")
    cache = HERE / ("cache_smoke" if smoke else "cache") / "features.npz"
    res_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    man_path = res_dir / "stimulus_manifest.json"
    if a.reuse_cache and not a.refresh_real and cache.exists() and man_path.exists() and (data_dir / "synth_clean.npy").exists():
        ds = {"synth_clean": np.load(data_dir / "synth_clean.npy", mmap_mode="r"),
              "real_clean": np.load(data_dir / "real_clean.npy", mmap_mode="r"),
              "synth_label": np.repeat(np.arange(len(CLASSES)), cfg["n_inst"])}
        log("reusing stimulus arrays from", data_dir)
    else:
        ds = build_dataset(data_dir, cfg["n_inst"], cfg["n_real_per_video"], man_path)
    stage["build_dataset_s"] = time.time() - t0
    labels = ds["synth_label"]
    domains_n = {"synth": len(ds["synth_clean"]), "real": len(ds["real_clean"])}
    t0 = time.time()
    if a.refresh_real:
        log("refreshing REAL-clip features only; synthetic features reused from cache")
        z = np.load(cache); base = {k: z[k] for k in z.files if "|synth|" in k}
        old_meta = json.loads((cache.parent / "features_meta.json").read_text())
        feats, emeta = extract_features(ds, a.models, a.dtype, a.batch, N_TOK_KEEP, cache, domains_n,
                                        domains=("real",), base_feats=base)
        emeta["gpu_time_s"] = {m: emeta["gpu_time_s"][m] + old_meta["gpu_time_s"].get(m, 0) for m in emeta["gpu_time_s"]}
        emeta["note"] = "synthetic-domain features come from the first extraction pass (same code/seed); real-domain features re-extracted after quality gating"
        (cache.parent / "features_meta.json").write_text(json.dumps(emeta, indent=1))
    elif a.reuse_cache and cache.exists():
        z = np.load(cache); feats = {k: z[k] for k in z.files}
        emeta = json.loads((cache.parent / "features_meta.json").read_text())
        log(f"loaded {len(feats)} cached feature arrays")
    else:
        log("extracting features with real pretrained weights ...")
        feats, emeta = extract_features(ds, a.models, a.dtype, a.batch, N_TOK_KEEP, cache, domains_n)
    stage["feature_extraction_s"] = time.time() - t0
    t0 = time.time()
    audit = precision_audit(ds) if ("vjepa2" in a.models and not a.skip_audit) else {"skipped": True}
    stage["precision_audit_s"] = time.time() - t0
    t0 = time.time()
    res = run_analysis(feats, labels, cfg, a.models)
    stage["analysis_s"] = time.time() - t0
    sampler.stop()
    rev = load_revisions()
    out = {
        "study": "jepa-vs-llm-eval-translation-matrix",
        "schema_version": 1,
        "title": "Real-weights JEPA evaluation (V-JEPA 2 / I-JEPA / DINOv2 / CLIP) on NVIDIA RTX-Workstation",
        "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "smoke": smoke, "seed": SEED, "seed_policy": SEED_POLICY,
        "n_boot": n_boot, "config": cfg, "config_sha256": config_sha256(),
        "models": {m: {"repo": REPOS[m], "commit_sha": rev[REPOS[m]]["sha"], "resolution": 256 if m == "vjepa2" else 224}
                   for m in a.models},
        "dataset": {
            "n_synth_clips": domains_n["synth"], "n_real_clips": domains_n["real"], "frames_per_clip": T, "resolution": H,
            "classes": CLASSES, "n_arrow_classes": N_ARROW_CLASSES, "instances_per_class": cfg["n_inst"],
            "real_sources": {k: str(v.relative_to(ROOT)) for k, v in VIDEOS.items()},
            "real_clips_target_per_video": cfg["n_real_per_video"],
            "real_clips_by_video": {v: sum(1 for r in json.loads(man_path.read_text())["real_meta"] if r["video"] == v) for v in VIDEOS},
            "real_clip_quality_gates": "no hard cut; mean frame-diff >= 0.3 (non-static); mean-frame distance >= 4.0 to all selected clips (distinct)",
            "nuisance_spec": NUISANCE_SPEC,
            "conditions_per_clip": CONDS, "n_condition_clips_embedded_per_model": 10 * (domains_n["synth"] + domains_n["real"]),
            "clip_embedding": "mean of last-layer patch tokens (image models: mean over 16 frames of per-frame mean patch token; "
                              "V-JEPA 2: mean over 2048 spatio-temporal tokens)",
            "token_rankme_tokens_per_clip": N_TOK_KEEP,
        },
        "hardware": hardware_info(),
        "telemetry": {"gpu_sampler": sampler.summary(), "gpu_peak_mem_gb": emeta.get("gpu_peak_mem_gb"),
                      "gpu_time_per_model_s": emeta.get("gpu_time_s"), "dtype": emeta.get("dtype"),
                      "dev_shm_free_gb_before": shm_before, "dev_shm_free_gb_after": shm_free_gb(),
                      "hf_home": os.environ["HF_HOME"]},
        "runtime": {**stage, "total_s": time.time() - t_start, "extract_wall_s_cached_run": emeta.get("extract_wall_s")},
        "numerical_audit": audit,
        "calibration": {"null_arrow_probe": null_arrow_calibration()},
        "headline": headline(res, a.models),
        "results": res,
    }
    out_json.parent.mkdir(parents=True, exist_ok=True)
    bad = find_nonfinite(out)
    if bad:
        out_json.with_suffix(".debug_nan.json").write_text(json.dumps(out, indent=1))
        sys.exit(f"non-finite values at {len(bad)} paths, e.g. {bad[:8]}")
    out_json.write_text(json.dumps(out, indent=1, allow_nan=False))
    log("wrote", out_json)
    make_charts(out, chart_dir)
    log("charts ->", chart_dir, f"| total {time.time() - t_start:.0f}s | /dev/shm free {shm_free_gb():.1f} GB")


if __name__ == "__main__":
    main()
