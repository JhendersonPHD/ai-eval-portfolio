#!/usr/bin/env python3
"""Leak-hygiene preflight for reports/ artifacts (ft5 W384).

Local filesystem paths (/home/<user>/...) leaked into audit artifacts make
them machine-bound: a report that only resolves on one host cannot be
diffed, vendored, or replayed. This preflight fails the build on any
re-introduced leak so a future generator run cannot silently regress it.
Same pattern as lintr's absolute_path_linter (lax mode) and the vectle
"fail the build on absolute paths" doc-scan skill.

Laws asserted (schema ``l3-portfolio/leak-hygiene/v1``):
  L1  no ``/home/<user>/...`` absolute path in any reports/ artifact.
      Exempt only via ``reports/leak-allowlist.json`` (reason required).
  L2  every ``reports/*.json`` still parses (the W384 scrub corrupted nothing).
  L3  no scrub artifact: no ``/./`` path-dot segments in reports/ text.
      Deliberately NOT a doubled-slash law: base64 blobs, protocol-relative
      URLs and the ``//`` operator are legitimate report content.

CLI: ``python3 scripts/check_leak_hygiene.py [--root DIR] [--json]``
Exit 0 clean, 1 findings. Stdlib-only, read-only, network-free, hermetic.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/leak-hygiene/v1"
L1 = re.compile(r"/home/[A-Za-z0-9_.-]+")
L3_DOT = re.compile(r"/\./")
SKIP_DIRS = {"__pycache__", ".git", "node_modules"}


def _load_allowlist(root: Path) -> dict[str, str]:
    path = root / "leak-allowlist.json"
    if not path.is_file():
        return {}
    payload = json.loads(path.read_text())
    out: dict[str, str] = {}
    for entry in payload.get("allowlist", []):
        reason = str(entry.get("reason", "")).strip()
        out[str(entry.get("file", ""))] = reason
    return out


def _iter_artifacts(root: Path):
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if SKIP_DIRS & set(path.parts):
            continue
        yield path


def scan(root: Path) -> dict:
    allow = _load_allowlist(root)
    findings: list[dict] = []
    for path in _iter_artifacts(root):
        rel = str(path.relative_to(root))
        try:
            text = path.read_text()
        except UnicodeDecodeError:
            continue  # binary artifact: not a text surface
        for line_no, line in enumerate(text.splitlines(), 1):
            for match in L1.finditer(line):
                if rel in allow and allow[rel]:
                    continue
                findings.append(
                    {"law": "L1", "file": rel, "line": line_no,
                     "detail": match.group(0)})
            for match in L3_DOT.finditer(line):
                findings.append(
                    {"law": "L3", "file": rel, "line": line_no,
                     "detail": line[max(0, match.start() - 12):
                                    match.end() + 12]})
                break
        if path.suffix == ".json":
            try:
                json.loads(text)
            except json.JSONDecodeError as exc:
                findings.append(
                    {"law": "L2", "file": rel, "line": 0,
                     "detail": "%s at line %s" % (exc.msg, exc.lineno)})
    return {
        "schema": SCHEMA,
        "root": str(root),
        "allowlisted": sorted(allow),
        "findings": findings,
        "clean": not findings,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default="reports",
                    help="artifact directory (default: reports)")
    ap.add_argument("--json", action="store_true", help="emit the payload JSON")
    args = ap.parse_args(argv)
    payload = scan(Path(args.root))
    if args.json:
        print(json.dumps(payload, indent=2, sort_keys=True))
    else:
        for f in payload["findings"]:
            print("| %s | %s | line %s | %s |"
                  % (f["law"], f["file"], f["line"], f["detail"]))
        print("leak-hygiene: %s (%d findings, %d allowlisted)"
              % ("CLEAN" if payload["clean"] else "FINDINGS",
                 len(payload["findings"]), len(payload["allowlisted"])))
    return 0 if payload["clean"] else 1


if __name__ == "__main__":
    sys.exit(main())