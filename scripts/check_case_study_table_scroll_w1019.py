#!/usr/bin/env python3
"""Case-study + walkthrough mobile table-scroll coverage (Wave 1019).

Distinct from W1013/W1016 (exec-summary voice) and W342 (the rule
itself): every <table> in site/case-studies/*.html and
site/*walkthrough*.html must be covered by the shared style.css
max-width:720px overflow-x:auto rule — classless tables via
table:not([class]), classed tables via an explicit table.<class>
selector. A classed table missing from the rule overflows on phones.
Stdlib only. Exit 0 = covered, 1 = drift.
"""
import argparse, re, sys
from pathlib import Path


def _covered_classes(css: str) -> set[str]:
    m = re.search(r"@media \(max-width: 720px\)\{(.*?)\n\}", css, re.S)
    if not m:
        return set()
    block = m.group(1)
    covered = set()
    for line in block.splitlines():
        if "overflow-x:auto" in line:
            covered.update(re.findall(r"table\.([A-Za-z0-9_-]+)", line))
    return covered

def check(root: Path) -> list[str]:
    css = (root / "site/style.css").read_text()
    covered = _covered_classes(css)
    if not covered:
        return ["style.css: no max-width:720px overflow-x table rule found"]
    files = sorted((root / "site/case-studies").glob("*.html"))
    files += sorted((root / "site").glob("*walkthrough*.html"))
    issues = []
    for f in files:
        for attrs in re.findall(r"<table([^>]*)>", f.read_text()):
            m = re.search(r'class="([^"]*)"', attrs)
            if not m:
                continue  # classless: covered by table:not([class])
            for cls in m.group(1).split():
                if cls not in covered:
                    issues.append(f"{f.name}: table.{cls} not in mobile overflow-x rule")
    return issues


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    args = ap.parse_args(argv)
    issues = check(Path(args.root))
    for issue in issues:
        print("DRIFT", issue)
    print("OK case-study table scroll" if not issues else f"{len(issues)} drift(s)")
    return 1 if issues else 0


if __name__ == "__main__":
    raise SystemExit(main())
