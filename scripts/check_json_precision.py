#!/usr/bin/env python3
"""check_json_precision.py — NaN/Infinity & numeric-precision linter for JSON/JSONL eval artifacts.

Wave-299 et6 l7 repo hygiene. Pure stdlib (``re``/``json`` only, zero deps,
read-only): scans every non-hidden ``*.json`` and ``*.jsonl`` under a target
directory and reports (a) bare NaN/Infinity tokens — the python-json
extension to RFC 8259 — (b) numeric tokens overflowing float, and (c)
fractional-digit precision noise beyond ``--max-decimals``.

Laws (pinned by test_check_json_precision.py):
  * RFC 8259 law — bare ``NaN``/``Infinity``/``-Infinity`` tokens are NOT
    spec JSON (datatracker.ietf.org/doc/html/rfc8259; python's json accepts
    them via parse_constant) → kinds ``nan`` / ``infinity``. String interiors
    are exempt (a ``"NaN"`` string value is clean).
  * overflow law — a numeric token whose ``float()`` overflows (``1e400``,
    a 400-digit integer) → kind ``infinity`` with "overflow" in the detail.
  * excess-precision law — fractional digits > ``--max-decimals`` (default
    6) → kind ``excess_precision``. Trailing zeros COUNT (simple law,
    documented); exponent form counts the digits before ``e``/``E``;
    integers are never flagged.
  * line law — violation ``line`` = the token's line (``.json`` included);
    structural ``parse_error`` carries the decoder's lineno for ``.json``
    and the failing line's number for ``.jsonl``. JSONL blank/whitespace-only
    lines are skipped (no kind).
  * w290 hidden-dir skip; w288 repeatable ``--include``/``--exclude`` fnmatch
    over root-relative POSIX paths (``*`` crosses ``/``).
  * rc law — 0 clean / 2 violations / 1 usage-IO (root not a directory).
    ``--json`` prints the payload; default prints a human summary.
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import math
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

_NUM = re.compile(
    r"NaN|-?Infinity|[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")
_STR = re.compile(r'"(?:[^"\\]|\\.)*"')


def _rel(path: Path, root: Path) -> str:
    """Root-relative POSIX path of ``path`` under ``root`` (fallback: absolute)."""
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.as_posix()


def _frac_digits(tok: str) -> int:
    """Fractional-digit count of a numeric token (0 for integers)."""
    if "." not in tok:
        return 0
    body = tok.split("e")[0].split("E")[0]
    return len(body.split(".")[1])


def scan_line(line: str, rel: str, lineno: int, max_decimals: int,
              out: List[Dict[str, Any]]) -> None:
    """Append the numeric-token violations found on one line to ``out``."""
    masked = _STR.sub(lambda m: " " * len(m.group(0)), line)
    for m in _NUM.finditer(masked):
        tok = m.group(0)
        if tok == "NaN":
            out.append({"file": rel, "line": lineno, "kind": "nan",
                        "token": tok,
                        "detail": "bare NaN literal (python-json extension, "
                                  "not RFC 8259)"})
        elif tok in ("Infinity", "-Infinity"):
            out.append({"file": rel, "line": lineno, "kind": "infinity",
                        "token": tok,
                        "detail": "bare %s literal (python-json extension, "
                                  "not RFC 8259)" % tok})
            continue
        frac = _frac_digits(tok)
        if frac > max_decimals:
            out.append({"file": rel, "line": lineno,
                        "kind": "excess_precision", "token": tok,
                        "detail": "%d fractional digits > max %d: %s"
                                  % (frac, max_decimals, tok)})
        try:
            val = float(tok)
        except OverflowError:
            val = math.inf
        if math.isinf(val):
            out.append({"file": rel, "line": lineno, "kind": "infinity",
                        "token": tok,
                        "detail": "%s overflows float to Infinity" % tok})


def check_text(text: str, rel: str, suffix: str, max_decimals: int
               ) -> List[Dict[str, Any]]:
    """Line-scan + structurally parse one file's text."""
    out: List[Dict[str, Any]] = []
    lines = text.splitlines()
    if suffix == ".jsonl":
        for i, line in enumerate(lines, 1):
            if not line.strip():
                continue  # JSONL blank-line law: skipped, no kind
            scan_line(line, rel, i, max_decimals, out)
            try:
                json.loads(line)
            except ValueError as exc:
                out.append({"file": rel, "line": i, "kind": "parse_error",
                            "token": None, "detail": str(exc)})
    else:
        for i, line in enumerate(lines, 1):
            scan_line(line, rel, i, max_decimals, out)
        try:
            json.loads(text)
        except ValueError as exc:
            out.append({"file": rel, "line": exc.lineno or 1,
                        "kind": "parse_error", "token": None,
                        "detail": str(exc)})
    return out


def iter_files(root: Path, includes: List[str],
               excludes: List[str]) -> List[Path]:
    """Non-hidden ``*.json``/``*.jsonl`` under root, include/exclude filtered.

    Sorted for determinism; w290 hidden law; w288 glob law.
    """
    out: List[Path] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.suffix not in (".json", ".jsonl"):
            continue
        rel = _rel(path, root)
        if any(p.startswith(".") for p in Path(rel).parts):
            continue
        if includes and not any(fnmatch.fnmatch(rel, pat)
                                for pat in includes):
            continue
        if excludes and any(fnmatch.fnmatch(rel, pat) for pat in excludes):
            continue
        out.append(path)
    return out


def scan(root: Path, includes: List[str], excludes: List[str],
         max_decimals: int = 6) -> Dict[str, Any]:
    """Scan the tree; return the full payload dict (see test keys)."""
    violations: List[Dict[str, Any]] = []
    files = json_files = jsonl_files = 0
    for path in iter_files(root, includes, excludes):
        files += 1
        rel = _rel(path, root)
        if path.suffix == ".json":
            json_files += 1
        else:
            jsonl_files += 1
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            violations.append({"file": rel, "line": 1, "kind": "read_error",
                               "token": None, "detail": str(exc)})
            continue
        violations.extend(check_text(text, rel, path.suffix, max_decimals))
    violations.sort(key=lambda v: (v["file"], v["line"], v["kind"],
                                   v["token"] or ""))
    by_kind: Dict[str, int] = {}
    for v in violations:
        by_kind[v["kind"]] = by_kind.get(v["kind"], 0) + 1
    return {
        "root": str(root),
        "includes": list(includes),
        "excludes": list(excludes),
        "max_decimals": max_decimals,
        "files": files,
        "json_files": json_files,
        "jsonl_files": jsonl_files,
        "violations": violations,
        "by_kind": dict(sorted(by_kind.items())),
    }


def build_parser() -> argparse.ArgumentParser:
    """Build the argparse parser (flags law: every flag carries help)."""
    p = argparse.ArgumentParser(
        prog="check_json_precision.py",
        description="Lint JSON/JSONL eval artifacts for bare NaN/Infinity "
                    "(RFC 8259 extension) and excess fractional-digit "
                    "precision noise.",
        epilog="rc 0 clean · rc 2 violations · rc 1 usage/IO. "
               "W299 et6 l7 repo hygiene.",
    )
    p.add_argument("root", nargs="?", default=".",
                   help="target directory (default: cwd)")
    p.add_argument("--max-decimals", type=int, default=6, metavar="N",
                   help="max fractional digits per number (default: 6)")
    p.add_argument("--include", action="append", default=[], metavar="GLOB",
                   help="keep files whose root-relative path matches GLOB "
                        "(repeatable; w288 glob law)")
    p.add_argument("--exclude", action="append", default=[], metavar="GLOB",
                   help="drop files whose root-relative path matches GLOB "
                        "(repeatable; w288 glob law)")
    p.add_argument("--json", action="store_true",
                   help="print the full JSON payload instead of the human "
                        "summary")
    return p


def main(argv: Optional[List[str]] = None) -> int:
    """CLI entry: scan ``root``; print payload or human summary; return rc."""
    args = build_parser().parse_args(argv)
    root = Path(args.root)
    if not root.is_dir():
        print(f"check_json_precision: root not a directory: {root}",
              file=sys.stderr)
        return 1
    payload = scan(root, args.include, args.exclude, args.max_decimals)
    if args.json:
        print(json.dumps(payload, indent=1))
    else:
        print("check_json_precision: %d files (json %d, jsonl %d) · %d "
              "violations" % (payload["files"], payload["json_files"],
                              payload["jsonl_files"],
                              len(payload["violations"])))
        for v in payload["violations"]:
            print("%s:%d: %s: %s" % (v["file"], v["line"], v["kind"],
                                     v["detail"]))
        if payload["by_kind"]:
            print("by kind: " + ", ".join("%s=%d" % kv
                                          for kv in
                                          payload["by_kind"].items()))
    return 2 if payload["violations"] else 0


if __name__ == "__main__":
    sys.exit(main())