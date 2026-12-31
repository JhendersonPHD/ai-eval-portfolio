#!/usr/bin/env python3
"""Wave 449: landmark check for the four core showcase pages.

Rules (HTML-AAM / WAI-ARIA landmark regions):
- exactly one <main>, with an id and tabindex="-1" (skip-link target);
- at least one <header> and one <footer>, neither nested inside
  <main>/<article>/<section> (top-level only, so they compute to the
  banner / contentinfo landmarks instead of generic headers);
- header starts before <main>, footer starts after <main>;
- at least one <nav>, every <nav> carries a non-empty aria-label and
  labels are unique case-insensitively (a landmark list must be able
  to tell multiple navigation landmarks apart);
- a skip link <a href="#<main-id>"> appears before <main>.

Stdlib only. Default pages: the four core showcase pages audited in
Wave 447 (index, roofline lab, forensics lab, eval-tier-cards)."""
import argparse
import json
import sys
from html.parser import HTMLParser
from pathlib import Path

DEFAULT_PAGES = [
    "index.html",
    "llm-serving-roofline-lab.html",
    "agent-eval-forensics-lab.html",
    "eval-tier-cards.html",
]
_SCOPING = {"main", "article", "section"}


class _LandmarkParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.stack = []
        self.mains = []          # (attrs, position)
        self.headers = []        # (attrs, position, nested_in_scoping)
        self.footers = []        # (attrs, position, nested_in_scoping)
        self.navs = []           # (attrs, position)
        self.skip_links = []     # hrefs of anchors seen before <main>
        self._seen_main = False

    def handle_starttag(self, tag, attrs):
        pos = self.getpos()
        a = dict(attrs)
        if tag == "main":
            self.mains.append((a, pos))
            self._seen_main = True
        elif tag == "header":
            self.headers.append((a, pos, bool(_SCOPING & set(self.stack))))
        elif tag == "footer":
            self.footers.append((a, pos, bool(_SCOPING & set(self.stack))))
        elif tag == "nav":
            self.navs.append((a, pos))
        elif tag == "a" and not self._seen_main:
            if a.get("href", "").startswith("#"):
                self.skip_links.append(a["href"])
        self.stack.append(tag)

    def handle_endtag(self, tag):
        if tag in self.stack:
            while self.stack and self.stack.pop() != tag:
                pass


def check_page(text):
    """Return a list of landmark issues for one HTML document."""
    parser = _LandmarkParser()
    parser.feed(text)
    issues = []

    if len(parser.mains) != 1:
        issues.append(f"main count is {len(parser.mains)}, expected exactly 1")
    main_id = None
    if parser.mains:
        attrs, _ = parser.mains[0]
        main_id = attrs.get("id")
        if not main_id:
            issues.append("main has no id (skip-link target missing)")
        if attrs.get("tabindex") != "-1":
            issues.append("main lacks tabindex=\"-1\" (skip-link focus target)")
    if main_id and f"#{main_id}" not in parser.skip_links:
        issues.append(f"no skip link to #{main_id} before main")

    if not parser.headers:
        issues.append("no header landmark")
    elif any(nested for _, _, nested in parser.headers):
        issues.append("header nested in main/article/section (not a banner landmark)")
    if not parser.footers:
        issues.append("no footer landmark")
    elif any(nested for _, _, nested in parser.footers):
        issues.append("footer nested in main/article/section (not a contentinfo landmark)")

    if parser.mains and parser.headers and parser.headers[0][1] > parser.mains[0][1]:
        issues.append("header starts after main")
    if parser.mains and parser.footers and parser.footers[0][1] < parser.mains[0][1]:
        issues.append("footer starts before main")

    if not parser.navs:
        issues.append("no nav landmark")
    labels = []
    for attrs, _ in parser.navs:
        label = (attrs.get("aria-label") or "").strip()
        if not label:
            issues.append("nav without aria-label")
        labels.append(label.lower())
    if len(labels) != len(set(labels)):
        issues.append("duplicate nav aria-labels")
    return issues


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=Path(__file__).resolve().parents[1] / "site")
    ap.add_argument("--pages", nargs="*", default=DEFAULT_PAGES)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    root = Path(args.root)
    results = {}
    for name in args.pages:
        f = root / name
        if not f.exists():
            results[name] = [f"missing file: {name}"]
            continue
        issues = check_page(f.read_text(encoding="utf-8", errors="ignore"))
        if issues:
            results[name] = issues
    if args.json:
        print(json.dumps(results, indent=1))
    else:
        for name, issues in results.items():
            print(f"LANDMARK {name}: {issues}")
        print(f"checked {len(args.pages)} page(s), {len(results)} with landmark issues")
    return 0 if not results else 1


if __name__ == "__main__":
    raise SystemExit(main())
