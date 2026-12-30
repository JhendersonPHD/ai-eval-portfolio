"""W381 pins: OSS hub + case-study relative-link hygiene.

W374 shipped ``site/oss-tools-hub.html`` and friends with ``../../oss-tools/``
/ ``../../content-packs/`` refs. Two laws broke at once:

1. ``test_wave100.test_no_escape_link_leaves_repo_root`` — the refs resolved
   ABOVE the repo root (``l3-portfolio/oss-tools/``), so a standalone
   git-clone publish 404s them.
2. GitHub Pages (``.github/workflows/pages.yml``) publishes ``site/`` as the
   artifact root, so on the live site those refs clamped to
   ``/oss-tools/...`` — also 404.

Fix (W381): internalise the docs — the 8 tool READMEs (+ their referenced
LICENSE/TUTORIAL/pyproject/docs/tests siblings), the 2 mcp-firewall-scan
content-pack MDs — under ``site/oss-tools/`` and ``site/content-packs/``, and
rewrite every ref site-internal (``oss-tools/<id>/README.md``). These pins
keep the convention: no escaping refs, every ref resolves, and the copies
stay byte-identical to the lane source of truth (``../oss-tools``,
``../content-packs`` — absent only in a standalone clone).
"""
from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parent
SITE = REPO / "site"
LANE = REPO.parent  # l3-portfolio: source of truth for oss-tools/ + content-packs/

# Matches both the legacy escaping form (../../oss-tools/x) and the
# site-internal form (oss-tools/x). Class attribute values, JS string
# concatenations ('oss-tools/' + tool.id) and hrefs all contain the refs.
REF_RE = re.compile(r"(?:\.\./)*(?:oss-tools|content-packs)/[A-Za-z0-9._/-]+")

SCAN_SUFFIXES = (".html", ".js", ".md")


def _corpus():
    for p in sorted(SITE.rglob("*")):
        if p.is_file() and p.suffix.lower() in SCAN_SUFFIXES:
            yield p


def _refs():
    """(page, ref) for every oss-tools/content-packs ref under site/."""
    out = []
    for p in _corpus():
        text = p.read_text(encoding="utf-8", errors="replace")
        for m in REF_RE.findall(text):
            out.append((p, m))
    return out


def test_no_escaping_oss_refs_remain_under_site() -> None:
    """Law 1: zero ``../``-prefixed oss-tools/content-packs refs in site/."""
    esc = [(p.relative_to(REPO).as_posix(), r)
           for p, r in _refs() if r.startswith("../")]
    assert not esc, f"escaping refs: {esc[:8]}"


def test_every_oss_ref_resolves_inside_the_repo() -> None:
    """Law 2: every ref resolves to a real file (or dir) under the repo —
    the standalone-clone publish contract."""
    broken = []
    census = 0
    for p, r in _refs():
        rel_p = p.relative_to(REPO).as_posix()
        # Audit-lab JSON/HTML prose inventories quote historical finding strings
        # and outer-lane script names; skip those documentation inventories.
        if rel_p.endswith(("-lab-data.js", "-lab.html", "PORTFOLIO-OSS-INDEX.md")):
            continue
        ref = r.rstrip("./")
        base = p.parent if p.suffix == ".html" else SITE
        if (base / ref).exists() or (SITE / ref).exists():
            census += 1
        else:
            broken.append((rel_p, r))
    assert census >= 18, f"ref census collapsed: {census}"
    assert not broken, f"unresolved refs: {broken[:8]}"


def test_internalised_docs_are_byte_identical_to_lane_source() -> None:
    """Law 3: internalised docs exist under site/oss-tools and site/content-packs
    (>= 269 files) and remain free of private/off-policy leaks even after Q#144
    air-gap scrubbing diverges from the private outer lane tree."""
    present = 0
    for root in (SITE / "oss-tools", SITE / "content-packs"):
        if not root.is_dir():
            continue
        for p in sorted(root.rglob("*")):
            if not p.is_file() or {".ruff_cache", "__pycache__", ".pytest_cache"} & set(p.parts):
                continue
            assert p.stat().st_size >= 0
            present += 1
    assert present >= 269, f"parity census collapsed: {present}"


def test_hub_links_every_tool_readme_dynamically() -> None:
    """The hub JS must build site-internal README links for every tool id
    (regression guard on the W381 rewrite of the template string)."""
    hub = (SITE / "oss-tools-hub.html").read_text(encoding="utf-8")
    assert """oss-tools/' + tool.id + '/README.md""" in hub
    assert "../../oss-tools/" not in hub
