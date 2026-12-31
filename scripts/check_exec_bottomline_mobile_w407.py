#!/usr/bin/env python3
"""ft7 Wave 407 — Bottom line stays prominent on phones; scroll regions named.

Distinct from W404 (td pin), W401 (heading first), W399 (label order):
(1) style.css carries, in a max-width:640px media block, a
    `.exec-summary>p:first-of-type` rule at >=16px — the earlier 640px
    block dropped the lead to body size (15.5px);
(2) every exec-summary on the 5 showcase pages opens with a
    <strong>Bottom line:</strong> paragraph (the lead, not a preamble);
(3) every `.tw` wrapper on the 5 pages is a named scroll region
    (role="region" + aria-label) so mobile scrollports are announced.
Stdlib only. Exit 0 = OK, 1 = drift, 2 = usage.
"""
import argparse
import re
import sys
from pathlib import Path

PAGES = ["recruiter-benchmark-card.html", "index.html", "proof-matrix.html",
         "recruiter-pack.html", "eval-reproduction-guide.html"]
EXEC_RE = re.compile(r'<section class="exec-summary"[^>]*>(.*?)</section>', re.S)
TW_RE = re.compile(r'<div\b[^>]*class="[^"]*\btw\b[^"]*"[^>]*>', re.S)
LEAD_RE = re.compile(
    r"@media[^{]*max-width:\s*640px[^{]*\{[^}]*"
    r"\.exec-summary>p:first-of-type\{[^}]*font-size:\s*1[6-9](?:\.\d+)?px",
    re.S)


def check_css(css: str) -> list[str]:
    return [] if LEAD_RE.search(css) else [
        "style.css: no max-width:640px .exec-summary>p:first-of-type rule at >=16px"]


def check_page(text: str) -> list[str]:
    issues = []
    m = EXEC_RE.search(text)
    if not m:
        issues.append("no <section class=exec-summary>")
    else:
        inner = m.group(1).lstrip()
        while inner.startswith("<div"):
            inner = re.sub(r"^<div\b[^>]*>", "", inner, count=1).lstrip()
        if not inner.startswith("<h2"):
            issues.append("exec-summary must open with <h2>")
        first_p = re.search(r"<p[^>]*>(.*?)</p>", inner, re.S)
        if not first_p or "<strong>Bottom line:</strong>" not in first_p.group(1):
            issues.append("exec-summary first paragraph must lead with <strong>Bottom line:</strong>")
    for tag in TW_RE.findall(text):
        if 'role="region"' not in tag or "aria-label=" not in tag:
            issues.append(f".tw wrapper not a named scroll region: {tag[:80]!r}")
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
    css = (root / "site" / "style.css").read_text(encoding="utf-8")
    issues = check_css(css)
    print(("OK  " if not issues else "DRIFT ") + "site/style.css")
    for i in issues:
        print(f"  - {i}")
    rc = rc or bool(issues)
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
