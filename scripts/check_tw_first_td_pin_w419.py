#!/usr/bin/env python3
"""ft7 Wave 419 — first <td> column pins on mobile, like <th scope="row">.

Measured 2026-12-31: 177 of 201 first-body-row tables use <td> (not
<th>) in the first column, so the W404 `.tw tbody th` sticky-left rule
left their identity column scrolling away at <=640px. The fix pins
`.tw tbody td:first-child` with the same opaque background + divider.
Guard: no first <td> anywhere carries an input/button (pinning an
interactive cell would trap the thumb). Stdlib only.
Exit 0 = aligned, 1 = drift, 2 = usage.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MOBILE = re.compile(r"@media \(max-width:640px\)\{(.*?)\n\}", re.S)


def check_css(css: str) -> list[str]:
    issues = []
    m = MOBILE.search(css)
    if not m:
        return ["no @media (max-width:640px) block in style.css"]
    block = m.group(1)
    if ".tw tbody td:first-child{position:sticky;left:0" not in block:
        issues.append("mobile block lacks .tw tbody td:first-child sticky-left pin")
    if ".tw tbody th{position:sticky;left:0" not in block:
        issues.append("mobile block lost the .tw tbody th sticky-left pin")
    return issues


def check_first_cells(root: Path) -> list[str]:
    issues = []
    for page in sorted((root / "site").rglob("*.html")):
        text = page.read_text(encoding="utf-8", errors="replace")
        for body in re.findall(r"<tbody>(.*?)</tbody>", text, re.S):
            for row in re.findall(r"<tr[^>]*>(.*?)</tr>", body, re.S):
                first = re.match(r"\s*<td\b[^>]*>(.*?)</td>", row, re.S)
                if first and ("<input" in first.group(1) or "<button" in first.group(1)):
                    issues.append(f"{page.relative_to(root / 'site')}: interactive first <td>")
    return issues


def main(argv=None) -> int:
    css = ROOT / "site" / "style.css"
    if not css.is_file():
        print("missing site/style.css", file=sys.stderr)
        return 2
    issues = check_css(css.read_text(encoding="utf-8")) + check_first_cells(ROOT)
    print(("OK  " if not issues else "DRIFT ") + "site/style.css + first-<td> scan")
    for i in issues:
        print(f"  - {i}")
    return 1 if issues else 0


if __name__ == "__main__":
    sys.exit(main())
