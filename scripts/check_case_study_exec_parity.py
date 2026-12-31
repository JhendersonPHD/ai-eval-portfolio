#!/usr/bin/env python3
"""Case-study exec-summary parity (Wave 964).

Distinct from W873 (label order) and W869 (word caps): the headline
claim must be backed, not just asserted.
- First 6 <p> in the #exec section are Bottom line / What / Evidence /
  Boundary / So what / Next, in order.
- Bottom line and Evidence share >=1 measured number (headline backed).
- So what shares no sentence with Bottom line (adds a claim, not an echo).
- Next carries >=1 link.
Exit 0 clean, 1 drift. `--json` prints the report.
"""
from __future__ import annotations

import argparse, json, re, sys
from pathlib import Path

LABELS = ["Bottom line:", "What:", "Evidence:", "Boundary:", "So what:", "Next:"]
NUM_RE = re.compile(r"\d[\d,]*\.\d+|\d[\d,]+")


def _text(fragment: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", fragment)).strip()


def _nums(fragment: str) -> set[str]:
    return set(NUM_RE.findall(_text(fragment)))


def _sentences(fragment: str) -> set[str]:
    txt = re.sub(r"^(Bottom line|What|Evidence|Boundary|So what|Next):\s*", "", _text(fragment))
    return {s.strip().lower() for s in re.split(r"(?<=[.!?])\s+", txt)
            if len(s.strip()) > 20}


def check_page(text: str) -> list[str]:
    m = re.search(r'<h2 id="exec".*?(?=<h2)', text, re.S)
    if not m:
        return ["no #exec section"]
    paras = re.findall(r"<p[^>]*>(.*?)</p>", m.group(0), re.S)
    if len(paras) < 6:
        return [f"exec has {len(paras)} paragraphs, need >=6"]
    issues = []
    for i, label in enumerate(LABELS):
        if not _text(paras[i]).startswith(label):
            issues.append(f"para {i} should start {label!r}, got {_text(paras[i])[:40]!r}")
    if _nums(paras[0]).isdisjoint(_nums(paras[2])):
        issues.append("Bottom line and Evidence share no measured number")
    if _sentences(paras[0]) & _sentences(paras[4]):
        issues.append("So what repeats a Bottom line sentence")
    if "<a " not in paras[5]:
        issues.append("Next paragraph has no link")
    return issues


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    pages = sorted((Path(args.root) / "site" / "case-studies").glob("*.html"))
    report = {p.name: check_page(p.read_text(encoding="utf-8", errors="ignore"))
              for p in pages}
    if args.json:
        print(json.dumps(report, indent=1))
    else:
        for name, issues in report.items():
            print(f"{name}: {'OK' if not issues else '; '.join(issues)}")
    return 0 if all(not v for v in report.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
