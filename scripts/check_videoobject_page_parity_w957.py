#!/usr/bin/env python3
"""W957: VideoObject JSON-LD <-> page < video> parity.

Distinct from W343 (required/recommended fields, uniqueness, disk
presence, manifest duration): the LD node must describe the video
actually embedded on the page. Every <video poster> path must be
the thumbnailUrl of a VideoObject on the same page (reverse
direction: hub pages carry LD for videos hosted elsewhere, so
LD->page would over-claim). Relative ../ paths are normalized.
Stdlib only. Exit 0 = parity, 1 = drift.
"""
import argparse, json, re, sys
from pathlib import Path
from urllib.parse import urlparse
LD_RE = re.compile(r'<script type="application/ld\+json">(.*?)</script>', re.S)
VIDEO_RE = re.compile(r"<video\b[^>]*>", re.S)
SOURCE_RE = re.compile(r"<source\b[^>]*>", re.S)
POSTER_RE = re.compile(r'poster="([^"]+)"')
SRC_RE = re.compile(r'src="([^"]+)"')


def _nodes(text):
    """Yield every VideoObject dict from all ld+json blocks on a page."""
    for block in LD_RE.findall(text):
        try:
            data = json.loads(block)
        except json.JSONDecodeError:
            continue
        candidates = []
        if isinstance(data, dict):
            candidates = [data] + (data.get("@graph", []) if isinstance(data.get("@graph"), list) else [])
        elif isinstance(data, list):
            candidates = data
        for node in candidates:
            if isinstance(node, dict) and node.get("@type") == "VideoObject":
                yield node


def _path(url):
    path = urlparse(str(url)).path.lstrip("/")
    while path.startswith("../"):
        path = path[3:]
    return path


def check_page(text):
    """Return issue list: every <video poster> needs a matching LD node."""
    posters = {_path(p) for tag in VIDEO_RE.findall(text) for p in POSTER_RE.findall(tag)}
    if not posters:
        return []
    thumbs = {_path(n["thumbnailUrl"]) for n in _nodes(text) if n.get("thumbnailUrl")}
    return [f"<video poster> {p} has no VideoObject thumbnailUrl on page"
            for p in sorted(posters - thumbs)]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    args = ap.parse_args(argv)
    root = Path(args.root) / "site"
    rc = 0
    for p in sorted(root.rglob("*.html")):
        issues = check_page(p.read_text(encoding="utf-8", errors="ignore"))
        if issues:
            print("DRIFT " + str(p.relative_to(root)) + ": " + "; ".join(issues))
            rc = 1
    print("checked", len(list(root.rglob("*.html"))), "pages")
    return rc


if __name__ == "__main__":
    sys.exit(main())
