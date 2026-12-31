#!/usr/bin/env python3
"""ft7 Wave 367 — recruiter benchmark card snippet copyability.

Distinct from check_benchmark_card.py (identity), W365 (footnote date
freshness), W311 (arithmetic): a visible <pre> can match the footnote
yet still be uncopyable or partial. Every audit-90s page must have a
data-copy-cmd equal to the canonical 3 commands, and every line of the
first <pre> (tags stripped, entities unescaped) must appear in that
copy attr — so what a recruiter sees is a prefix of what Copy-All
pastes. Pure stdlib, offline. Exit 0 = OK, 1 = findings, 2 = usage.
"""
import argparse
import html
import re
import sys
from pathlib import Path

PAGES = ["index.html", "proof-matrix.html", "recruiter-pack.html",
         "eval-reproduction-guide.html", "recruiter-benchmark-card.html"]
EXPECTED = [
    "python3 run_all_benchmarks.py --summary",
    "pytest -q && pytest -q matcher-bench/tests",
    "python3 ../build/preflight_publish_audit.py --dry-run",
]
CARD_RE = re.compile(r'<(?:div|section) id="audit-90s".*?(?=<section|<main|</main>)', re.S)
PRE_RE = re.compile(r"<pre[^>]*>(.*?)</pre>", re.S)
COPY_RE = re.compile(r'data-copy-cmd="([^"]*)"')


def check_file(path: Path) -> list[str]:
    text = path.read_text(encoding="utf-8", errors="replace")
    findings = []
    m = COPY_RE.search(text)
    if not m:
        findings.append(f"{path.name}:NO_COPY_ATTR")
        copy_lines = []
    else:
        copy_lines = html.unescape(m.group(1)).splitlines()
        if copy_lines != EXPECTED:
            findings.append(f"{path.name}:COPY_ATTR_NOT_CANONICAL:{copy_lines}")
    region = CARD_RE.search(text)
    pre = PRE_RE.search(region.group(0)) if region else PRE_RE.search(text)
    if not pre:
        findings.append(f"{path.name}:NO_PRE")
    else:
        visible = html.unescape(re.sub(r"<[^>]+>", "", pre.group(1))).strip()
        for line in visible.splitlines():
            if line.strip() and line.strip() not in copy_lines:
                findings.append(f"{path.name}:PRE_LINE_NOT_IN_COPY:{line.strip()}")
    return findings


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=str(Path(__file__).resolve().parents[1] / "site"))
    args = ap.parse_args(argv)
    d = Path(args.dir)
    if not d.is_dir():
        print(f"dir not found: {d}", file=sys.stderr)
        return 2
    findings = []
    for name in PAGES:
        p = d / name
        findings += [f"{name}:PAGE_MISSING"] if not p.is_file() else check_file(p)
    for f in findings:
        print(f)
    print("CARD_SNIPPET_COPYABLE" if not findings else "CARD_SNIPPET_DRIFT")
    return 0 if not findings else 1


if __name__ == "__main__":
    raise SystemExit(main())
