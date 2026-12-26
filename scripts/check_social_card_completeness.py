#!/usr/bin/env python3
"""W248 (2026-12-24) — PUBLIC social-card completeness audit (OG + Twitter + canonical).

Read-only, pure stdlib, deterministic, no network.

Every existing validator scans every ``site/**/*.html`` file, so a draft that
is not published keeps their findings red:

  * scripts/check_open_graph_meta.py (W293) — presence + non-empty for
    og:title / og:description / twitter:card / canonical, ALL pages
    (live 2026-12-24: 44 violations).
  * scripts/check_og_twitter_meta.py (W343) — M1-M4 completeness incl.
    og:image + twitter card value validity + twitter:image fallback, ALL pages
    (live: 66 findings / 46 advisories).
  * scripts/check_social_card_parity.py (W170) — og:* vs twitter:* agreement.
  * scripts/check_og_canonical_parity.py (W327) — og vs <title>/description/
    canonical/sitemap/og:image-file agreement.
  * scripts/check_robots_canonical.py (W342) — robots + canonical host +
    duplicate canonical. scripts/check_sitemap_sync.py (W175) — loc<->file.
  * scripts/check_social_card_image_assets.py (W237) /
    scripts/check_og_image_dims.py (W405) — pixels, bytes, ratio.

This CLI owns exactly what none of them do:

S0 PUBLIC SCOPE — a page is public iff a ``<loc>`` in the sitemap resolves to
   its file (``/`` -> ``index.html``; any http(s) host, path only). Files
   absent from the sitemap are a ``non_public_pages`` census and are NEVER
   findings. ``<loc>`` values with no file on disk are counted in
   ``unmapped_locs`` and left to W175's ``stale_sitemap_url`` law.

C1-C5 COMPLETENESS, per public page only — og:title (C1), og:description (C2),
   og:image (C3), twitter:card (C4, value must be summary /
   summary_large_image / app / player), canonical (C5, must be absolute).
   ``_missing`` (line 0) and ``_empty`` (whitespace-only value, tag line)
   kinds per surface, plus ``twitter_card_invalid`` and ``canonical_relative``.
   Both attribute orders parse (property/content, name/content, rel/href).

X1/X2 CARD IDENTITY (advisories, never move rc — W262 warning/violation split)
   — one og:image (X1) or og:title (X2) value carried by more than one public
   page: every share of those pages renders the identical card. Grounding:
   Screaming Frog "Duplicate OG Title"
   (screamingfrog.co.uk/seo-spider/issues/social/duplicate-og-title),
   myog.social "Find Pages That Share One Default OG Image". Advisory, not a
   finding, because a hub page and its detail page legitimately share a
   project hero; the count and page list are the deliverable.

X3 CARDED PAGE OFF SITEMAP (advisory, never moves rc) — an HTML file that is
   ABSENT from the sitemap yet declares a complete share card (all five C1-C5
   surfaces present and non-empty). This is the join no incumbent performs:
   W175 ``check_sitemap_sync.py`` flags the file as ``orphan_page`` with no
   card semantics, W248's S0 drops it from scope so C1-C5 never see it, and
   W343 ``check_og_twitter_meta.py`` (all ``<html>``-tag pages, no sitemap)
   judges its card CLEAN. Each incumbent is individually correct; together
   they leave a blind spot exactly where the video overhaul lands: a new Deep
   Dive page can ship a perfect card while no sitemap entry advertises it.
   Advisory rather than a finding because an off-sitemap page is often
   deliberately unlisted (staging, print, embed targets) — the count and page
   list are the deliverable, the owner decides. Pages carrying no ``<html>``
   tag at all are fragments and never enter X3.

   SCOPE OF THE CLAIM (grounded 2026-12-26, do not overstate): this flags a
   missing DISCOVERY HINT, not proven unreachability. Google states that a
   properly-linked site is usually discovered without a sitemap and that
   "sitemaps are useful suggestions to Googlebot, not absolute requirements"
   (developers.google.com/search/docs/crawling-indexing/sitemaps/overview;
   .../troubleshoot-crawling-errors). Live cross-check on the W346 corpus: 6
   of the 7 X3 pages have inbound internal links (1-23 linking pages each);
   only ``ztb-flame.html`` has none. So X3's value is triage — it points at
   the pages where card completeness and sitemap intent disagree — and an
   inbound-link count is what decides whether a row is actually lost.

Exit codes (current fail-closed law, W259/W263/W346/W246/W247): ``0`` clean ·
``1`` C1-C5 findings · ``2`` usage/IO. Findings sort by
``(page, law, kind, line)``; no wall clock -> byte-identical reruns.

Usage::

    python3 scripts/check_social_card_completeness.py
    python3 scripts/check_social_card_completeness.py --json
    python3 scripts/check_social_card_completeness.py --out reports/social-card-completeness.md
    python3 scripts/check_social_card_completeness.py --site site --sitemap site/sitemap.xml
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCHEMA = "l3-portfolio/social-card-completeness/v1"
REPO = Path(__file__).resolve().parent.parent
DEFAULT_SITE = REPO / "site"
DEFAULT_SITEMAP = DEFAULT_SITE / "sitemap.xml"
VALID_TWITTER_CARDS = ("summary", "summary_large_image", "app", "player")

_LOC_RE = re.compile(r"<loc>\s*([^<\s]+)\s*</loc>", re.I)
_SURFACE_LAW = {"og_title": "C1", "og_description": "C2", "og_image": "C3",
                "twitter_card": "C4", "canonical": "C5"}
_SURFACE_TAG = {"og_title": ("meta", "property", "og:title", "content"),
                "og_description": ("meta", "property", "og:description", "content"),
                "og_image": ("meta", "property", "og:image", "content"),
                "twitter_card": ("meta", "name", "twitter:card", "content"),
                "canonical": ("link", "rel", "canonical", "href")}


def _patterns(surface: str) -> List[re.Pattern]:
    tag, ka, kv, va = _SURFACE_TAG[surface]
    t, a, v, b = (re.escape(x) for x in (tag, ka, kv, va))
    return [
        re.compile(rf"<{t}\b[^>]*\b{a}=[\"']{v}[\"'][^>]*\b{b}=[\"']([^\"']*)[\"']", re.I),
        re.compile(rf"<{t}\b[^>]*\b{b}=[\"']([^\"']*)[\"'][^>]*\b{a}=[\"']{v}[\"']", re.I),
    ]


_PATTERNS = {s: _patterns(s) for s in _SURFACE_TAG}


def surface_value(text: str, surface: str) -> Tuple[Optional[str], int]:
    """``(raw value, line)`` of the first matching tag; ``(None, 0)`` if absent.

    Raw (unstripped) so a whitespace-only value stays distinguishable from a
    missing tag.
    """
    for pat in _PATTERNS[surface]:
        m = pat.search(text)
        if m:
            return m.group(1), text.count("\n", 0, m.start()) + 1
    return None, 0


def sitemap_locs(sitemap: Path) -> List[str]:
    """Sorted unique ``<loc>`` values (urlset and sitemapindex both parse)."""
    text = sitemap.read_text(encoding="utf-8", errors="replace")
    return sorted(set(_LOC_RE.findall(text)))


def loc_to_rel(loc: str, site: Path) -> Optional[str]:
    """Site-relative POSIX path a ``<loc>`` names; ``None`` for off-host paths
    or a path with no file (W175 owns that staleness law)."""
    m = re.match(r"^https?://[^/]+/(.*)$", loc)
    if not m:
        return None
    rel = m.group(1).split("#", 1)[0].split("?", 1)[0]
    if rel == "" or rel.endswith("/"):
        rel += "index.html"
    return rel if (site / rel).is_file() else None


def audit_site(site: Path, sitemap: Path) -> Dict[str, Any]:
    """Public-scoped completeness + card-identity census. Never writes."""
    locs = sitemap_locs(sitemap)
    public: List[str] = []
    seen = set()
    unmapped = 0
    for loc in locs:
        rel = loc_to_rel(loc, site)
        if rel is None:
            unmapped += 1
        elif rel not in seen:
            seen.add(rel)
            public.append(rel)
    public.sort()

    findings: List[Dict[str, Any]] = []
    coverage = {s: {"present": 0, "missing": 0} for s in _SURFACE_TAG}
    uses: Dict[str, Dict[str, List[str]]] = {"og_image": {}, "og_title": {}}
    for rel in public:
        text = (site / rel).read_text(encoding="utf-8", errors="replace")
        for surface, law in _SURFACE_LAW.items():
            raw, line = surface_value(text, surface)
            if raw is None:
                coverage[surface]["missing"] += 1
                findings.append({"page": rel, "law": law,
                                 "kind": f"{surface}_missing", "line": 0,
                                 "detail": "no tag"})
                continue
            if not raw.strip():
                coverage[surface]["missing"] += 1
                findings.append({"page": rel, "law": law,
                                 "kind": f"{surface}_empty", "line": line,
                                 "detail": "whitespace-only value"})
                continue
            coverage[surface]["present"] += 1
            val = raw.strip()
            if surface == "twitter_card" and val.lower() not in VALID_TWITTER_CARDS:
                findings.append({"page": rel, "law": law,
                                 "kind": "twitter_card_invalid", "line": line,
                                 "detail": val})
            if surface == "canonical" and "://" not in val:
                findings.append({"page": rel, "law": law,
                                 "kind": "canonical_relative", "line": line,
                                 "detail": val})
            if surface in uses:
                uses[surface].setdefault(val, []).append(rel)
    findings.sort(key=lambda f: (f["page"], f["law"], f["kind"], f["line"]))

    advisories = []
    for law, kind, table in (("X1", "og_image_shared", uses["og_image"]),
                             ("X2", "og_title_shared", uses["og_title"])):
        for val in sorted(table):
            pages = sorted(table[val])
            if len(pages) > 1:
                advisories.append({"law": law, "kind": kind, "value": val,
                                   "pages": pages, "count": len(pages)})

    non_public = sorted(p.relative_to(site).as_posix()
                        for p in site.rglob("*.html")
                        if p.relative_to(site).as_posix() not in seen)

    # X3 — a non-public page that nonetheless declares a COMPLETE card.
    # Judged here rather than in C1-C5 because S0 keeps non-public pages out
    # of the finding laws; this advisory is the only place the two scopes
    # meet. A fragment (no <html> tag) is not a page and never qualifies.
    carded_off_sitemap: List[str] = []
    for rel in non_public:
        text = (site / rel).read_text(encoding="utf-8", errors="replace")
        if "<html" not in text.lower():
            continue
        if all((surface_value(text, s)[0] or "").strip()
               for s in _SURFACE_LAW):
            carded_off_sitemap.append(rel)
    if carded_off_sitemap:
        advisories.append({"law": "X3", "kind": "carded_page_off_sitemap",
                           "value": "", "pages": carded_off_sitemap,
                           "count": len(carded_off_sitemap)})
    advisories.sort(key=lambda a: (a["law"], a["value"]))
    return {
        "schema": SCHEMA, "site": str(site), "sitemap": str(sitemap),
        "sitemap_locs": len(locs), "unmapped_locs": unmapped,
        "public_pages": public, "public_page_count": len(public),
        "non_public_pages": non_public, "coverage": coverage,
        "findings": findings,
        "by_law": {law: sum(1 for f in findings if f["law"] == law)
                   for law in ("C1", "C2", "C3", "C4", "C5")},
        "by_kind": {k: sum(1 for f in findings if f["kind"] == k)
                    for k in sorted({f["kind"] for f in findings})},
        "advisories": advisories, "clean": not findings,
    }


def render_md(p: Dict[str, Any]) -> str:
    cov, n = p["coverage"], p["public_page_count"]
    laws = " · ".join(f"{k} {v}" for k, v in sorted(p["by_law"].items()))
    lines = [
        "# Public social-card completeness audit", "",
        f"- schema: `{p['schema']}`",
        f"- sitemap: `{p['sitemap']}` · locs: {p['sitemap_locs']} · "
        f"unmapped (W175 axis): {p['unmapped_locs']}",
        f"- public pages: {n} · non-public (census, never findings): "
        f"{len(p['non_public_pages'])}",
        "- coverage: " + " · ".join(f"{s} {cov[s]['present']}/{n}"
                                    for s in sorted(cov)),
        f"- **findings: {len(p['findings'])}** ({laws})",
        f"- card-identity advisories (rc-neutral): {len(p['advisories'])}",
    ]
    if p["findings"]:
        lines += ["", "## Findings", "",
                  "| page | law | kind | line | detail |", "|---|---|---|---|---|"]
        lines += [f"| `{f['page']}` | {f['law']} | {f['kind']} | {f['line']} | "
                  f"`{f['detail']}` |" for f in p["findings"]]
    if p["advisories"]:
        lines += ["", "## Card-identity advisories", "",
                  "| law | kind | pages | value |", "|---|---|---|---|"]
        lines += [f"| {a['law']} | {a['kind']} | {a['count']} | `{a['value']}` |"
                  for a in p["advisories"]]
        x3 = [a for a in p["advisories"] if a["law"] == "X3"]
        if x3:
            lines += ["", "### X3 carded pages absent from the sitemap", "",
                      "Complete share card, no sitemap `<loc>`. This is a "
                      "missing DISCOVERY HINT, not proven unreachability: "
                      "Google states a properly-linked page is usually "
                      "discovered without a sitemap "
                      "(developers.google.com/search/docs/crawling-indexing/"
                      "sitemaps/overview), so check inbound links before "
                      "treating a row as lost. W175 owns the orphan law.", ""]
            lines += [f"- `{r}`" for r in x3[0]["pages"]]
    lines += ["", "## Non-public pages (census)", ""]
    lines += [f"- `{r}`" for r in p["non_public_pages"]]
    return "\n".join(lines) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--site", default=str(DEFAULT_SITE))
    ap.add_argument("--sitemap", default=str(DEFAULT_SITEMAP))
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--out", default=None)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)
    site, sitemap = Path(args.site), Path(args.sitemap)
    if not site.is_dir() or not sitemap.is_file():
        print(f"social-card-completeness: bad --site/--sitemap: {site} / {sitemap}",
              file=sys.stderr)
        return 2
    payload = audit_site(site, sitemap)
    md = render_md(payload)
    if args.out:
        out = Path(args.out)
        try:
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(md, encoding="utf-8")
        except OSError as exc:
            print(f"social-card-completeness: cannot write {out}: {exc}",
                  file=sys.stderr)
            return 2
    if args.json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    elif not args.quiet:
        print(md, end="")
    return 1 if not payload["clean"] else 0


if __name__ == "__main__":
    sys.exit(main())
