#!/usr/bin/env python3
"""Deterministic offline SHA-256 manifest for public showcase assets.

Walks ``site/`` (default) for shipped web assets — HTML, CSS, JS, JSON,
images, fonts, video — hashing each file's bytes with SHA-256. Output
is byte-deterministic: paths sorted, no timestamps, no clock/RNG/network.
The manifest file itself is excluded from its own hash set.

Usage:
  python3 scripts/build_asset_hashes.py [--out site/asset-hashes.json]
  python3 scripts/build_asset_hashes.py --check   # exit 0 if manifest is current
  python3 scripts/build_asset_hashes.py --stdout  # print, write nothing
Exit 0 ok, 1 drift (--check), 2 bad input.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/asset-hashes/v1"
EXTENSIONS = {".html", ".css", ".js", ".json", ".png", ".webp", ".svg",
              ".gif", ".jpg", ".jpeg", ".ico", ".mp4", ".woff", ".woff2",
              ".ttf", ".otf"}
_MEDIA_TYPES = {
    ".html": "text/html", ".css": "text/css", ".js": "text/javascript",
    ".json": "application/json", ".png": "image/png", ".webp": "image/webp",
    ".svg": "image/svg+xml", ".gif": "image/gif", ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg", ".ico": "image/x-icon", ".mp4": "video/mp4",
    ".woff": "font/woff", ".woff2": "font/woff2", ".ttf": "font/ttf",
    ".otf": "font/otf",
}


def discover(root, out_path=None):
    """Sorted list of asset files under root, skipping __pycache__."""
    files = []
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in EXTENSIONS:
            continue
        if "__pycache__" in path.parts:
            continue
        if out_path is not None and path.resolve() == out_path.resolve():
            continue
        files.append(path)
    return sorted(files, key=lambda p: str(p.relative_to(root)))


def hash_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_manifest(root, out_path=None):
    """Return the manifest dict for root (deterministic, no timestamps)."""
    assets = []
    for path in discover(root, out_path):
        assets.append({
            "path": str(path.relative_to(root)),
            "sha256": hash_file(path),
            "size_bytes": path.stat().st_size,
            "media_type": _MEDIA_TYPES.get(path.suffix.lower(),
                                           "application/octet-stream"),
        })
    return {
        "schema": SCHEMA,
        "generator": "scripts/build_asset_hashes.py",
        "asset_count": len(assets),
        "total_bytes": sum(a["size_bytes"] for a in assets),
        "assets": assets,
    }


def render(manifest):
    return json.dumps(manifest, indent=2, sort_keys=False) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=Path, default=None,
                    help="asset root (default: repo/site)")
    ap.add_argument("--out", type=Path, default=None,
                    help="manifest path (default: <root>/asset-hashes.json)")
    ap.add_argument("--check", action="store_true",
                    help="verify existing manifest matches recomputed hashes")
    ap.add_argument("--stdout", action="store_true",
                    help="print manifest to stdout, write nothing")
    args = ap.parse_args(argv)
    repo = Path(__file__).resolve().parents[1]
    root = (args.root or repo / "site").resolve()
    if not root.is_dir():
        print(f"error: root not a directory: {root}", file=sys.stderr)
        return 2
    out = (args.out or root / "asset-hashes.json").resolve()
    manifest = build_manifest(root, out)
    if args.stdout:
        print(render(manifest), end="")
        return 0
    if args.check:
        try:
            current = out.read_text(encoding="utf-8")
        except OSError:
            print(f"missing manifest: {out}", file=sys.stderr)
            return 1
        if current == render(manifest):
            print(f"asset-hashes: {manifest['asset_count']} assets, "
                  f"{manifest['total_bytes']} bytes, up to date")
            return 0
        print(f"asset-hashes: drift ({manifest['asset_count']} assets)")
        return 1
    out.write_text(render(manifest), encoding="utf-8")
    print(f"wrote {out}: {manifest['asset_count']} assets, "
          f"{manifest['total_bytes']} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
