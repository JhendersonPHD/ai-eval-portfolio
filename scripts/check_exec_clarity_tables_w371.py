#!/usr/bin/env python3
"""ft7 Wave 371 — exec-summary clarity + mobile table scroll.

For every page with class="exec-summary":
- the first <p> must be the Bottom line (verdict leads), <=55 words,
  and contain a digit or number word (grounded, not adjectives);
- every outermost <table> must sit inside a .tw scroll wrapper
  (site/style.css: overflow-x:auto, focusable) so wide tables scroll
  on mobile instead of overflowing. Pure stdlib, offline.
Exit 0 = OK, 1 = findings, 2 = usage.
"""
import argparse
import html
import re
import sys
from pathlib import Path

MAX_BOTTOM_LINE_WORDS = 55
TABLE_RE = re.compile(r"<table\b[^>]*>|</table\s*>", re.I)
TW_BEFORE_RE = re.compile(r'<div[^>]*class="[^"]*(?<![\w-])tw(?![\w-])[^"]*"[^>]*>\s*$')
NUMBER_RE = re.compile(r"\d|\b(one|two|three|four|five|six|seven|eight|nine|ten|zero|hundred|thousand)\b", re.I)


def check_text(name: str, text: str) -> list[str]:
    if 'class="exec-summary"' not in text:
        return []
    findings = []
    sec = re.search(r'<section class="exec-summary".*?</section>', text, re.S)
    if not sec:
        return [f"{name}:EXEC_SUMMARY_NO_SECTION"]
    first_p = re.search(r"<p>(.*?)</p>", sec.group(0), re.S)
    if not first_p or "Bottom line" not in first_p.group(1):
        findings.append(f"{name}:BOTTOM_LINE_NOT_FIRST")
    else:
        body = html.unescape(re.sub(r"<[^>]+>", "", first_p.group(1)))
        if len(body.split()) > MAX_BOTTOM_LINE_WORDS:
            findings.append(f"{name}:BOTTOM_LINE_TOO_LONG:{len(body.split())}")
        if not NUMBER_RE.search(body):
            findings.append(f"{name}:BOTTOM_LINE_NO_NUMBER")
    depth = 0
    for m in TABLE_RE.finditer(text):
        if m.group(0).lower().startswith("<table"):
            if depth == 0 and not TW_BEFORE_RE.search(text[max(0, m.start() - 200):m.start()]):
                findings.append(f"{name}:TABLE_NOT_WRAPPED")
            depth += 1
        else:
            depth = max(0, depth - 1)
    return findings


def check_dir(d: Path) -> list[str]:
    findings = []
    for p in sorted(d.glob("*.html")):
        findings += check_text(p.name, p.read_text(encoding="utf-8", errors="replace"))
    return findings


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=str(Path(__file__).resolve().parents[1] / "site"))
    args = ap.parse_args(argv)
    d = Path(args.dir)
    if not d.is_dir():
        print(f"dir not found: {d}", file=sys.stderr)
        return 2
    findings = check_dir(d)
    for f in findings:
        print(f)
    print("EXEC_CLARITY_TABLES_OK" if not findings else "EXEC_CLARITY_TABLES_DRIFT")
    return 0 if not findings else 1


if __name__ == "__main__":
    raise SystemExit(main())
