#!/usr/bin/env python3
"""ft7 Wave 388 — preflight publish audit (readability gate).

The recruiter benchmark cards name `preflight_publish_audit.py` as the
third command in their Expect order (run_all_benchmarks < pytest -q <
preflight_publish_audit). This makes that command real: it aggregates
the exec-summary / mobile-table gates in-process and fails closed.

Gates:
- check_exec_clarity_tables_w371: Bottom line leads, tables in .tw
- check_table_wrap_region_w387: *-table-wrap/-table-scroll region parity
- check_exec_what_evidence: Bottom line -> What -> Evidence order
- check_long_table_scrollport: long tables get a scrollport, So what
  distinct from Bottom line

Exit 0 = all gates clean, 1 = findings, 2 = usage / missing site dir.
Pure stdlib, offline.
"""
import argparse
import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, HERE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run_gates(root: Path) -> list[str]:
    site = root / "site"
    if not site.is_dir():
        return [f"{site}: missing site dir"]
    findings = []
    w371 = _load("check_exec_clarity_tables_w371")
    for f in w371.check_dir(site):
        findings.append(f"exec_clarity: {f}")
    w387 = _load("check_table_wrap_region_w387")
    for f in w387.check_dir(site):
        findings.append(f"table_wrap_region: {f}")
    we = _load("check_exec_what_evidence")
    for f in we.audit(root):
        findings.append(f"what_evidence: {f}")
    lt = _load("check_long_table_scrollport")
    for page in sorted(site.rglob("*.html")):
        for issue in lt.check_page(page.read_text(encoding="utf-8", errors="ignore")):
            findings.append(f"long_table_scrollport: {page.relative_to(site)}: {issue}")
    return findings


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=str(HERE.parent))
    args = ap.parse_args(argv)
    root = Path(args.root)
    if not root.is_dir():
        print(f"no such root: {root}", file=sys.stderr)
        return 2
    findings = run_gates(root)
    for f in findings:
        print(f)
    print("PREFLIGHT AUDIT: OK" if not findings else f"PREFLIGHT AUDIT: {len(findings)} finding(s)")
    return 0 if not findings else 1


if __name__ == "__main__":
    sys.exit(main())
