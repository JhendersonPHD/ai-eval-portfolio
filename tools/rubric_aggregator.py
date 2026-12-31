#!/usr/bin/env python3
"""rubric_aggregator.py — weighted rubric-score aggregator across judges.

Zero-dependency, offline, deterministic CLI over judge output records (JSONL).
For every item it aggregates the per-criterion score ACROSS JUDGES, combines
the criteria with weights into one total, and flags every (item, criterion)
cell whose judges disagree by more than a spread threshold. Markdown table on
stdout by default; --json / --json-out for machines.

Collision map (why this exists next to the neighbours):
  - tools/rubric_scorecard_md.py      -> ONE score per (item, criterion); no
    judge dimension, no disagreement, ranked scorecard only.
  - tools/rubric_score_disagreement_md.py -> CSV spread queue of raw points;
    never aggregates, never weights, never emits totals or a table.
  - scripts/rubric_score_skew.py      -> score DISTRIBUTION shape (skew,
    saturation) over one score per response; no criteria, no judges.
  Nothing aggregates weighted criterion scores over MULTIPLE judges per item
  with per-cell disagreement flags and a markdown export. That is this tool.

Input (JSONL, one judge cell per line; a JSON array or {"rows": [...]} is
also accepted):
  {"item": "agent-a", "judge": "judge-1", "criterion": "accuracy",
   "score": 0.9, "weight": 2.0}
  Aliases: item|id, judge|annotator|model, criterion|rubric, score|value.
  weight is optional and, when present, overrides --weights for that cell.

Laws (pinned by tools/test_rubric_aggregator.py):
  L1  cell validation: item/judge/criterion non-blank strings; score a finite
      non-bool number inside [--min, --max] (default [0, 1]); weight a finite
      number >= 0. Every violation is an InputError (rc 3, never a traceback).
  L2  a (item, judge, criterion) triple may appear ONCE; a repeat is rc 3
      (two scores from one judge for one criterion are not averaged).
  L3  one weight per criterion: every cell of a criterion must resolve to
      the SAME weight (its own `weight`, else --weights, else 1.0). A
      criterion whose cells resolve differently is rc 3, never silently
      resolved. A per-cell `weight` overrides --weights for that cell.
  L4  cell mean = arithmetic mean of that criterion's judges for that item,
      computed in full precision and rounded only for printing.
  L5  total = sum(w_c * mean_c) / sum(w_c) over the criteria PRESENT for the
      item; a missing criterion is an "n/a" cell and is NOT zero-filled and
      NOT added to the denominator. All present weights zero -> total None.
  L6  disagreement: spread = max - min over a cell's judges; flagged when
      spread > --spread-threshold (default 0.20, must be > 0). A single-judge
      cell can never be flagged (spread 0) and is marked "1j".
  L7  ranking: total descending, None totals last, tie-break item ascending.
  L8  output: markdown table with one row per item; a flagged cell gets a
      " !" marker and its criterion is listed in the flags column; "|" in any
      name is escaped so the table cannot be broken by data.
  L9  --generate N --seed S builds a deterministic synthetic judge set
      (mulberry32, no global random); --dump-jsonl writes it so the same
      records re-parsed from disk produce byte-identical output.
  L10 rc: 0 clean / 1 --fail-on-disagreement or a missed --gate ITEM=TOTAL /
      2 argparse / 3 input law or I/O. --quiet prints one status line.

Usage
  python3 tools/rubric_aggregator.py --input judge.jsonl
  python3 tools/rubric_aggregator.py --generate 12 --seed 7 --judges 3
  python3 tools/rubric_aggregator.py --input - --weights accuracy=2,tone=1

References (retrieved 2026-12-31 via ops/research/search_hub.py; consulted
for the judge-agreement framing and the flag-on-spread convention):
  https://en.wikipedia.org/wiki/Krippendorff%27s_alpha
  https://en.wikipedia.org/wiki/Inter-rater_reliability
  https://en.wikipedia.org/wiki/Weighted_arithmetic_mean
"""
from __future__ import annotations

import argparse
import json
import math
import sys

SCHEMA = "l3-portfolio/rubric-aggregator/v1"
VERSION = "1.0.0"

DEFAULT_MIN, DEFAULT_MAX = 0.0, 1.0
DEFAULT_SPREAD = 0.20
MAX_CELLS = 200000
MAX_GENERATE = 5000

_ITEM_KEYS = ("item", "id")
_JUDGE_KEYS = ("judge", "annotator", "model")
_CRIT_KEYS = ("criterion", "rubric")
_SCORE_KEYS = ("score", "value")


class InputError(ValueError):
    """Bad input / bad flags (rc 3)."""


# ---------------------------------------------------------------- numbers --

def fmt3(v):
    """Three-decimal display number; None -> 'n/a'."""
    return "n/a" if v is None else "%.3f" % v


def _pick(rec, keys):
    """First alias whose value is present and not null."""
    for k in keys:
        if rec.get(k) is not None:
            return rec[k]
    return None


# -------------------------------------------------------------- validation -

def _checked_score(x, where, lo, hi):
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        raise InputError("%s: %r is not a number" % (where, x))
    v = float(x)
    if not math.isfinite(v):
        raise InputError("%s: value %r is not finite" % (where, x))
    if not (lo <= v <= hi):
        raise InputError("%s: score %s outside [%s, %s]"
                         % (where, fmt3(v), fmt3(lo), fmt3(hi)))
    return v


def _checked_weight(x, where):
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        raise InputError("%s: weight %r is not a number" % (where, x))
    w = float(x)
    if not math.isfinite(w) or w < 0:
        raise InputError("%s: weight %r must be finite and >= 0" % (where, x))
    return w


def _checked_name(x, where, what):
    if not isinstance(x, str) or not x.strip():
        raise InputError("%s: %s must be a non-blank string" % (where, what))
    return x.strip()


def parse_weights_arg(text):
    """'accuracy=2,tone=1' -> {'accuracy': 2.0, 'tone': 1.0}."""
    out = {}
    if not text:
        return out
    for part in text.split(","):
        part = part.strip()
        if not part:
            continue
        if "=" not in part:
            raise InputError("--weights entries must be CRITERION=WEIGHT, got %r"
                             % part)
        crit, _, w = part.partition("=")
        crit = crit.strip()
        if not crit:
            raise InputError("--weights has an empty criterion in %r" % part)
        try:
            out[crit] = _checked_weight(float(w), "--weights %s" % crit)
        except ValueError as e:
            raise InputError("--weights %s: %s" % (crit, e))
    return out


def load_records(text):
    """JSONL, a JSON array, or {"rows": [...]} -> list of dicts."""
    stripped = text.strip()
    if not stripped:
        raise InputError("empty input")
    records = None
    try:
        whole = json.loads(stripped)
    except json.JSONDecodeError:
        whole = None
    if whole is not None:
        if isinstance(whole, list):
            records = whole
        elif isinstance(whole, dict) and isinstance(whole.get("rows"), list):
            records = whole["rows"]
        else:
            raise InputError("JSON input must be an array or an object with "
                             "'rows'")
    else:
        records = []
        for n, line in enumerate(stripped.splitlines(), 1):
            if not line.strip():
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError as e:
                raise InputError("malformed JSON on line %d: %s" % (n, e.msg))
    if not records:
        raise InputError("no records")
    if len(records) > MAX_CELLS:
        raise InputError("%d records exceeds the %d cell cap"
                         % (len(records), MAX_CELLS))
    for i, r in enumerate(records):
        if not isinstance(r, dict):
            raise InputError("record %d must be an object" % i)
    return records


def aggregate(records, weights, lo, hi, spread_threshold):
    """Records -> aggregate payload (laws L1-L6)."""
    cells = {}
    crit_weight = {}
    for i, rec in enumerate(records):
        where = "record %d" % i
        item = _checked_name(_pick(rec, _ITEM_KEYS), where, "item")
        judge = _checked_name(_pick(rec, _JUDGE_KEYS), where, "judge")
        crit = _checked_name(_pick(rec, _CRIT_KEYS), where, "criterion")
        where = "record %d (%s/%s/%s)" % (i, item, judge, crit)
        if not any(rec.get(k) is not None for k in _SCORE_KEYS):
            raise InputError("%s: missing score" % where)
        score = _checked_score(_pick(rec, _SCORE_KEYS), where, lo, hi)
        if "weight" in rec and rec["weight"] is not None:
            w = _checked_weight(rec["weight"], where)
        else:
            w = weights.get(crit, 1.0)
        if crit in crit_weight and crit_weight[crit] != w:
            raise InputError("criterion %r has conflicting weights %s and %s"
                             % (crit, fmt3(crit_weight[crit]), fmt3(w)))
        crit_weight[crit] = w
        key = (item, judge, crit)
        if key in cells:
            raise InputError("duplicate cell (%s, %s, %s)" % key)
        cells[key] = score
    if not cells:
        raise InputError("no records")

    items = {}
    for (item, judge, crit), score in cells.items():
        items.setdefault(item, {}).setdefault(crit, {})[judge] = score

    criteria = sorted(crit_weight)
    rows = []
    for item in sorted(items):
        per_crit = {}
        flags = []
        num = den = 0.0
        for crit in criteria:
            judges = items[item].get(crit)
            if judges is None:
                per_crit[crit] = None
                continue
            vals = [judges[j] for j in sorted(judges)]
            mean = sum(vals) / len(vals)
            spread = max(vals) - min(vals)
            flagged = spread > spread_threshold
            per_crit[crit] = {"mean": mean, "n": len(vals), "min": min(vals),
                              "max": max(vals), "spread": spread,
                              "flagged": flagged}
            if flagged:
                flags.append(crit)
            num += crit_weight[crit] * mean
            den += crit_weight[crit]
        total = (num / den) if den > 0 else None
        rows.append({"item": item, "total": total, "criteria": per_crit,
                     "flags": sorted(flags)})
    rows.sort(key=lambda r: (r["total"] is None,
                             -(r["total"] if r["total"] is not None else 0.0),
                             r["item"]))
    for rank, r in enumerate(rows, 1):
        r["rank"] = rank
    return {
        "schema": SCHEMA, "version": VERSION,
        "scale": {"min": lo, "max": hi},
        "spread_threshold": spread_threshold,
        "criteria": criteria,
        "weights": {c: crit_weight[c] for c in criteria},
        "items": rows,
        "totals": {
            "items": len(rows),
            "judges": len({k[1] for k in cells}),
            "cells": len(cells),
            "flagged_cells": sum(len(r["flags"]) for r in rows),
        },
    }


# --------------------------------------------------------------- markdown --

def _md_cell(name):
    return name.replace("\\", "\\\\").replace("|", "\\|").replace("\n", " ")


def render_markdown(payload):
    criteria = payload["criteria"]
    head = ["rank", "item"] + [_md_cell(c) for c in criteria] + ["total", "flags"]
    out = ["| " + " | ".join(head) + " |",
           "| " + " | ".join("---" for _ in head) + " |"]
    for r in payload["items"]:
        cells = [str(r["rank"]), _md_cell(r["item"])]
        for crit in criteria:
            c = r["criteria"][crit]
            if c is None:
                cells.append("n/a")
                continue
            cell = "%s (n=%d" % (fmt3(c["mean"]), c["n"])
            if c["n"] == 1:
                cell += ", 1j"
            if c["flagged"]:
                cell += ", d=%s !" % fmt3(c["spread"])
            cells.append(cell + ")")
        cells.append(fmt3(r["total"]))
        cells.append(", ".join(_md_cell(c) for c in r["flags"]) or "-")
        out.append("| " + " | ".join(cells) + " |")
    t = payload["totals"]
    out.append("")
    out.append("items=%d judges=%d criteria=%d cells=%d flagged=%d "
               "spread_threshold=%s"
               % (t["items"], t["judges"], len(criteria), t["cells"],
                  t["flagged_cells"], fmt3(payload["spread_threshold"])))
    return "\n".join(out) + "\n"


# -------------------------------------------------------------- synthetic --

class _Mulberry32:
    """32-bit mulberry32; no global `random`, so streams never drift."""

    def __init__(self, seed):
        self.state = (int(seed) * 0x9E3779B1 + 0x6D2B79F5) & 0xFFFFFFFF

    def unit(self):
        s = (self.state + 0x6D2B79F5) & 0xFFFFFFFF
        self.state = s
        t = s ^ (s >> 15)
        t = (t * 0x2C1B3C6D) & 0xFFFFFFFF
        t ^= t >> 12
        t = (t * 0x297A2D39) & 0xFFFFFFFF
        t ^= t >> 15
        return ((t & 0xFFFFFF) + 1) / 0x1000001


DEFAULT_CRITERIA = ("accuracy", "tone", "format")


def generate_records(n_items, judges, criteria, seed, lo, hi,
                     disagreement_rate=0.15):
    """Deterministic judge cells: item ability + judge bias + noise, with
    `--disagreement-rate` of cells perturbed so flags are exercised."""
    if n_items <= 0 or n_items > MAX_GENERATE:
        raise InputError("--generate needs 1..%d items" % MAX_GENERATE)
    if judges < 1 or judges > 9:
        raise InputError("--judges must be in [1, 9]")
    if not criteria:
        raise InputError("--criteria must name at least one criterion")
    if len(set(criteria)) != len(criteria):
        raise InputError("--criteria repeats a criterion")
    if n_items * judges * len(criteria) > MAX_CELLS:
        raise InputError("--generate would exceed the %d cell cap" % MAX_CELLS)
    rng = _Mulberry32(seed)
    span = hi - lo
    width = max(2, len(str(n_items)))
    out = []
    for i in range(n_items):
        ability = lo + span * (0.35 + 0.5 * rng.unit())
        for j in range(judges):
            bias = (rng.unit() - 0.5) * 0.08 * span
            for crit in criteria:
                noise = (rng.unit() - 0.5) * 0.10 * span
                v = ability + bias + noise
                if rng.unit() < disagreement_rate:
                    v += (0.45 if rng.unit() < 0.5 else -0.45) * span
                v = min(hi, max(lo, v))
                out.append({"item": "item-%0*d" % (width, i + 1),
                            "judge": "judge-%d" % (j + 1),
                            "criterion": crit,
                            "score": round(v, 4)})
    return out


# -------------------------------------------------------------------- CLI --

def _read_text(path):
    try:
        if path == "-":
            return sys.stdin.read()
        with open(path) as f:
            return f.read()
    except FileNotFoundError:
        raise InputError("no such file: %s" % path)
    except OSError as e:
        raise InputError("cannot read %s: %s" % (path, e.strerror or e))


def parse_gate(text):
    out = []
    for part in (text or "").split(","):
        part = part.strip()
        if not part:
            continue
        if "=" not in part:
            raise InputError("--gate entries must be ITEM=TOTAL, got %r" % part)
        item, _, v = part.partition("=")
        item = item.strip()
        if not item:
            raise InputError("--gate has an empty item in %r" % part)
        try:
            need = float(v)
        except ValueError:
            raise InputError("--gate %s: %r is not a number" % (item, v))
        if not math.isfinite(need):
            raise InputError("--gate %s: %r is not finite" % (item, v))
        out.append((item, need))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="rubric_aggregator.py", description=__doc__.splitlines()[0])
    ap.add_argument("--input", default="-", help="JSONL path or - for stdin")
    ap.add_argument("--weights", help="accuracy=2,tone=1")
    ap.add_argument("--min", type=float, default=DEFAULT_MIN)
    ap.add_argument("--max", type=float, default=DEFAULT_MAX)
    ap.add_argument("--spread-threshold", type=float, default=DEFAULT_SPREAD)
    ap.add_argument("--json", action="store_true", help="JSON on stdout")
    ap.add_argument("--json-out", help="write the JSON payload here")
    ap.add_argument("--gate", help="ITEM=TOTAL[,ITEM=TOTAL] total >= gate")
    ap.add_argument("--fail-on-disagreement", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--generate", type=int, default=0)
    ap.add_argument("--judges", type=int, default=3)
    ap.add_argument("--criteria", default=",".join(DEFAULT_CRITERIA))
    ap.add_argument("--disagreement-rate", type=float, default=0.15)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--dump-jsonl", help="write generated records here")
    ap.add_argument("--version", action="version", version=VERSION)
    ap.add_argument("--schema", action="store_true")
    args = ap.parse_args(argv)

    if args.schema:
        print(SCHEMA)
        return 0

    try:
        if not (args.min < args.max):
            raise InputError("--min must be < --max")
        if not (math.isfinite(args.spread_threshold)
                and args.spread_threshold > 0):
            raise InputError("--spread-threshold must be finite and > 0")
        if not (0.0 <= args.disagreement_rate <= 1.0):
            raise InputError("--disagreement-rate must be in [0, 1]")
        weights = parse_weights_arg(args.weights)
        gates = parse_gate(args.gate)
        if args.generate:
            criteria = [c.strip() for c in args.criteria.split(",") if c.strip()]
            records = generate_records(args.generate, args.judges, criteria,
                                       args.seed, args.min, args.max,
                                       args.disagreement_rate)
            if args.dump_jsonl:
                try:
                    with open(args.dump_jsonl, "w") as f:
                        for r in records:
                            f.write(json.dumps(r, sort_keys=True) + "\n")
                except OSError as e:
                    raise InputError("cannot write %s: %s"
                                     % (args.dump_jsonl, e.strerror or e))
        else:
            records = load_records(_read_text(args.input))
        payload = aggregate(records, weights, args.min, args.max,
                            args.spread_threshold)
        by_item = {r["item"]: r for r in payload["items"]}
        missed = []
        for item, need in gates:
            if item not in by_item:
                raise InputError("gate item %r not in the data" % item)
            total = by_item[item]["total"]
            if total is None or total < need:
                missed.append("%s %s < %s" % (item, fmt3(total), fmt3(need)))
    except InputError as e:
        print("ERROR: %s" % e, file=sys.stderr)
        return 3

    text = render_markdown(payload)
    blob = json.dumps(payload, indent=2, sort_keys=True)
    if args.json_out:
        try:
            with open(args.json_out, "w") as f:
                f.write(blob + "\n")
        except OSError as e:
            print("ERROR: cannot write %s: %s" % (args.json_out, e.strerror or e),
                  file=sys.stderr)
            return 3

    flagged = payload["totals"]["flagged_cells"]
    if missed:
        for m in missed:
            print("GATE FAIL %s" % m, file=sys.stderr)
    failed = bool(missed) or (args.fail_on_disagreement and flagged > 0)
    rc = 1 if failed else 0
    if args.quiet:
        if not missed and args.fail_on_disagreement and flagged:
            print("DISAGREEMENT %d flagged cell(s)" % flagged, file=sys.stderr)
        print("RUBRIC %s rc=%d items=%d flagged=%d"
              % ("FAIL" if failed else "CLEAN", rc,
                 payload["totals"]["items"], flagged), file=sys.stderr)
    elif args.json:
        sys.stdout.write(blob + "\n")
    else:
        sys.stdout.write(text)

    if missed:
        return 1
    if args.fail_on_disagreement and flagged:
        if not args.quiet:
            print("DISAGREEMENT %d flagged cell(s)" % flagged, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
