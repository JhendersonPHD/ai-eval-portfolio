#!/usr/bin/env python3
"""Wave 380 — exactly one non-empty <h1> per site page, and it must be
the first heading. Complements W369 (no level skips): a page can have
a clean outline and still have no h1 or two competing h1s, which
breaks screen-reader navigation and search titles. Headings inside
<script>, <style>, and HTML comments are ignored. Pure stdlib,
offline. Exit 0 = OK, 1 = findings, 2 = usage.
"""
import argparse
import re
import sys
from pathlib import Path

STRIP_RE = re.compile(r"<!--.*?-->|<script\b[^>]*>.*?</script>|<style\b[^>]*>.*?</style>", re.S | re.I)
HEADING_RE = re.compile(r"<h([1-6])\b[^>]*>(.*?)</h\1\s*>", re.S | re.I)


def check_text(name: str, text: str) -> list[str]:
    headings = [(int(m.group(1)), m.group(2)) for m in HEADING_RE.finditer(STRIP_RE.sub("", text))]
    if not headings:
        return [f"{name}:NO_HEADINGS"]
    findings = []
    if headings[0][0] != 1:
        findings.append(f"{name}:FIRST_HEADING_NOT_H1:h{headings[0][0]}")
    h1s = [body for level, body in headings if level == 1]
    if len(h1s) == 0:
        findings.append(f"{name}:NO_H1")
    elif len(h1s) > 1:
        findings.append(f"{name}:MULTIPLE_H1:{len(h1s)}")
    elif not re.sub(r"<[^>]+>", "", h1s[0]).strip():
        findings.append(f"{name}:EMPTY_H1")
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
    print("SINGLE_H1_OK" if not findings else "SINGLE_H1_DRIFT")
    return 0 if not findings else 1


if __name__ == "__main__":
    raise SystemExit(main())
