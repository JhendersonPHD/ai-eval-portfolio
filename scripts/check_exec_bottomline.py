#!/usr/bin/env python3
"""Site-wide exec-summary Bottom-line clarity check (Wave 385).

Every .exec-summary section's first <p> MUST open with
"<strong>Bottom line:</strong>", be <=200 chars (plain text), and carry a
digit — a 30-second reader gets the measured claim, not prose. The six
labels (Bottom line / What / Evidence / Boundary / So what / Next) MUST
appear in order. Stdlib only. Exit 0 = aligned, 1 = drift.
"""
import html
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LABELS = ["Bottom line", "What", "Evidence", "Boundary", "So what", "Next"]
MAX_CHARS = 200


def _strip(s):
    return html.unescape(re.sub(r"<[^>]+>", "", s)).strip()


def issues_for(text, page):
    out = []
    m = re.search(r'<section[^>]*class="[^"]*exec-summary[^"]*"[^>]*>(.*?)</section>',
                  text, re.S)
    if not m:
        return out  # pages without an exec-summary are out of scope
    body = m.group(1)
    p = re.search(r"<p[^>]*>(.*?)</p>", body, re.S)
    if not p:
        return [f"{page}: exec-summary has no lead <p>"]
    lead = _strip(p.group(1))
    if not lead.startswith("Bottom line:"):
        out.append(f"{page}: lead does not open with 'Bottom line:'")
    if len(lead) > MAX_CHARS:
        out.append(f"{page}: Bottom line {len(lead)} chars > {MAX_CHARS}")
    if not re.search(r"\d", lead):
        out.append(f"{page}: Bottom line carries no digit")
    positions = [body.find(f"<strong>{label}:</strong>") for label in LABELS]
    if -1 in positions:
        missing = [l for l, pos in zip(LABELS, positions) if pos < 0]
        out.append(f"{page}: exec-summary missing labels {missing}")
    elif positions != sorted(positions):
        out.append(f"{page}: exec-summary labels out of order")
    return out


def main():
    issues = []
    pages = sorted((ROOT / "site").rglob("*.html"))
    for page in pages:
        issues += issues_for(page.read_text(encoding="utf-8"),
                             page.relative_to(ROOT).as_posix())
    for line in issues:
        print("DRIFT", line)
    print(f"OK {len(pages)} pages checked" if not issues else f"{len(issues)} issue(s)")
    return 1 if issues else 0


if __name__ == "__main__":
    sys.exit(main())
