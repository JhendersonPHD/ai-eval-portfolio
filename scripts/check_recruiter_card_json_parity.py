#!/usr/bin/env python3
"""Semantic parity for site/recruiter-benchmark-card.json (Wave 327).

Distinct from build_recruiter_benchmark_card_json.py --check (byte identity):
this compares field-by-field so a drift names the field, and adds invariants
the byte check cannot state: pinned verified date == footnote measured date,
air_gap_leaks empty, exactly one h1 with no heading skips, and
len(commands) == len(expect). Stdlib only. Exit 0 = parity, 1 = drift.
"""
import argparse, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_recruiter_benchmark_card_json import extract  # noqa: E402

PAGE = "site/recruiter-benchmark-card.html"
OUT = "site/recruiter-benchmark-card.json"


def check_parity(html_text: str, data: dict) -> list[str]:
    issues = []
    try:
        fresh = extract(html_text)
    except ValueError as exc:
        return [f"extract failed: {exc}"]
    for key in ("schema_version", "source", "generated_by", "commands",
                "expect", "footnote", "pinned_subset", "audit_90s_pages",
                "heading_outline", "air_gap_leaks"):
        if data.get(key) != fresh.get(key):
            issues.append(f"{key}: JSON {data.get(key)!r} != HTML {fresh.get(key)!r}")
    if len(data.get("commands", [])) != len(data.get("expect", [])):
        issues.append(f"commands ({len(data.get('commands', []))}) != expect "
                      f"({len(data.get('expect', []))}) entries")
    pinned = data.get("pinned_subset", {})
    footnote = data.get("footnote", {})
    if pinned.get("verified_date") != footnote.get("measured_date"):
        issues.append(f"pinned verified_date {pinned.get('verified_date')} != "
                      f"footnote measured_date {footnote.get('measured_date')}")
    if data.get("air_gap_leaks"):
        issues.append(f"air_gap_leaks not empty: {data['air_gap_leaks']}")
    outline = data.get("heading_outline", [])
    if sum(1 for h in outline if h.get("level") == 1) != 1:
        issues.append("heading outline must have exactly one h1")
    levels = [h.get("level", 0) for h in outline]
    for prev, cur in zip(levels, levels[1:]):
        if cur > prev + 1:
            issues.append(f"heading level skip h{prev} -> h{cur}")
    return issues


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    args = ap.parse_args(argv)
    root = Path(args.root)
    issues = check_parity((root / PAGE).read_text(encoding="utf-8"),
                          json.loads((root / OUT).read_text(encoding="utf-8")))
    for issue in issues:
        print(f"{OUT}: {issue}")
    print(f"{OUT}: {'OK' if not issues else f'{len(issues)} issue(s)'}")
    return 0 if not issues else 1


if __name__ == "__main__":
    sys.exit(main())
