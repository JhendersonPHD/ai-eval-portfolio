#!/usr/bin/env python3
"""Deterministic offline benchmark: test-time compute scaling strategy economics.

Compares five inference-time scaling strategies on a controlled synthetic
reasoning-problem testbed (Snell et al. 2024; Wang et al. 2022 self-consistency;
Brown et al. 2024 repeated sampling; Lightman et al. 2023 process verifiers):

  1. pass_at_1            -- single greedy sample (the no-extra-compute baseline).
  2. majority_vote        -- plurality vote over N sampled answers
                             (self-consistency, Wang et al. 2022).
  3. best_of_n_oracle     -- pick a correct candidate if one exists among N
                             (compute ceiling; unreachable without a verifier).
  4. best_of_n_verifier   -- rank N candidates by a noisy verifier score and
                             take the argmax (outcome/process-reward reranking).
  5. verify_then_vote     -- verifier filters to the top ceil(N/2) candidates,
                             then plurality vote among survivors (hybrid;
                             Snell et al. 2024 weighted-voting family).

The verifier is parameterized by calibration noise sigma_v: score =
0.75 * 1[correct] + 0.25 * latent_quality + sigma_v * eps, with eps fixed per
candidate across noise levels (nested stream), so sigma_v = 0 gives a perfect
ranker and increasing sigma_v degrades ranking monotonically toward chance.

Compute accounting: C_GEN = 1.00 unit per sampled candidate, C_VER = 0.15
unit per verifier scoring call. Iso-compute frontier compares strategies at
equal total compute budgets B in {16, 64, 256} units.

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

STUDY_SLUG = "test-time-compute-verifier-eval"
DEFAULT_SEED = 20261218

N_PROBLEMS = 600          # 300 easy + 300 hard, deterministic first-half split
N_MAX = 64                # maximum candidate budget (nested prefixes for all N)
BUDGETS = (1, 2, 4, 8, 16, 32, 64)
NOISE_LEVELS = (0.0, 0.25, 0.5, 1.0, 2.0)
BASE_NOISE = 0.5          # verifier noise used in the primary budget sweep

C_GEN = 1.00              # compute units per sampled candidate
C_VER = 0.15              # compute units per verifier scoring call
ISO_COMPUTE_BUDGETS = (16.0, 64.0, 256.0)

VER_SIGNAL = 0.75         # weight of true-correctness signal in verifier score
QUAL_WEIGHT = 0.25        # weight of latent candidate quality in verifier score
EASY_P_RANGE = (0.60, 0.95)
HARD_P_RANGE = (0.05, 0.35)
TRAP_W_RANGE = (0.25, 0.75)  # correlated-error mass split between 2 trap answers

ECE_BINS = 10

STRATEGIES = (
    "pass_at_1",
    "majority_vote",
    "best_of_n_oracle",
    "best_of_n_verifier",
    "verify_then_vote",
)
VERIFIER_STRATEGIES = ("best_of_n_verifier", "verify_then_vote")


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


def generate_problems(seed: int = DEFAULT_SEED) -> list[dict[str, Any]]:
    """Deterministic problem/candidate generator (single RNG stream, fixed order).

    Each problem: latent success probability p_i, two correlated trap answers
    with per-problem mass split, N_MAX candidate draws (correctness, latent
    quality u_j, fixed verifier noise draws eps_j). Candidates at budget N are
    the first-N prefix of the N_MAX stream, so every smaller budget is nested
    inside every larger one.
    """
    rng = np.random.default_rng(seed)
    problems: list[dict[str, Any]] = []
    for i in range(N_PROBLEMS):
        easy = i < N_PROBLEMS // 2
        lo, hi = EASY_P_RANGE if easy else HARD_P_RANGE
        p = float(rng.uniform(lo, hi))
        w = rng.uniform(TRAP_W_RANGE[0], TRAP_W_RANGE[1], size=2)
        u = rng.random(size=N_MAX)
        eps = rng.standard_normal(size=N_MAX)
        correct = u < p
        trap_pick = rng.random(size=N_MAX) < (w[0] / (w[0] + w[1]))
        answers = np.where(correct, 0, np.where(trap_pick, 1, 2))
        problems.append({
            "easy": easy,
            "p": p,
            "correct": correct,
            "quality": u,
            "eps": eps,
            "answers": answers,
        })
    return problems


def verifier_scores(prob: dict[str, Any], sigma_v: float) -> np.ndarray:
    """Noisy verifier score per candidate: signal + quality + scaled noise."""
    return VER_SIGNAL * prob["correct"].astype(np.float64) + QUAL_WEIGHT * prob["quality"] + sigma_v * prob["eps"]


def plurality_vote(answer_ids: np.ndarray) -> int:
    """Plurality over answer ids; ties broken by earliest first appearance."""
    counts: dict[int, int] = {}
    first: dict[int, int] = {}
    for pos, a in enumerate(answer_ids.tolist()):
        counts[a] = counts.get(a, 0) + 1
        if a not in first:
            first[a] = pos
    return max(counts, key=lambda a: (counts[a], -first[a]))


def evaluate_problem(prob: dict[str, Any], n: int, sigma_v: float) -> dict[str, bool]:
    """Run all five strategies on the first-n candidate prefix."""
    correct = prob["correct"][:n]
    answers = prob["answers"][:n]
    scores = verifier_scores(prob, sigma_v)[:n]

    pass1 = bool(correct[0])
    vote = plurality_vote(answers) == 0
    oracle = bool(correct.any())
    bon = bool(correct[int(np.argmax(scores))])
    k = max(1, (n + 1) // 2)
    top = np.argsort(-scores, kind="stable")[:k]
    vtv = plurality_vote(answers[top]) == 0
    return {"pass_at_1": pass1, "majority_vote": vote, "best_of_n_oracle": oracle,
            "best_of_n_verifier": bon, "verify_then_vote": vtv}


def pooled_auc(scores: np.ndarray, correct: np.ndarray) -> float:
    """Mann-Whitney AUC with average ranks for ties."""
    order = np.argsort(scores, kind="mergesort")
    s_sorted = scores[order]
    _, inv, counts = np.unique(s_sorted, return_inverse=True, return_counts=True)
    csum = np.cumsum(counts)
    avg_rank = (csum - counts + 1 + csum) / 2.0
    ranks = np.empty(len(scores), dtype=np.float64)
    ranks[order] = avg_rank[inv]
    n_c = int(correct.sum())
    n_w = len(correct) - n_c
    if n_c == 0 or n_w == 0:
        return float("nan")
    return float((ranks[correct].sum() - n_c * (n_c + 1) / 2.0) / (n_c * n_w))


def pooled_ece(scores: np.ndarray, correct: np.ndarray, bins: int = ECE_BINS) -> float:
    """Expected calibration error: |mean score - empirical correctness| per bin."""
    lo, hi = float(scores.min()), float(scores.max())
    edges = np.linspace(lo, hi + 1e-9, bins + 1)
    idx = np.clip(np.digitize(scores, edges) - 1, 0, bins - 1)
    ece = 0.0
    total = len(scores)
    for b in range(bins):
        m = idx == b
        if not m.any():
            continue
        ece += (m.sum() / total) * abs(float(scores[m].mean()) - float(correct[m].mean()))
    return float(ece)


def _strip_ms(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {k: _strip_ms(v) for k, v in obj.items() if not k.endswith("_ms")}
    if isinstance(obj, list):
        return [_strip_ms(v) for v in obj]
    return obj


def run_benchmark(seed: int = DEFAULT_SEED) -> dict[str, Any]:
    """Execute the full deterministic benchmark suite."""
    t_total = time.perf_counter()
    problems = generate_problems(seed)
    n_easy = sum(1 for pr in problems if pr["easy"])

    def acc_row(rows: list[dict[str, bool]], key: str) -> tuple[float, list[bool]]:
        vals = [r[key] for r in rows]
        return (sum(vals) / len(vals), vals)

    # ---- Budget sweep at BASE_NOISE for verifier-in-the-loop strategies ----
    budget_sweep: list[dict[str, Any]] = []
    for n in BUDGETS:
        per_problem = [evaluate_problem(pr, n, BASE_NOISE) for pr in problems]
        easy_rows = [r for r, pr in zip(per_problem, problems) if pr["easy"]]
        hard_rows = [r for r, pr in zip(per_problem, problems) if not pr["easy"]]
        for strat in STRATEGIES:
            k = sum(1 for r in per_problem if r[strat])
            acc, _ = acc_row(per_problem, strat)
            uses_verifier = strat in VERIFIER_STRATEGIES
            cost = n * (C_GEN + C_VER) if uses_verifier else (C_GEN if strat == "pass_at_1" else n * C_GEN)
            budget_sweep.append({
                "n": n,
                "strategy": strat,
                "noise": (BASE_NOISE if uses_verifier else None),
                "accuracy": round(acc, 4),
                "wilson_ci": list(wilson_ci_95(k, len(per_problem))),
                "easy_accuracy": round(sum(1 for r in easy_rows if r[strat]) / len(easy_rows), 4),
                "hard_accuracy": round(sum(1 for r in hard_rows if r[strat]) / len(hard_rows), 4),
                "cost_units": round(cost, 4),
                "uses_verifier": uses_verifier,
            })

    # ---- Verifier calibration (noise sweep, N_MAX pool) ----
    verifier_calibration: list[dict[str, Any]] = []
    for sigma_v in NOISE_LEVELS:
        scores = np.concatenate([verifier_scores(pr, sigma_v) for pr in problems])
        correct = np.concatenate([pr["correct"] for pr in problems])
        verifier_calibration.append({
            "noise": sigma_v,
            "auc": round(pooled_auc(scores, correct), 4),
            "ece": round(pooled_ece(scores, correct), 4),
            "n_correct": int(correct.sum()),
            "n_total": int(len(correct)),
        })

    # ---- Noise sweep: verifier strategies across sigma_v at every budget ----
    noise_sweep: list[dict[str, Any]] = []
    for sigma_v in NOISE_LEVELS:
        for n in BUDGETS:
            per_problem = [evaluate_problem(pr, n, sigma_v) for pr in problems]
            easy_rows = [r for r, pr in zip(per_problem, problems) if pr["easy"]]
            hard_rows = [r for r, pr in zip(per_problem, problems) if not pr["easy"]]
            for strat in VERIFIER_STRATEGIES:
                k = sum(1 for r in per_problem if r[strat])
                acc, _ = acc_row(per_problem, strat)
                noise_sweep.append({
                    "noise": sigma_v,
                    "n": n,
                    "strategy": strat,
                    "accuracy": round(acc, 4),
                    "wilson_ci": list(wilson_ci_95(k, len(per_problem))),
                    "easy_accuracy": round(sum(1 for r in easy_rows if r[strat]) / len(easy_rows), 4),
                    "hard_accuracy": round(sum(1 for r in hard_rows if r[strat]) / len(hard_rows), 4),
                    "cost_units": round(n * (C_GEN + C_VER), 4),
                })

    # ---- Iso-compute frontier ----
    iso_compute: list[dict[str, Any]] = []
    for budget in ISO_COMPUTE_BUDGETS:
        for strat in STRATEGIES:
            per_cand = (C_GEN + C_VER) if strat in VERIFIER_STRATEGIES else C_GEN
            if strat == "pass_at_1":
                n_used = 1
            else:
                n_used = min(N_MAX, max(1, int(budget // per_cand)))
            per_problem = [evaluate_problem(pr, n_used, BASE_NOISE) for pr in problems]
            easy_rows = [r for r, pr in zip(per_problem, problems) if pr["easy"]]
            hard_rows = [r for r, pr in zip(per_problem, problems) if not pr["easy"]]
            k = sum(1 for r in per_problem if r[strat])
            acc, _ = acc_row(per_problem, strat)
            iso_compute.append({
                "budget_units": budget,
                "strategy": strat,
                "n_used": n_used,
                "accuracy": round(acc, 4),
                "wilson_ci": list(wilson_ci_95(k, len(per_problem))),
                "easy_accuracy": round(sum(1 for r in easy_rows if r[strat]) / len(easy_rows), 4),
                "hard_accuracy": round(sum(1 for r in hard_rows if r[strat]) / len(hard_rows), 4),
                "cost_units": round(n_used * per_cand, 4),
            })

    def find(rows: list[dict[str, Any]], **filt: Any) -> dict[str, Any]:
        return next(r for r in rows if all(r[k] == v for k, v in filt.items()))

    p1 = find(budget_sweep, n=1, strategy="pass_at_1")["accuracy"]
    mv64 = find(budget_sweep, n=64, strategy="majority_vote")
    or64 = find(budget_sweep, n=64, strategy="best_of_n_oracle")
    bv64 = find(budget_sweep, n=64, strategy="best_of_n_verifier")
    vtv64 = find(budget_sweep, n=64, strategy="verify_then_vote")
    cal0 = find(verifier_calibration, noise=0.0)
    cal2 = find(verifier_calibration, noise=2.0)
    calb = find(verifier_calibration, noise=BASE_NOISE)

    headline = {
        "pass_at_1_accuracy": p1,
        "majority_vote_n64_accuracy": mv64["accuracy"],
        "best_of_n_oracle_n64_accuracy": or64["accuracy"],
        "best_of_n_verifier_n64_accuracy": bv64["accuracy"],
        "verify_then_vote_n64_accuracy": vtv64["accuracy"],
        "majority_vote_gain_over_pass1_pp_n64": round((mv64["accuracy"] - p1) * 100.0, 2),
        "bon_verifier_gain_over_pass1_pp_n64": round((bv64["accuracy"] - p1) * 100.0, 2),
        "vtv_gain_over_majority_vote_pp_n64": round((vtv64["accuracy"] - mv64["accuracy"]) * 100.0, 2),
        "verifier_auc_noise_0": cal0["auc"],
        "verifier_auc_noise_2": cal2["auc"],
        "verifier_ece_noise_base": calb["ece"],
        "easy_pass1_accuracy": find(budget_sweep, n=1, strategy="pass_at_1")["easy_accuracy"],
        "hard_pass1_accuracy": find(budget_sweep, n=1, strategy="pass_at_1")["hard_accuracy"],
        "cost_units_per_candidate_gen": C_GEN,
        "cost_units_per_candidate_verifier": C_VER,
        "n_problems": N_PROBLEMS,
        "n_easy_problems": n_easy,
        "n_max_budget": N_MAX,
    }

    config = {
        "seed": seed,
        "n_problems": N_PROBLEMS,
        "n_max": N_MAX,
        "budgets": list(BUDGETS),
        "noise_levels": list(NOISE_LEVELS),
        "base_noise": BASE_NOISE,
        "c_gen": C_GEN,
        "c_ver": C_VER,
        "ver_signal": VER_SIGNAL,
        "quality_weight": QUAL_WEIGHT,
        "easy_p_range": list(EASY_P_RANGE),
        "hard_p_range": list(HARD_P_RANGE),
        "trap_w_range": list(TRAP_W_RANGE),
        "ece_bins": ECE_BINS,
        "iso_compute_budgets": list(ISO_COMPUTE_BUDGETS),
    }

    canonical = json.dumps(
        _strip_ms({
            "config": config,
            "headline": headline,
            "budget_sweep": budget_sweep,
            "verifier_calibration": verifier_calibration,
            "noise_sweep": noise_sweep,
            "iso_compute": iso_compute,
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
            "Deterministic offline benchmark comparing test-time compute scaling "
            "strategies (pass@1, majority-vote self-consistency, oracle Best-of-N, "
            "verifier-ranked Best-of-N, verifier-filtered vote) across compute "
            "budgets N=1..64 and verifier calibration noise levels, with an "
            "iso-compute frontier and per-difficulty regime split."
        ),
        "raw_sha256": raw_sha256,
        "config": config,
        "headline": headline,
        "budget_sweep": budget_sweep,
        "verifier_calibration": verifier_calibration,
        "noise_sweep": noise_sweep,
        "iso_compute": iso_compute,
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
        "svg.hashsalt": "test-time-compute-eval-20261218",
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
        "pass_at_1": "#94a3b8",
        "majority_vote": "#38bdf8",
        "best_of_n_oracle": "#cbd5e1",
        "best_of_n_verifier": "#3ddc97",
        "verify_then_vote": "#a78bfa",
    }
    labels = {
        "pass_at_1": "Pass@1 (no extra compute)",
        "majority_vote": "Majority-vote self-consistency",
        "best_of_n_oracle": "Best-of-N oracle (ceiling)",
        "best_of_n_verifier": "Best-of-N verifier rerank",
        "verify_then_vote": "Verify-then-vote (hybrid)",
    }
    markers = {
        "pass_at_1": "x",
        "majority_vote": "s",
        "best_of_n_oracle": "D",
        "best_of_n_verifier": "o",
        "verify_then_vote": "^",
    }

    # ---- Chart 1: scaling curves, noise sweep, regime split ----
    fig, axes = plt.subplots(2, 2, figsize=(12.4, 8.4), dpi=180)
    fig.suptitle(
        "CS 28: Test-Time Compute Scaling — Strategy Economics (offline deterministic, n=600 problems, seed=20261218)",
        fontsize=11.6, fontweight="bold", color="#e9edf4", y=0.98,
    )

    bs = results["budget_sweep"]
    xs = [r["n"] for r in bs if r["strategy"] == "pass_at_1"]

    ax = axes[0, 0]
    for strat in STRATEGIES:
        rows = [r for r in bs if r["strategy"] == strat]
        ys = [r["accuracy"] * 100.0 for r in rows]
        ls = "--" if strat == "best_of_n_oracle" else "-"
        ax.plot(xs, ys, color=colors[strat], marker=markers[strat], linestyle=ls,
                linewidth=2.0, markersize=5.5, label=labels[strat])
    ax.set_xscale("log", base=2)
    ax.set_xticks(list(xs))
    ax.set_xticklabels([str(x) for x in xs])
    ax.set_title("A. Accuracy vs. Compute Budget N (verifier noise sigma=0.5)")
    ax.set_xlabel("Sampled Candidates per Problem (N, log2 scale)")
    ax.set_ylabel("Accuracy (%)")
    ax.set_ylim(0, 105)
    ax.legend(loc="lower right", fontsize=6.9)

    ns = results["noise_sweep"]
    ax = axes[0, 1]
    noise_xs = sorted({r["noise"] for r in ns})
    for n_hi, style in ((16, ":"), (64, "-")):
        for strat in VERIFIER_STRATEGIES:
            rows = sorted((r for r in ns if r["n"] == n_hi and r["strategy"] == strat),
                          key=lambda r: r["noise"])
            ys = [r["accuracy"] * 100.0 for r in rows]
            ax.plot(noise_xs, ys, color=colors[strat], marker=markers[strat],
                    linestyle=style, linewidth=1.9, markersize=5.0,
                    label=f"{labels[strat].split(' (')[0]} @ N={n_hi}")
    ax.set_title("B. Verifier Calibration Noise Sweep (accuracy degrades as sigma grows)")
    ax.set_xlabel("Verifier Noise Std (sigma_v)")
    ax.set_ylabel("Accuracy (%)")
    ax.set_ylim(0, 105)
    ax.legend(loc="lower left", fontsize=6.6)

    cal = results["verifier_calibration"]
    ax = axes[1, 0]
    cx = [r["noise"] for r in cal]
    ax.plot(cx, [r["auc"] for r in cal], color="#3ddc97", marker="o", linewidth=2.0,
            markersize=5.5, label="Verifier AUC")
    ax2 = ax.twinx()
    ax2.plot(cx, [r["ece"] for r in cal], color="#ffb454", marker="s", linewidth=2.0,
             markersize=5.2, label="Verifier ECE")
    ax2.grid(False)
    ax.set_title("C. Verifier Ranking Quality & Calibration vs. Noise")
    ax.set_xlabel("Verifier Noise Std (sigma_v)")
    ax.set_ylabel("Ranking AUC", color="#3ddc97")
    ax2.set_ylabel("Expected Calibration Error", color="#ffb454")
    h1, l1 = ax.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, loc="center right", fontsize=7.2)

    iso = results["iso_compute"]
    ax = axes[1, 1]
    iso64 = [r for r in iso if r["budget_units"] == 64.0]
    order = [s for s in STRATEGIES]
    x_pos = np.arange(len(order))
    width = 0.36
    easy = [next(r for r in iso64 if r["strategy"] == s)["easy_accuracy"] * 100.0 for s in order]
    hard = [next(r for r in iso64 if r["strategy"] == s)["hard_accuracy"] * 100.0 for s in order]
    ax.bar(x_pos - width / 2, easy, width=width, color="#3ddc97", alpha=0.88, label="Easy regime")
    ax.bar(x_pos + width / 2, hard, width=width, color="#f87171", alpha=0.88, label="Hard regime")
    ax.set_xticks(x_pos)
    ax.set_xticklabels(["Pass@1", "Majority\nVote", "BoN\nOracle", "BoN\nVerifier", "Verify-\nthen-Vote"], fontsize=7.4)
    ax.set_ylim(0, 112)
    for xi, (e, h) in enumerate(zip(easy, hard)):
        ax.text(xi - width / 2, e + 1.5, f"{e:.1f}", ha="center", va="bottom", fontsize=6.8, color="#e9edf4")
        ax.text(xi + width / 2, h + 1.5, f"{h:.1f}", ha="center", va="bottom", fontsize=6.8, color="#e9edf4")
    ax.set_title("D. Difficulty Regimes at Iso-Compute (B=64 units)")
    ax.set_ylabel("Accuracy (%)")
    ax.legend(loc="upper right", fontsize=7.4)

    plt.tight_layout(rect=[0.0, 0.01, 1.0, 0.945])
    svg_path = out_dir / "chart_ttc_scaling.svg"
    png_path = out_dir / "chart_ttc_scaling.png"
    fig.savefig(svg_path, format="svg", metadata={"Date": None})
    fig.savefig(png_path, format="png", dpi=180, metadata={"Software": None})
    plt.close(fig)
    _annotate_svg_a11y(
        svg_path,
        "CS 28 — Test-time compute scaling curves and verifier calibration",
        "Four-panel figure comparing accuracy versus compute budget N, verifier noise sweep, AUC and ECE calibration curves, and easy vs hard regime accuracy at B=64 iso-compute.",
    )

    # ---- Chart 2: iso-compute frontier & cost decomposition ----
    fig2, (ax_l, ax_r) = plt.subplots(1, 2, figsize=(11.6, 4.6), dpi=180)
    fig2.suptitle(
        "CS 28: Verifier Economics — Iso-Compute Frontier & Cost Decomposition (seed=20261218)",
        fontsize=11.2, fontweight="bold", color="#e9edf4", y=0.98,
    )

    for strat in STRATEGIES:
        rows = sorted((r for r in iso if r["strategy"] == strat), key=lambda r: r["budget_units"])
        cx_ = [r["cost_units"] for r in rows]
        cy_ = [r["accuracy"] * 100.0 for r in rows]
        ls = "--" if strat == "best_of_n_oracle" else "-"
        ax_l.plot(cx_, cy_, color=colors[strat], marker=markers[strat], linestyle=ls,
                  linewidth=2.0, markersize=5.5, label=labels[strat])
        for r in rows:
            ax_l.annotate(f"N={r['n_used']}", (r["cost_units"], r["accuracy"] * 100.0),
                          textcoords="offset points", xytext=(4, 5), fontsize=6.4, color="#c2cbda")
    ax_l.set_xscale("log")
    ax_l.set_title("A. Iso-Compute Frontier: Accuracy vs. Total Compute Units")
    ax_l.set_xlabel("Total Compute Units (N x C_GEN [+ N x C_VER])")
    ax_l.set_ylabel("Accuracy (%)")
    ax_l.set_ylim(0, 105)
    ax_l.legend(loc="lower right", fontsize=6.9)

    strat64 = [s for s in STRATEGIES]
    x_pos = np.arange(len(strat64))
    gen_cost = []
    ver_cost = []
    for s in strat64:
        r = next(rr for rr in bs if rr["strategy"] == s and rr["n"] == 64)
        gen_cost.append(r["n"] * C_GEN)
        ver_cost.append(r["n"] * C_VER if r["uses_verifier"] else 0.0)
    ax_r.bar(x_pos, gen_cost, width=0.56, color="#38bdf8", label="Sampling cost (N x C_GEN)")
    ax_r.bar(x_pos, ver_cost, width=0.56, bottom=gen_cost, color="#ffb454", label="Verifier cost (N x C_VER)")
    for i, (g, v) in enumerate(zip(gen_cost, ver_cost)):
        ax_r.text(i, g + v + 2.0, f"{g + v:.0f}u", ha="center", va="bottom", fontsize=7.0, color="#e9edf4")
    short = ["Pass@1", "Majority\nVote", "BoN\nOracle", "BoN\nVerifier", "Verify-\nthen-Vote"]
    ax_r.set_xticks(x_pos)
    ax_r.set_xticklabels(short, fontsize=7.6)
    ax_r.set_ylim(0, max(g + v for g, v in zip(gen_cost, ver_cost)) * 1.22)
    ax_r.set_title("B. Compute Cost Decomposition at N=64")
    ax_r.set_ylabel("Compute Units")
    ax_r.legend(loc="upper left", fontsize=7.2)

    plt.tight_layout(rect=[0.0, 0.02, 1.0, 0.92])
    econ_svg = out_dir / "chart_verifier_economics.svg"
    econ_png = out_dir / "chart_verifier_economics.png"
    fig2.savefig(econ_svg, format="svg", metadata={"Date": None})
    fig2.savefig(econ_png, format="png", dpi=180, metadata={"Software": None})
    plt.close(fig2)
    _annotate_svg_a11y(
        econ_svg,
        "CS 28 — Verifier economics iso-compute frontier and cost decomposition",
        "Two-panel chart showing accuracy versus total compute units across five strategies and the stacked sampling versus verifier cost decomposition at N=64.",
    )

    return [svg_path.name, png_path.name, econ_svg.name, econ_png.name]


def main() -> int:
    parser = argparse.ArgumentParser(description="Run test-time compute strategy economics benchmark.")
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
    print(f"[CS 28] raw_sha256={results['raw_sha256'][:12]} total_wall_ms={results['total_wall_ms']}")
    print(
        f"  N=64 sigma=0.5 | pass@1={h['pass_at_1_accuracy']:.4f} "
        f"| majvote={h['majority_vote_n64_accuracy']:.4f} ({h['majority_vote_gain_over_pass1_pp_n64']:+.2f} pp) "
        f"| oracle={h['best_of_n_oracle_n64_accuracy']:.4f} "
        f"| BoN-verifier={h['best_of_n_verifier_n64_accuracy']:.4f} ({h['bon_verifier_gain_over_pass1_pp_n64']:+.2f} pp) "
        f"| verify-then-vote={h['verify_then_vote_n64_accuracy']:.4f} ({h['vtv_gain_over_majority_vote_pp_n64']:+.2f} pp vs majvote)"
    )
    print(
        f"  Verifier calib | AUC(sigma=0)={h['verifier_auc_noise_0']:.4f} "
        f"| AUC(sigma=2)={h['verifier_auc_noise_2']:.4f} "
        f"| ECE(sigma={BASE_NOISE})={h['verifier_ece_noise_base']:.4f}"
    )
    print(
        f"  Regimes        | easy pass@1={h['easy_pass1_accuracy']:.4f} "
        f"| hard pass@1={h['hard_pass1_accuracy']:.4f}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
