#!/usr/bin/env python3
"""JSONL malformed-line & schema-key checker (et6 wave-296).

Validates every ``*.jsonl`` file under a root line-by-line against the
JSON Lines law (jsonlines.org, cited): the file is UTF-8, each line is one
valid JSON value, ``\\n`` separates records (``\\r\\n`` works — ``\\r`` is
trailing whitespace), an empty file is valid, and a missing final newline
is fine.  A blank line is NOT a valid record ("null is a valid value but a
blank line is not" — jsonlines.org), so it is flagged, not skipped.

This checker enforces the fleet object-record NDJSON convention: every
record must be a JSON OBJECT (the spec also permits arrays/scalars, but all
27 corpus files are object-per-line).  Optional ``--require-key KEY``
(repeatable) adds the schema law: each record must carry a non-null,
non-blank value for the key (``key_missing`` / ``key_empty``).

Kinds: ``parse_error`` (json.loads failure, message in detail),
``not_object`` (non-object JSON value; detail names the type),
``blank_line`` (strict spec law), ``key_missing`` / ``key_empty`` (schema
law; empty = null, "" or whitespace-only string), ``read_error`` (file
level, line 1).  Violations are ``{file, line, kind, detail}`` sorted by
(file, line, kind).  rc: 0 clean / 2 violations / 1 usage-IO.

Laws inherited: hidden-dir skip (w290), ``--include``/``--exclude``
fnmatch over root-relative POSIX paths (w288), CWD-independent default
root, read-only, deterministic, stdlib-only.
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO = Path(__file__).resolve().parents[1]  # portfolio root

KINDS = ("parse_error", "not_object", "blank_line",
         "key_missing", "key_empty", "read_error")


def check_line(text: str, lineno: int,
               required_keys: Tuple[str, ...] = ()
               ) -> List[Dict[str, Any]]:
    """Violations for one JSONL line (``lineno`` is 1-based).

    A blank line is a ``blank_line`` violation and yields no further
    checks; an unparseable line is ``parse_error``; a non-object value is
    ``not_object``; an object is checked against ``required_keys``
    (``key_missing`` when absent, ``key_empty`` when null/blank string).
    """
    out: List[Dict[str, Any]] = []

    def viol(kind: str, detail: str) -> None:
        out.append({"line": lineno, "kind": kind, "detail": detail})

    if not text.strip():
        viol("blank_line", "blank line is not a valid JSONL record")
        return out
    try:
        value = json.loads(text)
    except json.JSONDecodeError as exc:
        viol("parse_error", f"{exc.msg} (line {lineno} column {exc.colno})")
        return out
    except ValueError as exc:  # pragma: no cover — JSONDecodeError covers
        viol("parse_error", str(exc))
        return out
    if not isinstance(value, dict):
        viol("not_object",
             f"record is a {type(value).__name__}, not an object "
             f"(object-record NDJSON convention)")
        return out
    for key in required_keys:
        if key not in value:
            viol("key_missing", f"missing required key {key!r}")
            continue
        val = value[key]
        if val is None or (isinstance(val, str) and not val.strip()):
            viol("key_empty", f"required key {key!r} has an empty value")
    return out


def scan_text(text: str, fname: str,
              required_keys: Tuple[str, ...] = ()
              ) -> Tuple[List[Dict[str, Any]], int, int]:
    """Scan one JSONL document; return (violations, lines, records).

    ``lines`` counts non-blank lines (parse attempts); ``records`` counts
    object records that passed the schema law.
    """
    violations: List[Dict[str, Any]] = []
    lines = 0
    records = 0
    for lineno, text in enumerate(text.splitlines(), 1):
        found = check_line(text, lineno, required_keys)
        for v in found:
            violations.append({"file": fname, **v})
        if text.strip():
            lines += 1
            if not found:
                records += 1
    return violations, lines, records


def _rel(path: Path, root: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.as_posix()


def iter_files(root: Path, includes: List[str],
               excludes: List[str]) -> List[Path]:
    """Non-hidden ``*.jsonl`` files under root, include/exclude filtered."""
    out: List[Path] = []
    for path in sorted(root.rglob("*.jsonl")):
        if not path.is_file():
            continue
        rel = _rel(path, root)
        if any(part.startswith(".") for part in path.relative_to(root).parts):
            continue
        if includes and not any(fnmatch.fnmatch(rel, pat)
                                for pat in includes):
            continue
        if excludes and any(fnmatch.fnmatch(rel, pat) for pat in excludes):
            continue
        out.append(path)
    return out


def scan(root: Path, includes: List[str], excludes: List[str],
         required_keys: Tuple[str, ...] = ()) -> Dict[str, Any]:
    """Scan the tree; return the full ``--json`` payload dict."""
    violations: List[Dict[str, Any]] = []
    lines = records = 0
    files = 0
    for path in iter_files(root, includes, excludes):
        files += 1
        rel = _rel(path, root)
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            violations.append({"file": rel, "line": 1, "kind": "read_error",
                               "detail": str(exc)})
            continue
        found, flines, frecords = scan_text(text, rel, required_keys)
        violations.extend(found)
        lines += flines
        records += frecords
    violations.sort(key=lambda v: (v["file"], v["line"], v["kind"]))
    by_kind: Dict[str, int] = {}
    for v in violations:
        by_kind[v["kind"]] = by_kind.get(v["kind"], 0) + 1
    return {"root": str(root), "includes": list(includes),
            "excludes": list(excludes), "files": files, "lines": lines,
            "records": records, "violations": violations,
            "by_kind": dict(sorted(by_kind.items())),
            "required_keys": list(required_keys)}


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Validate JSONL files line-by-line: parse integrity, "
                    "object-record convention, optional required-key schema.",
        epilog="Laws: jsonlines.org (one JSON value per line; a blank line "
               "is not a record); rc 0 clean / 2 violations / 1 usage-IO. "
               "W296.",
    )
    p.add_argument("root", nargs="?", default=None,
                   help="root to scan (default: the portfolio root)")
    p.add_argument("--json", action="store_true",
                   help="emit the full payload as JSON on stdout")
    p.add_argument("--require-key", action="append", default=[],
                   metavar="KEY",
                   help="schema law: every record must carry a non-empty "
                        "value for KEY (repeatable)")
    p.add_argument("--include", action="append", default=[], metavar="GLOB",
                   help="keep files whose root-relative path matches GLOB "
                        "(repeatable; w288 law)")
    p.add_argument("--exclude", action="append", default=[], metavar="GLOB",
                   help="drop files whose root-relative path matches GLOB "
                        "(repeatable; w288 law)")
    return p


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    root = Path(args.root) if args.root else REPO
    if not root.is_dir():
        print(f"check_jsonl_records: root not a directory: {root}",
              file=sys.stderr)
        return 1
    payload = scan(root, args.include, args.exclude,
                   tuple(args.require_key))
    if args.json:
        print(json.dumps(payload, indent=1, sort_keys=False))
    else:
        for v in payload["violations"]:
            print(f"{v['file']}:{v['line']}: {v['kind']}: {v['detail']}")
        print(f"files={payload['files']} lines={payload['lines']} "
              f"records={payload['records']} "
              f"violations={len(payload['violations'])} "
              f"by_kind={payload['by_kind']}")
    return 0 if not payload["violations"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
