#!/usr/bin/env python3
"""W317: recruiter benchmark-card Expect order matches command order.

Distinct from W311 arithmetic (numbers add up) and check_benchmark_card
(identity/dates): the Expect line must read in the same order as the
commands it describes — run_all_benchmarks -> SUMMARY, pytest -> N
passed, preflight_publish_audit -> PREFLIGHT AUDIT. A reordered Expect
line silently pairs the wrong result with the wrong command. Stdlib only.
"""
import argparse, html, re, sys
from pathlib import Path

PAGES = ["site/index.html", "site/proof-matrix.html",
         "site/recruiter-pack.html", "site/eval-reproduction-guide.html",
         "site/recruiter-benchmark-card.html"]
PRE_RE = re.compile(r"<pre[^>]*>(.*?)</pre>", re.S)
# (command needle, expect needle) in required order
PAIRS = [
    ("run_all_benchmarks.py", "SUMMARY:"),
    ("pytest", "passed (0 failed"),
    ("preflight_publish_audit.py", "PREFLIGHT AUDIT:"),
]


def check_page(text):
    # Commands live in <pre> blocks or data-copy-cmd attributes (HTML-escaped);
    # prose mentions (e.g. "pytest collects more") must not count as the command.
    blocks = PRE_RE.findall(text) + re.findall(r'data-copy-cmd="([^"]*)"', text)
    if not blocks:
        return ["no command block found (pre or data-copy-cmd)"]
    plain = html.unescape("\n".join(blocks))
    issues, last = [], -1
    for cmd, expect in PAIRS:
        ci = plain.find(cmd)
        if ci < 0:
            issues.append(f"command missing: {cmd}")
        elif ci <= last:
            issues.append(f"command out of order: {cmd} must follow previous command")
        else:
            last = ci
    plain = html.unescape(text)
    last = -1
    for cmd, expect in PAIRS:
        ei = plain.find(expect)
        if ei < 0:
            issues.append(f"Expect missing: {expect}")
        elif ei <= last:
            issues.append(f"Expect out of order: {expect} must follow previous Expect")
        else:
            last = ei
    return issues


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    args = ap.parse_args(argv)
    root, bad = Path(args.root), False
    for rel in PAGES:
        path = root / rel
        if not path.is_file():
            print(f"{rel}: MISSING"); bad = True; continue
        issues = check_page(path.read_text(encoding="utf-8"))
        for issue in issues:
            print(f"{rel}: {issue}"); bad = True
        if not issues:
            print(f"{rel}: OK Expect order matches command order")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
