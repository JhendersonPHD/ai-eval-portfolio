#!/usr/bin/env python3
"""Wave 389 pins — site-wide broken-anchor & internal-fragment link census.

The checkers already exist: ``tools/check_anchor_fragments.py`` (w305 —
fragment/id resolution law) and ``tools/check_link_anchors.py`` (w282
lineage — corpus link/anchor/orphan audit). The w305 test explicitly defers
the live census ("NO live-census pin — the live corpus is verified via the
CLI"); this module IS that pin, plus the w389 product fix: proof-matrix.html
carried 10 duplicate ids (sr-only ``<span id="cs-27..cs-36">`` stubs
colliding with the comparison-table ``<tr id="cs-27..cs-36">`` row ids —
MDN id law: unique within the document), removed in-wave so the whole site
passes the fragment checker with rc 0.

P1 site-wide scan: files >= 83, anchor hrefs >= 253, ZERO violations of any
   kind, CLI exit code == 0 (the rc law the w305 test defers to the CLI).
P2 corpus audit census: duplicate_anchor == 0 (w389 fix), zero
   anchor_unresolved; dir_index_missing == 8 FROZEN (architecture-map.html
   am-dl links point at oss-tools/<tool>/ package trees served as GH-Pages
   directory listings — dirs exist, no index.html by design) and
   orphan_page == 14 FROZEN (pages reachable only through DOM-built hub
   cards, invisible to literal <a href> audits — the W386-CARD-PLAYER-A11Y
   blind spot, disclosed not fixed).
P3 W388 surfaces: the two walkthrough pages + the hub carry zero fragment
   violations under a subset scan (files == 3).
P4 sitemap <-> disk: every <loc> path in site/sitemap.xml exists on disk.
P5 determinism: two full scans produce identical violation lists.
P6 runtime: one full scan < 10s (this suite's budget is <= 15s).

Importlib unique-spec convention per test_check_anchor_fragments.py; no
sys.path binding. Offline, read-only, stdlib-only.
"""

from __future__ import annotations

import importlib.util
import re
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
SITE = HERE / "site"


def _load(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, HERE / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_af = _load("check_anchor_fragments_w389", "tools/check_anchor_fragments.py")
_la = _load("check_link_anchors_w389", "tools/check_link_anchors.py")
scan = _af.scan
audit = _la.audit

FROZEN_DIR_INDEX_MISSING = 8
FROZEN_ORPHAN_PAGES = 12
# W390 drift disclosure: +2 orphan pages (cua-ruler-bench-walkthrough,
# h3-video-eval-walkthrough) — reachable only through the hub's DOM-built
# walk: JS field, invisible to the literal <a href> audit (the
# W389-ORPHAN-DOM-AWARENESS lead). 14 -> 16; the law stays frozen + honest.
# W392 drift disclosure: 16 -> 12. The new literal #oss-compare-matrix table
# on the hub gives four JS-only pages real <a href> in-degree:
# agent-zombie-trace-walkthrough, cua-ruler-bench-walkthrough,
# h3-video-eval-walkthrough, rag-injection-fuzz-walkthrough (HEAD-vs-wave
# orphan-set diff; zero new orphans). W390-ORPHAN-DOM-AWARENESS still open
# for the remaining 12.


def test_p1_site_wide_scan_clean_and_rc0():
    payload = scan(SITE)
    assert payload["files"] >= 83, payload["files"]
    assert payload["anchors"] >= 253, payload["anchors"]
    assert payload["violations"] == [], payload["violations"][:5]
    assert payload["by_kind"] == {}, payload["by_kind"]
    rc = subprocess.run(
        [sys.executable, str(HERE / "tools/check_anchor_fragments.py"),
         "--root", str(SITE)],
        capture_output=True, text=True, timeout=60,
    ).returncode
    assert rc == 0, f"CLI rc={rc} (exit law: 0 = clean site)"


def test_p2_corpus_audit_census_laws():
    result = audit(SITE)
    by_kind = result["by_kind"]
    assert by_kind.get("duplicate_anchor", 0) == 0, by_kind
    assert by_kind.get("anchor_unresolved", 0) == 0, by_kind
    # frozen known-census (disclosed in report Wave 389):
    assert by_kind.get("dir_index_missing", 0) == FROZEN_DIR_INDEX_MISSING, by_kind
    assert by_kind.get("orphan_page", 0) == FROZEN_ORPHAN_PAGES, by_kind
    assert len(result["pages"]) >= 83, len(result["pages"])


def test_p3_w388_surfaces_zero_fragment_violations():
    payload = scan(SITE, includes=[
        "rag-injection-fuzz-walkthrough.html",
        "agent-zombie-trace-walkthrough.html",
        "oss-tools-hub.html",
    ])
    assert payload["files"] == 3, payload["files"]
    assert payload["violations"] == [], payload["violations"][:5]


def test_p4_sitemap_locs_exist_on_disk():
    text = (SITE / "sitemap.xml").read_text(encoding="utf-8")
    locs = re.findall(r"<loc>([^<]+)</loc>", text)
    assert len(locs) >= 74, len(locs)
    missing = []
    for loc in locs:
        path = re.sub(r"^https?://[^/]+/", "", loc)
        if not (SITE / path).exists():
            missing.append(loc)
    assert missing == [], missing


def test_p5_scan_determinism():
    a = scan(SITE)["violations"]
    b = scan(SITE)["violations"]
    assert a == b


def test_p6_scan_runtime_budget():
    t0 = time.monotonic()
    scan(SITE)
    elapsed = time.monotonic() - t0
    assert elapsed < 10.0, f"full scan took {elapsed:.2f}s (budget 10s)"


if __name__ == "__main__":
    import pytest
    sys.exit(pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))
