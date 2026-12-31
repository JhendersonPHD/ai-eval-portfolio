#!/usr/bin/env python3
"""Exec-summary What-before-Evidence ordering (Wave 620). Stdlib only.

W616 pins the Bottom-line lead + a digit. This pins the scan order
under it: every site/*.html exec-summary must lead with
<strong>Bottom line:</strong> (first <p>), then carry <strong>What:</strong>
at or before <strong>Evidence:</strong> (same paragraph counts — two
pages combine them). Distinct from W610 lead-length and W613
scroll-margin. CLI: python3 scripts/check_exec_what_evidence.py
(rc 0 = clean)
"""
import re, sys
from pathlib import Path

LABELS = ("Bottom line:", "What:", "Evidence:")

def audit(root):
    root = Path(root)
    issues = []
    for f in sorted((root / "site").glob("*.html")):
        text = f.read_text(encoding="utf-8")
        m = re.search(r'<section class="exec-summary"[^>]*>(.*?)</section>', text, re.S)
        if not m:
            continue
        paras = re.findall(r"<p[^>]*>(.*?)</p>", m.group(1), re.S)
        if not paras:
            issues.append(f"{f.name}: exec-summary has no <p>"); continue
        if not paras[0].lstrip().startswith("<strong>Bottom line:</strong>"):
            issues.append(f"{f.name}: first exec <p> lacks Bottom line lead")
        pos = {}
        for i, p in enumerate(paras):
            plain = re.sub(r"<[^>]+>", "", p)
            for lab in LABELS:
                if lab in plain and lab not in pos:
                    pos[lab] = i
        for lab in ("What:", "Evidence:"):
            if lab not in pos:
                issues.append(f"{f.name}: exec-summary missing {lab} label")
        if "What:" in pos and "Evidence:" in pos and pos["What:"] > pos["Evidence:"]:
            issues.append(f"{f.name}: Evidence: (para {pos['Evidence:']}) precedes What: (para {pos['What:']})")
    return issues

def main(argv=None):
    root = Path(argv[1]) if argv and len(argv) > 1 else Path(__file__).resolve().parent.parent
    issues = audit(root)
    for i in issues:
        print("DRIFT", i)
    print(f"{len(issues)} issue(s)")
    return 1 if issues else 0

if __name__ == "__main__":
    sys.exit(main(sys.argv))
