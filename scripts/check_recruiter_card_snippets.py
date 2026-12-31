#!/usr/bin/env python3
"""Copyability + arithmetic for recruiter-benchmark-card commands (Wave 344).

Distinct from check_recruiter_card_json_parity.py (field equality) and
build_recruiter_benchmark_card_json.py --check (byte identity): this checks
what a recruiter actually pastes — every JSON command is one single line,
starts with python3/pytest, carries no HTML entity or leading prompt, and
appears verbatim (after unescaping) in the HTML card; every Expect line is
non-empty and distinct; and the footnote arithmetic is sane: pinned subset
<= tests_collected, matcher count >= 0. Stdlib only. Exit 0 = clean, 1 = issues.
"""
import argparse, html, json, sys
from pathlib import Path

PAGE = "site/recruiter-benchmark-card.html"
OUT = "site/recruiter-benchmark-card.json"


def check_snippets(html_text: str, data: dict) -> list[str]:
    issues = []
    commands = data.get("commands", [])
    expect = data.get("expect", [])
    if not commands:
        issues.append("no commands in JSON")
    for cmd in commands:
        if "\n" in cmd or "\r" in cmd:
            issues.append(f"command not single-line: {cmd!r}")
        if cmd.startswith("$ ") or cmd.startswith("> "):
            issues.append(f"command has shell prompt: {cmd!r}")
        if "&amp;" in cmd or "&lt;" in cmd or "&gt;" in cmd or "&#" in cmd:
            issues.append(f"command has HTML entity: {cmd!r}")
        if not (cmd.startswith("python3 ") or cmd.startswith("pytest ")):
            issues.append(f"command must start with python3/pytest: {cmd!r}")
        if cmd not in html.unescape(html_text):
            issues.append(f"command not verbatim in HTML: {cmd!r}")
    if len(expect) != len(commands):
        issues.append(f"expect ({len(expect)}) != commands ({len(commands)})")
    for line in expect:
        if not line.strip():
            issues.append("empty expect line")
    if len(set(expect)) != len(expect):
        issues.append("duplicate expect lines")
    footnote = data.get("footnote", {})
    pinned = data.get("pinned_subset", {}).get("passed")
    collected = footnote.get("tests_collected")
    if isinstance(pinned, int) and isinstance(collected, int) and pinned > collected:
        issues.append(f"pinned subset {pinned} exceeds tests_collected {collected}")
    if not isinstance(footnote.get("matcher_bench_collected"), int) or footnote["matcher_bench_collected"] < 0:
        issues.append(f"matcher_bench_collected must be int >= 0: {footnote.get('matcher_bench_collected')!r}")
    return issues


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    args = ap.parse_args(argv)
    root = Path(args.root)
    issues = check_snippets((root / PAGE).read_text(encoding="utf-8"),
                            json.loads((root / OUT).read_text(encoding="utf-8")))
    for issue in issues:
        print(f"{OUT}: {issue}")
    print(f"{OUT}: {'OK' if not issues else f'{len(issues)} issue(s)'}")
    return 0 if not issues else 1


if __name__ == "__main__":
    sys.exit(main())
