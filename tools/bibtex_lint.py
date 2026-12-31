#!/usr/bin/env python3
"""Lightweight BibTeX syntax checker (stdlib only, no bibtex parser).

Parses ``@type{key, field = value, ...}`` entries — braced (nesting
aware), quoted, or bare values — and checks:

* required fields present and non-empty (default: ``title``,
  ``author``, ``year``; extend/replace with ``--require``);
* ``year`` is a 4-digit integer when present;
* cite keys unique (case-insensitive);
* entries have at least one field.

``@comment``, ``@string`` and ``@preamble`` blocks are skipped.
Unbalanced braces and unterminated entries are reported, not fatal.

Usage: python3 tools/bibtex_lint.py FILE.bib [...] [--root DIR]
        [--require FIELD ...] [--json]
Exit 0 clean, 1 issues, 2 bad input.
"""
import argparse
import json
import re
import sys
from pathlib import Path

DEFAULT_REQUIRED = ("title", "author", "year")
_ENTRY = re.compile(r"@(\w+)\s*\{")
_SKIP_TYPES = {"comment", "string", "preamble"}
_YEAR = re.compile(r"^\d{4}$")


def _matching_brace(text, start):
    """Index of the ``}`` matching the ``{`` at ``start`` (or -1)."""
    depth = 0
    for i in range(start, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return i
    return -1


def _parse_fields(body):
    """Parse ``name = value`` pairs from an entry body (after the key).

    Returns {lowercase_name: unquoted value}. Malformed fragments are
    skipped; a field name without ``=`` is ignored.
    """
    fields = {}
    i, n = 0, len(body)
    while i < n:
        m = re.match(r"\s*([A-Za-z][\w-]*)\s*=", body[i:])
        if not m:
            i += 1
            continue
        name, i = m.group(1).lower(), i + m.end()
        while i < n and body[i].isspace():
            i += 1
        if i < n and body[i] == "{":
            end = _matching_brace(body, i)
            if end == -1:
                fields[name] = body[i + 1:].strip()
                break
            fields[name] = body[i + 1:end].strip()
            i = end + 1
        elif i < n and body[i] == '"':
            end = body.find('"', i + 1)
            if end == -1:
                fields[name] = body[i + 1:].strip()
                break
            fields[name] = body[i + 1:end].strip()
            i = end + 1
        else:
            end = i
            while end < n and body[end] not in ",\n":
                end += 1
            fields[name] = body[i:end].strip()
            i = end
        comma = body.find(",", i)
        if comma == -1:
            break
        i = comma + 1
    return fields


def parse_bibtex(text):
    """Return (entries, issues).

    Entries are ``{"type", "key", "fields", "line"}`` dicts; issues
    are syntax-level strings (unbalanced braces, missing key).
    """
    entries, issues = [], []
    pos = 0
    while True:
        m = _ENTRY.search(text, pos)
        if not m:
            break
        line = text.count("\n", 0, m.start()) + 1
        end = _matching_brace(text, m.end() - 1)
        if end == -1:
            issues.append(f"line {line}: unbalanced braces in "
                          f"@{m.group(1)} entry")
            break
        body = text[m.end():end]
        pos = end + 1
        if m.group(1).lower() in _SKIP_TYPES:
            continue
        key, _, rest = body.partition(",")
        key = key.strip()
        if not key:
            issues.append(f"line {line}: @{m.group(1)} entry has no key")
            continue
        entries.append({"type": m.group(1).lower(), "key": key,
                        "fields": _parse_fields(rest), "line": line})
    return entries, issues


def lint_entries(entries, required=DEFAULT_REQUIRED):
    """Return issue strings for parsed entries."""
    issues = []
    seen = {}
    for entry in entries:
        key = entry["key"]
        if key.casefold() in seen:
            issues.append(f"duplicate cite key {key!r} (lines "
                          f"{seen[key.casefold()]} and {entry['line']})")
        else:
            seen[key.casefold()] = entry["line"]
        if not entry["fields"]:
            issues.append(f"line {entry['line']}: entry {key!r} has "
                          f"no fields")
        for field in required:
            value = entry["fields"].get(field)
            if not value:
                issues.append(f"line {entry['line']}: entry {key!r} "
                              f"missing or empty {field!r}")
        year = entry["fields"].get("year")
        if year and not _YEAR.match(year):
            issues.append(f"line {entry['line']}: entry {key!r} year "
                          f"{year!r} is not a 4-digit year")
    return issues


def lint_text(text, required=DEFAULT_REQUIRED):
    """Return issue strings for one .bib file's text."""
    entries, issues = parse_bibtex(text)
    return issues + lint_entries(entries, required)


def lint_roots(roots, required=DEFAULT_REQUIRED):
    """Return (rows, issues) for files under ``roots`` (files with issues)."""
    rows, issues = [], []
    for root in roots:
        files = [root] if root.is_file() else sorted(root.rglob("*.bib"))
        for path in files:
            file_issues = lint_text(path.read_text(encoding="utf-8",
                                                   errors="replace"),
                                    required)
            if file_issues:
                rows.append({"file": str(path), "issues": file_issues})
                issues.extend(f"{path}: {issue}" for issue in file_issues)
    return rows, issues


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("files", nargs="*", type=Path, help=".bib files")
    ap.add_argument("--root", type=Path, action="append", default=[],
                    help="directory to scan recursively for *.bib")
    ap.add_argument("--require", action="append", default=[],
                    help="required field (repeatable; replaces defaults "
                         "when given)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    roots = list(args.files) + list(args.root)
    if not roots:
        ap.error("give at least one FILE or --root DIR")
    for root in roots:
        if not root.exists():
            print(f"error: root not found: {root}", file=sys.stderr)
            return 2
    required = tuple(f.lower() for f in args.require) or DEFAULT_REQUIRED
    rows, issues = lint_roots(roots, required)
    if args.json:
        print(json.dumps({"files_with_issues": len(rows), "issues": issues,
                          "rows": rows}, indent=2))
    elif issues:
        for issue in issues:
            print(issue)
        print(f"checked {len(roots)} root(s), {len(rows)} file(s) with "
              f"issues, {len(issues)} issues")
    else:
        print(f"checked {len(roots)} root(s), 0 issues")
    return 1 if issues else 0


if __name__ == "__main__":
    raise SystemExit(main())
