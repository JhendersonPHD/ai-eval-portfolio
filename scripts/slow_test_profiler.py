#!/usr/bin/env python3
"""Rank slowest local test files from pytest junit XML.

Aggregates <testcase time="..."> by file (``file`` attribute, falling back
to the dotted ``classname`` mapped to a .py path), summing durations and
tracking each file's slowest single test. Multiple XML files are merged.

Usage:
    python3 scripts/slow_test_profiler.py junit.xml [--top N] [--min-time S]
        [--fail-above S] [--json]

Exit 0 normally; 1 when --fail-above is set and any file's total >= it;
2 on unreadable/malformed input.
"""
from __future__ import annotations

import argparse
import json
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class FileStats:
    file: str
    tests: int = 0
    total_time: float = 0.0
    slowest_name: str = ""
    slowest_time: float = 0.0
    slowest_classname: str = ""

    def add(self, name: str, classname: str, duration: float) -> None:
        self.tests += 1
        self.total_time += duration
        if duration > self.slowest_time:
            self.slowest_time = duration
            self.slowest_name = name
            self.slowest_classname = classname

    def to_dict(self) -> dict:
        return {
            "file": self.file,
            "tests": self.tests,
            "total_time": round(self.total_time, 6),
            "mean_time": round(self.total_time / self.tests, 6) if self.tests else 0.0,
            "slowest_name": self.slowest_name,
            "slowest_classname": self.slowest_classname,
            "slowest_time": round(self.slowest_time, 6),
        }


def file_for_testcase(case: ET.Element) -> str | None:
    """Resolve a testcase to a file path, or None if unresolvable."""
    f = case.get("file")
    if f:
        return f
    classname = case.get("classname", "")
    if not classname:
        return None
    # pytest classname is a dotted module path, e.g.
    # "tests.test_foo.TestBar" -> "tests/test_foo.py" (drop trailing class).
    parts = classname.split(".")
    # Drop a trailing non-module segment only if it looks like a class
    # (capitalised) and there is a module part left.
    if len(parts) > 1 and parts[-1][:1].isupper():
        parts = parts[:-1]
    return "/".join(parts) + ".py"


def parse_junit(path: Path) -> dict[str, FileStats]:
    """Parse one junit XML file into per-file stats. Raises ET.ParseError."""
    root = ET.parse(path).getroot()
    suites = [root] if root.tag == "testsuite" else list(root.iter("testsuite"))
    if root.tag not in ("testsuites", "testsuite"):
        suites = list(root.iter("testsuite"))
    stats: dict[str, FileStats] = {}
    for suite in suites:
        for case in suite.iter("testcase"):
            try:
                duration = float(case.get("time", "0") or 0)
            except ValueError:
                duration = 0.0
            fname = file_for_testcase(case)
            if fname is None:
                continue
            stats.setdefault(fname, FileStats(file=fname)).add(
                case.get("name", ""), case.get("classname", ""), duration
            )
    return stats


def profile(paths: list[Path]) -> list[FileStats]:
    """Merge stats across files, ranked by total_time desc, then file asc."""
    merged: dict[str, FileStats] = {}
    for path in paths:
        for fname, st in parse_junit(path).items():
            target = merged.setdefault(fname, FileStats(file=fname))
            target.tests += st.tests
            target.total_time += st.total_time
            if st.slowest_time > target.slowest_time:
                target.slowest_time = st.slowest_time
                target.slowest_name = st.slowest_name
                target.slowest_classname = st.slowest_classname
    return sorted(merged.values(), key=lambda s: (-s.total_time, s.file))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("xml_files", nargs="+", type=Path, help="junit XML file(s)")
    ap.add_argument("--top", type=int, default=None, help="show only top N files")
    ap.add_argument("--min-time", type=float, default=0.0,
                    help="only show files with total_time >= S")
    ap.add_argument("--fail-above", type=float, default=None,
                    help="exit 1 if any file total_time >= S")
    ap.add_argument("--json", action="store_true", help="emit JSON report")
    args = ap.parse_args(argv)

    try:
        ranked = profile(args.xml_files)
    except (OSError, ET.ParseError) as exc:
        print(f"slow_test_profiler: {exc}", file=sys.stderr)
        return 2

    shown = [s for s in ranked if s.total_time >= args.min_time]
    if args.top is not None:
        shown = shown[: max(args.top, 0)]

    if args.json:
        print(json.dumps({
            "files": [s.to_dict() for s in shown],
            "total_files": len(ranked),
            "total_tests": sum(s.tests for s in ranked),
            "total_time": round(sum(s.total_time for s in ranked), 6),
        }, indent=2))
    else:
        for rank, s in enumerate(shown, 1):
            print(f"{rank}. {s.file} tests={s.tests} "
                  f"total={s.total_time:.3f}s mean={s.total_time / s.tests if s.tests else 0:.3f}s "
                  f"slowest={s.slowest_name} ({s.slowest_time:.3f}s)")
        if not shown:
            print("no files match filters")

    if args.fail_above is not None and any(s.total_time >= args.fail_above for s in ranked):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
