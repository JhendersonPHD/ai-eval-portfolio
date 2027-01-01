#!/usr/bin/env python3
"""Heading-outline gate (MIT-licensed, ft7 Wave 428, L3 Portfolio).

Audits heading structure of case-study pages: first heading is the
single h1, levels never skip (h1 -> h3), no empty headings, no
duplicate h2 texts. Stdlib only. Exit 0 pass, 1 fail, 2 usage/IO.
"""
from __future__ import annotations

import argparse
import html as _html
import json
import re
import sys
from pathlib import Path

_HEADING_RE = re.compile(r"<h([1-6])[^>]*>(.*?)</h\1>", re.S | re.I)
_TAG_RE = re.compile(r"<[^>]+>")


def extract_headings(text: str) -> list[dict]:
    out = []
    for level, inner in _HEADING_RE.findall(text):
        out.append({"level": int(level),
                    "text": re.sub(r"\s+", " ", _TAG_RE.sub("", _html.unescape(inner))).strip()})
    return out


def check_page(text: str) -> dict:
    errors: list[str] = []
    headings = extract_headings(text)
    if not headings:
        return {"passes": False, "errors": ["no headings found"], "checks": {"headings": 0}}
    if headings[0]["level"] != 1:
        errors.append(f"first heading is h{headings[0]['level']}, expected h1")
    if sum(1 for h in headings if h["level"] == 1) != 1:
        errors.append("expected exactly one h1")
    for prev, cur in zip(headings, headings[1:]):
        if cur["level"] > prev["level"] + 1:
            errors.append(f"heading level skip: h{prev['level']} -> h{cur['level']} ({cur['text'][:40]})")
    for h in headings:
        if not h["text"]:
            errors.append(f"empty h{h['level']} heading")
    seen: dict[str, int] = {}
    for h in headings:
        if h["level"] == 2:
            seen[h["text"]] = seen.get(h["text"], 0) + 1
    for text_, count in seen.items():
        if count > 1:
            errors.append(f"duplicate h2 heading ({count}x): {text_[:60]}")
    return {"passes": not errors, "errors": errors,
            "checks": {"headings": len(headings),
                       "h1": sum(1 for h in headings if h["level"] == 1)}}


def demo_pages() -> dict:
    """Built-in synthetic page that PASSES the outline law: single h1,
    no level skip, no empties, unique h2 texts. Fixed strings: deterministic."""
    html = ("<!doctype html><html><head><title>Demo</title></head><body>"
            "<h1>Case study: demo outline</h1><h2>Method</h2>"
            "<h3>Data collection</h3><h2>Results</h2>"
            "<h3>Score table</h3></body></html>")
    return {"demo-outline.html": html}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Case-study heading outline gate")
    ap.add_argument("--dir", default="site/case-studies")
    ap.add_argument("--file", action="append", default=[])
    ap.add_argument("--demo", action="store_true",
                    help="check the built-in synthetic page instead of site files")
    ap.add_argument("--as-json", action="store_true")
    args = ap.parse_args(argv)
    if args.demo and (args.file or args.dir != "site/case-studies"):
        print("--demo and --file/--dir are mutually exclusive", file=sys.stderr)
        return 2
    if args.demo:
        results = {name: check_page(text)
                   for name, text in sorted(demo_pages().items())}
    else:
        files = [Path(f) for f in args.file] or sorted(Path(args.dir).glob("*.html"))
        if not files:
            print("error: no case-study files found", file=sys.stderr)
            return 2
        results = {}
        try:
            for f in files:
                results[f.name] = check_page(f.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            print("error: a requested page file could not be read", file=sys.stderr)
            return 2
    ok = all(r["passes"] for r in results.values())
    if args.as_json:
        print(json.dumps({"passes": ok, "files": results}, indent=2, sort_keys=True, allow_nan=False))
    else:
        for name, r in results.items():
            print(("PASS " if r["passes"] else "FAIL ") + name)
            for e in r["errors"]:
                print(f"  - {e}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
