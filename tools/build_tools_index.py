#!/usr/bin/env python3
"""Build a deterministic JSON catalog of tools/ from module docstrings (stdlib).

Scans ``tools/*.py`` (skipping ``test_*`` unless ``--include-tests``),
parses each file with :mod:`ast`, and emits one entry per tool: name,
repo-relative path, docstring summary (first line) and description
(remaining lines), whether it has a ``__main__`` guard, executable bit,
and byte size. Files that fail to parse get ``error`` and empty summary
instead of aborting the catalog. Output is sorted by name and
byte-stable for identical inputs (no timestamps).

Usage:
    python3 tools/build_tools_index.py [--tools-dir tools]
        [--output tools-index.json] [--include-tests]
        [--require-docstring]
Exit 0 ok, 1 if --require-docstring and any entry lacks a summary,
2 bad input.
"""
import argparse
import ast
import json
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


def _has_main_guard(tree):
    for node in ast.walk(tree):
        if isinstance(node, ast.If):
            test = ast.dump(node.test)
            if "__name__" in test and "__main__" in test:
                return True
    return False


def catalog_entry(path, repo_root):
    """Build one catalog entry for a .py file; never raises on parse errors."""
    data = path.read_bytes()
    entry = {"name": path.stem, "path": str(path.relative_to(repo_root)),
             "executable": bool(os.stat(path).st_mode & 0o111),
             "size_bytes": len(data), "summary": "", "description": "",
             "has_main": False}
    try:
        tree = ast.parse(data.decode("utf-8"), filename=str(path))
    except (SyntaxError, UnicodeDecodeError) as exc:
        entry["error"] = f"{type(exc).__name__}: {exc}"
        return entry
    entry["has_main"] = _has_main_guard(tree)
    doc = ast.get_docstring(tree)
    if doc:
        lines = [line.strip() for line in doc.strip().splitlines()]
        lines = [line for line in lines if line]
        if lines:
            entry["summary"] = lines[0]
            entry["description"] = "\n".join(lines[1:])
    return entry


def build_index(tools_dir, repo_root=None, include_tests=False):
    """Return sorted catalog entries for every .py file in tools_dir."""
    tools_dir = Path(tools_dir)
    repo_root = Path(repo_root) if repo_root else tools_dir.parent
    entries = []
    for path in sorted(tools_dir.glob("*.py")):
        if not include_tests and path.name.startswith("test_"):
            continue
        entries.append(catalog_entry(path, repo_root))
    return entries


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--tools-dir", default=str(REPO / "tools"))
    ap.add_argument("--output", help="write JSON here (default: stdout)")
    ap.add_argument("--include-tests", action="store_true")
    ap.add_argument("--require-docstring", action="store_true",
                    help="exit 1 if any entry lacks a summary")
    args = ap.parse_args(argv)
    if not Path(args.tools_dir).is_dir():
        print(f"build_tools_index: no such directory: {args.tools_dir}", file=sys.stderr)
        return 2
    entries = build_index(args.tools_dir, include_tests=args.include_tests)
    payload = json.dumps(entries, indent=2, sort_keys=True) + "\n"
    if args.output:
        Path(args.output).write_text(payload)
    else:
        print(payload, end="")
    if args.require_docstring and any(not e["summary"] for e in entries):
        print("build_tools_index: missing docstring in: "
              + ", ".join(e["name"] for e in entries if not e["summary"]),
              file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
