#!/usr/bin/env python3
"""ft7 Wave 387 — mobile table-scroll region parity.

Every `*-table-wrap` / `*-table-scroll` div in site/ must be keyboard
scrollable and announced: tabindex="0", role="region", aria-label, and
must wrap a <table>. CSS (style.css) already gives these wrappers
overflow-x:auto + focus ring via [class$="-table-wrap"] selectors, but
43 wrappers shipped without role="region" (W387 fix). Pure stdlib.
Exit 0 = OK, 1 = findings, 2 = usage.
"""
import argparse
import re
import sys
from pathlib import Path

WRAP_RE = re.compile(
    r'<div\b[^>]*class="[^"]*(?:-table-wrap|-table-scroll)[^"]*"[^>]*>', re.I
)


def check_text(name: str, text: str) -> list[str]:
    findings = []
    for m in WRAP_RE.finditer(text):
        tag = m.group(0)
        if 'tabindex="0"' not in tag:
            findings.append(f"{name}:NOT_FOCUSABLE:{tag[:80]}")
        if 'role="region"' not in tag:
            findings.append(f"{name}:MISSING_ROLE_REGION:{tag[:80]}")
        if "aria-label" not in tag:
            findings.append(f"{name}:MISSING_ARIA_LABEL:{tag[:80]}")
        # Static wraps contain a <table> nearby; JS-rendered wraps carry
        # an id target the page script fills (empty div in source).
        if "id=" not in tag and "<table" not in text[m.end():m.end() + 3000]:
            findings.append(f"{name}:WRAPS_NO_TABLE:{tag[:80]}")
    return findings


def check_dir(d: Path) -> list[str]:
    findings = []
    for p in sorted(d.rglob("*.html")):
        findings += check_text(p.name, p.read_text(encoding="utf-8", errors="replace"))
    return findings


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=str(Path(__file__).resolve().parents[1] / "site"))
    args = ap.parse_args(argv)
    d = Path(args.dir)
    if not d.is_dir():
        print(f"no such dir: {d}", file=sys.stderr)
        return 2
    findings = check_dir(d)
    for f in findings:
        print(f)
    print(f"TABLE_WRAP_REGION_OK" if not findings else f"{len(findings)} finding(s)")
    return 0 if not findings else 1


if __name__ == "__main__":
    sys.exit(main())
