#!/usr/bin/env python3
"""Wave 379 — Expect <-> footnote scope alignment for the 5 benchmark cards.

check_snippet_footnote_alignment.py pins the 498 count and dates.
This pins the rest of the contract: a SUMMARY Expect line must exist,
the Footnote must say the pinned count is a subset (bare collect
counts are larger), scope all counts to tests/ (+ matcher-bench/tests),
and promise "re-run the 3 commands" — and the page's <pre> blocks must
actually carry exactly 3 distinct command lines (deduplicated by
first two tokens, so split single-command <pre> blocks and commented
duplicates still count once). Stdlib only, offline.
Exit 0 = OK, 1 = findings, 2 = usage.
"""
import argparse
import html
import re
import sys
from pathlib import Path

PAGES = ["recruiter-benchmark-card.html", "index.html", "proof-matrix.html",
         "recruiter-pack.html", "eval-reproduction-guide.html"]
SUMMARY_RE = re.compile(r"SUMMARY:\s*(\d+)\s*not-reproducible\s*(?:&middot;|·|\|)\s*(\d+)\s*reproduced")
PRE_RE = re.compile(r"<pre[^>]*>(.*?)</pre>", re.S)
FOOTNOTE_PHRASES = ("pinned offline-check subset", "collects more",
                    "scoped to the tests/ suite", "re-run the 3 commands")


def check_text(name: str, text: str) -> list[str]:
    findings = []
    m = SUMMARY_RE.search(text)
    if not m:
        findings.append(f"{name}:SUMMARY_EXPECT_MISSING")
    elif int(m.group(2)) <= 0:
        findings.append(f"{name}:SUMMARY_NO_REPRODUCED")
    fm = re.search(r"Footnote:(.*?)</p>", text, re.S)
    if not fm:
        findings.append(f"{name}:FOOTNOTE_MISSING")
    else:
        zone = html.unescape(re.sub(r"<[^>]+>", "", fm.group(1)))
        for phrase in FOOTNOTE_PHRASES:
            if phrase not in zone:
                findings.append(f"{name}:FOOTNOTE_SCOPE_MISSING:{phrase}")
    commands = set()
    for pre in PRE_RE.findall(text):
        for line in html.unescape(re.sub(r"<[^>]+>", "", pre)).splitlines():
            parts = line.split()
            if len(parts) >= 2 and parts[0] in ("python3", "pytest"):
                commands.add((parts[0], parts[1]))
    if len(commands) != 3:
        findings.append(f"{name}:COMMAND_LINES_{len(commands)}_NOT_3:{sorted(commands)}".replace("}", "}"))
    return findings


def check_dir(d: Path) -> list[str]:
    findings = []
    for name in PAGES:
        p = d / name
        findings += check_text(name, p.read_text(encoding="utf-8", errors="replace")) if p.is_file() else [f"{name}:PAGE_MISSING"]
    return findings


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=str(Path(__file__).resolve().parents[1] / "site"))
    args = ap.parse_args(argv)
    d = Path(args.dir)
    if not d.is_dir():
        print(f"dir not found: {d.absolute()}", file=sys.stderr)
        return 2
    findings = check_dir(d)
    for f in findings:
        print(f)
    print("CARD_EXPECT_FOOTNOTE_SCOPE_OK" if not findings else "CARD_EXPECT_FOOTNOTE_SCOPE_DRIFT")
    return 0 if not findings else 1


if __name__ == "__main__":
    raise SystemExit(main())
