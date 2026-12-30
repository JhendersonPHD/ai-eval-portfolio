#!/usr/bin/env python3
"""Recruiter benchmark-card alignment check (Wave 216).

Verifies the four audit-90s cards (index, proof-matrix, recruiter-pack,
eval-reproduction-guide) stay in lockstep: identical collect-count
footnote, identical 3-command snippet in the visible <pre> and in the
Copy-All data-copy-cmd attribute, the live SUMMARY Expect line, and no
L2 air-gap leaks (GlassThorn / RFC1918) inside the card region.
Stdlib only. Exit 0 = aligned, 1 = drift (prints one line per issue).
"""
import argparse, html, json, re, sys
from pathlib import Path

PAGES = ["site/index.html", "site/proof-matrix.html",
         "site/recruiter-pack.html", "site/eval-reproduction-guide.html"]
CARD_RE = re.compile(r'<(?:div|section) id="audit-90s".*?(?=<section|<main|</main>)', re.S)
COUNT_RE = re.compile(r"([\d,]+) in tests/ \+ (\d+) in matcher-bench/tests, measured (\d{4}-\d{2}-\d{2})")
PRE_RE = re.compile(r'<pre[^>]*>(.*?)</pre>', re.S)
COPY_RE = re.compile(r'data-copy-cmd="([^"]+)"')

def card_region(text):
    m = CARD_RE.search(text)
    return m.group(0) if m else ""

def check_page(text):
    issues, card = [], card_region(text)
    if not card:
        return ["no audit-90s card region found"]
    m = COUNT_RE.search(card)
    if not m:
        issues.append("footnote collect-count (N in tests/ + M in tests/, measured DATE) missing")
    pre = PRE_RE.search(card)
    copy = COPY_RE.search(card)
    if not pre or not copy:
        issues.append("visible <pre> or data-copy-cmd missing")
    elif re.sub(r'</pre>', '', re.sub(r'</?code>', '', html.unescape(pre.group(0)) if False else html.unescape(pre.group(1)))).strip() not in (html.unescape(copy.group(1)).strip(), html.unescape(copy.group(1)).splitlines()[0].strip()):
        issues.append("visible <pre> commands != data-copy-cmd commands")
    if "SUMMARY: 3 not-reproducible" not in card or "14 reproduced" not in card:
        issues.append("Expect SUMMARY line (3 not-reproducible / 14 reproduced) missing")
    for leak in ("GlassThorn", "192.168."):
        if leak in card:
            issues.append(f"L2 air-gap leak in card: {leak}")
    return issues, (m.groups() if m else None)

def check_root(root):
    root, results = Path(root), {}
    counts = set()
    for page in PAGES:
        path = root / page
        if not path.exists():
            results[page] = ["file missing"]; continue
        out = check_page(path.read_text(encoding="utf-8"))
        issues = out[0] if isinstance(out, tuple) else out
        if isinstance(out, tuple) and out[1]:
            counts.add(out[1])
        results[page] = issues
    if len(counts) > 1:
        for page in results: results[page].append(f"collect-count footnote differs across cards: {sorted(counts)}")
    return results

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=Path(__file__).resolve().parents[1])
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    results = check_root(args.root)
    ok = all(not v for v in results.values())
    if args.json:
        print(json.dumps({"ok": ok, "pages": results}, indent=1))
    else:
        for page, issues in results.items():
            print(f"{'OK ' if not issues else 'DRIFT'} {page}" + ("" if not issues else ": " + "; ".join(issues)))
    return 0 if ok else 1

if __name__ == "__main__":
    sys.exit(main())
