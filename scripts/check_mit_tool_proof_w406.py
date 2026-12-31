#!/usr/bin/env python3
"""ft7 Wave 406 — MIT tool proof stays aligned with the CLIs on disk.

Distinct from W403 (498 footnote), W400 (copy lines visible), W405
(kappa math): the printable recruiter-benchmark-card.html must name
four MIT CLIs with their exact --demo outputs, and each CLI file must
exist, be executable, and carry "MIT-licensed" in its docstring — so
the card's proof line can never drift from the tools it cites.
Stdlib only. Exit 0 = aligned, 1 = drift, 2 = usage.
"""
import argparse
import os
import sys
from pathlib import Path

CARD = "recruiter-benchmark-card.html"
TOOLS = [("judge_kappa_gate.py", "kappa=0.5238"),
         ("retry_latency_budget.py", "p90=4500.0ms"),
         ("pass_at_k_gate.py", "pass@3=0.3542"),
         ("wilson_ci_gate.py", "Wilson CI [0.7149, 0.9166]")]


def check_card(text: str) -> list[str]:
    issues = []
    if "MIT OSS tool proof" not in text:
        issues.append("card has no 'MIT OSS tool proof' section")
    for name, demo_out in TOOLS:
        if name not in text:
            issues.append(f"card does not name {name}")
        if demo_out not in text:
            issues.append(f"card does not cite {name} demo output {demo_out!r}")
    if "MIT-licensed" not in text:
        issues.append("card does not say MIT-licensed")
    return issues


def check_tool(root: Path, name: str) -> list[str]:
    p = root / "site" / "oss-tools" / name
    if not p.is_file():
        return [f"{name} missing"]
    issues = []
    if not os.access(p, os.X_OK):
        issues.append(f"{name} not executable")
    if "MIT-licensed" not in p.read_text(encoding="utf-8").splitlines()[1]:
        issues.append(f"{name} docstring lacks MIT-licensed")
    return issues


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    args = ap.parse_args(argv)
    root = Path(args.root)
    if not root.is_dir():
        print(f"no such root: {root}", file=sys.stderr)
        return 2
    rc = 0
    card = root / "site" / CARD
    issues = check_card(card.read_text(encoding="utf-8")) if card.is_file() else ["card missing"]
    print(("OK  " if not issues else "DRIFT ") + f"site/{CARD}")
    for i in issues:
        print(f"  - {i}")
    rc = rc or bool(issues)
    for name, _ in TOOLS:
        issues = check_tool(root, name)
        print(("OK  " if not issues else "DRIFT ") + f"site/oss-tools/{name}")
        for i in issues:
            print(f"  - {i}")
        rc = rc or bool(issues)
    return rc


if __name__ == "__main__":
    sys.exit(main())
