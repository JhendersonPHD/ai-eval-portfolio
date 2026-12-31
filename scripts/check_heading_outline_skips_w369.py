#!/usr/bin/env python3
"""ft7 Wave 369 — heading-outline skip detector for site/*.html.

Flags a heading level that jumps more than one step deeper than the
previous heading (h1 -> h3, h2 -> h4, ...). Going shallower (h3 -> h1)
is always fine. Headings inside <script>, <style>, and HTML comments
are ignored. Pure stdlib, offline. Exit 0 = no skips, 1 = skips, 2 = usage.
"""
import argparse
import re
import sys
from pathlib import Path

HEADING_RE = re.compile(r"<h([1-6])\b[^>]*>", re.I)
STRIP_RE = re.compile(r"<!--.*?-->|<script\b[^>]*>.*?</script>|<style\b[^>]*>.*?</style>", re.S | re.I)


def heading_levels(text: str) -> list[int]:
    return [int(m.group(1)) for m in HEADING_RE.finditer(STRIP_RE.sub("", text))]


def check_text(name: str, text: str) -> list[str]:
    findings, prev = [], None
    for level in heading_levels(text):
        if prev is not None and level > prev + 1:
            findings.append(f"{name}:HEADING_SKIP:h{prev}->h{level}")
        prev = level
    return findings


def check_dir(d: Path) -> list[str]:
    findings = []
    for p in sorted(d.glob("*.html")):
        findings += check_text(p.name, p.read_text(encoding="utf-8", errors="replace"))
    return findings


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=str(Path(__file__).resolve().parents[1] / "site"))
    args = ap.parse_args(argv)
    d = Path(args.dir)
    if not d.is_dir():
        print(f"dir not found: {d}", file=sys.stderr)
        return 2
    findings = check_dir(d)
    for f in findings:
        print(f)
    print("HEADING_OUTLINE_OK" if not findings else "HEADING_SKIPS_FOUND")
    return 0 if not findings else 1


if __name__ == "__main__":
    raise SystemExit(main())
