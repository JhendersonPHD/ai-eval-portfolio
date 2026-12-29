#!/usr/bin/env python3
"""AST-based unused-import detector for Python scripts.

Scans .py files (or directories, recursively) and reports imported names
never referenced again in the module. Handles ``import x``, ``import x as
y``, ``import a.b`` (binds ``a``), ``from m import a as b``, skips
``__future__`` and ``import *`` (unresolvable), counts ``__all__``
entries as uses (re-exports), and resolves string annotations.

Optional ``--helpers`` also reports top-level functions never referenced
by any Name node in the same file (dunders and ``__all__`` entries
excluded).

Usage:
    python3 scripts/unused_import_detector.py <path>... [--json]
        [--helpers] [--ignore name,...] [--exclude GLOB,...] [--no-fail]

Exit 0 when clean, 1 when unused names found, 2 on parse/read error.
"""
from __future__ import annotations

import argparse
import ast
import fnmatch
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class ImportBinding:
    name: str          # bound local name
    module: str        # source module as written
    imported: str      # original imported name (for `from` imports)
    line: int


@dataclass
class FileReport:
    path: str
    unused_imports: list[ImportBinding] = field(default_factory=list)
    unused_helpers: list[str] = field(default_factory=list)
    parse_error: str = ""


def _bound_name(alias: ast.alias, kind: str) -> str:
    if alias.asname:
        return alias.asname
    if kind == "import":
        return alias.name.split(".")[0]
    return alias.name


def _collect_bindings(tree: ast.Module) -> list[ImportBinding]:
    bindings: list[ImportBinding] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                bindings.append(ImportBinding(
                    _bound_name(alias, "import"), alias.name, alias.name, node.lineno))
        elif isinstance(node, ast.ImportFrom):
            if node.module == "__future__" or node.level and node.module == "__future__":
                continue
            for alias in node.names:
                if alias.name == "*":
                    continue
                bindings.append(ImportBinding(
                    _bound_name(alias, "from"), node.module or "", alias.name, node.lineno))
    return bindings


def _all_entries(tree: ast.Module) -> set[str]:
    entries: set[str] = set()
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == "__all__" for t in node.targets
        ) and isinstance(node.value, (ast.List, ast.Tuple, ast.Set)):
            for elt in node.value.elts:
                if isinstance(elt, ast.Constant) and isinstance(elt.value, str):
                    entries.add(elt.value)
    return entries


def _used_names(tree: ast.Module) -> set[str]:
    used = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
    # String annotations (e.g. `def f(x: "SomeType")`) are not Name nodes.
    for node in ast.walk(tree):
        for attr in ("annotation", "returns"):
            value = getattr(node, attr, None)
            if isinstance(value, ast.Constant) and isinstance(value.value, str):
                try:
                    used |= {n.id for n in ast.walk(ast.parse(value.value, mode="eval"))
                             if isinstance(n, ast.Name)}
                except SyntaxError:
                    pass
    return used


def analyze_source(source: str, path: str = "<string>") -> FileReport:
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        return FileReport(path=path, parse_error=str(exc))
    used = _used_names(tree) | _all_entries(tree)
    report = FileReport(path=path)
    report.unused_imports = [b for b in _collect_bindings(tree) if b.name not in used]
    return report


def analyze_helpers(tree: ast.Module, used: set[str], all_entries: set[str]) -> list[str]:
    unused: list[str] = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if node.name.startswith("__") and node.name.endswith("__"):
                continue
            if node.name not in used and node.name not in all_entries:
                unused.append(node.name)
    return unused


def analyze_file(path: Path, *, helpers: bool, ignore: set[str]) -> FileReport:
    report = analyze_source(path.read_text(encoding="utf-8"), str(path))
    if report.parse_error or not helpers:
        return report
    tree = ast.parse(path.read_text(encoding="utf-8"))
    used = _used_names(tree) | _all_entries(tree)
    report.unused_helpers = [h for h in analyze_helpers(tree, used, _all_entries(tree))
                             if h not in ignore]
    report.unused_imports = [b for b in report.unused_imports if b.name not in ignore]
    return report


def collect_files(paths: list[Path], exclude: list[str]) -> list[Path]:
    files: list[Path] = []
    for p in paths:
        if p.is_dir():
            files.extend(sorted(f for f in p.rglob("*.py")
                                if not any(fnmatch.fnmatch(f.name, g) or
                                           fnmatch.fnmatch(str(f), g) for g in exclude)))
        elif p.is_file() and p.suffix == ".py":
            files.append(p)
    return files


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("paths", nargs="+", type=Path, help="files or directories to scan")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--helpers", action="store_true",
                    help="also report top-level functions never referenced in-file")
    ap.add_argument("--ignore", default="", help="comma-separated bound names to skip")
    ap.add_argument("--exclude", default="", help="comma-separated filename globs to skip")
    ap.add_argument("--no-fail", action="store_true", help="always exit 0 unless parse error")
    args = ap.parse_args(argv)

    ignore = {n.strip() for n in args.ignore.split(",") if n.strip()}
    exclude = [g.strip() for g in args.exclude.split(",") if g.strip()]
    files = collect_files(args.paths, exclude)
    if not files:
        print("unused_import_detector: no .py files found", file=sys.stderr)
        return 2

    reports = [analyze_file(f, helpers=args.helpers, ignore=ignore) for f in files]
    if args.json:
        print(json.dumps([{
            "path": r.path,
            "unused_imports": [{"name": b.name, "module": b.module,
                                "imported": b.imported, "line": b.line}
                               for b in r.unused_imports],
            "unused_helpers": r.unused_helpers,
            "parse_error": r.parse_error,
        } for r in reports], indent=2))
    else:
        for r in reports:
            for b in r.unused_imports:
                print(f"{r.path}:{b.line}: unused import {b.name} (from {b.module})")
            for h in r.unused_helpers:
                print(f"{r.path}: unused helper {h}()")
            if r.parse_error:
                print(f"{r.path}: parse error: {r.parse_error}", file=sys.stderr)

    if any(r.parse_error for r in reports):
        return 2
    if not args.no_fail and any(r.unused_imports or r.unused_helpers for r in reports):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
