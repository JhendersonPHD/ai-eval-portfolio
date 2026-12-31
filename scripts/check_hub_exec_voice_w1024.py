#!/usr/bin/env python3
"""Hub exec-summary voice + mobile table-scroll guard (Wave 1024, ft5).

Distinct from W1013/W1016 (case-studies + walkthroughs): covers the two
hub pages, site/index.html and site/proof-matrix.html, with the same
voice rules (no consulting/SOW jargon, no first-person pronouns, no
retired site/audit*.html links) plus a "Bottom line:" requirement.
"Audit Me" is a brand name, not the pronoun "me", so it is stripped
before the pronoun scan (both hub pages use it). Also pins the two
CSS scroll laws that make every table scroll on mobile: W197
(<=640px global main-table block) and W397 (641-900px
div:has(> table) / section:has(> table) scroll owner). Stdlib only.
Exit 0 = clean, 1 = drift.
"""
import argparse, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_case_study_exec_voice_w1013 import JARGON, FIRST_PERSON, exec_section  # noqa: E402

HUB_PAGES = ("site/index.html", "site/proof-matrix.html")


def check_file(path: Path) -> list[str]:
    html = path.read_text()
    seg = exec_section(html)
    if seg is None:
        return [f"{path.name}: no <section class=\"exec-summary\">"]
    issues = []
    if "Bottom line:" not in seg:
        issues.append(f"{path.name}: exec-summary has no 'Bottom line:'")
    text = re.sub(r"<[^>]+>", " ", seg)
    text = re.sub(r"Audit Me", "Audit", text)  # brand name, not pronoun
    for w in JARGON:
        if re.search(rf"\b{re.escape(w)}\b", text, re.I):
            issues.append(f"{path.name}: consulting/SOW jargon {w!r}")
    for w in FIRST_PERSON:
        if re.search(rf"\b{w}\b", text, re.I):
            issues.append(f"{path.name}: first-person pronoun {w!r}")
    for href in re.findall(r'href="([^"]+)"', seg):
        if re.search(r"(?:^|/)audit[^/]*\.html", href):
            issues.append(f"{path.name}: retired audit link {href}")
    return issues


def check_css(root: Path) -> list[str]:
    css = (root / "site/style.css").read_text()
    issues = []
    if "main table:not(.tw table)" not in css or "max-width:640px" not in css:
        issues.append("style.css: W197 <=640px global main-table scroll rule missing")
    if "min-width:641px) and (max-width:900px" not in css or "div:has(> table)" not in css:
        issues.append("style.css: W397 641-900px div:has(> table) scroll-owner rule missing")
    return issues


def check(root: Path) -> list[str]:
    issues = []
    for rel in HUB_PAGES:
        p = root / rel
        if not p.exists():
            issues.append(f"missing {rel}")
        else:
            issues += check_file(p)
    return issues + check_css(root)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    args = ap.parse_args(argv)
    issues = check(Path(args.root))
    for issue in issues:
        print("DRIFT", issue)
    print("OK hub exec voice + table scroll" if not issues else f"{len(issues)} drift(s)")
    return 1 if issues else 0


if __name__ == "__main__":
    raise SystemExit(main())
