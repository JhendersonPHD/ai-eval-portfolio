#!/usr/bin/env python3
"""Pre-push consulting-scrub + zero-leak gate (Wave 1580).

Visible-text scan of every site/*.html (tags stripped, so data-sow=
UI keys and ck-sow-* ids do not count): no "consulting", no "SOW",
no GlassThorn / Glass Thorn, no RFC1918 addresses. Plus structural:
no site/audit*.html files and no href to one. One allowlist: the
phd-grant-eval-crosswalk grant row ("State-grant SOW & deliverable
milestones") — grant context, not consulting copy. Stdlib only.
Exit 0 = clean, 1 = drift (one line per issue).
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
TAG_RE = re.compile(r"<[^>]+>")
SCRIPT_STYLE_RE = re.compile(r"<(script|style)\b.*?</\1>", re.S | re.I)
WORD_RE = re.compile(r"\b(consulting|SOW|GlassThorn|Glass\s+Thorn)\b", re.I)
RFC1918_RE = re.compile(r"\b(?:(?:10|172\.(?:1[6-9]|2\d|3[01]))\.\d+\.\d+\.\d+|192\.168\.\d+\.\d+)\b")
HREF_RE = re.compile(r'href="([^"]*audit[^"]*\.html[^"]*)"', re.I)
ALLOW_SOW = {"phd-grant-eval-crosswalk.html"}


def visible_text(html: str) -> str:
    # Drop script/style bodies first: JS keys (data-sow, sm.sow) and JSON-LD
    # are not visible copy; only rendered text is scrubbed (W1032).
    return TAG_RE.sub(" ", SCRIPT_STYLE_RE.sub(" ", html))


def check(root: Path = SITE) -> list[str]:
    issues: list[str] = []
    for path in sorted(root.rglob("audit*.html")):
        issues.append(f"{path.relative_to(root)}: audit*.html file must not exist")
    for path in sorted(root.rglob("*.html")):
        rel = str(path.relative_to(root))
        html = path.read_text(encoding="utf-8", errors="replace")
        for href in HREF_RE.findall(html):
            if not href.startswith("#"):
                issues.append(f"{rel}: audit link {href!r}")
        text = visible_text(html)
        for m in WORD_RE.finditer(text):
            if m.group(1).upper() == "SOW" and path.name in ALLOW_SOW:
                continue
            issues.append(f"{rel}: visible {m.group(1)!r}")
        for m in RFC1918_RE.finditer(text):
            issues.append(f"{rel}: RFC1918 {m.group(0)}")
    return issues


def main() -> int:
    issues = check()
    if issues:
        for issue in issues:
            print("DRIFT", issue)
        print(f"{len(issues)} issue(s)")
        return 1
    print("OK pre-push scrub: consulting/SOW/GlassThorn/RFC1918/audit*.html clean")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
