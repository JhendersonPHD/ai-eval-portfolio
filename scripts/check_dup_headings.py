#!/usr/bin/env python3
"""Duplicate-heading detector for HTML and Markdown (stdlib only).

Duplicate section headings break anchor navigation: GitHub-style slugs
(and hand-written ``id`` attributes) collide, so ``#results`` scrolls to
the first match and the second section is unreachable by link. This
checker flags, per file:

* the same heading text twice (case-insensitive, whitespace-collapsed),
  at any heading level;
* distinct texts that slugify to the same anchor (``Results!`` vs
  ``Results``);
* duplicate explicit ``id`` attributes on HTML headings.

Markdown: ATX headings (``#`` .. ``######``) only; fenced code blocks
(``` / ~~~) are skipped, so example headings in code samples do not
count. HTML: ``<h1>`` .. ``<h6>`` via HTMLParser, nested markup
contributes its text.

Usage: python3 scripts/check_dup_headings.py [--root DIR ...]
        [--json] [--case-sensitive]
Default roots: ``site/`` (``*.html``), ``case-studies/`` and
``docs/`` (``*.md``). Exit 0 clean, 1 duplicates, 2 bad input.
"""
import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

_HEADINGS = {f"h{n}" for n in range(1, 7)}
_MD_HEADING = re.compile(r"^(#{1,6})[ \t]+(\S.*)$")
_FENCE = re.compile(r"^(```+|~~~+)")
_NON_SLUG = re.compile(r"[^\w\s-]", re.UNICODE)


def normalize(text, case_sensitive=False):
    """Collapse whitespace; casefold unless ``case_sensitive``."""
    text = " ".join(text.split())
    return text if case_sensitive else text.casefold()


def slugify(text):
    """GitHub-style anchor slug for a heading text."""
    slug = _NON_SLUG.sub("", text.strip().lower())
    return "-".join(slug.split())


class _HeadingParser(HTMLParser):
    """Collect (level, line, text, id) for every heading, in order."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.headings = []
        self._open = None  # [level, line, [text parts], id]

    def handle_starttag(self, tag, attrs):
        if tag in _HEADINGS and self._open is None:
            self._open = [int(tag[1]), self.getpos()[0], [],
                          dict(attrs).get("id")]

    def handle_data(self, data):
        if self._open is not None:
            self._open[2].append(data)

    def handle_endtag(self, tag):
        if self._open is not None and tag == f"h{self._open[0]}":
            level, line, parts, hid = self._open
            self.headings.append((level, line, "".join(parts), hid))
            self._open = None


def parse_html_headings(text):
    """Return [(level, line, text, id-or-None), ...] for HTML text."""
    parser = _HeadingParser()
    parser.feed(text)
    parser.close()
    return parser.headings


def parse_md_headings(text):
    """Return [(level, line, text, None), ...] for ATX headings.

    Fenced code blocks are skipped; a fence closes only on a fence of
    the same marker character at least as long as the opener.
    """
    headings, fence = [], None
    for lineno, line in enumerate(text.splitlines(), 1):
        m = _FENCE.match(line.strip())
        if m:
            if fence is None:
                fence = m.group(1)
            elif m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence):
                fence = None
            continue
        if fence is None:
            h = _MD_HEADING.match(line)
            if h:
                headings.append((len(h.group(1)), lineno,
                                 h.group(2).strip(), None))
    return headings


def parse_headings(path, text):
    """Dispatch on suffix: .html/.htm -> HTML, .md/.markdown -> MD."""
    if path.suffix.lower() in {".html", ".htm"}:
        return parse_html_headings(text)
    if path.suffix.lower() in {".md", ".markdown"}:
        return parse_md_headings(text)
    raise ValueError(f"unsupported heading file type: {path.suffix}")


def find_duplicates(headings, case_sensitive=False):
    """Return issue strings for duplicate text, slug, or id.

    ``headings`` is a parse_* result. Empty headings are skipped (the
    outline audit owns emptiness). One issue per repeated key, listing
    every occurrence as ``line N``.
    """
    issues = []
    for kind, keyfn in (
        ("text", lambda h: normalize(h[2], case_sensitive)),
        ("slug", lambda h: slugify(h[2])),
        ("id", lambda h: h[3]),
    ):
        seen = {}
        for level, line, text, hid in headings:
            if not text.strip() or (kind == "id" and not hid):
                continue
            key = keyfn((level, line, text, hid))
            if key:
                seen.setdefault(key, []).append(line)
        for key, lines in sorted(seen.items()):
            if len(lines) > 1:
                where = ", ".join(f"line {n}" for n in lines)
                issues.append(f"duplicate {kind} {key!r} at {where}")
    return issues


def check_file(path, case_sensitive=False):
    """Return issue strings for one file (empty list = clean)."""
    text = path.read_text(encoding="utf-8", errors="replace")
    return find_duplicates(parse_headings(path, text), case_sensitive)


def _iter_files(root):
    if root.is_file():
        yield root
    elif root.is_dir():
        for suffix in ("*.html", "*.htm", "*.md", "*.markdown"):
            yield from sorted(root.rglob(suffix))


def check_roots(roots, case_sensitive=False):
    """Return (rows, issues) for every heading file under ``roots``.

    Rows are ``{"file": <repo-relative or absolute path>, "issues": [...]}``
    for files with issues only; issues are ``"<path>: <issue>"`` strings.
    """
    rows, issues = [], []
    for root in roots:
        for path in _iter_files(root):
            file_issues = check_file(path, case_sensitive)
            if file_issues:
                rows.append({"file": str(path), "issues": file_issues})
                issues.extend(f"{path}: {issue}" for issue in file_issues)
    return rows, issues


def _default_roots(repo):
    return [repo / "site", repo / "case-studies", repo / "docs"]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=Path, action="append", default=None,
                    help="file or directory to scan (repeatable; default: "
                         "site/, case-studies/, docs/)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--case-sensitive", action="store_true",
                    help="treat 'Results' and 'results' as distinct")
    args = ap.parse_args(argv)
    repo = Path(__file__).resolve().parents[1]
    roots = args.root or _default_roots(repo)
    for root in roots:
        if not root.exists():
            print(f"error: root not found: {root}", file=sys.stderr)
            return 2
    rows, issues = check_roots(roots, args.case_sensitive)
    if args.json:
        print(json.dumps({"files_with_duplicates": len(rows),
                          "issues": issues, "rows": rows}, indent=2))
    elif issues:
        for issue in issues:
            print(issue)
        print(f"checked {len(roots)} root(s), {len(rows)} file(s) with "
              f"duplicates, {len(issues)} issues")
    else:
        print(f"checked {len(roots)} root(s), 0 duplicate headings")
    return 1 if issues else 0


if __name__ == "__main__":
    raise SystemExit(main())
