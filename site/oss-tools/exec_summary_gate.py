#!/usr/bin/env python3
"""Exec-summary gate (MIT-licensed, ft7 Wave 425, L3 Portfolio).

Audits site/case-studies/*.html executive summaries: the Copy button
(data-cite) and the no-JS fallback (<pre class="cite-pre">) must be
identical, carry at least one numeric metric, stay <= 1100 chars, and
avoid filler/TODOs and L2 air-gap leaks. Also checks every <table> sits
in a .tw scroll wrapper with tabindex + aria-label, and exactly one h1.
Stdlib only. Exit 0 pass, 1 fail, 2 usage/IO.
"""
from __future__ import annotations

import argparse
import html as _html
import json
import re
import sys
from pathlib import Path

MAX_SUMMARY_CHARS = 1100
LEAKS = ("GlassThorn", "192.168.", "10.0.", "172.16.", "consulting", "SOW")
_FILLER = ("TODO", "Lorem ipsum", "just ", "simply ", "obviously ")
_NUM_RE = re.compile(r"\d+(?:[.,]\d+)?\s*(?:tok/s|GiB|MiB|%|ms|s\b|nodes?|streams?)?")


def _text(fragment: str) -> str:
    return re.sub(r"\s+", " ", _html.unescape(fragment)).strip()


def check_page(text: str) -> dict:
    errors: list[str] = []
    cite = re.search(r'data-cite="([^"]*)"', text, re.S)
    pre = re.search(r'<pre class="cite-pre">(.*?)</pre>', text, re.S)
    if not cite:
        errors.append("missing data-cite executive summary")
    if not pre:
        errors.append("missing cite-pre fallback")
    if cite and pre and _text(cite.group(1)) != _text(pre.group(1)):
        errors.append("data-cite and cite-pre executive summaries differ")
    summary = _text(cite.group(1)) if cite else ""
    if summary and len(summary) > MAX_SUMMARY_CHARS:
        errors.append(f"executive summary {len(summary)} chars > {MAX_SUMMARY_CHARS}")
    if summary and not _NUM_RE.search(summary):
        errors.append("executive summary has no numeric metric")
    for filler in _FILLER:
        if filler in summary:
            errors.append(f"filler in executive summary: {filler!r}")
    for leak in LEAKS:
        if leak in summary:
            errors.append(f"air-gap leak in executive summary: {leak}")
    tables = len(re.findall(r"<table\b", text, re.I))
    wrappers = re.findall(r'<div class="tw"[^>]*>', text, re.I)
    if tables != len(wrappers):
        errors.append(f"{tables} tables but {len(wrappers)} .tw wrappers")
    for w in wrappers:
        if 'tabindex="0"' not in w or "aria-label=" not in w:
            errors.append(f".tw wrapper missing tabindex/aria-label: {w[:80]}")
    if len(re.findall(r"<h1\b", text, re.I)) != 1:
        errors.append("expected exactly one h1")
    return {"passes": not errors, "errors": errors,
            "checks": {"tables": tables, "wrappers": len(wrappers),
                       "summary_chars": len(summary)}}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Case-study exec-summary gate")
    ap.add_argument("--dir", default="site/case-studies")
    ap.add_argument("--file", action="append", default=[])
    ap.add_argument("--as-json", action="store_true")
    args = ap.parse_args(argv)
    files = [Path(f) for f in args.file] or sorted(Path(args.dir).glob("*.html"))
    if not files:
        print("error: no case-study files found", file=sys.stderr)
        return 2
    results = {}
    try:
        for f in files:
            results[f.name] = check_page(f.read_text(encoding="utf-8", errors="replace"))
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    ok = all(r["passes"] for r in results.values())
    if args.as_json:
        print(json.dumps({"passes": ok, "files": results}, indent=2, sort_keys=True))
    else:
        for name, r in results.items():
            print(("PASS " if r["passes"] else "FAIL ") + name)
            for e in r["errors"]:
                print(f"  - {e}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
