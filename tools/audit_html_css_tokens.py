#!/usr/bin/env python3
"""Wave 453 — defined vs referenced CSS custom properties in HTML.

Read-only stdlib helper. Scans HTML files for the CSS that lives *in*
the page — <style> blocks and style="..." attributes — and reports,
per file:

  defined   --token: value declarations
  referenced var(--token ...) uses (first argument only; nested var()
            in a fallback counts too)
  unused    defined but never referenced in the same file
  undefined referenced but never defined in the same file (fallback
            flagged: var(--x, ...) rescues the value, but the token
            is still missing)

Distinct from tools/check_css_custom_properties.py (external *.css
only, corpus-wide) and scripts/port_css_dead_token_cli.py (per-file
.css + HTML, with fallback-chain and shadowing resolution). This is
the quick inline-style census: no chain/shadow resolution, per file.

Comments are stripped (newlines preserved) and quoted strings blanked
before scanning, so content: "--x" is neither a declaration nor a
reference. Token names are case-sensitive (CSS custom properties are).

Exit 0 clean (no unused, no undefined) / 1 unused or undefined / 2 read error.

  python3 tools/audit_html_css_tokens.py site/index.html ...
  python3 tools/audit_html_css_tokens.py --root site [--json]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

DECL_RE = re.compile(r"(--[A-Za-z0-9_-]+)\s*:")
VAR_RE = re.compile(r"var\(\s*(--[A-Za-z0-9_-]+)")


class _InlineCss(HTMLParser):
    """Collect <style> bodies, style= values, and linked stylesheets."""

    def __init__(self) -> None:
        super().__init__()
        self.css_chunks: list[str] = []
        self.stylesheet_hrefs: list[str] = []
        self._in_style = False
        self._buf: list[str] = []

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if tag == "link" and "stylesheet" in (d.get("rel") or "") and d.get("href"):
            self.stylesheet_hrefs.append(d["href"])
        if tag == "style":
            self._in_style = True
            self._buf = []
        if d.get("style"):
            self.css_chunks.append(d["style"])

    def handle_data(self, data):
        if self._in_style:
            self._buf.append(data)

    def handle_endtag(self, tag):
        if tag == "style" and self._in_style:
            self.css_chunks.append("".join(self._buf))
            self._in_style = False


def _strip_comments(css: str) -> str:
    return re.sub(r"/\*.*?\*/", lambda m: "\n" * m.group(0).count("\n"), css, flags=re.S)


def _blank_strings(css: str) -> str:
    def repl(m) -> str:
        return '"' + "\n" * m.group(0).count("\n") + '"'
    return re.sub(r'"[^"\n]*"|\'[^\'\n]*\'', repl, css)


def audit_css_text(css: str) -> dict:
    """Defined vs referenced custom properties in one CSS text blob."""
    clean = _blank_strings(_strip_comments(css))
    defined = sorted(set(DECL_RE.findall(clean)))
    referenced = sorted(set(VAR_RE.findall(clean)))
    # A var() with a top-level comma has a fallback; approximate with the
    # raw call text (nested parens are rare in inline styles).
    has_fallback = {}
    for m in re.finditer(r"var\(\s*(--[A-Za-z0-9_-]+)\s*(,)?", clean):
        has_fallback.setdefault(m.group(1), False)
        if m.group(2):
            has_fallback[m.group(1)] = True
    return {
        "defined": defined,
        "referenced": referenced,
        "unused": [t for t in defined if t not in referenced],
        "undefined": [
            {"token": t, "has_fallback": has_fallback.get(t, False)}
            for t in referenced if t not in defined
        ],
    }


def audit_html_text(text: str, base_dir: Path | None = None) -> dict:
    """Audit one HTML document's CSS: inline <style>/style= plus any
    linked local stylesheets (resolved against base_dir)."""
    parser = _InlineCss()
    parser.feed(text)
    chunks = list(parser.css_chunks)
    if base_dir is not None:
        for href in parser.stylesheet_hrefs:
            if "://" in href or href.startswith("//"):
                continue
            sheet = (base_dir / href.split("?", 1)[0]).resolve()
            try:
                chunks.append(sheet.read_text(encoding="utf-8", errors="ignore"))
            except OSError:
                pass
    if not chunks:
        return {"defined": [], "referenced": [], "unused": [], "undefined": []}
    return audit_css_text("\n".join(chunks))


def audit_file(path: Path) -> dict:
    return audit_html_text(
        path.read_text(encoding="utf-8", errors="ignore"), base_dir=path.parent
    )


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("paths", nargs="*")
    ap.add_argument("--root", default=None, help="scan *.html recursively under this dir")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    if args.root:
        root = Path(args.root)
        if not root.is_dir():
            print(f"read error: {root} is not a directory", file=sys.stderr)
            return 2
        pages = sorted(root.rglob("*.html"))
    else:
        pages = [Path(p) for p in args.paths]
    if not pages:
        print("read error: no pages given", file=sys.stderr)
        return 2
    results: dict[str, dict] = {}
    for page in pages:
        if not page.is_file():
            print(f"read error: {page} not a file", file=sys.stderr)
            return 2
        report = audit_file(page)
        if report["unused"] or report["undefined"]:
            results[page.as_posix()] = report
    if args.json:
        print(json.dumps(results, indent=1))
    else:
        for name, report in results.items():
            for token in report["unused"]:
                print(f"{name}: unused token {token} (defined, never referenced)")
            for entry in report["undefined"]:
                print(f"{name}: undefined token {entry['token']} "
                      f"(referenced, never defined"
                      f"{', has fallback' if entry['has_fallback'] else ''})")
        print(f"checked {len(pages)} page(s), {len(results)} with unused/undefined tokens")
    return 0 if not results else 1


if __name__ == "__main__":
    raise SystemExit(main())
