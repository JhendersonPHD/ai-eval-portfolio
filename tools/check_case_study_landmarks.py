#!/usr/bin/env python3
"""Case-study landmark + heading-flow auditor (Wave 608). Stdlib only.

Per page: exactly one <main id="main">, skip-link href="#main" before it,
exactly one <h1> as the first heading, no descending heading skip >1,
every <nav> aria-labelled, <header> + <footer> present, no nested .tw
(single outer scroll wrapper per table, d3c477ab), L2/L3 air-gap.
CLI: python3 tools/check_case_study_landmarks.py [dir]  (rc 0 = clean)
"""
import re, sys
from pathlib import Path

HEADING = re.compile(r"<h([1-6])\b[^>]*>", re.I)
NAV = re.compile(r"<nav\b([^>]*)>", re.I)

def audit(text):
    issues = []
    if len(re.findall(r"<main\b", text, re.I)) != 1:
        issues.append("main-count != 1")
    if not re.search(r'<main[^>]*id="main"', text, re.I):
        issues.append('main id="main" missing')
    m_skip = re.search(r'<a[^>]*class="[^"]*skip-link[^"]*"[^>]*href="#main"', text, re.I)
    m_main = re.search(r"<main\b", text, re.I)
    if not m_skip: issues.append("skip-link href=#main missing")
    elif m_main and m_skip.start() > m_main.start(): issues.append("skip-link after <main>")
    heads = [int(m.group(1)) for m in HEADING.finditer(text)]
    if not heads: issues.append("no headings")
    else:
        if heads[0] != 1: issues.append(f"first heading h{heads[0]} != h1")
        if heads.count(1) != 1: issues.append(f"h1 count {heads.count(1)} != 1")
        for a, b in zip(heads, heads[1:]):
            if b > a + 1: issues.append(f"heading skip h{a} -> h{b}")
    for m in NAV.finditer(text):
        if "aria-label" not in m.group(1) and "aria-labelledby" not in m.group(1):
            issues.append("nav without aria-label/labelledby")
    if not re.search(r"<header\b", text, re.I): issues.append("header missing")
    if not re.search(r"<footer\b", text, re.I): issues.append("footer missing")
    # nested .tw: depth of div.tw open/close scan
    depth = 0
    for m in re.finditer(r'<div\b[^>]*class="[^"]*\btw\b[^"]*"[^>]*>|</div>', text, re.I):
        if m.group(0).startswith("</"):
            depth = max(0, depth - 1)
        else:
            depth += 1
            if depth > 1: issues.append("nested .tw wrapper"); break
    if "GlassThorn" in text or "192.168." in text: issues.append("air-gap leak")
    return issues

def main(argv=None):
    root = Path(argv[1]) if argv and len(argv) > 1 else Path(__file__).resolve().parent.parent / "site" / "case-studies"
    pages = sorted(root.glob("*.html"))
    rc = 0
    for p in pages:
        issues = audit(p.read_text(encoding="utf-8"))
        print(("OK  " if not issues else "DRIFT ") + p.name + ("" if not issues else ": " + "; ".join(issues)))
        rc = rc or bool(issues)
    return rc

if __name__ == "__main__":
    sys.exit(main(sys.argv))
