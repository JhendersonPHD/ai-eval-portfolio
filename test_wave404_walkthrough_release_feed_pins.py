"""Wave 404 (2026-12-24): build_walkthrough_release_feed.py pins, offline.

The superset feed law: site/feed.xml = committed case studies (W254 base
generator) + the 8 OSS eval-tool walkthrough surfaces (hooks.json
deep-dives) + release-notes entries (reports/release-notes.md month
sections). Pinned laws:
  L1  well-formed Atom; every entry has non-empty id/title/updated/link/summary
  L2  all 8 hooks.json surfaces covered (page on disk, title == page <title>);
      >=1 release-notes entry whose id links the published changelog
  L3  link hygiene: every entry id and link href is ABSOLUTE https://
      (PUBLIC_BASE or github blob); no relative/http/file URLs
  L4  entries sort newest-first; feed <updated> == newest entry; rebuild is
      byte-identical; --check rc 0 on the committed tree
  L5  stdlib-only imports (AST) and no sys.path bind
"""
from __future__ import annotations

import ast
import html
import importlib.util
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent
BUILDER = REPO / "scripts" / "build_walkthrough_release_feed.py"
ATOM = "{http://www.w3.org/2005/Atom}"


def _load_module():
    spec = importlib.util.spec_from_file_location(
        "build_walkthrough_release_feed_pins", BUILDER
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


mod = _load_module()
PUBLIC = mod._load_base_module(REPO).PUBLIC_BASE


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


# --- L1 well-formedness + entry schema ---------------------------------------


def test_l1_well_formed_and_entry_schema(feed_root: ET.Element, entries) -> None:
    assert feed_root.tag == ATOM + "feed"
    for e in entries:
        for tag in ("id", "title", "updated"):
            assert (e.findtext(ATOM + tag) or "").strip(), f"empty <{tag}>"
        link = e.find(ATOM + "link")
        assert link is not None and (link.get("href") or "").strip(), "empty <link href>"
        assert (e.findtext(ATOM + "summary") or "").strip(), "empty <summary>"


# --- L2 coverage: 8 walkthrough surfaces + release notes ---------------------


def test_l2_covers_eight_walkthrough_surfaces(entries) -> None:
    hooks = json.loads(
        (REPO / "site" / "media" / "hooks" / "hooks.json").read_text(encoding="utf-8")
    )
    assert len(hooks) == 8, "hooks.json is the 8-surface contract"
    by_id = {e.findtext(ATOM + "id"): e for e in entries}
    for hook in hooks:
        page = hook["deep_dive"].lstrip("./")
        url = f"{PUBLIC}/{page}"
        assert url in by_id, f"walkthrough surface missing from feed: {hook['title']}"
        assert (REPO / "site" / page).is_file(), f"deep-dive page not committed: {page}"
        text = (REPO / "site" / page).read_text(encoding="utf-8")
        m = re.search(r"<title>(.*?)</title>", text, re.DOTALL)
        expected = html.unescape(m.group(1)).strip()
        if expected.endswith(mod.TITLE_SUFFIX):
            expected = expected[: -len(mod.TITLE_SUFFIX)].strip()
        actual = by_id[url].findtext(ATOM + "title")
        assert actual in (expected, expected.replace(" — ", ": ", 1)), f"title drift: {page}"


def test_l2_release_notes_entries(entries) -> None:
    notes = REPO / mod.RELEASE_NOTES_REL
    assert notes.is_file(), "release-notes source missing"
    months = re.findall(
        r"^## ([A-Z][a-z]+) (\d{4}) \(\d+\)\s*$",
        notes.read_text(encoding="utf-8"),
        re.MULTILINE,
    )
    assert months, "release-notes.md must carry month sections"
    rel = [
        e for e in entries if mod.RELEASE_NOTES_REL in (e.findtext(ATOM + "id") or "")
    ]
    assert len(rel) == len(months), "one feed entry per release-notes month section"
    for e in rel:
        assert e.findtext(ATOM + "id").startswith(mod.GITHUB_BASE + "/blob/main/")
        assert re.fullmatch(r"\d{4}-\d{2}-01T\d{2}:\d{2}:\d{2}Z", e.findtext(ATOM + "updated"))


# --- L3 link hygiene: absolute https only ------------------------------------


def test_l3_link_hygiene_absolute_https(entries) -> None:
    allowed_prefixes = (PUBLIC + "/", mod.GITHUB_BASE + "/")
    for e in entries:
        urls = [e.findtext(ATOM + "id")]
        link = e.find(ATOM + "link")
        urls.append(link.get("href") if link is not None else None)
        for url in urls:
            assert url, "empty url slot"
            assert url.startswith(allowed_prefixes), f"non-absolute url: {url}"
            assert url.startswith("https://"), f"non-https url: {url}"
            if url.startswith(PUBLIC + "/"):
                rel = url[len(PUBLIC) + 1 :].split("#")[0]
                assert (REPO / "site" / rel).is_file(), f"url does not resolve: {url}"
        assert link.get("rel") == "alternate" and link.get("type") == "text/html"


# --- L4 ordering + determinism + --check --------------------------------------


def test_l4_ordering_and_determinism(feed_root: ET.Element, entries, feed_text: str) -> None:
    stamped = [e.findtext(ATOM + "updated") for e in entries]
    assert stamped == sorted(stamped, reverse=True), "entries must sort newest-first"
    assert feed_root.findtext(ATOM + "updated") == stamped[0], "feed updated = newest entry"
    assert mod.build(REPO) == feed_text, "rebuild must be byte-identical (no clock inputs)"
    # W408: feed.xml ownership moved to scripts/build_feed.py (W404 superset
    # + h3-social-gallery entry); the disk-sync law follows the new owner.
    _spec = importlib.util.spec_from_file_location(
        "build_feed_under_w404_pins", REPO / "scripts" / "build_feed.py"
    )
    _feed_mod = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(_feed_mod)
    assert _feed_mod.main(["--check"]) == 0, "committed feed.xml must be in sync with build_feed.py"


# --- L5 stdlib-only + no sys.path bind ----------------------------------------


def test_l5_stdlib_only_no_sys_path() -> None:
    tree = ast.parse(BUILDER.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            roots = [alias.name.split(".")[0] for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module:
            roots = [node.module.split(".")[0]]
        else:
            continue
        for root in roots:
            assert root in sys.stdlib_module_names, f"non-stdlib import: {root}"
    assert "sys.path" not in BUILDER.read_text(encoding="utf-8"), "no sys.path bind"
