#!/usr/bin/env python3
r"""prompt_complexity_buckets.py — benchmark prompt-complexity bucket scorer CLI.

JSON in -> Markdown coverage table out. Schema l3-portfolio/prompt-complexity-buckets/v1.

Input JSON document:

    {
      "title": "...",                  # optional, default below
      "tasks": [                       # EXPLICIT mode (seed/n_tasks ignored)
        {"name": "gsm8k_cot", "steps": 6, "constraints": 2},
        {"name": "truthful_mcq", "steps": 2, "constraints": 0}
      ],
      "seed": 20261221,                # SYNTHETIC mode needs BOTH of these
      "n_tasks": 40
    }

SYNTHETIC law: deterministic tasks — name task_%04d by index, steps =
1 + int(random()*12) (1..12), constraints = int(random()*7) (0..6),
all drawn from random.Random(seed) in index order.

LAWS (pinned by test_prompt_complexity_buckets_pins.py at the repo root):
  BAND LAW       steps bands (1-3, 4-8, 9+) and constraint bands (0-1,
                 2-4, 5+): inclusive lower/upper bounds, last band
                 open-ended; assignment via first matching band
                 (bands sorted ascending, never reordered).
  SCORE LAW      complexity score = steps + 2 x constraints (constraints
                 weighted double — search-grounded: multi-turn step count
                 AND constraint density both drive difficulty, MTGBench
                 aclanthology 2026.findings-emnlp.1333).
  TOTALS LAW     every matrix cell sum + row totals + column totals +
                 grand total == n_tasks (w191 totals-law family).
  COVERAGE LAW   coverage = non-empty cells / all cells, 1dp; uncovered
                 cells listed as (step_band, constraint_band) pairs in
                 ascending order; "none" when fully covered.
  ZERO-CELL LAW  empty cells render the numeral 0 (never blank, never
                 colour-only — w194/w195 precedent).
  TOP-LAW        top tasks by score DESC, ties broken by name ASC
                 (deterministic); top 3 rendered.
  PIPE-ESCAPE    "|" inside a task name becomes "\|" in Markdown.
  MD LAW         output is pure Markdown: one H1, pipe tables with a
                 " | " header + "---" alignment row, no HTML, no
                 external references, right-aligned numeric columns.
  DETERMINISM    no clock, no hostname; byte-identical output for
                 identical input (same-seed synthetic included).
  RC LAW         0 clean; 2 for any named violation: bad_json,
                 not_object, bad_title, bad_tasks, empty_tasks, bad_task,
                 bad_name, bad_steps, bad_constraints,
                 synthetic_incomplete, bad_seed, bad_n_tasks, io.
  ATOMIC LAW     --out writes via tmp + os.replace and prints a receipt
                 line; --json emits the payload; bare invocation prints
                 the Markdown.

Home-agnostic: laws referenced by wave number only, no absolute paths
(str(Path.home()) wording per the w100 leak scanner).
"""
from __future__ import annotations

import argparse
import json
import os
import random
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/prompt-complexity-buckets/v1"
DEFAULT_TITLE = "Benchmark prompt-complexity coverage"

STEP_BANDS = ((1, 3, "1-3"), (4, 8, "4-8"), (9, None, "9+"))
CON_BANDS = ((0, 1, "0-1"), (2, 4, "2-4"), (5, None, "5+"))
SCORE_WEIGHT = 2  # SCORE LAW: constraints weigh double
TOP_N = 3


def fail(kind: str, detail: str) -> None:
    print(f"pcb: {kind}: {detail}", file=sys.stderr)
    raise SystemExit(2)


def _is_num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _finite(v) -> bool:
    return _is_num(v) and v == v and v not in (float("inf"), float("-inf"))


def _check_int(v, lo: int, where: str) -> int:
    if not _finite(v) or int(v) != v or v < lo:
        fail("bad_steps" if "steps" in where else "bad_constraints",
             f"{where} must be an int >= {lo}, got {v!r}")
    return int(v)


def band_of(v: int, bands) -> str:
    """BAND LAW: first matching inclusive band; last band open-ended."""
    for lo, hi, label in bands:
        if v >= lo and (hi is None or v <= hi):
            return label
    raise AssertionError(f"unbanded value {v}")  # bands cover all ints >= lo


def synth_tasks(seed: int, n: int) -> list:
    """Deterministic seeded task list (law: SYNTHETIC)."""
    rng = random.Random(seed)
    out = []
    for i in range(n):
        steps = 1 + int(rng.random() * 12)      # 1..12
        constraints = int(rng.random() * 7)     # 0..6
        out.append({"name": f"task_{i:04d}", "steps": steps,
                    "constraints": constraints})
    return out


def validate(payload, title_override=None):
    """Return (title, tasks, mode). Fail-closed with named kinds."""
    if not isinstance(payload, dict):
        fail("not_object", f"top-level JSON must be an object, got {type(payload).__name__}")
    title = payload.get("title", DEFAULT_TITLE)
    if not isinstance(title, str) or not title.strip():
        fail("bad_title", f"title must be a non-empty string, got {title!r}")
    if title_override is not None:
        if not isinstance(title_override, str) or not title_override.strip():
            fail("bad_title", f"--title must be a non-empty string, got {title_override!r}")
        title = title_override

    if "tasks" in payload:
        tasks = payload["tasks"]
        if not isinstance(tasks, list):
            fail("bad_tasks", f"tasks must be a list, got {type(tasks).__name__}")
        if not tasks:
            fail("empty_tasks", "tasks is empty and no seed/n_tasks given")
        out = []
        for i, t in enumerate(tasks):
            if not isinstance(t, dict) or "name" not in t or "steps" not in t \
                    or "constraints" not in t:
                fail("bad_task", f"tasks[{i}] must be an object with name, steps, constraints")
            name = t["name"]
            if not isinstance(name, str) or not name.strip():
                fail("bad_name", f"tasks[{i}].name must be a non-empty string, got {name!r}")
            steps = _check_int(t["steps"], 1, f"tasks[{i}].steps")
            cons = _check_int(t["constraints"], 0, f"tasks[{i}].constraints")
            out.append({"name": name, "steps": steps, "constraints": cons})
        return title, out, "explicit"

    has_seed = "seed" in payload
    has_n = "n_tasks" in payload
    if not (has_seed or has_n):
        fail("empty_tasks", "no tasks and no seed/n_tasks")
    if not (has_seed and has_n):
        fail("synthetic_incomplete",
             f"synthetic mode needs BOTH seed and n_tasks (have "
             f"{'seed' if has_seed else 'n_tasks'})")
    seed = payload["seed"]
    if not _is_num(seed) or int(seed) != seed or seed < 0:
        fail("bad_seed", f"seed must be int >= 0, got {seed!r}")
    n = payload["n_tasks"]
    if not _is_num(n) or int(n) != n or n < 1:
        fail("bad_n_tasks", f"n_tasks must be int >= 1, got {n!r}")
    return title, synth_tasks(int(seed), int(n)), "synthetic"


def score_of(t: dict) -> int:
    """SCORE LAW: steps + 2 x constraints."""
    return t["steps"] + SCORE_WEIGHT * t["constraints"]


def summarize(tasks: list) -> dict:
    """BAND/TOTALS/COVERAGE/TOP laws; every rendered number lives here."""
    matrix = {sl: {cl: 0 for _, _, cl in CON_BANDS} for _, _, sl in STEP_BANDS}
    for t in tasks:
        matrix[band_of(t["steps"], STEP_BANDS)][band_of(t["constraints"], CON_BANDS)] += 1
    n = len(tasks)
    cells = sum(sum(row.values()) for row in matrix.values())
    assert cells == n  # TOTALS LAW (defence in depth)
    uncovered = [[sl, cl] for _, _, sl in STEP_BANDS for _, _, cl in CON_BANDS
                 if matrix[sl][cl] == 0]
    total_cells = len(STEP_BANDS) * len(CON_BANDS)
    covered = total_cells - len(uncovered)
    top = sorted(tasks, key=lambda t: (-score_of(t), t["name"]))[:TOP_N]
    return {
        "n": n,
        "matrix": matrix,
        "row_totals": {sl: sum(matrix[sl].values()) for _, _, sl in STEP_BANDS},
        "col_totals": {cl: sum(matrix[sl][cl] for _, _, sl in STEP_BANDS)
                       for _, _, cl in CON_BANDS},
        "grand_total": cells,
        "uncovered": uncovered,
        "coverage_pct": round(covered / total_cells * 100.0, 1),
        "covered_cells": covered,
        "total_cells": total_cells,
        "top": [{"name": t["name"], "steps": t["steps"],
                 "constraints": t["constraints"], "score": score_of(t)}
                for t in top],
    }


def _esc(s: str) -> str:
    """PIPE-ESCAPE law."""
    return s.replace("|", "\\|")


def render(title: str, st: dict) -> str:
    step_labels = [sl for _, _, sl in STEP_BANDS]
    con_labels = [cl for _, _, cl in CON_BANDS]
    L = []
    L.append(f"# {_esc(title)} — prompt-complexity coverage")
    L.append("")
    row_counts = " / ".join(str(st["row_totals"][sl]) for sl in step_labels)
    col_counts = " / ".join(str(st["col_totals"][cl]) for cl in con_labels)
    unc = "none" if not st["uncovered"] else ", ".join(
        f"({sl}, {cl})" for sl, cl in st["uncovered"])
    L.append(f"- n tasks: {st['n']} · step bands: {row_counts} · "
             f"constraint bands: {col_counts}")
    L.append(f"- coverage: {st['covered_cells']}/{st['total_cells']} cells "
             f"({st['coverage_pct']}%) · uncovered: {unc}")
    L.append("")
    L.append("| steps | " + " | ".join(con_labels) + " | row total |")
    L.append("| --- | " + " | ".join("---:" for _ in con_labels) + " | ---: |")
    for sl in step_labels:
        cells = " | ".join(str(st["matrix"][sl][cl]) for cl in con_labels)
        L.append(f"| {sl} | {cells} | {st['row_totals'][sl]} |")
    gt = st["grand_total"]
    L.append("| col total | "
             + " | ".join(str(st["col_totals"][cl]) for cl in con_labels)
             + f" | {gt} |")
    L.append("")
    L.append("## Band definitions")
    L.append("")
    L.append("- steps: 1-3 = low, 4-8 = mid, 9+ = high (inclusive; last band open)")
    L.append("- constraints: 0-1 / 2-4 / 5+ (inclusive; last band open)")
    L.append(f"- complexity score = steps + {SCORE_WEIGHT} x constraints")
    L.append("")
    L.append(f"## Top {TOP_N} tasks by complexity score")
    L.append("")
    L.append("| rank | task | steps | constraints | score |")
    L.append("| ---: | --- | ---: | ---: | ---: |")
    for i, t in enumerate(st["top"], 1):
        L.append(f"| {i} | {_esc(t['name'])} | {t['steps']} | "
                 f"{t['constraints']} | {t['score']} |")
    L.append("")
    return "\n".join(L)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="eval-task step/constraint counts -> Markdown coverage "
                    "table (schema %s)" % SCHEMA)
    ap.add_argument("input", help="JSON document (schema %s)" % SCHEMA)
    ap.add_argument("--out", help="write Markdown here (atomic) + receipt on stdout")
    ap.add_argument("--json", action="store_true", help="payload-only JSON on stdout")
    ap.add_argument("--title", help="override document title")
    args = ap.parse_args(argv)

    p = Path(args.input)
    try:
        raw = p.read_text(encoding="utf-8")
    except OSError as e:
        fail("io", f"cannot read {p}: {e}")
    try:
        payload = json.loads(raw)
    except ValueError as e:
        fail("bad_json", f"{p.name}: {e}")

    title, tasks, mode = validate(payload, title_override=args.title)
    st = summarize(tasks)
    frag = render(title, st)

    if args.json:
        payload_out = {
            "schema": SCHEMA,
            "title": title,
            "mode": mode,
            "n": st["n"],
            "coverage_pct": st["coverage_pct"],
            "covered_cells": st["covered_cells"],
            "total_cells": st["total_cells"],
            "uncovered": st["uncovered"],
            "matrix": st["matrix"],
            "row_totals": st["row_totals"],
            "col_totals": st["col_totals"],
            "grand_total": st["grand_total"],
            "top": st["top"],
            "bytes": len(frag.encode("utf-8")),
        }
        print(json.dumps(payload_out, indent=2))
        return 0

    if args.out:
        out = Path(args.out)
        tmp = out.with_suffix(out.suffix + ".tmp")
        tmp.write_text(frag, encoding="utf-8")
        os.replace(tmp, out)
        print(f"wrote {out} ({len(frag.encode('utf-8'))} bytes)")
        return 0

    sys.stdout.write(frag)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
