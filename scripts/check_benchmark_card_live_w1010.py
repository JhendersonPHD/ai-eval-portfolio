#!/usr/bin/env python3
"""Benchmark-card live truth check (Wave 1010).

Distinct from W1006 (scoped collect vs JSON/HTML) and the W1551 live
expect checker: one pass verifies BOTH live truths the card promises —
scoped `pytest --collect-only -q tests/` + `matcher-bench/tests`
counts equal the JSON footnote, AND the live `run_all_benchmarks.py
--summary` SUMMARY line equals JSON expect[0]. Stdlib only.
Exit 0 = aligned, 1 = drift.
"""
import argparse, json, re, subprocess, sys
from pathlib import Path


def _run(root: Path, argv: list[str], timeout: int = 180) -> str:
    return subprocess.run(argv, cwd=root, capture_output=True, text=True, timeout=timeout).stdout


def check(root: Path) -> list[str]:
    issues = []
    data = json.loads((root / "site/recruiter-benchmark-card.json").read_text())
    fn = data["footnote"]
    out = _run(root, [sys.executable, "-m", "pytest", "--collect-only", "-q", "tests/"])
    m = re.search(r"(\d+) tests? collected", out)
    if not m or int(m.group(1)) != fn["tests_collected"]:
        issues.append(f"live tests/ collect {m.group(1) if m else '?'} != JSON {fn['tests_collected']}")
    out = _run(root, [sys.executable, "-m", "pytest", "--collect-only", "-q", "matcher-bench/tests"])
    m = re.search(r"(\d+) tests? collected", out)
    if not m or int(m.group(1)) != fn["matcher_bench_collected"]:
        issues.append(f"live matcher-bench collect {m.group(1) if m else '?'} != JSON {fn['matcher_bench_collected']}")
    out = _run(root, [sys.executable, "run_all_benchmarks.py", "--summary"])
    m = re.search(r"SUMMARY:.*", out)
    if not m or m.group(0).strip() != data["expect"][0]:
        issues.append(f"live SUMMARY {m.group(0).strip() if m else '?'} != JSON expect[0] {data['expect'][0]}")
    return issues


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    args = ap.parse_args(argv)
    issues = check(Path(args.root))
    for issue in issues:
        print("DRIFT", issue)
    print("OK benchmark-card live" if not issues else f"{len(issues)} drift(s)")
    return 1 if issues else 0


if __name__ == "__main__":
    raise SystemExit(main())
