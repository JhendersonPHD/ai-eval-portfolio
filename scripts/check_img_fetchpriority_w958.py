#!/usr/bin/env python3
"""W958: fetchpriority discipline (Core Web Vitals / LCP).

Distinct from check_img_lazy_cls.py (lazy presence + w/h), W100
(below-fold lazy + async decode) and W113 (value legality + aspect
truth): priority. At most one fetchpriority="high" per page — two
highs split the priority budget and neither wins — and a high image
must not be lazy (high priority + deferred load is a contradiction).
First images are mostly below-fold charts here, so no first-eager
law. Stdlib only. Exit 0 = disciplined, 1 = drift.
"""
import argparse, re, sys
from pathlib import Path

IMG_RE = re.compile(r"<img\b[^>]*>", re.S)


def check_page(text):
    """Return issue list for one page's fetchpriority discipline."""
    tags = IMG_RE.findall(text)
    highs = [i for i, tag in enumerate(tags) if 'fetchpriority="high"' in tag]
    issues = []
    if len(highs) > 1:
        issues.append(f"{len(highs)} fetchpriority=high images (max 1): indices {highs}")
    for i in highs:
        if 'loading="lazy"' in tags[i]:
            issues.append(f"img #{i} is fetchpriority=high and loading=lazy")
    return issues


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    args = ap.parse_args(argv)
    root = Path(args.root) / "site"
    rc = 0
    for p in sorted(root.rglob("*.html")):
        issues = check_page(p.read_text(encoding="utf-8", errors="ignore"))
        if issues:
            print("DRIFT " + str(p.relative_to(root)) + ": " + "; ".join(issues))
            rc = 1
    print("checked", len(list(root.rglob("*.html"))), "pages")
    return rc


if __name__ == "__main__":
    sys.exit(main())
