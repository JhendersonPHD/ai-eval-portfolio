#!/usr/bin/env python3
"""ft7 Wave 404 — mobile table scroll: first DATA column pins left.

Distinct from W401 (wrapper opens with <table>), W399 (label order),
W403 (498 footnote): the W404/W559 CSS pinned only `.tw tbody th`
(scope="row") headers. Tables whose first column is a plain <td>
lost row identity on horizontal scroll. This check pins the fix:

(1) style.css carries, inside a max-width:640px media block, a
    `.tw>table>tbody>tr>td:first-child` sticky-left rule with an
    opaque background (scrolled text must not show through);
(2) every `.tw` wrapper on the 5 showcase pages is keyboard-focusable
    (tabindex="0") so the scrollport is reachable without a pointer;
(3) every table inside a `.tw` has a <caption> (screen-reader name
    for the scroll region).
Stdlib only. Exit 0 = OK, 1 = drift, 2 = usage.
"""
import argparse
import re
import sys
from pathlib import Path

PAGES = ["recruiter-benchmark-card.html", "index.html", "proof-matrix.html",
         "recruiter-pack.html", "eval-reproduction-guide.html"]
TW_RE = re.compile(r'<div\b[^>]*class="[^"]*\btw\b[^"]*"[^>]*>', re.S)
TD_PIN_RE = re.compile(
    r"@media[^{]*max-width:\s*640px[^{]*\{[^}]*"
    r"\.tw>table>tbody>tr>td:first-child\{[^}]*position:\s*sticky;[^}]*left:\s*0;[^}]*background:\s*var\(--panel\)",
    re.S)


def check_css(css: str) -> list[str]:
    return [] if TD_PIN_RE.search(css) else [
        "style.css: no max-width:640px sticky-left .tw>table>tbody>tr>td:first-child pin"]


def check_page(text: str) -> list[str]:
    issues = []
    for tag in TW_RE.findall(text):
        if 'tabindex="0"' not in tag:
            issues.append(f".tw wrapper not keyboard-focusable: {tag[:80]!r}")
    for m in re.finditer(r'<div\b[^>]*class="[^"]*\btw\b[^"]*"[^>]*>(.*?)</div>', text, re.S):
        if "<table" in m.group(1) and "<caption" not in m.group(1):
            issues.append(".tw table without <caption>")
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
