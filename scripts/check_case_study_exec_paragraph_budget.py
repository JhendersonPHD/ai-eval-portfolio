#!/usr/bin/env python3
"""W951: case-study exec-summary paragraph budget.

Distinct from W948 (6-part structure + Bottom-line <=40) and W945
(lead <=120 + table wraps): every exec-summary <p> on all 6 case
studies must stay <=30 words (current max 25) so no single part
becomes a wall of text, the whole exec section must stay <=120
words, and the Next paragraph must carry a tappable link.
Stdlib only. Exit 0 = clean, 1 = over budget.
"""
import argparse, html, re, sys
from pathlib import Path

CASE_STUDIES = sorted(
    p.name for p in (Path(__file__).resolve().parent.parent / "site" / "case-studies").glob("*.html")
)
MAX_PARAGRAPH_WORDS = 30
MAX_EXEC_WORDS = 120
EXEC_RE = re.compile(r'<section[^>]*class="[^"]*exec-summary[^"]*"[^>]*>(.*?)</section>', re.S)
PARA_RE = re.compile(r"<p[^>]*>(.*?)</p>", re.S)


def _words(fragment):
    text = html.unescape(re.sub(r"<[^>]+>", " ", fragment))
    return len(text.split())


def check_page(text):
    """Return issue list for one case-study page."""
    m = EXEC_RE.search(text)
    if not m:
        return ["no exec-summary section"]
    issues = []
    total = 0
    for para in PARA_RE.findall(m.group(1)):
        n = _words(para)
        total += n
        label = html.unescape(re.sub(r"<[^>]+>", "", para)).strip().split(":", 1)[0]
        if n > MAX_PARAGRAPH_WORDS:
            issues.append(f"{label or 'paragraph'}: {n} words > {MAX_PARAGRAPH_WORDS}")
        if label.strip().lower().startswith("next") and not re.search(r'<a\s+href=', para):
            issues.append("Next paragraph has no link")
    if total > MAX_EXEC_WORDS:
        issues.append(f"exec total {total} words > {MAX_EXEC_WORDS}")
    return issues


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    args = ap.parse_args(argv)
    root = Path(args.root) / "site" / "case-studies"
    rc = 0
    for name in CASE_STUDIES:
        p = root / name
        issues = check_page(p.read_text(encoding="utf-8")) if p.is_file() else ["page missing"]
        print(("OK  " if not issues else "OVER ") + f"site/case-studies/{name}" + ("" if not issues else ": " + "; ".join(issues)))
        rc = rc or bool(issues)
    return rc


if __name__ == "__main__":
    sys.exit(main())
