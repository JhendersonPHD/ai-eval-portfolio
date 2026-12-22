#!/usr/bin/env python3
"""check_benchmark_seed_repro.py — re-run every seeded benchmark at its recorded
seed and assert the fresh results.json matches the committed one.

WHY THIS EXISTS
---------------
`run_all_benchmarks.py` answers "does the committed number recompute?" for a
hand-picked subset, and `verify_prompt_cache_repro.py` answers "was the
provenance metadata stripped?" for prompt-cache artifacts. Neither answers the
question a reviewer actually asks about a SEEDED study: *was this artifact
produced at the seed it claims, and does re-running at that seed land on the
same numbers?* An artifact that says `"seed": 42` while its harness now runs at
some other seed — or that drifts because the harness lost its determinism — is
evidence of nothing, yet it still reads like evidence.

THE CONTRACT
------------
For every registered benchmark this gate

  1. reads the RECORDED seed from the committed `results.json`;
  2. re-derives the harness's own seed constant from the harness source with
     `ast` (no import, no execution — the harness is read, never trusted to
     self-report);
  3. asserts the two agree (finding SEED_MISMATCH otherwise);
  4. re-runs the harness OFFLINE into a scratch directory, never into the repo;
  5. asserts the fresh artifact's seed equals the recorded seed; and
  6. compares the fresh artifact against the committed one path-by-path,
     with a numeric tolerance and an explicit exempt set.

TOLERANCE LAW
-------------
Numeric leaves compare equal when

    |a - b| <= max(abs_tol, rel_tol * max(|a|, |b|))

with both tolerances defaulting to 0.0, i.e. EXACT by default. A seeded
deterministic benchmark must reproduce bit-for-bit; a non-zero tolerance is a
disclosed loosening, never a default. Booleans are NOT numbers (Python's
`True == 1` would otherwise make a flipped flag compare equal), and `NaN`
never compares equal to itself.

EXEMPT LAW
----------
Three classes of field are REPORTED, never compared, because they describe the
machine or the fleet state at run time rather than the measurement:

  * `latency_p50_ms` / `latency_p95_ms` — wall-clock measurements;
  * `production_matchers_available` — whether this checkout could reach the
    production publish gate (True in the author's workspace, False in a fresh
    clone; both correct);
  * `ladder_drift` — the state of the fleet ladder when the harness ran.

This is the same exemption set `run_all_benchmarks.py` applies, for the same
reason: comparing them would make a fresh clone report a false reproduction
failure. The exempt values are printed so a reader can see the run happened.

OFFLINE BY CONSTRUCTION
-----------------------
stdlib only, no network, no GPU, no model download, no credentials. Every
harness runs as a subprocess with `PYTHONDONTWRITEBYTECODE=1` and writes only
into a temporary directory, so the committed tree is never mutated (the CI
workflow asserts `git status --porcelain` is empty afterwards).

EXIT CODES
----------
    0  every registered benchmark reproduced at its recorded seed
    1  at least one finding
    2  usage error
"""
from __future__ import annotations

import argparse
import ast
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parent.parent
RUNS = REPO / "runs"

# Fields that describe WHERE the harness ran, not WHAT it measured. Reported,
# never compared — see the EXEMPT LAW in the module docstring.
EXEMPT_FIELDS = frozenset({
    "latency_p50_ms",
    "latency_p95_ms",
    "production_matchers_available",
    "ladder_drift",
})

# Finding codes. Stable strings: CI logs and lane reports cite them.
MISSING_ARTIFACT = "MISSING_ARTIFACT"
MISSING_HARNESS = "MISSING_HARNESS"
MALFORMED_ARTIFACT = "MALFORMED_ARTIFACT"
NO_RECORDED_SEED = "NO_RECORDED_SEED"
NO_HARNESS_SEED = "NO_HARNESS_SEED"
SEED_MISMATCH = "SEED_MISMATCH"
FRESH_SEED_MISMATCH = "FRESH_SEED_MISMATCH"
HARNESS_ERROR = "HARNESS_ERROR"
NO_FRESH_ARTIFACT = "NO_FRESH_ARTIFACT"
VALUE_MISMATCH = "VALUE_MISMATCH"

# How each harness is invoked. Three shapes exist in this repo:
#   out     — the harness takes `--out DIR` and writes DIR/results.json
#   outfile — the harness takes `--out FILE` (plus a charts dir)
#   rundir  — the harness writes into its own run directory, so the run
#             directory is copied to scratch and the harness runs there
BENCHMARKS: list[dict[str, Any]] = [
    {"id": "coordinate-ruler", "run": "coordinate-ruler-perceptual-gate",
     "script": "eval_ruler_perceptual.py", "mode": "out"},
    {"id": "decoy-roster", "run": "decoy-roster-identity-gate",
     "script": "eval_decoy_roster.py", "mode": "out"},
    {"id": "memory-drift", "run": "memory-split-brain-fact-drift",
     "script": "eval_memory_drift.py", "mode": "out"},
    {"id": "meta-mcp-firewall", "run": "meta-mcp-firewall",
     "script": "eval_gateway.py", "mode": "out"},
    {"id": "multi-agent-falsification", "run": "multi-agent-falsification",
     "script": "eval_orchestrator.py", "mode": "out"},
    {"id": "reference-node-parity", "run": "multimodal-reference-node-parity",
     "script": "eval_reference_node_parity.py", "mode": "out"},
    {"id": "temporal-qa", "run": "multimodal-temporal-qa",
     "script": "eval_video_qa.py", "mode": "out"},
    {"id": "ledger-pollution", "run": "production-ledger-pollution-gate",
     "script": "eval_ledger_pollution_gate.py", "mode": "out"},
    {"id": "provider-routing", "run": "provider-routing-eval",
     "script": "eval_routing.py", "mode": "out"},
    {"id": "gateway-canary", "run": "silent-gateway-quota-rot",
     "script": "eval_gateway_canary.py", "mode": "out"},
    {"id": "vlm-grounding", "run": "vlm-grounding-eval",
     "script": "eval_grounding.py", "mode": "out"},
    {"id": "otel-spans", "run": "otel-genai-trace-eval",
     "script": "otel_span_profiler.py", "mode": "outfile"},
    {"id": "citation-entailment", "run": "citation-entailment-pareto",
     "script": "citation_entailment_bench.py", "mode": "rundir"},
    {"id": "guardrail-precision-recall", "run": "guardrail-injection-precision-recall",
     "script": "guardrail_bench.py", "mode": "rundir"},
    {"id": "guardrail-rag", "run": "adversarial-guardrail-rag-eval",
     "script": "guardrail_rag_bench.py", "mode": "rundir"},
    {"id": "ttc-memory", "run": "test-time-compute-memory-eval",
     "script": "ttc_memory_bench.py", "mode": "rundir"},
]

# Seed constants a harness may declare. `SEED` is the convention; the two
# others are the documented exceptions in this repo.
SEED_CONSTANTS = ("SEED", "DEFAULT_SEED")

HARNESS_TIMEOUT_S = 300


# --------------------------------------------------------------------------
# Seed derivation — read the harness, never execute it
# --------------------------------------------------------------------------

def harness_seed(path: Path) -> int | None:
    """The seed constant a harness declares at module level, or None.

    Parsed with `ast` so no harness code runs in this process. Only a plain
    integer literal counts: a computed or imported seed is not a pin.
    """
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except (OSError, SyntaxError):
        return None
    for node in tree.body:
        if not isinstance(node, ast.Assign):
            continue
        for target in node.targets:
            if not isinstance(target, ast.Name) or target.id not in SEED_CONSTANTS:
                continue
            try:
                value = ast.literal_eval(node.value)
            except (ValueError, SyntaxError):
                return None
            # bool is an int subclass; True is not a seed.
            if isinstance(value, int) and not isinstance(value, bool):
                return value
            return None
    return None


def recorded_seed(artifact: Any) -> Any:
    """The artifact's own seed claim, or None when it makes none."""
    if isinstance(artifact, dict):
        return artifact.get("seed")
    return None


# --------------------------------------------------------------------------
# Comparison
# --------------------------------------------------------------------------

def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def numbers_close(a: float, b: float, abs_tol: float, rel_tol: float) -> bool:
    """The TOLERANCE LAW. NaN never compares equal to itself."""
    if math.isnan(a) or math.isnan(b):
        return False
    if math.isinf(a) or math.isinf(b):
        return a == b
    return abs(a - b) <= max(abs_tol, rel_tol * max(abs(a), abs(b)))


def diff_paths(a: Any, b: Any, abs_tol: float = 0.0, rel_tol: float = 0.0,
               path: str = "") -> list[str]:
    """The JSON paths whose values differ between two documents.

    Exempt keys are skipped wherever they appear. Numbers compare under the
    tolerance law; every other type compares by equality.
    """
    out: list[str] = []
    if isinstance(a, dict) and isinstance(b, dict):
        for key in sorted(set(a) | set(b)):
            if key in EXEMPT_FIELDS:
                continue
            child = f"{path}.{key}"
            if key not in a:
                out.append(f"{child} (only in the fresh run)")
            elif key not in b:
                out.append(f"{child} (only in the committed file)")
            else:
                out.extend(diff_paths(a[key], b[key], abs_tol, rel_tol, child))
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            out.append(f"{path} (length {len(a)} vs {len(b)})")
        else:
            for i, (x, y) in enumerate(zip(a, b)):
                out.extend(diff_paths(x, y, abs_tol, rel_tol, f"{path}[{i}]"))
    elif _is_number(a) and _is_number(b):
        if not numbers_close(float(a), float(b), abs_tol, rel_tol):
            out.append(f"{path} ({a!r} vs {b!r})")
    elif _is_number(a) or _is_number(b):
        # One side is a number and the other is not (a bool, a string, null).
        # Python's `1 == True` and `0 == False` would silently pass here, so
        # a flag that flipped to a number — or vice versa — must be reported.
        out.append(f"{path} ({a!r} vs {b!r})")
    elif a != b:
        out.append(f"{path} ({a!r} vs {b!r})")
    return out


def exempt_report(a: Any, b: Any) -> list[str]:
    """Exempt fields that differ, as human-readable notes. Never a finding."""
    notes: list[str] = []

    def walk(old: Any, new: Any, path: str) -> None:
        if isinstance(old, dict) and isinstance(new, dict):
            for key in sorted(set(old) & set(new)):
                child = f"{path}.{key}"
                if key in EXEMPT_FIELDS:
                    if old[key] != new[key]:
                        notes.append(f"{child.lstrip('.')}: {old[key]!r} -> {new[key]!r}")
                else:
                    walk(old[key], new[key], child)
        elif isinstance(old, list) and isinstance(new, list) and len(old) == len(new):
            for i, (x, y) in enumerate(zip(old, new)):
                walk(x, y, f"{path}[{i}]")

    walk(a, b, "")
    return notes


# --------------------------------------------------------------------------
# Running one benchmark
# --------------------------------------------------------------------------

def _load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _run_harness(spec: dict, scratch: Path) -> tuple[int, str, Path]:
    """Run one harness into `scratch`; return (returncode, stderr tail, results path)."""
    run_dir = RUNS / spec["run"]
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    mode = spec["mode"]
    if mode == "out":
        argv = [sys.executable, spec["script"], "--out", str(scratch)]
        cwd = run_dir
        produced = scratch / "results.json"
    elif mode == "outfile":
        produced = scratch / "results.json"
        argv = [sys.executable, spec["script"], "--out", str(produced),
                "--charts-dir", str(scratch / "charts"), "--no-charts"]
        cwd = run_dir
    elif mode == "rundir":
        work = scratch / spec["run"]
        shutil.copytree(run_dir, work,
                        ignore=shutil.ignore_patterns("__pycache__", ".deepeval"))
        argv = [sys.executable, spec["script"], "--no-charts"]
        cwd = work
        produced = work / "results.json"
    else:  # pragma: no cover — registry is closed
        raise ValueError(f"unknown mode {mode!r}")
    proc = subprocess.run(argv, cwd=cwd, capture_output=True, text=True,
                          timeout=HARNESS_TIMEOUT_S, env=env)
    return proc.returncode, proc.stderr.strip()[-300:], produced


def check_benchmark(spec: dict, abs_tol: float = 0.0, rel_tol: float = 0.0) -> dict:
    """Re-run one benchmark at its recorded seed and compare. Never raises."""
    run_dir = RUNS / spec["run"]
    committed_path = run_dir / "results.json"
    harness = run_dir / spec["script"]
    row: dict[str, Any] = {
        "id": spec["id"], "run": spec["run"], "script": spec["script"],
        "findings": [], "exempt": [], "diffs": [],
    }

    if not committed_path.is_file():
        row["findings"].append([MISSING_ARTIFACT, f"runs/{spec['run']}/results.json"])
        return row
    if not harness.is_file():
        row["findings"].append([MISSING_HARNESS, f"runs/{spec['run']}/{spec['script']}"])
        return row
    try:
        committed = _load(committed_path)
    except (json.JSONDecodeError, OSError) as exc:
        row["findings"].append([MALFORMED_ARTIFACT, str(exc)[:160]])
        return row

    seed = recorded_seed(committed)
    row["recorded_seed"] = seed
    if seed is None:
        row["findings"].append([NO_RECORDED_SEED, "results.json records no seed"])
        return row
    derived = harness_seed(harness)
    row["harness_seed"] = derived
    if derived is None:
        row["findings"].append(
            [NO_HARNESS_SEED, f"{spec['script']} declares no integer seed constant"])
        return row
    if derived != seed:
        row["findings"].append(
            [SEED_MISMATCH, f"artifact seed {seed} != harness seed {derived}"])
        return row

    with tempfile.TemporaryDirectory(prefix="seedrepro-") as td:
        try:
            rc, stderr, produced = _run_harness(spec, Path(td))
        except subprocess.TimeoutExpired:
            row["findings"].append([HARNESS_ERROR, f"timeout after {HARNESS_TIMEOUT_S}s"])
            return row
        except OSError as exc:
            row["findings"].append([HARNESS_ERROR, str(exc)[:160]])
            return row
        if rc != 0:
            row["findings"].append([HARNESS_ERROR, f"exit {rc}: {stderr}"])
            return row
        if not produced.is_file():
            row["findings"].append([NO_FRESH_ARTIFACT, "the harness wrote no results.json"])
            return row
        try:
            fresh = _load(produced)
        except (json.JSONDecodeError, OSError) as exc:
            row["findings"].append([MALFORMED_ARTIFACT, f"fresh: {exc}"[:160]])
            return row

    fresh_seed = recorded_seed(fresh)
    row["fresh_seed"] = fresh_seed
    if fresh_seed != seed:
        row["findings"].append(
            [FRESH_SEED_MISMATCH, f"fresh run seed {fresh_seed!r} != recorded {seed!r}"])
    row["exempt"] = exempt_report(committed, fresh)
    row["diffs"] = diff_paths(committed, fresh, abs_tol, rel_tol)
    if row["diffs"]:
        row["findings"].append(
            [VALUE_MISMATCH, f"{len(row['diffs'])} path(s) differ: " + "; ".join(row["diffs"][:4])])
    row["status"] = "reproduced" if not row["findings"] else "failed"
    return row


def check_all(only: str | None = None, abs_tol: float = 0.0,
              rel_tol: float = 0.0) -> list[dict]:
    specs = [s for s in BENCHMARKS if only in (None, s["id"])]
    return [check_benchmark(s, abs_tol, rel_tol) for s in specs]


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Re-run every seeded benchmark at its recorded seed and compare "
                    "the fresh results.json against the committed one.")
    ap.add_argument("--only", metavar="ID", help="check one benchmark by id")
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    ap.add_argument("--list", action="store_true", help="list the registry and exit")
    ap.add_argument("--abs-tol", type=float, default=0.0,
                    help="absolute numeric tolerance (default 0.0 = exact)")
    ap.add_argument("--rel-tol", type=float, default=0.0,
                    help="relative numeric tolerance (default 0.0 = exact)")
    args = ap.parse_args(argv)

    if args.list:
        for spec in BENCHMARKS:
            print(f"  {spec['id']:<28} runs/{spec['run']}/{spec['script']}  ({spec['mode']})")
        return 0

    if args.abs_tol < 0 or args.rel_tol < 0 or math.isnan(args.abs_tol) or math.isnan(args.rel_tol):
        print("usage error: tolerances must be non-negative numbers", file=sys.stderr)
        return 2
    if args.only is not None and args.only not in {s["id"] for s in BENCHMARKS}:
        print(f"usage error: unknown benchmark id {args.only!r}", file=sys.stderr)
        return 2

    rows = check_all(args.only, args.abs_tol, args.rel_tol)
    if args.json:
        print(json.dumps({"benchmarks": rows}, indent=2, sort_keys=True))
    else:
        for row in rows:
            mark = "REPRODUCED" if row.get("status") == "reproduced" else "FAILED"
            print(f"[{mark}] {row['id']} (seed {row.get('recorded_seed')})")
            for note in row["exempt"]:
                print(f"    exempt: {note}")
            for code, detail in row["findings"]:
                print(f"    {code}: {detail}")
        bad = [r for r in rows if r["findings"]]
        print(f"\nSUMMARY: {len(rows) - len(bad)} reproduced · {len(bad)} failed "
              f"· tolerance abs={args.abs_tol} rel={args.rel_tol}")
    return 1 if any(r["findings"] for r in rows) else 0


if __name__ == "__main__":
    raise SystemExit(main())
