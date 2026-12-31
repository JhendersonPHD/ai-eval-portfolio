#!/usr/bin/env python3
"""Wave 377 — Bottom-line clarity for NON-exec case-study pages.

W371 covers class="exec-summary" pages (<=55 words). The two non-exec
labs (case-study-readability-lab, case-study-taxonomy-lab) lead with a
Bottom-line lede carrying corpus metrics, so they get a distinct gate:
- Bottom line must appear in the first 2 <p> elements (lede position,
  after at most a kicker <p>);
- <=120 words (exec cap is 55; lab ledes must cite corpus N/bytes);
- grounded: contains a digit or number word;
- every outermost <table> inside a .tw scroll region (mobile).
Pages without exec-summary and without a Bottom line are out of scope.
Stdlib only, offline. Exit 0 = OK, 1 = findings, 2 = usage.
"""
import argparse
import html
import re
import sys
from pathlib import Path

MAX_BOTTOM_LINE_WORDS = 120
TABLE_RE = re.compile(r"<table\b[^>]*>|</table\s*>", re.I)
TW_BEFORE_RE = re.compile(r'<div[^>]*class="[^"]*(?<![\w-])tw(?![\w-])[^"]*"[^>]*>\s*$')
NUMBER_RE = re.compile(r"\d|\b(one|two|three|four|five|six|seven|eight|nine|ten|zero|hundred|thousand)\b", re.I)


def check_text(name: str, text: str) -> list[str]:
    if 'class="exec-summary"' in text or "Bottom line" not in text:
        return []
    findings = []
    paras = list(re.finditer(r"<p[^>]*>(.*?)</p>", text, re.S))
    lede = next((m for i, m in enumerate(paras) if i < 2 and "Bottom line" in m.group(1)), None)
    if lede is None:
        findings.append(f"{name}:BOTTOM_LINE_NOT_LEDE")
    else:
        body = html.unescape(re.sub(r"<[^>]+>", "", lede.group(1)))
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
    print("NON_EXEC_BOTTOM_LINE_OK" if not findings else "NON_EXEC_BOTTOM_LINE_DRIFT")
    return 0 if not findings else 1


if __name__ == "__main__":
    raise SystemExit(main())
