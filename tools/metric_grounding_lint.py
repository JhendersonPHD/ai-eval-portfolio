#!/usr/bin/env python3
"""Bare-percent grounding lint for Markdown drafts (stdlib only).

A percent claim (``42%`` / ``42 percent``) is *grounded* when the same
sentence carries a source tag or a baseline tag:

* source: ``[source: ...]``, ``source: ...``, a Markdown link, a URL,
  a footnote ``[^...]``, or an ``(Author, Year)`` citation;
* baseline: ``[baseline: ...]``, ``baseline: ...``, ``vs baseline``,
  ``vs <name>``, ``compared to``, ``relative to``, or ``against``.

``--require-both`` demands both tags. Fenced code, inline code, YAML
frontmatter, headings, and table separators are skipped. Percent
claims matching any ``--allow`` regex are exempt.

Usage:
    python3 tools/metric_grounding_lint.py [FILE.md ... | DIR ...]
        [--require-both] [--allow REGEX] [--json]
Default root: ``case-studies/`` next to the repo root.
Exit 0 clean, 1 bare claims found, 2 bad input.
"""
import argparse
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

_PERCENT = re.compile(r"\b\d+(?:\.\d+)?\s*(?:%|percent\b)", re.IGNORECASE)
_SOURCE = re.compile(
    r"\[source\s*:[^\]]*\]|\bsource\s*:"          # [source: ...] / source: ...
    r"|\[[^\]]+\]\([^)]+\)|https?://|\[\^[^\]]+\]"  # link / URL / footnote
    r"|\([^)]*,\s*\d{4}\)", re.IGNORECASE)          # (Author, Year)
_BASELINE = re.compile(
    r"\[baseline\s*:[^\]]*\]|\bbaseline\s*:"       # [baseline: ...] / baseline: ...
    r"|\bvs\.?\s+\S+"                              # vs baseline / vs <anything>
    r"|\b(?:compared to|relative to|against)\b", re.IGNORECASE)
_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+")
_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")


def _prose_lines(text):
    """Yield (lineno, line) outside frontmatter and fenced code."""
    lines = text.splitlines()
    start = 0
    if lines and lines[0].strip() == "---":
        for i in range(1, len(lines)):
            if lines[i].strip() == "---":
                start = i + 1
                break
    in_fence = None
    for lineno, line in enumerate(lines[start:], start=start + 1):
        fence = _FENCE.match(line)
        if fence:
            in_fence = None if in_fence else fence.group(1)[0]
            continue
        if not in_fence:
            yield lineno, line


def _sentence_with(line, match_start):
    """Sentence (within the line) containing the match at ``match_start``."""
    offset = 0
    for sentence in _SENTENCE_SPLIT.split(line):
        if offset <= match_start < offset + len(sentence):
            return sentence
        offset += len(sentence) + 1  # separator consumed by split
    return line


def check_text(text, require_both=False, allow=()):
    """Return [{line, claim, missing}] for bare percent claims in ``text``.

    ``missing`` is a list drawn from ``["source", "baseline"]``.
    """
    allow_res = [re.compile(p, re.IGNORECASE) for p in allow]
    issues = []
    for lineno, line in _prose_lines(text):
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or set(stripped) <= set("|-: "):
            continue
        prose = re.sub(r"`[^`\n]*`", " ", line)
        for match in _PERCENT.finditer(prose):
            if any(rx.search(prose) for rx in allow_res):
                continue
            sentence = _sentence_with(prose, match.start())
            has_source = bool(_SOURCE.search(sentence))
            has_baseline = bool(_BASELINE.search(sentence))
            if require_both:
                missing = [name for name, ok in
                           (("source", has_source), ("baseline", has_baseline)) if not ok]
            else:
                missing = [] if (has_source or has_baseline) else ["source/baseline"]
            if missing:
                issues.append({"line": lineno, "claim": match.group(0),
                               "missing": missing})
    return issues


def collect_files(paths):
    """Expand files/dirs (``*.md`` under dirs) to a sorted file list."""
    files = []
    for path in paths:
        p = Path(path)
        if p.is_dir():
            files.extend(sorted(p.rglob("*.md")))
        elif p.is_file():
            files.append(p)
        else:
            raise FileNotFoundError(str(path))
    return files


def check_files(files, require_both=False, allow=()):
    """Return [{file, line, claim, missing}] across ``files``."""
    rows = []
    for path in files:
        for issue in check_text(path.read_text(), require_both, allow):
            rows.append({"file": str(path), **issue})
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("paths", nargs="*", help="Markdown files/dirs (default: case-studies/)")
    ap.add_argument("--require-both", action="store_true",
                    help="require both a source tag and a baseline tag")
    ap.add_argument("--allow", action="append", default=[], metavar="REGEX",
                    help="exempt percent claims matching REGEX (repeatable)")
    ap.add_argument("--json", action="store_true", help="emit JSON rows")
    args = ap.parse_args(argv)
    try:
        files = collect_files(args.paths or [REPO / "case-studies"])
        rows = check_files(files, args.require_both, args.allow)
    except (OSError, re.error) as exc:
        print(f"metric_grounding_lint: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(rows, indent=2))
    else:
        for row in rows:
            print(f"{row['file']}:{row['line']}: bare {row['claim']} "
                  f"(missing {', '.join(row['missing'])})")
        print(f"{len(rows)} bare percent claim(s) across {len(files)} file(s)")
    return 1 if rows else 0


if __name__ == "__main__":
    raise SystemExit(main())
