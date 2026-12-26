#!/usr/bin/env python3
"""check_canonical_https_consistency.py — W210 canonical-identity parity.

Read-only, pure-stdlib CLI. The same URL is announced to the world by up to
FOUR declaration channels per page: ``<link rel=canonical>``, ``og:url``, the
sitemap ``<loc>`` and (for feed-covered articles) the Atom ``<link rel=alternate
type=text/html>``. Google treats these as CONSOLIDATING signals — Search
Central lists "specifying different canonical URLs for the same page through
different methods" as an explicit anti-pattern; the canonical element and the
sitemap are both preference signals and disagreeing signals get resolved
against you. A slash is not decoration either: "To slash or not to slash"
(Search Central blog 2010) — ``/x`` and ``/x/`` are two distinct resources,
and one page announced both ways splits its ranking signal in two.

WHY THIS IS NOT A REPEAT. Every sibling wave owns a PAIR or a PRESENCE check:
  * scripts/canonical_url_audit_cli.py (W282)  canonical vs og:url vs sitemap
    per PAGE (page-centric; never intersects the feed channel; never asks
    slash policy of an already-equal triple).
  * tools/check_canonical_hreflang.py (W368)   trailing-slash MINORITY variant
    over canonical/hreflang/ANCHORS (links, not og:url/sitemap/feed).
  * scripts/check_robots_canonical.py (W336)   robots.txt Sitemap: lines +
    canonical host/scheme only.
  * scripts/check_canonical_https.py (W347)    STATIC markup vs LIVE fetch.
  * scripts/check_seo_meta.py (W253)           presence.
NONE computes the CROSS-CHANNEL identity set: is logical path P declared to
different origins, or with different trailing-slash policy, by canonical vs
og:url vs sitemap vs feed? This CLI is that intersection; channel MEMBERSHIP
(page without og:url, loc without a page file, canonical not in sitemap) is
counted in the census but NEVER re-fired — those are W282/W180's findings.

Laws (schema l3-portfolio/canonical-identity-consistency/v1):
  C1 origin_fork      canonical/og:url/sitemap identity whose resolved
                      scheme://host differs from the corpus dominant origin.
                      Off-origin FEED alternates are legitimate syndication
                      targets (this site links GitHub release notes) and route
                      to A2, never C1.
  C2 slash_disagreement the same logical path is declared by >=2 channels with
                      conflicting trailing-slash policy (``/x`` vs ``/x/``).
                      Root ``/`` and collapse-irrelevant names cannot conflict.
  A1 index_not_collapsed  a channel announces ``.../index.html`` instead of the
                      collapsed directory form — a slash-family warning.
  A2 feed_external    feed alternate link off the dominant origin (list-only).
  census (never fired) canonical_orphans / sitemap_ghost_locs / og_missing /
  canonical_missing / relative_resolved / channel_counts.
Exit: 0 clean; 1 any C1/C2; 2 input law (missing root, empty corpus, unreadable
sitemap when --require-sitemap, bad --max-examples). Deterministic byte-output.

Grounded 2026-12-26 (live): developers.google.com/search/docs/crawling-indexing/
canonicalization ; developers.google.com/search/blog/2010/04/to-slash-or-not-to-
slash ; support.google.com/webmasters/answer/10347851 ; searchengineland.com/
guide/canonical-urls.
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import re
import sys
from urllib.parse import urlsplit

VERSION = "1.0.0"
SCHEMA = "l3-portfolio/canonical-identity-consistency/v1"

# blank out comment/script/style interiors so a markup example never parses as
# a live tag, while PRESERVING newlines (offsets keep their true line numbers)
_BLOCK = re.compile(r"<!--.*?-->|<(script|style)\b.*?</\1\s*>", re.S | re.I)
_CANON = re.compile(
    r"<link\b[^>]*?rel=([\"'])canonical\1[^>]*?href=([\"'])(.*?)\2"
    r"|<link\b[^>]*?href=([\"'])(.*?)\4[^>]*?rel=([\"'])canonical\6", re.I)
_OGURL = re.compile(
    r"<meta\b[^>]*?property=([\"'])og:url\1[^>]*?content=([\"'])(.*?)\2"
    r"|<meta\b[^>]*?content=([\"'])(.*?)\4[^>]*?property=([\"'])og:url\6", re.I)
_LOC = re.compile(r"<loc>\s*([^<\s]+)\s*</loc>", re.I)
_FEEDLINK = re.compile(r"<link\b([^>]*)/?>", re.I)
_ATTR = re.compile(r"([\w:-]+)=([\"'])(.*?)\2", re.S)


class InputError(Exception):
    pass


def _line_of(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def strip_blocks(html: str) -> str:
    return _BLOCK.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), html)


def logical_path(path: str) -> str:
    """collapse /index.html to /; empty/None path to /."""
    if not path:
        return "/"
    low = path.lower()
    if low.endswith("/index.html") or low.endswith("/index.htm"):
        return path[: path.lower().rindex("index")].rstrip("/") + "/"
    return path


def harvest_page(stripped: str):
    out = []
    for m in _CANON.finditer(stripped):
        url = m.group(3) if m.group(3) is not None else m.group(5)
        out.append(("canonical", url, _line_of(stripped, m.start())))
    for m in _OGURL.finditer(stripped):
        url = m.group(3) if m.group(3) is not None else m.group(5)
        out.append(("og:url", url, _line_of(stripped, m.start())))
    return out


def harvest_feed(stripped: str):
    out = []
    for m in _FEEDLINK.finditer(stripped):
        attrs = {k.lower(): v for k, _q, v in _ATTR.findall(m.group(1))}
        if attrs.get("rel") == "alternate" and "html" in (attrs.get("type") or ""):
            href = attrs.get("href", "")
            if href:
                out.append(("feed", href, _line_of(stripped, m.start())))
    return out


def resolve(raw: str, dominant_origin):
    """-> (origin, path, relative). Relative URLs resolve against the dominant
    origin. Unparseable hostless URL with no dominant origin -> (None,..)."""
    u = urlsplit(raw.strip())
    if not u.netloc:
        if dominant_origin is None:
            return None, None, False
        return dominant_origin, logical_path(u.path), True
    return "%s://%s" % (u.scheme, u.netloc), logical_path(u.path), False


def scan(site_dir: str, require_sitemap: bool):
    site_dir = site_dir.rstrip("/")
    pages = sorted(glob.glob(os.path.join(site_dir, "*.html")))
    sm_path = os.path.join(site_dir, "sitemap.xml")
    fd_path = os.path.join(site_dir, "feed.xml")
    if require_sitemap and not os.path.isfile(sm_path):
        raise InputError("no sitemap at %s" % sm_path)

    raw_rows = []          # (channel, relfile, line, url)
    for f in pages:
        html = open(f, encoding="utf-8", errors="replace").read()
        rel = os.path.relpath(f)
        for ch, url, ln in harvest_page(strip_blocks(html)):
            raw_rows.append((ch, rel, ln, url))
    sm_rows = []
    if os.path.isfile(sm_path):
        sm = open(sm_path, encoding="utf-8", errors="replace").read()
        for m in _LOC.finditer(sm):
            sm_rows.append(("sitemap", os.path.relpath(sm_path),
                            _line_of(sm, m.start()), m.group(1)))
    fd_rows = []
    if os.path.isfile(fd_path):
        fd = open(fd_path, encoding="utf-8", errors="replace").read()
        for ch, url, ln in harvest_feed(strip_blocks(fd)):
            fd_rows.append((ch, os.path.relpath(fd_path), ln, url))

    origins = []
    for _ch, _f, _ln, url in raw_rows + sm_rows:
        u = urlsplit(url.strip())
        if u.netloc:
            origins.append("%s://%s" % (u.scheme, u.netloc))
    dominant = None
    if origins:
        dominant = max(dict.fromkeys(origins), key=origins.count)
    identities = []
    relative_resolved = 0
    for ch, f, ln, url in raw_rows + sm_rows + fd_rows:
        origin, path, rel = resolve(url, dominant)
        if origin is None:
            continue
        if rel and ch != "feed":
            relative_resolved += 1
        identities.append({"channel": ch, "file": f, "line": ln, "origin": origin,
                           "path": path, "raw_path": urlsplit(url.strip()).path,
                           "raw": url, "relative": rel})

    by_path = {}
    for row in identities:
        base = row["path"].rstrip("/") or "/"
        by_path.setdefault((row["origin"], base), []).append(row)

    findings, advisories = [], []
    for (origin, base), rows in sorted(by_path.items()):
        channels = {r["channel"] for r in rows}
        forms = {r["path"] for r in rows}
        bare = {p for p in forms if not p.endswith("/") and len(p) > 1}
        slashed = {p for p in forms if p.endswith("/") and p != "/"}
        if bare and slashed and len(channels) >= 2:
            for r in sorted(rows, key=lambda r: (r["file"], r["line"])):
                if r["path"] in bare or (r["path"].endswith("/")
                                         and r["path"] != "/"):
                    findings.append({
                        "code": "C2", "file": r["file"], "line": r["line"],
                        "channel": r["channel"], "origin": origin,
                        "logical_path": base,
                        "detail": "slash fork on %s: %s declares %s while "
                                  "channels disagree %s"
                                  % (base, r["channel"], r["path"],
                                     sorted(bare | slashed)),
                        "stat": r["raw"]})
        for r in rows:
            pl = r["raw_path"].lower()
            if pl.endswith("/index.html") or pl.endswith("/index.htm"):
                advisories.append({
                    "code": "A1", "file": r["file"], "line": r["line"],
                    "channel": r["channel"],
                    "detail": "announces %s instead of collapsed directory form"
                              % r["raw_path"], "stat": r["raw"]})

    for r in identities:
        if r["channel"] == "feed":
            if r["origin"] != dominant:
                advisories.append({
                    "code": "A2", "file": r["file"], "line": r["line"],
                    "channel": "feed",
                    "detail": "off-origin syndication target %s (legitimate; "
                              "never a C1)" % r["origin"], "stat": r["raw"]})
        elif r["origin"] != dominant:
            findings.append({
                "code": "C1", "file": r["file"], "line": r["line"],
                "channel": r["channel"],
                "detail": "identity origin %s != dominant %s"
                          % (r["origin"], dominant), "stat": r["raw"]})

    def paths_of(ch):
        return {r["path"] for r in identities
                if r["channel"] == ch and r["origin"] == dominant}
    p_canon, p_og = paths_of("canonical"), paths_of("og:url")
    p_sm = paths_of("sitemap")
    p_feed = {r["path"] for r in identities
              if r["channel"] == "feed" and r["origin"] == dominant}
    page_paths = {logical_path("/" + os.path.basename(f)) for f in pages}
    census = {
        "pages": len(pages),
        "channel_counts": {ch: sum(1 for r in identities if r["channel"] == ch)
                           for ch in ("canonical", "og:url", "sitemap", "feed")},
        "dominant_origin": dominant,
        "canonical_orphans": sorted(p_canon - p_sm),
        "sitemap_ghost_locs": sorted(p_sm - page_paths),
        "og_missing": sorted(p_canon - p_og),
        "canonical_missing": sorted(page_paths - p_canon),
        "feed_orphans": sorted(p_feed - p_sm),
        "relative_resolved": relative_resolved,
    }
    return identities, findings, advisories, census


def render(findings, advisories, census, max_examples):
    L = ["# Canonical identity parity (W210)", "",
         "schema `%s` v%s · read-only stdlib · channels canonical/og:url/"
         "sitemap/feed" % (SCHEMA, VERSION), "",
         "|census|value|", "|---|---|",
         "|pages|%d|" % census["pages"],
         "|dominant origin|%s|" % census["dominant_origin"],
         "|declarations|%s|" % census["channel_counts"],
         "|canonical orphans (not in sitemap)|%d|" % len(census["canonical_orphans"]),
         "|sitemap ghost locs (no file)|%d|" % len(census["sitemap_ghost_locs"]),
         "|pages missing og:url|%d|" % len(census["og_missing"]),
         "|pages missing canonical|%d|" % len(census["canonical_missing"]),
         "|feed orphans (not in sitemap)|%d|" % len(census["feed_orphans"]),
         "|relative URLs resolved|%d|" % census["relative_resolved"], "",
         "**Findings:** %d  |  **Advisories:** %d" % (len(findings), len(advisories)),
         ""]
    for f in findings[:max_examples]:
        L.append("- **%s** %s:%d [%s] %s"
                 % (f["code"], f["file"], f["line"], f["channel"], f["detail"]))
    for a in advisories[:max_examples]:
        L.append("- (%s) %s:%d [%s] %s"
                 % (a["code"], a["file"], a["line"], a["channel"], a["detail"]))
    if len(findings) + len(advisories) > max_examples:
        L.append("- … truncated by --max-examples %d" % max_examples)
    L.append("")
    return "\n".join(L)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="W210 canonical HTTPS + trailing-slash cross-channel parity")
    ap.add_argument("--site-dir", default="site")
    ap.add_argument("--out", help="write Markdown report here")
    ap.add_argument("--json-out", help="write JSON receipt here")
    ap.add_argument("--max-examples", type=int, default=20)
    ap.add_argument("--require-sitemap", action="store_true")
    args = ap.parse_args(argv)
    if args.max_examples < 1:
        print("InputError: --max-examples must be >= 1", file=sys.stderr)
        return 2
    if not os.path.isdir(args.site_dir):
        print("InputError: no site dir %s" % args.site_dir, file=sys.stderr)
        return 2
    try:
        identities, findings, advisories, census = scan(
            args.site_dir, args.require_sitemap)
    except InputError as e:
        print("InputError: %s" % e, file=sys.stderr)
        return 2
    findings.sort(key=lambda r: (r["file"], r["line"], r["code"], str(r["stat"])))
    advisories.sort(key=lambda r: (r["file"], r["line"], r["code"], str(r["stat"])))
    rc = 1 if findings else 0
    totals = {"declarations": len(identities), "findings": len(findings),
              "advisories": len(advisories),
              "C1": sum(1 for f in findings if f["code"] == "C1"),
              "C2": sum(1 for f in findings if f["code"] == "C2"),
              "A1": sum(1 for a in advisories if a["code"] == "A1"),
              "A2": sum(1 for a in advisories if a["code"] == "A2")}
    payload = {"schema": SCHEMA, "version": VERSION, "tool": "check_canonical_https_consistency.py",
               "site_dir": args.site_dir, "exit_code": rc, "totals": totals,
               "census": census, "findings": findings[:args.max_examples],
               "advisories": advisories[:args.max_examples],
               "findings_total": len(findings), "advisories_total": len(advisories)}
    md = render(findings, advisories, census, args.max_examples)
    if args.out:
        with open(args.out, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(md)
    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(payload, fh, indent=1, sort_keys=True, ensure_ascii=False)
            fh.write("\n")
    if not args.out and not args.json_out:
        print(md)
    print("W210 canonical-identity parity: declarations=%d findings=%d "
          "(C1=%d C2=%d) advisories=%d rc=%d"
          % (len(identities), len(findings), totals["C1"], totals["C2"],
             len(advisories), rc))
    return rc


if __name__ == "__main__":
    sys.exit(main())
