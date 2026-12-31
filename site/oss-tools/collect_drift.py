#!/usr/bin/env python3
"""collect-drift — stamped collect-count footnotes are claims, not facts.

Runs a collect command exactly once, parses the trailing
'N tests collected' line, and compares every
'N in tests/ + M in <suite>' footnote in the given docs.

Usage: python3 collect_drift.py --collect-cmd "<pytest --collect-only -q>"
       --docs <file>... [--json]
Exit 0 = all stamped == live, 1 = any drift, 2 = collect unparseable,
collect command unrunnable, or a doc unreadable (message on stderr).
MIT, stdlib only.
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

FOOTNOTE = re.compile(r"(\d[\d,]*)\s+in\s+tests/\s*\+\s*(\d[\d,]*)\s+in\s+([^\s<]+)")
COLLECTED = re.compile(r"(\d[\d,]*)\s+tests?\s+collected")


def parse_count(s):
    return int(s.replace(",", ""))


def run_collect(cmd, timeout=180):
    try:
        r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return None
    matches = COLLECTED.findall(r.stdout + r.stderr)
    return parse_count(matches[-1]) if matches else None


def check_docs(docs, live):
    if isinstance(live, bool) or not isinstance(live, int) or live < 0:
        raise ValueError("live: non-negative int required")
    out = []
    for doc in docs:
        try:
            t = Path(doc).read_text(errors="ignore")
        except OSError as exc:
            raise ValueError(
                f"doc unreadable: {Path(doc).name} ({exc.strerror})") from None
        for m in FOOTNOTE.finditer(t):
            stamped, suite_n, suite = parse_count(m.group(1)), parse_count(m.group(2)), m.group(3)
            out.append({"file": doc, "stamped": stamped, "suite_stamped": suite_n,
                        "suite": suite, "live": live, "drift": stamped != live})
    return out


def demo_rows(live=42):
    """Built-in synthetic drift table: one OK row, one DRIFT row. Fixed
    numbers, no subprocess, no disk — byte-deterministic --demo. The demo
    DELIBERATELY shows drift so reviewers see both verdict branches."""
    return [
        {"file": "demo-report.md", "stamped": 42, "suite_stamped": 7,
         "suite": "demo-suite", "live": live, "drift": False},
        {"file": "demo-changelog.md", "stamped": 41, "suite_stamped": 7,
         "suite": "demo-suite", "live": live, "drift": True},
    ]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--collect-cmd")
    ap.add_argument("--docs", nargs="+")
    ap.add_argument("--demo", action="store_true",
                    help="print the built-in synthetic drift table (no commands run)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    if args.demo:
        if args.collect_cmd or args.docs:
            ap.error("--demo and --collect-cmd/--docs are mutually exclusive")
        live = 42
        rows = demo_rows(live)
    else:
        if not args.collect_cmd or not args.docs:
            ap.error("--collect-cmd and --docs are required (or use --demo)")
        live = run_collect(args.collect_cmd)
        if live is None:
            print("collect output unparseable: no 'N tests collected' line", file=sys.stderr)
            return 2
        try:
            rows = check_docs(args.docs, live)
        except ValueError as exc:
            # W594: fell through with `rows` unbound -> UnboundLocalError
            # traceback + exit 1, contradicting the documented clean rc 2.
            print(f"collect-drift: error: {exc}", file=sys.stderr)
            return 2
    if args.json:
        print(json.dumps({"live": live, "checked": len(rows), "rows": rows},
                         indent=2, allow_nan=False))
    else:
        for r in rows:
            print(f"{r['file']}: stamped {r['stamped']:,} vs live {live:,} "
                  f"({'DRIFT' if r['drift'] else 'OK'}) + {r['suite_stamped']:,} in {r['suite']}")
    if not rows:
        print("NO FOOTNOTES", file=sys.stderr)
        return 2
    return 1 if any(r["drift"] for r in rows) else 0


if __name__ == "__main__":
    sys.exit(main())
