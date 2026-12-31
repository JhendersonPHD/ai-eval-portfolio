#!/usr/bin/env python3
"""ft7 Wave 410 — the exec-summary Next paragraph is styled as the action.

Distinct from W407 (Bottom-line lead size + named regions), W404
(td pin), W399 (label order): (1) style.css carries an
`.exec-summary p.exec-next` rail rule; (2) every exec-summary on the
5 showcase pages has exactly one <p class="exec-next">, opening with
<strong>Next:</strong> and containing at least one link — the action
is never plain text. Stdlib only. Exit 0 = OK, 1 = drift, 2 = usage.
"""
import argparse
import re
import sys
from pathlib import Path

PAGES = ["recruiter-benchmark-card.html", "index.html", "proof-matrix.html",
         "recruiter-pack.html", "eval-reproduction-guide.html"]
EXEC_RE = re.compile(r'<section class="exec-summary"[^>]*>(.*?)</section>', re.S)


def check_css(css: str) -> list[str]:
    return [] if ".exec-summary p.exec-next{border-left:3px solid var(--accent)" in css else [
        "style.css: no .exec-summary p.exec-next rail rule"]


def check_page(text: str) -> list[str]:
    m = EXEC_RE.search(text)
    if not m:
        return ["no <section class=exec-summary>"]
    inner = m.group(1)
    nxt = re.findall(r'<p class="exec-next"[^>]*>(.*?)</p>', inner, re.S)
    if len(nxt) != 1:
        return [f"expected exactly one p.exec-next, found {len(nxt)}"]
    if not nxt[0].lstrip().startswith("<strong>Next:</strong>"):
        return ["p.exec-next must open with <strong>Next:</strong>"]
    if not re.search(r'<a href="[^"]+"', nxt[0]):
        return ["p.exec-next must contain a link"]
    return []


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
