#!/usr/bin/env python3
"""check_jsonld.py — JSON-LD structured-data syntax & required-field checker (wave 306).

Law: every ``<script type="application/ld+json">`` block in the target HTML
files must (a) be valid JSON and non-empty, and (b) carry the required
JSON-LD fields on every document-level node:

  * ``@context`` — required on each TOP-LEVEL node (a top-level object, or
    each element when the top level is a JSON array; JSON-LD has no other
    place to put it there).
  * ``@type`` — required on every document-level node: top-level objects,
    array items, and objects inside ``@graph`` (``@graph`` children inherit
    context, so they need ``@type`` only).

Deep descendants of a top-level object are NOT node-checked (their shape is
vocabulary law, not syntax law). ``@type`` may be a string or a list.

Kinds (violation = {file, line, kind, detail}, sorted by (file, line, kind)):
  invalid_json     — json.JSONDecodeError on the block body
  empty_block      — the block body is blank/whitespace only
  missing_context  — top-level node without @context
  missing_type     — document-level node without @type
  read_error       — file could not be read/decoded

Exit codes: 0 clean · 2 violations · 1 usage/read error.
Flags: --root DIR (default repo/site), --include GLOB, --exclude GLOB
       (repeatable), --json.
Importable: extract_blocks(text), check_block(raw), scan(root, includes, excludes).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DEFAULT_ROOT = REPO / "site"

_SCRIPT_RE = re.compile(
    r"""<script\b[^>]*\btype=["']application/ld\+json["'][^>]*>(.*?)</script>""",
    re.I | re.S,
)


def extract_blocks(text: str) -> list[tuple[int, str]]:
    """Return (line_of_script_tag, block_body) for every ld+json block."""
    out: list[tuple[int, str]] = []
    for m in _SCRIPT_RE.finditer(text):
        line = text.count("\n", 0, m.start()) + 1
        out.append((line, m.group(1)))
    return out


def _document_nodes(data) -> list[tuple[object, bool]]:
    """Document-level nodes: (node, needs_context)."""
    out: list[tuple[object, bool]] = []
    if isinstance(data, list):
        for item in data:
            if isinstance(item, dict):
                out.append((item, True))
    elif isinstance(data, dict):
        out.append((data, True))
        graph = data.get("@graph")
        if isinstance(graph, list):
            for item in graph:
                if isinstance(item, dict):
                    out.append((item, False))
    return out


def check_block(raw: str) -> list[tuple[str, str]]:
    """Return [(kind, detail)] for one ld+json block body."""
    if not raw.strip():
        return [("empty_block", "empty application/ld+json block")]
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        return [("invalid_json", f"{exc.msg} (line {exc.lineno} col {exc.colno})")]
    found: list[tuple[str, str]] = []
    for idx, (node, needs_context) in enumerate(_document_nodes(data)):
        where = f"node {idx}"
        if needs_context and "@context" not in node:
            found.append(("missing_context", f"{where} has no @context"))
        if "@type" not in node:
            found.append(("missing_type", f"{where} has no @type"))
    return found

def scan(root: Path, includes: list[str] | None = None,
         excludes: list[str] | None = None) -> dict:
    import fnmatch

    includes = includes or ["*.html"]
    excludes = excludes or []
    violations: list[dict] = []
    files = blocks = 0
    read_errors = 0
    for path in sorted(root.rglob("*.html")):
        rel = path.relative_to(root)
        if any(fnmatch.fnmatch(rel.as_posix(), g) for g in excludes):
            continue
        if not any(fnmatch.fnmatch(rel.as_posix(), g) for g in includes):
            continue
        files += 1
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            read_errors += 1
            violations.append({"file": str(rel), "line": 0,
                               "kind": "read_error", "detail": str(exc)})
            continue
        for line, raw in extract_blocks(text):
            blocks += 1
            for kind, detail in check_block(raw):
                violations.append({"file": str(rel), "line": line,
                                   "kind": kind, "detail": detail})
    violations.sort(key=lambda v: (v["file"], v["line"], v["kind"]))
    by_kind: dict[str, int] = {}
    for v in violations:
        by_kind[v["kind"]] = by_kind.get(v["kind"], 0) + 1
    return {"files": files, "blocks": blocks, "read_errors": read_errors,
            "violations": violations, "by_kind": by_kind}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    ap.add_argument("--include", action="append", default=[])
    ap.add_argument("--exclude", action="append", default=[])
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    if not args.root.is_dir():
        print(f"check_jsonld: root not a directory: {args.root}", file=sys.stderr)
        return 1
    payload = scan(args.root, args.include, args.exclude)
    if args.json:
        print(json.dumps(payload, indent=1))
    else:
        for v in payload["violations"]:
            print(f"{v['file']}:{v['line']}: {v['kind']}: {v['detail']}")
        print(f"\n{payload['files']} files scanned, "
              f"{payload['blocks']} ld+json blocks checked, "
              f"{len(payload['violations'])} violations "
              f"({json.dumps(payload['by_kind'], sort_keys=True)})")
    return 2 if payload["violations"] else 0


if __name__ == "__main__":
    sys.exit(main())