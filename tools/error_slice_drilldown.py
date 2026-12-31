#!/usr/bin/env python3
"""error_slice_drilldown.py — stratified failure drilldown CLI (stdlib-only).

Reads one JSONL eval-result row per item and answers the question the
aggregate score cannot: WHERE do failures concentrate? Each configured
dimension (categorical field, list-membership field, numeric length
bucket) is stratified; per stratum we report n, failures, failure rate,
a Wilson score interval, LIFT over the overall baseline, the share of
failures the slice carries versus the share of items it contributes, and
EXCESS failures (k - n * p_overall) — the number of failures a perfect
fix of this slice would recover. Output: text table, Markdown table
(`--markdown`), an SVG lift chart (`--svg`), JSON (`--json`), a model
self-audit (`--check`) and pass/fail gates.

Input contract (one JSON object per line, `{"results": [...]}` wrapper
and bare arrays accepted, gzip transparently):
    {"id": "q1", "passed": false, "category": "parse/json",
     "tags": ["math", "multilingual"], "prompt_chars": 1240}
- PASS FIELD: first present of --passed-field then the alias scan
  ("passed", "ok", "success", "is_pass"). Value MUST be bool; a
  non-bool pass field is an input error, never coerced (L2).
- DIMENSIONS: name=field pairs, or auto-discovery (`--dims auto`).
  Scalar str/int/float/bool values partition the set. LIST values are
  membership strata: the item counts once per member value, so
  list-dimension strata are NOT a partition and their n's can sum past
  the total (L3; the partition audit only checks pure-scalar dims).
  Booleans render as true/false strata; None values bucket to "(none)".
  Fields with more distinct values than --max-cardinality (default 40)
  are skipped with a note instead of flooding the report.
- LENGTH BUCKETS: --length-field F --bucket-edges 100,500,2000 creates
  dimension "F.length" with strata "F <100", "F 100-499", ...,
  "F >=2000" (upper edge exclusive); rows missing the field land in
  "(missing)" and the bucket is emitted only when non-empty; a
  non-numeric value is an input error (L2). Edges must be ascending,
  unique, > 0.

LAWS (pinned by test_error_slice_drilldown.py):
  L1  strict row validation: duplicate item ids are an error; bad JSON
      names the line number; an unknown --dim/--dims field errors, it
      never silently drops.
  L2  failure is boolean semantics only; missing pass field with no
      --passed-field is an input error; length values must be finite
      numbers.
  L3  list membership strata double-count BY DESIGN (an item tagged
      math+multilingual appears in both slices); scalar strata partition
      exactly — the audit verifies each scalar dim's item and failure
      sums equal the totals.
  L4  slice stats: rate = k/n, Wilson (k, n, z) interval clamped to
      [0,1], lift = p/p_overall (None + reason when p_overall == 0),
      excess = k - n*p_overall, fail_share = k/fails_total.
  L5  thin slices (n < --min-n, default 5) are reported but EXCLUDED
      from top-fix ranking and from rate/excess gates — a 1-item slice
      at 100% failure is noise, not a finding.
  L6  top-fix ranking is by excess desc, then rate desc, then
      dimension, then label: the slice to fix is the one that RECOVERS
      failures, not merely the one with the scariest rate.
  L7  determinism: identical bytes on every run for identical input;
      --generate N emits a reproducible fixture that chains into stdin.
  L8  SVG follows docs/chart-palette-a11y.md: committed dark tokens,
      role="img" + aria-labelledby -> <title>/<desc>, one <title> per
      bar plus data-* attributes so geometry never carries the only
      meaning, SERIES palette order, dashed baseline rule at lift 1.0.
  L9  --check re-audits the model (and emitted SVG text) against the raw
      records; any inconsistency is a finding (rc 1), never silent.
  L10 gates --max-slice-rate, --max-excess-share, --require-dim,
      --top-fix-exhaustive K --top-fix-exhaustive-req FRAC: all failures
      listed; rc 0 pass, 1 gate or audit fail, 2 input error, 3 empty.

Usage:
    python3 tools/error_slice_drilldown.py results.jsonl --dims auto \
        --length-field prompt_chars --bucket-edges 100,500,2000 \
        --markdown --svg slices.svg --check
    python3 tools/error_slice_drilldown.py --generate 200 --seed 7 | \
        python3 tools/error_slice_drilldown.py -
Exit: 0 ok | 1 gate/audit fail | 2 input error | 3 empty.
"""
from __future__ import annotations

import argparse
import gzip
import json
import math
import random
import re
import sys
from pathlib import Path
from typing import Any, Optional, Sequence

VERSION = "1.0.0"
SCHEMA = "l3-portfolio/error-slice-drilldown/v1"

PASS_ALIASES = ("passed", "ok", "success", "is_pass")
ID_ALIASES = ("id", "item_id", "uid", "question_id")
RESERVED = frozenset(PASS_ALIASES) | frozenset(ID_ALIASES)
NONE_LABEL = "(none)"
MISSING_LABEL = "(missing)"
Z_CONF = {"90": 1.6449, "95": 1.96, "99": 2.5758}

# docs/chart-palette-a11y.md section 2 committed dark tokens.
BG = "#0d1117"
FG = "#e6edf3"
MUTED = "#8b949e"
GRID = "#30363d"
BASE = "#d29922"
SERIES = ["#58a6ff", "#3fb950", "#d29922", "#f85149", "#bc8cff", "#39c5cf",
          "#f778ba", "#7ee787", "#ffa657", "#db61a2"]

WIDTH_DEF = 760.0
BAR_H = 26.0
BAR_GAP = 8.0
PAD_L = 250.0
PAD_R = 46.0
PAD_T = 46.0
PAD_B = 40.0


class InputError(Exception):
    """Fatal bad input: bad JSON, non-bool pass, duplicate ids, etc."""


class EmptyData(Exception):
    """Valid input, but nothing usable."""


# ---------------------------------------------------------------- input

def _open_any(path: str):
    if path == "-":
        return sys.stdin
    p = Path(path)
    if p.suffix == ".gz":
        return gzip.open(p, "rt", encoding="utf-8")
    return p.open("r", encoding="utf-8")


def _iter_docs(text: str) -> list[dict]:
    """Accept pure JSONL, a {"results": [...]} wrapper, or bare arrays."""
    stripped = text.strip()
    if not stripped:
        return []
    if "\n" not in stripped or stripped.count("\n{") == 0:
        # single JSON document (object or array), or one line
        try:
            obj = json.loads(stripped)
        except json.JSONDecodeError:
            obj = None
        if obj is not None:
            if isinstance(obj, dict):
                for key in ("results", "rows", "items", "records"):
                    if isinstance(obj.get(key), list):
                        return [d for d in obj[key] if isinstance(d, dict)]
                return [obj]
            if isinstance(obj, list):
                return [d for d in obj if isinstance(d, dict)]
            return []
    out: list[dict] = []
    for i, line in enumerate(stripped.splitlines(), start=1):
        line = line.strip().rstrip(",")
        if not line or line in ("[", "]"):
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as exc:
            raise InputError(f"invalid JSON on line {i}: {exc}") from exc
        if isinstance(obj, dict):
            out.append(obj)
    return out


def _fmt_num(v: float) -> str:
    if v == int(v):
        return str(int(v))
    return f"{v:g}"


def _scalar_stratum(value: Any) -> str:
    if value is None:
        return NONE_LABEL
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        if isinstance(value, float) and not math.isfinite(value):
            raise InputError(f"non-finite numeric dimension value {value!r}")
        return _fmt_num(value) if isinstance(value, float) else str(value)
    if isinstance(value, str):
        return value if value != "" else '""'
    raise InputError(f"unsupported dimension value type "
                     f"{type(value).__name__}")


def load_records(path: str, passed_field: Optional[str],
                 id_field: Optional[str]) -> tuple[list[dict], str]:
    try:
        with _open_any(path) as fh:
            text = fh.read()
    except FileNotFoundError:
        raise InputError(f"input file not found: {path}")
    except OSError as exc:
        raise InputError(f"cannot read {path}: {exc}")
    docs = _iter_docs(text)
    if not docs:
        raise EmptyData("no JSON documents in input")
    pf = passed_field
    if pf is None:
        for cand in PASS_ALIASES:
            if any(cand in d for d in docs):
                pf = cand
                break
    if pf is None:
        raise InputError("no pass field found (looked for "
                         + ", ".join(PASS_ALIASES) + "); set --passed-field")
    idf = id_field
    if idf is None:
        for cand in ID_ALIASES:
            if any(cand in d for d in docs):
                idf = cand
                break
    records: list[dict] = []
    seen: set[str] = set()
    for i, doc in enumerate(docs, start=1):
        if pf not in doc:
            raise InputError(f"row {i}: missing pass field {pf!r}")
        val = doc[pf]
        if not isinstance(val, bool):
            raise InputError(
                f"row {i}: pass field {pf!r} is {type(val).__name__}, "
                "must be true/false (no coercion)")
        rid = doc.get(idf) if idf else None
        rid = str(rid) if rid is not None else f"row{i}"
        if rid in seen:
            raise InputError(f"row {i}: duplicate item id {rid!r}")
        seen.add(rid)
        records.append({"rid": rid, "passed": val, "row": doc})
    if not records:
        raise EmptyData("no usable rows")
    return records, pf


# ---------------------------------------------------------------- stats

def wilson_ci(k: int, n: int, z: float) -> tuple[float, float]:
    """Wilson score interval for k failures out of n, clamped to [0, 1]."""
    if n <= 0:
        return (0.0, 0.0)
    p = k / n
    denom = 1.0 + z * z / n
    center = p + z * z / (2.0 * n)
    half = z * math.sqrt(p * (1.0 - p) / n + z * z / (4.0 * n * n))
    lo = max(0.0, (center - half) / denom)
    hi = min(1.0, (center + half) / denom)
    return (lo, hi)


def bucket_names(field: str, edges: Sequence[float]) -> list[str]:
    """Names for len(edges)+1 buckets: <e0, e0-e1, ..., >=last."""
    names: list[str] = []
    prev: Optional[float] = None
    for e in edges:
        if prev is None:
            names.append(f"{field} <{_fmt_num(e)}")
        else:
            names.append(f"{field} {_fmt_num(prev)}-{_fmt_num(e)}")
        prev = e
    names.append(f"{field} >={_fmt_num(prev)}" if prev is not None
                 else f"{field} (all)")
    return names


def bucket_of(value: float, edges: Sequence[float],
              names: Sequence[str]) -> str:
    for i, e in enumerate(edges):
        if value < e:
            return names[i]
    return names[len(edges)]


def scalar_strata(records: list[dict], field: str) -> dict[str, list[int]]:
    """label -> [n, fails]. Lists are membership strata (L3)."""
    acc: dict[str, list[int]] = {}
    for rec in records:
        value = rec["row"].get(field)
        labels: list[str] = []
        if isinstance(value, (list, tuple)):
            for v in value:
                lab = _scalar_stratum(v)
                if lab not in labels:
                    labels.append(lab)
            if not labels:
                labels = [NONE_LABEL]
        else:
            labels = [_scalar_stratum(value)]
        for lab in labels:
            cell = acc.setdefault(lab, [0, 0])
            cell[0] += 1
            if not rec["passed"]:
                cell[1] += 1
    return acc


def is_list_dim(records: list[dict], field: str) -> bool:
    return any(isinstance(rec["row"].get(field), (list, tuple))
               for rec in records)


def length_strata(records: list[dict], field: str,
                  edges: Sequence[float]) -> dict[str, list[int]]:
    names = bucket_names(field, edges)
    acc: dict[str, list[int]] = {nm: [0, 0] for nm in names}
    acc[MISSING_LABEL] = [0, 0]
    for rec in records:
        value = rec["row"].get(field)
        if value is None:
            lab = MISSING_LABEL
        elif isinstance(value, bool) or not isinstance(value, (int, float)):
            raise InputError(
                f"length field {field!r} on item {rec['rid']!r} is not "
                f"numeric ({type(value).__name__})")
        elif isinstance(value, float) and not math.isfinite(value):
            raise InputError(
                f"length field {field!r} on item {rec['rid']!r} is not finite")
        else:
            lab = bucket_of(float(value), edges, names)
        cell = acc[lab]
        cell[0] += 1
        if not rec["passed"]:
            cell[1] += 1
    if acc[MISSING_LABEL][0] == 0:
        del acc[MISSING_LABEL]
    return acc


def cardinality(records: list[dict], field: str) -> int:
    vals: set[str] = set()
    for rec in records:
        value = rec["row"].get(field)
        items = value if isinstance(value, (list, tuple)) else [value]
        for v in items:
            vals.add(_scalar_stratum(v))
    return len(vals)


# ---------------------------------------------------------------- model

def build_model(records: list[dict], dims: list[dict],
                min_n: int, conf: str) -> dict:
    """dims: list of {name, kind, field, edges?} pre-validated."""
    n_total = len(records)
    fails_total = sum(1 for r in records if not r["passed"])
    p_overall = fails_total / n_total if n_total else 0.0
    z = Z_CONF[conf]
    dimensions: list[dict] = []
    for spec in dims:
        if spec["kind"] == "length":
            raw = length_strata(records, spec["field"], spec["edges"])
            partition = True
        else:
            raw = scalar_strata(records, spec["field"])
            partition = not is_list_dim(records, spec["field"])
        strata: list[dict] = []
        for lab, (n, k) in raw.items():
            if n == 0:          # empty bucket: Wilson undefined, no signal
                continue
            p = k / n
            lo, hi = wilson_ci(k, n, z)
            lift = (p / p_overall) if p_overall > 0 else None
            strata.append({
                "label": lab, "n": n, "fails": k,
                "rate": round(p, 6),
                "ci": [round(lo, 6), round(hi, 6)],
                "lift": round(lift, 4) if lift is not None else None,
                "item_share": round(n / n_total, 6) if n_total else 0.0,
                "fail_share": round(k / fails_total, 6) if fails_total else 0.0,
                "excess": round(k - n * p_overall, 3),
                "thin": n < min_n,
            })
        strata.sort(key=lambda s: (-s["fails"], -s["rate"], s["label"]))
        dimensions.append({"name": spec["name"], "kind": spec["kind"],
                           "field": spec["field"], "partition": partition,
                           "strata": strata})
    scored: list[dict] = []
    for d in dimensions:
        for s in d["strata"]:
            if not s["thin"] and s["excess"] > 0:
                scored.append({**s, "dimension": d["name"]})
    scored.sort(key=lambda s: (-s["excess"], -s["rate"],
                               s["dimension"], s["label"]))
    return {
        "schema": SCHEMA, "version": VERSION,
        "n_items": n_total, "n_failures": fails_total,
        "baseline_rate": round(p_overall, 6), "conf": conf,
        "min_n": min_n, "dimensions": dimensions, "top_fix": scored,
    }


# ---------------------------------------------------------------- audit

def audit_model(model: dict, records: list[dict],
                dims: list[dict]) -> list[dict]:
    """Recompute from raw rows; every inconsistency is a finding (L9)."""
    issues: list[dict] = []
    n_total = len(records)
    fails_total = sum(1 for r in records if not r["passed"])
    base = fails_total / n_total if n_total else 0.0
    if model["n_items"] != n_total:
        issues.append({"check": "n_items",
                       "detail": f"model {model['n_items']} vs raw {n_total}"})
    if model["n_failures"] != fails_total:
        issues.append({"check": "n_failures",
                       "detail": f"model {model['n_failures']} vs raw "
                                 f"{fails_total}"})
    if abs(model["baseline_rate"] - base) > 1e-6:
        issues.append({"check": "baseline_rate",
                       "detail": f"model {model['baseline_rate']} vs raw "
                                 f"{base:.6f}"})
    spec_by_name = {d["name"]: d for d in dims}
    for d in model["dimensions"]:
        spec = spec_by_name.get(d["name"])
        if spec is None:
            issues.append({"check": "dimension_exists",
                           "detail": f"dim {d['name']!r} not in specs"})
            continue
        if spec["kind"] == "length":
            recount = length_strata(records, d["field"], spec["edges"])
        else:
            recount = scalar_strata(records, d["field"])
        labels_model = {s["label"] for s in d["strata"]}
        if labels_model != set(recount):
            issues.append({"check": "stratum_labels",
                           "detail": f"dim {d['name']} labels differ from raw"})
        for s in d["strata"]:
            cell = recount.get(s["label"])
            if cell is None:
                issues.append({"check": "stratum_exists",
                               "detail": f"{d['name']}/{s['label']} raw-missing"})
                continue
                # unreachable, kept for symmetry with label set check
            if cell[0] != s["n"] or cell[1] != s["fails"]:
                issues.append({"check": "stratum_counts",
                               "detail": (f"{d['name']}/{s['label']} model "
                                          f"{s['n']}/{s['fails']} vs raw "
                                          f"{cell[0]}/{cell[1]}")})
            expect = s["fails"] / s["n"] if s["n"] else 0.0
            if s["n"] <= 0 or abs(s["rate"] - expect) > 1e-6:
                issues.append({"check": "rate",
                               "detail": f"{d['name']}/{s['label']} "
                                         f"{s['rate']} vs {expect:.6f}"})
            if s["lift"] is None:
                if base > 0:
                    issues.append({"check": "lift_undefined",
                                   "detail": f"{d['name']}/{s['label']} "
                                             "undefined with positive baseline"})
            elif abs(s["lift"] - expect / base) > 5e-4:
                issues.append({"check": "lift",
                               "detail": f"{d['name']}/{s['label']} "
                                         f"{s['lift']} vs "
                                         f"{expect / base if base else 0:.4f}"})
            if s["thin"] != (s["n"] < model["min_n"]):
                issues.append({"check": "thin_flag",
                               "detail": f"{d['name']}/{s['label']}"})
        if d["partition"] and n_total:
            sum_n = sum(s["n"] for s in d["strata"])
            sum_k = sum(s["fails"] for s in d["strata"])
            if sum_n != n_total:
                issues.append({"check": "partition_items",
                               "detail": f"dim {d['name']} n-sum {sum_n} "
                                         f"!= {n_total}"})
            if sum_k != fails_total:
                issues.append({"check": "partition_fails",
                               "detail": f"dim {d['name']} k-sum {sum_k} "
                                         f"!= {fails_total}"})
    for t in model["top_fix"]:
        if t["thin"] or t["excess"] <= 0:
            issues.append({"check": "top_fix_member",
                           "detail": f"{t['dimension']}/{t['label']} "
                                     "thin or non-positive excess"})
    prev_key = None
    for t in model["top_fix"]:
        key = (-t["excess"], -t["rate"], t["dimension"], t["label"])
        if prev_key is not None and key < prev_key:
            issues.append({"check": "top_fix_order",
                           "detail": f"{t['dimension']}/{t['label']} out of "
                                     "L6 order"})
        prev_key = key
    return issues


# ---------------------------------------------------------------- render

def _fmt_pct(v: Optional[float]) -> str:
    return "-" if v is None else f"{100.0 * v:.1f}%"


def _fmt_ci(ci: Sequence[float]) -> str:
    return f"[{100 * ci[0]:.1f}, {100 * ci[1]:.1f}%]"


def _fmt_lift(v: Optional[float]) -> str:
    return "-" if v is None else f"{v:.2f}"


def render_text(model: dict, top: int) -> str:
    lines = [f"ERROR SLICE DRILLDOWN  ({SCHEMA})",
             f"items {model['n_items']}  failures {model['n_failures']}  "
             f"baseline {_fmt_pct(model['baseline_rate'])}  "
             f"CI {model['conf']}% Wilson, thin floor n<{model['min_n']}"]
    for d in model["dimensions"]:
        lines.append("")
        lines.append(f"[{d['name']}]  kind={d['kind']}"
                     + ("" if d["partition"]
                        else "  (membership, not a partition)"))
        lines.append(f"  {'stratum':<28} {'n':>5} {'fail':>5} {'rate':>7} "
                     f"{'ci':>15} {'lift':>6} {'fail/item':>12} {'excess':>7}")
        rows = d["strata"] if top == 0 else d["strata"][:top]
        for s in rows:
            tag = " (thin)" if s["thin"] else ""
            lines.append(
                f"  {s['label'][:28]:<28} {s['n']:>5} {s['fails']:>5} "
                f"{_fmt_pct(s['rate']):>7} {_fmt_ci(s['ci']):>15} "
                f"{_fmt_lift(s['lift']):>6} "
                f"{_fmt_pct(s['fail_share'])}/{_fmt_pct(s['item_share']):<6} "
                f"{s['excess']:>+7.1f}{tag}")
    lines.append("")
    if model["top_fix"]:
        lines.append("TOP FIX (ranked by excess failures recovered, L6):")
        shown = (model["top_fix"] if top == 0
                 else model["top_fix"][:top])
        for i, t in enumerate(shown, 1):
            lines.append(f"  {i}. {t['dimension']}={t['label']}  "
                         f"excess {t['excess']:+.1f}  "
                         f"rate {_fmt_pct(t['rate'])}  "
                         f"lift {_fmt_lift(t['lift'])}")
    else:
        lines.append("TOP FIX: no non-thin slice has positive excess failures.")
    return "\n".join(lines)


def md_esc(label: str) -> str:
    return label.replace("|", "\\|").replace("`", "'")


def render_markdown(model: dict, top: int) -> str:
    out = ["# Error slice drilldown", "",
           f"{model['n_failures']}/{model['n_items']} items fail "
           f"(baseline **{_fmt_pct(model['baseline_rate'])}**); intervals are "
           f"{model['conf']}% Wilson score; slices with n<{model['min_n']} "
           "are marked *thin* and excluded from ranking.", ""]
    for d in model["dimensions"]:
        out.append(f"## Slice: `{md_esc(d['name'])}`"
                   + ("" if d["partition"]
                      else "  *(membership strata — not a partition)*"))
        out.append("")
        out.append("| stratum | n | fails | rate | CI | lift | "
                   "fail/item share | excess |")
        out.append("|---|---:|---:|---:|---|---:|---|---:|")
        rows = d["strata"] if top == 0 else d["strata"][:top]
        for s in rows:
            label = md_esc(s["label"]) + (" *(thin)*" if s["thin"] else "")
            out.append(
                f"| {label} | {s['n']} | {s['fails']} | {_fmt_pct(s['rate'])} "
                f"| {_fmt_ci(s['ci'])} | {_fmt_lift(s['lift'])} | "
                f"{_fmt_pct(s['fail_share'])} / {_fmt_pct(s['item_share'])} | "
                f"{s['excess']:+.1f} |")
        out.append("")
    out.append("## What to fix first")
    out.append("")
    if model["top_fix"]:
        shown = (model["top_fix"] if top == 0 else model["top_fix"][:top])
        for i, t in enumerate(shown, 1):
            out.append(f"{i}. **`{md_esc(t['label'])}`** (slice "
                       f"`{md_esc(t['dimension'])}`) — {t['excess']:+.1f} "
                       f"excess failures at {_fmt_pct(t['rate'])} vs baseline "
                       f"{_fmt_pct(model['baseline_rate'])}.")
    else:
        out.append("No non-thin slice has positive excess failures.")
    return "\n".join(out)


def esc_xml(s: str) -> str:
    return (str(s).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def _r(v: float) -> str:
    return f"{round(v, 2):g}"


def svg_desc(model: dict, rows: list[dict]) -> str:
    base = _fmt_pct(model["baseline_rate"])
    if not rows:
        return (f"Failure drilldown. {model['n_failures']} of "
                f"{model['n_items']} items fail (baseline {base}). No non-thin "
                "slice has positive excess failures, so no bars are drawn.")
    joined = "; ".join(
        f"{t['dimension']} {t['label']}: {t['fails']}/{t['n']} fail "
        f"({100 * t['rate']:.0f}%, lift {_fmt_lift(t['lift'])})"
        for t in rows[:6])
    return (f"Horizontal bars of failure-rate lift over baseline {base}, "
            f"ranked by excess failures recovered. {joined}. Dashed amber "
            "rule marks lift 1.0 (the baseline).")


def svg_bar_title(t: dict, model: dict) -> str:
    lift = ("baseline zero, lift undefined" if t["lift"] is None
            else f"{t['lift']:.2f}x baseline")
    return (f"{t['dimension']} slice {t['label']}: {t['fails']} of {t['n']} "
            f"fail, {100 * t['rate']:.1f}%, Wilson "
            f"[{100 * t['ci'][0]:.1f}, {100 * t['ci'][1]:.1f}%], {lift}")


def bar_end_label(t: dict) -> str:
    pct = f"{100 * t['rate']:.0f}%"
    return f"{pct} · —" if t["lift"] is None else f"{pct} · {t['lift']:.1f}x"


def render_svg(model: dict, top: int, title: str, ident: str,
               width: float, height_max: float, transparent: bool) -> str:
    rows = model["top_fix"] if top == 0 else model["top_fix"][:top]
    body_h = (BAR_H + BAR_GAP) * max(len(rows), 1)
    height = max(180.0, min(height_max, PAD_T + body_h + PAD_B))
    plot_w = max(width - PAD_L - PAD_R, 40.0)
    lifts = [t["lift"] for t in rows if t["lift"] is not None]
    scale_to = max(2.0, (max(lifts) if lifts else 1.0) * 1.15)
    dim_order: list[str] = []
    for d in model["dimensions"]:
        dim_order.append(d["name"])
    color_by = {name: SERIES[i % len(SERIES)]
                for i, name in enumerate(dim_order)}

    def lx(lift: float) -> float:
        return PAD_L + plot_w * min(max(lift, 0.0), scale_to) / scale_to

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{_r(width)}" '
        f'height="{_r(height)}" viewBox="0 0 {_r(width)} {_r(height)}" '
        f'role="img" aria-labelledby="{ident}-t {ident}-d">',
        f'  <title id="{ident}-t">{esc_xml(title)}</title>',
        f'  <desc id="{ident}-d">{esc_xml(svg_desc(model, rows))}</desc>',
    ]
    if not transparent:
        parts.append(f'  <rect width="100%" height="100%" fill="{BG}"/>')
    parts.append('  <g font-family="ui-sans-serif, -apple-system, Segoe UI, '
                 'sans-serif" font-size="12" fill="' + FG + '">')
    parts.append(f'    <text x="{_r(PAD_L)}" y="24" font-size="15" '
                 f'font-weight="600">{esc_xml(title)}</text>')
    for grid_lift in (1.0, 2.0):
        if grid_lift > scale_to:
            continue
        gx = lx(grid_lift)
        stroke = BASE if grid_lift == 1.0 else GRID
        parts.append(f'    <line x1="{_r(gx)}" y1="{_r(PAD_T - 6)}" '
                     f'x2="{_r(gx)}" y2="{_r(PAD_T + body_h + 4)}" '
                     f'stroke="{stroke}" stroke-width="1.5" '
                     f'stroke-dasharray="4 3" data-grid-lift="{grid_lift}"/>')
        parts.append(f'    <text x="{_r(gx)}" y="{_r(PAD_T - 12)}" '
                     f'fill="{MUTED}" text-anchor="middle" '
                     f'font-size="10">{grid_lift:.0f}x</text>')
    if not rows:
        parts.append(f'    <text x="{_r(PAD_L)}" y="{_r(PAD_T + 14)}" '
                     f'fill="{MUTED}">no non-thin slice has positive excess '
                     f'failures</text>')
    y = PAD_T
    for i, t in enumerate(rows):
        lift_val = t["lift"] if t["lift"] is not None else 0.0
        x2 = lx(lift_val)
        color = color_by.get(t["dimension"],
                             SERIES[i % len(SERIES)])
        lift_attr = ("none" if t["lift"] is None
                     else f"{t['lift']:.4f}")
        parts.append(
            f'    <g data-rank="{i + 1}" '
            f'data-dimension="{esc_xml(t["dimension"])}" '
            f'data-stratum="{esc_xml(t["label"])}" data-n="{t["n"]}" '
            f'data-fails="{t["fails"]}" data-rate="{t["rate"]:.6f}" '
            f'data-lift="{lift_attr}">')
        parts.append(f'      <title>{esc_xml(svg_bar_title(t, model))}</title>')
        parts.append(f'      <rect x="{_r(PAD_L)}" y="{_r(y)}" '
                     f'width="{_r(max(x2 - PAD_L, 0.5))}" height="{_r(BAR_H)}" '
                     f'fill="{color}" opacity="0.85" rx="2"/>')
        parts.append(f'      <text x="{_r(PAD_L - 8)}" y="{_r(y + 11)}" '
                     f'text-anchor="end">{esc_xml(t["label"][:34])}</text>')
        parts.append(f'      <text x="{_r(PAD_L - 8)}" y="{_r(y + 23)}" '
                     f'text-anchor="end" fill="{MUTED}" font-size="10">'
                     f'{esc_xml(t["dimension"])} · n={t["n"]}</text>')
        parts.append(f'      <text x="{_r(x2 + 6)}" y="{_r(y + 17)}" '
                     f'fill="{MUTED}">{esc_xml(bar_end_label(t))}</text>')
        parts.append('    </g>')
        y += BAR_H + BAR_GAP
    parts.append('  </g>')
    parts.append('</svg>')
    return "\n".join(parts)


def audit_svg_text(svg: str) -> list[dict]:
    """L9: the emitted chart must not leak degenerate geometry."""
    issues: list[dict] = []
    numeric_attrs = re.compile(
        r'\b(x|x1|x2|y|y1|y2|width|height|font-size)="([^"]*)"')
    for m in numeric_attrs.finditer(svg):
        val = m.group(2).lower()
        if any(t in val for t in ("nan", "inf", "none")):
            issues.append({"check": "svg_geometry",
                           "detail": f"{m.group(1)}={m.group(2)!r}"})
    if re.search(r'data-(?:n|fails)="-?\D', svg):
        issues.append({"check": "svg_counts",
                       "detail": "non-integer data count attribute"})
    if 'role="img"' not in svg:
        issues.append({"check": "svg_role", "detail": "missing role=img"})
    if 'aria-labelledby="' not in svg:
        issues.append({"check": "svg_labelledby",
                       "detail": "missing aria-labelledby"})
    if svg.count("<svg") != svg.count("</svg>"):
        issues.append({"check": "svg_balance",
                       "detail": "unbalanced svg element"})
    if "<title" not in svg or "<desc" not in svg:
        issues.append({"check": "svg_title_desc",
                       "detail": "missing title/desc"})
    return issues



# ---------------------------------------------------------------- gates

def run_gates(args: argparse.Namespace, model: dict) -> list[str]:
    failures: list[str] = []
    names = {d["name"] for d in model["dimensions"]}
    for spec in args.require_dim or []:
        if spec not in names:
            failures.append(f"GATE require-dim: missing {spec!r}")
    if args.max_slice_rate is not None:
        for t in model["top_fix"]:
            if t["rate"] > args.max_slice_rate:
                failures.append(
                    f"GATE max-slice-rate: {t['dimension']}={t['label']} "
                    f"rate {t['rate']:.3f} > {args.max_slice_rate:.3f}")
    if args.max_excess_share is not None:
        for d in model["dimensions"]:
            for s in d["strata"]:
                if s["thin"]:
                    continue
                if s["fail_share"] > args.max_excess_share:
                    failures.append(
                        f"GATE max-excess-share: {d['name']}={s['label']} "
                        f"carries {100 * s['fail_share']:.1f}% of failures "
                        f"> {100 * args.max_excess_share:.1f}%")
    if args.top_fix_exhaustive is not None:
        k = args.top_fix_exhaustive
        pool = [t for t in model["top_fix"] if t["excess"] > 0]
        total = sum(t["excess"] for t in pool)
        top_sum = sum(t["excess"] for t in pool[:k])
        share = (top_sum / total) if total > 0 else 1.0
        if share < args.top_fix_exhaustive_req:
            failures.append(
                f"GATE top-fix-exhaustive: top {k} slices recover "
                f"{100 * share:.1f}% of excess failures < required "
                f"{100 * args.top_fix_exhaustive_req:.1f}%")
    return failures


# ---------------------------------------------------------------- fixture

def generate_fixture(n: int, seed: int, categories: int = 4,
                     tags: int = 4) -> str:
    """Deterministic demo data with a real drilldown shape (L7):
    one hard category, one long-input failure mode, tag interactions."""
    rng = random.Random(seed)
    cats = [f"cat{i}" for i in range(max(categories, 1))]
    tagnames = [f"tag{i}" for i in range(max(tags, 0))]
    hard = cats[0]
    rows = []
    for i in range(n):
        cat = rng.choice(cats)
        length = rng.randint(20, 3000)
        p_fail = 0.15
        if cat == hard:
            p_fail = 0.55
        if length > 1500:
            p_fail += 0.25
        passed = rng.random() >= p_fail
        item_tags = rng.sample(tagnames, k=rng.randint(0, 2)) if tagnames else []
        row = {"id": f"item-{i:04d}", "passed": passed, "category": cat,
               "prompt_chars": length, "tags": item_tags}
        rows.append(json.dumps(row, separators=(",", ":")))
    return "\n".join(rows) + "\n"


# ---------------------------------------------------------------- CLI

def _resolve_specs(args: argparse.Namespace,
                   records: list[dict]) -> tuple[list[dict], list[str]]:
    """Turn --dims/--dim/--length-field into validated dim specs (L1)."""
    notes: list[str] = []
    specs: list[dict] = []
    fields = sorted({key for rec in records for key in rec["row"]}
                    - set(RESERVED))

    def add(name: str, field: str) -> None:
        present = [r for r in records if field in r["row"]]
        if not present:
            raise InputError(f"dimension {name!r}: field {field!r} absent "
                             "from data")
        card = cardinality(records, field)
        if card > args.max_cardinality:
            notes.append(f"skipped high-cardinality dim {name!r} "
                         f"({card} distinct > {args.max_cardinality})")
            return
        specs.append({"name": name, "kind": "scalar", "field": field})

    if args.dims and args.dims != "auto":
        for token in [t.strip() for t in args.dims.split(",") if t.strip()]:
            name, field = (token.split("=", 1) if "=" in token
                           else (token, token))
            add(name, field)
    elif args.dims == "auto":
        for field in fields:
            add(field, field)
    for token in args.dim:
        name, field = (token.split("=", 1) if "=" in token
                       else (token, token))
        add(name, field)
    if args.length_field:
        try:
            edges = [float(e) for e in args.bucket_edges.split(",")
                     if e.strip()]
        except ValueError:
            raise InputError("--bucket-edges must be numbers")
        if (not edges or edges != sorted(edges)
                or len(set(edges)) != len(edges)
                or any(e <= 0 for e in edges)):
            raise InputError("--bucket-edges must be ascending, unique, > 0")
        if not any(args.length_field in r["row"] for r in records):
            raise InputError(f"--length-field {args.length_field!r} absent "
                             "from data")
        specs.append({"name": f"{args.length_field}.length",
                      "kind": "length", "field": args.length_field,
                      "edges": edges})
    seen: set[str] = set()
    deduped: list[dict] = []
    for s in specs:
        if s["name"] not in seen:
            seen.add(s["name"])
            deduped.append(s)
    return deduped, notes


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="error_slice_drilldown.py",
        description="Stratify eval failures by tag/length/category with "
                    "Wilson CIs, lift and excess-failure top-fix ranking.")
    ap.add_argument("input", nargs="?", default="-",
                    help="JSONL path or '-' for stdin (gz accepted)")
    ap.add_argument("--generate", type=int, metavar="N", default=None,
                    help="emit an N-row fixture to stdout and exit 0")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--passed-field", default=None)
    ap.add_argument("--id-field", default=None)
    ap.add_argument("--dims", default="auto",
                    help="'auto' or comma list, name=field supported")
    ap.add_argument("--dim", action="append", default=[],
                    help="extra dimension (repeatable), name=field")
    ap.add_argument("--length-field", default=None,
                    help="numeric field to bucket into a length dimension")
    ap.add_argument("--bucket-edges", default="100,500,2000",
                    help="comma list of ascending exclusive upper edges")
    ap.add_argument("--min-n", type=int, default=5, metavar="N",
                    help="thin-slice floor for ranking/gates (default 5)")
    ap.add_argument("--max-cardinality", type=int, default=40, metavar="C")
    ap.add_argument("--conf", choices=("90", "95", "99"), default="95")
    ap.add_argument("--top", type=int, default=10, metavar="K",
                    help="rows per table / top-fix list (0 = all)")
    ap.add_argument("--markdown", action="store_true")
    ap.add_argument("--svg", type=Path, default=None, metavar="PATH",
                    help="write an SVG lift chart to PATH")
    ap.add_argument("--title", default="Failure slices: lift over baseline, "
                                       "ranked by excess failures")
    ap.add_argument("--id", dest="svg_id", default="esd")
    ap.add_argument("--width", type=float, default=WIDTH_DEF)
    ap.add_argument("--height", type=float, default=560.0)
    ap.add_argument("--transparent", action="store_true")
    ap.add_argument("--json", action="store_true", dest="as_json")
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--check", action="store_true",
                    help="re-audit model (and emitted SVG) against raw rows")
    ap.add_argument("--require-dim", action="append", default=[],
                    metavar="NAME")
    ap.add_argument("--max-slice-rate", type=float, default=None, metavar="R",
                    help="fail if any ranked slice exceeds rate R")
    ap.add_argument("--max-excess-share", type=float, default=None,
                    metavar="S",
                    help="fail if a non-thin slice carries over S of all failures")
    ap.add_argument("--top-fix-exhaustive", type=int, default=None,
                    metavar="K",
                    help="how much of total excess the top K slices recover")
    ap.add_argument("--top-fix-exhaustive-req", type=float, default=0.0,
                    metavar="FRAC", help="required recovered-excess fraction")
    ap.add_argument("--version", action="version", version=VERSION)
    return ap


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    if args.min_n < 1:
        print("ERROR: --min-n must be >= 1", file=sys.stderr)
        return 2
    if args.top < 0:
        print("ERROR: --top must be >= 0", file=sys.stderr)
        return 2
    if args.max_slice_rate is not None and not 0 <= args.max_slice_rate <= 1:
        print("ERROR: --max-slice-rate must be within [0, 1]",
              file=sys.stderr)
        return 2
    if args.max_excess_share is not None and not 0 <= args.max_excess_share <= 1:
        print("ERROR: --max-excess-share must be within [0, 1]",
              file=sys.stderr)
        return 2
    if (args.top_fix_exhaustive is not None and args.top_fix_exhaustive < 1) \
            or not 0 <= args.top_fix_exhaustive_req <= 1:
        print("ERROR: --top-fix-exhaustive must be >= 1 and "
              "--top-fix-exhaustive-req within [0, 1]", file=sys.stderr)
        return 2
    try:
        if args.generate is not None:
            if args.generate < 1:
                print("ERROR: --generate must be >= 1", file=sys.stderr)
                return 2
            sys.stdout.write(generate_fixture(args.generate, args.seed))
            return 0
        records, _pf = load_records(args.input or "-", args.passed_field,
                                    args.id_field)
        dims, notes = _resolve_specs(args, records)
        if not dims:
            print("ERROR: no dimensions selected (fields absent or all "
                  "high-cardinality)", file=sys.stderr)
            for note in notes:
                print(f"note: {note}", file=sys.stderr)
            return 2
        model = build_model(records, dims, args.min_n, args.conf)
    except InputError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2
    except EmptyData as exc:
        print(f"EMPTY: {exc}", file=sys.stderr)
        return 3

    issues = audit_model(model, records, dims) if args.check else []
    gate_fails = run_gates(args, model)
    svg_text = None
    if args.svg is not None:
        svg_text = render_svg(model, args.top, args.title, args.svg_id,
                              args.width, args.height, args.transparent)
        try:
            args.svg.write_text(svg_text, encoding="utf-8")
        except OSError as exc:
            print(f"ERROR: cannot write --svg {args.svg}: {exc}",
                  file=sys.stderr)
            return 2
        if args.check:
            issues += audit_svg_text(svg_text)

    # exit code decided before emission so the JSON payload's rc agrees
    rc = 1 if (issues or gate_fails) else 0
    if args.quiet:
        top = model["top_fix"][0] if model["top_fix"] else None
        print(f"items={model['n_items']} fails={model['n_failures']} "
              f"baseline={model['baseline_rate']:.4f} "
              f"top={'none' if top is None else top['dimension'] + '=' + top['label']}")
    elif args.as_json:
        payload = {
            "schema": SCHEMA, "version": VERSION, "rc": rc,
            "report": model, "notes": notes,
            "audit": {"ran": bool(args.check), "issues": issues},
            "gates": {"failures": gate_fails},
            "svg": None if args.svg is None else
            {"path": str(args.svg), "bytes": len(svg_text or "")},
        }
        print(json.dumps(payload, indent=2, sort_keys=True))
    elif args.markdown:
        print(render_markdown(model, args.top))
        for note in notes:
            print(f"<!-- note: {note} -->")
    else:
        print(render_text(model, args.top))
        for note in notes:
            print(f"note: {note}", file=sys.stderr)

    if not args.as_json:
        if issues:
            print("AUDIT ISSUES:", file=sys.stderr)
        for it in issues:
            print(f"  - {it['check']}: {it['detail']}", file=sys.stderr)
        for g in gate_fails:
            print(g, file=sys.stderr)
    return rc


if __name__ == "__main__":
    sys.exit(main())
