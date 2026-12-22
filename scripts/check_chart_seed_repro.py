#!/usr/bin/env python3
"""check_chart_seed_repro.py — synthetic fixed-seed benchmark outputs must
match the recorded chart JSON figures within tolerance, across portfolio
case studies.

WHY THIS EXISTS
---------------
`check_benchmark_seed_repro.py` (wave 137) answers "does every registered
benchmark reproduce at its recorded seed?" for the 16-benchmark registry.
`check_chart_data_consistency.py` (wave 139) answers "does every published
chart plot the number its source JSON carries?" statically. Neither answers
the question a chart actually raises: *are the figures in the recorded chart
JSON themselves reproducible from the study's fixed seed / committed fixture
data?* A backed chart whose source artifact drifted would still pass both
neighbors — this gate closes that link in the chain.

THE CONTRACT
------------
Every `data-cs-chart` SVG under `site/` that declares a `data-cs-source`
(a BACKED chart) is checked against four laws:

  L1 SOURCE      — the cited artifact exists and parses as JSON.
  L2 POINTERS    — every `data-cs-source-pointers` entry resolves to a
                   numeric leaf of the recorded artifact.
  L3 SEED        — the artifact declares its determinism: an integer seed
                   (pinned), a `seed_policy` with a null seed
                   (unseeded-deterministic, e.g. deterministic-input-replay),
                   or an `input` fixture path that exists on disk
                   (data-seeded). None of the three is SEED_UNDECLARED.
  L4 REPRO       — the run directory is registered in CHART_REPRO and the
                   registered reproduction runs OFFLINE into a scratch copy:
                     rc-mode    — the registered command re-derives the
                                  artifacts and compares them itself
                                  (pass_at_k_confidence_svg.py --check:
                                  sha256 of every artifact, exact);
                     rundir-mode— the run directory is copied to scratch and
                                  the harness re-run there; every pointer
                                  leaf of the fresh results.json is compared
                                  against the recorded one under the
                                  TOLERANCE LAW.

Charts that declare `data-cs-chart` but no source are ADVISORIES
(chart_source_unverified_seed), mirroring wave 139's ratchet: the gap stays
visible without failing the run.

TOLERANCE LAW (same as check_benchmark_seed_repro.py)
-----------------------------------------------------
Numeric leaves compare equal when

    |a - b| <= max(abs_tol, rel_tol * max(|a|, |b|))

with both tolerances defaulting to 0.0, i.e. EXACT by default: a deterministic
input replay must reproduce bit-for-bit, and a non-zero tolerance is a
disclosed loosening (`--abs-tol` / `--rel-tol`), never a default. Booleans are
NOT numbers; NaN never compares equal to itself.

OFFLINE BY CONSTRUCTION
-----------------------
stdlib only, no network, no GPU, no model download, no credentials. Harnesses
run as subprocesses with `PYTHONDONTWRITEBYTECODE=1` and write only into a
temporary directory, so the committed tree is never mutated.

EXIT CODES
----------
    0  every backed chart reproduced and every seed declared
    1  at least one violation
    2  usage error
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO = Path(__file__).resolve().parent.parent
SITE = REPO / "site"

SCHEMA = "l3-portfolio/chart-seed-repro/v1"
HARNESS_TIMEOUT_S = 300


def _load_sibling(module_name: str, filename: str) -> Any:
    """Load a sibling checker by path (house pattern: unique importlib spec,
    never sys.path binding)."""
    spec = importlib.util.spec_from_file_location(
        module_name, REPO / "scripts" / filename)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load sibling {filename}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CDC = _load_sibling("chart_data_consistency_sibling",
                    "check_chart_data_consistency.py")
CHART_RE = CDC.CHART_RE
ATTR_RE = CDC.ATTR_RE

# Finding codes. Stable strings: CI logs and lane reports cite them.
CHART_SOURCE_MISSING = "CHART_SOURCE_MISSING"
CHART_SOURCE_UNREADABLE = "CHART_SOURCE_UNREADABLE"
POINTERS_MISSING = "POINTERS_MISSING"
POINTER_NOT_FOUND = "POINTER_NOT_FOUND"
POINTER_NOT_NUMERIC = "POINTER_NOT_NUMERIC"
SEED_UNDECLARED = "SEED_UNDECLARED"
SEED_INPUT_MISSING = "SEED_INPUT_MISSING"
REPRO_UNREGISTERED = "REPRO_UNREGISTERED"
REPRO_HARNESS_ERROR = "REPRO_HARNESS_ERROR"
REPRO_NO_FRESH = "REPRO_NO_FRESH"
CHART_NUMERAL_DRIFT = "CHART_NUMERAL_DRIFT"
CHART_NUMERALS_REPRODUCED = "CHART_NUMERALS_REPRODUCED"
CHART_SOURCE_UNVERIFIED_SEED = "chart_source_unverified_seed"

# How each backed chart's source artifact is re-derived. Keyed by the run
# directory name (the parent directory of the cited results.json).
#   rc-mode    — cmd re-derives AND compares its own artifacts (sha-exact);
#                rc 0 reproduced, rc 1 drift, anything else harness error.
#   rundir-mode— copy the run directory to scratch, re-run the harness there,
#                compare pointer leaves fresh-vs-recorded under tolerance.
CHART_REPRO: Dict[str, Dict[str, Any]] = {
    "pass-at-k-confidence": {
        "mode": "rc",
        "cmd": ["tools/pass_at_k_confidence_svg.py", "--check",
                "runs/pass-at-k-confidence"],
    },
    "moe-kv-slo-eval": {
        "mode": "rundir",
        "script": "moe_kv_slo_profiler.py",
    },
}


# --------------------------------------------------------------------------
# Tolerance law (identical to check_benchmark_seed_repro.py)
# --------------------------------------------------------------------------

def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def numbers_close(a: float, b: float, abs_tol: float, rel_tol: float) -> bool:
    if math.isnan(a) or math.isnan(b):
        return False
    if math.isinf(a) or math.isinf(b):
        return a == b
    return abs(a - b) <= max(abs_tol, rel_tol * max(abs(a), abs(b)))


# --------------------------------------------------------------------------
# Chart discovery
# --------------------------------------------------------------------------

def _attrs(tag: str) -> Dict[str, str]:
    return {k: v for k, v in ATTR_RE.findall(tag)}


def _parse_pointers(raw: str) -> List[Tuple[str, str, str]]:
    """'before=/curve/0/mean@%;after=/curve/3/mean@%' -> [(label, pointer,
    unit), ...]. An entry without '=' or '@' keeps an empty label/unit."""
    out: List[Tuple[str, str, str]] = []
    for entry in raw.split(";"):
        entry = entry.strip()
        if not entry:
            continue
        label, _, rest = entry.partition("=")
        pointer, _, unit = rest.partition("@")
        out.append((label.strip(), pointer.strip(), unit.strip()))
    return out


def scan_backed_charts(site: Path) -> List[Dict[str, Any]]:
    """Every data-cs-chart SVG that declares a data-cs-source."""
    out: List[Dict[str, Any]] = []
    for page in sorted(site.rglob("*.html")):
        text = page.read_text(encoding="utf-8")
        for m in CHART_RE.finditer(text):
            attrs = _attrs(m.group(0))
            source = attrs.get("data-cs-source", "").strip()
            if not source:
                continue
            raw_ptrs = attrs.get("data-cs-source-pointers", "").strip()
            out.append({
                "page": str(page.relative_to(site)),
                "source": source,
                "pointers": _parse_pointers(raw_ptrs),
                "pointers_raw": raw_ptrs,
            })
    return out


def scan_unverified_charts(site: Path) -> List[Dict[str, str]]:
    """Every data-cs-chart SVG with NO data-cs-source (advisories)."""
    out: List[Dict[str, str]] = []
    for page in sorted(site.rglob("*.html")):
        text = page.read_text(encoding="utf-8")
        for m in CHART_RE.finditer(text):
            attrs = _attrs(m.group(0))
            if not attrs.get("data-cs-source", "").strip():
                out.append({"page": str(page.relative_to(site))})
    return out


def resolve_pointer(doc: Any, pointer: str) -> Any:
    """RFC6901-style pointer over dicts/lists; raises KeyError/IndexError."""
    cur = doc
    for part in pointer.strip("/").split("/"):
        if part == "":
            continue
        cur = cur[int(part)] if isinstance(cur, list) else cur[part]
    return cur


# --------------------------------------------------------------------------
# L3 — seed law
# --------------------------------------------------------------------------

def seed_kind(artifact: Any, repo: Path) -> Tuple[str, str]:
    """(kind, disclosure). pinned | unseeded-deterministic | data-seeded |
    undeclared | input-missing."""
    if not isinstance(artifact, dict):
        return "undeclared", ""
    seed = artifact.get("seed")
    if isinstance(seed, int) and not isinstance(seed, bool):
        return "pinned", f"seed={seed}"
    policy = artifact.get("seed_policy")
    if isinstance(policy, str) and policy.strip():
        return "unseeded-deterministic", f"seed_policy={policy.strip()}"
    inp = artifact.get("input")
    if isinstance(inp, str) and inp.strip():
        if (repo / inp.strip()).exists():
            return "data-seeded", f"input={inp.strip()}"
        return "input-missing", f"input={inp.strip()}"
    return "undeclared", ""


# --------------------------------------------------------------------------
# L4 — reproduction
# --------------------------------------------------------------------------

def _run_subprocess(cmd: List[str], cwd: Path,
                    extra_env: Optional[Dict[str, str]] = None
                    ) -> Tuple[int, str]:
    env = dict(os.environ)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    if extra_env:
        env.update(extra_env)
    proc = subprocess.run(
        cmd, cwd=str(cwd), env=env, capture_output=True, text=True,
        timeout=HARNESS_TIMEOUT_S)
    return proc.returncode, (proc.stderr or proc.stdout or "")[-400:]


def repro_chart(entry: Dict[str, Any], repo: Path,
                registry: Dict[str, Dict[str, Any]],
                abs_tol: float, rel_tol: float) -> Dict[str, Any]:
    """Re-derive one backed chart's source artifact. Returns a result dict
    with status, deltas, and parallel findings/codes lists."""
    source = repo / entry["source"]
    run_name = source.parent.name
    result: Dict[str, Any] = {
        "page": entry["page"], "run": run_name,
        "status": None, "deltas": [], "findings": [], "codes": [],
    }

    def finding(code: str, detail: str) -> None:
        result["findings"].append(detail)
        result["codes"].append(code)

    spec = registry.get(run_name)
    if spec is None:
        result["status"] = REPRO_UNREGISTERED
        finding(REPRO_UNREGISTERED, f"{run_name}: not in CHART_REPRO registry")
        return result

    mode = spec.get("mode")
    if mode == "rc":
        rc, tail = _run_subprocess(
            [sys.executable] + list(spec["cmd"]), repo)
        if rc == 0:
            result["status"] = CHART_NUMERALS_REPRODUCED
            result["deltas"] = ["sha-exact (checker-compared)"]
        elif rc == 1:
            result["status"] = CHART_NUMERAL_DRIFT
            finding(CHART_NUMERAL_DRIFT,
                    f"{run_name}: --check drift, rc=1 {tail.strip()[:200]}")
        else:
            result["status"] = REPRO_HARNESS_ERROR
            finding(REPRO_HARNESS_ERROR,
                    f"{run_name}: rc={rc} {tail.strip()[:200]}")
        return result

    if mode == "rundir":
        script = str(spec["script"])
        run_dir = repo / "runs" / run_name
        if not run_dir.is_dir():
            result["status"] = REPRO_NO_FRESH
            finding(REPRO_NO_FRESH, f"{run_name}: run dir missing")
            return result
        # The harness resolves its input root EAGERLY, at module level, as
        # HERE.parents[3] (the workspace root holding state/reports) with a
        # PORTFOLIO_MAIN_ROOT env override. A flat scratch copy has no
        # parents[3], so the copy lands three filler levels deep and gets a
        # state/reports symlink at the root the harness computes; the env
        # hand-off pins the same root explicitly.
        extra_env: Optional[Dict[str, str]] = None
        try:
            real_root = run_dir.resolve().parents[3]
            extra_env = {"PORTFOLIO_MAIN_ROOT": str(real_root)}
        except IndexError:
            real_root = None
        with tempfile.TemporaryDirectory(prefix="chart-seed-repro-") as tmp:
            scratch_root = Path(tmp)
            scratch_run = scratch_root / "p" / "q" / "r" / run_name
            shutil.copytree(
                run_dir, scratch_run,
                ignore=shutil.ignore_patterns("__pycache__"))
            if real_root is not None:
                reports = scratch_root / "state" / "reports"
                reports.parent.mkdir(parents=True, exist_ok=True)
                try:
                    reports.symlink_to(real_root / "state" / "reports")
                except OSError:
                    pass
            rc, tail = _run_subprocess([sys.executable, script],
                                       scratch_run, extra_env)
            fresh_path = scratch_run / "results.json"
            if rc != 0:
                result["status"] = REPRO_HARNESS_ERROR
                finding(REPRO_HARNESS_ERROR,
                        f"{run_name}: harness rc={rc} {tail.strip()[:200]}")
                return result
            if not fresh_path.exists():
                result["status"] = REPRO_NO_FRESH
                finding(REPRO_NO_FRESH, f"{run_name}: no fresh results.json")
                return result
            fresh = json.loads(fresh_path.read_text(encoding="utf-8"))
        recorded = json.loads(source.read_text(encoding="utf-8"))
        worst = 0.0
        for label, pointer, _unit in entry["pointers"]:
            try:
                a = resolve_pointer(recorded, pointer)
                b = resolve_pointer(fresh, pointer)
            except (KeyError, IndexError, TypeError):
                continue  # L2 already reported the bad pointer
            if _is_number(a) and _is_number(b):
                delta = abs(float(a) - float(b))
                worst = max(worst, delta)
                if not numbers_close(float(a), float(b), abs_tol, rel_tol):
                    finding(CHART_NUMERAL_DRIFT,
                            f"{run_name}: {label} {pointer} recorded={a} "
                            f"fresh={b} |delta|={delta}")
            elif a != b:
                worst = float("inf")
                finding(CHART_NUMERAL_DRIFT,
                        f"{run_name}: {label} {pointer} recorded={a!r} "
                        f"fresh={b!r} (type/number mismatch)")
        if result["findings"]:
            result["status"] = CHART_NUMERAL_DRIFT
        else:
            result["status"] = CHART_NUMERALS_REPRODUCED
            result["deltas"] = [f"max|delta|={worst}"]
        return result

    result["status"] = REPRO_HARNESS_ERROR
    finding(REPRO_HARNESS_ERROR, f"{run_name}: unknown mode {mode!r}")
    return result


# --------------------------------------------------------------------------
# Driver
# --------------------------------------------------------------------------

def run(site: Path, repo: Path, registry: Dict[str, Dict[str, Any]],
        abs_tol: float = 0.0, rel_tol: float = 0.0) -> Dict[str, Any]:
    site = Path(site)
    repo = Path(repo)
    payload: Dict[str, Any] = {
        "schema": SCHEMA,
        "charts": [], "advisories": [], "violations": [],
        "counts": {"charts": 0, "reproduced": 0, "drifted": 0,
                   "advisories": 0, "violations": 0},
    }
    violations = payload["violations"]

    def violation(page: str, code: str, detail: str) -> None:
        violations.append({"page": page, "code": code, "detail": detail})

    for entry in scan_backed_charts(site):
        payload["counts"]["charts"] += 1
        page, source_rel = entry["page"], entry["source"]
        source = repo / source_rel
        if not source.exists():
            violation(page, CHART_SOURCE_MISSING, source_rel)
            payload["charts"].append({**entry, "status": CHART_SOURCE_MISSING,
                                      "seed": "", "seed_disclosure": "",
                                      "deltas": [], "findings": []})
            continue
        try:
            artifact = json.loads(source.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            violation(page, CHART_SOURCE_UNREADABLE, f"{source_rel}: {exc}")
            payload["charts"].append({**entry, "status": CHART_SOURCE_UNREADABLE,
                                      "seed": "", "seed_disclosure": "",
                                      "deltas": [], "findings": []})
            continue

        # L2 — pointers resolve to numeric leaves of the RECORDING.
        pointers_ok = True
        if not entry["pointers"]:
            violation(page, POINTERS_MISSING,
                      f"{source_rel}: data-cs-source-pointers empty")
            pointers_ok = False
        for label, pointer, _unit in entry["pointers"]:
            try:
                leaf = resolve_pointer(artifact, pointer)
            except (KeyError, IndexError, TypeError):
                violation(page, POINTER_NOT_FOUND,
                          f"{source_rel}{pointer} ({label})")
                pointers_ok = False
                continue
            if not _is_number(leaf):
                violation(page, POINTER_NOT_NUMERIC,
                          f"{source_rel}{pointer} ({label}) = {leaf!r}")
                pointers_ok = False

        # L3 — seed law.
        kind, disclosure = seed_kind(artifact, repo)
        if kind == "undeclared":
            violation(page, SEED_UNDECLARED,
                      f"{source_rel}: no seed, no seed_policy, no input")
        elif kind == "input-missing":
            violation(page, SEED_INPUT_MISSING, f"{source_rel}: {disclosure}")

        # L4 — reproduction.
        repro = repro_chart(entry, repo, registry, abs_tol, rel_tol)
        for code, f in zip(repro.get("codes", []), repro["findings"]):
            violation(page, code, f)

        status = repro["status"]
        if status == CHART_NUMERALS_REPRODUCED:
            payload["counts"]["reproduced"] += 1
        elif status is not None:
            payload["counts"]["drifted"] += 1
        payload["charts"].append({
            "page": page, "source": source_rel, "run": repro["run"],
            "status": status, "seed": kind, "seed_disclosure": disclosure,
            "pointers": len(entry["pointers"]), "pointers_ok": pointers_ok,
            "deltas": repro["deltas"], "findings": repro["findings"],
            "codes": repro.get("codes", []),
        })

    for adv in scan_unverified_charts(site):
        payload["advisories"].append(adv)
    payload["counts"]["advisories"] = len(payload["advisories"])
    payload["counts"]["violations"] = len(violations)
    return payload


def _print_text(payload: Dict[str, Any]) -> None:
    for c in payload["charts"]:
        print(f"{c['page']} -> runs/{c.get('run', '?')}: "
              f"seed={c.get('seed', '?')}"
              f"({c.get('seed_disclosure', '')}) "
              f"repro={c.get('status')} "
              f"pointers={c.get('pointers', 0)}")
        for d in c.get("deltas", []):
            print(f"  delta: {d}")
        for f in c.get("findings", []):
            print(f"  finding: {f}")
    for v in payload["violations"]:
        print(f"VIOLATION {v['page']}: {v['code']} — {v['detail']}")
    counts = payload["counts"]
    print(f"charts={counts['charts']} reproduced={counts['reproduced']} "
          f"drifted={counts['drifted']} "
          f"advisories={counts['advisories']} "
          f"({CHART_SOURCE_UNVERIFIED_SEED}: no data-cs-source, ratchet pin) "
          f"violations={counts['violations']}")


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="Synthetic fixed-seed benchmark outputs vs recorded "
                    "chart JSON figures, within tolerance.")
    ap.add_argument("--site", default=str(SITE),
                    help="site directory to scan (default: repo site/)")
    ap.add_argument("--repo", default=str(REPO),
                    help="repo root resolving source paths (default: auto)")
    ap.add_argument("--registry", default=None,
                    help="JSON file replacing CHART_REPRO "
                         "{run: {mode, script|cmd}}")
    ap.add_argument("--abs-tol", type=float, default=0.0,
                    help="absolute tolerance (default 0 = exact)")
    ap.add_argument("--rel-tol", type=float, default=0.0,
                    help="relative tolerance (default 0 = exact)")
    ap.add_argument("--json", action="store_true", help="print the payload")
    args = ap.parse_args(argv)

    repo = Path(args.repo)
    registry = CHART_REPRO
    if args.registry:
        try:
            registry = json.loads(Path(args.registry).read_text(
                encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            print(f"check_chart_seed_repro: bad registry: {exc}",
                  file=sys.stderr)
            return 2

    payload = run(Path(args.site), repo, registry,
                  abs_tol=args.abs_tol, rel_tol=args.rel_tol)
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        _print_text(payload)
    return 1 if payload["violations"] else 0


if __name__ == "__main__":
    raise SystemExit(main())