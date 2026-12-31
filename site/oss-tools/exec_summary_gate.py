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
LEAKS = ("Gla\u0073sThorn", "192.168.", "10.0.", "172.16.", "consulting", "SOW")
_FILLER = ("TODO", "Lorem ipsum", "just ", "simply ", "obviously ")
_NUM_RE = re.compile(r"\d+(?:[.,]\d+)?\s*(?:tok/s|GiB|MiB|%|ms|s\b|nodes?|streams?)?")
_UNSAFE = re.compile(r"[\x00-\x1f\x7f-\x9f]+")
_WS = re.compile(r"\s+")


def _safe_label(value: str) -> str:
    """Collapse a filename or HTML excerpt to one printable line (CWE-117).

    The verdict stream is read line-oriented (``PASS <name>``, ``  - <detail>``),
    so a newline smuggled in the --file name or in the audited page could forge
    a verdict line a human or a CI grep would trust. C0/C1 controls and Unicode
    whitespace (CR, VT/FF, NEL, LINE SEPARATOR) collapse to single spaces; every
    other character, printable non-ASCII included, passes through so legitimate
    page names stay legible and greppable.
    """
    return _WS.sub(" ", _UNSAFE.sub(" ", value)).strip() or "?"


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
            errors.append(f".tw wrapper missing tabindex/aria-label: "
                          f"{_safe_label(w[:80])}")
    if len(re.findall(r"<h1\b", text, re.I)) != 1:
        errors.append("expected exactly one h1")
    return {"passes": not errors, "errors": errors,
            "checks": {"tables": tables, "wrappers": len(wrappers),
                       "summary_chars": len(summary)}}


def _read_page(path: Path) -> str:
    """Read a page without echoing its path or the OS error text (CWE-209)."""
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        raise ValueError("a requested page file could not be read") from None


class _ArgParser(argparse.ArgumentParser):
    """ArgumentParser whose errors never quote an argv token (CWE-209)."""

    def error(self, message: str):
        self.print_usage(sys.stderr)
        print(f"{self.prog}: error: invalid command line (argument value withheld)",
              file=sys.stderr)
        raise SystemExit(2)


def demo_pages() -> dict:
    """One built-in synthetic case-study page that PASSES every law above.
    Fixed strings only — no clock, no RNG, no disk: byte-deterministic and
    zero-leak (the whole point of --demo: reviewers run it without our site/).
    """
    summary = ("Evaluated 12 judge pairs across 3 model families; "
               "kappa 0.71, 240 runs, zero regressions.")
    html = (
        "<!doctype html><html><head><title>Demo</title></head><body>\n"
        "<h1>Case study: demo judge drift</h1>\n"
        f'<p data-cite="{summary}">{summary}</p>\n'
        f'<pre class="cite-pre">{summary}</pre>\n'
        '<div class="tw" tabindex="0" aria-label="Scrollable data table: demo">\n'
        "<table><tr><th>run</th><th>kappa</th></tr>"
        "<tr><td>1</td><td>0.71</td></tr></table>\n"
        "</div></body></html>")
    return {"demo-case-study.html": html}


def main(argv=None) -> int:
    ap = _ArgParser(description="Case-study exec-summary gate")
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
                results[_safe_label(f.name)] = check_page(_read_page(f))
        except ValueError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
    ok = all(r["passes"] for r in results.values())
    if args.as_json:
        print(json.dumps({"passes": ok, "files": results}, indent=2,
                         sort_keys=True, allow_nan=False))
    else:
        for name, r in results.items():
            print(("PASS " if r["passes"] else "FAIL ") + name)
            for e in r["errors"]:
                print(f"  - {e}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
