#!/usr/bin/env python3
"""Wave 333 — og:image + P1-P5 OpenGraph parity pins for the two estimator
pages (audit-scope-estimator.html, eval-cost-estimator.html).

The W327 auditor (scripts/check_og_canonical_parity.py) owns the laws;
this module pins the ESTIMATOR PAGES against them, live:

  G1 og:image present, absolute under SITE_BASE, file exists on disk
     under the site root (the P5 law, per page).
  G2 the referenced asset is an existing LOCAL shared asset: under
     site/media/ and referenced by >=3 sibling site pages (convention
     continuity — not a bespoke one-off image).
  G3 full P1-P5 parity: audit_text() over each real page + the real
     sitemap loc set yields ZERO findings (og:title == <title>,
     og:description == meta description, og:url == canonical,
     canonical in sitemap, og:image on disk).
  G4 og:url equals the canonical link equals expected_canonical(rel).
  G5 og:title / og:description parity after entity+whitespace norm.
  G6 negative control A: strip the og:image tag -> the auditor fires
     EXACTLY ONE og_image_missing finding (pins are not vacuous).
  G7 negative control B: point og:image at a non-existent file ->
     EXACTLY ONE og_image_file_missing finding.

Offline, deterministic, nested-root convention (ROOT-anchored,
cwd-independent): the CLI loads via importlib and no fixture is needed
— the pages and the sitemap ARE the fixtures. Strict L2/L3 air-gap:
stdlib only, 0 network, 0 sends.
"""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
_SPEC = importlib.util.spec_from_file_location(
    "check_og_canonical_parity",
    HERE / "scripts" / "check_og_canonical_parity.py")
mod = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(mod)

SITE = HERE / "site"
PAGES = ("audit-scope-estimator.html", "eval-cost-estimator.html")
OG_IMAGE_RE = re.compile(r'<meta property="og:image"[^>]*>')


def _sitemap_locs() -> set:
    locs, err = mod.load_sitemap_locs(SITE / "sitemap.xml")
    assert err is None, f"sitemap fail-closed: {err}"
    return locs


def _page_text(name: str) -> str:
    return (SITE / name).read_text(encoding="utf-8")


def _audit(name: str) -> list:
    return mod.audit_text(_page_text(name), name, SITE, _sitemap_locs())


@pytest.mark.parametrize("name", PAGES)
def test_g1_og_image_present_and_on_disk(name: str) -> None:
    facts, _lines = mod.extract(_page_text(name))
    og_image = facts["og_image"]
    assert og_image is not None, f"{name}: no og:image meta tag"
    assert og_image.startswith(mod.SITE_BASE + "/"), (
        f"{name}: og:image {og_image!r} not absolute under {mod.SITE_BASE}/")
    path_part = og_image[len(mod.SITE_BASE):].lstrip("/")
    path_part = path_part.split("?", 1)[0].split("#", 1)[0]
    assert (SITE / path_part).is_file(), (
        f"{name}: og:image asset missing on disk: {path_part}")


def test_g2_og_image_is_shared_local_asset() -> None:
    urls = set()
    for name in PAGES:
        facts, _ = mod.extract(_page_text(name))
        assert facts["og_image"], f"{name}: no og:image"
        urls.add(facts["og_image"])
    assert len(urls) == 1, f"estimators disagree on the shared asset: {urls}"
    url = urls.pop()
    path_part = url[len(mod.SITE_BASE):].lstrip("/")
    assert path_part.startswith("media/"), (
        f"og:image asset {path_part!r} not under site/media/ (local convention)")
    assert (SITE / path_part).is_file()
    # convention continuity: at least 3 OTHER site pages reference the
    # same asset (the estimator pages joined an existing convention).
    others = 0
    for p in sorted(SITE.glob("*.html")):
        if p.name in PAGES:
            continue
        facts, _ = mod.extract(p.read_text(encoding="utf-8"))
        if facts["og_image"] == url:
            others += 1
    assert others >= 3, (
        f"only {others} sibling pages share {url} — not a convention asset")


@pytest.mark.parametrize("name", PAGES)
def test_g3_full_p1_p5_parity_clean(name: str) -> None:
    findings = _audit(name)
    assert findings == [], (
        f"{name}: W327 parity findings: "
        + "; ".join(f"{f['law']}/{f['kind']} {f['detail']}" for f in findings))


@pytest.mark.parametrize("name", PAGES)
def test_g4_og_url_equals_canonical(name: str) -> None:
    facts, _ = mod.extract(_page_text(name))
    expected = mod.expected_canonical(name)
    assert facts["canonical"] == expected, (
        f"{name}: canonical {facts['canonical']!r} != {expected!r}")
    assert facts["og_url"] == expected, (
        f"{name}: og:url {facts['og_url']!r} != canonical {expected!r}")


@pytest.mark.parametrize("name", PAGES)
def test_g5_og_title_and_description_parity(name: str) -> None:
    facts, _ = mod.extract(_page_text(name))
    assert facts["og_title"] is not None and facts["title"] is not None
    assert mod.norm(facts["og_title"]) == mod.norm(facts["title"]), (
        f"{name}: og:title != <title>")
    assert facts["og_description"] is not None
    assert facts["meta_description"] is not None
    assert mod.norm(facts["og_description"]) == mod.norm(facts["meta_description"]), (
        f"{name}: og:description != meta description")


@pytest.mark.parametrize("name", PAGES)
def test_g6_negative_control_missing_og_image(name: str) -> None:
    stripped = OG_IMAGE_RE.sub("", _page_text(name), count=1)
    assert stripped != _page_text(name), f"{name}: og:image tag not strippable"
    findings = mod.audit_text(stripped, name, SITE, _sitemap_locs())
    kinds = [f["kind"] for f in findings]
    assert kinds == ["og_image_missing"], (
        f"{name}: stripped page fired {kinds}, expected exactly "
        "['og_image_missing']")


@pytest.mark.parametrize("name", PAGES)
def test_g7_negative_control_broken_asset_path(name: str) -> None:
    facts, _ = mod.extract(_page_text(name))
    broken = facts["og_image"].replace(
        "reel-poster.webp", "no-such-poster-333.webp")
    mutated = _page_text(name).replace(facts["og_image"], broken, 1)
    assert mutated != _page_text(name)
    findings = mod.audit_text(mutated, name, SITE, _sitemap_locs())
    kinds = [f["kind"] for f in findings]
    assert kinds == ["og_image_file_missing"], (
        f"{name}: broken-asset page fired {kinds}, expected exactly "
        "['og_image_file_missing']")
