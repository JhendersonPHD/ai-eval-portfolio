#!/usr/bin/env python3
"""Markdown YAML-frontmatter linter (stdlib only, YAML subset).

A file must open with a ``---`` fence and a closing ``---`` fence.
The block is parsed with a small subset parser (``key: value``,
``key: [a, b]``, and ``key:`` followed by ``- item`` lines; quoted
scalars unquoted) — no PyYAML dependency, matching the tools/ house
style. Required fields:

  title    non-empty string, not a placeholder (TODO/TBD/Title/...)
  date     valid YYYY-MM-DD calendar date (not in the future unless
           --allow-future-date)
  summary  non-empty string, >= --min-summary-length chars (default 20)
  tags     non-empty list of non-empty, case-insensitively unique tags
           (inline ``[a, b]``, block ``-`` list, or comma-separated scalar)

Duplicate keys, empty values, and malformed lines are errors.

Usage:
    python3 tools/frontmatter_lint.py FILE.md [...] | DIR [--json]
        [--min-summary-length 20] [--allow-future-date]
Exit 0 all clean, 1 issues found, 2 bad input.
"""
import argparse
import datetime
import json
import re
import sys
from pathlib import Path

REQUIRED = ("title", "date", "summary", "tags")
_PLACEHOLDERS = {"todo", "tbd", "title", "untitled", "placeholder", "xxx", "n/a", "-"}
_KEY_RE = re.compile(r"^([A-Za-z_][A-Za-z0-9_-]*):(?:\s*(.*))?$")
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class FrontmatterError(ValueError):
    """Missing/unclosed fence or malformed block."""


def _unquote(value):
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    return value


def parse_frontmatter(text):
    """Return (fields dict, body) for text starting with a --- fence."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise FrontmatterError("missing opening --- fence")
    try:
        end = next(i for i in range(1, len(lines)) if lines[i].strip() == "---")
    except StopIteration:
        raise FrontmatterError("missing closing --- fence") from None
    fields, current = {}, None
    for lineno, line in enumerate(lines[1:end], start=2):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        stripped = line.lstrip()
        if stripped.startswith("- ") and current is not None and isinstance(fields.get(current), list):
            fields[current].append(_unquote(stripped[2:].strip()))
            continue
        match = _KEY_RE.match(line)
        if not match:
            raise FrontmatterError(f"line {lineno}: malformed entry {line!r}")
        key, raw = match.group(1), (match.group(2) or "").strip()
        if key in fields:
            raise FrontmatterError(f"line {lineno}: duplicate key {key!r}")
        current = key
        if raw == "":
            fields[key] = []
        elif raw.startswith("[") and raw.endswith("]"):
            inner = raw[1:-1].strip()
            fields[key] = [_unquote(p.strip()) for p in inner.split(",")] if inner else []
        else:
            fields[key] = _unquote(raw)
    return fields, "\n".join(lines[end + 1:])


def _tags(value):
    """Normalize tags value to a list, or None if not a usable list."""
    if isinstance(value, list):
        return value
    if isinstance(value, str) and value.strip():
        return [p.strip() for p in value.split(",") if p.strip()]
    return None


def check_fields(fields, min_summary_length=20, allow_future_date=False):
    """Return issue strings for a parsed frontmatter dict."""
    issues = []
    for key in REQUIRED:
        if key not in fields:
            issues.append(f"missing required field {key!r}")
    title = fields.get("title")
    if isinstance(title, str) and title.strip():
        if title.strip().lower() in _PLACEHOLDERS:
            issues.append(f"title is a placeholder: {title.strip()!r}")
    elif "title" in fields:
        issues.append("title must be a non-empty string")
    date = fields.get("date")
    if isinstance(date, str) and date.strip():
        if not _DATE_RE.match(date.strip()):
            issues.append(f"date must be YYYY-MM-DD, got {date.strip()!r}")
        else:
            try:
                parsed = datetime.date.fromisoformat(date.strip())
            except ValueError:
                issues.append(f"date is not a valid calendar date: {date.strip()!r}")
            else:
                if not allow_future_date and parsed > datetime.date.today():
                    issues.append(f"date is in the future: {date.strip()}")
    elif "date" in fields:
        issues.append("date must be a non-empty string")
    summary = fields.get("summary")
    if isinstance(summary, str) and summary.strip():
        if len(summary.strip()) < min_summary_length:
            issues.append(f"summary too short ({len(summary.strip())} < {min_summary_length} chars)")
    elif "summary" in fields:
        issues.append("summary must be a non-empty string")
    if "tags" in fields:
        tags = _tags(fields["tags"])
        if not tags:
            issues.append("tags must be a non-empty list")
        elif any(not isinstance(t, str) or not t.strip() for t in tags):
            issues.append("tags must all be non-empty strings")
        elif len({t.strip().lower() for t in tags}) != len(tags):
            issues.append("tags must be unique (case-insensitive)")
    return issues


def check_text(text, min_summary_length=20, allow_future_date=False):
    """Return all issues for one Markdown document's text."""
    try:
        fields, _body = parse_frontmatter(text)
    except FrontmatterError as exc:
        return [str(exc)]
    return check_fields(fields, min_summary_length, allow_future_date)


def lint_file(path, **kwargs):
    """Return (path, issues) for one file."""
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError as exc:
        return str(path), [f"unreadable: {exc}"]
    return str(path), check_text(text, **kwargs)


def _collect(targets):
    paths = []
    for target in targets:
        p = Path(target)
        if p.is_dir():
            paths.extend(sorted(p.rglob("*.md")))
        elif p.is_file():
            paths.append(p)
        else:
            raise FileNotFoundError(target)
    return paths


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("targets", nargs="+", help="Markdown file(s) or directory (recursive *.md)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--min-summary-length", type=int, default=20)
    ap.add_argument("--allow-future-date", action="store_true")
    args = ap.parse_args(argv)
    try:
        paths = _collect(args.targets)
    except FileNotFoundError as exc:
        print(f"frontmatter_lint: no such path: {exc}", file=sys.stderr)
        return 2
    if not paths:
        print("frontmatter_lint: no Markdown files found", file=sys.stderr)
        return 2
    results = [lint_file(p, min_summary_length=args.min_summary_length,
                         allow_future_date=args.allow_future_date) for p in paths]
    if args.json:
        print(json.dumps([{"path": p, "issues": i} for p, i in results], indent=2))
    else:
        for path, issues in results:
            for issue in issues:
                print(f"{path}: {issue}")
    return 1 if any(issues for _p, issues in results) else 0


if __name__ == "__main__":
    raise SystemExit(main())
