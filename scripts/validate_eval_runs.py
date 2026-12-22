#!/usr/bin/env python3
"""Wave 283 (2026-12-21) — synthetic run schema validator for ai-eval-portfolio/runs.

Every direct subdirectory of ``runs/`` (hidden dirs excluded) is a RUN.
For each run this verifier checks, deterministically and offline (stdlib
only):

  * README presence   — ``README.md`` exists and is non-empty;
  * non-empty IDs     — the directory name is kebab-case and the
    ``study`` / ``run_id`` / ``schema_version`` identifiers in
    ``results.json`` (when present) are non-empty strings (``schema_version``
    may also be a positive int major version); JSONL case records under
    the run carry a non-empty, file-unique ``id``;
  * numeric bounds    — ``seed`` >= 0 (or ``null`` when an explicit
    ``seed_policy`` explains it), ``n_boot`` >= 0 (0 = no bootstrap),
    other ``n_*`` counters >= 0, and every ``headline`` metric finite
    with rate-like keys (rate/accuracy/f1/auc/precision/recall/purity/
    ratio/jaccard/agreement/consistency/coverage/wilson) inside [0, 1]
    and ``*_pp`` percentage-point deltas inside [-100, 100]; JSONL
    numeric fields finite, latency/_ms fields >= 0.

Exit codes: ``0`` = clean, ``2`` = violations found, ``1`` = usage/IO
error — identical contract to ``scripts/check_internal_links.py``
(wave 282) and ``scripts/check_seo_meta.py`` (wave 253).

Findings are sorted by (run, rule, path, detail) so repeated runs
produce byte-identical output. Pure functions (``check_results``,
``check_jsonl``, ``check_run_dir``, ``validate_runs``) are importable
for pytest (see ``test_validate_eval_runs.py``).
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple

REPO = Path(__file__).resolve().parent.parent
DEFAULT_RUNS = REPO / "runs"

DIRNAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
RATE_KEY_RE = re.compile(
    r"(rate|accuracy|f1|auc|precision|recall|purity|ratio|jaccard|"
    r"agreement|consistency|coverage|wilson)",
    re.I,
)
LATENCY_KEY_RE = re.compile(r"(latency|_ms)$", re.I)

ID_KEYS: Tuple[str, ...] = ("study", "run_id", "schema_version")


def _violation(run: str, rule: str, path: str, detail: str) -> Dict[str, str]:
    return {"run": run, "rule": rule, "path": path, "detail": detail}


def _is_int(v: Any) -> bool:
    # bool is an int subclass in Python but never a counter here.
    return isinstance(v, int) and not isinstance(v, bool)


def check_results(name: str, data: Dict[str, Any]) -> List[Dict[str, str]]:
    """Validate a parsed ``results.json`` mapping. Returns violations."""
    out: List[Dict[str, str]] = []

    # --- non-empty IDs -------------------------------------------------
    for key in ID_KEYS:
        if key not in data:
            continue
        v = data[key]
        if key == "schema_version":
            if _is_int(v) and v >= 1:
                continue  # positive-int major version is a valid convention
            if isinstance(v, str) and v.strip():
                continue
            out.append(_violation(
                name, "schema-version-bad", f"results.json:{key}",
                f"expected non-empty str or int >= 1, got {v!r}"))
            continue
        if not isinstance(v, str):
            out.append(_violation(
                name, "id-not-string", f"results.json:{key}",
                f"expected non-empty str, got {type(v).__name__}"))
        elif not v.strip():
            out.append(_violation(
                name, "id-empty", f"results.json:{key}",
                "expected non-empty str"))

    # --- numeric bounds ------------------------------------------------
    if "seed" in data:
        v = data["seed"]
        if v is None and "seed_policy" in data:
            pass  # explicit policy (e.g. deterministic-input-replay) explains the null
        elif not _is_int(v) or v < 0:
            out.append(_violation(
                name, "seed-bad", "results.json:seed",
                f"expected int >= 0 (or null with seed_policy), got {v!r}"))
    if "n_boot" in data:
        v = data["n_boot"]
        if not _is_int(v) or v < 0:
            out.append(_violation(
                name, "n-boot-bad", "results.json:n_boot",
                f"expected int >= 0 (0 = no bootstrap), got {v!r}"))
    for k, v in data.items():
        if k.startswith("n_") and k != "n_boot" and _is_int(v) and v < 0:
            out.append(_violation(
                name, "n-bound-bad", f"results.json:{k}",
                f"expected int >= 0, got {v!r}"))

    headline = data.get("headline")
    if isinstance(headline, dict):
        for k, v in headline.items():
            pp = k.endswith("_pp")
            rate = bool(RATE_KEY_RE.search(k))
            loc = f"results.json:headline.{k}"
            if isinstance(v, bool):
                continue
            if isinstance(v, (int, float)):
                if not math.isfinite(v):
                    out.append(_violation(name, "headline-not-finite", loc, repr(v)))
                elif pp:
                    if not (-100.0 <= v <= 100.0):
                        out.append(_violation(
                            name, "headline-pp-out-of-bounds", loc,
                            f"percentage-point delta outside [-100, 100]: {v!r}"))
                elif _is_int(v):
                    if v < 0:
                        out.append(_violation(
                            name, "headline-count-negative", loc,
                            f"expected >= 0, got {v!r}"))
                elif rate and not (0.0 <= v <= 1.0):
                    out.append(_violation(
                        name, "headline-rate-out-of-bounds", loc,
                        f"rate-like key outside [0, 1]: {v!r}"))
            elif isinstance(v, list):
                for i, el in enumerate(v):
                    if isinstance(el, bool) or not isinstance(el, (int, float)):
                        continue
                    eloc = f"{loc}[{i}]"
                    if not math.isfinite(el):
                        out.append(_violation(name, "headline-not-finite", eloc, repr(el)))
                    elif pp and not (-100.0 <= el <= 100.0):
                        out.append(_violation(
                            name, "headline-pp-out-of-bounds", eloc,
                            f"percentage-point delta outside [-100, 100]: {el!r}"))
                    elif rate and not (0.0 <= el <= 1.0):
                        out.append(_violation(
                            name, "headline-rate-out-of-bounds", eloc,
                            f"rate-like key outside [0, 1]: {el!r}"))
    return out


def check_jsonl(path: Path, name: str) -> List[Dict[str, str]]:
    """Validate one JSONL case file: parseable objects, non-empty unique
    ``id``, finite numerics, non-negative latency fields."""
    out: List[Dict[str, str]] = []
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as exc:  # pragma: no cover - IO edge
        return [_violation(name, "jsonl-unreadable", path.name, str(exc))]
    seen: Dict[str, int] = {}
    for lineno, line in enumerate(lines, 1):
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError as exc:
            out.append(_violation(
                name, "jsonl-unparseable", f"{path.name}:{lineno}", str(exc)))
            continue
        if not isinstance(rec, dict):
            out.append(_violation(
                name, "jsonl-not-object", f"{path.name}:{lineno}",
                f"expected object, got {type(rec).__name__}"))
            continue
        if "id" in rec:
            rid = rec["id"]
            if not isinstance(rid, str) or not rid.strip():
                out.append(_violation(
                    name, "record-id-empty", f"{path.name}:{lineno}",
                    f"expected non-empty str id, got {rid!r}"))
            else:
                if rid in seen:
                    out.append(_violation(
                        name, "duplicate-record-id", f"{path.name}:{lineno}",
                        f"id {rid!r} first seen at line {seen[rid]}"))
                else:
                    seen[rid] = lineno
        for k, v in rec.items():
            if isinstance(v, bool) or not isinstance(v, (int, float)):
                continue
            if not math.isfinite(v):
                out.append(_violation(
                    name, "record-number-not-finite",
                    f"{path.name}:{lineno}:{k}", repr(v)))
            elif LATENCY_KEY_RE.search(k) and v < 0:
                out.append(_violation(
                    name, "record-latency-negative",
                    f"{path.name}:{lineno}:{k}", repr(v)))
    return out


def check_run_dir(run_dir: Path) -> List[Dict[str, str]]:
    """Validate one run directory. Returns violations (sorted upstream)."""
    name = run_dir.name
    out: List[Dict[str, str]] = []

    if not DIRNAME_RE.match(name):
        out.append(_violation(
            name, "dirname-not-kebab", name,
            "expected ^[a-z0-9][a-z0-9-]*$"))

    readme = run_dir / "README.md"
    if not readme.exists():
        out.append(_violation(
            name, "readme-missing", "README.md",
            "run directory has no README.md"))
    elif not readme.read_text(encoding="utf-8", errors="replace").strip():
        out.append(_violation(name, "readme-empty", "README.md",
                              "README.md is empty"))

    results_path = run_dir / "results.json"
    if results_path.exists():
        try:
            data = json.loads(results_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError) as exc:
            out.append(_violation(name, "results-unparseable",
                                  "results.json", str(exc)))
            data = None
        if data is not None:
            if not isinstance(data, dict):
                out.append(_violation(
                    name, "results-not-object", "results.json",
                    f"expected object, got {type(data).__name__}"))
            else:
                out.extend(check_results(name, data))
    else:
        out.append(_violation(
            name, "results-missing", "results.json",
            "run directory has no results.json"))

    for jpath in sorted(run_dir.rglob("*.jsonl")):
        out.extend(check_jsonl(jpath, name))
    return out


def validate_runs(runs_root: Path) -> Tuple[List[Dict[str, str]], int]:
    """Validate every run directory under ``runs_root``.

    Returns ``(violations, n_runs)`` with violations sorted by
    (run, rule, path, detail) for deterministic output.
    """
    if not runs_root.is_dir():
        raise NotADirectoryError(f"runs root not found: {runs_root}")
    run_dirs = sorted(
        p for p in runs_root.iterdir()
        if p.is_dir() and not p.name.startswith("."))
    violations: List[Dict[str, str]] = []
    for run_dir in run_dirs:
        violations.extend(check_run_dir(run_dir))
    violations.sort(
        key=lambda v: (v["run"], v["rule"], v["path"], v["detail"]))
    return violations, len(run_dirs)


def main(argv: List[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Validate synthetic eval runs under runs/ "
                    "(README presence, non-empty IDs, numeric bounds).")
    ap.add_argument("--runs", default=str(DEFAULT_RUNS),
                    help="runs root directory (default: <repo>/runs)")
    ap.add_argument("--json", action="store_true", dest="as_json",
                    help="emit machine-readable JSON on stdout")
    args = ap.parse_args(argv)

    runs_root = Path(args.runs)
    try:
        violations, n_runs = validate_runs(runs_root)
    except (NotADirectoryError, OSError) as exc:
        print(f"validate_eval_runs: {exc}", file=sys.stderr)
        return 1

    counts: Dict[str, int] = {}
    for v in violations:
        counts[v["rule"]] = counts.get(v["rule"], 0) + 1

    if args.as_json:
        print(json.dumps({
            "runs_root": str(runs_root),
            "runs": n_runs,
            "clean": not violations,
            "violations": violations,
            "counts_by_rule": counts,
        }, indent=2))
    else:
        print(f"runs={n_runs} violations={len(violations)}")
        for v in violations:
            print(f"{v['run']}: {v['rule']}: {v['path']}: {v['detail']}")
        if not violations:
            print("CLEAN — every run has a README, non-empty IDs, "
                  "and in-bounds numerics")
    return 0 if not violations else 2


if __name__ == "__main__":
    sys.exit(main())
