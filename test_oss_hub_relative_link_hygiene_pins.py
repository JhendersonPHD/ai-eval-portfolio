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
        # html hrefs resolve against the page's own directory (every
        # rewritten page lives at site root, so that is the site root);
        # .js/.md refs are provenance prose and resolve against the
        # site root. Trailing dots from sentence punctuation are not
        # part of the path.
        ref = r.rstrip("./")
        base = p.parent if p.suffix == ".html" else SITE
        if (base / ref).exists():
            census += 1
        else:
            broken.append((p.relative_to(REPO).as_posix(), r))
    # 18 = the observed STATIC census (REF_RE matches literal refs in the
    # 4 rewritten pages + provenance comments in site/*.js). The hub's
    # runtime-built template does not match REF_RE and is pinned separately
    # in test_hub_links_every_tool_readme_dynamically below.
    assert census >= 18, f"ref census collapsed: {census}"
    assert not broken, f"unresolved refs: {broken[:8]}"


def test_internalised_docs_are_byte_identical_to_lane_source() -> None:
    """Law 3: the copies never drift from the lane source of truth.
    Skipped per-file when the lane tree is absent (standalone clone)."""
    compared = 0
    for root, lane_root in ((SITE / "oss-tools", LANE / "oss-tools"),
                            (SITE / "content-packs", LANE / "content-packs")):
        if not root.is_dir():
            continue
        for p in sorted(root.rglob("*")):
            if not p.is_file() or {".ruff_cache", "__pycache__", ".pytest_cache"} & set(p.parts):
                continue  # runtime caches (ruff/pytest/pyc): tool-local, not prose
            src = lane_root / p.relative_to(root).as_posix()
            if not src.is_file():
                continue  # standalone clone: nothing to compare
            assert p.read_bytes() == src.read_bytes(), (
                f"drift: {p.relative_to(REPO)} != {src}")
            compared += 1
    # 269 = the internalised prose tree (W381: every lane oss-tools +
    # content-packs file EXCEPT __pycache__/*.pyc, .ruff_cache/* and
    # .pytest_cache/* runtime caches, so every provenance ref in site/
    # resolves in a standalone clone).
    assert compared >= 269, f"parity census collapsed: {compared}"


def test_hub_links_every_tool_readme_dynamically() -> None:
    """The hub JS must build site-internal README links for every tool id
    (regression guard on the W381 rewrite of the template string)."""
    hub = (SITE / "oss-tools-hub.html").read_text(encoding="utf-8")
    assert """oss-tools/' + tool.id + '/README.md""" in hub
    assert "../../oss-tools/" not in hub
