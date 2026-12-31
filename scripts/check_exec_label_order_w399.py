#!/usr/bin/env python3
"""ft7 Wave 399 — exec-summary label order + no scroll-override styles.

Distinct from W394 (digit lead), W396 (evidence link / no bare tables),
W398 (pinned parity): (1) every audit-90s exec-summary must present
Bottom line, then What -> Evidence -> Boundary -> So what (Next, if
present, after So what) — clarity is sequence, not just presence;
(2) no scroll wrapper (.tw / *-table-wrap / *-table-scroll) may carry
an inline overflow style that overrides the stylesheet's overflow-x.
Stdlib only. Exit 0 = OK, 1 = drift, 2 = usage.
"""
import argparse
import html
import re
import sys
from pathlib import Path

PAGES = ["recruiter-benchmark-card.html", "index.html", "proof-matrix.html",
         "recruiter-pack.html", "eval-reproduction-guide.html"]
EXEC_RE = re.compile(r'<section class="exec-summary"[^>]*>(.*?)</section>', re.S)
WRAP_RE = re.compile(r'<div\b[^>]*class="[^"]*(?:\btw\b|-table-wrap|-table-scroll)[^"]*"[^>]*>', re.I)
ORDER = ["Bottom line:", "What:", "Evidence:", "Boundary:", "So what:"]


def _plain(fragment: str) -> str:
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", fragment))).strip()


def check_page(text: str) -> list[str]:
    issues = []
    m = EXEC_RE.search(text)
    if not m:
        issues.append("no <section class=exec-summary>")
    else:
        plain = _plain(m.group(1))
        positions = [plain.find(label) for label in ORDER]
        missing = [label for label, pos in zip(ORDER, positions) if pos < 0]
        if missing:
            issues.append(f"exec-summary missing labels: {', '.join(missing)}")
        elif positions != sorted(positions):
            issues.append("exec-summary label order is not Bottom line -> What -> Evidence -> Boundary -> So what")
        if "Next:" in plain and "So what:" in plain and plain.find("Next:") < plain.find("So what:"):
            issues.append("Next: appears before So what:")
    for wrap in WRAP_RE.findall(text):
        if "overflow" in wrap:
            issues.append(f"scroll wrapper overrides overflow inline: {wrap[:80]}")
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
