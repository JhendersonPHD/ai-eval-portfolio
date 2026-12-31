#!/usr/bin/env python3
"""GitHub-slug TOC generation and drift reporting for Markdown (stdlib).

Extracts ATX headings (skipping fenced code blocks and frontmatter),
computes GitHub-style slugs (lowercase, punctuation stripped except
``-``/``_``, spaces to hyphens, duplicates suffixed ``-1``, ``-2``...),
and renders a nested Markdown TOC. If a file contains a TOC block
delimited by ``<!-- TOC -->`` and ``<!-- /TOC -->``, ``--check`` reports
drift against the generated TOC and ``--write`` replaces the block in
place; otherwise the TOC is printed to stdout.

Usage:
    python3 tools/md_toc_gen.py FILE.md [--check] [--write]
        [--min-level 2] [--max-level 3] [--json]
Exit 0 ok / no drift, 1 drift (with --check), 2 bad input.
"""
import argparse
import json
import re
import sys
from pathlib import Path

_HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
_TOC_START = "<!-- TOC -->"
_TOC_END = "<!-- /TOC -->"


def github_slug(text, seen):
    """GitHub-style slug; ``seen`` maps base slug -> count for dedup."""
    slug = re.sub(r"[^\w\s-]", "", text.strip().lower(), flags=re.UNICODE)
    slug = re.sub(r"\s+", "-", slug).strip("-")
    if slug in seen:
        seen[slug] += 1
        return f"{slug}-{seen[slug]}"
    seen[slug] = 0
    return slug


def extract_headings(text, min_level=2, max_level=3):
    """Return [{level, text, slug, line}] for ATX headings in range."""
    headings, seen, in_fence = [], {}, False
    lines = text.splitlines()
    start = 0
    if text.startswith("---\n") or text.startswith("---\r\n"):
        start = 1
        while start < len(lines) and lines[start].strip() != "---":
            start += 1
        start += 1
    for lineno in range(start, len(lines)):
        line = lines[lineno]
        if line.lstrip().startswith(("```", "~~~")):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        match = _HEADING.match(line)
        if match and min_level <= len(match.group(1)) <= max_level:
            heading_text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", match.group(2))
            heading_text = re.sub(r"[`*_]", "", heading_text).strip()
            headings.append({"level": len(match.group(1)), "text": heading_text,
                             "slug": github_slug(heading_text, seen),
                             "line": lineno + 1})
    return headings


def render_toc(headings):
    """Render nested Markdown TOC lines (indented 2 spaces per level)."""
    if not headings:
        return ""
    base = min(h["level"] for h in headings)
    return "\n".join(
        f"{'  ' * (h['level'] - base)}- [{h['text']}](#{h['slug']})"
        for h in headings)


def _existing_toc_block(text):
    """Return (start_line, end_line, inner_text) of the TOC block, or None."""
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if line.strip() == _TOC_START:
            for j in range(i + 1, len(lines)):
                if lines[j].strip() == _TOC_END:
                    return i, j, "\n".join(lines[i + 1:j]).strip()
            return None
    return None


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("file", help="Markdown file")
    ap.add_argument("--check", action="store_true", help="exit 1 if TOC block drifted")
    ap.add_argument("--write", action="store_true", help="replace TOC block in place")
    ap.add_argument("--min-level", type=int, default=2)
    ap.add_argument("--max-level", type=int, default=3)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    try:
        text = Path(args.file).read_text()
    except OSError as exc:
        print(f"md_toc_gen: {exc}", file=sys.stderr)
        return 2
    headings = extract_headings(text, args.min_level, args.max_level)
    toc = render_toc(headings)
    block = _existing_toc_block(text)
    if args.json:
        print(json.dumps({"file": args.file, "headings": headings,
                          "toc": toc, "drift": block is not None and block[2] != toc,
                          "has_block": block is not None}, indent=2))
        return 0
    if args.write:
        if block is None:
            print(f"md_toc_gen: no {_TOC_START} block in {args.file}", file=sys.stderr)
            return 2
        lines = text.splitlines()
        lines[block[0] + 1:block[1]] = ["", toc, ""]
        Path(args.file).write_text("\n".join(lines) + "\n")
        print(f"md_toc_gen: wrote TOC ({len(headings)} headings) to {args.file}")
        return 0
    if args.check:
        if block is None:
            print(f"md_toc_gen: no {_TOC_START} block in {args.file}", file=sys.stderr)
            return 2
        if block[2] != toc:
            print(f"md_toc_gen: TOC drift in {args.file}")
            return 1
        print(f"md_toc_gen: TOC up to date ({len(headings)} headings)")
        return 0
    print(toc)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
