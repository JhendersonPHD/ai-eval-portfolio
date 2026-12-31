#!/usr/bin/env python3
"""W408 (2026-12-24) — standalone stdlib RSS/Atom feed builder.

Owns the committed ``site/feed.xml`` (takes over from W404's
``build_walkthrough_release_feed.py``, which remains the entry-source
module). Reuse-not-reimplementation: the W404 builder is imported by
unique importlib spec (path-unbound, no sys-path bind) and its
``build()`` supplies the superset — the 36+ quantified case studies
(W254 base registry), the 8 OSS eval-tool walkthrough surfaces
(site/media/hooks/hooks.json deep-dives), and the release-notes
entries. The W408 delta on top:

  * the ``h3-social-gallery`` entry (id/link = PUBLIC_BASE page URL;
    title/summary from the page's <title>/meta[name=description];
    <updated> = git last-commit date in UTC Z, W252 convention), and
  * ``<generator>`` attribution to build_feed.py.

Laws (pinned by test_wave408_feed_builder_pins.py):
  L1 XML well-formed; Atom (RFC 4287) required elements non-empty —
     feed: id/title/updated; every entry: id/title/updated/link@href;
  L2 coverage: all 8 hooks.json walkthrough surfaces AND
     site/h3-social-gallery.html appear as entry ids; no duplicate ids;
  L3 sitemap cross-check: every PUBLIC_BASE entry link appears as a
     <loc> in site/sitemap.xml and resolves to a committed page
     (GitHub blob release URLs exempt);
  L4 entries sort newest-first; feed <updated> == newest entry; rebuild
     byte-identical; --check rc 0 on the committed tree;
  L5 stdlib imports only (AST-checked), no sys-path bind.

Usage:
  build_feed.py            # write site/feed.xml
  build_feed.py --check    # rc 0 in sync / rc 1 drift
"""
from __future__ import annotations

import importlib.util
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ATOM = "http://www.w3.org/2005/Atom"
GALLERY_PAGE = "h3-social-gallery.html"
FALLBACK_UPDATED = "2026-06-07T00:00:00Z"


def _load_module(name: str, path: Path):
    """Import a script by unique spec (no sys-path bind, W254 pattern)."""
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_w404(root: Path = ROOT):
    """The W404 superset builder = entry-source module (CS registry +
    hooks.json walkthroughs + release notes + entry renderers)."""
    return _load_module(
        "build_walkthrough_release_feed_under_build_feed",
        root / "scripts" / "build_walkthrough_release_feed.py",
    )


def build(root: Path = ROOT) -> str:
    """Render the full feed: W404 superset + the h3-social-gallery entry."""
    w404 = load_w404(root)
    text = w404.build(root)
    ET.register_namespace("", ATOM)
    feed = ET.fromstring(text)

    entries = feed.findall(f"{{{ATOM}}}entry")
    fallback = entries[0].findtext(f"{{{ATOM}}}updated") if entries else FALLBACK_UPDATED
    public_base: str = w404._load_base_module(root).PUBLIC_BASE

    for child in list(feed):
        if child.tag == f"{{{ATOM}}}entry":
            feed.remove(child)

    all_entries = entries
    gallery_id = f"{public_base}/{GALLERY_PAGE}"
    if gallery_id not in {el.findtext(f"{{{ATOM}}}id") for el in entries}:
        title, summary = w404._page_meta(root, GALLERY_PAGE)
        gallery = {
            "id": gallery_id,
            "title": title or "H3 Social Gallery — AI Eval Portfolio",
            "updated": w404._git_updated(root, f"site/{GALLERY_PAGE}", fallback),
            "summary": summary,
            "origin": "gallery",
        }
        all_entries = entries + [w404._entry_element(gallery)]

    all_entries.sort(key=lambda el: el.findtext(f"{{{ATOM}}}updated") or "", reverse=True)
    for el in all_entries:
        feed.append(el)
    feed.find(f"{{{ATOM}}}updated").text = all_entries[0].findtext(f"{{{ATOM}}}updated")

    generator = feed.find(f"{{{ATOM}}}generator")
    if generator is not None:
        generator.set("uri", w404.GITHUB_BASE)
        generator.text = "build_feed.py"

    ET.indent(feed, space="  ")
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(feed, encoding="unicode") + "\n"


def main(argv: list[str] | None = None) -> int:
    check = "--check" in (argv if argv is not None else sys.argv[1:])
    root = ROOT
    text = build(root)
    path = root / "site" / "feed.xml"
    on_disk = path.read_text(encoding="utf-8") if path.is_file() else ""
    if check:
        ok = on_disk == text
        print(json.dumps({"check": True, "in_sync": ok}))
        return 0 if ok else 1
    if on_disk != text:
        path.write_text(text, encoding="utf-8")
        print(json.dumps({"check": False, "wrote": str(path)}))
    else:
        print(json.dumps({"check": False, "wrote": None, "in_sync": True}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())