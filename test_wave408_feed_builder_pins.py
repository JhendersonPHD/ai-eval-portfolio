"""Wave 408 (2026-12-24): build_feed.py pins, offline.

The standalone feed law: site/feed.xml = W404 superset (36+ case
studies + 8 hooks.json OSS eval-tool walkthrough surfaces + release
notes) PLUS the h3-social-gallery entry, owned by
scripts/build_feed.py (stdlib-only, deterministic, --check idempotent).
"""
from __future__ import annotations

import ast
import importlib.util
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
BUILDER = REPO / "scripts" / "build_feed.py"
ATOM = "{http://www.w3.org/2005/Atom}"
GALLERY_PAGE = "h3-social-gallery.html"


def _load_module():
    spec = importlib.util.spec_from_file_location("build_feed_pins", BUILDER)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


mod = _load_module()
W404 = mod.load_w404(REPO)
PUBLIC = W404._load_base_module(REPO).PUBLIC_BASE


@pytest.fixture(scope="module")
def feed_text() -> str:
    return mod.build(REPO)


@pytest.fixture(scope="module")
def feed_root(feed_text: str) -> ET.Element:
    ET.register_namespace("", mod.ATOM)
    return ET.fromstring(feed_text)


@pytest.fixture(scope="module")
def entries(feed_root: ET.Element) -> list[ET.Element]:
    found = feed_root.findall(ATOM + "entry")
    assert found, "feed must carry entries"
    return found


# --- L1 well-formedness + RFC 4287 required elements ------------------------


def test_l1_wellformed_atom_required(feed_root: ET.Element, entries) -> None:
    assert feed_root.tag == ATOM + "feed"
    for tag in ("id", "title", "updated"):
        assert (feed_root.findtext(ATOM + tag) or "").strip(), f"empty feed <{tag}>"
    for e in entries:
        for tag in ("id", "title", "updated"):
            assert (e.findtext(ATOM + tag) or "").strip(), f"empty entry <{tag}>"
        link = e.find(ATOM + "link")
        assert link is not None and (link.get("href") or "").strip(), "entry without link@href"


# --- L2 coverage: 8 walkthrough surfaces + gallery, no duplicate ids ---------


def test_l2_covers_eight_walkthroughs_and_gallery(entries) -> None:
    hooks = json.loads(
        (REPO / "site" / "media" / "hooks" / "hooks.json").read_text(encoding="utf-8")
    )
    assert len(hooks) == 8, f"hooks.json surface count moved: {len(hooks)}"
    ids = [e.findtext(ATOM + "id") for e in entries]
    assert len(ids) == len(set(ids)), "duplicate entry ids"
    for hook in hooks:
        page = hook["deep_dive"].lstrip("./").lstrip("/")
        assert f"{PUBLIC}/{page}" in ids, f"walkthrough surface missing from feed: {page}"
    assert f"{PUBLIC}/{GALLERY_PAGE}" in ids, "h3-social-gallery entry missing from feed"


# --- L3 sitemap cross-check ---------------------------------------------------


def test_l3_sitemap_cross_check(entries) -> None:
    locs = set(
        re.findall(r"<loc>([^<]+)</loc>", (REPO / "site" / "sitemap.xml").read_text(encoding="utf-8"))
    )
    for e in entries:
        href = e.find(ATOM + "link").get("href")
        if href.startswith(PUBLIC + "/"):
            assert href in locs, f"entry link missing from sitemap: {href}"
            page = href[len(PUBLIC) + 1 :].split("#")[0].split("?")[0]
            assert (REPO / "site" / page).is_file(), f"sitemap URL has no committed page: {href}"
        else:
            assert href.startswith(W404.GITHUB_BASE + "/"), f"link outside the two URL families: {href}"


# --- gallery entry fields (the W408 delta) ------------------------------------


def test_gallery_entry_fields(feed_root: ET.Element) -> None:
    e = next(
        x
        for x in feed_root.findall(ATOM + "entry")
        if x.findtext(ATOM + "id") == f"{PUBLIC}/{GALLERY_PAGE}"
    )
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", e.findtext(ATOM + "updated"))
    assert "gallery" in (e.findtext(ATOM + "title") or "").lower()
    assert (e.findtext(ATOM + "summary") or "").strip()
    link = e.find(ATOM + "link")
    assert link.get("rel") == "alternate" and link.get("type") == "text/html"


# --- L4 ordering + determinism + --check ---------------------------------------


def test_l4_ordering_determinism_check(feed_root: ET.Element, entries, feed_text: str) -> None:
    stamped = [e.findtext(ATOM + "updated") for e in entries]
    assert stamped == sorted(stamped, reverse=True), "entries must sort newest-first"
    assert feed_root.findtext(ATOM + "updated") == stamped[0], "feed updated = newest entry"
    assert mod.build(REPO) == feed_text, "rebuild must be byte-identical (no clock inputs)"
    assert mod.main(["--check"]) == 0, "committed feed.xml must be in sync with build_feed.py"


# --- L5 stdlib-only + no sys.path bind ----------------------------------------


def test_l5_stdlib_only_no_sys_path() -> None:
    src = BUILDER.read_text(encoding="utf-8")
    mods: set[str] = set()
    for node in ast.walk(ast.parse(src)):
        if isinstance(node, ast.Import):
            mods |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            mods.add(node.module.split(".")[0])
    assert mods <= set(sys.stdlib_module_names) | {"__future__"}, f"non-stdlib imports: {mods}"
    assert "sys.path" not in src, "no sys.path bind"