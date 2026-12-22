#!/usr/bin/env python3
"""check_md_code_blocks.py — README/Markdown fenced code-block syntax checker (et6 wave 290).

Parses every non-hidden ``*.md`` under the portfolio root and verifies the
fenced blocks the docs promise actually parse (mission: searchable flagship
programs — README code samples are the entry points users copy):

  python class  info-string token in {python, py, python3, py3}
                → block body must satisfy ``ast.parse`` (syntax only)
  json class    info-string token == "json"
                → block body must satisfy ``json.loads``

Other info strings (bash, text, yaml, …) and bare fences are counted but
NOT parsed — the task contract is the Python/JSON classes. Info-string
tokens follow CommonMark (first word of the fence info; e.g.
````python title="x"`` is a python block — talk.commonmark.org fence-info
thread). Fence grammar is backtick-only and single-level (a bare ```` ``` ````
line closes the open block; ``~~~`` fences are plain text — documented
simplification, pinned by tests).

Violation kinds (shape ``{file, line, kind, detail}``, ``line`` = 1-based
opening-fence line, sorted ``(file, line, kind)``):

  python_error    ast.parse rejected the block (detail: msg + block line/offset)
  json_error      json.loads rejected the block (detail: parser message)
  unclosed_fence  a fence never closes before EOF (detail carries info string)

Contract mirrors the siblings (wave 282 check_internal_links, wave 283
validate_eval_runs, wave 285/288 check_dup_json_keys, wave 289
check_svg_charts):

  rc 0  clean            rc 2  >=1 violation            rc 1  usage / IO

  --json   {root, includes, excludes, files, blocks, checked,
            by_lang, violations, by_kind}
  --root   directory to scan (default: portfolio root, CWD-independent)
  --include GLOB / --exclude GLOB  repeatable fnmatch globs over
           root-relative POSIX paths (``*`` crosses ``/``; wave-288 law).

Stdlib only, read-only, deterministic.
"""
from __future__ import annotations

import argparse
import ast
import fnmatch
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

DEFAULT_ROOT = Path(__file__).resolve().parents[1]  # portfolio root

_FENCE_RE = re.compile(r"^\s*(`{3,})(.*)$")
_PY_TOKENS = {"python", "py", "python3", "py3"}
_JSON_TOKENS = {"json"}


def _info_token(info: str) -> str:
    """First word of a fence info string (CommonMark), lowercased."""
    parts = info.strip().split()
    return parts[0].lower() if parts else ""


def scan_text(text: str, fname: str) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    """Return (violations, by_lang counts) for one Markdown text.

    ``by_lang`` counts EVERY fenced block by info token (empty token for a
    bare fence); ``violations`` only the python/json classes + unclosed.
    """
    violations: List[Dict[str, Any]] = []
    by_lang: Dict[str, int] = {}
    lines = text.splitlines()
    open_line = -1          # 1-based fence line, -1 = closed
    open_token = ""
    open_ticks = 0
    body: List[str] = []

    def close_block(end_line: int) -> None:
        tok = open_token
        src = "\n".join(body)
        if tok in _PY_TOKENS:
            try:
                ast.parse(src)
            except SyntaxError as e:
                violations.append({
                    "file": fname,
                    "line": open_line,
                    "kind": "python_error",
                    "detail": f"{e.msg} (block line {e.lineno}, offset {e.offset})",
                })
        elif tok in _JSON_TOKENS:
            try:
                json.loads(src)
            except json.JSONDecodeError as e:
                violations.append({
                    "file": fname,
                    "line": open_line,
                    "kind": "json_error",
                    "detail": f"{e.msg} (char {e.pos})",
                })
        del end_line

    for i, ln in enumerate(lines, start=1):
        m = _FENCE_RE.match(ln)
        if m:
            ticks, info = m.group(1), m.group(2)
            if open_line >= 0:
                # bare fence (no info) closes; fenced content may itself
                # carry fence-looking lines (single-level law, pinned)
                if not info.strip():
                    close_block(i)
                    open_line, open_token, open_ticks = -1, "", 0
                    body = []
                else:
                    body.append(ln)
                continue
            open_line, open_token, open_ticks, body = i, _info_token(info), len(ticks), []
            by_lang[open_token] = by_lang.get(open_token, 0) + 1
            continue
        if open_line >= 0:
            body.append(ln)

    if open_line >= 0:  # EOF with an open fence
        close_block(len(lines))
        violations.append({
            "file": fname,
            "line": open_line,
            "kind": "unclosed_fence",
            "detail": f"info={open_token!r} open at EOF",
        })

    violations.sort(key=lambda v: (v["file"], v["line"], v["kind"]))
    return violations, dict(sorted(by_lang.items()))


def iter_md(
    root: Path,
    includes: Optional[List[str]] = None,
    excludes: Optional[List[str]] = None,
) -> List[Path]:
    """All non-hidden ``*.md`` under ``root`` (recursive), sorted.

    ``includes``/``excludes``: fnmatch globs over root-relative POSIX paths
    (``*`` crosses ``/``); a file survives iff it matches ≥1 include (or no
    include given) and no exclude.
    """
    inc = includes or []
    exc = excludes or []
    out: List[Path] = []
    if not root.is_dir():
        return out
    for p in root.rglob("*.md"):
        if any(
            part.startswith(".") or part == "node_modules"
            for part in p.relative_to(root).parts
        ):
            continue
        rel = p.relative_to(root).as_posix()
        if inc and not any(fnmatch.fnmatchcase(rel, g) for g in inc):
            continue
        if any(fnmatch.fnmatchcase(rel, g) for g in exc):
            continue
        if p.is_file():
            out.append(p)
    out.sort()
    return out


def scan(
    root: Path,
    includes: Optional[List[str]] = None,
    excludes: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Scan ``root/**/*.md`` read-only; return the measurement dict."""
    files = iter_md(root, includes, excludes)
    violations: List[Dict[str, Any]] = []
    blocks = checked = 0
    by_lang: Dict[str, int] = {}
    for fp in files:
        rel = fp.relative_to(root).as_posix()
        try:
            text = fp.read_text(encoding="utf-8", errors="replace")
        except OSError:
            violations.append({"file": rel, "line": 0, "kind": "read_error",
                               "detail": "unreadable"})
            continue
        vs, bl = scan_text(text, rel)
        violations.extend(vs)
        for tok, n in bl.items():
            by_lang[tok] = by_lang.get(tok, 0) + n
        blocks += sum(bl.values())
        checked += bl.get("python", 0) + bl.get("py", 0) + bl.get("python3", 0) \
            + bl.get("py3", 0) + bl.get("json", 0)
    violations.sort(key=lambda v: (v["file"], v["line"], v["kind"]))
    vkind: Dict[str, int] = {}
    for v in violations:
        vkind[v["kind"]] = vkind.get(v["kind"], 0) + 1
    return {
        "root": str(root),
        "includes": list(includes or []),
        "excludes": list(excludes or []),
        "files": len(files),
        "blocks": blocks,
        "checked": checked,
        "by_lang": dict(sorted(by_lang.items())),
        "violations": violations,
        "by_kind": dict(sorted(vkind.items())),
    }


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument(
        "--root", type=Path, default=DEFAULT_ROOT,
        help="markdown root (default: portfolio root)",
    )
    ap.add_argument("--json", action="store_true", help="print the JSON payload")
    ap.add_argument(
        "--include", action="append", default=[], metavar="GLOB",
        help="repeatable; scan only root-relative paths matching this "
        "fnmatch glob (* crosses /)",
    )
    ap.add_argument(
        "--exclude", action="append", default=[], metavar="GLOB",
        help="repeatable; drop root-relative paths matching this fnmatch glob",
    )
    args = ap.parse_args(argv)
    if not args.root.is_dir():
        print(f"not a directory: {args.root}", file=sys.stderr)
        return 1
    result = scan(args.root, args.include, args.exclude)
    if args.json:
        print(json.dumps(result, indent=1))
    else:
        for v in result["violations"]:
            print(f"{v['file']}:{v['line']}: {v['kind']}: {v['detail']}")
        print(
            f"files={result['files']} blocks={result['blocks']} "
            f"checked={result['checked']} violations={len(result['violations'])} "
            f"by_kind={result['by_kind']}"
        )
    return 2 if result["violations"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
