#!/usr/bin/env python3
"""Showcase image-alt auditor (pure Python, stdlib HTMLParser only).

Flags, per ``<img>`` in a static page: missing alt, empty alt (unless
decorative — ``aria-hidden="true"``, ``role="presentation"``/``none``,
or a ``data:`` placeholder src whose alt JS sets on open), generic alt
(``image``, ``photo``, ``chart``, ...), filename alt, alt ending in an
image extension, alt over 300 chars (measured live max 288, 2026-12-31),
and strict L2/L3 air-gap leaks (ZWork/Probate/GlassThorn, fleet
codenames, RFC1918 addresses). Distinct from tools/pf_alt_hygiene_cli.py,
which audits catalog JSON rows rather than shipped HTML.

``site/page.html`` is a 76-byte CSS/SVG fixture, never read.

Usage: python3 scripts/check_img_alt.py [FILE ...] [--json] [--max-alt-len 300]
Default: site/*.html (excluding page.html). Exit 0 clean, 1 drift.
"""
import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

DEFAULT_MAX_ALT_LEN = 300
EXCLUDED_NAME = "page.html"
_GENERIC = {"image", "img", "photo", "picture", "graphic", "chart",
            "screenshot", "placeholder", "alt", "diagram", "icon"}
_EXTS = (".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".avif")
_AIRGAP = ("zwork", "probate", "glassthorn", "koopa", "bowser", "mario",
           "luigi", "donkeykong", "kingboo", "windtoad", "firetoad",
           "earthtoad")
_RFC1918 = re.compile(r"\b(?:192\.168|10|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}\b")


def _norm(text):
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


class _ImgParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.imgs = []  # (line, attrs dict)

    def handle_starttag(self, tag, attrs):
        if tag == "img":
            self.imgs.append((self.getpos()[0], dict(attrs)))


def check_text(text, max_alt_len=DEFAULT_MAX_ALT_LEN):
    """Return issue strings (with 1-based line numbers) for HTML text."""
    parser = _ImgParser()
    parser.feed(text)
    parser.close()
    issues = []
    seen_alt = {}  # normalized alt -> first src
    for line, attrs in parser.imgs:
        src = (attrs.get("src") or "").strip()
        label = src[:60] if src else "(no src)"
        if not src:
            issues.append(f"line {line}: <img> missing src")
        if "alt" not in attrs:
            issues.append(f"line {line}: <img> {label} missing alt")
            continue
        alt = (attrs.get("alt") or "").strip()
        decorative = (
            (attrs.get("aria-hidden") or "").lower() == "true"
            or (attrs.get("role") or "").lower() in ("presentation", "none")
            or src.startswith("data:"))
        if not alt:
            if not decorative:
                issues.append(f"line {line}: <img> {label} empty alt")
            continue
        norm = _norm(alt)
        if norm in _GENERIC or norm.startswith(("image ", "img ")):
            issues.append(f"line {line}: <img> {label} generic alt {alt!r}")
        if src and not src.startswith("data:"):
            stem = Path(src.split("?")[0].split("#")[0]).stem
            if norm and norm == _norm(stem):
                issues.append(f"line {line}: <img> {label} filename alt {alt!r}")
        if alt.lower().endswith(_EXTS):
            issues.append(f"line {line}: <img> {label} alt has extension {alt!r}")
        if len(alt) > max_alt_len:
            issues.append(f"line {line}: <img> {label} alt {len(alt)} chars "
                          f"> {max_alt_len}")
        low = alt.lower()
        if any(term in low for term in _AIRGAP) or _RFC1918.search(alt):
            issues.append(f"line {line}: <img> {label} air-gap leak in alt {alt!r}")
        if norm and norm in seen_alt and seen_alt[norm] != src:
            issues.append(f"line {line}: <img> {label} duplicate alt {alt!r}")
        seen_alt.setdefault(norm, src)
    return issues


def check_file(path, max_alt_len=DEFAULT_MAX_ALT_LEN):
    """Return issue strings for one HTML file (empty = clean)."""
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        return [f"unreadable: {exc}"]
    return [f"{path}: {issue}" for issue in check_text(text, max_alt_len)]


def discover(repo):
    return sorted(p for p in (repo / "site").glob("*.html")
                  if p.name != EXCLUDED_NAME)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("files", nargs="*", type=Path,
                    help="HTML files (default: site/*.html)")
    ap.add_argument("--max-alt-len", type=int, default=DEFAULT_MAX_ALT_LEN)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    repo = Path(__file__).resolve().parents[1]
    files = args.files or discover(repo)
    results = {}
    for path in files:
        issues = check_file(path, args.max_alt_len)
        if issues:
            results[str(path)] = issues
    if args.json:
        print(json.dumps(results, indent=2))
    else:
        for name, issues in sorted(results.items()):
            for issue in issues:
                print(f"  {issue}")
        print(f"checked {len(files)} page(s), {len(results)} with issues")
    return 0 if not results else 1


if __name__ == "__main__":
    raise SystemExit(main())
