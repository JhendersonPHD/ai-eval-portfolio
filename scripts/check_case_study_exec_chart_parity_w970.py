#!/usr/bin/env python3
"""Case-study exec chart parity (Wave 970).

Distinct from W964 (Bottom-line/Evidence number parity): every
before/after comparison chart in the #exec section (svg.pb-cmp with
role="img") must be backed by its numbers — at least one number from
its aria-label must appear in the Evidence paragraph, so the chart
cannot drift from the text it illustrates.
Exit 0 clean, 1 drift.
"""
from __future__ import annotations

import argparse, re, sys
from pathlib import Path

NUM_RE = re.compile(r"\d[\d,]*\.\d+|\d[\d,]+")


def _text(fragment: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", fragment)).strip()


def check_page(text: str) -> list[str]:
    m = re.search(r'<h2 id="exec".*?(?=<h2)', text, re.S)
    if not m:
        return ["no #exec section"]
    paras = re.findall(r"<p[^>]*>(.*?)</p>", m.group(0), re.S)
    evidence = next((p for p in paras if _text(p).startswith("Evidence:")), "")
    ev_nums = set(NUM_RE.findall(_text(evidence)))
    issues = []
    for svg in re.findall(r'<svg[^>]*class="pb-cmp"[^>]*>', m.group(0)):
        label = re.search(r'aria-label="([^"]*)"', svg)
        if not label:
            issues.append("pb-cmp chart missing aria-label")
            continue
        chart_nums = set(NUM_RE.findall(label.group(1)))
        if not chart_nums:
            issues.append(f"pb-cmp chart has no number in aria-label: {label.group(1)[:50]}")
        elif chart_nums.isdisjoint(ev_nums):
            issues.append(f"pb-cmp numbers {sorted(chart_nums)} not in Evidence")
    return issues


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    args = ap.parse_args(argv)
    bad = False
    for p in sorted((Path(args.root) / "site" / "case-studies").glob("*.html")):
        issues = check_page(p.read_text(encoding="utf-8", errors="ignore"))
        print(f"{p.name}: {'OK' if not issues else '; '.join(issues)}")
        bad |= bool(issues)
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
