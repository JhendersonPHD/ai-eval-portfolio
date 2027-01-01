#!/usr/bin/env python3
"""README / case-study TOC anchor sync checker (stdlib only).

Scans a Markdown file or directory for H2/H3 headings and in-page TOC
links (``[text](#slug)``), computing GitHub-style slugs (lowercase,
punctuation stripped, spaces to hyphens, duplicates suffixed ``-1``,
``-2``...; a trailing ``{#custom-id}`` overrides the slug). Checks:
every TOC anchor resolves to a heading (or an explicit ``<a name>`` /
``id=`` anchor), every H2/H3 heading is linked from the TOC, TOC link
text matches its heading, and TOC order follows heading order. With
``--fix``, a ``<!-- TOC -->`` ... ``<!-- /TOC -->`` block is regenerated
in place. Strict L3 only: L2/GlassThorn headings or TOC text fail.
Exit 0 in sync, 1 drift, 2 bad input. ``--json``/``--out`` report.
"""
import argparse
import json
import re
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/readme-toc-sync/v1"
_HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
_TOC_LINK = re.compile(r"\[([^\]]*)\]\(\s*#([^)\s]+)\s*\)")
_CUSTOM_ID = re.compile(r"\{#([A-Za-z0-9_-]+)\}\s*$")
_EXPLICIT = re.compile(r'<a\s+name="([^"]+)"|<[^>]+?\sid="([^"]+)"')
_TOC_START, _TOC_END = "<!-- TOC -->", "<!-- /TOC -->"
_SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv"}


class InputError(ValueError):
    pass


def github_slug(text, seen):
    slug = re.sub(r"[^\w\s-]", "", text.strip().lower(), flags=re.UNICODE)
    slug = re.sub(r"\s+", "-", slug).strip("-")
    if slug in seen:
        seen[slug] += 1
        return f"{slug}-{seen[slug]}"
    seen[slug] = 0
    return slug


def _visible_lines(text):
    """Yield (lineno, line) skipping frontmatter and fenced code blocks."""
    lines = text.splitlines()
    start = 0
    if text.startswith("---\n") or text.startswith("---\r\n"):
        start = 1
        while start < len(lines) and lines[start].strip() != "---":
            start += 1
        start += 1
    in_fence = False
    for lineno in range(start, len(lines)):
        line = lines[lineno]
        if line.lstrip().startswith(("```", "~~~")):
            in_fence = not in_fence
            continue
        if not in_fence:
            yield lineno + 1, line


def extract_headings(text, min_level=2, max_level=3):
    headings, seen = [], {}
    for lineno, line in _visible_lines(text):
        match = _HEADING.match(line)
        if not match or not min_level <= len(match.group(1)) <= max_level:
            continue
        raw = match.group(2)
        custom = _CUSTOM_ID.search(raw)
        heading_text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", raw)
        heading_text = re.sub(r"[`*_]", "", heading_text).strip()
        heading_text = _CUSTOM_ID.sub("", heading_text).strip()
        slug = custom.group(1) if custom else github_slug(heading_text, seen)
        headings.append({"level": len(match.group(1)), "text": heading_text,
                         "slug": slug, "line": lineno})
    return headings


def extract_toc_links(text):
    links = []
    for lineno, line in _visible_lines(text):
        for match in _TOC_LINK.finditer(line):
            links.append({"text": match.group(1), "anchor": match.group(2),
                          "line": lineno})
    return links


def _explicit_anchors(text):
    return {m.group(1) or m.group(2) for _, line in _visible_lines(text)
            for m in _EXPLICIT.finditer(line)}


def audit_text(text, min_level=2, max_level=3, require_toc=False):
    """Return (issues, headings, toc_links) for one Markdown document."""
    headings = extract_headings(text, min_level, max_level)
    toc_links = extract_toc_links(text)
    issues = []
    by_slug = {h["slug"]: h for h in headings}
    explicit = _explicit_anchors(text)
    seen_anchors = set()
    last_position = -1
    for link in toc_links:
        anchor = link["anchor"]
        if anchor in seen_anchors:
            issues.append({"kind": "duplicate_anchor", "anchor": anchor,
                           "line": link["line"], "detail": "TOC links the same anchor twice"})
        seen_anchors.add(anchor)
        heading = by_slug.get(anchor)
        if heading is None and anchor not in explicit:
            issues.append({"kind": "unresolved_anchor", "anchor": anchor,
                           "line": link["line"], "detail": "no heading or explicit anchor matches"})
        elif heading is not None:
            if link["text"].strip() != heading["text"]:
                issues.append({"kind": "text_mismatch", "anchor": anchor,
                               "line": link["line"],
                               "detail": f"TOC text {link['text']!r} != heading {heading['text']!r}"})
            position = headings.index(heading)
            if position < last_position:
                issues.append({"kind": "out_of_order", "anchor": anchor,
                               "line": link["line"], "detail": "TOC order differs from heading order"})
            last_position = max(last_position, position)
    if toc_links:
        linked = {link["anchor"] for link in toc_links}
        for heading in headings:
            if heading["slug"] not in linked:
                issues.append({"kind": "missing_heading", "anchor": heading["slug"],
                               "line": heading["line"],
                               "detail": f"heading {heading['text']!r} not linked from TOC"})
    elif require_toc:
        issues.append({"kind": "no_toc", "line": 0,
                       "detail": "no in-page TOC links found"})
    for heading in headings:
        if re.search(r"\bL2\b|GlassThorn", heading["text"], re.IGNORECASE):
            issues.append({"kind": "air_gap", "anchor": heading["slug"],
                           "line": heading["line"],
                           "detail": "L2 reference breaks the strict L3 air-gap"})
    for link in toc_links:
        if re.search(r"\bL2\b|GlassThorn", link["text"], re.IGNORECASE):
            issues.append({"kind": "air_gap", "anchor": link["anchor"],
                           "line": link["line"], "detail": "L2 reference in TOC text"})
    return issues, headings, toc_links


def _render_toc(headings, min_level):
    lines = []
    for heading in headings:
        indent = "  " * max(0, heading["level"] - min_level)
        lines.append(f"{indent}- [{heading['text']}](#{heading['slug']})")
    return lines


def fix_text(text, min_level=2, max_level=3):
    """Regenerate a <!-- TOC --> block in place; return (text, changed)."""
    lines = text.splitlines(keepends=True)
    start = next((i for i, line in enumerate(lines) if _TOC_START in line), None)
    end = next((i for i, line in enumerate(lines) if _TOC_END in line), None)
    if start is None or end is None or end <= start:
        return text, False
    headings = extract_headings(text, min_level, max_level)
    replacement = ["\n"] + [line + "\n" for line in _render_toc(headings, min_level)] + ["\n"]
    return "".join(lines[:start + 1] + replacement + lines[end:]), True


def collect_files(path):
    path = Path(path)
    if path.is_file():
        return [path] if path.suffix.lower() == ".md" else []
    if not path.is_dir():
        raise InputError(f"not a file or directory: {path}")
    return sorted(p for p in path.rglob("*.md")
                  if not any(part in _SKIP_DIRS or part.startswith(".")
                             for part in p.relative_to(path).parts[:-1]))


def audit_paths(path, min_level=2, max_level=3, require_toc=False, fix=False):
    files = collect_files(path)
    if not files:
        raise InputError(f"no Markdown files under {path}")
    rows, fixed = [], 0
    for file_path in files:
        text = file_path.read_text(encoding="utf-8", errors="ignore")
        if fix:
            text, changed = fix_text(text, min_level, max_level)
            if changed:
                file_path.write_text(text, encoding="utf-8")
                fixed += 1
        issues, headings, toc_links = audit_text(text, min_level, max_level, require_toc)
        rows.append({"path": str(file_path), "ok": not issues, "issues": issues,
                     "headings": len(headings), "toc_links": len(toc_links)})
    summary = {"schema": SCHEMA, "files": len(rows),
               "pass": sum(r["ok"] for r in rows), "fail": sum(not r["ok"] for r in rows),
               "fixed": fixed}
    return rows, summary


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="Markdown file or directory of case studies")
    ap.add_argument("--min-level", type=int, default=2)
    ap.add_argument("--max-level", type=int, default=3)
    ap.add_argument("--require-toc", action="store_true")
    ap.add_argument("--fix", action="store_true",
                    help="regenerate <!-- TOC --> blocks in place")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--out", help="write JSON report to this path instead of stdout")
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    if not 1 <= args.min_level <= args.max_level <= 6:
        print("readme_toc_sync: need 1 <= --min-level <= --max-level <= 6", file=sys.stderr)
        return 2
    try:
        rows, summary = audit_paths(args.input, args.min_level, args.max_level,
                                    args.require_toc, args.fix)
    except (InputError, OSError) as exc:
        print(f"readme_toc_sync: {exc}", file=sys.stderr)
        return 2
    payload = json.dumps({"rows": rows, **summary}, indent=2) + "\n"
    if args.out:
        Path(args.out).write_text(payload, encoding="utf-8")
    else:
        print(payload, end="")
    return 1 if summary["fail"] else 0


if __name__ == "__main__":
    sys.exit(main())
