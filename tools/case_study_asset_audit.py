#!/usr/bin/env python3
"""Case-study asset size + alt-text auditor (stdlib only).

Scans Markdown files for image references — ``![alt](src)`` and
``<img src="..." alt="...">`` — and reports byte weight (resolved
relative to the Markdown file) plus flags: ``missing_alt`` (empty or
absent alt), ``missing_file`` (local path not on disk), and
``over_budget`` (SVG > 150 KiB, raster > 350 KiB by default, matching
the shipped-asset budgets; ``--max-bytes`` overrides both). External
(``http``/``https``) and ``data:`` sources report no byte weight.
Fenced code blocks are skipped.

Usage:
    python3 tools/case_study_asset_audit.py FILE.md [...] | DIR [--json]
        [--max-bytes N]
Exit 0 all clean, 1 any flag, 2 bad input.
"""
import argparse
import json
import re
import sys
from pathlib import Path

_MD_IMG = re.compile(r"!\[([^\]]*)\]\(\s*([^\s)]+)(?:\s+\"[^\"]*\")?\s*\)")
_HTML_IMG = re.compile(r"<img\b[^>]*>", re.I)
_ATTR = re.compile(r"([A-Za-z-]+)\s*=\s*\"([^\"]*)\"")
_FENCE = re.compile(r"^(```+|~~~+)")
_BUDGETS = {".svg": 150 * 1024, ".png": 350 * 1024, ".jpg": 350 * 1024,
            ".jpeg": 350 * 1024, ".webp": 350 * 1024, ".gif": 350 * 1024,
            ".avif": 350 * 1024}


def _visible_lines(text):
    """Yield (lineno, line) outside fenced code blocks."""
    fence = None
    for lineno, line in enumerate(text.splitlines(), start=1):
        m = _FENCE.match(line.strip())
        if m:
            fence = None if fence and m.group(1)[0] == fence[0] else m.group(1)
            continue
        if fence is None:
            yield lineno, line


def extract_images(text):
    """Return [{line, alt, src, kind}] for markdown and HTML images."""
    found = []
    for lineno, line in _visible_lines(text):
        for m in _MD_IMG.finditer(line):
            found.append({"line": lineno, "alt": m.group(1), "src": m.group(2), "kind": "markdown"})
        for tag in _HTML_IMG.finditer(line):
            attrs = dict(_ATTR.findall(tag.group(0)))
            if "src" in attrs:
                found.append({"line": lineno, "alt": attrs.get("alt"), "src": attrs["src"],
                              "kind": "html"})
    return sorted(found, key=lambda e: e["line"])


def audit_file(path, max_bytes=None):
    """Return asset rows for one Markdown file."""
    path = Path(path)
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ValueError(f"{path}: {exc}") from exc
    rows = []
    for image in extract_images(text):
        src, alt = image["src"], image["alt"]
        row = {"file": str(path), "line": image["line"], "kind": image["kind"],
               "alt": alt, "src": src, "bytes": None, "flags": []}
        if not alt or not alt.strip():
            row["flags"].append("missing_alt")
        if src.startswith(("http://", "https://", "data:", "//")):
            row["flags"].append("external")
        else:
            target = (path.parent / src).resolve()
            if not target.is_file():
                row["flags"].append("missing_file")
            else:
                row["bytes"] = target.stat().st_size
                budget = max_bytes if max_bytes is not None else _BUDGETS.get(target.suffix.lower())
                if budget is not None and row["bytes"] > budget:
                    row["flags"].append("over_budget")
        rows.append(row)
    return rows


def summarize(rows):
    """Aggregate counts over audit rows."""
    return {"assets": len(rows), "total_bytes": sum(r["bytes"] or 0 for r in rows),
            "missing_alt": sum("missing_alt" in r["flags"] for r in rows),
            "missing_file": sum("missing_file" in r["flags"] for r in rows),
            "over_budget": sum("over_budget" in r["flags"] for r in rows)}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("targets", nargs="+", help="Markdown file(s) or directory (recursive *.md)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--max-bytes", type=int, default=None,
                    help="override per-type byte budgets (default: SVG 150 KiB, raster 350 KiB)")
    args = ap.parse_args(argv)
    paths = []
    for target in args.targets:
        p = Path(target)
        if p.is_dir():
            paths.extend(sorted(p.rglob("*.md")))
        elif p.is_file():
            paths.append(p)
        else:
            print(f"case_study_asset_audit: no such path: {target}", file=sys.stderr)
            return 2
    if not paths:
        print("case_study_asset_audit: no Markdown files found", file=sys.stderr)
        return 2
    try:
        rows = [row for p in paths for row in audit_file(p, max_bytes=args.max_bytes)]
    except ValueError as exc:
        print(f"case_study_asset_audit: {exc}", file=sys.stderr)
        return 2
    summary = summarize(rows)
    if args.json:
        print(json.dumps({"assets": rows, "summary": summary}, indent=2))
    else:
        for row in rows:
            size = f"{row['bytes']} bytes" if row["bytes"] is not None else "no local bytes"
            print(f"{row['file']}:{row['line']} {row['src']} — {size} flags={','.join(row['flags']) or 'ok'}")
        print(f"summary: {summary}")
    return 1 if summary["missing_alt"] or summary["missing_file"] or summary["over_budget"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
