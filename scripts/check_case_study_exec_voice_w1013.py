#!/usr/bin/env python3
"""Case-study + walkthrough exec-summary voice guard (Wave 1013, extended W1016).

Distinct from W1008 (digit in first sentence), W951 (paragraph
budgets) and W948 (label order): locks the *voice* of the 15-second
summary on the 6 case studies and 7 walkthrough pages — no
consulting/SOW jargon, no first-person pronouns, and no links into
the retired site/audit*.html family. Stdlib only. Exit 0 = clean, 1 = drift.
"""
import argparse, re, sys
from pathlib import Path

JARGON = ["leverage", "synergy", "synergies", "stakeholder", "stakeholders",
          "deliverable", "deliverables", "roadmap", "engagement", "consulting",
          "paradigm", "disrupt", "disruptive", "best-in-class", "world-class",
          "cutting-edge", "game-changer", "unlock", "empower", "synergistic"]
FIRST_PERSON = ["i", "we", "our", "my", "us", "me"]


def exec_section(html: str) -> str | None:
    m = re.search(r'<section class="exec-summary".*?</section>', html, re.S)
    return m.group(0) if m else None


def check_file(path: Path) -> list[str]:
    html = path.read_text()
    seg = exec_section(html)
    if seg is None:
        return [f"{path.name}: no <section class=\"exec-summary\">"]
    issues = []
    text = re.sub(r"<[^>]+>", " ", seg)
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


def check(root: Path) -> list[str]:
    files = sorted((root / "site/case-studies").glob("*.html"))
    files += sorted((root / "site").glob("*walkthrough*.html"))
    if not files:
        return ["no case studies or walkthroughs found"]
    issues = []
    for f in files:
        issues += check_file(f)
    return issues


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    args = ap.parse_args(argv)
    issues = check(Path(args.root))
    for issue in issues:
        print("DRIFT", issue)
    print("OK case-study exec voice" if not issues else f"{len(issues)} drift(s)")
    return 1 if issues else 0


if __name__ == "__main__":
    raise SystemExit(main())
