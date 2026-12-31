#!/usr/bin/env python3
"""ft7 Wave 398 — exec-summary pinned count == Footnote pinned count.

Distinct from W607 (Expect pinned == Footnote pinned, dates) and
W393 (collect X+Y==Z): the exec-summary's headline number must be
the Footnote's pinned offline-check subset, not a recalled digit
(W394 only proves *a* digit exists), and that pinned number must
be identical across all 5 audit-90s pages. Stdlib only.
Exit 0 = OK, 1 = drift, 2 = usage.
"""
import argparse
import html
import re
import sys
from pathlib import Path

PAGES = ["recruiter-benchmark-card.html", "index.html", "proof-matrix.html",
         "recruiter-pack.html", "eval-reproduction-guide.html"]
EXEC_RE = re.compile(r'<section class="exec-summary"[^>]*>(.*?)</section>', re.S)
FOOT_RE = re.compile(r"Footnote: (\d+) is the pinned offline-check subset")


def _plain(fragment: str) -> str:
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", fragment))).strip()


def check_page(text: str) -> tuple[list[str], str | None]:
    """Return (issues, pinned number or None)."""
    foot = FOOT_RE.search(text)
    if not foot:
        return ["Footnote pinned count missing"], None
    pinned = foot.group(1)
    m = EXEC_RE.search(text)
    if not m:
        return ["no <section class=exec-summary>"], pinned
    plain = _plain(m.group(1))
    if not re.search(rf"(?<![\d,]){re.escape(pinned)}(?![\d,])", plain):
        return [f"exec-summary does not carry Footnote pinned count {pinned}"], pinned
    return [], pinned


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    args = ap.parse_args(argv)
    root = Path(args.root)
    if not root.is_dir():
        print(f"no such root: {root}", file=sys.stderr)
        return 2
    rc, pinned_by_page = 0, {}
    for name in PAGES:
        p = root / "site" / name
        issues, pinned = check_page(p.read_text(encoding="utf-8")) if p.is_file() else (["page missing"], None)
        print(("OK  " if not issues else "DRIFT ") + f"site/{name}")
        for i in issues:
            print(f"  - {i}")
        rc = rc or bool(issues)
        if pinned:
            pinned_by_page[name] = pinned
    if len(set(pinned_by_page.values())) > 1:
        print(f"DRIFT pinned counts differ across pages: {pinned_by_page}")
        rc = 1
    return rc


if __name__ == "__main__":
    sys.exit(main())
