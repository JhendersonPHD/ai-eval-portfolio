#!/usr/bin/env python3
"""Large-tracked-file scanner: flag binary/JSON artifacts over byte thresholds.

Scans a directory tree (skipping .git) or, with --git, the files listed by
`git ls-files --cached` in a repo. Each file is classified:
  binary  NUL byte in first 8 KiB or not valid UTF-8
  json    .json/.jsonl extension (checked before binary, JSON is text)
  other   everything else

Thresholds (bytes, all configurable):
  --max-bytes        general/other files        (default 1048576 = 1 MiB)
  --json-max-bytes   JSON artifacts             (default 524288 = 512 KiB)
  --binary-max-bytes binary artifacts           (default 262144 = 256 KiB)

Exit 1 if any file exceeds its class threshold, else 0. --json emits a
machine-readable report sorted by size descending.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from fnmatch import fnmatch
from pathlib import Path

SCHEMA = "continuous/large-files/v1"
_SNIFF = 8192
_JSON_SUFFIXES = {".json", ".jsonl"}


def classify(path: Path) -> str:
    if path.suffix.lower() in _JSON_SUFFIXES:
        return "json"
    try:
        with path.open("rb") as fh:
            head = fh.read(_SNIFF)
    except OSError:
        return "other"
    if b"\x00" in head:
        return "binary"
    try:
        head.decode("utf-8")
    except UnicodeDecodeError:
        return "binary"
    return "other"


def threshold_for(kind: str, max_bytes: int, json_max: int, binary_max: int) -> int:
    return {"json": json_max, "binary": binary_max}.get(kind, max_bytes)


def collect(root: Path, use_git: bool, excludes: list[str]) -> list[Path]:
    if use_git:
        out = subprocess.run(["git", "-C", str(root), "ls-files", "--cached"],
                             capture_output=True, text=True, check=True)
        candidates = [root / line for line in out.stdout.splitlines() if line]
    else:
        candidates = [p for p in root.rglob("*") if p.is_file() and ".git" not in p.parts]
    return [p for p in candidates
            if p.is_file() and not any(fnmatch(p.relative_to(root).as_posix(), pat) for pat in excludes)]
def scan(root: Path, max_bytes: int, json_max: int, binary_max: int,
         use_git: bool = False, excludes: list[str] | None = None) -> dict:
    files = collect(root, use_git, excludes or [])
    flagged = []
    for path in files:
        size = path.stat().st_size
        kind = classify(path)
        limit = threshold_for(kind, max_bytes, json_max, binary_max)
        if size > limit:
            flagged.append({"path": path.relative_to(root).as_posix(), "kind": kind,
                            "size_bytes": size, "threshold_bytes": limit,
                            "over_by": size - limit})
    flagged.sort(key=lambda f: -f["size_bytes"])
    return {"schema": SCHEMA, "root": str(root), "scanned": len(files),
            "flagged": flagged, "counts": {k: sum(1 for f in flagged if f["kind"] == k)
                                           for k in ("binary", "json", "other")}}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Flag large binary/JSON/other files over byte thresholds")
    p.add_argument("root", nargs="?", default=".", help="directory to scan (default: .)")
    p.add_argument("--max-bytes", type=int, default=1048576)
    p.add_argument("--json-max-bytes", type=int, default=524288)
    p.add_argument("--binary-max-bytes", type=int, default=262144)
    p.add_argument("--git", action="store_true", help="scan only `git ls-files --cached`")
    p.add_argument("--exclude", action="append", default=[], help="fnmatch glob, repeatable")
    p.add_argument("--json", action="store_true")
    args = p.parse_args(argv)
    root = Path(args.root).resolve()
    if not root.is_dir():
        print(f"error: not a directory: {root}", file=sys.stderr)
        return 2
    try:
        result = scan(root, args.max_bytes, args.json_max_bytes, args.binary_max_bytes, args.git, args.exclude)
    except (subprocess.CalledProcessError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        for f in result["flagged"]:
            print(f"{f['path']}: {f['kind']} {f['size_bytes']} > {f['threshold_bytes']} (+{f['over_by']})")
        print(f"scanned={result['scanned']} flagged={len(result['flagged'])} "
              f"binary={result['counts']['binary']} json={result['counts']['json']} other={result['counts']['other']}")
    return 1 if result["flagged"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
