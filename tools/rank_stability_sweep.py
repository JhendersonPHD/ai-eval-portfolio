#!/usr/bin/env python3
"""rank_stability_sweep.py -- Kendall tau-b rank stability of a leaderboard under weight sweeps.

Question answered: my leaderboard is a weighted composite of several objectives.
If I had picked slightly different weights, would the ordering have survived?
This tool sweeps the weight simplex, recomputes the composite and the competition
ranks at every point, and reports how far the ordering moves: the tie-corrected
Kendall tau-b against the baseline ranking, each model's best/worst rank, the
share of weight vectors in which it holds a top-1 or top-k slot, and the share of
weight vectors that change WHO WINS.

WHAT THIS IS NOT
----------------
``tools/rubric_weight_sensitivity_slope_html.py`` compares exactly TWO weight
scenarios and draws the slope between them. ``tools/cost_quality_rank.py`` scores
one fixed weight vector and ranks once. ``tools/length_accuracy_corr.py`` and
``scripts/rank_corr.py`` correlate two continuous columns; neither ranks a
composite nor perturbs its weights. This tool owns the *sweep* axis: the whole
simplex, a rank-agreement statistic per point, and win-share attribution.

LAWS
----
L1  CONTRACT. JSON in: ``{"objectives": {name: direction}, "rows": [{...}]}``
    (direction is ``higher``/``lower``/``max``/``min``, or an object carrying
    ``direction``). A bare list of row objects is accepted when ``--objective
    NAME[:higher|lower]`` supplies the schema. Every row needs a non-empty
    model name and a finite number for every objective. Model names must be
    unique. At least 2 models and at least 1 objective, else exit 2.
L2  DIRECTION LAW. A ``lower``-is-better objective is flipped after min-max
    normalisation, so relabelling an objective's direction is the only thing
    that can invert it; the reported direction is echoed per objective.
L3  SCALE LAW. Weights are normalised to sum 1 before use, so multiplying the
    baseline weight vector by any positive constant cannot move any composite,
    any rank, or any reported statistic.
L4  ZERO-WEIGHT LAW. An objective weighted 0 is still parsed, still normalised
    and still listed, but cannot move the composite at any sweep point.
L5  SPREAD LAW. A constant objective column normalises to 0 for every model
    (no spread, no penalty) and is reported as ``constant``.
L6  TIE LAW. Composites are compared after rounding to ``--tie-digits`` (12 by
    default), so equal composites get equal competition ranks (1,2,2,4). Rank-1
    attribution is a SET: every model tied at rank 1 is credited, and a point
    "flips" only when the rank-1 set differs from the baseline's.
L7  TAU LAW. Agreement is tie-corrected Kendall tau-b,
    ``(C-D)/sqrt((n0-n1)(n0-n2))``. tau-a is reported alongside. An all-tied
    vector has an undefined tau-b (denominator 0) and is counted as
    ``degenerate``, never silently coerced to 0 or 1.
L8  SIMPLEX LAW. ``--grid-step`` yields exactly ``C(S+k-1, k-1)`` weight
    vectors with ``S = round(1/step)``, every one non-negative and summing to 1
    within 1e-9, and the grid contains the baseline direction whenever the
    baseline is on the lattice.
L9  IDENTITY LAW. The baseline weight vector is evaluated as its own sweep
    point: tau is exactly 1.0 there, flip is False, and every model's
    best == worst == baseline rank.
L10 GATE LAW. ``--min-tau`` fails on any point whose tau-b is below it AND on
    any degenerate point (an undefined rank correlation is not a pass).
    ``--max-flip-rate`` fails when the share of flipping points exceeds it.
    Gate trip is exit 3; a law violation is exit 1; bad input is exit 2.
L11 SVG LAW. The emitted SVG has no ``<script>``, no NaN/inf in any attribute,
    no empty text, every text box inside the viewBox, declared foreground /
    background contrast >= 4.5:1 for text and >= 3:1 for marks, and mark counts
    that match the model recomputation exactly.
L12 DUAL AUDIT LAW. ``--check`` runs the model audit (independent recomputation
    of composites, ranks, tau and share arithmetic from the parsed input) and
    the SVG DOM audit. Either failing is exit 1.

Exit codes: 0 clean, 1 law/audit violation, 2 bad input, 3 gate tripped.
Pure stdlib, zero network, zero writes outside ``--out``/``--json``.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys
from itertools import combinations_with_replacement
from typing import Dict, List, Optional, Sequence, Tuple

SCHEMA = "rank-stability-sweep/v1"
TOOL = "rank_stability_sweep"
HIGHER = ("higher", "high", "max", "maximize", "up", "+")
LOWER = ("lower", "low", "min", "minimize", "down", "-")
DEFAULT_TIE_DIGITS = 12
TIE_EPS = 1e-9

# Declared SVG palette. The audit checks contrast from THESE constants rather
# than by probing rendered pixels: a pixel probe can be fooled by an overlapping
# mark, and a wrong-but-constant probe is worse than no probe at all.
BG = "#101418"
PANEL = "#161b22"
GRID = "#30363d"
TEXT_FG = "#e6edf3"
MUTED_FG = "#9198a1"
BAR_FG = "#4c9be8"
DOT_FG = "#f0b429"
ALERT_FG = "#f85149"


class Violation(Exception):
    """A law was broken by the tool's own output (exit 1)."""


class BadInput(Exception):
    """The input or the flags are unusable (exit 2)."""


def _diag(prefix: str, msg: str) -> None:
    sys.stderr.write(f"{prefix}: {msg}\n")


# ---------------------------------------------------------------- input ----
def _direction_of(raw: object, name: str) -> str:
    if isinstance(raw, dict):
        raw = raw.get("direction", raw.get("higher_is_better"))
        if isinstance(raw, bool):
            return "higher" if raw else "lower"
    if not isinstance(raw, str):
        raise BadInput(f"objective {name!r} needs a direction string")
    key = raw.strip().lower()
    if key in HIGHER:
        return "higher"
    if key in LOWER:
        return "lower"
    raise BadInput(f"objective {name!r} direction {raw!r} not higher/lower")


def parse_input(payload: object, objective_flags: Sequence[str]) -> dict:
    """Return ``{objectives: [(name, direction)], rows: [(model, [values])]}``."""
    declared: Dict[str, str] = {}
    raw_rows: object
    if isinstance(payload, dict):
        obj = payload.get("objectives")
        if obj is not None:
            if not isinstance(obj, dict) or not obj:
                raise BadInput("'objectives' must be a non-empty object")
            for name, raw in obj.items():
                declared[str(name)] = _direction_of(raw, str(name))
        for key in ("rows", "items", "records", "results", "models"):
            if key in payload:
                raw_rows = payload[key]
                break
        else:
            raise BadInput("input object has no rows/items/records/results/models list")
    elif isinstance(payload, list):
        raw_rows = payload
    else:
        raise BadInput("input must be a JSON object or a list of row objects")

    for flag in objective_flags:
        if ":" in flag:
            name, _, direction = flag.partition(":")
            declared[name.strip()] = _direction_of(direction, name.strip())
        else:
            declared.setdefault(flag.strip(), "higher")

    if not isinstance(raw_rows, list) or not raw_rows:
        raise BadInput("rows must be a non-empty list")
    if not declared:
        raise BadInput("no objectives declared: add 'objectives' or --objective flags")

    names = list(declared)
    rows: List[Tuple[str, List[float]]] = []
    seen = set()
    for idx, row in enumerate(raw_rows):
        if not isinstance(row, dict):
            raise BadInput(f"row {idx} is not an object")
        model = row.get("model", row.get("name", row.get("id")))
        if not isinstance(model, str) or not model.strip():
            raise BadInput(f"row {idx} has no non-empty model/name/id")
        model = model.strip()
        if model in seen:
            raise BadInput(f"duplicate model name {model!r}")
        seen.add(model)
        values: List[float] = []
        for name in names:
            if name not in row:
                raise BadInput(f"model {model!r} is missing objective {name!r}")
            raw = row[name]
            if isinstance(raw, bool) or not isinstance(raw, (int, float)):
                raise BadInput(f"model {model!r} objective {name!r} is not a number")
            val = float(raw)
            if not math.isfinite(val):
                raise BadInput(f"model {model!r} objective {name!r} is not finite")
            values.append(val)
        rows.append((model, values))

    if len(rows) < 2:
        raise BadInput("need at least 2 models to rank")
    return {"objectives": [(n, declared[n]) for n in names], "rows": rows}


# ------------------------------------------------------------- weights ----
def parse_weights(spec: Optional[str], k: int) -> List[float]:
    if spec is None:
        return [1.0 / k] * k
    parts = [p.strip() for p in spec.split(",") if p.strip()]
    if len(parts) != k:
        raise BadInput(f"--weights needs {k} comma-separated values, got {len(parts)}")
    out: List[float] = []
    for p in parts:
        try:
            val = float(p)
        except ValueError:
            raise BadInput(f"--weights value {p!r} is not a number") from None
        if not math.isfinite(val):
            raise BadInput(f"--weights value {p!r} is not finite")
        if val < 0:
            raise BadInput(f"--weights value {p!r} is negative")
        out.append(val)
    if sum(out) <= 0:
        raise BadInput("--weights sums to zero")
    return normalise_weights(out)


def normalise_weights(weights: Sequence[float]) -> List[float]:
    total = math.fsum(weights)
    if total <= 0:
        raise BadInput("weight vector sums to zero")
    return [w / total for w in weights]


def simplex_grid(k: int, step: float) -> List[List[float]]:
    """Every lattice point of the k-simplex at resolution ``step``."""
    if not (0 < step <= 1):
        raise BadInput("--grid-step must be in (0, 1]")
    s = int(round(1.0 / step))
    if s < 1 or abs(s * step - 1.0) > 1e-9:
        raise BadInput(f"--grid-step {step} does not divide 1 evenly")
    out: List[List[float]] = []
    for combo in combinations_with_replacement(range(k), s):
        counts = [0] * k
        for c in combo:
            counts[c] += 1
        out.append([c / s for c in counts])
    return out


def dirichlet_draws(k: int, conc: float, draws: int, seed: int) -> List[List[float]]:
    if conc <= 0:
        raise BadInput("--dirichlet-conc must be > 0")
    if draws < 1:
        raise BadInput("--dirichlet-draws must be >= 1")
    rng = random.Random(seed)
    out: List[List[float]] = []
    for _ in range(draws):
        gammas = [rng.gammavariate(conc, 1.0) for _ in range(k)]
        total = math.fsum(gammas)
        if total <= 0:  # degenerate draw; fall back to uniform
            out.append([1.0 / k] * k)
        else:
            out.append([g / total for g in gammas])
    return out


# --------------------------------------------------------------- model ----
def normalise_columns(
    objectives: Sequence[Tuple[str, str]], rows: Sequence[Tuple[str, List[float]]]
) -> Tuple[List[List[float]], List[dict]]:
    """Min-max normalise per objective with direction flip. Returns matrix + meta."""
    k = len(objectives)
    norm: List[List[float]] = [[0.0] * k for _ in rows]
    meta: List[dict] = []
    for j, (name, direction) in enumerate(objectives):
        col = [vals[j] for _, vals in rows]
        lo, hi = min(col), max(col)
        spread = hi - lo
        constant = spread <= 0.0
        for i, vals in enumerate(rows):
            v = vals[1][j]
            if constant:
                norm[i][j] = 0.0
            elif direction == "higher":
                norm[i][j] = (v - lo) / spread
            else:
                norm[i][j] = (hi - v) / spread
        meta.append(
            {
                "objective": name,
                "direction": direction,
                "min": lo,
                "max": hi,
                "spread": spread,
                "constant": constant,
            }
        )
    return norm, meta


def composites(norm: Sequence[Sequence[float]], weights: Sequence[float]) -> List[float]:
    return [math.fsum(w * row[j] for j, w in enumerate(weights)) for row in norm]


def competition_ranks(values: Sequence[float], tie_digits: int) -> List[int]:
    """1-based competition ranks, descending by value; equal values share a rank.

    Competition ranking skips the positions consumed by a tie group, so four
    values ``0.9, 0.5, 0.5, 0.1`` rank ``1, 2, 2, 4`` -- NOT ``1, 2, 2, 3``.
    Ranking by position in the distinct-value ordering would understate the
    rank of everything below a tie and silently corrupt every rank-difference
    statistic computed from it.
    """
    keyed = [round(v, tie_digits) for v in values]
    return [1 + sum(1 for other in keyed if other > v) for v in keyed]


def kendall_tau(xs: Sequence[float], ys: Sequence[float]) -> dict:
    """Tie-corrected tau-b and tau-a. ``tau_b`` is None when undefined."""
    n = len(xs)
    if n != len(ys):
        raise Violation("kendall_tau length mismatch")
    if n < 2:
        return {"n": n, "concordant": 0, "discordant": 0, "tau_a": None, "tau_b": None}
    xk = [round(float(v), DEFAULT_TIE_DIGITS) for v in xs]
    yk = [round(float(v), DEFAULT_TIE_DIGITS) for v in ys]
    conc = disc = 0
    for i in range(n):
        for j in range(i + 1, n):
            dx = xk[i] - xk[j]
            dy = yk[i] - yk[j]
            if dx == 0 or dy == 0:
                continue
            if (dx > 0) == (dy > 0):
                conc += 1
            else:
                disc += 1
    n0 = n * (n - 1) // 2
    n1 = _tie_pairs(xk)
    n2 = _tie_pairs(yk)
    tau_a = (conc - disc) / n0 if n0 else None
    denom_sq = (n0 - n1) * (n0 - n2)
    tau_b = (conc - disc) / math.sqrt(denom_sq) if denom_sq > 0 else None
    return {
        "n": n,
        "n0": n0,
        "n1": n1,
        "n2": n2,
        "concordant": conc,
        "discordant": disc,
        "tau_a": tau_a,
        "tau_b": tau_b,
    }


def _tie_pairs(keys: Sequence[float]) -> int:
    counts: Dict[float, int] = {}
    for v in keys:
        counts[v] = counts.get(v, 0) + 1
    return sum(c * (c - 1) // 2 for c in counts.values() if c > 1)


def sweep(
    objectives: Sequence[Tuple[str, str]],
    rows: Sequence[Tuple[str, List[float]]],
    baseline_w: Sequence[float],
    weight_points: Sequence[Sequence[float]],
    tie_digits: int,
    top_k: int,
) -> dict:
    norm, meta = normalise_columns(objectives, rows)
    models = [m for m, _ in rows]
    base_comp = composites(norm, baseline_w)
    base_ranks = competition_ranks(base_comp, tie_digits)
    base_top = {models[i] for i, r in enumerate(base_ranks) if r == 1}

    n_models = len(models)
    top_k = max(1, min(top_k, n_models))

    best = [base_ranks[i] for i in range(n_models)]
    worst = list(base_ranks)
    top1_hits = [0] * n_models
    topk_hits = [0] * n_models
    taus: List[Optional[float]] = []
    tau_as: List[Optional[float]] = []
    degenerate = 0
    flips = 0
    points: List[dict] = []

    for w in weight_points:
        wn = normalise_weights(w)
        comp = composites(norm, wn)
        ranks = competition_ranks(comp, tie_digits)
        # Tau is computed on the RANK vectors, not the composites: the leaderboard
        # is the ordering, and ranks carry exactly the tie structure that
        # competition_ranks produced at --tie-digits. Correlating the raw
        # composites would tie at 12 digits and disagree with the reported ranks
        # whenever --tie-digits is coarser.
        res = kendall_tau(base_ranks, ranks)
        tb, ta = res["tau_b"], res["tau_a"]
        if tb is None:
            degenerate += 1
        taus.append(tb)
        tau_as.append(ta)
        top = {models[i] for i, r in enumerate(ranks) if r == 1}
        flipped = top != base_top
        if flipped:
            flips += 1
        for i in range(n_models):
            best[i] = min(best[i], ranks[i])
            worst[i] = max(worst[i], ranks[i])
            if ranks[i] == 1:
                top1_hits[i] += 1
            if ranks[i] <= top_k:
                topk_hits[i] += 1
        points.append(
            {
                "weights": wn,
                "composites": comp,
                "ranks": ranks,
                "tau_b": tb,
                "tau_a": ta,
                "concordant": res["concordant"],
                "discordant": res["discordant"],
                "top1": sorted(top),
                "flip": flipped,
            }
        )

    n_points = len(weight_points)
    finite = [t for t in taus if t is not None]
    per_model = []
    for i, model in enumerate(models):
        per_model.append(
            {
                "model": model,
                "baseline_composite": base_comp[i],
                "baseline_rank": base_ranks[i],
                "best_rank": best[i],
                "worst_rank": worst[i],
                "rank_range": worst[i] - best[i],
                "top1_share": top1_hits[i] / n_points,
                "topk_share": topk_hits[i] / n_points,
            }
        )

    return {
        "schema": SCHEMA,
        "tool": TOOL,
        "objectives": meta,
        "models": models,
        "raw_values": [list(vals) for _, vals in rows],
        "n_models": n_models,
        "n_points": n_points,
        "top_k": top_k,
        "tie_digits": tie_digits,
        "baseline_weights": list(baseline_w),
        "baseline_composites": base_comp,
        "baseline_ranks": base_ranks,
        "baseline_top1": sorted(base_top),
        "per_model": per_model,
        "points": points,
        "tau": {
            "min": min(finite) if finite else None,
            "max": max(finite) if finite else None,
            "mean": (math.fsum(finite) / len(finite)) if finite else None,
            "median": _median(finite),
            "n_defined": len(finite),
            "n_degenerate": degenerate,
        },
        "flip_count": flips,
        "flip_rate": flips / n_points,
        "top1_sets": _top1_set_counts(points),
    }


def _median(values: Sequence[float]) -> Optional[float]:
    if not values:
        return None
    s = sorted(values)
    m = len(s) // 2
    return s[m] if len(s) % 2 else (s[m - 1] + s[m]) / 2.0


def _top1_set_counts(points: Sequence[dict]) -> List[dict]:
    counts: Dict[Tuple[str, ...], int] = {}
    for p in points:
        key = tuple(p["top1"])
        counts[key] = counts.get(key, 0) + 1
    total = len(points)
    return [
        {"top1": list(k), "count": v, "share": v / total}
        for k, v in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    ]


# --------------------------------------------------------------- audit ----
def audit_model(result: dict, weight_points: Sequence[Sequence[float]]) -> List[str]:
    """Independently recompute the arithmetic; return a list of findings."""
    bad: List[str] = []
    objectives = [(o["objective"], o["direction"]) for o in result["objectives"]]
    models = result["models"]
    n_models = len(models)

    if len(result["baseline_ranks"]) != n_models:
        bad.append("baseline_ranks length != n_models")
        return bad
    # No shape check on baseline_ranks here: competition ranks skip positions
    # after a tie group, so they are NOT 1..(distinct count) (ranks 1,2,2,4 have
    # distinct set {1,2,4}, not {1,2,3}). The recompute comparison below is the
    # real law.

    if len(result["points"]) != len(weight_points):
        bad.append(f"points {len(result['points'])} != weight_points {len(weight_points)}")
        return bad

    norm, _ = normalise_columns(objectives, _rows_from_result(result))
    base_comp = composites(norm, result["baseline_weights"])
    if any(abs(a - b) > 1e-9 for a, b in zip(base_comp, result["baseline_composites"])):
        bad.append("baseline composites do not recompute")
    base_ranks = competition_ranks(base_comp, result["tie_digits"])
    if base_ranks != result["baseline_ranks"]:
        bad.append("baseline ranks do not recompute")

    n_points = len(result["points"])
    re_best = [result["baseline_ranks"][i] for i in range(n_models)]
    re_worst = list(re_best)
    re_top1 = [0] * n_models
    re_topk = [0] * n_models
    re_flips = 0
    re_degenerate = 0
    for idx, point in enumerate(result["points"]):
        w = weight_points[idx]
        if any(x < -TIE_EPS for x in w):
            bad.append(f"point {idx} has a negative weight")
        if abs(math.fsum(w) - 1.0) > 1e-9:
            bad.append(f"point {idx} weights sum to {math.fsum(w):.12f}, not 1")
        comp = composites(norm, normalise_weights(w))
        if any(abs(a - b) > 1e-9 for a, b in zip(comp, point["composites"])):
            bad.append(f"point {idx} composites do not recompute")
        ranks = competition_ranks(comp, result["tie_digits"])
        if ranks != point["ranks"]:
            bad.append(f"point {idx} ranks do not recompute")
        res = kendall_tau(base_ranks, ranks)
        tb = res["tau_b"]
        if tb is None:
            re_degenerate += 1
            if point["tau_b"] is not None:
                bad.append(f"point {idx} tau_b should be undefined")
        elif point["tau_b"] is None or abs(tb - point["tau_b"]) > 1e-9:
            bad.append(f"point {idx} tau_b does not recompute")
        top = {models[i] for i, r in enumerate(ranks) if r == 1}
        if sorted(top) != point["top1"]:
            bad.append(f"point {idx} top1 set does not recompute")
        if (top != set(result["baseline_top1"])) != point["flip"]:
            bad.append(f"point {idx} flip flag does not recompute")
        if point["flip"]:
            re_flips += 1
        for i in range(n_models):
            re_best[i] = min(re_best[i], ranks[i])
            re_worst[i] = max(re_worst[i], ranks[i])
            if ranks[i] == 1:
                re_top1[i] += 1
            if ranks[i] <= result["top_k"]:
                re_topk[i] += 1

    if re_degenerate != result["tau"]["n_degenerate"]:
        bad.append("degenerate count does not recompute")
    if re_flips != result["flip_count"]:
        bad.append("flip_count does not recompute")
    if abs(re_flips / n_points - result["flip_rate"]) > 1e-12:
        bad.append("flip_rate does not recompute")

    for i, row in enumerate(result["per_model"]):
        if row["model"] != models[i]:
            bad.append(f"per_model[{i}] order drift")
        if row["best_rank"] != re_best[i] or row["worst_rank"] != re_worst[i]:
            bad.append(f"per_model {row['model']} best/worst rank does not recompute")
        if row["rank_range"] != re_worst[i] - re_best[i]:
            bad.append(f"per_model {row['model']} rank_range does not recompute")
        if row["best_rank"] > row["baseline_rank"] or row["worst_rank"] < row["baseline_rank"]:
            bad.append(f"per_model {row['model']} baseline rank outside [best, worst]")
        if abs(row["top1_share"] - re_top1[i] / n_points) > 1e-12:
            bad.append(f"per_model {row['model']} top1_share does not recompute")
        if abs(row["topk_share"] - re_topk[i] / n_points) > 1e-12:
            bad.append(f"per_model {row['model']} topk_share does not recompute")

    # L9 identity law: the baseline point must appear in the sweep.
    identity = _find_identity_point(result, weight_points)
    if identity is None:
        bad.append("baseline weight vector is absent from the sweep (L9)")
    else:
        point = result["points"][identity]
        if point["ranks"] != result["baseline_ranks"]:
            bad.append("baseline point ranks differ from baseline ranks (L9)")
        # At the identity point both rank vectors are identical, so tau-b is
        # exactly 1.0 -- UNLESS the baseline ranking is all-tied, in which case
        # n1 == n0 and the denominator is 0: undefined, not 1.0. Demanding 1.0
        # unconditionally made every all-tied baseline fail the audit.
        if len(set(result["baseline_ranks"])) == 1:
            if point["tau_b"] is not None:
                bad.append(
                    f"baseline point tau_b is {point['tau_b']}, expected undefined "
                    "for an all-tied baseline (L9)"
                )
        elif point["tau_b"] is None or abs(point["tau_b"] - 1.0) > 1e-12:
            bad.append(f"baseline point tau_b is {point['tau_b']}, expected exactly 1.0 (L9)")
        if point["flip"]:
            bad.append("baseline point reports a flip (L9)")

    # L8 simplex law.
    if abs(math.fsum(result["baseline_weights"]) - 1.0) > 1e-9:
        bad.append("baseline weights do not sum to 1 (L8)")
    for point in result["points"]:
        if abs(math.fsum(point["weights"]) - 1.0) > 1e-9:
            bad.append("a sweep point's weights do not sum to 1 (L8)")
            break
    return bad


def _rows_from_result(result: dict) -> List[Tuple[str, List[float]]]:
    """Rebuild the raw rows the sweep consumed.

    The audit must not re-read the input file (that would re-parse rather than
    re-derive), so the sweep carries the raw numeric columns forward verbatim
    and the audit re-runs normalisation, composites, ranks, tau and share
    arithmetic from them.
    """
    raw = result.get("raw_values")
    models = result["models"]
    if not isinstance(raw, list) or len(raw) != len(models):
        raise Violation("raw_values missing or misaligned with models")
    rows: List[Tuple[str, List[float]]] = []
    for i, model in enumerate(models):
        vals = raw[i]
        if not isinstance(vals, list) or len(vals) != len(result["objectives"]):
            raise Violation(f"raw_values[{i}] does not cover every objective")
        rows.append((model, [float(v) for v in vals]))
    return rows


def _find_identity_point(
    result: dict, weight_points: Sequence[Sequence[float]]
) -> Optional[int]:
    base = result["baseline_weights"]
    for idx, w in enumerate(weight_points):
        if all(abs(a - b) <= 1e-9 for a, b in zip(w, base)):
            return idx
    return None


# ----------------------------------------------------------------- svg ----
def _contrast(fg: str, bg: str) -> float:
    def lum(hexcol: str) -> float:
        h = hexcol.lstrip("#")
        if len(h) != 6:
            raise Violation(f"bad colour {hexcol!r}")
        parts = []
        for i in (0, 2, 4):
            c = int(h[i : i + 2], 16) / 255.0
            parts.append(c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4)
        return 0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2]

    a, b = lum(fg), lum(bg)
    hi, lo = max(a, b), min(a, b)
    return (hi + 0.05) / (lo + 0.05)


def render_svg(result: dict, title: str) -> str:
    models = result["models"]
    n = result["n_models"]
    row_h = 34
    left = 200
    right = 190
    top = 96
    hist_h = 96
    width = 900
    plot_w = width - left - right
    hist_top = top + n * row_h + 26
    height = hist_top + hist_h + 48

    def x_of(rank: int) -> float:
        if n == 1:
            return left + plot_w / 2.0
        return left + (rank - 1) * (plot_w / (n - 1))

    order = sorted(range(n), key=lambda i: (result["baseline_ranks"][i], models[i]))
    out: List[str] = []
    out.append(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="{width}" height="{height}" role="img" '
        f'aria-label="{_esc(title)}: rank range per model across '
        f'{result["n_points"]} weight vectors">'
    )
    out.append(f'<rect x="0" y="0" width="{width}" height="{height}" fill="{BG}"/>')
    out.append(
        f'<text x="24" y="34" fill="{TEXT_FG}" font-family="monospace" '
        f'font-size="16" font-weight="bold">{_esc(title)}</text>'
    )
    tau = result["tau"]
    tmin = "n/a" if tau["min"] is None else f'{tau["min"]:.4f}'
    line = (
        f'{result["n_points"]} weight vectors | tau-b min {tmin} | '
        f'flip rate {result["flip_rate"]:.3f} | top-{result["top_k"]}'
    )
    out.append(
        f'<text x="24" y="58" fill="{MUTED_FG}" font-family="monospace" '
        f'font-size="12">{_esc(line)}</text>'
    )
    # rank axis ticks
    for rank in range(1, n + 1):
        x = x_of(rank)
        out.append(
            f'<line x1="{x:.2f}" y1="{top - 14}" x2="{x:.2f}" '
            f'y2="{top + n * row_h - 8}" stroke="{GRID}" stroke-width="1"/>'
        )
        out.append(
            f'<text x="{x:.2f}" y="{top - 20}" fill="{MUTED_FG}" '
            f'font-family="monospace" font-size="11" text-anchor="middle">{rank}</text>'
        )
    out.append(
        f'<text x="{left - 14}" y="{top - 20}" fill="{MUTED_FG}" '
        f'font-family="monospace" font-size="11" text-anchor="end">rank</text>'
    )

    for slot, i in enumerate(order):
        row = result["per_model"][i]
        y = top + slot * row_h + row_h / 2.0
        xb, xw, xbase = x_of(row["best_rank"]), x_of(row["worst_rank"]), x_of(row["baseline_rank"])
        bar_x = min(xb, xw)
        bar_w = max(2.0, abs(xw - xb))
        out.append(
            f'<text x="{left - 14}" y="{y + 4:.2f}" fill="{TEXT_FG}" '
            f'font-family="monospace" font-size="12" text-anchor="end">'
            f'{_esc(_clip(row["model"], 24))}</text>'
        )
        out.append(
            f'<rect x="{bar_x:.2f}" y="{y - 4:.2f}" width="{bar_w:.2f}" height="8" '
            f'fill="{BAR_FG}"/>'
        )
        out.append(
            f'<circle cx="{xbase:.2f}" cy="{y:.2f}" r="6" fill="{DOT_FG}"/>'
        )
        label = f'{row["best_rank"]}-{row["worst_rank"]} (base {row["baseline_rank"]})'
        colour = ALERT_FG if row["rank_range"] > 0 else MUTED_FG
        out.append(
            f'<text x="{left + plot_w + 14}" y="{y + 4:.2f}" fill="{colour}" '
            f'font-family="monospace" font-size="11">{_esc(label)}</text>'
        )

    # tau histogram, 10 bins over [-1, 1]
    bins = 10
    counts = [0] * bins
    for p in result["points"]:
        tb = p["tau_b"]
        if tb is None:
            continue
        idx = min(bins - 1, max(0, int((tb + 1.0) / 2.0 * bins)))
        counts[idx] += 1
    peak = max(counts) or 1
    bw = plot_w / bins
    out.append(
        f'<text x="{left - 14}" y="{hist_top - 8}" fill="{MUTED_FG}" '
        f'font-family="monospace" font-size="11" text-anchor="end">tau-b</text>'
    )
    for b in range(bins):
        h = (counts[b] / peak) * (hist_h - 20)
        bx = left + b * bw
        by = hist_top + (hist_h - 20) - h
        out.append(
            f'<rect x="{bx + 2:.2f}" y="{by:.2f}" width="{bw - 4:.2f}" '
            f'height="{max(1.0, h):.2f}" fill="{BAR_FG}"/>'
        )
        out.append(
            f'<text x="{bx + bw / 2:.2f}" y="{hist_top + hist_h - 4}" '
            f'fill="{MUTED_FG}" font-family="monospace" font-size="10" '
            f'text-anchor="middle">{counts[b]}</text>'
        )
    # bin-edge labels: without them the histogram's x axis is unreadable.
    axis_y = hist_top + hist_h + 14
    for frac, label, anchor in ((0.0, "-1", "start"), (0.5, "0", "middle"), (1.0, "+1", "end")):
        out.append(
            f'<text x="{left + frac * plot_w:.2f}" y="{axis_y}" fill="{MUTED_FG}" '
            f'font-family="monospace" font-size="10" text-anchor="{anchor}">{label}</text>'
        )
    out.append("</svg>")
    return "\n".join(out) + "\n"


def _esc(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def _clip(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[: limit - 1] + "\u2026"


def parse_svg(svg_text: str) -> dict:
    """Parse with local names; namespaced ET tags must not defeat the audit."""
    import xml.etree.ElementTree as ET

    try:
        root = ET.fromstring(svg_text)
    except ET.ParseError as exc:
        raise Violation(f"SVG does not parse: {exc}") from None

    def local(tag: str) -> str:
        return tag.rsplit("}", 1)[-1] if "}" in tag else tag

    texts: List[dict] = []
    rects = 0
    circles = 0
    scripts = 0
    for el in root.iter():
        name = local(el.tag)
        if name == "script":
            scripts += 1
        elif name == "rect":
            rects += 1
        elif name == "circle":
            circles += 1
        elif name == "text":
            texts.append(
                {
                    "x": _num(el.get("x")),
                    "y": _num(el.get("y")),
                    "anchor": el.get("text-anchor", "start"),
                    "size": _num(el.get("font-size"), 12.0),
                    "fill": el.get("fill", TEXT_FG),
                    "text": "".join(el.itertext()),
                }
            )
    return {
        "root": root,
        "width": _num(root.get("width"), 0.0),
        "height": _num(root.get("height"), 0.0),
        "texts": texts,
        "rects": rects,
        "circles": circles,
        "scripts": scripts,
        "local": local,
    }


def _num(raw: Optional[str], default: float = 0.0) -> float:
    if raw is None:
        return default
    try:
        return float(raw)
    except ValueError:
        return default


def audit_svg(svg_text: str, result: dict) -> List[str]:
    bad: List[str] = []
    try:
        dom = parse_svg(svg_text)
    except Violation as exc:
        return [str(exc)]
    n = result["n_models"]
    if dom["scripts"]:
        bad.append(f"{dom['scripts']} <script> element(s) in the SVG (L11)")
    for token in ("NaN", "nan", "inf", "Infinity"):
        if token in svg_text:
            bad.append(f"non-finite token {token!r} in the SVG (L11)")
    if dom["width"] <= 0 or dom["height"] <= 0:
        bad.append("SVG has no positive width/height (L11)")
    if dom["circles"] != n:
        bad.append(f"circle count {dom['circles']} != n_models {n} (L11)")
    expected_rects = 1 + n + 10  # background + one range bar per model + 10 tau bins
    if dom["rects"] != expected_rects:
        bad.append(f"rect count {dom['rects']} != {expected_rects} (L11)")
    # title + subtitle + rank-axis label + n tick labels + n model labels
    # + n range labels + tau label + 10 bin counts + 3 axis edge labels
    expected_texts = 3 + 3 * n + 14
    if len(dom["texts"]) != expected_texts:
        bad.append(f"text count {len(dom['texts'])} != {expected_texts} (L11)")
    for t in dom["texts"]:
        if not t["text"].strip():
            bad.append("empty <text> element (L11)")
            break
    # clipping: estimated glyph box must sit inside the viewBox.
    for t in dom["texts"]:
        est_w = len(t["text"]) * t["size"] * 0.62
        if t["anchor"] == "end":
            x0, x1 = t["x"] - est_w, t["x"]
        elif t["anchor"] == "middle":
            x0, x1 = t["x"] - est_w / 2.0, t["x"] + est_w / 2.0
        else:
            x0, x1 = t["x"], t["x"] + est_w
        if x0 < -0.5 or x1 > dom["width"] + 0.5:
            bad.append(
                f"text {t['text'][:24]!r} box [{x0:.1f},{x1:.1f}] escapes "
                f"viewBox width {dom['width']:.0f} (L11)"
            )
        if t["y"] < 0 or t["y"] > dom["height"] + 0.5:
            bad.append(f"text {t['text'][:24]!r} y={t['y']:.1f} escapes viewBox (L11)")
    # contrast from the declared palette, not from rendered pixels.
    for label, fg, bg, floor in (
        ("text", TEXT_FG, BG, 4.5),
        ("muted", MUTED_FG, BG, 4.5),
        ("bar", BAR_FG, BG, 3.0),
        ("dot", DOT_FG, BG, 3.0),
        ("alert", ALERT_FG, BG, 4.5),
    ):
        ratio = _contrast(fg, bg)
        if ratio < floor:
            bad.append(f"{label} contrast {ratio:.2f}:1 < {floor}:1 (L11)")
    return bad


# -------------------------------------------------------------- report ----
def to_json(result: dict) -> dict:
    out = dict(result)
    out["points"] = [
        {
            "weights": p["weights"],
            "composites": p["composites"],
            "ranks": p["ranks"],
            "tau_b": p["tau_b"],
            "tau_a": p["tau_a"],
            "concordant": p["concordant"],
            "discordant": p["discordant"],
            "top1": p["top1"],
            "flip": p["flip"],
        }
        for p in result["points"]
    ]
    return out


def to_text(result: dict, quiet: bool) -> str:
    if quiet:
        return ""
    lines: List[str] = []
    tau = result["tau"]
    lines.append(f"{TOOL} ({result['schema']})")
    lines.append(
        f"models {result['n_models']} | weight vectors {result['n_points']} | "
        f"top-k {result['top_k']} | tie digits {result['tie_digits']}"
    )
    for meta in result["objectives"]:
        flag = " constant" if meta["constant"] else ""
        lines.append(
            f"  objective {meta['objective']} ({meta['direction']}) "
            f"min {meta['min']:.6g} max {meta['max']:.6g}{flag}"
        )
    lines.append(
        "  baseline weights "
        + ", ".join(f"{w:.4f}" for w in result["baseline_weights"])
    )
    lines.append(f"  baseline top-1 {', '.join(result['baseline_top1'])}")
    tmin = "undefined" if tau["min"] is None else f"{tau['min']:.6f}"
    tmean = "undefined" if tau["mean"] is None else f"{tau['mean']:.6f}"
    lines.append(
        f"  tau-b min {tmin} mean {tmean} defined {tau['n_defined']} "
        f"degenerate {tau['n_degenerate']}"
    )
    lines.append(
        f"  flips {result['flip_count']}/{result['n_points']} "
        f"rate {result['flip_rate']:.4f}"
    )
    lines.append("  model                base  best worst range  top1    topk")
    for row in sorted(result["per_model"], key=lambda r: (r["baseline_rank"], r["model"])):
        lines.append(
            f"  {_clip(row['model'], 20):<20} {row['baseline_rank']:>4} "
            f"{row['best_rank']:>5} {row['worst_rank']:>5} {row['rank_range']:>5}  "
            f"{row['top1_share']:.4f}  {row['topk_share']:.4f}"
        )
    lines.append("  rank-1 sets:")
    for entry in result["top1_sets"]:
        lines.append(
            f"    {', '.join(entry['top1']):<40} {entry['count']:>5} "
            f"{entry['share']:.4f}"
        )
    return "\n".join(lines) + "\n"


def to_markdown(result: dict) -> str:
    tau = result["tau"]
    out = [f"# Rank stability sweep ({result['schema']})", ""]
    out.append(
        f"- models: {result['n_models']}; weight vectors: {result['n_points']}; "
        f"top-k: {result['top_k']}"
    )
    tmin = "undefined" if tau["min"] is None else f"{tau['min']:.6f}"
    tmean = "undefined" if tau["mean"] is None else f"{tau['mean']:.6f}"
    out.append(f"- tau-b min {tmin}, mean {tmean}, degenerate {tau['n_degenerate']}")
    out.append(
        f"- rank-1 flips {result['flip_count']}/{result['n_points']} "
        f"({result['flip_rate']:.4f})"
    )
    out.append("")
    out.append("| model | base rank | best | worst | range | top-1 share | top-k share |")
    out.append("|---|---:|---:|---:|---:|---:|---:|")
    for row in sorted(result["per_model"], key=lambda r: (r["baseline_rank"], r["model"])):
        out.append(
            f"| {row['model']} | {row['baseline_rank']} | {row['best_rank']} | "
            f"{row['worst_rank']} | {row['rank_range']} | {row['top1_share']:.4f} | "
            f"{row['topk_share']:.4f} |"
        )
    out.append("")
    out.append("## Rank-1 sets")
    out.append("")
    out.append("| rank-1 set | count | share |")
    out.append("|---|---:|---:|")
    for entry in result["top1_sets"]:
        out.append(f"| {', '.join(entry['top1'])} | {entry['count']} | {entry['share']:.4f} |")
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------- main ----
def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog=TOOL,
        description="Kendall tau-b rank stability of a weighted leaderboard under a weight sweep.",
    )
    p.add_argument("input", help="JSON file (or - for stdin)")
    p.add_argument("--objective", action="append", default=[], metavar="NAME[:higher|lower]")
    p.add_argument("--weights", default=None, help="comma-separated baseline weights")
    p.add_argument("--sweep", choices=("grid", "dirichlet"), default="grid")
    p.add_argument("--grid-step", type=float, default=0.05)
    p.add_argument("--dirichlet-conc", type=float, default=30.0)
    p.add_argument("--dirichlet-draws", type=int, default=500)
    p.add_argument("--seed", type=int, default=7)
    p.add_argument("--top-k", type=int, default=3)
    p.add_argument("--tie-digits", type=int, default=DEFAULT_TIE_DIGITS)
    p.add_argument("--min-tau", type=float, default=None)
    p.add_argument("--max-flip-rate", type=float, default=None)
    p.add_argument("--alert-rank-range", type=int, default=2)
    p.add_argument("--json", action="store_true", help="emit the JSON envelope")
    p.add_argument("--markdown", action="store_true", help="emit a markdown report")
    p.add_argument("--svg", default=None, metavar="PATH", help="write a rank-range SVG")
    p.add_argument("--title", default="Rank stability under weight sweep")
    p.add_argument("--check", action="store_true", help="run the dual audit")
    p.add_argument("--quiet", action="store_true")
    return p


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        raw = sys.stdin.read() if args.input == "-" else open(args.input, encoding="utf-8").read()
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise BadInput(f"input is not JSON: {exc}") from None
        parsed = parse_input(payload, args.objective)
        objectives = parsed["objectives"]
        rows = parsed["rows"]
        k = len(objectives)
        if args.tie_digits < 1 or args.tie_digits > 15:
            raise BadInput("--tie-digits must be in [1, 15]")
        if args.top_k < 1:
            raise BadInput("--top-k must be >= 1")
        baseline = parse_weights(args.weights, k)
        if args.sweep == "grid":
            points = simplex_grid(k, args.grid_step)
        else:
            points = dirichlet_draws(k, args.dirichlet_conc, args.dirichlet_draws, args.seed)
        points = [normalise_weights(p) for p in points]
        if not any(all(abs(a - b) <= 1e-9 for a, b in zip(p, baseline)) for p in points):
            points.append(list(baseline))  # L9: the baseline is always evaluated
        result = sweep(objectives, rows, baseline, points, args.tie_digits, args.top_k)
    except BadInput as exc:
        _diag("rss:input", str(exc))
        return 2

    findings: List[str] = []
    if args.check:
        try:
            findings.extend(audit_model(result, points))
        except Violation as exc:
            findings.append(f"model audit raised: {exc}")
    svg_text = None
    if args.svg:
        svg_text = render_svg(result, args.title)
        try:
            with open(args.svg, "w", encoding="utf-8") as fh:
                fh.write(svg_text)
        except OSError as exc:
            _diag("rss:io", f"cannot write {args.svg}: {exc}")
            return 2
    if args.check and svg_text is not None:
        findings.extend(audit_svg(svg_text, result))

    for f in findings:
        _diag("rss:violation", f)

    alerts = [
        f"{row['model']} rank range {row['rank_range']} > {args.alert_rank_range}"
        for row in result["per_model"]
        if row["rank_range"] > args.alert_rank_range
    ]
    for a in alerts:
        _diag("rss:alert", a)

    gate: List[str] = []
    if args.min_tau is not None:
        lows = [
            (i, p["tau_b"])
            for i, p in enumerate(result["points"])
            if p["tau_b"] is None or p["tau_b"] < args.min_tau
        ]
        if lows:
            worst = lows[0]
            shown = "undefined" if worst[1] is None else f"{worst[1]:.6f}"
            gate.append(
                f"{len(lows)} weight vector(s) below --min-tau {args.min_tau} "
                f"(first at index {worst[0]}: {shown})"
            )
    if args.max_flip_rate is not None and result["flip_rate"] > args.max_flip_rate:
        gate.append(
            f"flip rate {result['flip_rate']:.4f} > --max-flip-rate {args.max_flip_rate}"
        )
    for g in gate:
        _diag("rss:gate", g)

    if args.json:
        sys.stdout.write(json.dumps(to_json(result), sort_keys=True, indent=2) + "\n")
    elif args.markdown:
        sys.stdout.write(to_markdown(result))
    else:
        sys.stdout.write(to_text(result, args.quiet))

    if findings:
        return 1
    if gate:
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
