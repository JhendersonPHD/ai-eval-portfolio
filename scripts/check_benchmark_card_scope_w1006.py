#!/usr/bin/env python3
"""Benchmark-card footnote scope guard (Wave 1006).

Distinct from W1521 (pins the stamped number) and W997 (bare repo-root
collect): the footnote counts `pytest --collect-only -q tests/` ONLY —
bare root collect also sweeps site/oss-tools/* sub-suites (24,656 live
2026-12-31 vs 6,868 scoped). This checker re-runs both scoped collects
live and requires every surface (JSON + 5 HTML pages) to agree.
Stdlib only. Exit 0 = aligned, 1 = drift.
"""
import argparse, json, re, subprocess, sys
from pathlib import Path

PAGES = ["site/index.html", "site/proof-matrix.html", "site/recruiter-pack.html",
         "site/eval-reproduction-guide.html", "site/recruiter-benchmark-card.html"]
COUNT_RE = re.compile(r"([\d,]+) in tests/ \+ (\d+) in matcher-bench/tests, measured (\d{4}-\d{2}-\d{2})")


def live_count(root: Path, target: str) -> int:
    out = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", target],
                         cwd=root, capture_output=True, text=True, timeout=180).stdout
    m = re.search(r"(\d+) tests? collected", out)
    if not m:
        raise ValueError(f"no collect count for {target}: {out[-200:]}")
    return int(m.group(1))


def check(root: Path, live: bool = True) -> list[str]:
    issues = []
    data = json.loads((root / "site/recruiter-benchmark-card.json").read_text())
    fn = data["footnote"]
    if fn["total_collected"] != fn["tests_collected"] + fn["matcher_bench_collected"]:
        issues.append(f"JSON total {fn['total_collected']} != {fn['tests_collected']}+{fn['matcher_bench_collected']}")
    for page in PAGES:
        counts = COUNT_RE.findall((root / page).read_text())
        if not counts:
            issues.append(f"{page}: no dated collect-count footnote")
        elif len(set(counts)) != 1:
            issues.append(f"{page}: collect-count mentions disagree: {counts}")
        elif (int(counts[0][0].replace(",", "")), int(counts[0][1])) != (fn["tests_collected"], fn["matcher_bench_collected"]):
            issues.append(f"{page}: footnote {counts[0]} != JSON {fn['tests_collected']}+{fn['matcher_bench_collected']}")
    if live:
        scoped = live_count(root, "tests/")
        matcher = live_count(root, "matcher-bench/tests")
        if scoped != fn["tests_collected"]:
            issues.append(f"live scoped tests/ collect {scoped} != JSON {fn['tests_collected']}")
        if matcher != fn["matcher_bench_collected"]:
            issues.append(f"live matcher-bench collect {matcher} != JSON {fn['matcher_bench_collected']}")
    return issues


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    ap.add_argument("--no-live", action="store_true", help="skip live pytest collects (HTML<->JSON only)")
    args = ap.parse_args(argv)
    issues = check(Path(args.root), live=not args.no_live)
    for issue in issues:
        print("DRIFT", issue)
    print("OK benchmark-card scope" if not issues else f"{len(issues)} drift(s)")
    return 1 if issues else 0


if __name__ == "__main__":
    raise SystemExit(main())
