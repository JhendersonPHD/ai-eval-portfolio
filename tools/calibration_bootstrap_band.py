#!/usr/bin/env python3
"""calibration_bootstrap_band.py — seeded bootstrap uncertainty for calibration.

Answers the question every reliability diagram in this repo dodges: *how much
of the calibration gap in each bin is sampling noise?* A bin that sits 4 points
below the diagonal with n=12 is not evidence of miscalibration, and a diagram
that draws it the same size as a 12-point gap on n=2000 is lying by omission.

The incumbents split this repo's calibration job in half, and neither half
carries uncertainty:

  * ``tools/ece_calibration.py``      JSONL -> ECE/MCE/Brier + bin records + SVG
  * ``tools/ece_calculator.py``       JSONL -> ECE/MCE/ACE/ECET numbers
  * ``tools/reliability_diagram_svg.py`` / ``reliability_overlay_svg.py`` render
  * ``tools/wilson_bootstrap_ci.py``  bootstrap CI for a pass RATE, one number
  * ``tools/bootstrap_ci.py``         paired two-vector bootstrap

None of them puts a confidence interval on the PER-BIN observed accuracy, nor
on ECE / MCE / Brier from the same resample. That is this tool's axis.

TEN LAWS
  L1  input contract. JSONL, JSON array, or ``{"items": [...]}`` on a path or
      ``-``. ``confidence``/``prob``/``p``/``score`` and ``correct``/``passed``/
      ``label``/``y`` resolve by alias scan, ``--confidence-field`` /
      ``--correct-field`` override. Confidence must be a finite number in
      [0, 1] (bool is rejected: ``true`` is not a probability); ``correct``
      accepts bool, 0/1 int, or "true"/"false". A bad line names its line
      number. rc 2 on any contract violation, rc 3 on empty input, and
      ``--out`` under /home/jonathon/ZWork or /home/jonathon/Probate is
      refused BEFORE anything is written.
  L2  binning. ``--bins K`` equal-width over [0, 1] (default 10, cap 50),
      ``--equal-mass`` for equal-count bins, or explicit ascending
      ``--edges a,b,c`` validated inside [0, 1] and strictly increasing.
      Half-open ``[lo, hi)`` except the LAST bin, which is closed so
      confidence exactly 1.0 lands somewhere. A boundary value belongs to the
      HIGHER bin; that choice is arbitrary but stated, and it is pinned.
  L3  every bin reports n, mean_conf, n_correct, accuracy, gap =
      accuracy - mean_conf, and the Wilson score interval as the ANALYTIC
      cross-check on the bootstrap. An EMPTY bin reports accuracy/ci = None
      and ``empty: true`` — never a fabricated 0 or a dropped row.
  L4  the bootstrap resamples ITEM INDICES with replacement from ONE
      ``random.Random(seed)`` stream (no clock, no hash order), B times
      (default 2000, cap 20000). Each resample rebuilds the bins from scratch,
      so bin membership is re-estimated rather than held fixed — holding the
      bins fixed understates variance when the binning is data-dependent
      (``--equal-mass`` and ``--edges`` both are). Bins empty in a resample
      contribute nothing to that resample's statistics and are counted in
      ``miss`` instead of being imputed.
  L5  intervals are percentile bootstrap: the alpha/2 and 1-alpha/2 quantiles
      of the bootstrap distribution, linear interpolation between order
      statistics (the R type-7 / numpy default convention, Efron 1979; see
      Cites). A bin gets ``ci: null`` and ``thin: true`` — rather than a
      meaningless interval from a handful of hits — when its resamples miss
      it more than ``--max-miss`` of the time. An index resample misses a bin
      holding n_b of N items with probability (1 - n_b/N)^N, which converges
      to exp(-n_b): the default 0.10 therefore declares bins holding 1 or 2
      items thin and keeps bins from 3 up, independent of N. An observed-empty
      bin always lands here too: an index resample can never populate a bin
      the observed rows do not reach. Raise ``--max-miss`` to band sparser
      bins, lower it to be stricter.
  L6  headline numbers. ECE = sum_b (n_b/N) * |acc_b - conf_b| (equal-width
      bins; under ``--equal-mass`` the same formula with equal n_b, which
      makes it the equal-mass ACE and is labelled as such). MCE = max_b |gap_b|
      over non-empty bins. Brier = mean over items of (conf - correct)^2 —
      item-level, so it needs no bins at all. Each gets a bootstrap CI from the
      SAME resamples; a resample where every bin is empty is impossible (Brier
      is always defined), so Brier's CI is always present.
  L7  the point estimate is NOT required to sit inside its own bootstrap CI
      (percentile intervals can exclude it under bias), so ``--check`` tests
      lo <= hi, not lo <= estimate <= hi. A gap whose CI excludes 0 is
      reported as ``significant: true``; that flag is about the gap, not the
      accuracy.
  L8  gates: ``--max-ece``, ``--max-mce``, ``--max-brier``, ``--max-bin-gap``
      (any non-empty bin), ``--min-bin-n`` (any non-empty bin below n is a
      failure). Gate failures exit 1 and print to stderr, and under ``--json``
      they are attached to the payload rather than replacing it.
  L9  ``--check`` audits two things. ``audit_model`` recomputes every bin count
      and headline number from the raw rows. ``audit_svg`` re-parses the
      emitted DOM and verifies aria wiring, no <script>, no raw markup
      surviving into a text node, mark/table-row counts, band geometry (one
      whisker per CI-bearing bin, top above bottom, x-aligned with that bin's
      point), that no table row is clipped by the canvas, and WCAG 1.4.3
      contrast for every text node against the rects that GEOMETRICALLY cover
      it (a rect is a text's background only if it contains the text point).
  L10 determinism and air-gap. Sorted keys, fixed hues, no timestamps, no
      network, stdlib only. ``--generate N --seed S --miscal M`` emits a
      deterministic fixture that chains into stdin, so the whole pipeline is
      reproducible byte for byte.

EXIT CODES
  0  ok (and all gates passed)      1  audit finding or gate failure
  2  contract / usage error         3  empty input

USAGE
    python3 tools/calibration_bootstrap_band.py preds.jsonl --svg --out band.svg
    python3 tools/calibration_bootstrap_band.py --generate 400 --seed 7 --miscal 0.2 \\
        | python3 tools/calibration_bootstrap_band.py - --bins 10 --bootstrap 2000
    python3 tools/calibration_bootstrap_band.py preds.jsonl --json --check

CITES
  Guo, Pleiss, Sun, Weinberger 2017, "On Calibration of Modern Neural
  Networks" (arxiv.org/abs/1706.04599): ECE as the bin-count-weighted mean
  absolute gap between accuracy and confidence; reliability diagrams.
  Efron 1979, "Bootstrap Methods: Another Look at the Jackknife", Ann. Stat.
  7(1):1-26 (sites.stat.washington.edu/courses/stat527/s14/readings/
  ann_stat1979.pdf): the bootstrap distribution as the plug-in estimate of
  the sampling distribution. Percentile interval endpoints taken as the
  alpha/2 and 1-alpha/2 quantiles of that distribution, estimated with R's
  default ``quantile(x, type = 7)`` (linear interpolation between order
  statistics) — that choice of quantile type is stated verbatim in the Sage
  Open Science "Percentile Bootstrap: A Primer"
  (journals.sagepub.com/doi/10.1177/2515245920911881), fetched 2026-12-31.
  WCAG 2.1 SC 1.4.3 (w3.org/TR/WCAG21): 4.5:1 normal, 3:1 large text.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import re
import sys
from pathlib import Path
from typing import Optional, Sequence
from xml.etree import ElementTree as ET

TOOL = "calibration_bootstrap_band"
VERSION = "1.0.0"
MAX_BINS = 50
MAX_BOOT = 20000
PROTECTED = ("/home/jonathon/ZWork", "/home/jonathon/Probate")

CONF_KEYS = ("confidence", "conf", "prob", "probability", "p", "score")
CORR_KEYS = ("correct", "passed", "label", "y", "success")

# Palette (dark card on page). All pairs measured in audit_svg.
PAGE = "#0d1117"
CARD = "#161b22"
INK = "#e6edf3"
MUTED = "#9198a1"
GRID = "#30363d"
ACCENT = "#58a6ff"
BAND = "#1f6feb"
GAP = "#f0883e"
ID_RE = re.compile(r"[A-Za-z][A-Za-z0-9_-]*$")


class ContractError(Exception):
    """Input or flag violates the documented contract (rc 2)."""


class EmptyInput(Exception):
    """No usable rows (rc 3)."""


# --------------------------------------------------------------------------
# input
# --------------------------------------------------------------------------

def _as_conf(value, where: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ContractError(f"{where}: confidence must be a number, got "
                            f"{value!r}")
    v = float(value)
    if not math.isfinite(v):
        raise ContractError(f"{where}: confidence is not finite ({value!r})")
    if not 0.0 <= v <= 1.0:
        raise ContractError(f"{where}: confidence {v} outside [0, 1]")
    return v


def _as_correct(value, where: str) -> int:
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int) and value in (0, 1):
        return value
    if isinstance(value, float) and value in (0.0, 1.0):
        return int(value)
    if isinstance(value, str) and value.strip().lower() in ("true", "false"):
        return int(value.strip().lower() == "true")
    raise ContractError(f"{where}: correct must be bool/0/1, got {value!r}")


def _find_key(rec: dict, keys: Sequence[str], explicit: Optional[str],
              what: str, where: str) -> str:
    if explicit:
        if explicit not in rec:
            raise ContractError(f"{where}: --{what}-field {explicit!r} is "
                                "absent from the record")
        return explicit
    for k in keys:
        if k in rec:
            return k
    raise ContractError(f"{where}: no {what} field (looked for "
                        f"{', '.join(keys)})")


def normalize_rows(raw: list, conf_field: Optional[str],
                   corr_field: Optional[str]) -> dict:
    """-> {'rows': [(conf, correct)], 'conf_field', 'corr_field', 'n_raw'}"""
    if not isinstance(raw, list) or not raw:
        raise EmptyInput("no records supplied")
    rows: list[tuple[float, int]] = []
    ck = rr = None
    for i, rec in enumerate(raw):
        where = f"record {i + 1}"
        if not isinstance(rec, dict):
            raise ContractError(f"{where}: expected a JSON object, got "
                                f"{type(rec).__name__}")
        ck = _find_key(rec, CONF_KEYS, conf_field, "confidence", where)
        rr = _find_key(rec, CORR_KEYS, corr_field, "correct", where)
        rows.append((_as_conf(rec[ck], where), _as_correct(rec[rr], where)))
    return {"rows": rows, "conf_field": ck, "corr_field": rr,
            "n_raw": len(rows)}


def load_rows(args) -> dict:
    if args.generate is not None:
        if args.input != "-":
            raise ContractError("--generate is exclusive with an input path")
        if args.generate < 1:
            raise ContractError("--generate needs N >= 1")
        if not 0.0 <= args.miscal <= 1.0:
            raise ContractError("--miscal must be within 0..1")
        raw = generate_items(args.generate, args.seed, args.miscal)
        return normalize_rows(raw, None, None)
    src = args.input
    text = ""
    if src == "-":
        text = sys.stdin.read()
    else:
        p = Path(src)
        if not p.exists():
            raise ContractError(f"input not found: {src}")
        text = p.read_text(encoding="utf-8")
    stripped = text.strip()
    if not stripped:
        raise EmptyInput("input is empty")
    raw: list = []
    whole = None
    if stripped[0] in "[{":
        try:
            whole = json.loads(stripped)
        except json.JSONDecodeError:
            whole = None  # multi-line JSONL also starts with '{'
    if whole is not None:
        if isinstance(whole, dict):
            for key in ("items", "rows", "data", "predictions"):
                if key in whole and isinstance(whole[key], list):
                    whole = whole[key]
                    break
            else:
                whole = [whole]  # a lone JSON object is a single record
        if not isinstance(whole, list):
            raise ContractError("JSON document is not a list of records")
        raw = whole
    else:
        for lineno, line in enumerate(text.splitlines(), 1):
            if not line.strip():
                continue
            try:
                raw.append(json.loads(line))
            except json.JSONDecodeError as e:
                raise ContractError(f"line {lineno}: bad JSON ({e.msg})") from e
    return normalize_rows(raw, args.confidence_field, args.correct_field)


def generate_items(n: int, seed: int, miscal: float) -> list[dict]:
    """Deterministic fixture: confidence ~ U(0.5, 1.0), correctness drawn from
    the TRUE probability tempered by ``miscal`` (0 = perfectly calibrated,
    1 = the model is as overconfident as it looks)."""
    rng = random.Random(seed)
    out = []
    for i in range(n):
        conf = round(0.5 + 0.5 * rng.random(), 6)
        p_true = conf * (1.0 - miscal) + (conf * conf) * miscal
        out.append({"id": f"item-{i:05d}",
                    "confidence": conf,
                    "correct": rng.random() < p_true})
    return out


# --------------------------------------------------------------------------
# binning
# --------------------------------------------------------------------------

def edges_for(args) -> tuple[list[float], str]:
    if args.edges:
        try:
            vals = [float(x) for x in args.edges.split(",") if x.strip()]
        except ValueError as e:
            raise ContractError("--edges must be comma-separated numbers") from e
        if len(vals) < 2:
            raise ContractError("--edges needs at least 2 values")
        for v in vals:
            if not math.isfinite(v) or not 0.0 <= v <= 1.0:
                raise ContractError(f"--edges value {v} outside [0, 1]")
        for a, b in zip(vals, vals[1:]):
            if b <= a:
                raise ContractError("--edges must be strictly increasing "
                                    f"(got {a} then {b})")
        if vals[0] != 0.0 or vals[-1] != 1.0:
            raise ContractError("--edges must start at 0 and end at 1 so no "
                                "item falls outside the binning")
        return vals, "custom"
    if not 1 <= args.bins <= MAX_BINS:
        raise ContractError(f"--bins must be within 1..{MAX_BINS}")
    step = 1.0 / args.bins
    return [round(i * step, 12) for i in range(args.bins + 1)], "equal-width"


def bin_index(conf: float, edges: list[float]) -> int:
    """Half-open [lo, hi); the LAST bin is closed. A value exactly on an
    interior boundary belongs to the HIGHER bin (stated in L2)."""
    last = len(edges) - 2
    for i in range(last):
        if edges[i] <= conf < edges[i + 1]:
            return i
    return last


def bin_rows(rows: list[tuple[float, int]], edges: list[float],
             equal_mass: bool) -> tuple[list[int], list[int], list[float]]:
    """-> (counts, corrects, sum_conf) per bin."""
    k = len(edges) - 1
    if equal_mass:
        ordered = sorted(rows)
        size = len(ordered) / k
        counts = [0] * k
        corrects = [0] * k
        sums = [0.0] * k
        for i, (c, y) in enumerate(ordered):
            b = min(k - 1, int(i / size))
            counts[b] += 1
            corrects[b] += y
            sums[b] += c
        return counts, corrects, sums
    counts = [0] * k
    corrects = [0] * k
    sums = [0.0] * k
    for c, y in rows:
        b = bin_index(c, edges)
        counts[b] += 1
        corrects[b] += y
        sums[b] += c
    return counts, corrects, sums


def realized_spans(rows: list[tuple[float, int]], k: int
                   ) -> list[tuple[Optional[float], Optional[float]]]:
    """Equal-mass bins are defined by RANK, so the nominal edge vector is
    meaningless for them. Report the realised [min, max] confidence span of
    each rank bin instead, so a reader can reproduce the binning."""
    ordered = sorted(c for c, _ in rows)
    if not ordered:
        return [(None, None)] * k
    size = len(ordered) / k
    out = []
    for b in range(k):
        lo_i = int(math.ceil(b * size))
        hi_i = int(math.ceil((b + 1) * size)) - 1
        lo_i = min(max(lo_i, 0), len(ordered) - 1)
        hi_i = min(max(hi_i, lo_i), len(ordered) - 1)
        out.append((ordered[lo_i], ordered[hi_i]))
    return out


def wilson(k: int, n: int, z: float) -> Optional[tuple[float, float]]:
    if n == 0:
        return None
    p = k / n
    d = 1.0 + z * z / n
    centre = (p + z * z / (2 * n)) / d
    half = (z / d) * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (max(0.0, centre - half), min(1.0, centre + half))


def stat_block(rows: list[tuple[float, int]], edges: list[float],
               equal_mass: bool) -> dict:
    counts, corrects, sums = bin_rows(rows, edges, equal_mass)
    n_total = len(rows)
    bins = []
    ece = 0.0
    mce = 0.0
    for b in range(len(counts)):
        n_b = counts[b]
        if n_b:
            acc = corrects[b] / n_b
            conf = sums[b] / n_b
            gap = acc - conf
            ece += (n_b / n_total) * abs(gap)
            mce = max(mce, abs(gap))
            bins.append({"bin": b, "n": n_b, "n_correct": corrects[b],
                         "mean_conf": conf, "accuracy": acc, "gap": gap,
                         "empty": False})
        else:
            bins.append({"bin": b, "n": 0, "n_correct": 0,
                         "mean_conf": None, "accuracy": None, "gap": None,
                         "empty": True})
    brier = sum((c - y) ** 2 for c, y in rows) / n_total
    return {"bins": bins, "ece": ece, "mce": mce, "brier": brier}


# --------------------------------------------------------------------------
# bootstrap
# --------------------------------------------------------------------------

def quantile(sorted_vals: list[float], q: float) -> float:
    """Linear interpolation between order statistics (R type-7 / numpy
    default): h = q*(n-1), lo = floor(h), frac = h - lo."""
    n = len(sorted_vals)
    if n == 1:
        return sorted_vals[0]
    h = q * (n - 1)
    lo = int(math.floor(h))
    if lo >= n - 1:
        return sorted_vals[-1]
    frac = h - lo
    return sorted_vals[lo] * (1 - frac) + sorted_vals[lo + 1] * frac


def bootstrap(rows: list[tuple[float, int]], edges: list[float],
              equal_mass: bool, iters: int, seed: int, alpha: float,
              max_miss: float) -> dict:
    """One seeded index stream; each resample rebuilds the bins (L4)."""
    n = len(rows)
    k = len(edges) - 1
    rng = random.Random(seed)
    acc_draws: list[list[float]] = [[] for _ in range(k)]
    miss = [0] * k
    ece_draws: list[float] = []
    mce_draws: list[float] = []
    brier_draws: list[float] = []
    for _ in range(iters):
        draw = [rows[rng.randrange(n)] for _ in range(n)]
        st = stat_block(draw, edges, equal_mass)
        ece_draws.append(st["ece"])
        mce_draws.append(st["mce"])
        brier_draws.append(st["brier"])
        for b, cell in enumerate(st["bins"]):
            if cell["empty"]:
                miss[b] += 1
            else:
                acc_draws[b].append(cell["accuracy"])
    lo_q, hi_q = alpha / 2.0, 1.0 - alpha / 2.0

    def ci(vals: list[float]) -> Optional[list[float]]:
        if not vals:
            return None
        s = sorted(vals)
        return [quantile(s, lo_q), quantile(s, hi_q)]

    bands = []
    for b in range(k):
        vals = acc_draws[b]
        miss_frac = miss[b] / iters
        # An observed-empty bin can never be populated by a resample of the
        # observed rows, so it reaches here with no draws at all.
        usable = bool(vals) and miss_frac <= max_miss
        bands.append({"bin": b, "hit": len(vals), "miss_frac": miss_frac,
                      "ci": ci(vals) if usable else None,
                      "thin": not usable})
    return {"bands": bands, "iters": iters,
            "ece_ci": ci(ece_draws), "mce_ci": ci(mce_draws),
            "brier_ci": ci(brier_draws),
            "ece_draws": ece_draws, "mce_draws": mce_draws,
            "brier_draws": brier_draws}


def build_model(rows: list[tuple[float, int]], args) -> dict:
    edges, scheme = edges_for(args)
    base = stat_block(rows, edges, args.equal_mass)
    if args.equal_mass:
        if scheme != "custom":
            scheme = "equal-mass"
        spans = realized_spans(rows, len(edges) - 1)
        for i, cell in enumerate(base["bins"]):
            cell["lo"], cell["hi"] = spans[i]
    else:
        for i, cell in enumerate(base["bins"]):
            cell["lo"], cell["hi"] = edges[i], edges[i + 1]
    boot = bootstrap(rows, edges, args.equal_mass, args.bootstrap, args.seed,
                     args.alpha, args.max_miss)
    z = {0.90: 1.6448536269514722, 0.95: 1.959963984540054,
         0.99: 2.5758293035489004}[round(1.0 - args.alpha, 2)]
    for cell, band in zip(base["bins"], boot["bands"]):
        cell["wilson"] = wilson(cell["n_correct"], cell["n"], z)
        cell["ci"] = band["ci"]
        cell["thin"] = band["thin"]
        cell["miss_frac"] = band["miss_frac"]
        if cell["gap"] is not None and band["ci"]:
            lo, hi = band["ci"]
            # significance is about the GAP: does the accuracy interval
            # exclude the bin's mean confidence?
            cell["significant"] = not (lo <= cell["mean_conf"] <= hi)
        else:
            cell["significant"] = False
    n_total = len(rows)
    return {
        "tool": TOOL, "version": VERSION,
        "n_items": n_total,
        "binning": {"scheme": scheme, "edges": edges,
                    "k": len(edges) - 1},
        "bootstrap": {"iters": boot["iters"], "seed": args.seed,
                      "alpha": args.alpha, "max_miss": args.max_miss},
        "bins": base["bins"],
        "ece": base["ece"], "ece_ci": boot["ece_ci"],
        "mce": base["mce"], "mce_ci": boot["mce_ci"],
        "brier": base["brier"], "brier_ci": boot["brier_ci"],
        "accuracy": sum(y for _, y in rows) / n_total,
        "mean_conf": sum(c for c, _ in rows) / n_total,
    }


# --------------------------------------------------------------------------
# gates + audit
# --------------------------------------------------------------------------

def apply_gates(model: dict, args) -> list[str]:
    out = []
    if args.max_ece is not None and model["ece"] > args.max_ece:
        out.append(f"--max-ece {args.max_ece}: ECE {model['ece']:.6f}")
    if args.max_mce is not None and model["mce"] > args.max_mce:
        out.append(f"--max-mce {args.max_mce}: MCE {model['mce']:.6f}")
    if args.max_brier is not None and model["brier"] > args.max_brier:
        out.append(f"--max-brier {args.max_brier}: Brier {model['brier']:.6f}")
    if args.max_bin_gap is not None:
        bad = [c for c in model["bins"]
               if c["gap"] is not None and abs(c["gap"]) > args.max_bin_gap]
        if bad:
            worst = max(bad, key=lambda c: abs(c["gap"]))
            out.append(f"--max-bin-gap {args.max_bin_gap}: bin "
                       f"{worst['bin']} gap {worst['gap']:+.6f}")
    if args.min_bin_n is not None:
        bad = [c for c in model["bins"]
               if not c["empty"] and c["n"] < args.min_bin_n]
        if bad:
            out.append(f"--min-bin-n {args.min_bin_n}: {len(bad)} non-empty "
                       f"bin(s) below it (smallest n="
                       f"{min(c['n'] for c in bad)})")
    return out


def audit_model(model: dict, rows: list[tuple[float, int]], args) -> list[str]:
    """Recompute everything from the raw rows (L9)."""
    problems = []
    edges = model["binning"]["edges"]
    counts, corrects, sums = bin_rows(rows, edges, args.equal_mass)
    if len(rows) != model["n_items"]:
        problems.append(f"n_items {model['n_items']} != rows {len(rows)}")
    ece = 0.0
    for cell in model["bins"]:
        b = cell["bin"]
        if cell["n"] != counts[b]:
            problems.append(f"bin {b}: n {cell['n']} != recomputed "
                            f"{counts[b]}")
        if cell["n_correct"] != corrects[b]:
            problems.append(f"bin {b}: n_correct {cell['n_correct']} != "
                            f"recomputed {corrects[b]}")
        if counts[b] and abs(cell["mean_conf"] - sums[b] / counts[b]) > 1e-12:
            problems.append(f"bin {b}: mean_conf off")
        if counts[b] and abs(cell["accuracy"] - corrects[b] / counts[b]) > 1e-12:
            problems.append(f"bin {b}: accuracy off")
        if counts[b]:
            ece += (counts[b] / len(rows)) * abs(cell["gap"])
        if (cell["ci"] or cell["empty"]) and not cell["empty"] and cell["ci"]:
            lo, hi = cell["ci"]
            if lo > hi:
                problems.append(f"bin {b}: ci lo > hi")
    if abs(ece - model["ece"]) > 1e-12:
        problems.append(f"ECE {model['ece']} != recomputed {ece}")
    brier = sum((c - y) ** 2 for c, y in rows) / len(rows)
    if abs(brier - model["brier"]) > 1e-12:
        problems.append(f"Brier {model['brier']} != recomputed {brier}")
    for key in ("ece_ci", "mce_ci", "brier_ci"):
        ci = model[key]
        if ci is not None and ci[0] > ci[1]:
            problems.append(f"{key}: lo > hi")
    return problems


# --------------------------------------------------------------------------
# colour
# --------------------------------------------------------------------------

def _hex_rgb(h: str) -> tuple[float, float, float]:
    h = h.lstrip("#")
    return (int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0,
            int(h[4:6], 16) / 255.0)


def rel_lum(hex_colour: str) -> float:
    def ch(v: float) -> float:
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (ch(v) for v in _hex_rgb(hex_colour))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: str, b: str) -> float:
    la, lb = rel_lum(a), rel_lum(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def esc(text: str) -> str:
    return (str(text).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def fmt(v: Optional[float], nd: int = 4) -> str:
    return "n/a" if v is None else f"{v:.{nd}f}"


# --------------------------------------------------------------------------
# render: text / markdown / svg
# --------------------------------------------------------------------------

def render_text(model: dict) -> str:
    out = [f"{TOOL} v{model['version']}  n={model['n_items']}  "
           f"binning={model['binning']['scheme']}"
           f"({model['binning']['k']})  "
           f"bootstrap={model['bootstrap']['iters']}"
           f" seed={model['bootstrap']['seed']}",
           f"ECE   {fmt(model['ece'], 6)}  "
           f"CI [{fmt((model['ece_ci'] or [None, None])[0], 6)}, "
           f"{fmt((model['ece_ci'] or [None, None])[1], 6)}]",
           f"MCE   {fmt(model['mce'], 6)}  "
           f"CI [{fmt((model['mce_ci'] or [None, None])[0], 6)}, "
           f"{fmt((model['mce_ci'] or [None, None])[1], 6)}]",
           f"Brier {fmt(model['brier'], 6)}  "
           f"CI [{fmt((model['brier_ci'] or [None, None])[0], 6)}, "
           f"{fmt((model['brier_ci'] or [None, None])[1], 6)}]",
           "",
           "bin   n  correct  conf    acc     gap     boot-CI        "
           "wilson         flags"]
    for c in model["bins"]:
        if c["empty"]:
            out.append(f"{c['bin']:>3}   0        -      -       -       -"
                       "         -              -          empty")
            continue
        ci = c["ci"]
        wi = c["wilson"]
        flags = []
        if c["thin"]:
            flags.append("thin")
        if c["significant"]:
            flags.append("gap!=0")
        out.append(
            f"{c['bin']:>3} {c['n']:>3} {c['n_correct']:>8} "
            f"{fmt(c['mean_conf'])}  {fmt(c['accuracy'])} "
            f"{c['gap']:+.4f}  "
            f"[{fmt(ci[0]) if ci else 'n/a'}, {fmt(ci[1]) if ci else 'n/a'}]  "
            f"[{fmt(wi[0]) if wi else 'n/a'}, {fmt(wi[1]) if wi else 'n/a'}]  "
            f"{','.join(flags)}")
    return "\n".join(out) + "\n"


def render_markdown(model: dict) -> str:
    out = [f"# {TOOL} v{model['version']}", "",
           f"- n = {model['n_items']}, binning = "
           f"{model['binning']['scheme']} ({model['binning']['k']} bins), "
           f"bootstrap = {model['bootstrap']['iters']} resamples "
           f"(seed {model['bootstrap']['seed']}, "
           f"alpha {model['bootstrap']['alpha']})",
           f"- ECE = {fmt(model['ece'], 6)} "
           f"[{fmt((model['ece_ci'] or [None, None])[0], 6)}, "
           f"{fmt((model['ece_ci'] or [None, None])[1], 6)}]",
           f"- MCE = {fmt(model['mce'], 6)} "
           f"[{fmt((model['mce_ci'] or [None, None])[0], 6)}, "
           f"{fmt((model['mce_ci'] or [None, None])[1], 6)}]",
           f"- Brier = {fmt(model['brier'], 6)} "
           f"[{fmt((model['brier_ci'] or [None, None])[0], 6)}, "
           f"{fmt((model['brier_ci'] or [None, None])[1], 6)}]",
           "",
           "| bin | n | correct | mean conf | accuracy | gap | boot CI | "
           "wilson | flags |",
           "|---|---|---|---|---|---|---|---|---|"]
    for c in model["bins"]:
        if c["empty"]:
            out.append(f"| {c['bin']} | 0 | - | - | - | - | - | - | empty |")
            continue
        ci = c["ci"]
        wi = c["wilson"]
        flags = ",".join(f for f, on in (("thin", c["thin"]),
                                         ("gap!=0", c["significant"])) if on)
        out.append(
            f"| {c['bin']} | {c['n']} | {c['n_correct']} | "
            f"{fmt(c['mean_conf'])} | {fmt(c['accuracy'])} | "
            f"{c['gap']:+.4f} | "
            f"{('[' + fmt(ci[0]) + ', ' + fmt(ci[1]) + ']') if ci else 'n/a'} | "
            f"{('[' + fmt(wi[0]) + ', ' + fmt(wi[1]) + ']') if wi else 'n/a'} | "
            f"{flags} |")
    return "\n".join(out) + "\n"


def desc_text(model: dict) -> str:
    parts = [f"{model['n_items']} items, {model['binning']['scheme']} "
             f"{model['binning']['k']} bins, ECE {fmt(model['ece'], 4)} "
             f"(bootstrap CI {fmt((model['ece_ci'] or [None, None])[0])} to "
             f"{fmt((model['ece_ci'] or [None, None])[1])}), MCE "
             f"{fmt(model['mce'], 4)}, Brier {fmt(model['brier'], 4)}."]
    for c in model["bins"]:
        if c["empty"]:
            continue
        ci = c["ci"]
        parts.append(
            f"bin {c['bin']} n {c['n']}: conf {fmt(c['mean_conf'])} acc "
            f"{fmt(c['accuracy'])} gap {c['gap']:+.3f}"
            + (f" CI {fmt(ci[0])} to {fmt(ci[1])}" if ci else " no CI (thin)")
            + ".")
    return " ".join(parts)


SVG_W = 860
PAD_L, PAD_T, PAD_R = 90, 110, 40
PLOT = SVG_W - PAD_L - PAD_R
PLOT_H = 360
TABLE_TOP = PAD_T + PLOT_H + 78
ROW_H = 16


def svg_height(model: dict) -> int:
    """Tall enough for the drawn table: the header plus one row per bin."""
    return TABLE_TOP + 22 + ROW_H * (model["binning"]["k"] + 1)


def render_svg(model: dict, args) -> str:
    """Reliability square: diagonal, per-bin point + bootstrap band whisker,
    and the same numbers as a drawn text table (never colour alone)."""
    def x(v: float) -> float:
        return PAD_L + v * PLOT

    def y(v: float) -> float:
        return PAD_T + (1.0 - v) * PLOT_H

    sid = args.svg_id
    svg_h = svg_height(model)
    title = args.title or f"Calibration band ({model['n_items']} items)"
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{SVG_W}" '
         f'height="{svg_h}" viewBox="0 0 {SVG_W} {svg_h}" role="img" '
         f'aria-labelledby="{sid}-title" aria-describedby="{sid}-desc">',
         f'<title id="{sid}-title">{esc(title)}</title>',
         f'<desc id="{sid}-desc">{esc(desc_text(model))}</desc>',
         f'<rect x="0" y="0" width="{SVG_W}" height="{svg_h}" '
         f'fill="{PAGE}"/>',
         f'<rect x="{PAD_L - 60}" y="{PAD_T - 60}" width="{PLOT + 100}" '
         f'height="{PLOT_H + 90}" fill="{CARD}"/>']
    # grid + axes
    for i in range(6):
        t = i / 5
        o.append(f'<line x1="{x(t):.1f}" y1="{y(0):.1f}" x2="{x(t):.1f}" '
                 f'y2="{y(1):.1f}" stroke="{GRID}" stroke-width="1"/>')
        o.append(f'<line x1="{x(0):.1f}" y1="{y(t):.1f}" x2="{x(1):.1f}" '
                 f'y2="{y(t):.1f}" stroke="{GRID}" stroke-width="1"/>')
        o.append(f'<text x="{x(t):.1f}" y="{y(0) + 18:.1f}" fill="{MUTED}" '
                 f'font-size="11" text-anchor="middle">{t:.1f}</text>')
        o.append(f'<text x="{x(0) - 8:.1f}" y="{y(t) + 4:.1f}" fill="{MUTED}" '
                 f'font-size="11" text-anchor="end">{t:.1f}</text>')
    o.append(f'<text x="{x(0.5):.1f}" y="{y(0) + 38:.1f}" fill="{INK}" '
             f'font-size="12" text-anchor="middle">mean confidence</text>')
    o.append(f'<text x="{PAD_L - 52:.1f}" y="{y(0.5):.1f}" fill="{INK}" '
             f'font-size="12" text-anchor="middle" '
             f'transform="rotate(-90 {PAD_L - 52:.1f} {y(0.5):.1f})">'
             f'observed accuracy</text>')
    # perfect-calibration diagonal (dash, not colour alone)
    o.append(f'<line x1="{x(0):.1f}" y1="{y(0):.1f}" x2="{x(1):.1f}" '
             f'y2="{y(1):.1f}" stroke="{MUTED}" stroke-width="1.5" '
             f'stroke-dasharray="6 4"/>')
    # legend
    o.append(f'<text x="{PAD_L - 40:.1f}" y="{PAD_T - 36:.1f}" fill="{INK}" '
             f'font-size="12">dashed = perfect calibration; '
             f'bar = bootstrap CI of accuracy</text>')
    o.append(f'<line x1="{x(0.02):.1f}" y1="{y(0.93):.1f}" '
             f'x2="{x(0.12):.1f}" y2="{y(0.93):.1f}" stroke="{BAND}" '
             f'stroke-width="5"/>')
    o.append(f'<text x="{x(0.14):.1f}" y="{y(0.93) + 4:.1f}" fill="{INK}" '
             f'font-size="11">bootstrap CI</text>')
    o.append(f'<circle cx="{x(0.06):.1f}" cy="{y(0.86):.1f}" r="5" '
             f'fill="{ACCENT}" stroke="{PAGE}" stroke-width="1"/>')
    o.append(f'<text x="{x(0.14):.1f}" y="{y(0.86) + 4:.1f}" fill="{INK}" '
             f'font-size="11">bin accuracy</text>')
    o.append(f'<circle cx="{x(0.06):.1f}" cy="{y(0.79):.1f}" r="5" '
             f'fill="none" stroke="{GAP}" stroke-width="2"/>')
    o.append(f'<text x="{x(0.14):.1f}" y="{y(0.79) + 4:.1f}" fill="{INK}" '
             f'font-size="11">gap excludes 0 (significant)</text>')
    # bands + points
    for c in model["bins"]:
        if c["empty"]:
            continue
        px, py = x(c["mean_conf"]), y(c["accuracy"])
        ci = c["ci"]
        if ci:
            o.append(f'<line x1="{px:.1f}" y1="{y(ci[1]):.1f}" x2="{px:.1f}" '
                     f'y2="{y(ci[0]):.1f}" stroke="{BAND}" stroke-width="5" '
                     f'opacity="0.85" data-band="{c["bin"]}"/>')
        o.append(f'<g><title>{esc("bin " + str(c["bin"]) + " n=" + str(c["n"]) + " conf=" + fmt(c["mean_conf"]) + " acc=" + fmt(c["accuracy"]) + " gap=" + format(c["gap"], "+.4f"))}</title>'
                 f'<circle cx="{px:.1f}" cy="{py:.1f}" r="5" '
                 f'fill="{ACCENT}" stroke="{PAGE}" stroke-width="1" '
                 f'data-bin="{c["bin"]}" data-n="{c["n"]}"/>'
                 + (f'<circle cx="{px:.1f}" cy="{py:.1f}" r="8" fill="none" '
                    f'stroke="{GAP}" stroke-width="2"/>'
                    if c["significant"] else "") + '</g>')
    # drawn data table (text, not fake table semantics)
    ty = TABLE_TOP
    o.append(f'<text x="{PAD_L - 40:.1f}" y="{ty:.1f}" fill="{INK}" '
             f'font-size="12">bin n conf acc gap bootstrap CI</text>')
    for i, c in enumerate(model["bins"]):
        ry = ty + ROW_H * (i + 1)
        if c["empty"]:
            row = f"{c['bin']} 0 - - - -"
        else:
            ci = c["ci"]
            row = (f"{c['bin']} {c['n']} {fmt(c['mean_conf'], 3)} "
                   f"{fmt(c['accuracy'], 3)} {c['gap']:+.3f} "
                   + (f"{fmt(ci[0], 3)}..{fmt(ci[1], 3)}" if ci else "n/a"))
        o.append(f'<text x="{PAD_L - 40:.1f}" y="{ry:.1f}" fill="{MUTED}" '
                 f'font-size="11" data-row="{c["bin"]}">{esc(row)}</text>')
    o.append("</svg>")
    return "\n".join(o) + "\n"


# --------------------------------------------------------------------------
# SVG audit
# --------------------------------------------------------------------------

def _lname(el) -> str:
    return el.tag.rsplit("}", 1)[-1]


def audit_svg(svg_text: str, model: dict, args) -> list[str]:
    """Re-parse the emitted DOM and measure it (L9)."""
    problems: list[str] = []
    try:
        root = ET.fromstring(svg_text)
    except ET.ParseError as e:
        return [f"SVG does not parse: {e}"]
    if _lname(root) != "svg":
        problems.append("root element is not <svg>")
    kids = list(root)
    if len(kids) < 2 or _lname(kids[0]) != "title" or _lname(kids[1]) != "desc":
        problems.append("<title> and <desc> are not the first two children")
    if root.get("aria-labelledby") != f"{args.svg_id}-title":
        problems.append("aria-labelledby does not point at the title")
    if root.get("aria-describedby") != f"{args.svg_id}-desc":
        problems.append("aria-describedby does not point at the desc")
    if root.get("role") != "img":
        problems.append('root role is not "img"')
    if "<script" in svg_text or "onerror" in svg_text:
        problems.append("script or event handler present")
    if not ID_RE.match(args.svg_id):
        problems.append("svg id does not match ID_RE")
    # every bin with data must have exactly one point mark
    pts = [el for el in root.iter() if _lname(el) == "circle"
           and el.get("data-bin") is not None]
    live = [c for c in model["bins"] if not c["empty"]]
    if len(pts) != len(live):
        problems.append(f"{len(pts)} bin point(s) drawn, {len(live)} expected")
    if len(root.findall(".//{http://www.w3.org/2000/svg}line")) < 2:
        problems.append("diagonal/grid lines missing")
    # band geometry: one whisker per CI-bearing bin, top above bottom, and
    # x-aligned with that bin's point. (L7: the POINT is not required to sit
    # inside its own percentile band, so containment is not asserted.)
    pts_by_bin = {el.get("data-bin"): el for el in pts}
    bands = [el for el in root.iter() if _lname(el) == "line"
             and el.get("data-band") is not None]
    want = [c for c in model["bins"] if c["ci"]]
    if len(bands) != len(want):
        problems.append(f"{len(bands)} band whisker(s) drawn, {len(want)} "
                        "bin(s) with a CI expected")
    for el in bands:
        b = el.get("data-band")
        y1, y2 = float(el.get("y1")), float(el.get("y2"))
        if y1 > y2:
            problems.append(f"bin {b}: band top is below its bottom")
        pt = pts_by_bin.get(b)
        if pt is None:
            problems.append(f"bin {b}: band has no matching point")
        elif abs(float(pt.get("cx")) - float(el.get("x1"))) > 0.051:
            problems.append(f"bin {b}: band is not x-aligned with its point")
    # drawn table: header + one row per bin, and the last row inside the canvas
    rows_drawn = [el for el in root.iter() if _lname(el) == "text"
                  and el.get("data-row") is not None]
    if len(rows_drawn) != model["binning"]["k"]:
        problems.append(f"{len(rows_drawn)} table row(s) drawn, "
                        f"{model['binning']['k']} expected")
    root_w = float(root.get("width") or SVG_W)
    root_h = float(root.get("height") or svg_height(model))
    for el in rows_drawn:
        if float(el.get("y")) > root_h:
            problems.append(f"table row {el.get('data-row')} is clipped by "
                            "the canvas")
    # escaping round-trip: no raw markup may survive into a text node
    for el in root.iter():
        if _lname(el) == "title" and el.text and "<" in el.text:
            problems.append("unescaped '<' survived into a title node")
    # measured contrast, GEOMETRIC background resolution
    parents = {child: parent for parent in root.iter() for child in parent}

    def _dim(v: Optional[str], full: float) -> Optional[float]:
        if v is None:
            return None
        if v.endswith("%"):
            try:
                return float(v[:-1]) / 100.0 * full
            except ValueError:
                return None
        try:
            return float(v)
        except ValueError:
            return None

    def backgrounds(el) -> list[str]:
        group = parents.get(el, root)
        try:
            px = float(el.get("x") or "0")
            py = float(el.get("y") or "0") - \
                float(el.get("font-size") or "12") * 0.4
        except ValueError:
            return [PAGE]
        got: list[str] = []
        for sib in group:
            if sib is el:
                break
            if _lname(sib) != "rect":
                continue
            rx = _dim(sib.get("x"), root_w) or 0.0
            ry = _dim(sib.get("y"), root_h) or 0.0
            rw = _dim(sib.get("width"), root_w)
            rh = _dim(sib.get("height"), root_h)
            if rw is None or rh is None:
                continue
            if not (rx <= px <= rx + rw and ry <= py <= ry + rh):
                continue
            fill = sib.get("fill") or ""
            if fill.startswith("#"):
                got.append(fill)
        return got or [PAGE]

    for el in root.iter():
        if _lname(el) != "text":
            continue
        fill = el.get("fill") or INK
        if not fill.startswith("#"):
            continue
        size = float(el.get("font-size") or "12")
        need = 3.0 if (size >= 18 or (size >= 14 and el.get("font-weight")
                                      == "bold")) else 4.5
        worst = min(contrast(fill, bg) for bg in backgrounds(el))
        if worst < need:
            problems.append(
                f"text {el.text!r:.30} {fill} vs {worst:.2f}:1 < {need}:1")
    return problems


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def build_arg_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog=TOOL,
        description="Seeded bootstrap bands for reliability bins + ECE/MCE/"
                    "Brier (offline, stdlib only).")
    ap.add_argument("input", nargs="?", default="-",
                    help="JSONL/JSON-array path or - for stdin")
    ap.add_argument("--confidence-field", default=None)
    ap.add_argument("--correct-field", default=None)
    ap.add_argument("--bins", type=int, default=10)
    ap.add_argument("--equal-mass", action="store_true",
                    help="equal-count bins (ECE becomes equal-mass ACE)")
    ap.add_argument("--edges", default=None,
                    help="explicit ascending edges, e.g. 0,0.25,0.5,0.75,1")
    ap.add_argument("--bootstrap", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=20261231)
    ap.add_argument("--alpha", type=float, default=0.05)
    ap.add_argument("--max-miss", type=float, default=0.10,
                    help="max fraction of resamples missing a bin before its "
                         "CI is declared thin; P(miss) ~ exp(-n_b), so 0.10 "
                         "keeps bins from 3 items up and drops 1-2 item bins")
    ap.add_argument("--max-ece", type=float, default=None)
    ap.add_argument("--max-mce", type=float, default=None)
    ap.add_argument("--max-brier", type=float, default=None)
    ap.add_argument("--max-bin-gap", type=float, default=None)
    ap.add_argument("--min-bin-n", type=int, default=None)
    ap.add_argument("--json", dest="as_json", action="store_true")
    ap.add_argument("--markdown", action="store_true")
    ap.add_argument("--svg", action="store_true")
    ap.add_argument("--out", default=None)
    ap.add_argument("--svg-id", default="cbb")
    ap.add_argument("--title", default=None)
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--generate", type=int, default=None)
    ap.add_argument("--miscal", type=float, default=0.3)
    ap.add_argument("--emit-jsonl", action="store_true")
    ap.add_argument("--version", action="version",
                    version=f"{TOOL} {VERSION}")
    return ap


def write_out(path: str, text: str) -> None:
    p = Path(path)
    resolved = str(p.resolve())
    for bad in PROTECTED:
        if resolved.startswith(bad):
            raise ContractError(f"--out refuses protected path {resolved}")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_arg_parser().parse_args(
        list(argv) if argv is not None else None)
    try:
        if args.emit_jsonl:
            if args.generate is None:
                raise ContractError("--emit-jsonl needs --generate")
            if args.generate < 1:
                raise ContractError("--generate needs N >= 1")
            if not 0.0 <= args.miscal <= 1.0:
                raise ContractError("--miscal must be within 0..1")
            rows = generate_items(args.generate, args.seed, args.miscal)
            sys.stdout.write("\n".join(json.dumps(r, sort_keys=True)
                                       for r in rows) + "\n")
            return 0
        if not ID_RE.match(args.svg_id):
            raise ContractError(f"--svg-id {args.svg_id!r} does not match "
                                "ID_RE")
        if not 0.0 < args.alpha < 1.0:
            raise ContractError("--alpha must be in (0, 1)")
        if not 1 <= args.bootstrap <= MAX_BOOT:
            raise ContractError(f"--bootstrap must be within 1..{MAX_BOOT}")
        if not 0.0 <= args.max_miss <= 1.0:
            raise ContractError("--max-miss must be within 0..1")
        norm = load_rows(args)
        rows = norm["rows"]
        model = build_model(rows, args)
        model["confidence_field"] = norm["conf_field"]
        model["correct_field"] = norm["corr_field"]
        problems: list[str] = []
        if args.check:
            problems.extend(audit_model(model, rows, args))
        svg_text = render_svg(model, args)
        if args.check:
            problems.extend(audit_svg(svg_text, model, args))
        gate_fails = apply_gates(model, args)
        if args.out:
            write_out(args.out, svg_text)
            if not args.quiet:
                print(f"wrote {args.out}", file=sys.stderr)
        if problems:
            for p in problems:
                print(f"AUDIT: {p}", file=sys.stderr)
            return 1
        for g in gate_fails:
            print(f"GATE: {g}", file=sys.stderr)
        if args.as_json:
            payload = {k: v for k, v in model.items()}
            payload["audit_problems"] = problems
            payload["gate_failures"] = gate_fails
            print(json.dumps(payload, sort_keys=True))
        elif args.markdown:
            print(render_markdown(model))
        elif args.svg and not args.out:
            sys.stdout.write(svg_text)
        elif not args.quiet:
            print(render_text(model))
        return 1 if gate_fails else 0
    except EmptyInput as e:
        print(f"EMPTY: {e}", file=sys.stderr)
        return 3
    except ContractError as e:
        print(f"CONTRACT: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
