#!/usr/bin/env python3
"""Benchmark-card command paths (Wave 966).

Distinct from W872 (live SUMMARY/Expect values): the pasted commands must
be runnable as written. Every script path in EXPECTED_COMMANDS resolves
relative to the repo root (command 3's ../build/ is the parent tree), and
commands 1 and 3 answer --help. No full suite run — path + help smoke.
Exit 0 clean, 1 drift.
"""
from __future__ import annotations

import argparse, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COMMANDS = (
    "python3 run_all_benchmarks.py --summary",
    "pytest -q && pytest -q matcher-bench/tests",
    "python3 ../build/preflight_publish_audit.py --dry-run",
)


def check(root: Path = ROOT) -> list[str]:
    issues = []
    for cmd in COMMANDS:
      for sub in cmd.split(" && "):
        parts = sub.split()
        if parts[0] == "python3" and len(parts) > 1:
            script = Path(parts[1])
            resolved = (root / script).resolve() if not script.is_absolute() else script
            if not resolved.is_file():
                issues.append(f"{cmd}: script not found at {resolved}")
            else:
                r = subprocess.run([sys.executable, str(resolved), "--help"],
                                   capture_output=True, text=True, timeout=60)
                if r.returncode != 0:
                    issues.append(f"{cmd}: --help rc={r.returncode}")
        elif parts[0] == "pytest":
            for target in parts[1:]:
                if not target.startswith("-") and not (root / target).is_dir():
                    issues.append(f"{cmd}: pytest target {target} not a directory")
    return issues


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(ROOT))
    args = ap.parse_args(argv)
    issues = check(Path(args.root))
    print("\n".join(issues) if issues else "benchmark-card command paths OK")
    return 0 if not issues else 1


if __name__ == "__main__":
    raise SystemExit(main())
