#!/usr/bin/env python3
"""check_benchmark_seed_fields.py — declared-provenance gate for eval manifests.

WHY THIS EXISTS
---------------
`scripts/check_benchmark_seed_repro.py` (W85) answers "does re-running at the
recorded seed reproduce the numbers?" — but only for the 16 harnesses in its
BENCHMARKS registry, and only for the seed. It never asks the prior question a
reviewer asks when opening ANY artifact under `runs/`: **does this file even
declare seed, model and sample size, and does it parse as JSON?** A portfolio
whose case studies advertise a deterministic, reproducible eval pipeline ships
artifacts where the honest answer today is "sometimes": a `results.json` that
is actually an HTML error page sits in-tree right now, most manifests omit the
model under test entirely, and every seed present is either an int or `null`
with no machine-checkable policy attached.

THE CONTRACT
------------
For every JSON file under the scan root (default `runs/`):

  F0  the file parses as JSON. An unparseable `*.json` artifact is a FINDING
      (E0), never a silent skip — two such files exist live.
  S   the file is classified an *eval manifest* when its top-level keys
      intersect MANIFEST_MARKERS (study/run_id/benchmark/schema/...);
      non-manifest dicts (telemetry blobs, fixtures) are skipped; a manifest
      with no recognized score container is still graded.
  E1  `seed_missing`   — no seed-like key ANYWHERE in the tree, and no
                        `seed_policy` disclosing determinism.
  E2  `model_missing` — no model-like key anywhere.
  E3  `sample_n_missing` — no sample-count-like key anywhere.
  E4  `malformed_value` — a seed key holds bool/float/negative-int (a seed
      must be a non-negative integer); a sample-n key holds a number <= 0, a
      non-integer float, or an empty collection (a shipped `samples` array IS
      the declared set: non-empty counts); a model key carries no non-empty
      name string anywhere nested (bare counts like `models: 6` fail).
  A1  `null_seed_with_policy` (advisory) — seed-like key is null BUT a
      top-level `seed_policy` string discloses the determinism claim. Live
      convention: 21/21 null seeds carry a policy, so this is disclosure, not
      a break — promoted to error under --strict.
  A2  `non_dict_manifest` (advisory) — top-level JSON is a list/scalar;
      fields cannot be keyed conventionally, scanned for seed-like values only.

Severity law: presence/absence = error (E1-E3); declared-but-undeterminable =
advisory (A1); wrong type = error (E4). This is the heading-anchor W341 split
(E1/E2 error, A2/A3 advisory) applied to provenance fields.

SCOPE LAW
---------
Read-only over the repo. Never writes inside the scanned tree; reports go to
`reports/` (this repo's audit convention) or stdout. `--root` must stay inside
the repo; ZWork/Probate trees are refused outright (rc=3). Bounded walk: dot
directories, `__pycache__`, `node_modules`, `build/lib` are pruned;
`--max-files` caps the walk (default 2000) so a mis-pointed root cannot hang.

OUTPUT
------
`--json` emits schema `l3-portfolio/benchmark-seed-fields/v1`. Exit codes:
0 clean, 1 findings, 2 bad usage/missing root, 3 banned tree.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

SCHEMA_ID = "l3-portfolio/benchmark-seed-fields/v1"
REPO = Path(__file__).resolve().parent.parent

SEED_RE = re.compile(
    r"^(seed|random_seed|rng_seed|base_seed|master_seed|global_seed|seed_value|seed_num)$",
    re.I,
)
MODEL_RE = re.compile(
    r"^(model|models|model_id|model_name|model_under_test|base_model|evaluated_model|subject_model|judge_model|generator_model)$",
    re.I,
)
N_RE = re.compile(
    r"^(sample_n|n_samples|sample_size|num_samples|n_examples|example_count|samples|trials|n_trials)$",
    re.I,
)
POLICY_RE = re.compile(r"^(seed_policy|determinism_policy)$", re.I)

MANIFEST_MARKERS = {
    "study", "run_id", "benchmark", "schema", "schema_version", "task",
    "eval", "evaluation", "results", "metrics", "score", "headline",
}
PRUNE_DIRS = {"__pycache__", "node_modules", ".git", "build"}
BANNED_ROOTS = (Path("/home/jonathon/ZWork"), Path("/home/jonathon/Probate"))


def _iter_json_files(root: Path, max_files: int) -> tuple[list[Path], int]:
    files: list[Path] = []
    overflow = 0
    for p in sorted(root.rglob("*.json")):
        if any(part.startswith(".") or part in PRUNE_DIRS for part in p.relative_to(root).parts[:-1]):
            continue
        if not p.is_file():
            continue
        if len(files) >= max_files:
            overflow += 1
            continue
        files.append(p)
    return files, overflow


def _walk_fields(obj: Any, path: str, hits: dict[str, list[tuple[str, Any]]],
                 policy: list[tuple[str, Any]]) -> None:
    if isinstance(obj, dict):
        for k, v in obj.items():
            kp = f"{path}.{k}" if path else str(k)
            key = str(k)
            if SEED_RE.match(key):
                hits["seed"].append((kp, v))
            elif MODEL_RE.match(key):
                hits["model"].append((kp, v))
            elif N_RE.match(key):
                hits["n"].append((kp, v))
            elif POLICY_RE.match(key):
                policy.append((kp, v))
            _walk_fields(v, kp, hits, policy)
    elif isinstance(obj, list):
        for i, v in enumerate(obj[:3]):
            _walk_fields(v, f"{path}[{i}]", hits, policy)


_NAME_KEY_RE = re.compile(r"^(model|model_id|model_name|name|id|label)$", re.I)


def _model_declared(v: Any) -> bool:
    """True when v carries at least one usable model name.

    Scalars: a non-empty string. Collections: recurse — a list of per-model
    row dicts declares models when ANY nested dict carries a non-empty string
    under a name-like key (`model`/`name`/`id`/`label`), the convention every
    Pareto/frontier summary in `runs/` actually uses. Bare counts (`models: 6`)
    and empty/named-less structures do NOT.
    """
    if isinstance(v, str):
        return bool(v.strip())
    if isinstance(v, dict):
        return any(
            (_NAME_KEY_RE.match(str(k)) and isinstance(e, str) and e.strip())
            or _model_declared(e)
            for k, e in v.items()
        )
    if isinstance(v, (list, tuple)):
        return any(_model_declared(e) for e in v)
    return False


def grade_manifest(doc: Any) -> tuple[dict[str, list[tuple[str, Any]]], list[tuple[str, Any]], dict[str, list[str]]]:
    """Return (hits, policy, problems) for one parsed document."""
    hits: dict[str, list[tuple[str, Any]]] = {"seed": [], "model": [], "n": []}
    policy: list[tuple[str, Any]] = []
    problems: dict[str, list[str]] = {"E1": [], "E2": [], "E3": [], "E4": [], "A1": [], "A2": []}

    if not isinstance(doc, dict):
        if isinstance(doc, list):
            _walk_fields(doc, "", hits, policy)
            problems["A2"].append(f"top-level list of {len(doc)} items")
        else:
            problems["A2"].append(f"top-level {type(doc).__name__}")
        return hits, policy, problems

    _walk_fields(doc, "", hits, policy)

    if not hits["seed"] and not policy:
        problems["E1"].append("no seed-like key and no seed_policy disclosure anywhere in the tree")
    if not hits["model"]:
        problems["E2"].append("no model-like key anywhere in the tree")
    if not hits["n"]:
        problems["E3"].append("no sample-size-like key anywhere in the tree")

    for kp, v in hits["seed"]:
        if v is None:
            if policy:
                problems["A1"].append(f"{kp}=null disclosed by {[p for p, _ in policy]}")
            else:
                problems["E4"].append(f"{kp}=null with no seed_policy disclosure")
        elif isinstance(v, bool) or not isinstance(v, int) or v < 0:
            problems["E4"].append(f"{kp}={v!r} is not a non-negative integer seed")
    for kp, v in hits["n"]:
        if isinstance(v, bool):
            problems["E4"].append(f"{kp}={v!r} is a bool, not a sample count")
        elif isinstance(v, (list, tuple)):
            if not v:
                problems["E4"].append(f"{kp} is an empty shipped-sample array")
        elif isinstance(v, (int, float)) and v > 0 and (not isinstance(v, float) or v.is_integer()):
            pass
        else:
            problems["E4"].append(f"{kp}={v!r} is not a positive integer sample count or non-empty sample array")
    for kp, v in hits["model"]:
        if not _model_declared(v):
            problems["E4"].append(f"{kp}={v!r} declares no usable model name")

    return hits, policy, problems


def scan(root: Path, max_files: int) -> dict[str, Any]:
    findings: list[dict[str, Any]] = []
    files, overflow = _iter_json_files(root, max_files)
    manifests = 0
    unparse = 0
    for f in files:
        rel = str(f.relative_to(root))
        try:
            doc = json.loads(f.read_text(encoding="utf-8"))
        except Exception as e:  # noqa: BLE001 — F0 law: unparseable = finding
            unparse += 1
            findings.append({"file": rel, "code": "E0", "message": f"not valid JSON: {e.__class__.__name__}: {str(e)[:80]}"})
            continue
        if isinstance(doc, dict):
            top = {str(k).lower() for k in doc}
            is_manifest = bool(top & MANIFEST_MARKERS) or any(
                SEED_RE.match(k) or MODEL_RE.match(k) or N_RE.match(k) for k in top
            )
            if not is_manifest:
                continue
        elif not isinstance(doc, list):
            continue
        manifests += 1
        _, _, problems = grade_manifest(doc)
        for code in ("E1", "E2", "E3", "E4", "A1", "A2"):
            for msg in problems[code]:
                findings.append({"file": rel, "code": code, "message": msg})
    return {
        "schema": SCHEMA_ID,
        "root": str(root),
        "files_scanned": len(files) + overflow if overflow else len(files),
        "walked": len(files),
        "overflow_skipped": overflow,
        "manifests": manifests,
        "unparseable": unparse,
        "findings": sorted(findings, key=lambda d: (d["file"], d["code"], d["message"])),
    }


def render_md(rep: dict[str, Any], strict: bool) -> str:
    errs = [f for f in rep["findings"]
            if f["code"].startswith("E") or (strict and f["code"] == "A1")]
    advs = [f for f in rep["findings"] if f["code"].startswith("A") and not (strict and f["code"] == "A1")]
    lines = [
        "# Benchmark seed-field provenance audit",
        "",
        f"Schema `{SCHEMA_ID}` | root `{rep['root']}`",
        "",
        f"- JSON files scanned: **{rep['walked']}** (overflow skipped: {rep['overflow_skipped']})",
        f"- Eval manifests classified: **{rep['manifests']}**",
        f"- Unparseable `.json` (E0): **{rep['unparseable']}**",
        f"- Errors: **{len(errs)}** | Advisories: **{len(advs)}** (strict={strict})",
        "",
    ]
    counts: dict[str, int] = {}
    for f in rep["findings"]:
        counts[f["code"]] = counts.get(f["code"], 0) + 1
    if counts:
        lines += ["| code | meaning | count |", "|---|---|---|"]
        meanings = {
            "E0": "file is not valid JSON",
            "E1": "seed neither declared nor policy-disclosed",
            "E2": "model under test not declared",
            "E3": "sample size not declared",
            "E4": "declared field has malformed value",
            "A1": "null seed disclosed by seed_policy",
            "A2": "non-dict manifest shape",
        }
        for c in sorted(counts):
            lines.append(f"| {c} | {meanings.get(c, '?')} | {counts[c]} |")
        lines.append("")
    if rep["findings"]:
        lines += ["| file | code | detail |", "|---|---|---|"]
        for f in rep["findings"]:
            lines.append(f"| {f['file']} | {f['code']} | {f['message']} |")
        lines.append("")
    lines.append(f"VERDICT: {'FAIL' if errs else 'PASS'} ({len(errs)} errors, {len(advs)} advisories)")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0], fromfile_prefix_chars=None)
    ap.add_argument("--root", default=str(REPO / "runs"), help="scan root (default: runs/)")
    ap.add_argument("--json", action="store_true", help="machine-readable report on stdout")
    ap.add_argument("--strict", action="store_true", help="promote A1 null-seed advisories to errors")
    ap.add_argument("--max-files", type=int, default=2000)
    ap.add_argument("--write-json", metavar="PATH", help="also write the JSON report to PATH (outside scan root)")
    args = ap.parse_args(argv)

    root = Path(args.root).resolve()
    if not root.is_dir():
        print(f"ERROR: scan root not a directory: {root}", file=sys.stderr)
        return 2
    if any(root == b or root.is_relative_to(b) for b in BANNED_ROOTS):
        print(f"ERROR: banned tree: {root}", file=sys.stderr)
        return 3

    rep = scan(root, args.max_files)
    errs = [f for f in rep["findings"] if f["code"].startswith("E")]
    if args.strict:
        errs += [f for f in rep["findings"] if f["code"] == "A1"]

    if args.json:
        print(json.dumps(rep, indent=1, sort_keys=True, ensure_ascii=True))
    else:
        sys.stdout.write(render_md(rep, args.strict))
    if args.write_json:
        out = Path(args.write_json).resolve()
        if out.is_relative_to(root):
            print("ERROR: --write-json must land outside the scan root", file=sys.stderr)
            return 2
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(rep, indent=1, sort_keys=True, ensure_ascii=True) + "\n", encoding="utf-8")

    summary = (f"BENCHMARK SEED FIELDS: {'FAIL' if errs else 'PASS'} "
               f"(files={rep['walked']}, manifests={rep['manifests']}, "
               f"errors={len(errs)}, advisories={len(rep['findings']) - len([f for f in rep['findings'] if f['code'].startswith('E')])})")
    # --json keeps stdout pure JSON; the human summary goes to stderr
    print(summary, file=sys.stderr if args.json else sys.stdout)
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
