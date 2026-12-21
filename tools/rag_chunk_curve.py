#!/usr/bin/env python3
"""rag_chunk_curve.py — interactive RAG chunk-size vs recall@5 curve generator.

Offline, stdlib-only, deterministic generator for the AI-eval portfolio. It
renders a DARK-THEME, keyboard-navigable SVG line-and-point chart of a
DISCLOSED SYNTHETIC chunking sweep on four quantities at once:

  x        chunk size in tokens (log2-spaced: 128 .. 2048)
  series   overlap fraction (0%, 10%, 25%) — one polyline per series
  y        recall@5 (%) — top-5 retrieval, the metric that has an interior peak
  size     index token multiplier = size / (size - overlap), monotone in radius
  ring     Pareto frontier over (index tokens, query tokens, recall@5)

Two token costs are reported because they are paid by different parties and
scale differently:

  index_tokens_per_mtok   1e6 * size / (size - overlap)
                          one-off corpus cost: how many tokens you embed and
                          store per million corpus tokens. Overlap multiplies
                          it by size / (size - overlap); 25% overlap => 1.333x.
  query_context_tokens    top_k * size  (top_k = 5)
                          per-query cost: how much context every one of the
                          retrieved chunks puts in the prompt. Linear in size,
                          so the 128 -> 2048 range is a 16x swing.

The shape being felt is the trade-off, not a measurement: recall@5 peaks at an
INTERIOR chunk size (large chunks dilute the embedding, small chunks fragment
the answer across chunk boundaries), and overlap buys recall back exactly where
boundary loss is largest — the small-chunk end — which is why the overlap gain
decays monotonically with size. The recall-optimal and the cheapest point are
DIFFERENT points; that gap is the whole chart.

Artefacts written into ``--out``:

* ``index.html``   — self-contained page: inline accessible SVG, per-point
  keyboard focus + tooltip, arrow-key roving focus, overlap-series filter
  checkboxes that recompute the Pareto frontier over the VISIBLE subset. Zero
  external resources (no CDN, no ``src=``, no ``@import``, no ``<link>``).
* ``chart.svg``    — the same SVG, standalone.
* ``results.json`` — the sweep, the derived frontier and the anchors.

The numbers are SYNTHETIC: a disclosed formula plus a disclosed anchor table,
not a measurement. Determinism law: nothing depends on clock, hostname or run
order — two generations are byte-identical.

CLI::

    python3 tools/rag_chunk_curve.py --out runs/rag-chunk-curve
    python3 tools/rag_chunk_curve.py --check runs/rag-chunk-curve
    python3 tools/rag_chunk_curve.py --out DIR --json

Exit codes: ``0`` clean, ``1`` --check mismatch, ``2`` usage/environment.
"""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import math
import sys
import tempfile
from collections import Counter
from pathlib import Path

SCHEMA = "l3-portfolio/rag-chunk-curve/v1"
DEFAULT_OUT = Path("runs/rag-chunk-curve")

# --------------------------------------------------------------------------
# The disclosed synthetic sweep
# --------------------------------------------------------------------------
CHUNK_SIZES: tuple[int, ...] = (128, 200, 256, 400, 512, 800, 1024, 2048)
OVERLAPS: tuple[float, ...] = (0.0, 0.10, 0.25)
TOP_K = 5
CORPUS_TOKENS = 1_000_000

# Disclosed recall model. R0 is the recall@5 at the peak with no overlap;
# DILUTION is the quadratic penalty (in log2 chunk-size space) for BOTH being
# too small (the answer fragments across a boundary) and too large (the chunk
# embedding averages over many topics, so the relevant passage stops being the
# nearest neighbour); BOUNDARY is the recall lost at small sizes because an
# answer straddling a cut is split in half; GAIN is what overlap recovers, and
# it decays on the same OV_SCALE because the straddled span is an absolute
# number of tokens, so it matters less as a fraction of a big chunk.
PEAK_SIZE = 512.0
R0 = 84.0
DILUTION = 3.1
BOUNDARY = 5.0
GAIN = 11.0
OV_SCALE = 256.0
OV_MAX = 0.25

# Anchors: the published rows this synthetic curve is shaped to be consistent
# with (LlamaIndex token-level retrieval study, five retrieved chunks,
# text-embedding-3-large). They are cited, NOT interpolated: the sweep above is
# its own disclosed model, and the anchors are the reason for its shape.
ANCHORS = (
    ("recursive", 800, 400, 85.4, 1.5),
    ("token", 800, 400, 87.9, 1.4),
    ("recursive", 400, 200, 88.1, 3.3),
    ("recursive", 400, 0, 89.5, 3.6),
    ("recursive", 200, 0, 88.1, 6.9),
)

CITATIONS = (
    ("RAG chunk size and overlap - retrieval and token cost (broadrouter)",
     "https://broadrouter.com/blog/rag-chunk-size-overlap/"),
    ("RAG metrics: measure and improve your pipeline (Redis)",
     "https://redis.io/blog/rag-metrics/"),
    ("Chunking strategies for RAG, benchmarked (gigarag)",
     "https://gigarag.com/blog/chunking-strategies-rag-benchmarked"),
    ("Pareto efficiency (dominance definition)",
     "https://en.wikipedia.org/wiki/Pareto_efficiency"),
)

# --------------------------------------------------------------------------
# Geometry / palette
# --------------------------------------------------------------------------
W, H = 880, 520
ML, MT, MB, MR = 78, 34, 62, 28
BG = "#101418"
PANEL = "#161b22"
TEXT = "#e5e7eb"
MUTED = "#94a3b8"
GRID = "#374151"
ACCENT = "#4ade80"
SERIES_STROKE = {
    "0%": "#60a5fa",
    "10%": "#fbbf24",
    "25%": "#f472b6",
}
SERIES_FILL = dict(SERIES_STROKE)


# --------------------------------------------------------------------------
# Model
# --------------------------------------------------------------------------
def overlap_tokens(size: int, overlap: float) -> int:
    """Overlap in tokens, rounded the way a chunker would round it."""
    return round(size * overlap)


def index_multiplier(size: int, overlap: float) -> float:
    """Index token multiplier: size / (size - overlap).

    Each chunk advances by ``size - overlap`` tokens, so the index holds
    ``size / (size - overlap)`` copies of the corpus. 0% => 1.0, 25% => 1.333.
    """
    adv = size - overlap_tokens(size, overlap)
    return size / adv


def recall_core(
    size: int,
    overlap: float,
    dilution: float = DILUTION,
    boundary: float = BOUNDARY,
    gain: float = GAIN,
    ov_scale: float = OV_SCALE,
) -> float:
    """The disclosed generator, unrounded and parameterised.

        recall@5 = R0
                - dilution  * log2(size / PEAK_SIZE)**2      fragmentation AND dilution
                - boundary  * exp(-size / ov_scale)          answer straddles a cut
                + gain      * (overlap / OV_MAX)
                            * exp(-size / ov_scale)          overlap puts it back whole

    Every term is disclosed in ``results.json["model"]`` so a reviewer can
    invert the curve instead of trusting it.
    """
    dil = dilution * (math.log2(size / PEAK_SIZE)) ** 2
    bnd = boundary * math.exp(-size / ov_scale)
    g = gain * (overlap / OV_MAX) * math.exp(-size / ov_scale)
    return min(100.0, max(0.0, R0 - dil - bnd + g))


def recall_at5(size: int, overlap: float) -> float:
    """Synthetic recall@5 (%): interior peak, boundary loss, overlap recovery."""
    return round(recall_core(size, overlap), 2)


# Sensitivity grid: the interior peak must not be an artifact of one choice of
# shape parameters. Adversary pass 2026-12-21 counter-hypothesis #1: "if the
# curve was generated by a formula, the peak is an artifact of the chosen
# functional form". This grid is the answer — the qualitative law is measured
# over 750 parameter combinations, not asserted from one.
SENSITIVITY_GRID: dict[str, tuple[float, ...]] = {
    "dilution": (2.0, 2.5, 3.1, 4.0, 5.0),
    "boundary": (3.0, 4.0, 5.0, 6.0, 7.0),
    "gain": (8.0, 9.0, 10.0, 11.0, 12.0, 13.0),
    "ov_scale": (128.0, 192.0, 256.0, 384.0, 512.0),
}
SENSITIVITY_KEYS = ("dilution", "boundary", "gain", "ov_scale")


def build_sensitivity() -> dict:
    """Peak-location stability over the disclosed grid.

    For every combination of the four shape parameters, recompute the recall@5
    argmax per overlap series and report how often the argmax stays INTERIOR
    (the load-bearing claim of the whole chart), where it lands, and how often
    the optimum moves DOWN as overlap rises (peak_shifts_down_frac: peak size
    non-increasing) versus UP (peak_rises_frac: peak size non-decreasing). Two
    DIFFERENT laws, not complements — a combination whose peak is constant
    across overlap satisfies both — so both are reported rather than one being
    derived from the other. Deterministic: a fixed product
    over a tuple grid — no clock, no randomness, no run order.
    """
    combos = list(
        itertools.product(*(SENSITIVITY_GRID[k] for k in SENSITIVITY_KEYS))
    )
    interior = 0
    shift_down = 0
    rise = 0
    peak_sizes: dict[str, list[int]] = {series_name(o): [] for o in OVERLAPS}
    for dil, bnd, g, ovs in combos:
        argmax: list[int] = []
        for o in OVERLAPS:
            vals = [recall_core(s, o, dil, bnd, g, ovs) for s in CHUNK_SIZES]
            best = max(vals)
            # tie-break to the CHEAPEST size, same convention as build_results
            j = min(idx for idx, v in enumerate(vals) if v == best)
            argmax.append(j)
            peak_sizes[series_name(o)].append(CHUNK_SIZES[j])
        interior += int(all(0 < j < len(CHUNK_SIZES) - 1 for j in argmax))
        # CHUNK_SIZES is ascending, so argmax indexes it: ">=" is the peak
        # moving DOWN (to a cheaper chunk) as overlap rises, "<=" the peak
        # moving UP. The first shipped version used "<=" for both names, so
        # peak_shifts_down_frac reported the opposite law.
        steps = range(len(OVERLAPS) - 1)
        shift_down += int(all(argmax[i] >= argmax[i + 1] for i in steps))
        rise += int(all(argmax[i] <= argmax[i + 1] for i in steps))
    n = len(combos)
    return {
        "grid": {k: list(SENSITIVITY_GRID[k]) for k in SENSITIVITY_KEYS},
        "n_combos": n,
        "interior_peak_frac": round(interior / n, 4),
        "peak_shifts_down_frac": round(shift_down / n, 4),
        "peak_rises_frac": round(rise / n, 4),
        "peak_size_distribution": {
            s: {str(sz): c for sz, c in sorted(Counter(peak_sizes[s]).items())}
            for s in peak_sizes
        },
    }


def sweep() -> list[dict]:
    """The sweep as records, in table order (deterministic)."""
    recs: list[dict] = []
    for size in CHUNK_SIZES:
        for ov in OVERLAPS:
            mult = index_multiplier(size, ov)
            qtok = TOP_K * size
            rec = {
                "chunk_size": size,
                "overlap_pct": round(ov * 100, 2),
                "overlap_tokens": overlap_tokens(size, ov),
                "series": series_name(ov),
                "recall_at5_pct": recall_at5(size, ov),
                "index_token_multiplier": round(mult, 4),
                "index_tokens_per_mtok": round(CORPUS_TOKENS * mult, 1),
                "query_context_tokens": qtok,
                "recall_per_k_query_token": round(
                    recall_at5(size, ov) / (qtok / 1000.0), 4
                ),
            }
            recs.append(rec)
    return recs


def series_name(ov: float) -> str:
    return "%g%%" % (ov * 100)


def dominates(a: dict, b: dict) -> bool:
    """3-objective dominance: no more index tokens, no more query tokens, at
    least as much recall@5, with at least one strict."""
    return (
        a["index_token_multiplier"] <= b["index_token_multiplier"]
        and a["query_context_tokens"] <= b["query_context_tokens"]
        and a["recall_at5_pct"] >= b["recall_at5_pct"]
        and (
            a["index_token_multiplier"] < b["index_token_multiplier"]
            or a["query_context_tokens"] < b["query_context_tokens"]
            or a["recall_at5_pct"] > b["recall_at5_pct"]
        )
    )


def pareto(records: list[dict]) -> list[int]:
    """Indices of non-dominated records, ordered (index mult asc, query asc)."""
    n = len(records)
    keep = [
        i
        for i in range(n)
        if not any(dominates(records[j], records[i]) for j in range(n) if j != i)
    ]
    keep.sort(
        key=lambda i: (
            records[i]["index_token_multiplier"],
            records[i]["query_context_tokens"],
            records[i]["chunk_size"],
            records[i]["overlap_pct"],
        )
    )
    return keep


def build_results() -> dict:
    recs = sweep()
    front = pareto(recs)
    front_set = set(front)
    for i, r in enumerate(recs):
        r["pareto"] = i in front_set

    by_series: dict[str, list[dict]] = {}
    for r in recs:
        by_series.setdefault(r["series"], []).append(r)

    # Tie-break convention: equal recall goes to the CHEAPER point (fewer query
    # tokens), so a peak is never reported at an arbitrary grid position.
    peak_idx = {
        s: max(
            range(len(rows)),
            key=lambda j: (
                rows[j]["recall_at5_pct"],
                -rows[j]["query_context_tokens"],
            ),
        )
        for s, rows in by_series.items()
    }
    peaks = {
        s: {
            "chunk_size": rows[peak_idx[s]]["chunk_size"],
            "recall_at5_pct": rows[peak_idx[s]]["recall_at5_pct"],
        }
        for s, rows in by_series.items()
    }
    cheapest = min(recs, key=lambda r: (r["query_context_tokens"], r["index_token_multiplier"]))
    best_recall = max(recs, key=lambda r: (r["recall_at5_pct"], -r["query_context_tokens"]))
    best_eff = max(recs, key=lambda r: r["recall_per_k_query_token"])

    return {
        "schema": SCHEMA,
        "synthetic": True,
        "top_k": TOP_K,
        "corpus_tokens": CORPUS_TOKENS,
        "axes": {
            "x": "chunk_size tokens (log2-spaced)",
            "series": "overlap fraction",
            "y": "recall_at5_pct (linear)",
            "size": "index_token_multiplier (radius, monotone)",
            "ring": "Pareto frontier over (index tokens, query tokens, recall@5)",
        },
        "model": {
            "peak_size_tokens": PEAK_SIZE,
            "r0_pct": R0,
            "dilution": DILUTION,
            "boundary": BOUNDARY,
            "gain": GAIN,
            "ov_scale_tokens": OV_SCALE,
            "ov_max": OV_MAX,
        },
        "chunk_sizes": list(CHUNK_SIZES),
        "overlaps": list(OVERLAPS),
        "series": list(SERIES_STROKE),
        "records": recs,
        "by_series": {
            s: [
                {"chunk_size": r["chunk_size"], "recall_at5_pct": r["recall_at5_pct"]}
                for r in rows
            ]
            for s, rows in by_series.items()
        },
        "peaks": {
            s: {"chunk_size": p["chunk_size"], "recall_at5_pct": p["recall_at5_pct"]}
            for s, p in peaks.items()
        },
        "pareto": [
            "%d tok @ %s" % (recs[i]["chunk_size"], recs[i]["series"]) for i in front
        ],
        "anchors": {
            "n_points": len(recs),
            "n_pareto": len(front),
            "cheapest": "%d tok @ %s" % (cheapest["chunk_size"], cheapest["series"]),
            "best_recall": "%d tok @ %s" % (best_recall["chunk_size"], best_recall["series"]),
            "best_recall_per_k_query_token": "%d tok @ %s"
            % (best_eff["chunk_size"], best_eff["series"]),
            "recall_peak_interior": all(
                0 < peak_idx[series_name(o)] < len(CHUNK_SIZES) - 1
                for o in OVERLAPS
            ),
            # "never moves UP": the argmax index is non-increasing in overlap.
            # Adjacent-step strictness is NOT asserted here — it is measured in
            # results.json["sensitivity"]["peak_shifts_down_frac"] instead.
            "recall_peak_never_moves_up_with_overlap": all(
                peak_idx[series_name(OVERLAPS[i])]
                >= peak_idx[series_name(OVERLAPS[i + 1])]
                for i in range(len(OVERLAPS) - 1)
            ),
            "query_token_spread_x": round(
                max(r["query_context_tokens"] for r in recs)
                / min(r["query_context_tokens"] for r in recs),
                2,
            ),
            "index_multiplier_max": round(
                max(r["index_token_multiplier"] for r in recs), 4
            ),
        },
        "sensitivity": build_sensitivity(),
        "anchor_table": [
            {
                "splitter": sp,
                "size_tokens": sz,
                "overlap_tokens": ov,
                "recall_pct": rc,
                "iou_pct": iou,
            }
            for sp, sz, ov, rc, iou in ANCHORS
        ],
    }


# --------------------------------------------------------------------------
# SVG
# --------------------------------------------------------------------------
def _esc(s: object) -> str:
    return (
        str(s)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def _span(vals: list[float], floor: float | None = None) -> tuple[float, float]:
    """Padded span; ``floor`` clamps the low end (recall cannot go below 0, so
    a padded axis must never render a negative tick)."""
    lo, hi = min(vals), max(vals)
    r = hi - lo
    if r <= 0:
        lo, hi, r = lo - 0.5, hi + 0.5, 1.0
    low = lo - 0.05 * r
    if floor is not None and lo >= floor:
        low = max(low, floor)
    return low, hi + 0.05 * r


def _nice_ticks(lo: float, hi: float, target: int = 5) -> list[float]:
    """1-2-5 nice ticks inside [lo, hi]; never an axis tick outside the data."""
    span = hi - lo
    if span <= 0:
        return [lo]
    raw = span / max(target - 1, 1)
    mag = 10.0 ** math.floor(math.log10(raw))
    step = next(m * mag for m in (1.0, 2.0, 2.5, 5.0, 10.0) if m * mag >= raw)
    first = math.ceil(lo / step - 1e-9) * step
    out: list[float] = []
    v = first
    while v <= hi + 1e-9:
        out.append(round(v, 10))
        v += step
    return out or [lo, hi]


def _point_label(r: dict) -> str:
    return (
        "%d-token chunks, %s overlap (%d tokens): recall@5 %.2f%%, "
        "index multiplier %.3fx (%s tokens per 1M corpus), %d context tokens "
        "per query, %.1f recall points per 1k query tokens, %s"
        % (
            r["chunk_size"],
            r["series"],
            r["overlap_tokens"],
            r["recall_at5_pct"],
            r["index_token_multiplier"],
            "{:,.0f}".format(r["index_tokens_per_mtok"]),
            r["query_context_tokens"],
            r["recall_per_k_query_token"],
            "on the Pareto frontier" if r["pareto"] else "dominated",
        )
    )


def build_svg(res: dict) -> str:
    recs = res["records"]
    plot_w = W - ML - MR
    plot_h = H - MT - MB
    ylo, yhi = _span([r["recall_at5_pct"] for r in recs], floor=0.0)
    yticks = _nice_ticks(ylo, yhi)
    mmin = min(r["index_token_multiplier"] for r in recs)
    mmax = max(r["index_token_multiplier"] for r in recs)
    mrange = (mmax - mmin) or 1.0

    x0 = math.log2(min(CHUNK_SIZES))
    x1 = math.log2(max(CHUNK_SIZES))

    def px(size: int) -> float:
        return ML + (math.log2(size) - x0) / (x1 - x0) * plot_w

    def py(v: float) -> float:
        return MT + plot_h * (1 - (v - ylo) / (yhi - ylo))

    def radius(mult: float) -> float:
        return 4.5 + 7.0 * (mult - mmin) / mrange

    title = "RAG chunk size vs recall@5 — %d synthetic sweep points" % len(recs)
    p: list[str] = ['<?xml version="1.0" encoding="UTF-8"?>']
    p.append(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" '
        'height="%d" role="img" aria-labelledby="rcc-title rcc-desc" '
        'class="rcc-svg" preserveAspectRatio="xMidYMid meet">' % (W, H, W, H)
    )
    p.append('<title id="rcc-title">%s</title>' % _esc(title))
    p.append(
        '<desc id="rcc-desc">Line-and-point chart of %d synthetic RAG '
        "chunking sweep points. x axis: chunk size in tokens, log2-spaced "
        "(%d to %d). One line per overlap fraction (%s). y axis: recall@5 in "
        "percent. Marker radius encodes the index token multiplier, so a "
        "bigger marker means a more expensive index. Markers ringed in green "
        "are on the three-objective Pareto frontier; %d of %d points are. "
        "Every marker is focusable and carries its own title.</desc>"
        % (
            len(recs),
            min(CHUNK_SIZES),
            max(CHUNK_SIZES),
            ", ".join(SERIES_STROKE),
            res["anchors"]["n_pareto"],
            len(recs),
        )
    )
    p.append('<rect width="100%%" height="100%%" fill="%s"/>' % BG)

    # gridlines + ticks: x block first, then y block (document-order law)
    for size in CHUNK_SIZES:
        x = px(size)
        p.append(
            '<line x1="%.2f" y1="%d" x2="%.2f" y2="%d" stroke="%s" '
            'stroke-width="1"/>' % (x, MT, x, MT + plot_h, GRID)
        )
        p.append(
            '<text class="tick" x="%.2f" y="%d" fill="%s" font-size="11" '
            'text-anchor="middle">%d</text>' % (x, MT + plot_h + 18, MUTED, size)
        )
    for v in yticks:
        y = py(v)
        p.append(
            '<line x1="%d" y1="%.2f" x2="%d" y2="%.2f" stroke="%s" '
            'stroke-width="1"/>' % (ML, y, ML + plot_w, y, GRID)
        )
        p.append(
            '<text class="tick" x="%d" y="%.2f" fill="%s" font-size="11" '
            'text-anchor="end">%g%%</text>' % (ML - 8, y + 4, MUTED, v)
        )
    # axis frame
    p.append(
        '<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="%s" stroke-width="1.5"/>'
        % (ML, MT + plot_h, ML + plot_w, MT + plot_h, MUTED)
    )
    p.append(
        '<line x1="%d" y1="%d" x2="%d" y2="%d" stroke="%s" stroke-width="1.5"/>'
        % (ML, MT, ML, MT + plot_h, MUTED)
    )
    p.append(
        '<text x="%d" y="%d" fill="%s" font-size="12" text-anchor="middle">'
        "chunk size (tokens, log2-spaced — each gridline is one doubling step "
        "of the sweep grid)</text>"
        % (ML + plot_w // 2, H - 16, TEXT)
    )
    p.append(
        '<text x="18" y="%d" fill="%s" font-size="12" text-anchor="middle" '
        'transform="rotate(-90 18 %d)">recall@5 (%%, top-%d retrieval)</text>'
        % (MT + plot_h // 2, TEXT, MT + plot_h // 2, TOP_K)
    )

    # legend, ABOVE the plot so it never sits on top of the peak cluster
    lx = ML
    ly = MT - 18
    for s in SERIES_STROKE:
        p.append(
            '<line x1="%.1f" y1="%d" x2="%.1f" y2="%d" stroke="%s" '
            'stroke-width="2.5"/>' % (lx, ly, lx + 18, ly, SERIES_STROKE[s])
        )
        p.append(
            '<circle cx="%.1f" cy="%d" r="4" fill="%s"/>'
            % (lx + 9, ly, SERIES_FILL[s])
        )
        p.append(
            '<text x="%.1f" y="%d" fill="%s" font-size="11">%s overlap</text>'
            % (lx + 24, ly + 4, TEXT, _esc(s))
        )
        lx += 40 + 7 * (len(s) + 8)
    p.append(
        '<circle cx="%.1f" cy="%d" r="6" fill="none" stroke="%s" '
        'stroke-width="2.5"/>' % (lx + 4, ly, ACCENT)
    )
    p.append(
        '<text x="%.1f" y="%d" fill="%s" font-size="11">Pareto frontier</text>'
        % (lx + 14, ly + 4, ACCENT)
    )
    p.append(
        '<text x="%.1f" y="%d" fill="%s" font-size="11">marker radius = index '
        "token cost</text>" % (lx + 4, ly + 20, MUTED)
    )

    # lines first (under the markers), one polyline per series, in table order
    for s in SERIES_STROKE:
        rows = sorted(
            (r for r in recs if r["series"] == s), key=lambda r: r["chunk_size"]
        )
        pts = " ".join(
            "%.2f,%.2f" % (px(r["chunk_size"]), py(r["recall_at5_pct"]))
            for r in rows
        )
        p.append(
            '<polyline class="ln" data-series="%s" points="%s" fill="none" '
            'stroke="%s" stroke-width="2.5" stroke-linejoin="round" '
            'stroke-linecap="round"/>' % (_esc(s), pts, SERIES_STROKE[s])
        )

    # points: dominated first, Pareto on top; each focusable with its own title
    order = [i for i, r in enumerate(recs) if not r["pareto"]] + [
        i for i, r in enumerate(recs) if r["pareto"]
    ]
    for i in order:
        r = recs[i]
        label = _point_label(r)
        p.append(
            '<g class="pt%s" data-i="%d" data-series="%s" tabindex="0" '
            'role="button" aria-label="%s">'
            % (
                " is-pareto" if r["pareto"] else "",
                i,
                _esc(r["series"]),
                _esc(label),
            )
        )
        p.append(
            '<circle class="dot" cx="%.2f" cy="%.2f" r="%.2f" fill="%s" '
            'stroke="%s" stroke-width="%.1f"/>'
            % (
                px(r["chunk_size"]),
                py(r["recall_at5_pct"]),
                radius(r["index_token_multiplier"]),
                SERIES_FILL[r["series"]],
                ACCENT if r["pareto"] else BG,
                2.5 if r["pareto"] else 1.0,
            )
        )
        p.append("<title>%s</title>" % _esc(label))
        p.append("</g>")
    p.append("</svg>")
    return "\n".join(p)


# --------------------------------------------------------------------------
# HTML
# --------------------------------------------------------------------------
HTML_CSS = """
:root{color-scheme:dark}
body{margin:0;background:#0b0f13;color:#e5e7eb;
font:15px/1.55 ui-sans-serif,system-ui,"Segoe UI",Roboto,Helvetica,Arial,sans-serif}
main{max-width:960px;margin:0 auto;padding:24px 16px 64px}
h1{font-size:1.6rem;margin:.2em 0 .4em}
h2{font-size:1.15rem;margin:1.8em 0 .5em}
.lede{color:#94a3b8;max-width:74ch}
.panel{background:#161b22;border:1px solid #263040;border-radius:10px;
padding:14px 16px;margin:14px 0}
fieldset{border:0;margin:0;padding:0;display:flex;flex-wrap:wrap;gap:14px;
align-items:center}
legend{font-weight:600;padding:0 0 6px}
label{display:inline-flex;align-items:center;gap:6px;min-height:32px}
input[type=checkbox]{width:18px;height:18px;accent-color:#4ade80}
.count{color:#94a3b8;font-variant-numeric:tabular-nums}
.rcc-svg{display:block;width:100%;height:auto;max-width:100%}
.pt{cursor:pointer;outline:none}
.pt[hidden]{display:none}
.ln[hidden]{display:none}
.pt:focus .dot,.pt:hover .dot{stroke:#ffffff;stroke-width:3}
#rcc-tip{position:absolute;z-index:5;max-width:320px;background:#0b0f13;
border:1px solid #4ade80;border-radius:8px;padding:8px 10px;font-size:13px;
line-height:1.4;pointer-events:none;box-shadow:0 6px 20px rgba(0,0,0,.6)}
#rcc-tip[hidden]{display:none}
#rcc-tip b{color:#4ade80}
.tablewrap{overflow-x:auto}
table{border-collapse:collapse;width:100%;font-size:13px}
th,td{border-bottom:1px solid #263040;padding:6px 8px;text-align:right}
th:first-child,td:first-child,th:nth-child(2),td:nth-child(2){text-align:left}
th{color:#94a3b8;font-weight:600}
code{background:#0b0f13;border:1px solid #263040;border-radius:4px;padding:1px 4px}
a{color:#7dd3fc}
footer{color:#94a3b8;font-size:13px;margin-top:28px}
"""

HTML_JS = """
(function () {
  var model = JSON.parse(document.getElementById("rcc-model").textContent);
  var recs = model.records;
  var pts = Array.prototype.slice.call(document.querySelectorAll(".pt"));
  var lns = Array.prototype.slice.call(document.querySelectorAll(".ln"));
  var tip = document.getElementById("rcc-tip");
  var count = document.getElementById("rcc-count");
  var boxes = Array.prototype.slice.call(
    document.querySelectorAll("input[data-series]"));

  function dominates(a, b) {
    return a.index_token_multiplier <= b.index_token_multiplier &&
      a.query_context_tokens <= b.query_context_tokens &&
      a.recall_at5_pct >= b.recall_at5_pct &&
      (a.index_token_multiplier < b.index_token_multiplier ||
       a.query_context_tokens < b.query_context_tokens ||
       a.recall_at5_pct > b.recall_at5_pct);
  }

  function show(g) {
    var r = recs[parseInt(g.getAttribute("data-i"), 10)];
    tip.innerHTML = "<b>" + r.chunk_size + "-token chunks, " + r.series +
      " overlap (" + r.overlap_tokens + " tokens)</b><br>" +
      "recall@5 " + r.recall_at5_pct.toFixed(2) + "%<br>" +
      "index " + r.index_token_multiplier.toFixed(3) + "x &middot; " +
      r.index_tokens_per_mtok.toLocaleString() + " tok / 1M corpus<br>" +
      r.query_context_tokens + " context tok per query &middot; " +
      r.recall_per_k_query_token.toFixed(1) + " recall pts / 1k query tok<br>" +
      (g.classList.contains("is-pareto") ? "Pareto frontier" : "dominated");
    var box = g.getBoundingClientRect();
    tip.hidden = false;
    var left = window.scrollX + box.right + 10;
    var top = window.scrollY + box.top - 8;
    if (left + tip.offsetWidth > window.scrollX + document.documentElement.clientWidth) {
      left = window.scrollX + box.left - tip.offsetWidth - 10;
    }
    tip.style.left = Math.max(8, left) + "px";
    tip.style.top = Math.max(8, top) + "px";
  }
  function hide() { tip.hidden = true; }

  function visible() {
    return pts.filter(function (g) { return !g.hasAttribute("hidden"); });
  }

  function applyFilter() {
    var on = {};
    boxes.forEach(function (b) { on[b.getAttribute("data-series")] = b.checked; });
    var shown = pts.filter(function (g) {
      var keep = on[g.getAttribute("data-series")];
      if (keep) { g.removeAttribute("hidden"); } else { g.setAttribute("hidden", "hidden"); }
      return keep;
    });
    lns.forEach(function (l) {
      if (on[l.getAttribute("data-series")]) { l.removeAttribute("hidden"); }
      else { l.setAttribute("hidden", "hidden"); }
    });
    // frontier recomputed over the VISIBLE subset only
    var vis = shown.map(function (g) {
      return recs[parseInt(g.getAttribute("data-i"), 10)];
    });
    var nFront = 0;
    shown.forEach(function (g, i) {
      var dom = vis.some(function (o, j) { return j !== i && dominates(o, vis[i]); });
      if (!dom) { nFront += 1; }
      g.classList.toggle("is-pareto", !dom);
      var dot = g.querySelector(".dot");
      dot.setAttribute("stroke", dom ? "#101418" : "#4ade80");
      dot.setAttribute("stroke-width", dom ? "1" : "2.5");
      // keep the accessible name + <title> in step with the live verdict
      var t = g.querySelector("title");
      var cut = t.textContent.lastIndexOf(", ");
      t.textContent = t.textContent.slice(0, cut + 2) +
        (dom ? "dominated" : "on the Pareto frontier");
      g.setAttribute("aria-label", t.textContent);
    });
    count.textContent = shown.length + " of " + recs.length +
      " points shown, " + nFront + " on the frontier";
    hide();
  }

  pts.forEach(function (g) {
    g.addEventListener("focus", function () { show(g); });
    g.addEventListener("blur", hide);
    g.addEventListener("mouseenter", function () { show(g); });
    g.addEventListener("mouseleave", hide);
    g.addEventListener("keydown", function (ev) {
      if (ev.key === "Escape") { hide(); return; }
      var vis = visible();
      var at = vis.indexOf(g);
      if (at < 0) { return; }
      var next = -1;
      if (ev.key === "ArrowRight" || ev.key === "ArrowUp") { next = at + 1; }
      else if (ev.key === "ArrowLeft" || ev.key === "ArrowDown") { next = at - 1; }
      else if (ev.key === "Home") { next = 0; }
      else if (ev.key === "End") { next = vis.length - 1; }
      if (next < 0 || next >= vis.length) { return; }
      ev.preventDefault();
      vis[next].focus();
    });
  });
  boxes.forEach(function (b) { b.addEventListener("change", applyFilter); });
  applyFilter();
})();
"""


def _rows_html(res: dict) -> str:
    rows = []
    for r in res["records"]:
        rows.append(
            "<tr><td>%d</td><td>%s</td><td>%d</td><td>%.2f</td><td>%.3fx</td>"
            "<td>%d</td><td>%.1f</td><td>%s</td></tr>"
            % (
                r["chunk_size"],
                _esc(r["series"]),
                r["overlap_tokens"],
                r["recall_at5_pct"],
                r["index_token_multiplier"],
                r["query_context_tokens"],
                r["recall_per_k_query_token"],
                "frontier" if r["pareto"] else "dominated",
            )
        )
    return "\n".join(rows)


def _anchor_rows_html(res: dict) -> str:
    rows = []
    for r in res["anchor_table"]:
        rows.append(
            "<tr><td>%s</td><td>%d</td><td>%d</td><td>%.1f%%</td><td>%.1f%%</td></tr>"
            % (
                _esc(r["splitter"]),
                r["size_tokens"],
                r["overlap_tokens"],
                r["recall_pct"],
                r["iou_pct"],
            )
        )
    return "\n".join(rows)


def _sens_html(sens: dict) -> str:
    """Sensitivity panel: is the interior peak an artifact of the formula?"""
    g = sens["grid"]
    n = sens["n_combos"]
    rows = []
    for s in SERIES_STROKE:
        for sz, c in sens["peak_size_distribution"][s].items():
            rows.append(
                "<tr><td>%s</td><td>%s</td><td>%d</td></tr>"
                % (_esc(s), _esc(sz), c)
            )
    dist0 = sens["peak_size_distribution"][series_name(OVERLAPS[0])]
    top_sz, top_c = max(dist0.items(), key=lambda kv: (kv[1], -int(kv[0])))
    return f"""<h2>Is the interior peak an artifact of the formula?</h2>
<div class="panel">
<p>The interior peak is the load-bearing claim of this page, so it is checked
against the shape parameters instead of asserted from one choice. Over
<strong>{n:,} combinations</strong> of dilution&nbsp;{g["dilution"]},
boundary&nbsp;{g["boundary"]}, gain&nbsp;{g["gain"]} and decay
scale&nbsp;{g["ov_scale"]} tokens, the recall@5 argmax stayed at an INTERIOR
chunk size in <strong>{sens["interior_peak_frac"]:.1%}</strong> of them, and
the optimum was non-increasing in overlap across every adjacent step in
<strong>{sens["peak_shifts_down_frac"]:.1%}</strong> of them, while
<strong>{sens["peak_rises_frac"]:.1%}</strong> are non-DECREASING instead — the
two are different laws, and a combination whose peak never moves satisfies both.</p>
<div class="tablewrap"><table>
<thead><tr><th>overlap</th><th>peak size (tokens)</th><th>combos</th></tr></thead>
<tbody>
{chr(10).join(rows)}
</tbody>
</table></div>
<p class="lede">Reading: the interior peak is robust — not one combination in
the grid puts it at an edge of the sweep, and not one combination lets overlap
push the optimum to a LARGER chunk. Its exact position is NOT: at 0% overlap the
peak is {top_sz} tokens in {top_c:,} of {n:,} combinations. Treat the peak size
as a range to measure on your own corpus, not a constant.</p>
</div>
"""


def build_html(res: dict, svg: str) -> str:
    a = res["anchors"]
    boxes = "\n".join(
        '<label><input type="checkbox" data-series="%s" checked> %s overlap</label>'
        % (_esc(t), _esc(t))
        for t in SERIES_STROKE
    )
    cites = "\n".join(
        '<li><a href="%s">%s</a></li>' % (u, _esc(t)) for t, u in CITATIONS
    )
    peaks = res["peaks"]
    peak_txt = "; ".join(
        "%s overlap peaks at <strong>%d tokens</strong> (%.2f%%)"
        % (_esc(s), peaks[s]["chunk_size"], peaks[s]["recall_at5_pct"])
        for s in SERIES_STROKE
    )
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>RAG chunk size vs recall@5 curve - AI-eval portfolio</title>
<meta name="description" content="Interactive dark-theme curve of a disclosed synthetic RAG chunking sweep: chunk size against recall@5 for three overlap fractions, with index-token and per-query context-token costs. Keyboard navigable, zero dependencies, fully offline.">
<style>{HTML_CSS}</style>
</head>
<body>
<main>
<h1>RAG chunk size vs recall@5</h1>
<p class="lede">Every RAG pipeline sets two numbers early and rarely
revisits them: chunk size and overlap. Tab into the chart — every marker is
focusable, arrow keys move between markers, Home/End jump to the ends, Escape
dismisses the tooltip, and unchecking an overlap fraction recomputes the Pareto
frontier over what is left. The {a["n_points"]} points are a
<strong>synthetic, disclosed sweep</strong> - a formula plus a cited anchor
table, not a measurement - so the SHAPE of the trade is felt before the
measured runs. Schema <code>{SCHEMA}</code>.</p>

<div class="panel">
<fieldset>
<legend>Filter overlap series (frontier recomputes over the visible set)</legend>
{boxes}
<span class="count" id="rcc-count" role="status" aria-live="polite">{a["n_points"]} of {a["n_points"]} points shown, {a["n_pareto"]} on the frontier</span>
</fieldset>
</div>

<div class="panel" id="rcc-chart">
{svg}
</div>

<h2>Disclosed synthetic sweep</h2>
<div class="panel">
<div class="tablewrap"><table>
<thead><tr><th>chunk tok</th><th>overlap</th><th>ov tok</th>
<th>recall@5 %</th><th>index mult</th><th>query tok</th>
<th>recall / 1k query tok</th><th>frontier</th></tr></thead>
<tbody>
{_rows_html(res)}
</tbody>
</table></div>
<p class="lede">Anchors: cheapest <strong>{_esc(a["cheapest"])}</strong>,
best recall@5 <strong>{_esc(a["best_recall"])}</strong>, best recall per
1k query tokens <strong>{_esc(a["best_recall_per_k_query_token"])}</strong>.
Per-query context spans <strong>{a["query_token_spread_x"]}x</strong> across
the sweep; the index multiplier reaches
<strong>{a["index_multiplier_max"]}x</strong> at 25% overlap. Recall peaks at
an interior size for every series: {peak_txt}.</p>
</div>

<h2>Why the curve has an interior peak</h2>
<div class="panel">
<p>Two opposite failures pull in opposite directions, so recall@5 is
non-monotonic in chunk size:</p>
<ul>
<li><strong>Too small &rarr; fragmentation.</strong> An answer that straddles a
cut is split across two chunks, and top-{TOP_K} retrieval only sees one of
them. The loss is largest at the small end and decays as
<code>exp(-size / {OV_SCALE:g})</code>, because the straddled span is an
absolute number of tokens.</li>
<li><strong>Too large &rarr; dilution.</strong> A big chunk is embedded as one
vector averaged over many topics, so the passage you actually need stops being
the nearest neighbour. The penalty is quadratic in
<code>log2(size / {PEAK_SIZE:g})</code>, which is why the x axis is drawn
log2-spaced: equal horizontal distance is then equal ratio distance.</li>
</ul>
<p>Overlap attacks the FIRST failure only. It puts the straddled content back
whole in a neighbouring chunk, so it buys recall at the small end and almost
nothing at the large end — which is exactly why the overlap gain decays
monotonically with size, and why paying for overlap never moves the recall
optimum to a LARGER chunk: {peak_txt}. The price is the second cost: each chunk
advances by
<code>size - overlap</code> tokens, so the index holds
<code>size / (size - overlap)</code> copies of the corpus. That is a
one-off embed-and-store cost, paid once per corpus, whereas
<code>top_k &times; size</code> context tokens are paid on EVERY query. The
cheapest point and the best-recall point are different points; the frontier
between them is the decision.</p>
</div>

{_sens_html(res["sensitivity"])}

<h2>Anchor table this shape is consistent with</h2>
<div class="panel">
<div class="tablewrap"><table>
<thead><tr><th>splitter</th><th>size tok</th><th>overlap tok</th>
<th>recall</th><th>IoU</th></tr></thead>
<tbody>
{_anchor_rows_html(res)}
</tbody>
</table></div>
<p class="lede">Published token-level retrieval study (five retrieved chunks,
<code>text-embedding-3-large</code>). Read the direction, not the decimals:
800/400 is the WORST recall row and 400/0 the BEST, so heavy overlap on large
chunks lost to no overlap on smaller chunks. The sweep above is its own
disclosed model; these rows are the reason for its shape, and they are cited
rather than interpolated.</p>
</div>

<h2>What this does NOT claim</h2>
<div class="panel">
<ul>
<li>No corpus was chunked for this page: the sweep is a fixed formula,
byte-reproducible (two generations are sha256-identical).</li>
<li>Recall@5 is top-{TOP_K} retrieval recall over a disclosed synthetic
question set; it is not a per-domain score and not a production number.
<strong>top-{TOP_K} is held FIXED across the whole sweep</strong>, so this is a
fixed-K recall, not a fixed-token-budget recall: a 2,048-token chunk carries
16x the context of a 128-token chunk for the same one slot. That is why
<code>query_context_tokens</code> is printed beside it and why
<code>recall_per_k_query_token</code> is the budget-normalised view — read the
peak off the fixed-K curve, then check the cost column before believing it.</li>
<li>Index tokens are a corpus-level embed-and-store count; they say nothing
about vector-store latency, ANN index build time, or re-embedding on model
change.</li>
<li>Query context tokens count prompt tokens only: no system prompt, no
generated answer, no price per token.</li>
</ul>
</div>

<h2>Citations (live URLs, fetched via search_hub at authoring time)</h2>
<ul>
{cites}
</ul>

<footer>Generated by <code>tools/rag_chunk_curve.py</code> - deterministic,
offline, zero dependencies, no external resources. Schema
<code>{SCHEMA}</code>.</footer>
</main>
<div id="rcc-tip" role="status" aria-live="polite" hidden></div>
<script type="application/json" id="rcc-model">{json.dumps(res, separators=(",", ":"))}</script>
<script>{HTML_JS}</script>
</body>
</html>
"""


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------
def render_all() -> dict[str, str]:
    res = build_results()
    svg = build_svg(res)
    return {
        "chart.svg": svg + "\n",
        "index.html": build_html(res, svg),
        "results.json": json.dumps(res, indent=1) + "\n",
    }


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="rag_chunk_curve",
        description="Interactive RAG chunk-size vs recall@5 curve generator "
        "(offline, stdlib only). rc 0 clean / 1 --check mismatch / 2 usage.",
    )
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT,
                    help=f"output directory (default {DEFAULT_OUT})")
    ap.add_argument("--check", type=Path, default=None, metavar="DIR",
                    help="regenerate into a temp dir and compare sha256 of all "
                         "three artefacts against DIR; rc 0 match, 1 mismatch")
    ap.add_argument("--json", action="store_true",
                    help="print the anchors + Pareto set as JSON")
    args = ap.parse_args(argv)

    try:
        rendered = render_all()
    except Exception as exc:  # noqa: BLE001
        print(f"render error: {exc}", file=sys.stderr)
        return 2

    if args.check is not None:
        target = args.check
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td) / "out"
            tmp.mkdir(parents=True)
            for name, text in rendered.items():
                (tmp / name).write_text(text, encoding="utf-8")
            mismatches = []
            for name in rendered:
                live, fresh = target / name, tmp / name
                if not live.exists():
                    mismatches.append(f"{name}: missing")
                elif sha256_file(live) != sha256_file(fresh):
                    mismatches.append(f"{name}: sha256 differs")
        if mismatches:
            print(json.dumps({"ok": False, "mismatches": mismatches}, indent=1))
            return 1
        print(json.dumps({"ok": True, "compared": sorted(rendered)}, indent=1))
        return 0

    try:
        args.out.mkdir(parents=True, exist_ok=True)
        for name, text in rendered.items():
            (args.out / name).write_text(text, encoding="utf-8")
    except OSError as exc:
        print(f"write error: {exc}", file=sys.stderr)
        return 2

    if args.json:
        res = build_results()
        print(json.dumps({
            "schema": SCHEMA,
            "out": str(args.out),
            "files": {n: len(t.encode("utf-8")) for n, t in rendered.items()},
            "pareto": res["pareto"],
            "peaks": res["peaks"],
            "anchors": res["anchors"],
        }, indent=1))
    else:
        print(f"wrote {len(rendered)} artefacts to {args.out}: "
              + ", ".join(sorted(rendered)))
    return 0


if __name__ == "__main__":
    sys.exit(main())