#!/usr/bin/env python3
"""svg_pareto_plot.py — accessible dark-theme QUALITY-vs-LATENCY Pareto
scatter SVG with iterated frontier layers, a knee point and a text alternative
(schema ``l3-portfolio/svg-pareto-plot/v1``).

One point per model (or per configuration), x = latency, y = quality. The
non-dominated frontier is drawn as a step polyline and highlighted; every
dominated point is drawn too, because "which model should I buy" is answered
as much by *what got crushed* as by what survived.

AXIS OWNERSHIP (census 2026-12-31, read before writing a line)
--------------------------------------------------------------
Six Pareto/scatter renderers ship in this portfolio family. All six stop at a
BINARY frontier/dominated split over one synthetic table:

* ``tools/pareto_frontier_svg.py`` (W77) — latency x quality, but a FIXED
  in-source table, writes into ``runs/``, no caller input, two states only.
* ``tools/pareto_svg.py`` (W301) — cost x accuracy from a fixed synthetic
  JSON, binary frontier, no layers, no knee.
* ``tools/csv_pareto_scatter_html.py`` (W94/W106) — CSV -> HTML *snippet*,
  binary frontier + segments, linear axis only.
* ``tools/agent_eval_pareto_frontier.py`` (W254) — cost x pass_rate from
  ``{"configs": [...]}``, binary frontier.
* ``tools/latency_cost_scatter.py`` — 3-objective interactive page (index.html
  + JS + checkbox filters), not a standalone SVG; log axis on the cost axis.
* ``tools/runtime_accuracy_scatter.py`` — runtime x accuracy scatter with a
  frontier mask, no layers, no knee, no log axis.
* ``scripts/cost_recall.py`` computes a knee (max perpendicular distance from
  the cheapest-to-best chord) but emits JSON about retrieval budgets, never a
  chart, and its knee law is unnormalised-outside-the-chord.

Nobody iterates dominance to rank *how badly* a model is dominated, and nobody
plots latency on a log axis — the one scale that matters when a fleet spans
40 ms to 40 s. That is what this tool owns.

INPUT CONTRACT (read-only; stdlib only; no clock; no RNG; no network)
---------------------------------------------------------------------
``--input`` PATH or ``-`` for stdin. Accepted payloads:

* JSONL — one object per line (the repo's eval-run shape);
* a bare JSON array of objects;
* ``{"runs"|"records"|"rows"|"models": [...]}``.

Per record: ``label|model|name|id`` (non-empty str),
``latency_ms|latency|p50_ms|duration_ms`` (finite, > 0 — a log axis and a
latency ordering both need strictly positive),
``quality|score|accuracy|accuracy_pct|pass_rate|score_pct`` (finite in [0, 1]
or [0, 100]; values above 1 are read as percent and divided by 100),
optional ``family|group|tier`` (str, only used for point colour). Unknown keys
are ignored; record order is free.

LAW L1 — dominance.   A dominates B iff ``latency_A <= latency_B`` and
                      ``quality_A >= quality_B`` with AT LEAST ONE strict.
LAW L2 — ties.        Identical (latency, quality) pairs never dominate each
                      other, so duplicates all sit on the same layer. This is
                      deliberate: neither option is preferable to the other.
LAW L3 — layers.      Layer 1 = the non-dominated set. Layer k>1 = the
                      non-dominated set after layers 1..k-1 are removed
                      (iterated / "skyline" ranking). Every record gets exactly
                      one layer, and a record in layer k>1 is dominated by at
                      least one record in layer k-1 (pinned by test).
LAW L4 — knee.        On layer 1 sorted by latency ascending, if it holds >= 3
                      points, the quality span is > 0 and the latency span is
                      > 0: normalise ``u = (a - a_min)/(a_max - a_min)`` and
                      ``v = (q - q_min)/(q_max - q_min)``, where ``a`` is the
                      latency in the axis space (raw ms for ``--knee-space raw``,
                      ``log10`` for ``--knee-space log``, which is the default
                      under ``--x-scale log`` so the marked knee is also the
                      visible bend). A non-dominated set has non-decreasing
                      quality, so the chord always joins (0, 0) to (1, 1) and the
                      perpendicular distance reduces to ``|u - v| / sqrt(2)``;
                      interior points only, ties broken by larger distance then
                      lower latency then label. ``knee`` is ``null`` below 3
                      frontier points or on a degenerate span — the knee of a
                      2-point frontier is not a fact, it is an artefact.
LAW L5 — aggregation. Multiple records sharing a label are COLLAPSED, per
                      label, by median latency and mean quality; ``--aggregate
                      min`` uses the best-case latency (p10-style optimism) and
                      ``max`` the worst-case. Collapsing happens BEFORE
                      dominance, because a model with 200 runs is one candidate,
                      not 200 competitors.
LAW L6 — axes.        ``--x-scale log`` (default) places x by ``log10``:
                      the latency field spans decades and a linear axis
                      collapses everything below the slowest model into one
                      pixel column. Ticks are decades plus their 2x/5x
                      mantissas. Linear mode places x by value with 5+5 ticks.
      span padding: 5 % of range each side; a degenerate (single-value) axis
                      gets +/-0.55 on linear, x1.5/x0.667 on log.
LAW L7 — no hue alone. Frontier membership is encoded by SHAPE (frontier =
                      circle, dominated = square) AND by the step polyline AND
                      by a printed layer number in the data table; family hue
                      is decorative only and never carries a law
                      (docs/chart-palette-a11y.md sections 3/5). Every palette
                      mark used here is a documented section-2 token measured
                      >= 3:1 (SC 1.4.11) against the panel it sits on.
LAW L8 — text alternative. The SVG root is ``role="img"`` named by
                      ``aria-label``, long-described by a ``<desc>`` wired with
                      ``aria-describedby`` (never ``aria-labelledby``, which is
                      the D3 law violation ``tools/check_svg_desc_a11y.py``
                      flags), and every plotted record is repeated as real
                      ``<text>`` rows in a ``<g class="data-table">`` block
                      inside the same SVG: a chart's accessible version is the
                      data, reachable as text
                      (https://accessibility.build/guides/accessible-charts,
                      https://www.w3.org/WAI/tutorials/images/complex/).
LAW L9 — determinism. Identical input -> byte-identical output. Records are
                      sorted (label, latency, quality) internally; no clock, no
                      RNG, no environment read, no locale read.
LAW L10 — rc.         0 clean / 1 gate failure / 2 usage error / 3 input law.

GATES: ``--require-frontier LABEL`` (LABEL must be non-dominated),
``--max-dominated N`` (at most N dominated records),
``--min-frontier N`` (layer 1 must hold at least N).
``--strict-duplicates`` turns a duplicate (label, latency, quality) pair into a
gate failure instead of a documented tie.

CLI:
    python3 tools/svg_pareto_plot.py --input runs.jsonl --out plot.svg
    python3 tools/svg_pareto_plot.py --generate 8 --json
    ... [--title T] [--id px] [--width 900] [--height 560] [--x-scale log|linear]
        [--aggregate median|mean|min|max] [--layer-limit 4] [--family-key family]
        [--no-table] [--transparent] [--markdown] [--json] [--version]
"""
from __future__ import annotations

import argparse
import html
import json
import math
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

VERSION = "1.0.0"
SCHEMA = "l3-portfolio/svg-pareto-plot/v1"

LABEL_KEYS = ("label", "model", "name", "id")
LAT_KEYS = ("latency_ms", "latency", "p50_ms", "duration_ms")
QUAL_KEYS = ("quality", "score", "accuracy", "accuracy_pct", "pass_rate",
             "score_pct")
FAMILY_KEYS = ("family", "group", "tier", "class")

# docs/chart-palette-a11y.md section 2 committed dark tokens. Every value below
# is measured >= 3:1 (SC 1.4.11) against the panel it is painted on, so no
# series mark here depends on an assumed #ffffff backdrop.
PAGE = "#0d1117"
CARD = "#161b22"
GRID = "#30363d"
TEXT = "#e6edf3"
MUTED = "#8b949e"
FRONTIER = "#3fb950"          # green, 7.45 vs page / 6.81 vs card
INK = "#0d1117"               # text inside a frontier dot
AXIS = ["#58a6ff", "#d29922", "#39c5cf", "#bc8cff", "#f78166", "#db61a2"]

WIDTH_DEF = 900.0
HEIGHT_DEF = 560.0
ML, MR, MT, MB = 66.0, 24.0, 58.0, 96.0
MIN_W, MIN_H = 360.0, 280.0

LAWS = [
    "L1 A dominates B iff latency_A <= latency_B and quality_A >= quality_B, "
    "at least one strict",
    "L2 identical (latency, quality) pairs never dominate each other: ties all "
    "share one layer",
    "L3 layers are iterated dominance: layer k is the non-dominated set after "
    "layers 1..k-1 are removed",
    "L4 knee = max perpendicular distance from the endpoint chord, in range-"
    "normalised space, interior frontier points only; null below 3 points",
    "L5 same-label records are aggregated (median latency, mean quality) "
    "BEFORE dominance",
    "L6 x default axis is log10 with decade + 2x/5x mantissa ticks; 5% span "
    "padding, degenerate +-0.55 linear / x1.5 x0.667 log",
    "L7 frontier membership is shape + polyline + printed layer number, never "
    "hue alone",
    "L8 role=img + aria-label name + aria-describedby-wired <desc> + every "
    "record repeated as <text> data rows",
    "L9 byte-identical output for identical input: internal sort, no clock, "
    "no RNG, no env",
    "L10 rc 0 clean / 1 gate / 2 usage / 3 input law",
]


class InputError(Exception):
    """Input violates the record contract (rc 3)."""


class UsageError(Exception):
    """A CLI knob is contradictory or out of range (rc 2)."""


# ---------------------------------------------------------------- loading


def _num(value: Any) -> Optional[float]:
    """Finite float, bools refused; None when not numeric."""
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        f = float(value)
        return f if math.isfinite(f) else None
    if isinstance(value, str):
        try:
            f = float(value.strip().rstrip("%"))
        except ValueError:
            return None
        return f if math.isfinite(f) else None
    return None


def _text(value: Any) -> Optional[str]:
    if isinstance(value, str) and value.strip():
        return value.strip()
    if isinstance(value, (int,)) and not isinstance(value, bool):
        return str(value)
    return None


def _pick(rec: Dict[str, Any], keys: Sequence[str]) -> Any:
    for k in keys:
        if k in rec and rec[k] is not None:
            return rec[k]
    return None


def _looks_like_record(obj: Dict[str, Any]) -> bool:
    """True when ``obj`` carries a label key AND a latency or quality key —
    the shape discriminator between a bare record and a wrapper object."""
    has_label = any(k in obj for k in LABEL_KEYS)
    has_value = any(k in obj for k in LAT_KEYS) or any(k in obj for k in QUAL_KEYS)
    return has_label and has_value


def parse_records(payload: Any, *, source: str = "input") -> List[Dict[str, Any]]:
    """Normalise a payload into ``[{label, latency_ms, quality, family}]``.

    Raises InputError on a shape/field law break, per the module docstring.
    """
    if isinstance(payload, dict) and _looks_like_record(payload):
        payload = [payload]  # single record given bare
    if isinstance(payload, dict):
        for key in ("runs", "records", "rows", "models", "data", "results"):
            if isinstance(payload.get(key), list):
                payload = payload[key]
                break
        else:
            raise InputError(f"{source}: object has no list under "
                             "runs/records/rows/models")
    if not isinstance(payload, list):
        raise InputError(f"{source}: expected JSONL, an array, or an object "
                         "with a records list")
    if not payload:
        raise InputError(f"{source}: no records")
    out: List[Dict[str, Any]] = []
    for i, item in enumerate(payload, 1):
        if not isinstance(item, dict):
            raise InputError(f"{source}: record {i} is "
                             f"{type(item).__name__}, expected object")
        label = _text(_pick(item, LABEL_KEYS))
        if label is None:
            raise InputError(f"{source}: record {i} has no "
                             "/".join(LABEL_KEYS) + " field")
        raw_lat = _num(_pick(item, LAT_KEYS))
        if raw_lat is None:
            raise InputError(f"{source}: record {i} ({label!r}) has no finite "
                             "/".join(LAT_KEYS) + " field")
        if raw_lat <= 0:
            raise InputError(f"{source}: record {i} ({label!r}) latency "
                             f"{raw_lat:g} <= 0; a log axis and a latency "
                             "ordering both need a positive latency")
        raw_q = _num(_pick(item, QUAL_KEYS))
        if raw_q is None:
            raise InputError(f"{source}: record {i} ({label!r}) has no finite "
                             "/".join(QUAL_KEYS) + " field")
        q = raw_q / 100.0 if abs(raw_q) > 1.0 else raw_q
        if not 0.0 <= q <= 1.0:
            raise InputError(f"{source}: record {i} ({label!r}) quality "
                             f"{raw_q:g} resolves to {q:g}, outside [0, 1]; "
                             "percent must be 0..100, fraction 0..1")
        family = _text(_pick(item, FAMILY_KEYS))
        out.append({"label": label, "latency_ms": raw_lat, "quality": q,
                    "family": family})
    return out


def load_input(path: str) -> List[Dict[str, Any]]:
    """Read ``path`` (or stdin when ``-``) and parse it."""
    if path == "-":
        text = sys.stdin.read()
        return parse_records(_decode(text, "<stdin>"), source="<stdin>")
    p = Path(path)
    if not p.is_file():
        raise InputError(f"input file not found: {path}")
    try:
        raw = p.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise InputError(f"input is not valid UTF-8: {path} ({exc})") from exc
    return parse_records(_decode(raw, path), source=path)


def _decode(text: str, source: str) -> Any:
    """Whole-document JSON, else JSONL (the one-line JSONL file case)."""
    stripped = text.strip()
    if not stripped:
        raise InputError(f"{source}: empty input")
    try:
        return json.loads(stripped)
    except json.JSONDecodeError:
        pass
    recs = []
    for i, line in enumerate(stripped.splitlines(), 1):
        if not line.strip():
            continue
        try:
            recs.append(json.loads(line))
        except json.JSONDecodeError as exc:
            raise InputError(f"{source}: line {i}: invalid JSON ({exc.msg})") from exc
    if not recs:
        raise InputError(f"{source}: no JSON records")
    return recs


# ------------------------------------------------------------ aggregation


def aggregate(records: Sequence[Dict[str, Any]], how: str = "median"
              ) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    """Collapse repeated labels (LAW L5). Returns (points, {label: n_runs})."""
    buckets: Dict[str, List[Dict[str, Any]]] = {}
    for r in records:
        buckets.setdefault(r["label"], []).append(r)
    points: List[Dict[str, Any]] = []
    runs: Dict[str, int] = {}
    for label, group in buckets.items():
        lats = sorted(g["latency_ms"] for g in group)
        quals = [g["quality"] for g in group]
        if how == "min":
            lat = lats[0]
        elif how == "max":
            lat = lats[-1]
        elif how == "mean":
            lat = sum(lats) / len(lats)
        else:
            lat = _median(lats)
        fams = [g["family"] for g in group if g["family"]]
        points.append({"label": label, "latency_ms": lat,
                       "quality": sum(quals) / len(quals),
                       "family": fams[0] if fams else None,
                       "n_runs": len(group)})
        runs[label] = len(group)
    points.sort(key=lambda p: (p["label"], p["latency_ms"], p["quality"]))
    return points, runs


def _median(sorted_vals: Sequence[float]) -> float:
    n = len(sorted_vals)
    if not n:
        raise InputError("median of an empty list")
    mid = n // 2
    return sorted_vals[mid] if n % 2 else (sorted_vals[mid - 1] + sorted_vals[mid]) / 2.0


# --------------------------------------------------------------- dominance


def dominates(a: Dict[str, Any], b: Dict[str, Any]) -> bool:
    """LAW L1/L2: ``a`` dominates ``b`` — faster-or-equal, better-or-equal,
    at least one strictly. Identical points never dominate."""
    le = a["latency_ms"] <= b["latency_ms"]
    ge = a["quality"] >= b["quality"]
    strict = a["latency_ms"] < b["latency_ms"] or a["quality"] > b["quality"]
    return le and ge and strict


def pareto_layers(points: Sequence[Dict[str, Any]]) -> List[List[int]]:
    """Iterated dominance (LAW L3). Layers are latency-ascending inside."""
    remaining = list(range(len(points)))
    layers: List[List[int]] = []
    while remaining:
        front = [i for i in remaining
                 if not any(dominates(points[j], points[i])
                            for j in remaining if j != i)]
        front.sort(key=lambda i: (points[i]["latency_ms"], points[i]["label"], i))
        layers.append(front)
        seen = set(front)
        remaining = [i for i in remaining if i not in seen]
    return layers


def knee_point(frontier: Sequence[Dict[str, Any]], *, space: str = "raw"
               ) -> Optional[Dict[str, Any]]:
    """LAW L4. ``frontier`` must be latency-ascending. Null when undefined.

    ``space`` picks the transform the normalisation runs in: ``"raw"`` uses the
    objective values (the ``scripts/cost_recall.py`` convention), ``"log"``
    uses ``log10`` latency so the marked knee is also the visible bend on a log
    axis. Quality is non-decreasing along a non-dominated set, so the chord
    always joins (0, 0) to (1, 1) in normalised space and the perpendicular
    distance reduces to ``|u - v| / sqrt(2)`` — the reduction is stated because
    it is what makes the tie-break and the null cases auditable.
    """
    if len(frontier) < 3:
        return None
    lo, hi = frontier[0], frontier[-1]
    q_span = hi["quality"] - lo["quality"]
    if q_span <= 0:
        return None
    if space == "log":
        a_lo, a_hi = math.log10(lo["latency_ms"]), math.log10(hi["latency_ms"])
    else:
        a_lo, a_hi = lo["latency_ms"], hi["latency_ms"]
    a_span = a_hi - a_lo
    if a_span <= 0:
        return None
    inv = math.sqrt(2.0)
    best: Optional[Dict[str, Any]] = None
    best_key: Optional[Tuple[float, float, str]] = None
    for p in frontier[1:-1]:
        a = math.log10(p["latency_ms"]) if space == "log" else p["latency_ms"]
        u = (a - a_lo) / a_span
        v = (p["quality"] - lo["quality"]) / q_span
        dist = abs(u - v) / inv
        key = (round(dist, 12), -p["latency_ms"], p["label"])
        if best_key is None or key > best_key:
            best_key = key
            best = {"label": p["label"], "latency_ms": p["latency_ms"],
                    "quality": p["quality"], "distance": dist, "space": space,
                    "u": u, "v": v}
    return best


def best_dominator(target: Dict[str, Any], pool: Sequence[Dict[str, Any]]
                   ) -> Optional[str]:
    """The single most compelling reason ``target`` is dominated: best quality,
    then lowest latency, then label. None when nothing dominates it."""
    doms = [p for p in pool if p is not target and dominates(p, target)]
    if not doms:
        return None
    best = min(doms, key=lambda p: (-p["quality"], p["latency_ms"], p["label"]))
    return best["label"]


# ------------------------------------------------------------ WCAG maths


def rel_luminance(hex_colour: str) -> float:
    """WCAG 2.2 relative luminance, 0.04045 breakpoint (house law)."""
    h = hex_colour.lstrip("#")
    chans = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255.0
        chans.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * chans[0] + 0.7152 * chans[1] + 0.0722 * chans[2]


def contrast_ratio(fg: str, bg: str) -> float:
    a, b = rel_luminance(fg), rel_luminance(bg)
    hi, lo = max(a, b), min(a, b)
    return (hi + 0.05) / (lo + 0.05)


# ----------------------------------------------------------------- axes


def _span_linear(lo: float, hi: float) -> Tuple[float, float]:
    if hi - lo <= 0:
        return lo - 0.55, hi + 0.55
    pad = 0.05 * (hi - lo)
    return lo - pad, hi + pad


def _span_log(lo: float, hi: float) -> Tuple[float, float]:
    if hi / lo <= 1.0:
        return lo / 1.5, hi * 1.5
    pad = (math.log10(hi) - math.log10(lo)) * 0.05
    return 10.0 ** (math.log10(lo) - pad), 10.0 ** (math.log10(hi) + pad)


def log_ticks(lo: float, hi: float) -> List[float]:
    """Decade ticks plus 2x/5x mantissas inside [lo, hi]."""
    if lo <= 0 or hi <= lo:
        return [lo]
    out: List[float] = []
    d = int(math.floor(math.log10(lo)))
    while 10.0 ** d <= hi * 10:
        for m in (1.0, 2.0, 5.0):
            v = (10.0 ** d) * m
            if lo <= v <= hi:
                out.append(v)
        d += 1
        if d > 12:
            break
    return out or [lo]


def nice_ticks(lo: float, hi: float, n: int = 5) -> List[float]:
    """n evenly spaced ticks over [lo, hi], inclusive of both ends."""
    if n < 2 or hi - lo <= 0:
        return [lo]
    return [lo + (hi - lo) * i / (n - 1) for i in range(n)]


def _fmt_ms(v: float) -> str:
    if v >= 1000:
        return f"{v / 1000:.4g}s"
    return f"{v:.4g}ms"


def _fmt_q(v: float) -> str:
    return f"{v * 100:.1f}%"


# ----------------------------------------------------------------- model


def build_model(points: Sequence[Dict[str, Any]], *,
                runs: Optional[Dict[str, int]] = None, layer_limit: int = 0,
                knee_space: str = "raw") -> Dict[str, Any]:
    """The deterministic analysis payload shared by SVG, JSON and markdown."""
    layers = pareto_layers(points)
    rank: Dict[str, int] = {}
    for k, layer in enumerate(layers, 1):
        for i in layer:
            rank[points[i]["label"]] = k
    frontier_pts = [points[i] for i in layers[0]]
    knee = knee_point(frontier_pts, space=knee_space)
    rows: List[Dict[str, Any]] = []
    for p in points:
        k = rank[p["label"]]
        rows.append({
            "label": p["label"],
            "latency_ms": p["latency_ms"],
            "quality": p["quality"],
            "family": p.get("family"),
            "layer": k,
            "on_frontier": k == 1,
            "dominated_by": None if k == 1 else best_dominator(p, points),
            "n_runs": p.get("n_runs", (runs or {}).get(p["label"], 1)),
        })
    rows.sort(key=lambda r: (r["layer"], r["latency_ms"], r["label"]))
    shown = rows if layer_limit <= 0 else [r for r in rows if r["layer"] <= layer_limit]
    families = sorted({r["family"] for r in rows if r["family"]})
    lats = [r["latency_ms"] for r in rows]
    quals = [r["quality"] for r in rows]
    return {
        "schema": SCHEMA,
        "version": VERSION,
        "laws": list(LAWS),
        "n_records": len(points),
        "n_frontier": len(layers[0]),
        "n_dominated": len(points) - len(layers[0]),
        "n_layers": len(layers),
        "layer_sizes": [len(lay) for lay in layers],
        "frontier": [r["label"] for r in rows if r["on_frontier"]],
        "dominated": sorted(r["label"] for r in rows if not r["on_frontier"]),
        "knee": knee,
        "families": families,
        "latency_min_ms": min(lats),
        "latency_max_ms": max(lats),
        "quality_min": min(quals),
        "quality_max": max(quals),
        "layer_limit": layer_limit,
        "rows": rows,
        "plotted": shown,
    }


# ------------------------------------------------------------------- SVG


def build_svg(model: Dict[str, Any], *, title: str, id_prefix: str,
              width: float, height: float, x_scale: str,
              with_table: bool = True, transparent: bool = False,
              aggregate: str = "median") -> str:
    """Deterministic accessible SVG. Same input -> byte-identical bytes."""
    rows: List[Dict[str, Any]] = model["plotted"]
    esc = html.escape
    title_id = f"{id_prefix}-t"
    desc_id = f"{id_prefix}-d"

    plot_w = width - ML - MR
    plot_h = height - MT - MB
    if plot_w <= 0 or plot_h <= 0:
        raise UsageError("--width/--height too small for the margins "
                         f"({width}x{height})")

    lats = [r["latency_ms"] for r in rows]
    quals = [r["quality"] for r in rows]
    if x_scale == "log":
        xlo, xhi = _span_log(min(lats), max(lats))
        lo_x, hi_x = math.log10(xlo), math.log10(xhi)
    else:
        xlo, xhi = _span_linear(min(lats), max(lats))
        if xhi <= 0:
            raise UsageError("linear axis needs a positive latency range")
        lo_x, hi_x = xlo, xhi
    ylo, yhi = _span_linear(min(quals), max(quals))

    def px(lat: float) -> float:
        v = math.log10(lat) if x_scale == "log" else lat
        return ML + (v - lo_x) / (hi_x - lo_x) * plot_w

    def py(q: float) -> float:
        return MT + (1.0 - (q - ylo) / (yhi - ylo)) * plot_h

    fam_colour = {f: AXIS[i % len(AXIS)] for i, f in enumerate(model["families"])}
    knee_label = (model["knee"] or {}).get("label")

    name = (f"{title}: {model['n_frontier']} of {model['n_records']} models "
            f"non-dominated across {model['n_layers']} Pareto layer(s)")
    desc = _describe(model, x_scale, aggregate)

    o: List[str] = []
    o.append(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width:g} {height:g}" '
             f'width="{width:g}" height="{height:g}" '
             f'role="img" aria-label="{esc(name)}" aria-describedby="{desc_id}" '
             f'data-chart-type="pareto-scatter" data-schema="{SCHEMA}" '
             f'data-x-scale="{x_scale}" data-n-records="{model["n_records"]}" '
             f'data-n-frontier="{model["n_frontier"]}">')
    o.append(f'<title id="{title_id}">{esc(title)}</title>')
    o.append(f'<desc id="{desc_id}">{esc(desc)}</desc>')
    o.append('<style>text{font-family:ui-monospace,SFMono-Regular,Menlo,monospace}'
             '.tick{fill:%s;font-size:11px}.axis{fill:%s;font-size:12px}'
             '.pt{stroke:%s;stroke-width:1.5}.pt-name{fill:%s;font-size:10px}'
             '.dom{stroke:%s;stroke-width:1.2}.row{fill:%s;font-size:10px}'
             '.row-head{fill:%s;font-size:10px;font-weight:700}'
             '.note{fill:%s;font-size:10px}</style>'
             % (MUTED, TEXT, PAGE, TEXT, PAGE, TEXT, TEXT, MUTED))
    if not transparent:
        o.append(f'<rect class="bg" x="0" y="0" width="{width:g}" '
                 f'height="{height:g}" fill="{PAGE}"/>')
        o.append(f'<rect class="panel" x="{ML:g}" y="{MT:g}" width="{plot_w:g}" '
                 f'height="{plot_h:g}" fill="{CARD}"/>')

    # gridlines are decorative (SC 1.4.11 exempt) -- they carry no law alone
    grid = log_ticks(xlo, xhi) if x_scale == "log" else nice_ticks(xlo, xhi)
    for t in grid:
        gx = px(t)
        if ML - 0.5 <= gx <= ML + plot_w + 0.5:
            o.append(f'<line class="grid" x1="{gx:.2f}" y1="{MT:g}" '
                     f'x2="{gx:.2f}" y2="{MT + plot_h:g}" stroke="{GRID}" '
                     f'stroke-width="1"/>')
    for t in nice_ticks(ylo, yhi):
        gy = py(t)
        o.append(f'<line class="grid" x1="{ML:g}" y1="{gy:.2f}" '
                 f'x2="{ML + plot_w:g}" y2="{gy:.2f}" stroke="{GRID}" '
                 f'stroke-width="1"/>')

    # axis lines
    o.append(f'<line class="axis-line" x1="{ML:g}" y1="{MT + plot_h:g}" '
             f'x2="{ML + plot_w:g}" y2="{MT + plot_h:g}" stroke="{TEXT}" '
             f'stroke-width="1.5"/>')
    o.append(f'<line class="axis-line" x1="{ML:g}" y1="{MT:g}" x2="{ML:g}" '
             f'y2="{MT + plot_h:g}" stroke="{TEXT}" stroke-width="1.5"/>')

    # ticks: x block first, then y block (house document-order law)
    for t in grid:
        gx = px(t)
        if not (ML - 0.5 <= gx <= ML + plot_w + 0.5):
            continue
        label = _fmt_ms(t)
        o.append(f'<g class="tick" data-axis="x" data-value="{t:.6g}">'
                 f'<text x="{gx:.2f}" y="{MT + plot_h + 16:g}" '
                 f'text-anchor="middle">{esc(label)}</text></g>')
    for t in nice_ticks(ylo, yhi):
        gy = py(t)
        o.append(f'<g class="tick" data-axis="y" data-value="{t:.6f}">'
                 f'<text x="{ML - 8:g}" y="{gy + 3.5:.2f}" text-anchor="end">'
                 f'{esc(_fmt_q(t))}</text></g>')
    o.append(f'<text class="axis" x="{ML + plot_w / 2:g}" '
             f'y="{MT + plot_h + 38:g}" text-anchor="middle">'
             f'{"latency (ms, log)" if x_scale == "log" else "latency (ms)"} '
             f'&#8594; slower</text>')
    o.append(f'<text class="axis" transform="translate(18 {MT + plot_h / 2:g}) '
             f'rotate(-90)" text-anchor="middle">quality &#8594; better</text>')

    # frontier step polyline, latency-ascending
    front = [r for r in model["rows"] if r["on_frontier"]]
    front.sort(key=lambda r: (r["latency_ms"], r["label"]))
    if len(front) >= 2:
        pts = " ".join(f"{px(r['latency_ms']):.2f},{py(r['quality']):.2f}"
                       for r in front)
        o.append(f'<polyline class="frontier" points="{pts}" fill="none" '
                 f'stroke="{FRONTIER}" stroke-width="2" '
                 f'data-role="pareto-frontier"/>')

    # dominated points first, frontier on top (paint order = priority)
    def marker(r: Dict[str, Any]) -> str:
        cx, cy = px(r["latency_ms"]), py(r["quality"])
        colour = fam_colour.get(r["family"], MUTED) if r["family"] else MUTED
        nm = f"{r['label']} - layer {r['layer']}, latency {r['latency_ms']:g} ms, " \
             f"quality {_fmt_q(r['quality'])}"
        if r["on_frontier"]:
            mark = (f'<circle class="pt" cx="{cx:.2f}" cy="{cy:.2f}" r="7" '
                    f'fill="{FRONTIER}" data-label="{esc(r["label"])}" '
                    f'data-layer="{r["layer"]}" data-latency-ms="{r["latency_ms"]:g}" '
                    f'data-quality="{r["quality"]:.6f}">'
                    f'<title>{esc(nm)}</title></circle>')
        else:
            mark = (f'<rect class="dom" x="{cx - 5.5:.2f}" y="{cy - 5.5:.2f}" '
                    f'width="11" height="11" fill="{colour}" '
                    f'data-label="{esc(r["label"])}" data-layer="{r["layer"]}" '
                    f'data-latency-ms="{r["latency_ms"]:g}" '
                    f'data-quality="{r["quality"]:.6f}">'
                    f'<title>{esc(nm)}</title></rect>')
        lab = ""
        if r["on_frontier"] or r["label"] == knee_label:
            dy = -12 if r["label"] == knee_label else -11
            pre = "knee: " if r["label"] == knee_label else ""
            lab = (f'<text class="pt-name" x="{cx:.2f}" y="{cy + dy:g}" '
                   f'text-anchor="middle">{esc(pre + r["label"])}</text>')
        return mark + lab

    for r in sorted(rows, key=lambda r: (-r["layer"], -r["latency_ms"], r["label"])):
        o.append(marker(r))

    # legend: shape + text, never hue alone (LAW L7)
    o.append(f'<text class="row-head" x="{ML:g}" y="{MT - 10:g}">'
             f'&#9679; frontier (layer 1) &#160;&#160;&#9632; dominated '
             f'(layer &gt; 1)</text>')

    # the data table IS the text alternative (LAW L8)
    if with_table:
        ty = MT + plot_h + 52
        o.append('<g class="data-table" role="presentation">')
        o.append(f'<text class="row-head" x="{ML:g}" y="{ty:g}">data: '
                 f'{esc(str(len(rows)))} point(s) - FRONTIER = non-dominated '
                 f'(layer 1), L# = dominated at Pareto layer #, '
                 f'x = latency, y = quality</text>')
        per_col = max(1, math.floor(plot_w / 210))
        for i, r in enumerate(rows):
            col, row = divmod(i, max(1, len(rows) // per_col + 1)) if per_col > 1 else (0, i)
            cx0 = ML + col * 210
            cy0 = ty + 16 + row * 13
            if cy0 > height - 6:
                break
            flag = "FRONTIER" if r["on_frontier"] else f"L{r['layer']}"
            o.append(f'<text class="row" x="{cx0:g}" y="{cy0:g}" '
                     f'data-label="{esc(r["label"])}">{esc(flag)} '
                     f'{esc(r["label"])} {_fmt_ms(r["latency_ms"])} '
                     f'{_fmt_q(r["quality"])}</text>')
        o.append('</g>')

    if knee_label:
        k = model["knee"]
        o.append(f'<text class="note" x="{ML:g}" y="{height - 10:g}">'
                 f'knee: {esc(k["label"])} at {_fmt_ms(k["latency_ms"])} / '
                 f'{_fmt_q(k["quality"])} (max perpendicular distance from the '
                 f'frontier endpoint chord = {k["distance"]:.3f})</text>')
    o.append('</svg>')
    return "\n".join(o) + "\n"


def _describe(model: Dict[str, Any], x_scale: str, aggregate: str) -> str:
    """The long text alternative: scale, law, and the frontier read aloud."""
    front = [r for r in model["rows"] if r["on_frontier"]]
    front.sort(key=lambda r: (r["latency_ms"], r["label"]))
    parts = [
        f"Scatter of {model['n_records']} model(s): latency on the "
        f"{x_scale} x axis, quality on the y axis, one point per model after "
        f"per-label {aggregate} aggregation of repeated runs.",
        "A point is non-dominated (a circle, joined by the green step line) "
        "when no other point is at least as fast and at least as accurate "
        "with one strict. Dominated points are squares, coloured by family, "
        "and numbered by Pareto layer: layer k needs layers 1..k-1 removed "
        "before it becomes non-dominated.",
        f"{model['n_frontier']} model(s) are on the frontier and "
        f"{model['n_dominated']} are dominated, spread over "
        f"{model['n_layers']} layer(s) of sizes "
        + ",".join(str(n) for n in model["layer_sizes"]) + ".",
        "Frontier: " + "; ".join(
            f"{r['label']} {_fmt_ms(r['latency_ms'])} {_fmt_q(r['quality'])}"
            for r in front) + ".",
    ]
    if model["knee"]:
        k = model["knee"]
        parts.append(f"The knee - the frontier point farthest from the line "
                     f"joining the fastest and most accurate endpoints - is "
                     f"{k['label']} at {_fmt_ms(k['latency_ms'])} and "
                     f"{_fmt_q(k['quality'])}.")
    parts.append("Every plotted record is repeated as a text row in the "
                 "data-table group of this graphic.")
    return " ".join(parts)


# -------------------------------------------------------------- markdown


def build_markdown(model: Dict[str, Any]) -> str:
    """The same payload as a pasteable markdown table + frontier read-out."""
    lines = ["| layer | model | latency_ms | quality | dominated_by | runs |",
             "|---:|---|---:|---:|---|---:|"]
    for r in model["rows"]:
        lines.append(
            f"| {r['layer']} | {r['label']} | {r['latency_ms']:.3f} | "
            f"{r['quality']:.4f} | {r['dominated_by'] or '-'} | "
            f"{r['n_runs']} |")
    lines.append("")
    lines.append(f"Frontier ({model['n_frontier']}/{model['n_records']}): "
                 + ", ".join(model["frontier"]))
    if model["knee"]:
        k = model["knee"]
        lines.append(f"Knee: **{k['label']}** at {k['latency_ms']:.3f} ms, "
                     f"quality {k['quality']:.4f} "
                     f"(chord distance {k['distance']:.3f}).")
    else:
        lines.append("Knee: undefined (needs >= 3 frontier points and a "
                     "non-degenerate span).")
    return "\n".join(lines) + "\n"


# ------------------------------------------------------------------ CLI


def generate(n: int, seed: int, families: int) -> List[Dict[str, Any]]:
    """Deterministic synthetic census (seeded, disclosed as synthetic).

    A seeded RNG here belongs to the GENERATOR only; the analysis path reads no
    randomness at all, so the tool's output stays a pure function of its input.
    """
    import random
    rng = random.Random(seed)
    fam_names = [f"tier-{i + 1}" for i in range(max(1, families))]
    out = []
    for i in range(n):
        scale = 10.0 ** rng.uniform(1.5, 4.0)          # 32 ms .. 10 s
        lat = round(scale * rng.uniform(0.85, 1.15), 2)
        # slow models get better quality; noise makes some points dominated
        base = 0.55 + 0.35 * (math.log10(scale) - 1.5) / 2.5
        q = min(0.995, max(0.05, base + rng.gauss(0, 0.06)))
        out.append({"label": f"model-{i + 1:02d}", "latency_ms": lat,
                    "quality": round(q, 4),
                    "family": fam_names[i % len(fam_names)]})
    return out


def parse_args(argv: Optional[Sequence[str]]) -> argparse.Namespace:
    ap = argparse.ArgumentParser(
        prog="svg_pareto_plot.py",
        description="Accessible quality-vs-latency Pareto scatter SVG with "
                    "iterated layers, a knee point and a text alternative.",
        epilog="rc: 0 clean, 1 gate failure, 2 usage, 3 input law. Schema "
               + SCHEMA + ". Stdlib only, offline, deterministic.")
    ap.add_argument("--input", default="-",
                    help="JSONL / JSON array / {records: [...]} path, or - "
                         "for stdin (default)")
    ap.add_argument("--generate", type=int, metavar="N",
                    help="emit N synthetic points instead of reading input")
    ap.add_argument("--seed", type=int, default=7,
                    help="generator seed (default 7)")
    ap.add_argument("--families", type=int, default=3,
                    help="family count for --generate (default 3)")
    ap.add_argument("--out", type=Path, default=None,
                    help="write the SVG here (default stdout)")
    ap.add_argument("--title", default="Pareto frontier: quality vs latency")
    ap.add_argument("--id", default="px", help="id namespace (default px)")
    ap.add_argument("--width", type=float, default=WIDTH_DEF)
    ap.add_argument("--height", type=float, default=HEIGHT_DEF)
    ap.add_argument("--x-scale", choices=("log", "linear"), default="log",
                    help="latency axis scale (default log)")
    ap.add_argument("--aggregate", choices=("median", "mean", "min", "max"),
                    default="median", help="per-label latency reducer (default "
                                           "median)")
    ap.add_argument("--layer-limit", type=int, default=0, metavar="K",
                    help="plot layers 1..K only (0 = plot all, default)")
    ap.add_argument("--no-table", action="store_true",
                    help="omit the in-SVG data-table text rows")
    ap.add_argument("--transparent", action="store_true",
                    help="no background rects (for inline use)")
    ap.add_argument("--markdown", action="store_true",
                    help="print a markdown dominance table instead of the SVG")
    ap.add_argument("--json", action="store_true",
                    help="print the analysis JSON instead of the SVG")
    ap.add_argument("--require-frontier", action="append", default=[],
                    metavar="LABEL", help="gate: LABEL must be non-dominated "
                                          "(repeatable)")
    ap.add_argument("--max-dominated", type=int, default=None, metavar="N",
                    help="gate: at most N dominated records")
    ap.add_argument("--min-frontier", type=int, default=None, metavar="N",
                    help="gate: layer 1 must hold at least N")
    ap.add_argument("--strict-duplicates", action="store_true",
                    help="gate: fail when two records tie on "
                         "(latency, quality)")
    ap.add_argument("--check", action="store_true",
                    help="self-check the emitted SVG invariants, print a "
                         "verdict line, write nothing")
    ap.add_argument("--version", action="version", version=VERSION)
    return ap.parse_args(argv)


def _gates(model: Dict[str, Any], args: argparse.Namespace) -> List[str]:
    fails: List[str] = []
    by_label = {r["label"]: r for r in model["rows"]}
    for want in args.require_frontier:
        r = by_label.get(want)
        if r is None:
            fails.append(f"require-frontier: no model {want!r} in the input")
        elif not r["on_frontier"]:
            fails.append(f"require-frontier: {want!r} is layer "
                         f"{r['layer']} (dominated by {r['dominated_by']!r})")
    if args.max_dominated is not None and model["n_dominated"] > args.max_dominated:
        fails.append(f"max-dominated: {model['n_dominated']} dominated > "
                     f"{args.max_dominated}")
    if args.min_frontier is not None and model["n_frontier"] < args.min_frontier:
        fails.append(f"min-frontier: layer 1 holds {model['n_frontier']} < "
                     f"{args.min_frontier}")
    if args.strict_duplicates:
        seen: Dict[Tuple[float, float], str] = {}
        for r in model["rows"]:
            key = (r["latency_ms"], round(r["quality"], 12))
            if key in seen:
                fails.append(f"strict-duplicates: {r['label']!r} ties "
                             f"{seen[key]!r} on (latency, quality)")
            else:
                seen[key] = r["label"]
    return fails


def main(argv: Optional[Sequence[str]] = None) -> int:
    try:
        args = parse_args(argv)
        if args.generate is not None:
            if args.generate < 1:
                raise UsageError("--generate needs N >= 1")
            if args.input != "-":
                raise UsageError("--generate and --input are exclusive")
            records = generate(args.generate, args.seed, args.families)
            source = f"generated:{args.generate}"
        else:
            records = load_input(args.input)
            source = args.input
        if args.width < MIN_W or args.height < MIN_H:
            raise UsageError(f"--width >= {MIN_W:g} and --height >= {MIN_H:g} "
                             "are required")
        if args.layer_limit < 0:
            raise UsageError("--layer-limit must be >= 0")
        if args.id.strip() == "" or not args.title.strip():
            raise UsageError("--id and --title must be non-empty")
        points, runs = aggregate(records, args.aggregate)
        model = build_model(points, runs=runs, layer_limit=args.layer_limit,
                            knee_space="log" if args.x_scale == "log" else "raw")
        model["source"] = source
        model["x_scale"] = args.x_scale
        model["aggregate"] = args.aggregate

        fails = _gates(model, args)
        svg = build_svg(model, title=args.title, id_prefix=args.id,
                        width=args.width, height=args.height,
                        x_scale=args.x_scale, with_table=not args.no_table,
                        transparent=args.transparent, aggregate=args.aggregate)

        if args.check:
            problems = audit_svg(svg, model) + [f"gate: {f}" for f in fails]
            print("CHECK " + ("OK" if not problems else
                              f"FAIL {len(problems)} issue(s)"))
            for p in problems:
                print("  " + p, file=sys.stderr)
            return 0 if not problems else 1

        if args.json:
            text = json.dumps(model, ensure_ascii=False, indent=1,
                              sort_keys=False) + "\n"
        elif args.markdown:
            text = build_markdown(model)
        else:
            text = svg
    except UsageError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    except InputError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 3

    if fails:
        for f in fails:
            print(f"GATE FAIL {f}", file=sys.stderr)
        return 1
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0


def model_layers(records: Sequence[Dict[str, Any]]) -> int:
    return len(pareto_layers(list(records)))


# ------------------------------------------------------------- self-audit


def audit_svg(svg: str, model: Dict[str, Any]) -> List[str]:
    """Re-read our own output as XML and check the laws that are checkable.

    Kept in-tool (not only in tests) so ``--check`` can run in CI.
    """
    import xml.etree.ElementTree as ET
    issues: List[str] = []
    try:
        root = ET.fromstring(svg)
    except ET.ParseError as exc:
        return [f"not well-formed XML: {exc}"]
    if root.tag != "{http://www.w3.org/2000/svg}svg" and root.tag != "svg":
        issues.append("root is not <svg>")
    if root.get("role") != "img":
        issues.append("root lacks role=\"img\"")
    if not (root.get("aria-label") or "").strip():
        issues.append("root has an empty aria-label")
    desc_id = root.get("aria-describedby")
    ids = {el.get("id") for el in root.iter()}
    titles = [el for el in root.iter()
              if el.tag.endswith("}title") or el.tag == "title"]
    if not titles or not "".join((t.text or "") for t in titles).strip():
        issues.append("no non-empty <title>")
    descs = [el for el in root.iter()
             if el.tag.endswith("}desc") or el.tag == "desc"]
    if not descs:
        issues.append("no <desc>")
    elif not (descs[0].text or "").strip():
        issues.append("empty <desc>")
    if not desc_id or desc_id not in ids:
        issues.append("aria-describedby does not resolve to an id in the tree")
    for el in root.iter():
        if el.tag.endswith("}script") or el.tag == "script":
            issues.append("contains <script>")
    vb = (root.get("viewBox") or "").split()
    if len(vb) != 4 or any(_num(v) is None for v in vb):
        issues.append("viewBox is not 4 numbers")
    elif float(vb[2]) <= 0 or float(vb[3]) <= 0:
        issues.append("viewBox has a non-positive size")
    pts = [el for el in root.iter()
           if (el.get("data-label") or "") and
           (el.tag.endswith("}circle") or el.tag.endswith("}rect")
            or el.tag.endswith("}path"))]
    plotted = {el.get("data-label") for el in pts}
    missing = sorted({r["label"] for r in model["plotted"]} - plotted)
    if missing:
        issues.append("plotted rows without a mark: " + ",".join(missing))
    # every mark must carry its own accessible name
    for el in pts:
        kids = [k for k in el if k.tag.endswith("}title")]
        if not kids or not (kids[0].text or "").strip():
            issues.append(f"mark {el.get('data-label')!r} has no <title>")
    # layer 1 marks must be circles, others must not
    for el in pts:
        label = el.get("data-label")
        row = next((r for r in model["rows"] if r["label"] == label), None)
        if row is None:
            issues.append(f"mark {label!r} is not in the payload")
            continue
        tag = el.tag.rsplit("}", 1)[-1]
        want = "circle" if row["on_frontier"] else "rect"
        if tag != want:
            issues.append(f"{label!r} layer {row['layer']} drawn as {tag}, "
                          f"expected {want}")
    return issues


if __name__ == "__main__":
    sys.exit(main())
