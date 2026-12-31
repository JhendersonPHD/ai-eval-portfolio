#!/usr/bin/env python3
"""ft7 Wave 400 — every Copy-button line is visible in a <pre>.

Distinct from W607 (Expect==Footnote pinned) and W393 (collect
X+Y==Z): a data-copy-cmd line the reader cannot see in any <pre>
on the page is a copy-paste surprise — the button copies a command
the page never printed. Every line of every data-copy-cmd must
appear, whitespace-normalized, in the page's visible <pre> text.
Stdlib only. Exit 0 = OK, 1 = drift, 2 = usage.
"""
import argparse
import html
import re
import sys
from pathlib import Path

PAGES = ["recruiter-benchmark-card.html", "index.html", "proof-matrix.html",
         "recruiter-pack.html", "eval-reproduction-guide.html"]
PRE_RE = re.compile(r"<pre[^>]*>(.*?)</pre>", re.S)
COPY_RE = re.compile(r'data-copy-cmd="([^"]+)"')


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", text))).strip()


def check_page(text: str) -> list[str]:
    pre_text = " ".join(_norm(p) for p in PRE_RE.findall(text))
    issues = []
    if not PRE_RE.search(text):
        issues.append("no visible <pre> snippet")
    copies = COPY_RE.findall(text)
    if not copies:
        issues.append("no data-copy-cmd")
    for copy in copies:
        for line in html.unescape(copy).splitlines():
            line = re.sub(r"\s+", " ", line).strip()
            if line and line not in pre_text:
                issues.append(f"copy line not visible in any <pre>: {line}")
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
