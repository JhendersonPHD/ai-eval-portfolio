#!/usr/bin/env python3
"""bench_score_pivot_cli.py — benchmark CSV model-by-task score PIVOT.

Read-only stdlib CLI that reshapes a LONG benchmark CSV (one row per
``model,task,score`` measurement) into the WIDE ``model x task`` score
matrix a video chapter / leaderboard needs, and refuses to hide the two
ways that matrix lies:

  * a duplicated ``(model, task)`` pair has NO defined cell value --
    ``pandas.DataFrame.pivot`` raises ``ValueError: Index contains
    duplicate entries, cannot reshape`` for exactly this reason, while
    ``pivot_table`` silently applies an ``aggfunc`` (mean by default).
    This tool makes the choice explicit: without ``--agg`` a duplicate
    is law P1 (ERROR) and the cell renders from the first row with an
    ambiguity footnote; with ``--agg`` the duplicates are combined by
    the named rule and censused.
  * a missing ``(model, task)`` combination is not a zero. ``pivot_table``
    fills it with NaN and the row mean is then computed over a DIFFERENT
    task set than its neighbours, so a model measured on 2 of 6 tasks
    gets a mean that looks comparable to one measured on all 6. This
    tool emits law P2 (ADVISORY) plus a per-model ``n`` / ``coverage``
    column next to the mean, and renders the cell as ``—``.

No incumbent in this repo owns the reshape: ``wilson_leaderboard.py``
computes per-row Wilson intervals on an already-wide table,
``bench_delta_summary.py`` compares two benchmark JSON files,
``check_benchmark_schema.py`` / ``check_benchmark_seed_repro.py``
validate one file in isolation, ``inter_rater_kappa.py`` reads a rater
matrix rather than producing one.

Laws
  P1 duplicate_cell     ERROR    (model, task) appears more than once and
                                 no --agg was given; detail lists every line
  P2 missing_cell       ADVISORY a (model, task) combination inside the
                                 model x task rectangle has no row at all
  P3 non_numeric_score  ERROR    score cell is blank / not a number /
                                 non-finite (nan, inf) -- the cell is dropped,
                                 which silently shrinks coverage
  P4 ragged_row         ERROR    data row field count != header field count
  P5 blank_key          ERROR    model or task cell is empty/whitespace

Census skips: completely empty lines are ignored (trailing newline of an
export), everything else that is malformed is a law.

rc  0 clean (advisories allowed) / 1 any ERROR (or any advisory under
--strict-advisories) / 2 input law (unreadable CSV, named column absent,
no auto-detectable column, header-only file, output path == input path).

Score parsing: ``71``, ``71.0``, `` 71.0 `` and ``71%`` are numbers (a
trailing ``%`` is stripped and the value stays in percent points);
``1,234`` is NOT a number (thousands separators are rejected rather than
guessed); ``nan`` / ``inf`` / ``-inf`` are non-finite and rejected.

Stdlib only, offline, clockless, byte-deterministic output.
Schema ``l3-portfolio/bench-score-pivot/v1``.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import math
import statistics
import sys

SCHEMA = "l3-portfolio/bench-score-pivot/v1"

MODEL_COLS = ("model", "model_id", "model_name", "candidate", "system")
TASK_COLS = ("task", "task_id", "task_name", "benchmark", "suite", "dataset")
SCORE_COLS = ("score", "accuracy", "accuracy_pct", "pass_rate", "value",
              "metric_value")

AGGREGATORS = ("mean", "median", "min", "max", "first", "last")

LAWS = {
    "P1": "duplicate_cell - (model, task) appears more than once and no --agg "
          "was given, so the cell has no defined value",
    "P2": "missing_cell - a (model, task) combination inside the rectangle has "
          "no row; the row mean is then computed over a different task set",
    "P3": "non_numeric_score - score is blank, not a number, or non-finite; "
          "the cell is dropped and coverage shrinks silently",
    "P4": "ragged_row - data row field count differs from the header",
    "P5": "blank_key - model or task cell is empty or whitespace",
}


class InputLaw(Exception):
    """rc 2: the input cannot be interpreted at all."""


def parse_score(raw):
    """Return ``(value, reason)``; ``value`` is None when unusable."""
    s = (raw or "").strip()
    if not s:
        return None, "blank"
    if s.endswith("%"):
        s = s[:-1].strip()
        if not s:
            return None, "blank"
    try:
        v = float(s)
    except ValueError:
        return None, "not_a_number"
    if not math.isfinite(v):
        return None, "non_finite"
    return v, None


def aggregate(values, how):
    if how == "mean":
        return sum(values) / len(values)
    if how == "median":
        return statistics.median(values)
    if how == "min":
        return min(values)
    if how == "max":
        return max(values)
    if how == "first":
        return values[0]
    if how == "last":
        return values[-1]
    raise InputLaw("unknown aggregator %r" % how)


def read_table(path):
    """Return ``(header, rows)``; rows are ``(line_no, fields)`` pairs."""
    if path == "-":
        handle = io.TextIOWrapper(sys.stdin.buffer, encoding="utf-8-sig",
                                  newline="")
        close = False
    else:
        try:
            handle = open(path, "r", encoding="utf-8-sig", newline="")
        except OSError as exc:
            raise InputLaw("cannot read %s: %s" % (path, exc.strerror or exc))
        close = True
    try:
        reader = csv.reader(handle)
        try:
            header = next(reader)
        except StopIteration:
            raise InputLaw("empty CSV (no header row)")
        header = [h.strip() for h in header]
        rows = []
        for fields in reader:
            if not fields:
                continue  # blank line, e.g. trailing newline of an export
            rows.append((reader.line_num, fields))
    except csv.Error as exc:
        raise InputLaw("CSV parse error: %s" % exc)
    finally:
        if close:
            handle.close()
    if not header or not any(header):
        raise InputLaw("header row is empty")
    return header, rows


def pick_column(header, explicit, candidates, role):
    if explicit:
        for i, name in enumerate(header):
            if name.lower() == explicit.strip().lower():
                return i, name
        raise InputLaw("--%s-col %r not in header %r" % (role, explicit,
                                                         header))
    lowered = [h.lower() for h in header]
    for cand in candidates:
        if cand in lowered:
            i = lowered.index(cand)
            return i, header[i]
    raise InputLaw("no %s column in header %r (pass --%s-col)"
                   % (role, header, role))


def build(csv_path, model_col=None, task_col=None, score_col=None,
          agg=None, sort="name", precision=3, strict_advisories=False):
    header, rows = read_table(csv_path)
    if not rows:
        # a vacuous clean pass is the most dangerous output a gate can emit
        raise InputLaw("no data rows (header only or blank lines only)")
    mi, mname = pick_column(header, model_col, MODEL_COLS, "model")
    ti, tname = pick_column(header, task_col, TASK_COLS, "task")
    si, sname = pick_column(header, score_col, SCORE_COLS, "score")
    if len({mi, ti, si}) != 3:
        raise InputLaw("model/task/score columns must be distinct "
                       "(got %r/%r/%r)" % (mname, tname, sname))

    findings = []
    cells = {}
    census = {
        "rows_total": len(rows),
        "rows_used": 0,
        "ragged_rows": 0,
        "blank_keys": 0,
        "non_numeric_scores": 0,
        "dup_cells": 0,
        "dup_rows_extra": 0,
        "models": 0,
        "tasks": 0,
        "cells_filled": 0,
        "cells_missing": 0,
        "cells_ambiguous": 0,
    }

    for line, fields in rows:
        if len(fields) != len(header):
            census["ragged_rows"] += 1
            findings.append({
                "law": "P4", "grade": "ERROR", "line": line,
                "detail": "row has %d field(s), header has %d"
                          % (len(fields), len(header)),
            })
            continue
        model = fields[mi].strip()
        task = fields[ti].strip()
        if not model or not task:
            census["blank_keys"] += 1
            findings.append({
                "law": "P5", "grade": "ERROR", "line": line,
                "detail": "blank %s (model=%r task=%r)"
                          % ("model" if not model else "task", model, task),
            })
            continue
        value, reason = parse_score(fields[si])
        if value is None:
            census["non_numeric_scores"] += 1
            findings.append({
                "law": "P3", "grade": "ERROR", "line": line,
                "detail": "%s/%s score %r is %s" % (model, task,
                                                    fields[si].strip(),
                                                    reason),
            })
            continue
        census["rows_used"] += 1
        cell = cells.setdefault((model, task), {"values": [], "lines": []})
        cell["values"].append(value)
        cell["lines"].append(line)

    # An all-malformed file still reports its laws (rc 1), it is not an
    # input law -- only a header-only / row-less file is.
    models = sorted({m for m, _ in cells})
    tasks = sorted({t for _, t in cells})
    census["models"] = len(models)
    census["tasks"] = len(tasks)

    table = {}
    for model in models:
        table[model] = {}
        for task in tasks:
            cell = cells.get((model, task))
            if cell is None:
                census["cells_missing"] += 1
                continue
            n = len(cell["values"])
            census["cells_filled"] += 1
            ambiguous = n > 1 and agg is None
            if n > 1:
                census["dup_cells"] += 1
                census["dup_rows_extra"] += n - 1
                if ambiguous:
                    census["cells_ambiguous"] += 1
                    findings.append({
                        "law": "P1", "grade": "ERROR",
                        "line": cell["lines"][0],
                        "detail": "%s/%s has %d rows (lines %s) and no --agg; "
                                  "cell rendered from the first row"
                                  % (model, task, n,
                                     ", ".join(str(x) for x in cell["lines"])),
                    })
            value = (cell["values"][0] if ambiguous
                     else aggregate(cell["values"], agg) if n > 1
                     else cell["values"][0])
            table[model][task] = {
                "value": round(value, precision),
                "n": n,
                "lines": cell["lines"],
                "ambiguous": ambiguous,
                "aggregated": bool(n > 1 and agg is not None),
            }

    if census["cells_missing"]:
        missing = ["%s/%s" % (m, t) for m in models for t in tasks
                   if (m, t) not in cells]
        findings.append({
            "law": "P2", "grade": "ADVISORY", "line": 0,
            "detail": "%d of %d cells have no row (%s%s)"
                      % (len(missing), len(models) * len(tasks),
                         ", ".join(missing[:8]),
                         ", ..." if len(missing) > 8 else ""),
        })

    row_stats = {}
    for model in models:
        vals = [table[model][t]["value"] for t in tasks if t in table[model]]
        row_stats[model] = {
            "n": len(vals),
            "mean": round(sum(vals) / len(vals), precision) if vals else None,
            "coverage": "%d/%d" % (len(vals), len(tasks)),
        }

    if sort == "mean":
        models = sorted(models,
                        key=lambda m: (-(row_stats[m]["mean"] or 0.0), m))

    errors = sum(1 for f in findings if f["grade"] == "ERROR")
    advisories = sum(1 for f in findings if f["grade"] == "ADVISORY")
    if errors or (strict_advisories and advisories):
        rc = 1
    else:
        rc = 0

    findings.sort(key=lambda f: (f["line"], f["law"]))
    return {
        "schema": SCHEMA,
        "csv": csv_path,
        "columns": {"model": mname, "task": tname, "score": sname},
        "agg": agg,
        "sort": sort,
        "precision": precision,
        "strict_advisories": strict_advisories,
        "rc": rc,
        "models": models,
        "tasks": tasks,
        "cells": table,
        "row_stats": row_stats,
        "census": census,
        "findings": findings,
        "laws": LAWS,
    }


def _fmt(v):
    if v is None:
        return "—"
    return ("%.10f" % v).rstrip("0").rstrip(".")


def render_md(d):
    out = []
    out.append("# Benchmark score pivot — `%s` (%s)"
               % (d["csv"], SCHEMA))
    out.append("")
    out.append("Rows: `%s` · Columns: `%s` · Score: `%s` · Aggregation: `%s` "
               "· rc: %d"
               % (d["columns"]["model"], d["columns"]["task"],
                  d["columns"]["score"], d["agg"] or "none (P1 on duplicates)",
                  d["rc"]))
    out.append("")
    out.append("| " + d["columns"]["model"] + " | "
               + " | ".join(d["tasks"]) + " | n | mean | coverage |")
    out.append("|---" * (len(d["tasks"]) + 4) + "|")
    for model in d["models"]:
        row = [model]
        for task in d["tasks"]:
            cell = d["cells"][model].get(task)
            row.append("—" if cell is None else _fmt(cell["value"]))
        st = d["row_stats"][model]
        row += [str(st["n"]), _fmt(st["mean"]), st["coverage"]]
        out.append("| " + " | ".join(row) + " |")
    out.append("")
    out.append("`—` = no row for that (model, task); it is NOT a zero. "
               "`mean` is over the model's PRESENT cells only, so compare "
               "the `coverage` column before comparing means.")
    out.append("")
    out.append("|census|value|")
    out.append("|---|---:|")
    for k in sorted(d["census"]):
        out.append("| %s | %d |" % (k, d["census"][k]))
    out.append("")
    errs = [f for f in d["findings"] if f["grade"] == "ERROR"]
    advs = [f for f in d["findings"] if f["grade"] == "ADVISORY"]
    out.append("## Errors (%d)" % len(errs))
    out.append("")
    out.append("|line|law|detail|")
    out.append("|---|---|---|")
    if errs:
        for f in errs:
            out.append("| %s | %s | %s |" % (f["line"] or "—", f["law"],
                                             f["detail"]))
    else:
        out.append("| — | — | none |")
    out.append("")
    out.append("## Advisories (%d)" % len(advs))
    out.append("")
    out.append("|line|law|detail|")
    out.append("|---|---|---|")
    if advs:
        for f in advs:
            out.append("| %s | %s | %s |" % (f["line"] or "—", f["law"],
                                             f["detail"]))
    else:
        out.append("| — | — | none |")
    out.append("")
    out.append("Laws: " + " · ".join("%s %s" % (k, v.split(" - ")[0])
                                     for k, v in sorted(LAWS.items())) + ".")
    return "\n".join(out) + "\n"


def main(argv=None):
    p = argparse.ArgumentParser(
        prog="bench_score_pivot_cli.py",
        description="Pivot a long benchmark CSV into a model x task score "
                    "matrix, refusing to hide duplicate or missing cells.")
    p.add_argument("--csv", required=True,
                   help="long-format CSV path, or - for stdin")
    p.add_argument("--model-col", default=None)
    p.add_argument("--task-col", default=None)
    p.add_argument("--score-col", default=None)
    p.add_argument("--agg", default=None, choices=AGGREGATORS,
                   help="how to combine duplicated (model, task) rows")
    p.add_argument("--sort", default="name", choices=("name", "mean"))
    p.add_argument("--precision", type=int, default=3)
    p.add_argument("--json-out", default=None)
    p.add_argument("--md-out", default=None)
    p.add_argument("--strict-advisories", action="store_true")
    p.add_argument("--quiet", action="store_true")
    args = p.parse_args(argv)

    if args.precision < 0 or args.precision > 12:
        print("bench_score_pivot_cli: --precision must be 0..12",
              file=sys.stderr)
        return 2
    for out in (args.json_out, args.md_out):
        if out and out == args.csv:
            print("bench_score_pivot_cli: output path equals input path",
                  file=sys.stderr)
            return 2

    try:
        d = build(args.csv, args.model_col, args.task_col, args.score_col,
                  args.agg, args.sort, args.precision,
                  args.strict_advisories)
    except InputLaw as exc:
        print("bench_score_pivot_cli: %s" % exc, file=sys.stderr)
        return 2

    md = render_md(d)
    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as fh:
            json.dump(d, fh, indent=2, sort_keys=True)
            fh.write("\n")
    if args.md_out:
        with open(args.md_out, "w", encoding="utf-8") as fh:
            fh.write(md)
    if not args.quiet:
        sys.stdout.write(md)
    return d["rc"]


if __name__ == "__main__":
    sys.exit(main())
