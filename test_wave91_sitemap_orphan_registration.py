#!/usr/bin/env python3
"""Wave 91 pins — register three residual sitemap orphans with lastmod parity.

``scripts/check_sitemap_sync.py`` (W175 coverage diff) reported three pages
shipped by sibling explorer waves but never listed in ``site/sitemap.xml``:
``cua-dpr-sticky-explorer.html``, ``h3-seam-lipsync-explorer.html`` and
``jepa-collapse-curve-demo.html`` (orphan_page 10 -> 7 by this wave). This
module pins the registration in the sitemap itself — the format follows the
sitemaps.org protocol (sibling entry style; optional ``<lastmod>``/
``<priority>``, W3C date):

* ``https://www.sitemaps.org/protocol.html`` (fetched via search_hub,
  2026-12-23): ``<urlset>`` root, one ``<url>`` per page, ``<loc>`` child
  required, all other tags optional; data values entity-escaped, UTF-8.
* W252 freshness rule in the sitemap's own header comment: ``<lastmod>`` is
  re-derived from the page's git last-commit date — pinned here against
  ``git log -1 --format=%cd --date=short -- <page>`` (true parity, not a
  hardcoded constant).
* Google lastmod trust law cited in scripts/check_sitemap_lastmod_parity.py
  (S1/L1): a listed URL must carry ``<lastmod>`` consistently.

Offline, read-only, stdlib-only. No pinned total-locs count (siblings append
their own surfaces; a frozen count would false-red on every sibling wave) —
counts are asserted as derived deltas instead.
"""

from __future__ import annotations

import importlib.util
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
SITE = HERE / "site"
SITEMAP = SITE / "sitemap.xml"
SM_TEXT = SITEMAP.read_text(encoding="utf-8")

BASE = "https://jonathonhendersonphd.com/"
TARGETS = [
    "cua-dpr-sticky-explorer.html",
    "h3-seam-lipsync-explorer.html",
    "jepa-collapse-curve-demo.html",
]
NS = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}


def _load(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, HERE / rel)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


_sync = _load("check_sitemap_sync_w91", "scripts/check_sitemap_sync.py")
_par = _load("check_sitemap_lastmod_parity_w91",
             "scripts/check_sitemap_lastmod_parity.py")
def _git_commit_date(rel: str) -> str:
    out = subprocess.run(
        ["git", "-C", str(HERE), "log", "-1", "--format=%cd",
         "--date=short", "--", rel],
        capture_output=True, text=True, timeout=30, check=True,
    ).stdout.strip()
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", out), (rel, out)
    return out


# ---------------- P1 protocol shape ----------------

def test_p1_urlset_parses_and_targets_registered_once():
    root = ET.fromstring(SM_TEXT)
    assert root.tag == "{%s}urlset" % NS["s"]
    locs = [e.find("s:loc", NS).text for e in root.findall("s:url", NS)]
    assert len(locs) == len(set(locs)), "duplicate <loc>"
    for page in TARGETS:
        assert locs.count(BASE + page) == 1, page
        assert (SITE / page).is_file(), page


# ---------------- P2 entry block validity (protocol + site laws) --------

def test_p2_blocks_have_lastmod_priority_and_valid_values():
    for page in TARGETS:
        i = SM_TEXT.index(f"<loc>{BASE}{page}</loc>")
        block = SM_TEXT[i:SM_TEXT.index("</url>", i)]
        m = re.search(r"<lastmod>([^<]+)</lastmod>", block)
        assert m, page  # L1: listed URL without lastmod is a finding
        assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", m.group(1)), page  # L2
        p = re.search(r"<priority>([^<]+)</priority>", block)
        assert p and 0.0 <= float(p.group(1)) <= 1.0, page  # C2


# ---------------- P3 lastmod parity vs git (W252 rule) ------------------

def test_p3_lastmod_equals_git_last_commit_date():
    for page in TARGETS:
        i = SM_TEXT.index(f"<loc>{BASE}{page}</loc>")
        block = SM_TEXT[i:SM_TEXT.index("</url>", i)]
        lastmod = re.search(r"<lastmod>([^<]+)</lastmod>", block).group(1)
        assert lastmod == _git_commit_date(f"site/{page}"), page


# ---------------- P4 coverage-delta laws via the real checkers ---------

def test_p4_sync_checker_no_longer_reports_targets_orphaned():
    payload = _sync.scan(SITE, SITEMAP, [])
    orphan_paths = {o["path"] for o in payload["orphans"]}
    for page in TARGETS:
        assert page not in orphan_paths, page
    assert payload["stale"] == [], payload["stale"][:3]
    # residual orphans stay disclosed for W92+ (7 = remaining siblings)
    assert payload["by_kind"].get("orphan_page", 0) == 7, payload["by_kind"]


def test_p5_parity_checker_target_entries_law_clean():
    payload = _par.audit(SITE, SITEMAP)
    target_findings = [
        f for f in payload["findings"]
        if any(t in (f.get("path") or "") or t in (f.get("loc") or "")
               for t in TARGETS)
    ]
    assert target_findings == [], target_findings[:3]
    by_page = [f for f in payload["findings"] if f["law"] == "U5"]
    assert len(by_page) == 7, [f.get("path") for f in by_page]
    covered = payload["pages_covered"]
    assert covered + len(by_page) >= payload["pages_on_disk"], payload


# ---------------- P6 provenance comment ---------------------------------

def test_p6_w91_comment_present():
    assert "W91 (mm2)" in SM_TEXT
    # W403 (ft5): the fixed index-3 locator broke when the W390/W391
    # provenance comments were inserted above it — locate the W91 comment
    # by content instead: it must still enumerate every W91-era page.
    w91_comment = next(ln for ln in SM_TEXT.splitlines() if "W91 (mm2)" in ln)
    for page in TARGETS:
        assert page.removesuffix(".html") in w91_comment, page
