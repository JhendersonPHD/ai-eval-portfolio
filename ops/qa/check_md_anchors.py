#!/usr/bin/env python3
r"""check_md_anchors.py — Markdown internal-anchor + duplicate-heading linter (MD -> MD).

The Markdown sibling of ``check_anchor_targets.py`` (w342, HTML). For every local
Markdown file it finds same-document ``[text](#anchor)`` links whose anchor has
NO matching target, and flags duplicate headings whose base slug repeats, then
emits ONE prioritized Markdown report.

Anchor-target law (GitHub-compatible slug; markdific.com/docs/markdown/
table-of-contents + toolz.dev/blog/markdown-toc-generator-guide +
davemi.com/tools/markdown-toc, cited 2026-12-21 via web_search):
  * slugify(heading) = strip + lowercase, remove every char except word chars /
    whitespace / hyphen (so ``-`` and ``_`` and unicode letters survive), then
    each whitespace char -> ``-``.  "Hello, World!" -> "hello-world".
  * A heading's resolved anchor is its base slug; the Nth REPEAT of a base slug
    (N>=2, 1-based) resolves to ``<base>-<N-1>`` (GitHub -1/-2 dedup suffix).

Targets = every heading slug (with dedup suffixes) UNION raw ``<a id="x">`` /
``<a name="x">`` values (case-sensitive, verbatim).

Laws pinned by ops/qa/test_check_md_anchors_w348.py:
  * fragment matching is a CASE-SENSITIVE exact match with NO percent-decoding:
    "[x](#Overview)" does NOT resolve to the slug "overview" (ids are case-sens.).
  * "](#)" (empty fragment) is a top-of-page link — never broken, never counted.
  * only same-document fragments ("#...") are checked; cross-file ("o.md#x"),
    external ("http://e.com#z") and mailto links are out of scope.
  * fenced code blocks (``` / ~~~, <=3-space indent) hide BOTH headings and
    links; ATX headings are ``#{1,6}`` + whitespace at <=3-space indent.
  * raw ``<a id="x">`` / ``<a name="x">`` are valid anchor targets.
  * findings are PER occurrence with exact 1-based line numbers, sorted
    ``(line, kind, detail)``; a repeated base slug is ONE duplicate-heading
    finding per repeat occurrence (the 2nd, 3rd, ...).
Exit codes: 0 clean / 2 findings / 1 CLI misuse or IO error.
NO CLOCK -> byte-deterministic output; --out parity with stdout; --check drift.
Schema (in --json): l3-portfolio/check-md-anchors/v1
"""
from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import re
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/check-md-anchors/v1"

HEADING_RE = re.compile(r"^ {0,3}(#{1,6})\s+(.*?)\s*#*\s*$")
FENCE_RE = re.compile(r"^ {0,3}(?:`{3,}|~{3,})")
LINK_RE = re.compile(r"""\]\(\s*#([^)\s]+)(?:\s+[^)]*)?\)""")
RAW_ANCHOR_RE = re.compile(
    r"""<a\s[^>]*\b(?:id|name)\s*=\s*["']([^"']+)["'][^>]*>""", re.IGNORECASE)
PUNCT_STRIP_RE = re.compile(r"[^\w\s-]")
WS_HYPHEN_RE = re.compile(r"\s")

EXCLUDE_DIRS = {"venv", ".venv", "site-packages", "node_modules", ".git",
                "__pycache__", ".pytest_cache", ".t3", "dist", "build"}


def slugify(text: str) -> str:
    """GitHub-compatible heading slug: lowercase, drop punctuation (keep word
    chars / hyphen / underscore / whitespace), whitespace -> hyphen."""
    text = text.strip().lower()
    text = PUNCT_STRIP_RE.sub("", text)
    text = text.strip()
    return WS_HYPHEN_RE.sub("-", text)


def _iter_lines(text: str):
    """Yield (lineno, line, in_fence) for every line, tracking ``` / ~~~ fences."""
    in_fence = False
    for idx, line in enumerate(text.split("\n"), 1):
        if FENCE_RE.match(line):
            in_fence = not in_fence
            yield idx, line, True   # the delimiter itself carries no content
            continue
        yield idx, line, in_fence


def scan_text(text: str) -> tuple[list[dict], dict]:
    """Audit one file's text. Returns (findings, file_stats).

    findings: [{"line": int, "kind": str, "detail": str}] sorted (line, kind).
    stats: {"headings", "internal_links", "broken_anchors", "duplicate_headings"}.
    """
    headings: list[tuple[int, str]] = []   # (line, base_slug) in document order
    links: list[tuple[int, str]] = []       # (line, fragment)
    raw_ids: set[str] = set()

    for lineno, line, skipped in _iter_lines(text):
        if skipped:
            continue
        hm = HEADING_RE.match(line)
        if hm:
            htext = hm.group(2).strip()
            if htext:
                headings.append((lineno, slugify(htext)))
        for rm in RAW_ANCHOR_RE.finditer(line):
            raw_ids.add(rm.group(1))
        for lm in LINK_RE.finditer(line):
            links.append((lineno, lm.group(1)))

    # Resolve anchors: heading slugs with GitHub -1/-2 dedup + raw ids.
    resolved = set(raw_ids)
    counts: dict[str, int] = {}
    dup_lines: dict[int, tuple[str, int]] = {}
    for lineno, base in headings:
        occ = counts.get(base, 0)
        counts[base] = occ + 1
        anchor = base if occ == 0 else "%s-%d" % (base, occ)
        resolved.add(anchor)
        if occ >= 1:
            dup_lines[lineno] = (base, occ + 1)

    findings: list[dict] = []
    for lineno, (base, nth) in dup_lines.items():
        findings.append({
            "line": lineno, "kind": "duplicate-heading",
            "detail": "heading slug '%s' repeats (%dth occurrence; resolves to "
                      "'%s-%d')" % (base, nth, base, nth - 1),
        })
    broken = 0
    for lineno, frag in links:
        if frag not in resolved:
            broken += 1
            findings.append({
                "line": lineno, "kind": "broken-anchor",
                "detail": "link -> #%s has no heading slug or raw id target"
                          % frag,
            })
    findings.sort(key=lambda f: (f["line"], f["kind"], f["detail"]))

    stats = {
        "headings": len(headings),
        "internal_links": len(links),
        "broken_anchors": broken,
        "duplicate_headings": len(dup_lines),
    }
    return findings, stats


def _walk(paths: list[Path]) -> list[Path]:
    files: list[Path] = []
    for p in paths:
        if p.is_dir():
            for f in sorted(p.rglob("*.md")):
                if not (set(f.parts) & EXCLUDE_DIRS):
                    files.append(f)
        elif p.is_file():
            files.append(p)
    return files


def audit(paths: list[Path]) -> dict:
    files = _walk(paths)
    file_reports = []
    totals = {"files_scanned": len(files), "headings_total": 0,
              "internal_links_total": 0, "broken_anchors": 0,
              "duplicate_headings": 0}
    for f in files:
        text = f.read_text(encoding="utf-8", errors="replace")
        findings, stats = scan_text(text)
        file_reports.append({"file": str(f), "findings": findings, **stats})
        totals["headings_total"] += stats["headings"]
        totals["internal_links_total"] += stats["internal_links"]
        totals["broken_anchors"] += stats["broken_anchors"]
        totals["duplicate_headings"] += stats["duplicate_headings"]
    return {"schema": SCHEMA, **totals, "files": file_reports}


def render_md(result: dict) -> str:
    lines = [
        "# check-md-anchors.md",
        "",
        "schema: %s" % result["schema"],
        "",
        "files_scanned: %d" % result["files_scanned"],
        "headings_total: %d" % result["headings_total"],
        "internal_links_total: %d" % result["internal_links_total"],
        "broken_anchors: %d" % result["broken_anchors"],
        "duplicate_headings: %d" % result["duplicate_headings"],
        "",
        "## Findings",
        "",
    ]
    total = result["broken_anchors"] + result["duplicate_headings"]
    if total == 0:
        lines.append("_(none — every internal anchor resolves and no heading "
                     "slug repeats)_")
    for fr in result["files"]:
        for f in fr["findings"]:
            lines.append("- `%s:%d` **%s**: %s"
                         % (fr["file"], f["line"], f["kind"], f["detail"]))
    lines.append("")
    lines.append("## Per-file totals")
    lines.append("")
    for fr in result["files"]:
        if fr["internal_links"] or fr["findings"]:
            lines.append("- `%s`: headings=%d links=%d broken=%d dup=%d"
                         % (fr["file"], fr["headings"], fr["internal_links"],
                            fr["broken_anchors"], fr["duplicate_headings"]))
    lines.append("")
    lines.append("## Verdict")
    lines.append("")
    if total == 0:
        lines.append("CLEAN — every internal anchor resolves; no heading slug "
                     "repeats.")
    else:
        lines.append("BROKEN — %d finding(s): %d broken anchor(s), %d duplicate "
                     "heading(s)." % (total, result["broken_anchors"],
                                      result["duplicate_headings"]))
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Markdown internal-anchor + duplicate-heading linter "
                    "(MD -> MD): every [text](#anchor) with no heading-slug/raw-id "
                    "target, plus repeated heading slugs, as Markdown.")
    ap.add_argument("paths", nargs="+", type=Path)
    ap.add_argument("--format", choices=("md", "json"), default="md")
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--check", type=Path, default=None,
                    help="drift mode: re-render and sha256-compare against this "
                         "committed report; rc 0 identical, rc 1 drift + diff")
    args = ap.parse_args(argv)

    missing = [str(p) for p in args.paths if not p.exists()]
    if missing:
        print("check-md-anchors: no such path: %s" % ", ".join(missing),
              file=sys.stderr)
        return 1

    result = audit(args.paths)
    rendered = (render_md(result) if args.format == "md"
                else json.dumps(result, indent=2, sort_keys=True) + "\n")
    if args.check is not None:
        if not args.check.exists():
            print("check-md-anchors: --check target missing: %s"
                  % args.check, file=sys.stderr)
            return 1
        old = args.check.read_text(encoding="utf-8")
        old_sha = hashlib.sha256(old.encode("utf-8")).hexdigest()
        new_sha = hashlib.sha256(rendered.encode("utf-8")).hexdigest()
        if old == rendered:
            print("IDENTICAL sha256=%s" % new_sha)
            return 0
        sys.stdout.write("".join(difflib.unified_diff(
            old.splitlines(keepends=True),
            rendered.splitlines(keepends=True),
            fromfile="%s (committed)" % args.check,
            tofile="re-render")))
        print("DRIFT sha_committed=%s sha_rerender=%s" % (old_sha, new_sha))
        return 1
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(rendered, encoding="utf-8")
    else:
        sys.stdout.write(rendered)

    findings = result["broken_anchors"] + result["duplicate_headings"]
    return 2 if findings else 0


if __name__ == "__main__":
    sys.exit(main())