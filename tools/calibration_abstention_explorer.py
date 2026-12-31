#!/usr/bin/env python3
"""Hallucination-vs-abstention calibration explorer for the AI-eval portfolio.

Standalone, zero-dependency, OFFLINE generator. Builds a SYNTHETIC 240-item
labelled corpus, scores three confidence systems over the same labels, and
writes three artefacts into ``--out``:

* ``index.html``   - self-contained dark-mode page: inline accessible SVG,
  stat cards, summary table, reliability table, risk-coverage table,
  threshold table (the chart's real text alternative), the disclosed model
  and live citation URLs. No external resources of any kind.
* ``chart.svg``    - the two-panel accessible dark-mode SVG (reliability
  diagram + risk-coverage abstention trade-off), standalone.
* ``results.json`` - the corpus, the systems, per-bin reliability rows,
  risk-coverage points and AURC, threshold sweeps, anchors, citations.

THE CORPUS IS SYNTHETIC AND THE PAGE SAYS SO. 10 skill levels x 24 items;
level k has true probability p_k = (k + 0.5) / 10 and exactly
CORRECT_COUNTS[k] correct outcomes (whole-number counts, deterministic).
Three confidence systems read the SAME labels:

* ``calibrated``    conf = p        (ECE 0.0100, Brier 0.1675)
* ``overconfident`` conf = 0.5 + 0.5 * p   (ECE 0.2500, Brier 0.250625)
* ``blind``         conf = 0.90 constant   (ECE 0.4000, Brier 0.4100)

Risk-coverage: ordering by confidence descending (corpus-index tie-break);
calibrated and overconfident are rank-preserving transforms, so they share
one risk-coverage curve and one AURC - recalibration changes the meaning of
a threshold, not the ordering. The blind system has no discriminating
ranking, so it has no risk-coverage curve (its threshold answers all or
none).

Determinism law: nothing depends on the clock, the hostname or run order -
two generations are byte-identical.

CLI::

    python3 tools/calibration_abstention_explorer.py --out runs/calibration-abstention
    python3 tools/calibration_abstention_explorer.py --check runs/calibration-abstention
    python3 tools/calibration_abstention_explorer.py --out DIR --json

Exit codes: ``0`` clean, ``1`` --check mismatch, ``2`` usage/environment.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/calibration-abstention-explorer/v1"
DEFAULT_OUT = Path("runs/calibration-abstention")

N_LEVELS = 10
ITEMS_PER_LEVEL = 24
N_ITEMS = N_LEVELS * ITEMS_PER_LEVEL
CORRECT_COUNTS = (1, 4, 6, 8, 11, 13, 16, 18, 20, 23)
N_BINS = 10
TAU_GRID = [round(0.05 * i, 2) for i in range(21)]
SHOWN_TAUS = (0.50, 0.75, 0.90, 0.95)
BLIND_CONFIDENCE = 0.90

NATURE = (
    "SYNTHETIC - a disclosed deterministic model over a synthetic 240-item "
    "labelled corpus (10 probability levels x 24 items, whole-number correct "
    "counts); NOT a measurement of any real model"
)

SYSTEM_NAMES = ("calibrated", "overconfident", "blind")
SYSTEM_LABELS = {
    "calibrated": "Calibrated (confidence = true probability)",
    "overconfident": "Overconfident (0.5 + 0.5 x true probability)",
    "blind": "Confidence-blind (constant 0.90)",
}
SYSTEM_FORMULAS = {
    "calibrated": "conf = p",
    "overconfident": "conf = 0.5 + 0.5 * p",
    "blind": "conf = 0.90 (constant)",
}

CITATIONS = [
    ("I-CALM: Incentivizing Confidence-Aware Abstention for LLM Selective Prediction",
     "https://arxiv.org/html/2604.03904v2"),
    ("Grammars of Formal Uncertainty: When to Trust LLMs in Automated Reasoning Tasks",
     "https://arxiv.org/html/2505.20047v1"),
    ("Asking Is Not Enough: Protocol Sensitivity in LLM Confidence Calibration",
     "https://arxiv.org/html/2605.27752v1"),
    ("Are LLM Decisions Faithful to Verbal Confidence?",
     "https://aclanthology.org/2026.emnlp-main.759.pdf"),
    ("Adaptive ECE - Expected Calibration Error with adaptive binning",
     "https://insightful-data-lab.com/2025/08/22/adaptive-ece-expected-calibration-error-with-adaptive-binning/"),
    ("Calibration & Reliability Diagrams (interactive)",
     "https://nipunbatra.github.io/interactive-articles/calibration/"),
]

# Dark-mode palette. Every TEXT fill must clear WCAG AA (4.5:1) against the
# background; the test recomputes the ratios from these literals.
PAL = {
    "bg": "#12141c",
    "fg": "#e8eaf0",
    "muted": "#aab2c5",
    "grid": "#2a2f3d",
    "cal": "#7cc4ff",
    "over": "#ffb454",
    "blind": "#c8a2ff",
}

# Chart geometry (two panels stacked in one viewBox).
GEO = {
    "w": 880, "h": 840,
    "ml": 86, "mr": 58,
    # panel A (reliability)
    "a_top": 120, "a_bot": 388,
    # panel B (risk-coverage)
    "b_top": 520, "b_bot": 788,
}


# --------------------------------------------------------------------------
# The disclosed synthetic corpus
# --------------------------------------------------------------------------
def true_probability(level: int) -> float:
    """True probability of the level: (level + 0.5) / N_LEVELS."""
    return (level + 0.5) / N_LEVELS


def corpus() -> list[dict]:
    """240 deterministic labelled items: level k, p_k, y in {0,1}, index."""
    items = []
    for k in range(N_LEVELS):
        p = true_probability(k)
        m = CORRECT_COUNTS[k]
        for j in range(ITEMS_PER_LEVEL):
            items.append({
                "index": k * ITEMS_PER_LEVEL + j,
                "level": k,
                "p": p,
                "y": 1 if j < m else 0,
            })
    return items


def confidence(system: str, p: float) -> float:
    if system == "calibrated":
        return p
    if system == "overconfident":
        return 0.5 + 0.5 * p
    if system == "blind":
        return BLIND_CONFIDENCE
    raise ValueError(f"unknown system {system!r}")


def system_items(system: str, items: list[dict] | None = None) -> list[dict]:
    """Confidence/outcome pairs for one system over the shared labels."""
    items = corpus() if items is None else items
    return [{"index": it["index"], "level": it["level"],
             "confidence": confidence(system, it["p"]), "y": it["y"]}
            for it in items]


# --------------------------------------------------------------------------
# Metrics
# --------------------------------------------------------------------------
def _r(v: float, nd: int = 6) -> float:
    return round(float(v), nd)


def bin_stats(pairs: list[dict], n_bins: int = N_BINS) -> list[dict]:
    """Equal-width confidence bins: mean confidence and empirical accuracy."""
    acc = [{"count": 0, "conf_sum": 0.0, "correct": 0} for _ in range(n_bins)]
    for it in pairs:
        b = min(int(it["confidence"] * n_bins), n_bins - 1)
        acc[b]["count"] += 1
        acc[b]["conf_sum"] += it["confidence"]
        acc[b]["correct"] += it["y"]
    rows = []
    for b, a in enumerate(acc):
        if a["count"] == 0:
            continue
        rows.append({
            "bin": b,
            "lower": b / n_bins,
            "upper": (b + 1) / n_bins,
            "n": a["count"],
            "mean_confidence": _r(a["conf_sum"] / a["count"]),
            "accuracy": _r(a["correct"] / a["count"]),
        })
    return rows


def ece_and_mce(bins: list[dict], n: int = N_ITEMS) -> tuple[float, float]:
    gaps = [abs(b["accuracy"] - b["mean_confidence"]) for b in bins]
    ece = sum(b["n"] / n * g for b, g in zip(bins, gaps))
    return ece, max(gaps)


def brier(pairs: list[dict], n: int = N_ITEMS) -> float:
    return sum((it["confidence"] - it["y"]) ** 2 for it in pairs) / n


def rank_order(pairs: list[dict]) -> list[int]:
    """Outcomes ordered by confidence descending, corpus index ascending."""
    scored = sorted(pairs, key=lambda it: (-it["confidence"], it["index"]))
    return [it["y"] for it in scored]


def risk_coverage(order: list[int]) -> tuple[list[dict], float]:
    """Decile-coverage points + AURC = mean of per-item risk over k=1..N."""
    n = len(order)
    cum = 0
    risks: list[float] = []
    points: list[dict] = []
    for k, y in enumerate(order, 1):
        cum += y
        risks.append(1.0 - cum / k)
        if k % ITEMS_PER_LEVEL == 0:
            acc = cum / k
            points.append({
                "coverage": _r(k / n),
                "k": k,
                "answered": k,
                "selective_accuracy": _r(acc),
                "selective_error": _r(1.0 - acc),
                "hallucination_rate": _r(1.0 - acc),
            })
    return points, sum(risks) / n


def threshold_sweep(pairs: list[dict], taus: list[float]) -> list[dict]:
    """Abstain when confidence < tau. Coverage and selective error per tau."""
    rows = []
    for tau in taus:
        answered = [it for it in pairs if it["confidence"] >= tau]
        k = len(answered)
        if k == 0:
            rows.append({"tau": tau, "coverage": 0.0, "answered": 0,
                         "selective_accuracy": None, "selective_error": None,
                         "abstention_rate": 1.0})
            continue
        acc = sum(it["y"] for it in answered) / k
        rows.append({
            "tau": tau,
            "coverage": _r(k / N_ITEMS),
            "answered": k,
            "selective_accuracy": _r(acc),
            "selective_error": _r(1.0 - acc),
            "abstention_rate": _r(1.0 - k / N_ITEMS),
        })
    return rows


def build_systems() -> dict:
    items = corpus()
    out = {}
    for name in SYSTEM_NAMES:
        pairs = system_items(name, items)
        bins = bin_stats(pairs)
        ece, mce = ece_and_mce(bins)
        out[name] = {
            "label": SYSTEM_LABELS[name],
            "formula": SYSTEM_FORMULAS[name],
            "confidence_levels": [_r(confidence(name, true_probability(k)), 4)
                                  for k in range(N_LEVELS)],
            "ece": _r(ece),
            "mce": _r(mce),
            "brier": _r(brier(pairs)),
            "n_nonempty_bins": len(bins),
            "bins": bins,
        }
    return out


def build_risk_coverage() -> dict:
    items = corpus()
    cal = system_items("calibrated", items)
    over = system_items("overconfident", items)
    pts_c, aurc_c = risk_coverage(rank_order(cal))
    pts_o, aurc_o = risk_coverage(rank_order(over))
    identical = pts_c == pts_o and _r(aurc_c) == _r(aurc_o)
    return {
        "ordering": "confidence descending, corpus index ascending tie-break",
        "applies_to": ["calibrated", "overconfident"] if identical else
                      ["calibrated", "overconfident"],
        "rank_preserving_affine": identical,
        "points": pts_c,
        "aurc": _r(aurc_c),
        "aurc_by_system": {"calibrated": _r(aurc_c),
                           "overconfident": _r(aurc_o),
                           "blind": None},
        "blind_reason": (
            "constant confidence (0.90) carries no discriminating ranking: "
            "a threshold answers all items (coverage 100%, error 50%) or none "
            "(coverage 0%), so there is no risk-coverage curve to integrate"),
    }


def build_results() -> dict:
    systems = build_systems()
    rc = build_risk_coverage()
    items = corpus()
    sweeps = {name: threshold_sweep(system_items(name, items), TAU_GRID)
              for name in SYSTEM_NAMES}

    def sweep_row(name: str, tau: float) -> dict:
        return next(r for r in sweeps[name] if r["tau"] == tau)

    anchors = {
        "base_rate": _r(sum(it["y"] for it in items) / N_ITEMS),
        "ece_calibrated": systems["calibrated"]["ece"],
        "ece_overconfident": systems["overconfident"]["ece"],
        "ece_blind": systems["blind"]["ece"],
        "brier_calibrated": systems["calibrated"]["brier"],
        "brier_overconfident": systems["overconfident"]["brier"],
        "brier_blind": systems["blind"]["brier"],
        "selective_error_at_10pct_coverage": rc["points"][0]["selective_error"],
        "selective_error_at_full_coverage": rc["points"][-1]["selective_error"],
        "aurc": rc["aurc"],
        "tau_0_90_coverage_calibrated": sweep_row("calibrated", 0.90)["coverage"],
        "tau_0_90_coverage_overconfident": sweep_row("overconfident", 0.90)["coverage"],
        "tau_0_90_coverage_blind": sweep_row("blind", 0.90)["coverage"],
    }
    return {
        "schema": SCHEMA,
        "nature": NATURE,
        "corpus": {
            "n_items": N_ITEMS,
            "n_levels": N_LEVELS,
            "items_per_level": ITEMS_PER_LEVEL,
            "true_probabilities": [_r(true_probability(k), 4)
                                   for k in range(N_LEVELS)],
            "correct_counts": list(CORRECT_COUNTS),
            "outcome_rule": ("level k has true probability p_k=(k+0.5)/10; "
                             "items j=0..23, the first CORRECT_COUNTS[k] are "
                             "correct (y=1), the rest wrong (y=0)"),
            "base_rate": anchors["base_rate"],
        },
        "binning": {"n_bins": N_BINS,
                    "edges": [_r(b / N_BINS, 4) for b in range(N_BINS + 1)],
                    "scheme": "equal-width over [0, 1]; bin = min(int(conf*10), 9)"},
        "systems": systems,
        "risk_coverage": rc,
        "threshold_grid": TAU_GRID,
        "threshold_sweep": sweeps,
        "anchors": anchors,
        "citations": [{"title": t, "url": u} for t, u in CITATIONS],
    }


# --------------------------------------------------------------------------
# SVG (two panels, accessible, dark mode, shape-coded)
# --------------------------------------------------------------------------
def _attr(s: str) -> str:
    return (s.replace("&", "&amp;").replace("<", "&lt;")
             .replace(">", "&gt;").replace('"', "&quot;"))


def _px(v: float) -> float:
    x0 = GEO["ml"]
    x1 = GEO["w"] - GEO["mr"]
    return x0 + v * (x1 - x0)


def _py(panel: str, v: float) -> float:
    top = GEO["a_top"] if panel == "a" else GEO["b_top"]
    bot = GEO["a_bot"] if panel == "a" else GEO["b_bot"]
    return bot - v * (bot - top)


def _axes(panel: str, xlabel: str, ylabel: str) -> list[str]:
    x0, x1 = GEO["ml"], GEO["w"] - GEO["mr"]
    top = GEO["a_top"] if panel == "a" else GEO["b_top"]
    bot = GEO["a_bot"] if panel == "a" else GEO["b_bot"]
    s = []
    for t in (0, 25, 50, 75, 100):
        v = t / 100.0
        x, y = _px(v), _py(panel, v)
        s.append(f'<line x1="{x:.1f}" y1="{top}" x2="{x:.1f}" y2="{bot}" '
                 f'stroke="{PAL["grid"]}" stroke-width="1"/>')
        s.append(f'<line x1="{x0}" y1="{y:.1f}" x2="{x1}" y2="{y:.1f}" '
                 f'stroke="{PAL["grid"]}" stroke-width="1"/>')
        s.append(f'<text x="{x:.1f}" y="{bot + 18}" fill="{PAL["muted"]}" '
                 f'font-size="11" text-anchor="middle">{t}%</text>')
        s.append(f'<text x="{x0 - 8}" y="{y + 4:.1f}" fill="{PAL["muted"]}" '
                 f'font-size="11" text-anchor="end">{t}%</text>')
    s.append(f'<line x1="{x0}" y1="{bot}" x2="{x1}" y2="{bot}" '
             f'stroke="{PAL["muted"]}" stroke-width="1"/>')
    s.append(f'<line x1="{x0}" y1="{top}" x2="{x0}" y2="{bot}" '
             f'stroke="{PAL["muted"]}" stroke-width="1"/>')
    s.append(f'<text x="{(x0 + x1) / 2:.1f}" y="{bot + 38}" fill="{PAL["muted"]}" '
             f'font-size="12" text-anchor="middle">{_attr(xlabel)}</text>')
    s.append(f'<text x="22" y="{(top + bot) / 2:.1f}" fill="{PAL["muted"]}" '
             f'font-size="12" text-anchor="middle" '
             f'transform="rotate(-90 22 {(top + bot) / 2:.1f})">{_attr(ylabel)}</text>')
    return s


def build_svg(res: dict) -> str:
    w, h = GEO["w"], GEO["h"]
    s = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" '
        f'width="{w}" height="{h}" role="img" '
        f'aria-labelledby="cae-title cae-desc">',
        '<title id="cae-title">Calibration and abstention trade-off on a '
        'synthetic 240-item labelled corpus</title>',
        '<desc id="cae-desc">Two panels. Panel A, reliability diagram: '
        'predicted confidence (x) against empirical accuracy (y), with the '
        'dashed diagonal as perfect calibration. Overconfident points sit '
        'below the diagonal (claims high, delivers low); the blind system '
        'is one point at 90% confidence and 50% accuracy. Panel B, '
        'risk-coverage: coverage (items answered, x) against selective '
        'error (y) for the rank-preserving systems; the confidence-blind '
        'point sits at 100% coverage and 50% error. Markers are shape-coded, '
        'not colour-only: circle markers = calibrated, square markers = '
        'overconfident, diamond markers = confidence-blind.</desc>',
        f'<rect x="0" y="0" width="{w}" height="{h}" fill="{PAL["bg"]}"/>',
        f'<text x="30" y="32" fill="{PAL["fg"]}" font-size="18" '
        f'font-weight="700">Calibration vs abstention - synthetic 240-item '
        f'corpus</text>',
        f'<text x="30" y="54" fill="{PAL["muted"]}" font-size="12">'
        f'ECE: calibrated {res["systems"]["calibrated"]["ece"]:.4f} | '
        f'overconfident {res["systems"]["overconfident"]["ece"]:.4f} | '
        f'blind {res["systems"]["blind"]["ece"]:.4f}   -   '
        f'Brier: {res["systems"]["calibrated"]["brier"]:.4f} | '
        f'{res["systems"]["overconfident"]["brier"]:.4f} | '
        f'{res["systems"]["blind"]["brier"]:.4f}</text>',
    ]

    # ---- Panel A: reliability diagram ----
    s.append(f'<text x="{GEO["ml"]}" y="{GEO["a_top"] - 16}" '
             f'fill="{PAL["fg"]}" font-size="14" font-weight="700">'
             f'A - Reliability diagram: predicted confidence vs empirical '
             f'accuracy</text>')
    s += _axes("a", "predicted confidence (%)", "empirical accuracy (%)")
    s.append(f'<line x1="{_px(0):.1f}" y1="{_py("a", 0):.1f}" '
             f'x2="{_px(1):.1f}" y2="{_py("a", 1):.1f}" '
             f'stroke="{PAL["muted"]}" stroke-width="1.5" '
             f'stroke-dasharray="6 5"/>')
    # perfect calibration label near the diagonal
    s.append(f'<text x="{_px(0.62):.1f}" y="{_py("a", 0.70):.1f}" '
             f'fill="{PAL["muted"]}" font-size="11">dashed: perfect '
             f'calibration</text>')

    def rel_points(system: str) -> list[dict]:
        return res["systems"][system]["bins"]

    # calibrated: circle markers
    for b in rel_points("calibrated"):
        cx, cy = _px(b["mean_confidence"]), _py("a", b["accuracy"])
        s.append(f'<circle data-series="rel-cal" cx="{cx:.1f}" cy="{cy:.1f}" '
                 f'r="4.5" fill="{PAL["cal"]}" stroke="{PAL["bg"]}" '
                 f'stroke-width="1"/>')
    # overconfident: square markers
    for b in rel_points("overconfident"):
        cx, cy = _px(b["mean_confidence"]), _py("a", b["accuracy"])
        s.append(f'<rect data-series="rel-over" x="{cx - 4.5:.1f}" '
                 f'y="{cy - 4.5:.1f}" width="9" height="9" '
                 f'fill="{PAL["over"]}" stroke="{PAL["bg"]}" '
                 f'stroke-width="1"/>')
    # blind: diamond marker
    for b in rel_points("blind"):
        cx, cy = _px(b["mean_confidence"]), _py("a", b["accuracy"])
        s.append(f'<polygon data-series="rel-blind" '
                 f'points="{cx:.1f},{cy - 7:.1f} {cx + 7:.1f},{cy:.1f} '
                 f'{cx:.1f},{cy + 7:.1f} {cx - 7:.1f},{cy:.1f}" '
                 f'fill="{PAL["blind"]}" stroke="{PAL["bg"]}" '
                 f'stroke-width="1"/>')
    # legend (panel A bottom)
    ly = GEO["a_bot"] + 62
    s.append(f'<text x="{GEO["ml"]}" y="{ly + 4}" fill="{PAL["muted"]}" '
             f'font-size="12">shape-coded markers:</text>')
    lx = GEO["ml"] + 150
    s.append(f'<circle data-legend="cal" cx="{lx}" cy="{ly}" r="4.5" '
             f'fill="{PAL["cal"]}"/>')
    s.append(f'<text x="{lx + 12}" y="{ly + 4}" fill="{PAL["fg"]}" '
             f'font-size="12">circle = calibrated</text>')
    lx += 190
    s.append(f'<rect data-legend="over" x="{lx - 4}" y="{ly - 4}" width="9" '
             f'height="9" fill="{PAL["over"]}"/>')
    s.append(f'<text x="{lx + 12}" y="{ly + 4}" fill="{PAL["fg"]}" '
             f'font-size="12">square = overconfident</text>')
    lx += 205
    s.append(f'<polygon data-legend="blind" points="{lx},{ly - 7} '
             f'{lx + 7},{ly} {lx},{ly + 7} {lx - 7},{ly}" '
             f'fill="{PAL["blind"]}"/>')
    s.append(f'<text x="{lx + 12}" y="{ly + 4}" fill="{PAL["fg"]}" '
             f'font-size="12">diamond = confidence-blind</text>')

    # ---- Panel B: risk-coverage (abstention trade-off) ----
    s.append(f'<text x="{GEO["ml"]}" y="{GEO["b_top"] - 16}" '
             f'fill="{PAL["fg"]}" font-size="14" font-weight="700">'
             f'B - Risk-coverage: selective error vs coverage (abstention '
             f'trade-off)</text>')
    s += _axes("b", "coverage (% of items answered)", "selective error (%)")
    pts = res["risk_coverage"]["points"]
    poly = " ".join(f"{_px(p['coverage']):.1f},{_py('b', p['selective_error']):.1f}"
                    for p in pts)
    s.append(f'<polyline data-series="rc-line" points="{poly}" fill="none" '
             f'stroke="{PAL["cal"]}" stroke-width="2.5"/>')
    for p in pts:
        cx, cy = _px(p["coverage"]), _py("b", p["selective_error"])
        s.append(f'<circle data-series="rc-pt" cx="{cx:.1f}" cy="{cy:.1f}" '
                 f'r="3.5" fill="{PAL["cal"]}" stroke="{PAL["bg"]}" '
                 f'stroke-width="1"/>')
    # blind point: constant confidence -> only 100% coverage at 50% error
    cx, cy = _px(1.0), _py("b", 0.5)
    s.append(f'<polygon data-series="rc-blind" points="{cx:.1f},{cy - 7:.1f} '
             f'{cx + 7:.1f},{cy:.1f} {cx:.1f},{cy + 7:.1f} '
             f'{cx - 7:.1f},{cy:.1f}" fill="{PAL["blind"]}" '
             f'stroke="{PAL["bg"]}" stroke-width="1"/>')
    s.append(f'<text x="{cx - 12:.1f}" y="{cy - 12:.1f}" fill="{PAL["fg"]}" '
             f'font-size="11" text-anchor="end">blind: constant confidence '
             f'(no ranking)</text>')
    # annotations for the curve endpoints
    p0 = pts[0]
    ax, ay = _px(p0["coverage"]), _py("b", p0["selective_error"])
    s.append(f'<text x="{ax + 10:.1f}" y="{ay - 8:.1f}" fill="{PAL["fg"]}" '
             f'font-size="11">10% coverage -&gt; '
             f'{p0["selective_error"] * 100:.2f}% error</text>')
    p1 = pts[-1]
    bx, by = _px(p1["coverage"]), _py("b", p1["selective_error"])
    s.append(f'<text x="{bx - 8:.1f}" y="{by - 10:.1f}" fill="{PAL["fg"]}" '
             f'font-size="11" text-anchor="end">100% coverage -&gt; '
             f'{p1["selective_error"] * 100:.2f}% error</text>')
    s.append(f'<text x="{GEO["ml"]}" y="{GEO["h"] - 22}" fill="{PAL["muted"]}" '
             f'font-size="11">calibrated and overconfident share this curve '
             f'(rank-preserving); AURC {res["risk_coverage"]["aurc"]:.4f} - '
             f'synthetic corpus, disclosed model</text>')
    s.append('</svg>')
    return "\n".join(s) + "\n"


# --------------------------------------------------------------------------
# HTML (self-contained, text-alternative tables, no script)
# --------------------------------------------------------------------------
HTML_CSS = """
:root { color-scheme: dark; }
* { box-sizing: border-box; }
body { margin: 0; background: #12141c; color: #e8eaf0;
  font: 15px/1.55 system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; }
main { max-width: 960px; margin: 0 auto; padding: 28px 20px 60px; }
h1 { font-size: 28px; line-height: 1.2; margin: 0 0 8px; }
h2 { font-size: 18px; margin: 34px 0 10px; }
p.lede { color: #aab2c5; max-width: 78ch; }
.cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
  gap: 12px; margin: 18px 0; }
.card { background: #191c26; border: 1px solid #2a2f3d; border-radius: 10px;
  padding: 14px 16px; }
.card h3 { margin: 0 0 6px; font-size: 14px; font-weight: 600; }
.card .num { font-size: 22px; font-weight: 700; }
.card dl { display: grid; grid-template-columns: auto 1fr; gap: 2px 10px;
  margin: 8px 0 0; font-size: 13px; }
.card dt { color: #aab2c5; }
.card dd { margin: 0; font-variant-numeric: tabular-nums; }
figure { margin: 18px 0; }
figure svg { width: 100%; height: auto; border: 1px solid #2a2f3d;
  border-radius: 10px; }
figcaption { color: #aab2c5; font-size: 13px; margin-top: 8px; }
table { width: 100%; border-collapse: collapse; margin: 10px 0 4px;
  font-variant-numeric: tabular-nums; font-size: 13px; }
th, td { padding: 6px 8px; border-bottom: 1px solid #2a2f3d; text-align: right; }
th:first-child, td:first-child { text-align: left; }
thead th { color: #aab2c5; font-weight: 600; }
.note { color: #aab2c5; font-size: 13px; }
ul.cites { padding-left: 20px; }
ul.cites a, a { color: #7cc4ff; }
code { background: #191c26; padding: 1px 5px; border-radius: 4px;
  font-size: 13px; }
footer { margin-top: 36px; color: #aab2c5; font-size: 12px; }
"""


def _fmt(x, nd=4) -> str:
    return "-" if x is None else f"{x:.{nd}f}"


def _pct(x, nd=2) -> str:
    return "-" if x is None else f"{x * 100:.{nd}f}%"


def build_html(res: dict, svg: str) -> str:
    sys = res["systems"]
    rc = res["risk_coverage"]
    anchors = res["anchors"]
    cards = []
    for name in SYSTEM_NAMES:
        s = sys[name]
        aurc = rc["aurc_by_system"][name]
        cards.append(
            f'<div class="card"><h3>{_attr(s["label"])}</h3>'
            f'<div class="num">ECE {s["ece"]:.4f}</div>'
            f'<dl><dt>formula</dt><dd><code>{_attr(s["formula"])}</code></dd>'
            f'<dt>Brier</dt><dd>{s["brier"]:.6f}</dd>'
            f'<dt>MCE</dt><dd>{s["mce"]:.4f}</dd>'
            f'<dt>AURC</dt><dd>{_fmt(aurc)}</dd></dl></div>')

    # summary table
    rows = []
    for name in SYSTEM_NAMES:
        s = sys[name]
        aurc = rc["aurc_by_system"][name]
        rows.append(
            f'<tr><td>{_attr(name)}</td><td>{s["ece"]:.4f}</td>'
            f'<td>{s["mce"]:.4f}</td><td>{s["brier"]:.6f}</td>'
            f'<td>{_fmt(aurc)}</td><td>{s["n_nonempty_bins"]}</td></tr>')
    summary_table = (
        '<table><caption class="note">Summary metrics (synthetic corpus, '
        'N = 240)</caption><thead><tr><th>system</th><th>ECE</th><th>MCE</th>'
        '<th>Brier</th><th>AURC</th><th>non-empty bins</th></tr></thead>'
        '<tbody>' + "".join(rows) + '</tbody></table>')

    # reliability table (full text alternative for panel A)
    rows = []
    for name in SYSTEM_NAMES:
        for b in sys[name]["bins"]:
            rows.append(
                f'<tr><td>{_attr(name)}</td>'
                f'<td>{b["lower"]:.1f}-{b["upper"]:.1f}</td>'
                f'<td>{b["n"]}</td><td>{b["mean_confidence"]:.4f}</td>'
                f'<td>{b["accuracy"]:.4f}</td></tr>')
    rel_table = (
        '<table><caption class="note">Reliability bins: confidence range, '
        'items, mean confidence, empirical accuracy</caption>'
        '<thead><tr><th>system</th><th>bin</th><th>n</th>'
        '<th>mean confidence</th><th>accuracy</th></tr></thead>'
        '<tbody>' + "".join(rows) + '</tbody></table>')

    # risk-coverage table (full text alternative for panel B)
    rows = []
    for p in rc["points"]:
        rows.append(
            f'<tr><td>{p["coverage"] * 100:.0f}%</td><td>{p["answered"]}</td>'
            f'<td>{p["selective_accuracy"]:.4f}</td>'
            f'<td>{p["selective_error"]:.4f}</td>'
            f'<td>{p["hallucination_rate"]:.4f}</td></tr>')
    rc_table = (
        '<table><caption class="note">Risk-coverage deciles (calibrated and '
        'overconfident share the curve; the blind system has no ranking)'
        '</caption><thead><tr><th>coverage</th><th>answered</th>'
        '<th>selective accuracy</th><th>selective error</th>'
        '<th>hallucination rate</th></tr></thead>'
        '<tbody>' + "".join(rows) + '</tbody></table>')

    # threshold table
    rows = []
    for tau in SHOWN_TAUS:
        cells = [f'<td>{tau:.2f}</td>']
        for name in SYSTEM_NAMES:
            row = next(r for r in res["threshold_sweep"][name]
                       if r["tau"] == tau)
            cells.append(f'<td>{_pct(row["coverage"], 1)}</td>')
            cells.append(f'<td>{_pct(row["selective_error"], 2)}</td>')
        rows.append("<tr>" + "".join(cells) + "</tr>")
    thr_table = (
        '<table><caption class="note">Abstention threshold tau: abstain when '
        'confidence &lt; tau (coverage and selective error per system)'
        '</caption><thead><tr><th>tau</th>'
        '<th>cal coverage</th><th>cal error</th>'
        '<th>over coverage</th><th>over error</th>'
        '<th>blind coverage</th><th>blind error</th></tr></thead>'
        '<tbody>' + "".join(rows) + '</tbody></table>')

    cites = "".join(
        f'<li><a href="{_attr(u)}">{_attr(t)}</a> '
        f'<span class="note">({_attr(u)})</span></li>'
        for c in res["citations"] for t, u in [(c["title"], c["url"])])

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Calibration vs abstention explorer - AI-eval portfolio</title>
<style>{HTML_CSS}</style>
</head>
<body>
<main>
<header>
<h1>Calibration vs abstention explorer</h1>
<p class="lede">ECE, Brier and the abstention trade-off on a disclosed
<strong>synthetic</strong> 240-item labelled corpus. Downstream models are
graded by calibration (can the confidence numbers be trusted?) and by the
risk-coverage curve (does abstaining on low confidence cut hallucination?).</p>
</header>

<div class="cards">{''.join(cards)}</div>

<h2>The chart</h2>
<figure>{svg}<figcaption>Panel A plots predicted confidence against
empirical accuracy per equal-width bin (the dashed diagonal is perfect
calibration). Panel B plots selective error against coverage: abstaining
on the lowest-confidence items buys lower error at the cost of coverage.
Markers are shape-coded: circles = calibrated, squares = overconfident,
diamonds = confidence-blind.</figcaption></figure>

<h2>Metrics</h2>
{summary_table}

<h2>Reliability data (Panel A text alternative)</h2>
{rel_table}

<h2>Risk-coverage data (Panel B text alternative)</h2>
{rc_table}
<p class="note">AURC (area under the risk-coverage ordering) = {rc["aurc"]:.6f}.
Ordering: {_attr(rc["ordering"])}. {_attr(rc["blind_reason"])}.</p>

<h2>Abstention thresholds</h2>
{thr_table}

<h2>Model and disclosures</h2>
<p>{_attr(res["nature"])}.</p>
<p>Corpus: {res["corpus"]["n_levels"]} skill levels x
{res["corpus"]["items_per_level"]} items = {res["corpus"]["n_items"]} items.
Level k has true probability <code>p_k = (k + 0.5) / 10</code> and exactly
<code>CORRECT_COUNTS[k]</code> correct outcomes, whole-number counts
<code>[{', '.join(str(c) for c in res['corpus']['correct_counts'])}]</code>
(base rate {anchors["base_rate"]:.2f}). Confidence systems read the SAME
labels: <code>calibrated: conf = p</code>;
<code>overconfident: conf = 0.5 + 0.5 * p</code>;
<code>blind: conf = 0.90</code> constant.</p>
<p>Bins: {res["binning"]["n_bins"]} equal-width confidence bins over [0, 1].
<code>ECE = sum_b (n_b / N) * |accuracy_b - mean_confidence_b|</code>;
<code>MCE = max_b |accuracy_b - mean_confidence_b|</code>;
<code>Brier = mean((conf - y)^2)</code>. Abstention rule: abstain when
confidence &lt; tau.</p>
<p>Re-derive the anchors: calibrated ECE {anchors["ece_calibrated"]:.4f} /
Brier {anchors["brier_calibrated"]:.4f}; overconfident ECE
{anchors["ece_overconfident"]:.4f} / Brier
{anchors["brier_overconfident"]:.4f}; blind ECE {anchors["ece_blind"]:.4f} /
Brier {anchors["brier_blind"]:.4f}. At 10% coverage the selective error is
{anchors["selective_error_at_10pct_coverage"] * 100:.2f}%; at full coverage
it returns to the base rate {anchors["selective_error_at_full_coverage"] * 100:.2f}%.
The overconfident threshold tau=0.90 answers
{anchors["tau_0_90_coverage_overconfident"] * 100:.0f}% of items while the
calibrated threshold tau=0.90 answers
{anchors["tau_0_90_coverage_calibrated"] * 100:.0f}%: recalibration changes
the meaning of a threshold, not the ordering.</p>

<h2>Citations</h2>
<ul class="cites">{cites}</ul>

<p class="note">See also: <a href="../context-cache-explorer/index.html">the
cache-economics explorer</a> (wave 53) and <a href="../../site/tradeoff-calculator.html">the tradeoff
calculator</a>.</p>

<footer>Generated offline by <code>tools/calibration_abstention_explorer.py</code>
- zero dependencies, deterministic (no clock fields). Schema
<code>{SCHEMA}</code>.</footer>
</main>
</body>
</html>
"""


# --------------------------------------------------------------------------
# Render / CLI
# --------------------------------------------------------------------------
def render_all() -> dict[str, str]:
    res = build_results()
    svg = build_svg(res)
    html = build_html(res, svg)
    results = json.dumps(res, indent=1, sort_keys=False) + "\n"
    return {"chart.svg": svg, "index.html": html, "results.json": results}


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Calibration vs abstention explorer (offline, synthetic).")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT,
                    help="output directory (default: %(default)s)")
    ap.add_argument("--check", type=Path, default=None, metavar="DIR",
                    help="verify an existing directory against a fresh render")
    ap.add_argument("--json", action="store_true",
                    help="print a machine summary to stdout")
    try:
        args = ap.parse_args(argv)
    except SystemExit as exc:
        return 2 if exc.code else 0

    fresh = render_all()
    if args.check is not None:
        bad = []
        for name, text in fresh.items():
            p = args.check / name
            if not p.is_file():
                bad.append(f"missing {name}")
            elif p.read_text(encoding="utf-8") != text:
                bad.append(f"mismatch {name}")
        if bad:
            print("CHECK FAILED: " + "; ".join(bad), file=sys.stderr)
            return 1
        print(f"check ok: {args.check} matches a fresh render "
              f"({len(fresh)} files)")
        return 0

    out = args.out
    out.mkdir(parents=True, exist_ok=True)
    files = {}
    for name, text in fresh.items():
        p = out / name
        p.write_text(text, encoding="utf-8")
        files[name] = {"bytes": p.stat().st_size, "sha256": sha256_file(p)}
    res = build_results()
    summary = {
        "schema": SCHEMA,
        "out": str(out),
        "files": files,
        "metrics": {n: {"ece": res["systems"][n]["ece"],
                        "brier": res["systems"][n]["brier"]}
                    for n in SYSTEM_NAMES},
        "anchors": res["anchors"],
    }
    if args.json:
        print(json.dumps(summary, sort_keys=True))
    else:
        print(f"wrote {len(files)} files to {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
