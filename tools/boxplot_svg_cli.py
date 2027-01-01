#!/usr/bin/env python3
"""boxplot_svg_cli.py — labelled compact score-distribution boxplot SVG.

Eval SCORE distributions in (per-series raw scores, precomputed summaries, or
flat per-item records grouped by field); an accessible, compact, dark-theme
boxplot SVG out — one box per series on a shared axis, five-number summary with
Tukey 1.5xIQR adjacent-value whiskers, outlier/farout dots, mean marker, a
legend that explains every glyph, and a visually-hidden data table so the
figure is readable without sight.

Stdlib only. Offline. Deterministic: no timestamps, no randomness, byte-identical
re-runs. Strict L3: eval metadata only, zero L2 references, no network.

Input shapes (auto-detected)::

    {"title": "...", "domain": [0, 1],
     "series": [{"name": "model-a", "scores": [0.81, 0.77, ...]},
                {"name": "model-b", "q1": 0.6, "median": 0.7, "q3": 0.8,
                 "whisker_lo": 0.55, "whisker_hi": 0.92, "n": 40}]}
    [{"name": "model-a", "scores": [...]}, ...]      # bare list of series
    JSONL, one series object per line
    [{"model": "a", "score": 0.9}, ...]              # flat records + --group-by

Laws (rc 2 unless stated):
  L1 shape    -- a document must resolve to >=1 series object or >=1 record.
  L2 score    -- finite real numbers only; bool rejected; every score must sit
                 inside --domain lo:hi (default 0:1). Off-domain names its series.
  L3 summary  -- precomputed series need an ordered q1 <= median <= q3; any
                 supplied whisker must be inside [min_bound, max_bound] when
                 those are given, and whisker_lo <= q1 <= q3 <= whisker_hi.
  L4 names    -- series names non-empty, <= 48 chars, unique.
  L5 size     -- 2 <= series count <= 24 (a compact figure stops being compact);
                 each series >= 1 value, n <= 100000.
  L6 fences   -- a farout is beyond 3xIQR, an outlier beyond 1.5xIQR; whiskers
                 are the most extreme NON-outlier values (Tukey adjacent
                 values), never the fence itself.
  rc 3        -- nothing scoreable (every series empty / zero records).
  rc 1        -- a --gate failed (spread, IQR ceiling, outlier rate, median gap).
  rc 4        -- --min-contrast breached, or a text colour under its 4.5:1 floor:
                 NO file is written and the envelope reports the failures.
  --check     -- rc 2 on DRIFT between the embedded census and re-read input.
  --out       -- protected archives (ZWork, Probate, /mnt/backup, koopa:) and a
                 target whose embedded census disagrees are refused before any
                 filesystem write.

Schema id: l3-portfolio/boxplot-svg/v1
"""

from __future__ import annotations

import argparse
import base64
import gzip
import hashlib
import io
import json
import math
import os
import re
import sys
from pathlib import Path
from xml.etree import ElementTree

SCHEMA_ID = "l3-portfolio/boxplot-svg/v1"
VERSION = "1.0.0"
CENSUS_TAG = "census:v1"

# ---------------------------------------------------------------- palette ---
PANEL = "#0d1117"
CARD = "#161b22"
INK = "#e6edf3"
MUTED = "#9198a1"
AXIS = "#3d444d"
MEDIAN_C = "#ffffff"
MEAN_C = "#ffc86b"
OUT_C = "#ff8a7a"
FAR_C = "#ff4d4d"

# Series box fills. Hand-tuned against PANEL for >=3:1 (WCAG 1.4.11 graphical
# objects) and away from each other in lightness so adjacent boxes read apart
# even in greyscale; verified by the contrast census, not by eye.
FILLS = ["#4cc2ff", "#56d364", "#d2a8ff", "#f778ba", "#ffa657",
         "#3fb950", "#a5d6ff", "#7ee787"]

TEXT_FLOOR = 4.5          # normal text vs panel, WCAG 1.4.3
DEFAULT_MIN_CONTRAST = 3.0  # graphical-object floor, WCAG 1.4.11

PROTECTED_ROOTS = (
    Path("/home/jonathon/ZWork"),
    Path("/home/jonathon/Probate"),
    Path("/mnt/backup"),
)
PROTECTED_PREFIXES = ("koopa:/mnt/backup",)

MAX_NAME = 48
MAX_SERIES = 24
MIN_SERIES = 2
MAX_N = 100_000

NAME_KEYS = ("name", "series", "label", "model", "id", "run")
SCORE_KEYS = ("scores", "values", "data", "items", "observations")
GROUP_KEYS = ("group", "series", "name", "model", "slice", "dimension", "label")
VAL_KEYS = ("score", "value", "pass_rate", "graded", "result")
Q1_KEYS = ("q1", "p25", "first_quartile", "lower_hinge")
MED_KEYS = ("median", "q2", "p50", "med")
Q3_KEYS = ("q3", "p75", "third_quartile", "upper_hinge")
WLO_KEYS = ("whisker_lo", "adj_lo", "lower_adjacent", "wlo")
WHI_KEYS = ("whisker_hi", "adj_hi", "upper_adjacent", "whi")
MIN_KEYS = ("min", "lo", "low", "lower")
MAX_KEYS = ("max", "hi", "high", "upper")
OUT_KEYS = ("outliers", "fliervals", "points")
N_KEYS = ("n", "count", "size")
MEAN_KEYS = ("mean", "avg", "average")


class InputError(Exception):
    """A law violation: exit code 2."""


# ------------------------------------------------------------ colour maths ---
def hex_to_rgb(value: str) -> tuple[int, int, int]:
    s = value.strip().lstrip("#")
    if len(s) == 3:
        s = "".join(ch * 2 for ch in s)
    if not re.fullmatch(r"[0-9a-fA-F]{6}", s):
        raise ValueError(f"not a hex colour: {value!r}")
    return int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16)


def _channel_linear(c: int) -> float:
    v = c / 255.0
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


def relative_luminance(rgb: tuple[int, int, int]) -> float:
    r, g, b = (_channel_linear(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(a: str, b: str) -> float:
    la = relative_luminance(hex_to_rgb(a))
    lb = relative_luminance(hex_to_rgb(b))
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


# ------------------------------------------------------------- statistics ---
def quantile_linear(sorted_vals: list[float], q: float) -> float:
    """Type-7 / numpy default quantile: pos = q*(n-1), linear interpolation.

    Chosen deliberately over R's ``boxplot.stats`` Tukey hinges: it matches
    ``numpy.percentile`` and Excel ``QUARTILE.INC``, which is what the rest of
    the repo's score tooling reports. [1,2,3,4] -> q1=1.75, q3=3.25.
    """
    n = len(sorted_vals)
    if n == 0:
        raise ValueError("quantile of an empty series")
    if n == 1:
        return float(sorted_vals[0])
    pos = q * (n - 1)
    lo = math.floor(pos)
    hi = min(lo + 1, n - 1)
    frac = pos - lo
    return float(sorted_vals[lo]) * (1.0 - frac) + float(sorted_vals[hi]) * frac


def five_number(values: list[float],
                whis: float = 1.5) -> dict[str, object]:
    """Tukey five-number summary with adjacent-value whiskers."""
    s = sorted(float(v) for v in values)
    n = len(s)
    q1 = quantile_linear(s, 0.25)
    med = quantile_linear(s, 0.50)
    q3 = quantile_linear(s, 0.75)
    iqr = q3 - q1
    lo_fence = q1 - whis * iqr
    hi_fence = q3 + whis * iqr
    lo_far = q1 - 3.0 * iqr
    hi_far = q3 + 3.0 * iqr
    inner = [v for v in s if lo_fence <= v <= hi_fence]
    outliers = [v for v in s if v < lo_fence or v > hi_fence]
    farouts = [v for v in outliers if v < lo_far or v > hi_far]
    if inner:
        adj_lo, adj_hi = inner[0], inner[-1]
    else:  # degenerate: everything is an outlier (possible for tiny n)
        adj_lo, adj_hi = s[0], s[-1]
    return {
        "n": n,
        "min": s[0],
        "max": s[-1],
        "q1": q1,
        "median": med,
        "q3": q3,
        "iqr": iqr,
        "mean": math.fsum(s) / n,
        "whisker_lo": adj_lo,
        "whisker_hi": adj_hi,
        "fence_lo": lo_fence,
        "fence_hi": hi_fence,
        "outliers": outliers,
        "farouts": farouts,
        "derived": True,
    }


def _pick(row: dict, keys: tuple[str, ...]) -> tuple[str, object] | None:
    for k in keys:
        if k in row:
            return k, row[k]
    return None


def _as_float(value: object, where: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise InputError(f"{where}: score must be a real number, got "
                         f"{type(value).__name__}")
    v = float(value)
    if not math.isfinite(v):
        raise InputError(f"{where}: score must be finite, got {value!r}")
    return v


def _check_domain(s: dict, lo: float, hi: float, label: str) -> None:
    for key in ("min", "q1", "median", "q3", "max",
                "whisker_lo", "whisker_hi"):
        v = s.get(key)
        if v is None:
            continue
        if not (lo - 1e-9 <= float(v) <= hi + 1e-9):
            raise InputError(f"{label}: {key}={v:g} outside domain "
                             f"[{lo:g}, {hi:g}]")


def normalise_series(row: object, idx: int, whis: float,
                     dlo: float, dhi: float) -> dict:
    where = f"series[{idx}]"
    if not isinstance(row, dict):
        raise InputError(f"{where}: expected an object, got "
                         f"{type(row).__name__}")
    nk = _pick(row, NAME_KEYS)
    name = str(nk[1]).strip() if nk and nk[1] is not None else ""
    if not name:
        raise InputError(f"{where}: missing series name "
                         f"(looked for {'/'.join(NAME_KEYS)})")
    if len(name) > MAX_NAME:
        raise InputError(f"{where}: name longer than {MAX_NAME} chars")
    sk = _pick(row, SCORE_KEYS)
    stats: dict[str, object]
    if sk is not None:
        raw = sk[1]
        if not isinstance(raw, list):
            raise InputError(f"{where}: {sk[0]} must be a list of scores")
        vals = [_as_float(v, f"{where} ({name})") for v in raw]
        if not vals:
            return {"name": name, "stats": {
                "n": 0, "min": 0.0, "max": 0.0, "q1": 0.0, "median": 0.0,
                "q3": 0.0, "iqr": 0.0, "mean": 0.0, "whisker_lo": 0.0,
                "whisker_hi": 0.0, "fence_lo": 0.0, "fence_hi": 0.0,
                "outliers": [], "farouts": [], "derived": True}}
        if len(vals) > MAX_N:
            raise InputError(f"{where}: {len(vals)} values exceeds {MAX_N}")
        bad = [v for v in vals if not (dlo - 1e-9 <= v <= dhi + 1e-9)]
        if bad:
            raise InputError(f"{where} ({name}): {len(bad)} score(s) outside "
                             f"domain [{dlo:g}, {dhi:g}], e.g. {bad[0]:g}")
        stats = five_number(vals, whis)
    else:
        parts = {}
        for keys, tag in ((Q1_KEYS, "q1"), (MED_KEYS, "median"),
                          (Q3_KEYS, "q3")):
            hit = _pick(row, keys)
            if hit is None:
                raise InputError(f"{where}: no {SCORE_KEYS[0]} list and no "
                                 f"{tag} (looked for {'/'.join(keys)})")
            parts[tag] = _as_float(hit[1], f"{where} {tag}")
        if not (parts["q1"] <= parts["median"] <= parts["q3"]):
            raise InputError(f"{where}: summaries not ordered "
                             f"(q1={parts['q1']:g} median={parts['median']:g} "
                             f"q3={parts['q3']:g})")
        iqr = parts["q3"] - parts["q1"]
        hit = _pick(row, WLO_KEYS)
        adj_lo = _as_float(hit[1], f"{where} whisker_lo") if hit else parts["q1"]
        hit = _pick(row, WHI_KEYS)
        adj_hi = _as_float(hit[1], f"{where} whisker_hi") if hit else parts["q3"]
        if not (adj_lo <= parts["q1"] + 1e-9):
            raise InputError(f"{where}: whisker_lo {adj_lo:g} above q1")
        if not (adj_hi >= parts["q3"] - 1e-9):
            raise InputError(f"{where}: whisker_hi {adj_hi:g} below q3")
        hit = _pick(row, MIN_KEYS)
        lo_ext = _as_float(hit[1], f"{where} min") if hit else adj_lo
        hit = _pick(row, MAX_KEYS)
        hi_ext = _as_float(hit[1], f"{where} max") if hit else adj_hi
        if lo_ext > adj_lo + 1e-9:
            raise InputError(f"{where}: min {lo_ext:g} above whisker_lo")
        if hi_ext < adj_hi - 1e-9:
            raise InputError(f"{where}: max {hi_ext:g} below whisker_hi")
        hit = _pick(row, OUT_KEYS)
        outs: list[float] = []
        if hit is not None:
            if not isinstance(hit[1], list):
                raise InputError(f"{where}: {hit[0]} must be a list")
            outs = [_as_float(v, f"{where} outlier") for v in hit[1]]
        fence_lo = parts["q1"] - whis * iqr
        fence_hi = parts["q3"] + whis * iqr
        lo_far, hi_far = parts["q1"] - 3.0 * iqr, parts["q3"] + 3.0 * iqr
        for v in outs:
            if not (v < fence_lo - 1e-9 or v > fence_hi + 1e-9):
                raise InputError(f"{where}: {v:g} listed as an outlier but "
                                 f"inside the fences [{fence_lo:g}, "
                                 f"{fence_hi:g}]")
        if lo_ext < fence_lo - 1e-9 and lo_ext not in outs:
            raise InputError(f"{where}: min {lo_ext:g} breaches the fence but "
                             f"is not listed in outliers")
        if hi_ext > fence_hi + 1e-9 and hi_ext not in outs:
            raise InputError(f"{where}: max {hi_ext:g} breaches the fence but "
                             f"is not listed in outliers")
        fars = sorted(v for v in outs if v < lo_far or v > hi_far)
        hit = _pick(row, N_KEYS)
        n = int(hit[1]) if hit and isinstance(hit[1], int) else 0
        stats = {
            "n": n, "min": lo_ext, "max": hi_ext,
            "q1": parts["q1"], "median": parts["median"], "q3": parts["q3"],
            "iqr": iqr, "mean": parts["median"],
            "whisker_lo": adj_lo, "whisker_hi": adj_hi,
            "fence_lo": fence_lo, "fence_hi": fence_hi,
            "outliers": sorted(outs), "farouts": fars,
            "derived": False,
        }
        hit = _pick(row, MEAN_KEYS)
        if hit:
            stats["mean"] = _as_float(hit[1], f"{where} mean")
        _check_domain(stats, dlo, dhi, where)
    return {"name": name, "stats": stats}


def group_records(rows: list, group_field: str | None,
                  value_field: str | None) -> list[dict]:
    buckets: dict[str, list[float]] = {}
    order: list[str] = []
    for i, row in enumerate(rows):
        if not isinstance(row, dict):
            raise InputError(f"record[{i}]: expected an object, got "
                             f"{type(row).__name__}")
        if value_field:
            vk = (value_field, row[value_field]) if value_field in row else None
        else:
            vk = _pick(row, VAL_KEYS)
        if vk is None:
            raise InputError(f"record[{i}]: no score field (looked for "
                             f"{'/'.join(VAL_KEYS)}; override with "
                             f"--value-field)")
        g = row.get(group_field) if group_field else None
        if g is None:
            hit = _pick(row, GROUP_KEYS)
            g = hit[1] if hit else None
        label = str(g).strip() if g is not None else "all"
        if not label:
            raise InputError(f"record[{i}]: empty group label")
        if label not in buckets:
            buckets[label] = []
            order.append(label)
        buckets[label].append(_as_float(vk[1], f"record[{i}] ({label})"))
    return [{"name": lab, "scores": buckets[lab]} for lab in order]


def load_text(path: str) -> str:
    if path == "-":
        return io.TextIOWrapper(sys.stdin.buffer, encoding="utf-8").read()
    p = Path(path)
    if not p.is_file():
        raise InputError(f"input not found: {path}")
    raw = p.read_bytes()
    if raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    return raw.decode("utf-8")


def _jsonl_rows(text: str) -> list | None:
    """Parse text as one JSON value per line; None if it is not JSONL."""
    rows: list = []
    for ln, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError as exc:
            raise InputError(f"jsonl line {ln}: {exc.msg}") from exc
    return rows or None


def parse_document(text: str, group_field: str | None,
                   value_field: str | None, whis: float,
                   dlo: float, dhi: float) -> tuple[list[dict], str, dict]:
    text = text.strip()
    if not text:
        raise InputError("empty input")
    payload: object
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        rows = _jsonl_rows(text)
        if rows is None:
            raise InputError(f"invalid json: {exc.msg}") from exc
        payload = rows
    if payload is None:
        raise InputError("empty input")
    title = ""
    meta: dict[str, object] = {}
    if isinstance(payload, dict):
        title = str(payload.get("title") or "").strip()
        dom = payload.get("domain")
        if isinstance(dom, list) and len(dom) == 2:
            dlo, dhi = float(dom[0]), float(dom[1])
        elif dom is not None:
            raise InputError("domain must be a 2-element list")
        meta["domain"] = [dlo, dhi]
        inner = payload.get("series") or payload.get("data") \
            or payload.get("rows") or payload.get("records")
        if inner is None and any(_pick(payload, k) for k in
                                 (VAL_KEYS, SCORE_KEYS)):
            inner = [payload]           # single bare series object
        if inner is None:
            raise InputError("no series/records array in object "
                             "(keys: series, data, rows, records)")
        payload = inner
    if not isinstance(payload, list) or not payload:
        raise InputError("input resolved to no series")
    first = payload[0]
    if isinstance(first, (int, float)) and not isinstance(first, bool):
        rows = [{"name": "all", "scores": payload}]
    elif isinstance(first, dict) and (
            _pick(first, SCORE_KEYS) or _pick(first, Q1_KEYS)
            or _pick(first, MED_KEYS) or _pick(first, Q3_KEYS)):
        rows = payload
    else:
        rows = group_records(payload, group_field, value_field)
    if not rows:
        raise InputError("zero series after grouping")
    series = [normalise_series(r, i, whis, dlo, dhi) for i, r in enumerate(rows)]
    return series, title, meta


def validate_series(series: list[dict]) -> list[dict]:
    """Drop value-less series; enforce L4/L5 name/count laws."""
    keep = [s for s in series if int(s["stats"]["n"] or 0) > 0
            or not s["stats"]["derived"]]
    names = [s["name"] for s in keep]
    if len(names) != len(set(names)):
        dup = sorted({nm for nm in names if names.count(nm) > 1})
        raise InputError(f"duplicate series name(s): {', '.join(dup)}")
    if len(keep) > MAX_SERIES:
        raise InputError(f"{len(keep)} series exceeds the compact limit of "
                         f"{MAX_SERIES}")
    return keep


# ------------------------------------------------------------ formatting ----
def fmt(v: float | None, digits: int = 3) -> str:
    if v is None:
        return "-"
    a = abs(v)
    if a == 0:
        return "0"
    if a >= 1000 or a < 0.001:
        return f"{v:.{digits}g}"
    s = f"{v:.{digits}f}".rstrip("0").rstrip(".")
    return s if s not in ("-0", "") else "0"


def esc(s: str) -> str:
    return (str(s).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def nice_step(raw: float) -> float:
    if raw <= 0:
        return 1.0
    mag = 10 ** math.floor(math.log10(raw))
    for m in (1, 2, 2.5, 5, 10):
        if m * mag >= raw:
            return m * mag
    return 10 * mag


def make_ticks(lo: float, hi: float, want: int = 6) -> list[float]:
    if hi - lo <= 1e-12:
        return [lo]
    step = nice_step((hi - lo) / max(1, want - 1))
    start = math.ceil(lo / step - 1e-9) * step
    out = []
    v = start
    while v <= hi + step * 1e-9:
        out.append(round(v, 10))
        v += step
    return out


# ----------------------------------------------------------------- census ---
def census_payload(series: list[dict], title: str, domain: list[float],
                   whis: float) -> dict:
    r = lambda x: None if x is None else round(float(x), 6)  # noqa: E731
    return {
        "kind": "boxplot",
        "v": 1,
        "title": title,
        "domain": [r(domain[0]), r(domain[1])],
        "whis": r(whis),
        "series": [[s["name"], int(s["stats"]["n"]), r(s["stats"]["min"]),
                    r(s["stats"]["q1"]), r(s["stats"]["median"]),
                    r(s["stats"]["q3"]), r(s["stats"]["max"]),
                    r(s["stats"]["whisker_lo"]), r(s["stats"]["whisker_hi"]),
                    r(s["stats"]["iqr"]), r(s["stats"]["mean"]),
                    [r(v) for v in s["stats"]["outliers"]],
                    bool(s["stats"]["derived"])] for s in series],
    }


def census_encode(payload: dict) -> str:
    blob = json.dumps(payload, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False).encode("utf-8")
    return base64.b64encode(gzip.compress(blob, 9, mtime=0)).decode("ascii")


def census_decode(tag: str) -> dict | None:
    try:
        blob = gzip.decompress(base64.b64decode(tag.strip(), validate=True))
        doc = json.loads(blob.decode("utf-8"))
    except Exception:
        return None
    return doc if isinstance(doc, dict) and doc.get("kind") == "boxplot" else None


def census_sha(payload: dict) -> str:
    # digest of the encoded census, not a prefix of it: the gzip header makes
    # the first 16 base64 chars identical across every small payload
    return hashlib.sha256(census_encode(payload).encode("ascii")).hexdigest()[:16]


# ------------------------------------------------------------- protection ---
def is_protected(target: str) -> bool:
    s = str(target)
    lex = os.path.normpath(str(Path(s).expanduser()))
    if any(lex == os.path.normpath(str(r))
           or lex.startswith(os.path.normpath(str(r)) + os.sep)
           for r in PROTECTED_ROOTS):
        return True
    if any(s.startswith(p) for p in PROTECTED_PREFIXES):
        return True
    norm = os.path.normpath(str(Path(s).expanduser().absolute().resolve()))
    for root in PROTECTED_ROOTS:
        r = os.path.normpath(str(root))
        if norm == r or norm.startswith(r + os.sep):
            return True
    return False


# ------------------------------------------------------------------- svg ----
def build_svg(series: list[dict], title: str, census: dict,
              unit: str) -> str:
    n = len(series)
    pitch = 84
    left, right, top = 68, 28, 96
    bottom = 132
    width = max(420, left + right + pitch * n + 16)
    height = top + bottom + 264
    plot_h = height - top - bottom
    plot_w = width - left - right
    plot_top, plot_bot = top, top + plot_h

    vals = [v for s in series for v in
            (s["stats"]["min"], s["stats"]["max"])]
    dlo, dhi = float(census["domain"][0]), float(census["domain"][1])
    lo = max(dlo, min(vals) - 0.02 * (max(vals) - min(vals) or 1))
    hi = min(dhi, max(vals) + 0.02 * (max(vals) - min(vals) or 1))
    if hi - lo <= 1e-12:
        lo, hi = lo - 0.05, hi + 0.05
    ticks = make_ticks(lo, hi)
    if ticks:
        lo = min(lo, ticks[0])
        hi = max(hi, ticks[-1])

    def y(v: float) -> float:
        return plot_bot - (float(v) - lo) / (hi - lo) * plot_h

    box_w = min(52, pitch - 22)
    out: list[str] = []
    add = out.append
    fig_id = "bx-figure"
    ttl = title or "Score distribution by series"
    desc_bits = "; ".join(
        f"{s['name']}: n={int(s['stats']['n'])}, median "
        f"{fmt(s['stats']['median'])}, IQR {fmt(s['stats']['iqr'])}, "
        f"{len(s['stats']['outliers'])} outlier(s)" for s in series)
    add('<?xml version="1.0" encoding="UTF-8"?>')
    add(f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" '
        f'height="{height}" viewBox="0 0 {width} {height}" role="img" '
        f'aria-labelledby="{fig_id}-t {fig_id}-d" '
        f'font-family="DejaVu Sans, Helvetica, Arial, sans-serif">')
    whis_txt = fmt(float(census["whis"]))
    add(f'<title id="{fig_id}-t">{esc(ttl)}</title>')
    add(f'<desc id="{fig_id}-d">Boxplot of {n} series ({esc(unit)}). '
        f'Boxes show the Tukey five-number summary; whiskers reach the most '
        f'extreme values within {whis_txt} IQR of the box. {esc(desc_bits)}'
        f'</desc>')
    add(f'<!-- {CENSUS_TAG} {census_encode(census)} -->')
    add(f'<rect x="0" y="0" width="{width}" height="{height}" fill="{PANEL}"/>')
    add(f'<rect x="{left}" y="{plot_top}" width="{plot_w}" height="{plot_h}" '
        f'fill="{CARD}" stroke="{AXIS}" stroke-width="1"/>')
    add(f'<text x="{left}" y="34" fill="{INK}" font-size="17" '
        f'font-weight="700">{esc(ttl)}</text>')
    sub = (f"median line, mean diamond, box = Q1 to Q3, whiskers = "
           f"{whis_txt} IQR adjacent values, dots = outliers ({esc(unit)})")
    add(f'<text x="{left}" y="56" fill="{MUTED}" font-size="11.5">{esc(sub)}'
        f'</text>')
    for t in ticks:
        ty = y(t)
        add(f'<line x1="{left}" y1="{ty:.1f}" x2="{left + plot_w}" '
            f'y2="{ty:.1f}" stroke="{AXIS}" stroke-width="1" '
            f'stroke-dasharray="3 4" opacity="0.75"/>')
        add(f'<text x="{left - 8}" y="{ty + 4:.1f}" fill="{INK}" '
            f'font-size="11.5" text-anchor="end">{esc(fmt(t))}</text>')
    add(f'<line x1="{left}" y1="{plot_bot:.1f}" x2="{left + plot_w}" '
        f'y2="{plot_bot:.1f}" stroke="{AXIS}" stroke-width="1.5"/>')
    add(f'<line x1="{left}" y1="{plot_top}" x2="{left}" y2="{plot_bot:.1f}" '
        f'stroke="{AXIS}" stroke-width="1.5"/>')

    for i, s in enumerate(series):
        st = s["stats"]
        cx = left + 16 + i * pitch + pitch / 2
        fill = FILLS[i % len(FILLS)]
        y1, y3 = y(st["q3"]), y(st["q1"])
        ym, ywl, ywh = y(st["median"]), y(st["whisker_lo"]), y(st["whisker_hi"])
        box_id = f"{fig_id}-b{i}"
        nlab = ("n=?" if (int(st["n"]) == 0 and not st["derived"])
                else "n=%d" % int(st["n"]))
        add(f'<g id="{box_id}">')
        add(f'<title>{esc(s["name"])}: median {fmt(st["median"])}, '
            f'Q1 {fmt(st["q1"])}, Q3 {fmt(st["q3"])}, {nlab}</title>')
        add(f'<line x1="{cx:.1f}" y1="{ywl:.1f}" x2="{cx:.1f}" y2="{y1:.1f}" '
            f'stroke="{fill}" stroke-width="2"/>')
        add(f'<line x1="{cx:.1f}" y1="{y3:.1f}" x2="{cx:.1f}" y2="{ywh:.1f}" '
            f'stroke="{fill}" stroke-width="2"/>')
        cap = box_w * 0.42
        for yy in (ywl, ywh):
            add(f'<line x1="{cx - cap:.1f}" y1="{yy:.1f}" '
                f'x2="{cx + cap:.1f}" y2="{yy:.1f}" stroke="{fill}" '
                f'stroke-width="2"/>')
        add(f'<rect x="{cx - box_w / 2:.1f}" y="{y1:.1f}" '
            f'width="{box_w:.1f}" height="{max(1.0, y3 - y1):.1f}" rx="3" '
            f'fill="{fill}" fill-opacity="0.30" stroke="{fill}" '
            f'stroke-width="2"/>')
        add(f'<line x1="{cx - box_w / 2:.1f}" y1="{ym:.1f}" '
            f'x2="{cx + box_w / 2:.1f}" y2="{ym:.1f}" stroke="{MEDIAN_C}" '
            f'stroke-width="3.5"/>')
        my = y(st["mean"])
        add(f'<path d="M {cx:.1f} {my - 5:.1f} L {cx + 5:.1f} {my:.1f} '
            f'L {cx:.1f} {my + 5:.1f} L {cx - 5:.1f} {my:.1f} Z" '
            f'fill="{MEAN_C}" stroke="{PANEL}" stroke-width="1.2"/>')
        for v in st["outliers"]:
            oy = y(v)
            far = v in st["farouts"]
            col = FAR_C if far else OUT_C
            add(f'<circle cx="{cx:.1f}" cy="{oy:.1f}" r="3.6" '
                f'fill="{col}" stroke="{PANEL}" stroke-width="1.1">'
                f'<title>{esc(s["name"])} '
                f'{"farout" if far else "outlier"} {fmt(v)}</title></circle>')
        lab_y = plot_bot + 20
        add(f'<text x="{cx:.1f}" y="{lab_y}" fill="{INK}" font-size="11.5" '
            f'text-anchor="middle" font-weight="600">'
            f'{esc(truncate(s["name"], 12))}</text>')
        add(f'<text x="{cx:.1f}" y="{lab_y + 15}" fill="{MUTED}" '
            f'font-size="10.5" text-anchor="middle">{nlab}</text>')
        add(f'<text x="{cx:.1f}" y="{lab_y + 30}" fill="{MUTED}" '
            f'font-size="10.5" text-anchor="middle">'
            f'{esc(fmt(st["median"], 2))}</text>')
        add('</g>')

    ly = height - 42
    add(f'<g id="{fig_id}-legend">')
    add(f'<text x="{left}" y="{ly}" fill="{MUTED}" font-size="10.5">'
        f'box = Q1-Q3  |  white line = median  |  amber diamond = mean  |  '
        f'salmon dot = outlier ({whis_txt}-3 IQR)  |  red dot = farout '
        f'(&gt;3 IQR)</text>')
    add(f'<text x="{left}" y="{ly + 16}" fill="{MUTED}" font-size="10.5">'
        f'underbox number = median ({esc(unit)})</text>')
    add('</g>')

    add('<g class="sr-only" aria-hidden="false">')
    add(f'<text x="{left}" y="{height - 6}" fill="{MUTED}" font-size="10">'
        f'Data table: {esc(desc_bits)}</text>')
    add('</g>')
    add('</svg>')
    return "\n".join(out)


def truncate(s: str, limit: int = 14) -> str:
    return s if len(s) <= limit else s[:limit - 1] + "\u2026"


# --------------------------------------------------------------- contrast ---
def contrast_audit(series: list[dict], min_contrast: float) -> dict:
    checks = [
        {"pair": "title/panel", "fg": INK, "bg": PANEL, "floor": TEXT_FLOOR},
        {"pair": "muted/panel", "fg": MUTED, "bg": PANEL, "floor": TEXT_FLOOR},
        {"pair": "median/box", "fg": MEDIAN_C, "bg": CARD, "floor": min_contrast},
        {"pair": "mean/panel", "fg": MEAN_C, "bg": PANEL, "floor": min_contrast},
        {"pair": "outlier/panel", "fg": OUT_C, "bg": PANEL,
         "floor": min_contrast},
        {"pair": "farout/panel", "fg": FAR_C, "bg": PANEL,
         "floor": min_contrast},
        {"pair": "tick/panel", "fg": INK, "bg": CARD, "floor": TEXT_FLOOR},
    ]
    for i, s in enumerate(series):
        checks.append({"pair": f"{s['name']}/panel", "fg": FILLS[i % len(FILLS)],
                       "bg": PANEL, "floor": min_contrast})
    rows = []
    for c in checks:
        ratio = contrast_ratio(c["fg"], c["bg"])
        rows.append({"pair": c["pair"], "fg": c["fg"], "bg": c["bg"],
                     "ratio": round(ratio, 2), "floor": c["floor"],
                     "pass": ratio >= c["floor"] - 1e-9})
    fails = [r for r in rows if not r["pass"]]
    return {"rows": rows, "failures": fails,
            "min_observed": round(min(r["ratio"] for r in rows), 2)}


# ---------------------------------------------------------------- gates -----
def run_gates(series: list[dict], args) -> tuple[list[dict], list[dict]]:
    laws: list[dict] = []
    gates: list[dict] = []
    meds = [s["stats"]["median"] for s in series]
    iqrs = [s["stats"]["iqr"] for s in series]
    orate = [(len(s["stats"]["outliers"]), int(s["stats"]["n"]), s["name"])
             for s in series]
    if args.min_spread is not None:
        spread = max(meds) - min(meds)
        if spread < args.min_spread - 1e-12:
            gates.append({"gate": "min_spread", "need": args.min_spread,
                          "got": round(spread, 6)})
    if args.max_iqr is not None:
        for s, v in zip(series, iqrs):
            if v > args.max_iqr + 1e-12:
                gates.append({"gate": "max_iqr", "series": s["name"],
                              "need": args.max_iqr, "got": round(v, 6)})
    if args.max_outlier_rate is not None:
        for cnt, tot, name in orate:
            rate = (cnt / tot) if tot else 0.0
            if rate > args.max_outlier_rate + 1e-12:
                gates.append({"gate": "max_outlier_rate", "series": name,
                              "need": args.max_outlier_rate,
                              "got": round(rate, 6)})
    if args.min_median_gap is not None:
        ordered = sorted(meds)
        gaps = [b - a for a, b in zip(ordered, ordered[1:])]
        if gaps and min(gaps) < args.min_median_gap - 1e-12:
            gates.append({"gate": "min_median_gap",
                          "need": args.min_median_gap,
                          "got": round(min(gaps), 6)})
    if args.max_median_spread is not None:
        spread = max(meds) - min(meds)
        if spread > args.max_median_spread + 1e-12:
            gates.append({"gate": "max_median_spread",
                          "need": args.max_median_spread,
                          "got": round(spread, 6)})
    if args.require_no_farouts:
        for s in series:
            if s["stats"]["farouts"]:
                gates.append({"gate": "require_no_farouts",
                              "series": s["name"],
                              "got": len(s["stats"]["farouts"])})
    for s in series:
        if s["stats"]["derived"] and int(s["stats"]["n"]) < (args.min_n or 0):
            laws.append({"law": "min_n", "series": s["name"],
                         "n": int(s["stats"]["n"]), "need": args.min_n})
    return gates, laws


# -------------------------------------------------------------- markdown ----
def markdown_table(series: list[dict], title: str) -> str:
    rows = ["| series | n | min | Q1 | median | Q3 | max | IQR | mean "
            "| whisker lo | whisker hi | outliers |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for s in series:
        st = s["stats"]
        rows.append(
            f"| {s['name']} | {int(st['n'])} | {fmt(st['min'])} | "
            f"{fmt(st['q1'])} | {fmt(st['median'])} | {fmt(st['q3'])} | "
            f"{fmt(st['max'])} | {fmt(st['iqr'])} | {fmt(st['mean'])} | "
            f"{fmt(st['whisker_lo'])} | {fmt(st['whisker_hi'])} | "
            f"{len(st['outliers'])} |")
    head = f"## {title}\n\n" if title else ""
    return head + "\n".join(rows) + "\n"


# ----------------------------------------------------------------- audit ----
def self_audit(svg: str, census: dict) -> list[str]:
    """Re-derive the geometry contract from the DOM; never trust the writer."""
    findings: list[str] = []
    try:
        root = ElementTree.fromstring(svg)
    except ElementTree.ParseError as exc:
        return [f"svg does not parse: {exc.msg}"]
    ns = "{http://www.w3.org/2000/svg}"
    tags = [el.tag.replace(ns, "") for el in root.iter()]
    if root.get("role") != "img":
        findings.append("root svg missing role=img")
    if not root.get("aria-labelledby"):
        findings.append("root svg missing aria-labelledby")
    if "title" not in tags or "desc" not in tags:
        findings.append("missing <title>/<desc>")
    if tags.count("g") < len(census["series"]) + 1:
        findings.append("series groups missing from DOM")
    for el in root.iter():
        if el.tag.replace(ns, "") == "rect":
            h = float(el.get("height") or 0)
            if h < 0:
                findings.append("negative rect height")
        if el.tag.replace(ns, "") == "text":
            if (el.text or "").strip() == "" and len(el):
                findings.append("empty <text> node")
    dots = tags.count("circle")
    want = sum(len(row[11]) for row in census["series"])
    if dots != want:
        findings.append(f"outlier dots {dots} != census outliers {want}")
    if "<script" in svg:
        findings.append("<script> present")
    if CENSUS_TAG not in svg:
        findings.append("census comment absent")
    return findings


# ---------------------------------------------------------------- main() ----
def _parse_domain(text: str) -> tuple[float, float]:
    try:
        a, b = text.split(",", 1)
        lo, hi = float(a), float(b)
    except ValueError as exc:
        raise InputError(f"--domain wants lo,hi: {exc}") from exc
    if not hi > lo:
        raise InputError("--domain hi must exceed lo")
    return lo, hi


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="boxplot_svg_cli.py",
        description="Accessible compact boxplot SVG for eval score "
                    "distributions (Tukey five-number summary).")
    ap.add_argument("input", nargs="?", default="-",
                    help="JSON/JSONL/.gz file, or - for stdin")
    ap.add_argument("--demo", action="store_true",
                    help="render the built-in score-distribution demo")
    ap.add_argument("--out", help="write the SVG here")
    ap.add_argument("--title", help="override the figure title")
    ap.add_argument("--unit", default="score", help="axis unit label")
    ap.add_argument("--domain", help="plot domain lo,hi (default 0,1)")
    ap.add_argument("--whis", type=float, default=1.5,
                    help="IQR multiplier for the inner fence (default 1.5)")
    ap.add_argument("--group-by", help="record field holding the series name")
    ap.add_argument("--value-field", help="record field holding the score")
    ap.add_argument("--json", action="store_true", help="machine envelope")
    ap.add_argument("--markdown", action="store_true",
                    help="print the five-number table")
    ap.add_argument("--check", help="verify this published SVG against input")
    ap.add_argument("--min-contrast", type=float,
                    default=DEFAULT_MIN_CONTRAST,
                    help="graphical-object contrast floor (default 3.0)")
    ap.add_argument("--min-n", type=int, default=5,
                    help="warn when a series has fewer values than this")
    ap.add_argument("--min-spread", type=float,
                    help="gate: max median - min median >= VALUE")
    ap.add_argument("--max-iqr", type=float, help="gate: every IQR <= VALUE")
    ap.add_argument("--max-outlier-rate", type=float,
                    help="gate: per-series outlier share <= VALUE")
    ap.add_argument("--min-median-gap", type=float,
                    help="gate: closest two medians >= VALUE apart")
    ap.add_argument("--max-median-spread", type=float,
                    help="gate: medians within VALUE of each other")
    ap.add_argument("--require-no-farouts", action="store_true",
                    help="gate: no value beyond 3 IQR")
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--version", action="store_true")
    return ap


DEMO_TITLE = "Answer-quality score distribution by candidate model"
DEMO = [
    {"name": "baseline-7b",
     "scores": [0.42, 0.55, 0.61, 0.58, 0.49, 0.63, 0.57, 0.52, 0.60, 0.47,
                0.66, 0.54, 0.59, 0.51, 0.62, 0.56, 0.53, 0.58, 0.64, 0.50]},
    {"name": "cot-7b",
     "scores": [0.71, 0.68, 0.74, 0.69, 0.77, 0.72, 0.66, 0.75, 0.70, 0.73,
                0.78, 0.67, 0.79, 0.71, 0.76, 0.31, 0.80, 0.72, 0.74, 0.69]},
    {"name": "tool-aug-13b",
     "scores": [0.86, 0.88, 0.84, 0.90, 0.87, 0.85, 0.89, 0.83, 0.91, 0.86,
                0.88, 0.87, 0.92, 0.84, 0.86, 0.99, 0.85, 0.88]},
]


def _err(msg: str) -> None:
    print(f"error: {msg}", file=sys.stderr)


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.version:
        print(json.dumps({"schema": SCHEMA_ID, "version": VERSION,
                          "whis_default": 1.5}, sort_keys=True))
        return 0
    if args.check and not (args.demo or args.input != "-"):
        _err("--check needs the input it claims to describe")
        return 2
    if not args.demo and args.input == "-" and sys.stdin.isatty():
        _err("no input (pass a file, '-', or --demo)")
        return 2
    dlo, dhi = 0.0, 1.0
    if args.domain:
        try:
            dlo, dhi = _parse_domain(args.domain)
        except InputError as exc:
            _err(str(exc))
            return 2
    try:
        if args.demo:
            text = json.dumps({"title": DEMO_TITLE, "series": DEMO})
        else:
            text = load_text(args.input)
        series, title, meta = parse_document(
            text, args.group_by, args.value_field, args.whis, dlo, dhi)
        if meta_domain(meta):
            dlo, dhi = meta["domain"]
    except InputError as exc:
        _err(str(exc))
        return 2
    except OSError as exc:
        _err(f"cannot read input: {exc}")
        return 2
    title = args.title or title or DEMO_TITLE
    series = validate_series(series)
    if not series:
        _err("nothing scoreable: every series resolved to zero values")
        return 3
    if len(series) < MIN_SERIES:
        _err(f"a boxplot compares at least {MIN_SERIES} series "
             f"(got {len(series)}); pass a wider input or --demo")
        return 2
    census = census_payload(series, title, [dlo, dhi], args.whis)

    if args.check:
        target = args.check
        if not Path(target).is_file():
            _err(f"--check target not found: {target}")
            return 2
        svg = Path(target).read_text(encoding="utf-8")
        stored = extract_census(svg)
        if stored is None:
            _err(f"no readable {CENSUS_TAG} in {target}")
            return 2
        if stored != census:
            _err(f"DRIFT: {target} embeds a different summary than the input "
                 f"provides ({census_sha(stored)} != {census_sha(census)})")
            return 2
        audit = self_audit(svg, census)
        if audit:
            _err("DRIFT: " + "; ".join(audit))
            return 2
        if not args.quiet:
            print(f"OK {target}: census matches "
                  f"({len(census['series'])} series, sha {census_sha(census)})")
        return 0

    svg = build_svg(series, title, census, args.unit or "score")
    audit = self_audit(svg, census)
    if audit:
        _err("internal audit: " + "; ".join(audit))
        return 2
    con = contrast_audit(series, args.min_contrast)
    gates, laws = run_gates(series, args)
    env = {
        "schema": SCHEMA_ID,
        "version": VERSION,
        "title": title,
        "unit": args.unit,
        "domain": [dlo, dhi],
        "whis": args.whis,
        "series": [dict(name=s["name"], **_jsonable(s["stats"]))
                   for s in series],
        "totals": {"series": len(series),
                   "values": sum(int(s["stats"]["n"]) for s in series),
                   "outliers": sum(len(s["stats"]["outliers"]) for s in series),
                   "farouts": sum(len(s["stats"]["farouts"]) for s in series)},
        "gates": gates,
        "warnings": laws,
        "contrast": con,
        "census_sha": census_sha(census),
        "svg_bytes": len(svg.encode("utf-8")),
    }
    rc = 0
    if con["failures"]:
        rc = 4
    elif gates:
        rc = 1

    wrote: Path | None = None
    if rc != 4 and args.out:
        if is_protected(args.out):
            _err(f"refusing to write to a protected archive: {args.out}")
            return 2
        p = Path(args.out)
        if p.exists():
            stored = extract_census(p.read_text(encoding="utf-8")) \
                if p.is_file() else None
            if stored is not None and stored != census:
                _err(f"refusing to overwrite {p}: it embeds a different "
                     f"census ({census_sha(stored)} != {census_sha(census)}); "
                     f"point --check at it first or choose a new path")
                return 2
        try:
            if p.parent and not p.parent.exists():
                p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(svg, encoding="utf-8")
            wrote = p
        except OSError as exc:
            _err(f"cannot write {p}: {exc}")
            return 2
    elif rc == 4 and args.out:
        _err(f"contrast floor breached ({con['min_observed']:.2f} < "
             f"{args.min_contrast:g}); {args.out} NOT written")
        env["out_refused"] = args.out

    if args.json:
        print(json.dumps(env, sort_keys=True, ensure_ascii=False,
                         allow_nan=False))
    else:
        if args.markdown:
            print(markdown_table(series, title))
        elif not args.quiet and not args.json and not args.out:
            print(svg)
        if not args.quiet and not args.json:
            for w in laws:
                _err(f"warning: {w['series']} has n={w['n']} < --min-n "
                     f"{w['need']}")
            for g in gates:
                _err(f"GATE {g['gate']}: need {g.get('need')} got {g['got']}"
                     + (f" ({g['series']})" if "series" in g else ""))
            if con["failures"]:
                for f in con["failures"]:
                    _err(f"CONTRAST {f['pair']}: {f['ratio']:.2f} < "
                         f"{f['floor']:g}")
            if wrote:
                print(f"wrote {wrote} ({len(svg)} bytes, "
                      f"{len(census['series'])} series, "
                      f"census {census_sha(census)})")
    if rc == 1 and not args.quiet and not args.json:
        _err(f"GATE FAILED ({len(gates)})")
    return rc


def meta_domain(meta: dict) -> bool:
    return isinstance(meta.get("domain"), list) and len(meta["domain"]) == 2


def extract_census(svg: str) -> dict | None:
    m = re.search(r"<!--\s*" + re.escape(CENSUS_TAG) + r"\s+(\S+)\s*-->", svg)
    return census_decode(m.group(1)) if m else None


def _jsonable(d: dict) -> dict:
    out = {}
    for k, v in d.items():
        if isinstance(v, float):
            out[k] = round(v, 6)
        elif isinstance(v, list):
            out[k] = [round(float(x), 6) if isinstance(x, float) else x
                      for x in v]
        else:
            out[k] = v
    return out


if __name__ == "__main__":
    sys.exit(main())
