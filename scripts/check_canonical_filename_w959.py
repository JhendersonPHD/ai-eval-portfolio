#!/usr/bin/env python3
"""W959: canonical == filename, site-wide.

Distinct from W210 (link/og:url/sitemap/feed channel parity) and
check_og_canonical_parity.py: the canonical must BE the page's own
filename URL — https://jonathonhendersonphd.com/<relpath> — with the
one SEO exception index.html -> the bare root `/`. Exactly one
canonical per page, unique across the site, and every JSON-LD `url`
on the page must equal it. Stdlib only. Exit 0 = clean, 1 = drift.
"""
import argparse, json, re, sys
from pathlib import Path

ORIGIN = "https://jonathonhendersonphd.com"
CANON_RE = re.compile(r'<link\b[^>]*\brel="canonical"[^>]*>', re.S)
HREF_RE = re.compile(r'\bhref="([^"]+)"')
LD_RE = re.compile(r'<script type="application/ld\+json">(.*?)</script>', re.S)


def expected_canonical(relpath):
    """Canonical URL for a site-relative HTML path."""
    if relpath == "index.html":
        return ORIGIN + "/"
    return ORIGIN + "/" + relpath


def check_page(text, relpath):
    """Return issue list for one page against its filename."""
    tags = CANON_RE.findall(text)
    if not tags:
        return ["no canonical link"]
    if len(tags) > 1:
        return [f"{len(tags)} canonical links (exactly 1 required)"]
    href = HREF_RE.search(tags[0])
    if not href:
        return ["canonical link has no href"]
    issues = []
    if href.group(1) != expected_canonical(relpath):
        issues.append(f"canonical {href.group(1)} != filename URL {expected_canonical(relpath)}")
    for block in LD_RE.findall(text):
        try:
            data = json.loads(block)
        except json.JSONDecodeError:
            continue
        nodes = []
        if isinstance(data, dict):
            nodes = [data] + (data.get("@graph", []) if isinstance(data.get("@graph"), list) else [])
        elif isinstance(data, list):
            nodes = data
        for node in nodes:
            if isinstance(node, dict) and node.get("url") and node["url"] != href.group(1):
                issues.append(f"JSON-LD url {node['url']} != canonical {href.group(1)}")
    return issues


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    args = ap.parse_args(argv)
    root = Path(args.root) / "site"
    rc = 0
    seen = {}
    for p in sorted(root.rglob("*.html")):
        rel = p.relative_to(root).as_posix()
        issues = check_page(p.read_text(encoding="utf-8", errors="ignore"), rel)
        m = CANON_RE.search(p.read_text(encoding="utf-8", errors="ignore"))
        if m:
            href = HREF_RE.search(m.group(0))
            if href:
                if href.group(1) in seen:
                    issues.append(f"canonical {href.group(1)} shared with {seen[href.group(1)]}")
                seen.setdefault(href.group(1), rel)
        if issues:
            print("DRIFT " + rel + ": " + "; ".join(issues))
            rc = 1
    print("checked", len(list(root.rglob("*.html"))), "pages")
    return rc


if __name__ == "__main__":
    sys.exit(main())
