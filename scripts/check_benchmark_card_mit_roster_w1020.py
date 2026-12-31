#!/usr/bin/env python3
"""MIT proof roster census (Wave 1020).

Distinct from W1012 (re-runs demos, stdlib imports, --json zero-leak) and
W424 (JSON/HTML outline): pins the roster itself. The prose count word
("Eleven ... CLIs", "All eleven") must equal the number of <li> proof
entries; scripts must be distinct; every proof CLI must have a sibling
test_<stem>_*.py under site/oss-tools/ so the quoted demo is covered.
Stdlib only. Exit 0 = aligned, 1 = drift.
"""
import argparse, re, sys
from pathlib import Path

NUMWORDS = {w: i for i, w in enumerate(
    ["zero", "one", "two", "three", "four", "five", "six", "seven",
     "eight", "nine", "ten", "eleven", "twelve", "thirteen", "fourteen",
     "fifteen", "sixteen", "seventeen", "eighteen", "nineteen", "twenty"],
    start=0)}
WORD_RE = re.compile(r"\b(" + "|".join(NUMWORDS) + r")\b", re.I)


def _section(html: str) -> str:
    m = re.search(r'aria-label="MIT OSS tool proof".*?</section>', html, re.S)
    return m.group(0) if m else ""


def _prose_counts(section: str) -> list[int]:
    """Number words in prose outside <li> entries (intro + closing)."""
    prose = re.sub(r"<li>.*?</li>", " ", section, flags=re.S)
    prose = re.sub(r"<[^>]+>", " ", prose)
    # Only count positions: "Eleven MIT-licensed ..." / "All eleven are ..."
    # (avoids "zero-leak", "pass@k" etc. matching the number-word table).
    return [NUMWORDS[m.group(1).lower()]
            for m in re.finditer(r"\b(" + "|".join(NUMWORDS) + r")\s+(?:MIT-licensed|are)\b",
                                 prose, re.I)]

def check(root: Path) -> list[str]:
    issues = []
    html_path = root / "site/recruiter-benchmark-card.html"
    if not html_path.exists():
        return [f"missing {html_path}"]
    section = _section(html_path.read_text())
    if not section:
        return ["MIT OSS tool proof section missing"]
    lis = re.findall(r"<li>(.*?)</li>", section, re.S)
    scripts = []
    for li in lis:
        m = re.search(r"<code>python3\s+(site/oss-tools/\S+?\.py)", li)
        if not m:
            issues.append(f"proof entry without site/oss-tools command: {li[:60]!r}")
        else:
            scripts.append(m.group(1))
    for n in _prose_counts(section):
        if n != len(lis):
            issues.append(f"prose count word {n} != {len(lis)} proof entries")
    if len(set(scripts)) != len(scripts):
        dups = sorted({s for s in scripts if scripts.count(s) > 1})
        issues.append(f"duplicate proof scripts: {dups}")
    for script in scripts:
        stem = Path(script).stem
        if not (root / script).exists():
            issues.append(f"proof script missing: {script}")
        tests = list((root / "site/oss-tools").glob(f"test_{stem}_*.py"))
        if not tests:
            issues.append(f"{stem}: no sibling test_{stem}_*.py")
    return issues


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    args = ap.parse_args(argv)
    issues = check(Path(args.root))
    for issue in issues:
        print("DRIFT", issue)
    print("OK benchmark-card MIT roster" if not issues else f"{len(issues)} drift(s)")
    return 1 if issues else 0


if __name__ == "__main__":
    raise SystemExit(main())
