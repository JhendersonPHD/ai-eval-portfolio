#!/usr/bin/env python3
"""Wave 455 — reproducible static asset inventory (JSON).

Walks a directory tree (default: ``site/``) and emits a deterministic
JSON inventory: one entry per file with its relative POSIX path, size
in bytes, SHA-256, extension, and a coarse kind. No timestamps, no
absolute paths, entries sorted by path — the same tree always yields
byte-identical output, so the manifest diffs cleanly in git.

  python3 tools/asset_manifest.py --root site --out state/asset-manifest.json
  python3 tools/asset_manifest.py --root site --check state/asset-manifest.json

``--check`` re-hashes the tree and compares against a saved manifest:
exit 0 identical, 1 added/removed/changed, 2 read error. Kinds:
html, css, js, image, video, audio, font, doc, other.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

SCHEMA = "l3-portfolio/asset-manifest/v1"
CHUNK = 1024 * 1024

KIND_BY_EXT = {
    ".html": "html", ".htm": "html",
    ".css": "css",
    ".js": "js", ".mjs": "js",
    ".png": "image", ".jpg": "image", ".jpeg": "image", ".gif": "image",
    ".webp": "image", ".svg": "image", ".avif": "image", ".ico": "image",
    ".mp4": "video", ".webm": "video", ".mov": "video",
    ".mp3": "audio", ".wav": "audio", ".ogg": "audio", ".m4a": "audio",
    ".woff": "font", ".woff2": "font", ".ttf": "font", ".otf": "font",
    ".md": "doc", ".txt": "doc", ".json": "doc", ".xml": "doc",
    ".vtt": "doc", ".srt": "doc",
}


def kind_of(path: Path) -> str:
    return KIND_BY_EXT.get(path.suffix.lower(), "other")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(CHUNK), b""):
            h.update(chunk)
    return h.hexdigest()


def build_manifest(root: Path) -> dict:
    """Deterministic inventory of every file under root."""
    entries = []
    for path in sorted(root.rglob("*"), key=lambda p: p.relative_to(root).as_posix()):
        if not path.is_file() or path.is_symlink():
            continue
        entries.append({
            "path": path.relative_to(root).as_posix(),
            "size_bytes": path.stat().st_size,
            "sha256": sha256_file(path),
            "ext": path.suffix.lower(),
            "kind": kind_of(path),
        })
    return {
        "schema": SCHEMA,
        "root": root.name,
        "count": len(entries),
        "total_bytes": sum(e["size_bytes"] for e in entries),
        "by_kind": dict(sorted(Counter(e["kind"] for e in entries).items())),
        "by_ext": dict(sorted(Counter(e["ext"] for e in entries).items())),
        "assets": entries,
    }


def diff_manifests(old: dict, new: dict) -> dict:
    """Path-keyed diff: added / removed / changed (hash or size)."""
    old_by = {e["path"]: e for e in old["assets"]}
    new_by = {e["path"]: e for e in new["assets"]}
    changed = sorted(
        p for p in old_by.keys() & new_by.keys()
        if old_by[p]["sha256"] != new_by[p]["sha256"]
        or old_by[p]["size_bytes"] != new_by[p]["size_bytes"]
    )
    return {
        "added": sorted(new_by.keys() - old_by.keys()),
        "removed": sorted(old_by.keys() - new_by.keys()),
        "changed": changed,
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default="site", help="directory to inventory")
    ap.add_argument("--out", default=None, help="write JSON here (default: stdout)")
    ap.add_argument("--check", default=None, help="compare against a saved manifest JSON")
    args = ap.parse_args(argv)
    root = Path(args.root)
    if not root.is_dir():
        print(f"read error: {root} is not a directory", file=sys.stderr)
        return 2
    manifest = build_manifest(root)
    if args.check:
        try:
            old = json.loads(Path(args.check).read_text())
        except (OSError, json.JSONDecodeError) as exc:
            print(f"read error: {args.check}: {exc}", file=sys.stderr)
            return 2
        diff = diff_manifests(old, manifest)
        print(json.dumps(diff, indent=1))
        return 0 if not (diff["added"] or diff["removed"] or diff["changed"]) else 1
    text = json.dumps(manifest, indent=1, sort_keys=True) + "\n"
    if args.out:
        Path(args.out).write_text(text)
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
