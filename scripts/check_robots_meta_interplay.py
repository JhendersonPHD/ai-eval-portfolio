#!/usr/bin/env python3
"""Wave 257 (2026-12-24) — robots-meta <-> X-Robots-Tag <-> sitemap interplay.

Read-only stdlib CLI. Answers the Search-Console question no existing checker
asks: *do the three indexing-decision surfaces on this site agree?*

  * ``<meta name=robots|googlebot content=...>`` inside each HTML page's head;
  * ``X-Robots-Tag`` lines in the Netlify-style ``_headers`` file;
  * ``<loc>`` entries in ``sitemap.xml`` plus ``Disallow`` in ``robots.txt``.

DIVERGENCE from the four robots/sitemap siblings (the overlap is real):
  * ``check_robots_sitemap_alignment.py`` (W251) owns robots-vs-sitemap
    BLOCKING (does a Disallow rule strand an announced URL). It never opens a
    page and never reads a directive.
  * ``check_sitemap_lastmod_parity.py`` (W313) suppresses its
    ``page_not_in_sitemap`` for noindex pages — it notices noindex only to
    excuse absence. It never flags the opposite, dangerous pairing:
    **noindex yet still in the sitemap**.
  * ``check_robots_canonical.py`` (W342) checks Sitemap-line host/scheme +
    canonical hygiene, never robots directives.
  * ``check_xml_feeds.py`` (W294) judges XML well-formedness only.
  This CLI is the first to parse the DIRECTIVES themselves (meta content and
  X-Robots-Tag values), merge them per URL, and audit their interplay with
  sitemap inclusion and robots.txt crawl access.

Laws (findings -> rc 1):
  F1 noindex_in_sitemap       a URL that ``sitemap.xml`` announces whose
                              merged directives say noindex. Google treats a
                              sitemap entry as an indexing signal; a noindex
                              contradiction erodes trust in the whole sitemap.
  F2 header_meta_conflict     X-Robots-Tag and the page's own meta disagree on
                              index-vs-noindex. HTTP layer beats/merges with
                              the document layer (X-Robots-Tag applies even
                              for binaries; sources below), so the meta lies
                              to anyone reading the HTML.
  F3 robots_disallow_hides_noindex
                              a page whose ONLY noindex signal is the meta tag
                              sits under a ``Disallow`` path: crawlers obeying
                              robots.txt never fetch it, so they never see the
                              meta and the URL can still be indexed from
                              inbound links. X-Robots-Tag is the documented
                              escape hatch.
  P1 sitemap_loc_no_page      an announced ``<loc>`` (after query/fragment
                              strip + percent-decode) with no file on disk —
                              its directives are uncheckable, so a stale
                              noindex there is invisible.

Advisories (rc 0 unless --strict-advisories):
  A1 meta_outside_head        robots meta after ``</head>`` — ignored by
                              Google, silently dropped by most crawlers.
  A2 unknown_directive        a robots token outside the published
                              meta-robots vocabulary (typo like ``no-index``).
  A3 meta_within_conflict     index and noindex coexist in one page's metas;
                              the restrictive reading wins but the source is
                              a template bug.
  A4 noindex_without_reason   noindexed page is absent from the sitemap
                              (correct pairing) — recorded, never silent.

SPEC SOURCES (fetched 2026-12-24):
  https://stackoverflow.com/questions/17930932/precedence-of-x-robots-tag-header-vs-robots-meta-tag
  — X-Robots-Tag is the HTTP protocol layer, meta robots the document layer;
  evidence favors the header taking precedence, and every directive found in
  either source is merged, not substituted (a test-env header + a plugin
  index meta yields noindex-in-practice).
  https://developers.google.com/search/docs/crawling-indexing/block-indexing
  — robots.txt blocks CRAWLING but not INDEXING; a blocked URL can still be
  indexed (without content), so noindex must be visible = header, or
  un-blocked meta. robots.txt alone is NOT a noindex mechanism.
  https://www.sitemaps.org/protocol.html — <loc> is the canonical URL of a
  page; announcing a page contradicts a noindex directive.

Exit codes: 0 clean | 1 findings (F*/P* or promoted advisories) | 2 usage/IO.
Payload schema: l3-portfolio/robots-meta-interplay/v1.  Deterministic: no
clock, no network, no writes unless --out-json/--md paths are given; findings
sorted by (law, path, detail).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.parse
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO = Path(__file__).resolve().parent.parent
SCHEMA = "l3-portfolio/robots-meta-interplay/v1"

_META_ROBOTS_RE = re.compile(
    r"""<meta\b[^>]*\b(?:name)\s*=\s*["']?(?:robots|googlebot)["']?[^>]*>""",
    re.I)
_CONTENT_RE = re.compile(r"""\bcontent\s*=\s*["']([^"']*)["']""", re.I)
_HEAD_END_RE = re.compile(r"</head\b", re.I)
_LOC_RE = re.compile(r"<loc>\s*([^<\s]+)\s*</loc>", re.I)

# Google + Bing published meta-robots vocabulary; values may carry parameters.
_KNOWN = {
    "index", "noindex", "follow", "nofollow", "none", "all", "noarchive",
    "nocache", "nosnippet", "noimageindex", "unavailable_after", "nositelinks",
    "noydir", "nopagereading", "max-snippet", "max-image-preview",
    "max-video-preview", "nositelinkssearch", "notranslate", "noodp",
    "noydir", "nositelinkssearchbox",
}
_NEGATIVE = {"noindex", "none"}
_POSITIVE = {"index", "all"}

FINDING_LAWS = {"F1", "F2", "F3", "P1"}


def parse_directives(content: str) -> Tuple[List[Tuple[str, str]], List[str]]:
    """`index, follow, max-image-preview:large` -> ([('index',''),('follow',''),
    ('max-image-preview','large')], unknown_tokens). Case folded; blanks
    dropped; a `:` parameter splits but the name is what we validate."""
    out: List[Tuple[str, str]] = []
    unknown: List[str] = []
    for raw in content.split(","):
        tok = raw.strip()
        if not tok:
            continue
        name, _, param = tok.partition(":")
        name = name.strip().lower()
        if not name:
            continue
        if name not in _KNOWN:
            unknown.append(name)  # grammar is case-insensitive; fold report
        out.append((name, param.strip().lower()))
    return out, unknown


def page_metas(text: str) -> Tuple[List[Tuple[int, str]], List[str], bool]:
    """Returns [(pos, content)] for robots metas, unknown tokens, and whether
    any meta sits AFTER </head> (A1)."""
    metas: List[Tuple[int, str]] = []
    unknown: List[str] = []
    head_end = _HEAD_END_RE.search(text)
    outside = False
    for m in _META_ROBOTS_RE.finditer(text):
        c = _CONTENT_RE.search(m.group(0))
        if not c:
            continue
        _, unk = parse_directives(c.group(1))
        unknown.extend(unk)
        metas.append((m.start(), c.group(1)))
        if head_end and m.start() > head_end.start():
            outside = True
    return metas, unknown, outside


def split_header_blocks(text: str) -> List[Tuple[str, Dict[str, List[str]]]]:
    """Netlify `_headers`: unindented path pattern, 2+ space-indented header
    lines. Returns [(pattern, {name_lower: [values]})] in file order."""
    blocks: List[Tuple[str, Dict[str, List[str]]]] = []
    pat: Optional[str] = None
    cur: Dict[str, List[str]] = {}
    for line in text.splitlines():
        if not line.strip() or line.strip().startswith("#"):
            continue
        if line[0] in " \t":
            if pat is None:
                continue
            name, _, value = line.strip().partition(":")
            if value.strip():
                cur.setdefault(name.strip().lower(), []).append(value.strip())
        else:
            if pat is not None:
                blocks.append((pat, cur))
            pat, cur = line.strip(), {}
    if pat is not None:
        blocks.append((pat, cur))
    return blocks


def header_tags_for(url_path: str,
                    blocks: List[Tuple[str, Dict[str, List[str]]]]
                    ) -> Tuple[List[str], List[str]]:
    """All matching patterns (prefix law: `/*` or `/x/` prefix-matches; an
    exact pattern equals the path). Every matching block applies — Netlify
    merges them — so directives UNION across matches."""
    tags: List[str] = []
    pats: List[str] = []
    for pat, hdrs in blocks:
        base = pat[:-1] if pat.endswith("*") else pat
        if pat == url_path or (base and url_path.startswith(base)):
            pats.append(pat)
            tags.extend(hdrs.get("x-robots-tag", []))
    return tags, pats


def robots_groups(text: str) -> Dict[str, List[Tuple[str, str]]]:
    """User-agent (lowercased) -> ordered [(allow|disallow, path)] rules.
    Comments stripped per RFC 9309."""
    groups: Dict[str, List[Tuple[str, str]]] = {}
    agents: List[str] = []
    saw_rule = False
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        field, _, value = line.partition(":")
        f, v = field.strip().lower(), value.strip()
        if f == "user-agent":
            # a UA line after a rule line starts a NEW group
            if saw_rule:
                agents, saw_rule = [], False
            agents.append(v.lower())
            groups.setdefault(v.lower(), [])
        elif f in ("allow", "disallow"):
            saw_rule = True
            if v:  # RFC 9309: empty Disallow path must be ignored
                for a in agents:
                    groups[a].append((f, v))
    return groups


def blocked_for_star(path: str, groups: Dict[str, List[Tuple[str, str]]]) -> Optional[str]:
    """Longest-path rule wins, allow on tie (Google precedence). `*` group.
    Returns the winning rule text when the path is disallowed."""
    rules = groups.get("*", [])
    best: Optional[Tuple[int, str, str]] = None
    for verb, rule in rules:
        if rule in ("", "/") and verb == "allow":
            continue  # Allow: / is the default; never outranks a Disallow
        m = rule.rstrip("$")
        if m.endswith("*"):
            m = m[:-1]
        if path == m or path.startswith(m):
            if best is None or len(m) > best[0] or (len(m) == best[0]
                                                    and verb == "allow"):
                best = (len(m), verb, rule)
    if best and best[1] == "disallow":
        return best[2]
    return None


def loc_to_rel(loc: str) -> Optional[str]:
    """https://host/dir/page.html?a=1#x -> 'dir/page.html' (percent-decoded);
    None for non-http(s) locs."""
    u = urllib.parse.urlsplit(loc)
    if u.scheme not in ("http", "https"):
        return None
    p = urllib.parse.unquote(u.path).lstrip("/")
    if p.endswith("/"):
        p += "index.html"
    return p.rstrip("/") or "index.html"


def audit(site: Path, sitemap: Path, robots: Path,
          headers: Optional[Path]) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """Pure core: returns (stats, findings/advisories list)."""
    issues: List[Dict[str, Any]] = []
    pages: Dict[str, Path] = {}
    for p in sorted(site.rglob("*.html")):
        pages[p.relative_to(site).as_posix()] = p
    errors: List[str] = []

    # sitemap locs
    locs: List[str] = []
    try:
        locs = _LOC_RE.findall(sitemap.read_text(encoding="utf-8",
                                                 errors="replace"))
    except OSError as exc:
        errors.append(f"sitemap: {exc.strerror or exc}")
    in_sitemap: Dict[str, str] = {}
    for loc in sorted(set(locs)):
        rel = loc_to_rel(loc)
        if rel is None:
            continue
        if rel not in pages:
            issues.append({"law": "P1", "kind": "finding", "path": rel or loc,
                           "detail": f"announced <loc> {loc} has no page on disk",
                           "sources": ["sitemap"]})
        else:
            in_sitemap[rel] = loc

    groups: Dict[str, List[Tuple[str, str]]] = {}
    try:
        groups = robots_groups(robots.read_text(encoding="utf-8",
                                                errors="replace"))
    except OSError as exc:
        errors.append(f"robots.txt: {exc.strerror or exc}")

    blocks: List[Tuple[str, Dict[str, List[str]]]] = []
    if headers is not None and headers.is_file():
        blocks = split_header_blocks(headers.read_text(encoding="utf-8",
                                                       errors="replace"))

    noindex_pages: List[str] = []
    for rel, p in pages.items():
        text = p.read_text(encoding="utf-8", errors="replace")
        metas, unknown, outside = page_metas(text)
        for unk in sorted(set(unknown)):
            issues.append({"law": "A2", "kind": "advisory", "path": rel,
                           "detail": f"unknown directive '{unk}'",
                           "sources": ["meta"]})
        if outside:
            issues.append({"law": "A1", "kind": "advisory", "path": rel,
                           "detail": "robots meta appears after </head> "
                                     "(ignored by crawlers)", "sources": ["meta"]})
        page_dirs: List[Tuple[str, str]] = []
        for _, content in metas:
            ds, _u = parse_directives(content)
            page_dirs.extend(ds)
        names = {d for d, _ in page_dirs}
        if names & _NEGATIVE and names & _POSITIVE:
            issues.append({"law": "A3", "kind": "advisory", "path": rel,
                           "detail": "page meta carries both index and "
                                     "noindex semantics", "sources": ["meta"]})
        url_path = "/" + rel
        tags, pats = header_tags_for(url_path, blocks)
        hdr_dirs: List[Tuple[str, str]] = []
        for t in tags:
            ds, _u = parse_directives(t)
            hdr_dirs.extend(ds)
        hdr_names = {d for d, _ in hdr_dirs}
        meta_neg, meta_pos = bool(names & _NEGATIVE), bool(names & _POSITIVE)
        hdr_neg, hdr_pos = bool(hdr_names & _NEGATIVE), bool(hdr_names & _POSITIVE)
        eff_neg = meta_neg or hdr_neg

        if eff_neg:
            noindex_pages.append(rel)
        if eff_neg and rel in in_sitemap:
            src = "X-Robots-Tag" if hdr_neg else "meta robots"
            issues.append({"law": "F1", "kind": "finding", "path": rel,
                           "detail": f"noindex via {src} yet announced in "
                                     f"sitemap ({in_sitemap[rel]})",
                           "sources": ["sitemap", src]})
        if hdr_neg and meta_pos and not meta_neg:
            issues.append({"law": "F2", "kind": "finding", "path": rel,
                           "detail": "X-Robots-Tag noindex contradicts the "
                                     "page's own index meta (HTTP layer wins)",
                           "sources": ["_headers", "meta"]})
        if hdr_pos and meta_neg and not hdr_neg:
            issues.append({"law": "F2", "kind": "finding", "path": rel,
                           "detail": "X-Robots-Tag index contradicts the "
                                     "page's own noindex meta",
                           "sources": ["_headers", "meta"]})
        blocker = blocked_for_star(url_path, groups)
        if meta_neg and not hdr_neg and blocker and rel not in in_sitemap:
            issues.append({"law": "F3", "kind": "finding", "path": rel,
                           "detail": f"only noindex signal is the meta tag but "
                                     f"robots.txt '{blocker}' blocks the fetch "
                                     "(URL can still index from links)",
                           "sources": ["robots.txt", "meta"]})
        if meta_neg and not hdr_neg and blocker and rel in in_sitemap:
            issues.append({"law": "F3", "kind": "finding", "path": rel,
                           "detail": f"blocked by robots.txt '{blocker}' AND "
                                     "announced in sitemap AND meta-only "
                                     "noindex: three-way contradiction",
                           "sources": ["robots.txt", "sitemap", "meta"]})
        if eff_neg and rel not in in_sitemap and not blocker:
            issues.append({"law": "A4", "kind": "advisory", "path": rel,
                           "detail": "noindexed page absent from sitemap "
                                     "(coherent)", "sources": ["meta"]})

    stats = {
        "pages_scanned": len(pages),
        "sitemap_locs": len(locs),
        "sitemap_pages_on_disk": len(in_sitemap),
        "pages_with_meta": sum(
            1 for rel, p in pages.items()
            if page_metas(p.read_text(encoding="utf-8", errors="replace"))[0]),
        "header_blocks": len(blocks),
        "noindex_pages": sorted(noindex_pages),
        "errors": errors,
    }
    return stats, issues


def build(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="robots-meta <-> X-Robots-Tag <-> sitemap interplay audit")
    ap.add_argument("--site", default=str(REPO / "site"),
                    help="site root containing *.html (default: repo site/)")
    ap.add_argument("--sitemap", default=None,
                    help="sitemap path (default: <site>/sitemap.xml)")
    ap.add_argument("--robots", default=None,
                    help="robots.txt path (default: <site>/robots.txt)")
    ap.add_argument("--headers", default=None,
                    help="_headers path (default: <site>/_headers if present)")
    ap.add_argument("--json", action="store_true", help="schema JSON on stdout")
    ap.add_argument("--out-json", default=None, help="write schema JSON here")
    ap.add_argument("--md", default=None, help="write Markdown report here")
    ap.add_argument("--quiet", action="store_true", help="no human output")
    ap.add_argument("--strict-advisories", action="store_true",
                    help="advisories move rc to 1")
    args = ap.parse_args(argv)

    site = Path(args.site)
    if not site.is_dir():
        print(f"ERROR site not found: {site}", file=sys.stderr)
        return 2
    sitemap = Path(args.sitemap) if args.sitemap else site / "sitemap.xml"
    robots = Path(args.robots) if args.robots else site / "robots.txt"
    if not sitemap.is_file():
        print(f"ERROR sitemap not found: {sitemap}", file=sys.stderr)
        return 2
    if not robots.is_file():
        print(f"ERROR robots.txt not found: {robots}", file=sys.stderr)
        return 2
    headers = (Path(args.headers) if args.headers
               else (site / "_headers" if (site / "_headers").is_file() else None))

    stats, issues = audit(site, sitemap, robots, headers)
    findings = [i for i in issues if i["kind"] == "finding"]
    advisories = [i for i in issues if i["kind"] == "advisory"]
    if stats["errors"]:
        for e in stats["errors"]:
            print(f"ERROR {e}", file=sys.stderr)
        return 2
    issues_sorted = sorted(
        issues, key=lambda i: (i["law"], i["path"], i["detail"]))
    rc = 1 if (findings or (advisories and args.strict_advisories)) else 0
    census: Dict[str, int] = {}
    for i in issues_sorted:
        census[i["law"]] = census.get(i["law"], 0) + 1

    payload = {
        "schema": SCHEMA, "version": "1.0", "verdict": "FAIL" if rc else "PASS",
        "rc": rc, "root": site.name, "stats": stats, "census": census,
        "findings": [i for i in issues_sorted if i["kind"] == "finding"],
        "advisories": [i for i in issues_sorted if i["kind"] == "advisory"],
    }
    if args.md:
        lines = [f"# robots-meta interplay audit — {site}", "",
                 f"Verdict: **{payload['verdict']}** · pages "
                 f"{stats['pages_scanned']} · sitemap locs "
                 f"{stats['sitemap_locs']} · noindex "
                 f"{len(stats['noindex_pages'])} · findings "
                 f"{len(findings)} · advisories {len(advisories)}", "",
                 "| law | kind | path | detail |", "|---|---|---|---|"]
        for i in issues_sorted:
            lines.append(f"| {i['law']} | {i['kind']} | `{i['path']}` | "
                         f"{i['detail']} |")
        Path(args.md).write_text("\n".join(lines) + "\n", encoding="utf-8")
    if args.out_json:
        Path(args.out_json).write_text(json.dumps(payload, indent=1,
                                                  sort_keys=True) + "\n",
                                       encoding="utf-8")
    if args.json:
        print(json.dumps(payload, indent=1, sort_keys=True))
    elif not args.quiet:
        print(f"check_robots_meta_interplay: {payload['verdict']} "
              f"(pages={stats['pages_scanned']} locs={stats['sitemap_locs']} "
              f"findings={len(findings)} advisories={len(advisories)})")
        for i in issues_sorted:
            print(f"  {i['law']} [{i['kind']}] {i['path']}: {i['detail']}")
    return rc


def main(argv: Optional[List[str]] = None) -> int:
    try:
        return build(argv)
    except OSError as exc:
        print(f"ERROR io: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
