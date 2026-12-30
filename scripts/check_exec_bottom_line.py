#!/usr/bin/env python3
"""Exec-summary Bottom-line lead check (Wave 616). Stdlib only.

Every site/*.html with <section class="exec-summary"> must:
  1. lead with <p><strong>Bottom line:</strong> ... (first <p>),
  2. carry a digit (quantified claim) in the first two paragraphs,
  3. keep the mobile table-scroll contract in site/style.css:
     .tw base has overflow-x:auto + max-width:100%, and the 640px
     block has .tw touch-action:pan-x pan-y.
CLI: python3 scripts/check_exec_bottom_line.py (rc 0 = clean)
"""
import re, sys
from pathlib import Path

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
            issues.append(f"{f.name}: exec-summary has no <p>")
            continue
        if not paras[0].lstrip().startswith("<strong>Bottom line:</strong>"):
            issues.append(f"{f.name}: first exec <p> lacks <strong>Bottom line:</strong> lead")
        plain = re.sub(r"<[^>]+>", "", " ".join(paras[:2]))
        if not re.search(r"\d", plain):
            issues.append(f"{f.name}: first two exec paragraphs carry no digit")
    css = (root / "site" / "style.css").read_text(encoding="utf-8")
    base = re.search(r"^\.tw\{([^}]*)\}", css, re.M)
    if not base or "overflow-x:auto" not in base.group(1) or "max-width:100%" not in base.group(1):
        issues.append("style.css: .tw base lacks overflow-x:auto + max-width:100%")
    blocks = re.findall(r"@media \(max-width:640px\)\{(.*?)\n\}", css, re.S)
    if not any(".tw{max-width:100%;touch-action:pan-x pan-y}" in b for b in blocks):
        issues.append("style.css: 640px block lacks .tw touch-action:pan-x pan-y")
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
