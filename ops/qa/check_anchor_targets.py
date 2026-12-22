#!/usr/bin/env python3
"""check_anchor_targets.py — internal broken-anchor checker (HTML -> MD).

For every local HTML file: find <a href="#frag"> same-document links whose
fragment has NO matching target (an id= attribute on any element, or a legacy
name= attribute such as <a name="x">) in the same file, and report every
missing link with its exact 1-based line number as Markdown.

Laws pinned by ops/qa/test_check_anchor_targets_w342.py:
  * fragment matching is a CASE-SENSITIVE exact match with NO percent-decoding:
    "#Section" does NOT resolve to id="section" (ids are case-sensitive).
  * href="#" (empty fragment) is a top-of-page link — never missing, never
    counted in the link total.
  * only same-document fragments ("#...") are checked; cross-file fragments
    ("other.html#x") are out of scope.
  * targets = id= on ANY element + legacy name= attributes.
  * only <a> elements carry anchors; comments, <script> and <style> contents
    are ignored (html.parser CDATA mode).
  * findings are PER LINK (exact line numbers); duplicate ids both count as
    targets and duplicates are not reported.
Exit codes: 0 clean / 2 missing anchors / 1 CLI misuse or IO error.
NO CLOCK -> byte-deterministic output; --out parity with stdout.
Schema (in --json): l3-portfolio/check-anchor-targets/v1
"""
from __future__ import annotations

import argparse
import json
import sys
from html.parser import HTMLParser
from pathlib import Path

SCHEMA = "l3-portfolio/check-anchor-targets/v1"


class _AnchorParser(HTMLParser):
    """Collect same-document anchor links (with line numbers) + targets."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.targets: set[str] = set()
        self.links: list[tuple[int, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        seen: dict[str, str | None] = {}
        for key, value in attrs:
            if key not in seen:
                seen[key] = value
        for attr in ("id", "name"):
            value = seen.get(attr)
            if value is not None:
                self.targets.add(value)
        if tag == "a":
            href = seen.get("href")
            if href is not None and href.startswith("#") and href != "#":
                self.links.append((self.getpos()[0], href[1:]))


def check_file(path: str, text: str) -> dict:
    """Scan one file: link/target counts + missing findings in line order."""
    parser = _AnchorParser()
    parser.feed(text)
    parser.close()
    missing = [
        {"line": line, "fragment": frag}
        for line, frag in parser.links
        if frag not in parser.targets
    ]
    return {
        "file": path,
        "links": len(parser.links),
        "targets": len(parser.targets),
        "missing": missing,
    }


def render_markdown(results: list[dict]) -> str:
    """Deterministic Markdown report (no clock)."""
    total_links = sum(r["links"] for r in results)
    total_missing = sum(len(r["missing"]) for r in results)
    lines: list[str] = [
        "# Anchor Target Audit — %d file(s)" % len(results),
        "",
        "- files: %d" % len(results),
        "- same-document anchor links: %d" % total_links,
        "- missing anchor targets: %d" % total_missing,
        "",
        "## Per file",
        "",
    ]
    for r in results:
        lines.append("### %s" % r["file"])
        lines.append("")
        lines.append(
            "- links: %d, targets: %d, missing: %d"
            % (r["links"], r["targets"], len(r["missing"]))
        )
        if r["missing"]:
            lines.append("- missing:")
            for m in r["missing"]:
                lines.append("  - line %d -> #%s" % (m["line"], m["fragment"]))
        else:
            lines.append("- missing: none")
        lines.append("")
    lines.append("## Verdict")
    lines.append("")
    if total_missing == 0:
        lines.append("CLEAN — every same-document anchor link resolves to a target.")
    else:
        lines.append(
            "BROKEN — %d link(s) point at fragments with no id/name target."
            % total_missing
        )
    lines.append("")
    lines.append("schema: %s" % SCHEMA)
    lines.append("")
    return "\n".join(lines)


def render_json(results: list[dict]) -> str:
    """Deterministic JSON payload (no clock)."""
    payload = {
        "schema": SCHEMA,
        "files": results,
        "totals": {
            "files": len(results),
            "links": sum(r["links"] for r in results),
            "missing": sum(len(r["missing"]) for r in results),
        },
    }
    return json.dumps(payload, indent=2, sort_keys=True)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="check_anchor_targets.py",
        description=(
            "Internal broken-anchor checker: every <a href=\"#frag\"> whose "
            "fragment has no id/name target in the same file, with exact "
            "line numbers, as Markdown."
        ),
    )
    ap.add_argument("html_files", nargs="+", help="HTML files to scan")
    ap.add_argument("--out", default=None, help="write the report here (also printed)")
    ap.add_argument("--json", action="store_true", help="append the JSON payload")
    args = ap.parse_args(argv)

    results: list[dict] = []
    for path in args.html_files:
        try:
            text = Path(path).read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            print("check_anchor_targets: %s: %s" % (path, exc), file=sys.stderr)
            return 1
        results.append(check_file(path, text))

    md = render_markdown(results)
    out = md + (("\n" + render_json(results)) if args.json else "")
    if args.out:
        Path(args.out).write_text(out, encoding="utf-8")
    print(out, end="")
    total_missing = sum(len(r["missing"]) for r in results)
    return 2 if total_missing else 0


if __name__ == "__main__":
    sys.exit(main())
