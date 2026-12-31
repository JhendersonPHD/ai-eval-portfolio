#!/usr/bin/env python3
"""Verify benchmark fixture files against a checksum manifest.

Manifest: JSON object ``{relative_path: {"sha256": hex, "md5": hex}}``
(or bare ``{relative_path: hex}`` = sha256). Paths resolve against
``--root`` (default: the manifest's directory). Missing files, bad
hex, and mismatches are reported per entry; rc 0 iff all entries
match, 1 on any mismatch/missing, 2 on usage/parse errors.
``--json`` emits ``{schema, root, entries, ok, n, n_ok}``.
Schema ``continuous/fixture-checksum/v1``.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

SCHEMA = "continuous/fixture-checksum/v1"
_ALGOS = {"sha256": hashlib.sha256, "md5": hashlib.md5}


def _digest(path: Path, algo: str) -> str:
    h = _ALGOS[algo]()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _normalize(manifest: object) -> dict[str, dict[str, str]]:
    if not isinstance(manifest, dict) or not manifest:
        raise ValueError("manifest must be a non-empty JSON object")
    out: dict[str, dict[str, str]] = {}
    for rel, spec in manifest.items():
        if isinstance(spec, str):
            spec = {"sha256": spec}
        if not isinstance(spec, dict) or not spec:
            raise ValueError(f"{rel!r}: expected hex string or {{algo: hex}}")
        for algo, hexval in spec.items():
            if algo not in _ALGOS:
                raise ValueError(f"{rel!r}: unknown algorithm {algo!r}")
            if not isinstance(hexval, str) or len(hexval) != _ALGOS[algo]().digest_size * 2 \
                    or any(c not in "0123456789abcdefABCDEF" for c in hexval):
                raise ValueError(f"{rel!r}: bad {algo} hex {hexval!r}")
        out[rel] = {k: v.lower() for k, v in spec.items()}
    return out


def verify(manifest_path: str | Path, root: str | Path | None = None) -> dict:
    mpath = Path(manifest_path)
    try:
        manifest = json.loads(mpath.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"cannot read manifest: {exc}") from exc
    entries_spec = _normalize(manifest)
    base = Path(root) if root else mpath.parent
    entries, n_ok = [], 0
    for rel in sorted(entries_spec):
        path = base / rel
        row: dict = {"path": rel, "status": "ok", "expected": entries_spec[rel], "actual": {}}
        if not path.is_file():
            row["status"] = "missing"
        else:
            for algo in sorted(entries_spec[rel]):
                actual = _digest(path, algo)
                row["actual"][algo] = actual
                if actual != entries_spec[rel][algo]:
                    row["status"] = "mismatch"
        if row["status"] == "ok":
            n_ok += 1
        entries.append(row)
    return {"schema": SCHEMA, "root": str(base), "entries": entries,
            "ok": n_ok == len(entries), "n": len(entries), "n_ok": n_ok}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Verify fixture files against a checksum manifest")
    p.add_argument("manifest", help="JSON manifest {path: {sha256: hex, md5: hex}}")
    p.add_argument("--root", default=None, help="base dir for manifest paths (default: manifest dir)")
    p.add_argument("--json", action="store_true")
    args = p.parse_args(argv)
    try:
        result = verify(args.manifest, args.root)
    except ValueError as exc:
        print(f"fixture-checksum: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        for e in result["entries"]:
            print(f"{e['status']:8} {e['path']}")
        print(f"n={result['n']} ok={result['n_ok']} all_ok={result['ok']}")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
