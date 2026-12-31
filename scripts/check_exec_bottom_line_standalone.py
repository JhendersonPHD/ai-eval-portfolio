#!/usr/bin/env python3
"""Bottom-line standalone law (Wave 353).

The <strong>Bottom line:</strong> block must read standalone: no
positional deictics (above / below / this section / next section /
previous section / as shown / as noted / see section). "below the
baseline/threshold/floor/cap" is a numeric comparison, not a deictic,
and is allowed. Distinct from check_exec_bottom_line_length (word
count) and check_exec_first_sentence (first-sentence length).
Stdlib only. Exit 0 = clean, 1 = issues.
"""
import argparse, re, sys
from pathlib import Path

BL_RE = re.compile(r"<strong>Bottom line:</strong>(.*?)</p>", re.S)
DEICTIC_RE = re.compile(
    r"\b(above|below)\b(?!\s+the\s+(?:baseline|threshold|floor|cap))"
    r"|\b(this section|next section|previous section|as shown|as noted|see section)\b",
    re.I)


def bottom_line_deictics(html_text: str) -> list[str]:
    match = BL_RE.search(html_text)
    if not match:
        return []
    text = re.sub(r"<[^>]+>", "", match.group(1))
    return [hit.group(0) for hit in DEICTIC_RE.finditer(text)]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    args = ap.parse_args(argv)
    root = Path(args.root)
    issues = []
    for page in sorted((root / "site").rglob("*.html")):
        hits = bottom_line_deictics(
            page.read_text(encoding="utf-8", errors="ignore"))
        for hit in hits:
            issues.append(f"{page.relative_to(root)}: deictic {hit!r} in Bottom line")
    for issue in issues:
        print(issue)
    print(f"Bottom-line standalone: {'OK' if not issues else f'{len(issues)} issue(s)'}")
    return 0 if not issues else 1


if __name__ == "__main__":
    sys.exit(main())
