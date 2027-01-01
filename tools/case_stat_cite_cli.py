#!/usr/bin/env python3
"""Case-study citation key cross-check (stdlib only).

Verifies every inline pandoc-style citation (``[@key]``, ``[@a; @b]``,
``[@key, p. 5]``) in portfolio Markdown resolves to a reference entry:
``[@key] ...`` definitions or ``@article{key, ...}`` BibTeX entries
under a References/Bibliography heading. Flags unresolved keys, unused
references, duplicate definitions, empty entries, and strict L3
air-gap leaks. Fenced code blocks are ignored. Exit 0/1/2, --json/--out.
"""
import argparse
import json
import re
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/case-stat-cite/v1"
_CITE_RE = re.compile(r"\[([^\]]*@[^\]]*)\]")
_KEY_RE = re.compile(r"@([A-Za-z0-9_][A-Za-z0-9_:\-\.]*)")
_REF_DEF_RE = re.compile(r"^\s*\[@([A-Za-z0-9_][A-Za-z0-9_:\-\.]*)\]\s*(.*)$")
_BIBTEX_RE = re.compile(r"^\s*@\w+\{([^,]+),")
_REF_HEADING_RE = re.compile(r"^#{1,6}\s+(references|bibliography|sources)\s*$", re.IGNORECASE)
_HEADING_RE = re.compile(r"^#{1,6}\s+")


def _strip_fences(lines):
    out, in_fence = [], False
    for line in lines:
        if re.match(r"^\s*(?:```|~~~)", line):
            in_fence = not in_fence
            continue
        if not in_fence:
            out.append(line)
    return out


def _cited_keys(text):
    keys = []
    for bracket in _CITE_RE.findall(text):
        keys.extend(_KEY_RE.findall(bracket))
    return keys


def audit_markdown(text, allow_unused=False):
    """Return (rows, summary) for one Markdown document."""
    cited, definitions, issues = [], {}, []
    lines = _strip_fences(text.splitlines())
    in_refs = False
    for lineno, line in enumerate(lines, 1):
        if _HEADING_RE.match(line):
            in_refs = bool(_REF_HEADING_RE.match(line.strip()))
        if in_refs:
            match = _REF_DEF_RE.match(line) or _BIBTEX_RE.match(line)
            if match:
                key, rest = match.group(1).strip(), match.group(2) if match.lastindex > 1 else ""
                if key in definitions:
                    issues.append({"kind": "duplicate_def", "key": key,
                                   "detail": f"line {lineno}: @{key} defined twice"})
                else:
                    definitions[key] = (lineno, rest.strip())
                continue
        cited.extend((key, lineno) for key in _cited_keys(line))
    seen = set()
    for key, lineno in cited:
        if key in seen:
            continue
        seen.add(key)
        if key not in definitions:
            issues.append({"kind": "unresolved", "key": key,
                           "detail": f"line {lineno}: @{key} has no reference entry"})
    for key, (lineno, rest) in definitions.items():
        if not rest:
            issues.append({"kind": "empty_ref", "key": key,
                           "detail": f"line {lineno}: @{key} entry has no text"})
        if key not in seen and not allow_unused:
            issues.append({"kind": "unused_ref", "key": key,
                           "detail": f"line {lineno}: @{key} is never cited"})
        if re.search(r"\bL2\b|GlassThorn", rest, re.IGNORECASE):
            issues.append({"kind": "air_gap", "key": key,
                           "detail": f"line {lineno}: @{key} breaks the strict L3 air-gap"})
    rows = [{"id": "document", "ok": not issues, "issues": issues,
             "cited": sorted(seen), "defined": sorted(definitions)}]
    summary = {"schema": SCHEMA, "documents": 1,
               "pass": 1 if not issues else 0, "fail": 0 if not issues else 1,
               "cited": len(seen), "defined": len(definitions)}
    return rows, summary


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="case-study Markdown file, or - for stdin")
    ap.add_argument("--allow-unused", action="store_true",
                    help="do not flag defined-but-uncited references")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--out", help="write JSON report to this path instead of stdout")
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        text = sys.stdin.read() if args.input == "-" else Path(args.input).read_text(encoding="utf-8")
    except OSError as exc:
        print(f"case_stat_cite: {exc}", file=sys.stderr)
        return 2
    if not text.strip():
        print("case_stat_cite: empty input", file=sys.stderr)
        return 2
    rows, summary = audit_markdown(text, allow_unused=args.allow_unused)
    if args.json:
        payload = json.dumps({"rows": rows, **summary}, indent=2) + "\n"
    else:
        lines = [f"{r['id']}: {'PASS' if r['ok'] else 'FAIL'}"
                 + (f" ({'; '.join(i['detail'] for i in r['issues'])})" if r["issues"] else "")
                 for r in rows]
        lines.append(f"{summary['pass']}/{summary['documents']} documents pass")
        payload = "\n".join(lines) + "\n"
    if args.out:
        Path(args.out).write_text(payload, encoding="utf-8")
    else:
        print(payload, end="")
    return 1 if summary["fail"] else 0


if __name__ == "__main__":
    sys.exit(main())
