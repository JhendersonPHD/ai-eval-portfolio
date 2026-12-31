#!/usr/bin/env python3
"""ft7 Wave 394 — exec-summary Bottom-line digit lead.

Distinct from W371 (exec clarity tables) and W960 (exec lead number):
every audit-90s page's <section class="exec-summary"> must open with a
`Bottom line:` lead, carry a digit within its first 30 words (grounded,
not recalled), stay <=250 words, and open with no cliche. Stdlib only.
Exit 0 = OK, 1 = drift, 2 = usage.
"""
import argparse
import html
import re
import sys
from pathlib import Path

PAGES = ["recruiter-benchmark-card.html", "index.html", "proof-matrix.html",
         "recruiter-pack.html", "eval-reproduction-guide.html"]
EXEC_RE = re.compile(r'<section class="exec-summary"[^>]*>(.*?)</section>', re.S)
CLICHES = ("excited", "passionate", "cutting-edge", "leverage", "thrilled", "game-changer")


def _plain(fragment: str) -> str:
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", fragment))).strip()


def check_page(text: str) -> list[str]:
    m = EXEC_RE.search(text)
    if not m:
        return ["no <section class=exec-summary>"]
    plain = _plain(m.group(1))
    words = plain.split()
    issues = []
    if "Bottom line:" not in plain[:120]:
        issues.append("Bottom line: lead missing in first 120 chars")
    if not any(c.isdigit() for c in " ".join(words[:30])):
        issues.append("no digit in first 30 words of exec-summary")
    if len(words) > 250:
        issues.append(f"exec-summary {len(words)} words > 250")
    first_sentence = plain.split(".")[0].lower()
    for c in CLICHES:
        if c in first_sentence:
            issues.append(f"cliche opener: {c!r}")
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
    for name in PAGES:
        p = root / "site" / name
        issues = check_page(p.read_text(encoding="utf-8")) if p.is_file() else ["page missing"]
        print(("OK  " if not issues else "DRIFT ") + f"site/{name}")
        for i in issues:
            print(f"  - {i}")
        rc = rc or bool(issues)
    return rc


if __name__ == "__main__":
    sys.exit(main())
