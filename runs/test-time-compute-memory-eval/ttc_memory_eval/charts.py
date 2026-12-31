"""Publication-grade PNG + SVG chart generator for Experiment A & Experiment B.

Produces three high-DPI dual-format (`*.svg` and `*.png`) visual figures inside `charts/`:
  1. `ttc_pareto_frontier.{svg,png}`
  2. `context_rot_and_tool_recovery.{svg,png}`
  3. `ttc_domain_breakdown.{svg,png}`

Uses deterministic SVG hashing (`svg.hashsalt`) so consecutive replay runs produce
reproducible, clean publication vectors.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


import re as _re
from xml.sax.saxutils import escape as _xml_escape

# Obsidian dark telemetry palette matching site/style.css (colorblind-safe accents)
PALETTE = {
    "bg": "#0f1319",
    "panel": "#141922",
    "grid": "#242c38",
    "ink": "#e9edf4",
    "muted": "#c2cbda",
    "greedy": "#94a3b8",
    "majority": "#ffb454",     # Amber
    "verifier": "#5b9dff",     # Cobalt Accent
    "oracle": "#a78bfa",       # Violet
    "raw": "#f87171",          # Coral Red
    "compacted": "#3ddc97",    # Emerald
    "accent": "#38bdf8",
}

_SVG_META = {
    "ttc_pareto_frontier": (
        "Experiment A — Test-time compute Pareto frontier and cost per correct answer",
        "Two-panel chart plotting accuracy against mean total tokens for greedy pass@1, majority@k, verifier-guided Best-of-N, and oracle pass@k alongside expected tokens per solved task.",
    ),
    "context_rot_and_tool_recovery": (
        "Experiment B — Context-rot decay and tool-error recovery cost",
        "Two-panel figure showing state retention exact match and per-field accuracy from 2k to 32k tokens for raw vs compacted scratchpad history, plus token cost per recovered tool-error episode.",
    ),
    "ttc_domain_breakdown": (
        "Experiment A — Domain scaling breakdown and failure-mode anatomy",
        "Two-panel chart comparing coding, math, and reasoning accuracy at k=4 across strategies alongside counts of failed candidate samples by failure mode.",
    ),
}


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


def _configure_style() -> None:
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 9.5,
            "axes.titlesize": 11,
            "axes.titleweight": "bold",
            "axes.labelsize": 9.5,
            "axes.edgecolor": "#2f3947",
            "axes.labelcolor": PALETTE["muted"],
            "axes.titlecolor": PALETTE["ink"],
            "axes.facecolor": PALETTE["panel"],
            "text.color": PALETTE["ink"],
            "xtick.color": "#98a6bc",
            "ytick.color": "#98a6bc",
            "figure.facecolor": PALETTE["bg"],
            "savefig.facecolor": PALETTE["bg"],
            "savefig.edgecolor": "#2f3947",
            "grid.color": PALETTE["grid"],
            "grid.linestyle": "--",
            "grid.linewidth": 0.7,
            "patch.edgecolor": "#2f3947",
            "legend.facecolor": "#1a2029",
            "legend.edgecolor": "#2f3947",
            "legend.labelcolor": PALETTE["ink"],
            "svg.fonttype": "none",
            "svg.hashsalt": "ttc-memory-eval-20261218",
        }
    )


def _save_dual(fig: plt.Figure, out_dir: Path, stem: str) -> Dict[str, str]:
    out_dir.mkdir(parents=True, exist_ok=True)
    svg_path = out_dir / f"{stem}.svg"
    png_path = out_dir / f"{stem}.png"
    fig.savefig(svg_path, format="svg", bbox_inches="tight", metadata={"Date": None})
    fig.savefig(png_path, format="png", dpi=160, bbox_inches="tight", metadata={"Software": None})
    plt.close(fig)
    title, desc = _SVG_META.get(stem, (stem.replace("_", " "), f"Benchmark chart {stem}"))
    _annotate_svg_a11y(svg_path, title, desc)
    return {"svg": str(svg_path), "png": str(png_path)}


def plot_ttc_pareto(ttc: Dict[str, Any], out_dir: Path) -> Dict[str, str]:
    """Figure 1: TTC Accuracy vs Total Tokens Pareto Frontier + Cost-per-Correct Comparison."""
    _configure_style()
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 5.2), gridspec_kw={"width_ratios": [1.25, 1.0]})

    strats = ttc["strategies"]
    by_name = {s["strategy"]: s for s in strats}

    # --- Left Panel: Accuracy vs Mean Total Tokens ---
    # Gather curves
    pass1 = by_name.get("sampled_pass@1")
    greedy = by_name.get("greedy_pass@1")

    maj_pts = ([pass1] if pass1 else []) + sorted(
        [s for s in strats if s["family"] == "majority"], key=lambda x: x["k"]
    )
    bon_pts = ([pass1] if pass1 else []) + sorted(
        [s for s in strats if s["family"] == "verifier_bon"], key=lambda x: x["k"]
    )
    ora_pts = ([pass1] if pass1 else []) + sorted(
        [s for s in strats if s["family"] == "oracle"], key=lambda x: x["k"]
    )

    def _plot_curve(pts: List[Dict[str, Any]], color: str, marker: str, label: str, ls: str = "-", lw: float = 2.2) -> None:
        if not pts:
            return
        xs = [p["mean_total_tokens"] for p in pts]
        ys = [p["accuracy"] * 100.0 for p in pts]
        yerr_lo = [max(0.0, (p["accuracy"] - p["ci_low"]) * 100.0) for p in pts]
        yerr_hi = [max(0.0, (p["ci_high"] - p["accuracy"]) * 100.0) for p in pts]
        ax1.plot(xs, ys, color=color, marker=marker, linestyle=ls, linewidth=lw, markersize=7, label=label, zorder=4)
        ax1.fill_between(
            xs,
            [y - lo for y, lo in zip(ys, yerr_lo)],
            [y + hi for y, hi in zip(ys, yerr_hi)],
            color=color,
            alpha=0.10,
            zorder=2,
        )

    _plot_curve(ora_pts, PALETTE["oracle"], "^", "Oracle pass@k (diversity ceiling)", ls=":", lw=1.8)
    _plot_curve(bon_pts, PALETTE["verifier"], "o", "Verifier-Guided Best-of-N (non-oracle)", ls="-", lw=2.6)
    _plot_curve(maj_pts, PALETTE["majority"], "s", "Naive Majority@k (self-consistency)", ls="--", lw=2.2)

    if greedy:
        ax1.scatter(
            [greedy["mean_total_tokens"]],
            [greedy["accuracy"] * 100.0],
            color=PALETTE["greedy"],
            marker="D",
            s=70,
            zorder=5,
            label="Greedy pass@1 (temp=0.0)",
        )
        ax1.annotate(
            f"Greedy\n{greedy['accuracy']*100:.1f}%",
            (greedy["mean_total_tokens"], greedy["accuracy"] * 100.0),
            textcoords="offset points",
            xytext=(8, -18),
            fontsize=8,
            color=PALETTE["greedy"],
            fontweight="bold",
        )

    # Annotate k=4 Pareto knee verifier lift + k=8 endpoints
    maj4 = by_name.get("majority@4")
    bon4 = by_name.get("verifier_bon@4")
    if maj4 and bon4:
        gap4_pp = (bon4["accuracy"] - maj4["accuracy"]) * 100.0
        x4 = bon4["mean_total_tokens"]
        if abs(gap4_pp) >= 1.0:
            ax1.annotate(
                f"k=4 Pareto knee:\nBoN@4 {bon4['accuracy']*100:.1f}% vs Maj@4 {maj4['accuracy']*100:.1f}%\n(+{gap4_pp:.1f} pp verifier lift)",
                xy=(x4, bon4["accuracy"] * 100.0),
                xytext=(x4 - 900, bon4["accuracy"] * 100.0 + 16.0),
                fontsize=7.8,
                fontweight="bold",
                color=PALETTE["ink"],
                bbox={"boxstyle": "round,pad=0.28", "fc": "#1a2029", "ec": PALETTE["verifier"], "alpha": 0.94},
                arrowprops={"arrowstyle": "->", "color": PALETTE["verifier"], "lw": 1.2},
            )

    maj8 = by_name.get("majority@8")
    bon8 = by_name.get("verifier_bon@8")
    if maj8 and bon8:
        x8 = bon8["mean_total_tokens"]
        ax1.annotate(
            f"BoN@8: {bon8['accuracy']*100:.1f}%",
            (x8, bon8["accuracy"] * 100.0),
            textcoords="offset points",
            xytext=(-58, 9),
            fontsize=8.3,
            color=PALETTE["verifier"],
            fontweight="bold",
        )
        ax1.annotate(
            f"Maj@8: {maj8['accuracy']*100:.1f}%",
            (maj8["mean_total_tokens"], maj8["accuracy"] * 100.0),
            textcoords="offset points",
            xytext=(-58, -16),
            fontsize=8.3,
            color=PALETTE["majority"],
            fontweight="bold",
        )

    ax1.set_title("A. Test-Time Compute Scaling Frontier (Qwen4-35B-A3B)")
    ax1.set_xlabel("Mean Total Tokens per Task (Prompt + Completion)")
    ax1.set_ylabel("Hidden-Suite Accuracy (%)")
    ax1.set_ylim(0, 105)
    ax1.grid(True)
    ax1.legend(loc="lower right", fontsize=8, framealpha=0.92)

    # --- Right Panel: Cost per Correct Answer (Tokens / Solved Task) ---
    order = ["greedy_pass@1", "sampled_pass@1", "majority@4", "verifier_bon@4", "majority@8", "verifier_bon@8"]
    present = [by_name[k] for k in order if k in by_name]
    labels = [p["strategy"].replace("_", "\n") for p in present]
    tpc = [p["tokens_per_correct"] or 0.0 for p in present]
    accs = [p["accuracy"] * 100.0 for p in present]
    colors = [
        PALETTE["greedy"] if p["family"] == "greedy"
        else PALETTE["muted"] if p["family"] == "pass@1"
        else PALETTE["majority"] if p["family"] == "majority"
        else PALETTE["verifier"]
        for p in present
    ]

    x = np.arange(len(present))
    bars = ax2.bar(x, tpc, color=colors, width=0.58, edgecolor="#2f3947", linewidth=0.6, alpha=0.9)
    for bar, val, acc in zip(bars, tpc, accs):
        ax2.text(
            bar.get_x() + bar.get_width() / 2.0,
            val + max(tpc) * 0.02,
            f"{int(round(val)):,}\n({acc:.0f}%)",
            ha="center",
            va="bottom",
            fontsize=7.8,
            fontweight="bold",
            color=PALETTE["ink"],
        )

    ax2.set_title("B. Cost-per-Correct-Answer (Lower = More Token-Efficient)")
    ax2.set_xticks(x)
    ax2.set_xticklabels(labels, fontsize=8)
    ax2.set_ylabel("Expected Tokens per Solved Task")
    ax2.set_ylim(0, max(tpc) * 1.24 if tpc else 100)
    ax2.grid(True, axis="y")

    fig.suptitle(
        f"Experiment A: Test-Time Compute Pareto Frontier — {ttc['n_tasks']} Verifiable Tasks x N={ttc['n_samples_per_task']} Samples ($0.00 Local Toad Cluster)",
        fontsize=11.5,
        fontweight="bold",
        y=1.02,
        color=PALETTE["ink"],
    )
    fig.tight_layout()
    return _save_dual(fig, out_dir, "ttc_pareto_frontier")


def plot_context_rot_and_tool_recovery(mem: Dict[str, Any], out_dir: Path) -> Dict[str, str]:
    """Figure 2: Context-Rot Decay (2k -> 32k) + Tool-Error Recovery Comparison."""
    _configure_style()
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 5.2), gridspec_kw={"width_ratios": [1.15, 1.0]})

    # --- Left Panel: Context-Rot Decay 2k -> 32k ---
    cr = mem["context_rot"]
    buckets = cr["buckets"]
    b_labels = [f"{b // 1024}k" for b in buckets]
    x = np.arange(len(buckets))

    raw_exact = [cr["by_bucket"][str(b)]["raw_full_history"]["full_exact_match"] * 100.0 for b in buckets]
    raw_field = [cr["by_bucket"][str(b)]["raw_full_history"]["field_accuracy"] * 100.0 for b in buckets]
    cmp_exact = [cr["by_bucket"][str(b)]["compacted_scratchpad"]["full_exact_match"] * 100.0 for b in buckets]
    cmp_field = [cr["by_bucket"][str(b)]["compacted_scratchpad"]["field_accuracy"] * 100.0 for b in buckets]

    ax1.plot(x, cmp_exact, color=PALETTE["compacted"], marker="o", lw=2.6, markersize=7, label="Compacted Scratchpad — Full Exact Match")
    ax1.plot(x, cmp_field, color=PALETTE["compacted"], marker="o", lw=1.4, ls="--", alpha=0.65, label="Compacted Scratchpad — Per-Field Acc")
    ax1.plot(x, raw_exact, color=PALETTE["raw"], marker="s", lw=2.6, markersize=7, label="Raw Full-History — Full Exact Match")
    ax1.plot(x, raw_field, color=PALETTE["raw"], marker="s", lw=1.4, ls="--", alpha=0.65, label="Raw Full-History — Per-Field Acc")

    for xi, r_v, c_v in zip(x, raw_exact, cmp_exact):
        ax1.annotate(f"{c_v:.0f}%", (xi, c_v), textcoords="offset points", xytext=(0, 8), ha="center", fontsize=8, color=PALETTE["compacted"], fontweight="bold")
        ax1.annotate(f"{r_v:.0f}%", (xi, r_v), textcoords="offset points", xytext=(0, -14), ha="center", fontsize=8, color=PALETTE["raw"], fontweight="bold")

    # Annotate token compression at 32k
    b32 = cr["by_bucket"][str(buckets[-1])]
    raw_tok_32 = b32["raw_full_history"]["mean_total_tokens"]
    cmp_tok_32 = b32["compacted_scratchpad"]["mean_total_tokens"]
    ratio = raw_tok_32 / max(1.0, cmp_tok_32)
    ax1.text(
        0.03,
        0.05,
        f"At {b_labels[-1]} horizon:\nRaw: {int(raw_tok_32):,} tok  vs  Compacted: {int(cmp_tok_32):,} tok ({ratio:.1f}x reduction)",
        transform=ax1.transAxes,
        fontsize=8,
        color=PALETTE["ink"],
        bbox={"boxstyle": "round,pad=0.3", "fc": "#1a2029", "ec": "#2f3947", "alpha": 0.94},
    )

    ax1.set_title("A. Multi-Turn Context-Rot Decay Across Context Lengths")
    ax1.set_xticks(x)
    ax1.set_xticklabels(b_labels)
    ax1.set_xlabel("Session Context Horizon (Target Tokens)")
    ax1.set_ylabel("State Retention Accuracy (%)")
    ax1.set_ylim(-5, 112)
    ax1.grid(True)
    ax1.legend(loc="lower left", bbox_to_anchor=(0.0, 0.18), fontsize=7.8, framealpha=0.92)

    # --- Right Panel: Tool-Error Recovery Cost-per-Recovered-Episode & Recovery Rate ---
    tr = mem["tool_recovery"]
    classes = [
        ("schema_drift_validation", "Schema\nDrift"),
        ("optimistic_lock_etag", "Stale ETag\nLock"),
        ("rate_limit_pagination", "429 Rate\n& Cursor"),
        ("transactional_rollback", "Tx Freeze\nRollback"),
    ]
    cx = np.arange(len(classes))
    width = 0.35
    raw_toks = [tr["by_error_class"][c[0]]["raw_unstructured"]["mean_tokens"] for c in classes]
    sp_toks = [tr["by_error_class"][c[0]]["structured_error_scratchpad"]["mean_tokens"] for c in classes]
    raw_rec = [tr["by_error_class"][c[0]]["raw_unstructured"]["recovery_rate"] * 100.0 for c in classes]
    sp_rec = [tr["by_error_class"][c[0]]["structured_error_scratchpad"]["recovery_rate"] * 100.0 for c in classes]

    b1 = ax2.bar(cx - width / 2, raw_toks, width=width, color=PALETTE["raw"], alpha=0.85, edgecolor="#2f3947", lw=0.6, label="Raw Unstructured History")
    b2 = ax2.bar(cx + width / 2, sp_toks, width=width, color=PALETTE["compacted"], alpha=0.90, edgecolor="#2f3947", lw=0.6, label="Structured Error-Scratchpad")

    max_h = max(raw_toks + sp_toks + [100.0])
    for bar, tok, rec in zip(b1, raw_toks, raw_rec):
        ax2.text(
            bar.get_x() + bar.get_width() / 2.0,
            tok + max_h * 0.02,
            f"{int(round(tok)):,}\n({rec:.0f}%)",
            ha="center",
            va="bottom",
            fontsize=7.6,
            fontweight="bold",
            color=PALETTE["raw"],
        )
    for bar, tok, rec in zip(b2, sp_toks, sp_rec):
        ax2.text(
            bar.get_x() + bar.get_width() / 2.0,
            tok + max_h * 0.02,
            f"{int(round(tok)):,}\n({rec:.0f}%)",
            ha="center",
            va="bottom",
            fontsize=7.6,
            fontweight="bold",
            color=PALETTE["compacted"],
        )

    raw_tot = tr["summary"]["raw_unstructured"]
    sp_tot = tr["summary"]["structured_error_scratchpad"]
    tok_ratio = raw_tot["mean_tokens_per_episode"] / max(1.0, sp_tot["mean_tokens_per_episode"])
    ax2.text(
        0.03,
        0.95,
        f"Both regimes: {raw_tot['recovery_rate']*100:.0f}% recovery, 0 repeat-errors\n"
        f"Scratchpad cuts cost {tok_ratio:.2f}x ({int(raw_tot['mean_tokens_per_episode']):,} -> {int(sp_tot['mean_tokens_per_episode']):,} tok/ep)",
        transform=ax2.transAxes,
        ha="left",
        va="top",
        fontsize=7.8,
        fontweight="bold",
        color=PALETTE["ink"],
        bbox={"boxstyle": "round,pad=0.3", "fc": "#1a2029", "ec": "#2f3947", "alpha": 0.94},
    )

    ax2.set_title("B. Tool-Error Recovery Cost per Episode (with Recovery %)")
    ax2.set_xticks(cx)
    ax2.set_xticklabels([c[1] for c in classes], fontsize=8.5)
    ax2.set_ylabel("Mean Total Tokens per Recovered Episode")
    ax2.set_ylim(0, max_h * 1.28)
    ax2.grid(True, axis="y")
    ax2.legend(loc="upper left", bbox_to_anchor=(0.01, 0.80), fontsize=7.8, framealpha=0.92)

    fig.suptitle(
        "Experiment B: Long-Horizon Agentic Memory (Context-Rot 2k->32k) & Tool-Error Recovery Decay",
        fontsize=11.5,
        fontweight="bold",
        y=1.02,
        color=PALETTE["ink"],
    )
    fig.tight_layout()
    return _save_dual(fig, out_dir, "context_rot_and_tool_recovery")


def plot_domain_and_failures(ttc: Dict[str, Any], out_dir: Path) -> Dict[str, str]:
    """Figure 3: Domain Scaling Breakdown (Coding/Math/Reasoning) + Failure-Mode Anatomy."""
    _configure_style()
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 4.9), gridspec_kw={"width_ratios": [1.15, 1.0]})

    domains = ["coding", "math", "reasoning"]
    dom_labels = ["Coding\n(Executable Sandbox)", "Math\n(Algebraic / CRT)", "Reasoning\n(CSP / Logic / DAG)"]
    ds = ttc["domain_summary"]

    x = np.arange(len(domains))
    w = 0.19
    series = [
        ("Sampled pass@1", [ds[d]["sampled_pass_at_1"] * 100.0 for d in domains], PALETTE["greedy"]),
        ("Majority@4", [ds[d]["majority_at_4"] * 100.0 for d in domains], PALETTE["majority"]),
        ("Verifier BoN@4", [ds[d]["verifier_bon_at_4"] * 100.0 for d in domains], PALETTE["verifier"]),
        ("Oracle pass@8", [ds[d]["oracle_pass_at_8"] * 100.0 for d in domains], PALETTE["oracle"]),
    ]

    for idx, (label, vals, col) in enumerate(series):
        offset = (idx - 1.5) * w
        bars = ax1.bar(x + offset, vals, width=w, color=col, edgecolor="#2f3947", lw=0.5, label=label)
        for bar, v in zip(bars, vals):
            ax1.text(
                bar.get_x() + bar.get_width() / 2.0,
                v + 1.5,
                f"{v:.0f}",
                ha="center",
                va="bottom",
                fontsize=7.3,
                fontweight="bold",
                color=PALETTE["ink"],
            )

    ax1.set_title("A. Domain Scaling at k=4 Pareto Knee (Majority@4 vs Verifier BoN@4)")
    ax1.set_xticks(x)
    ax1.set_xticklabels(dom_labels, fontsize=8.5)
    ax1.set_ylabel("Accuracy (%)")
    ax1.set_ylim(0, 114)
    ax1.grid(True, axis="y")
    ax1.legend(loc="upper right", fontsize=8, ncol=2, framealpha=0.92)

    # --- Right Panel: Failure-Mode Anatomy ---
    fm = ttc.get("global_failure_modes", {})
    top_items = list(fm.items())[:8]
    if top_items:
        f_labels = [k.replace("_", " ") for k, _ in reversed(top_items)]
        f_vals = [v for _, v in reversed(top_items)]
        y = np.arange(len(f_labels))
        bars = ax2.barh(y, f_vals, color="#5b9dff", alpha=0.85, edgecolor="#2f3947", lw=0.5)
        for bar, v in zip(bars, f_vals):
            ax2.text(
                v + max(f_vals) * 0.02,
                bar.get_y() + bar.get_height() / 2.0,
                str(v),
                va="center",
                ha="left",
                fontsize=8.2,
                fontweight="bold",
                color=PALETTE["ink"],
            )
        ax2.set_yticks(y)
        ax2.set_yticklabels(f_labels, fontsize=8.2)
        ax2.set_xlim(0, max(f_vals) * 1.18)
    ax2.set_title("B. Experiment A Failure-Mode Counts (Across All N=8 Samples)")
    ax2.set_xlabel("Failed Candidate Samples")
    ax2.grid(True, axis="x")

    fig.suptitle(
        "Experiment A Deep-Dive: Domain Verifier Lift & Stochastic Candidate Failure Taxonomy",
        fontsize=11.5,
        fontweight="bold",
        y=1.02,
        color=PALETTE["ink"],
    )
    fig.tight_layout()
    return _save_dual(fig, out_dir, "ttc_domain_breakdown")


def generate_all_charts(ttc: Dict[str, Any], mem: Dict[str, Any], out_dir: Path) -> Dict[str, Dict[str, str]]:
    return {
        "ttc_pareto_frontier": plot_ttc_pareto(ttc, out_dir),
        "context_rot_and_tool_recovery": plot_context_rot_and_tool_recovery(mem, out_dir),
        "ttc_domain_breakdown": plot_domain_and_failures(ttc, out_dir),
    }
