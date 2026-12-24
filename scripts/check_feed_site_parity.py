#!/usr/bin/env python3
"""check_feed_site_parity.py — RSS/Atom/sitemap -> live-site parity auditor (W250).

Read-only, stdlib-only, deterministic. The portfolio publishes ``site/feed.xml``
(Atom) and ``site/sitemap.xml``; readers key on identifiers and dates, and
search engines only ever see a URL that still resolves on the deployed site.
A feed entry whose target was renamed, deleted, or hand-typed away from the
canonical page silently serves a dead deep link — none of the three existing
auditors catches that jointly:

  DIVERGENCE (why a new tool):
    * tools/check_feed_validity.py (W208) audits F1-F4 format laws on whatever
      documents you hand it (guid uniqueness, ISO vs RFC822, https enclosures)
      but knows NOTHING about the site root: it never asks whether the entry
      URL exists on disk.
    * scripts/check_xml_feeds.py (et6 W294) checks two FIXED targets for
      well-formedness, https law and loc/id uniqueness, but judges NO date at
      all, supports no RSS, and never resolves a URL against the filesystem.
    * build_walkthrough_release_feed.py --check-sitemap (W409 L6) proves the
      builder's own output resolves, via the builder's import graph — it is a
      build-time self-check, not a standalone audit CLI over arbitrary feeds.
  This CLI unifies the three law families — identifier uniqueness, per-feed
  type date format, and live-site URL resolution — over any set of feed/
  sitemap documents, with feed<->sitemap coverage as a census.

TARGETS: positional FILE... plus every ``*.xml`` directly under --root
(default: the portfolio ``site/``) that is a recognized feed/sitemap root.
Unrecognized roots (neither Atom ``feed``, nor ``rss``/``rdf:RDF``, nor
sitemaps.org ``urlset``) are SKIPPED with a census note, never an error.

HOST LAW: the site host comes from --base-host, else the first line of
``<root>/CNAME``, else ``jonathonhendersonphd.com``. A URL on that host MUST
resolve to a file under the root; URLs on any other host are external
(advisory A1 census, never a finding — release-notes entries legitimately
point at github.com blobs).

    G1_duplicate_guid      second occurrence of a stripped, case-sensitive
                           identifier (Atom <id> / RSS <guid> / sitemap <loc>)
                           inside ONE file; attributed to the second entry.
    K1_entry_without_identifier
                           an entry with no guid/id/loc text at all — the
                           reader has nothing to key on and nothing resolves.
    D1_bad_date            date element violating its feed-type format law:
                           Atom <published>/<updated> and RSS <pubDate>/
                           <lastBuildDate> follow W208's law (Atom MUST be
                           ISO8601/RFC3339 WITH offset; RSS MUST be RFC822 per
                           email.utils grammar); sitemap <lastmod> MUST be a
                           W3C date or date-time (sitemaps.org/protocol.html);
                           a date-time WITHOUT offset is advisory A3, not a
                           finding. Absent dates are not judged (optional per
                           spec); an empty date element is skipped as absent.
                           Feed-level (channel/feed root) dates are judged the
                           same law with entry="<feed>".
    U1_url_not_on_disk     site-host URL whose decoded path is not a file
                           under the root ("/" -> index.html; a trailing "/"
                           resolves <path>/index.html).
    U2_url_not_https       entry link/loc/enclosure URL — and any identifier
                           that is URL-shaped or bare-relative — lacking the
                           https:// scheme. An OPAQUE identifier (urn:uuid:…,
                           mailto:) is exempt from resolution: RSS guid/Atom
                           id need not be URLs (validator.w3.org/feed; the
                           W208 no-normalization law).
    U3_url_path_escape     site-host URL whose normalized path would resolve
                           OUTSIDE the root ("..") — fail-closed as a finding.

ADVISORIES (never move rc):
    A1_external_host       site-foreign URL (counted; github blobs etc.).
    A2_page_uncovered      --page-census: top-level site/*.html never named by
                           any site-host URL in any audited document (coverage
                           census, not a law — the feed is a subset by design).
    A3_lastmod_no_offset   sitemap lastmod datetime without UTC offset
                           (Google accepts it; W252's freshness rule wants it).

STRUCTURAL (rc 1, fail-closed): a named/required target unreadable or XML not
well-formed (with parser line/col in detail).

Exit codes: 0 = no findings, 2 = findings, 1 = structural.

CLI:
    FILE...               explicit documents to audit (repeat of a root target
                          collapses — one file audited once per run)
    --root DIR            site root (default: portfolio ``site/``); its
                          *.xml children are auto-targeted; --no-root-targets
                          audits ONLY the positional files
    --base-host HOST      canonical host override
    --page-census         emit A2 per-page advisories
    --json                machine envelope (schema l3-portfolio/
                          feed-site-parity-audit/v1)
    --quiet               suppress the human summary line

Importable API: ``audit_file(path, root, base_host)``, ``run(files, root,
base_host, page_census)``. No git, no network, no writes, no clock.
"""
from __future__ import annotations

import argparse
import datetime as dt
import email.utils
import json
import posixpath
import sys
import urllib.parse
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO = Path(__file__).resolve().parents[1]
DEFAULT_ROOT = REPO / "site"
DEFAULT_HOST = "jonathonhendersonphd.com"
ATOM_NS = "http://www.w3.org/2005/Atom"
SCHEMA = "l3-portfolio/feed-site-parity-audit/v1"


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _text(el: Optional[ET.Element]) -> str:
    return ((el.text or "").strip() if el is not None else "")


def _classify(root: ET.Element) -> str:
    ln = _local(root.tag)
    if ln == "feed" and root.tag.startswith("{" + ATOM_NS + "}"):
        return "atom"
    if ln in ("rss", "RDF"):
        return "rss"
    if ln == "urlset":
        return "sitemap"
    return "other"


def iso_with_offset(text: str) -> bool:
    """Atom/RFC3339 law: parseable ISO8601 date-time carrying a UTC offset."""
    s = text.strip()
    if s.endswith("Z") or s.endswith("z"):
        s = s[:-1] + "+00:00"
    try:
        d = dt.datetime.fromisoformat(s)
    except ValueError:
        return False
    return d.tzinfo is not None

def rfc822(text: str) -> bool:
    """RSS pubDate law (same grammar as W208 F3): email.utils parseable."""
    try:
        return email.utils.parsedate_to_datetime(text.strip()) is not None
    except (ValueError, TypeError):
        return False


def w3c_datetime(text: str) -> Tuple[bool, bool]:
    """Sitemap lastmod: (ok, has_offset_or_z). Date-only -> (True, True)
    (W3C date is unambiguous UTC per sitemaps.org); naive datetime ->
    (True, False); garbage -> (False, False)."""
    s = text.strip()
    try:
        dt.date.fromisoformat(s)
        return True, True
    except ValueError:
        pass
    has_off = s.endswith("Z") or s.endswith("z") or "+" in s[10:] or (
        len(s) >= 16 and s[13] == "-"
    )
    probe = s
    if has_off and (probe.endswith("Z") or probe.endswith("z")):
        probe = probe[:-1] + "+00:00"
    try:
        dt.datetime.fromisoformat(probe)
        return True, has_off
    except ValueError:
        return False, False


class DocResult:
    def __init__(self, path: Path, kind: str) -> None:
        self.path = path
        self.kind = kind
        self.entries = 0
        self.findings: List[Dict[str, Any]] = []
        self.advisories: List[Dict[str, Any]] = []
        self.urls_seen: List[str] = []  # site-host entry/link URLs (for census)


def _check_url(url: str, root: Path, base_host: str) -> Tuple[str, str]:
    """Return (verdict, detail): verdict in {ok, external, https, escape, disk}."""
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme != "https":
        return "https", f"scheme {parsed.scheme or '(relative)'}"
    host = parsed.netloc.lower()
    if host != base_host.lower():
        return "external", host
    path = urllib.parse.unquote(parsed.path)
    if path in ("", "/"):
        rel = "index.html"
    else:
        rel = path.lstrip("/")
        if path.endswith("/"):
            rel += "index.html"
    if any(seg == ".." for seg in path.split("/")):
        return "escape", path
    norm = posixpath.normpath("/" + rel).lstrip("/")
    if not (root / norm).is_file():
        return "disk", norm
    return "ok", norm


def _date_law(kind: str) -> Tuple[str, ...]:
    if kind == "atom":
        return ("published", "updated")
    if kind == "rss":
        return ("pubDate", "lastBuildDate", "pubdate")
    return ("lastmod",)


def _url_judged(s: str) -> bool:
    """True when an identifier/loc value must obey the URL laws: it either
    looks like a URL (scheme://) or is a bare relative path (no scheme — a
    feed MUST use absolute URLs). An opaque identifier (urn:uuid:…, mailto:)
    is exempt from resolution, matching the W3C feed validator."""
    return "://" in s or ":" not in s


def _kid(el: ET.Element, name: str) -> Optional[ET.Element]:
    for c in el:
        if _local(c.tag) == name:
            return c
    return None


def _kids(el: ET.Element, name: str) -> List[ET.Element]:
    return [c for c in el if _local(c.tag) == name]


def audit_file(path: Path, root: Path, base_host: str) -> DocResult:
    """Audit one feed/sitemap document; raises OSError/ET.ParseError upward."""
    tree = ET.parse(path)
    kind = _classify(tree.getroot())
    res = DocResult(path, kind)
    if kind == "other":
        return res
    rel_name = path.name

    def emit(entry: str, ftype: str, detail: str) -> None:
        res.findings.append(
            {"file": rel_name, "entry": entry, "kind": ftype, "detail": detail}
        )

    seen_ids: Dict[str, str] = {}
    if kind == "atom":
        entries = _kids(tree.getroot(), "entry")
        items = [(_text(_kid(e, "id")) or f"entry[{i}]", e)
                 for i, e in enumerate(entries)]
    elif kind == "rss":
        chans = [c for c in tree.getroot().iter() if _local(c.tag) == "channel"]
        ch = chans[0] if chans else tree.getroot()
        its = _kids(ch, "item")
        items = [(_text(_kid(it, "guid")) or _text(_kid(it, "title")) or f"item[{i}]", it)
                 for i, it in enumerate(its)]
    else:  # sitemap
        us = _kids(tree.getroot(), "url")
        items = [(_text(_kid(u, "loc")) or f"url[{i}]", u)
                 for i, u in enumerate(us)]

    res.entries = len(items)

    def one_date(tag: str, label: str, value: str) -> None:
        if kind == "sitemap":
            ok, off = w3c_datetime(value)
            if not ok:
                emit(label, "D1_bad_date", f"{tag}={value!r} not a W3C datetime")
            elif not off:
                res.advisories.append(
                    {"file": rel_name, "entry": label, "kind": "A3_lastmod_no_offset",
                     "detail": f"{tag}={value!r} naive datetime"})
        elif kind == "rss":
            if not rfc822(value):
                emit(label, "D1_bad_date", f"{tag}={value!r} not RFC822")
        else:
            if not iso_with_offset(value):
                emit(label, "D1_bad_date", f"{tag}={value!r} not ISO8601-with-offset")

    # feed-level dates
    feed_level = tree.getroot() if kind != "rss" else (chans[0] if kind == "rss" and chans else tree.getroot())
    for tag in _date_law(kind):
        for sub in _kids(feed_level, tag):
            v = _text(sub)
            if v:
                one_date(tag, "<feed>", v)

    for label, el in items:
        # identifier
        if kind == "atom":
            ident = _text(_kid(el, "id"))
            link = _kid(el, "link")
            link_href = link.get("href") if link is not None else None
            primary = ident
        elif kind == "rss":
            ident = _text(_kid(el, "guid"))
            link_href = _text(_kid(el, "link")) or None
            primary = ident or link_href
        else:
            ident = None
            link_href = None
            primary = _text(_kid(el, "loc"))
        if not primary:
            emit(label, "K1_entry_without_identifier",
                 "entry has no guid/id/loc value — nothing resolves on the site")
            continue
        key = primary.strip()
        if key in seen_ids:
            emit(label, "G1_duplicate_guid",
                 f"identifier {key!r} first seen at {seen_ids[key]!r}")
        else:
            seen_ids[key] = label
        # date law per entry
        for tag in _date_law(kind):
            nodes = _kids(el, tag)
            for sub in nodes:
                v = _text(sub)
                if v:
                    one_date(tag, label, v)
        # URL laws: primary identifier (only when URL-shaped) + links
        urls = [primary] if _url_judged(primary) else []
        if link_href:
            urls.append(link_href)
        if kind == "atom":
            for lk in _kids(el, "link"):
                h = lk.get("href")
                if h:
                    urls.append(h)
        elif kind == "rss":
            for enc in _kids(el, "enclosure"):
                h = enc.get("url")
                if h:
                    urls.append(h)
        for u in dict.fromkeys(urls):
            verdict, detail = _check_url(u, root, base_host)
            if verdict == "external":
                res.advisories.append(
                    {"file": rel_name, "entry": label, "kind": "A1_external_host",
                     "detail": f"{u!r} host {detail}"})
            elif verdict == "https":
                emit(label, "U2_url_not_https", f"{u!r}: {detail}")
            elif verdict == "escape":
                emit(label, "U3_url_path_escape", f"{u!r} path escapes root")
            elif verdict == "disk":
                emit(label, "U1_url_not_on_disk", f"{u!r} -> {detail} missing")
            else:
                res.urls_seen.append(u)
    return res


def base_host_for(root: Path, override: Optional[str]) -> str:
    if override:
        return override.strip()
    cname = root / "CNAME"
    if cname.is_file():
        first = cname.read_text(encoding="utf-8", errors="replace").splitlines()
        if first and first[0].strip():
            return first[0].strip()
    return DEFAULT_HOST


def run(files: List[Path], root: Path, base_host: str,
        page_census: bool) -> Tuple[Dict[str, Any], int]:
    docs: List[DocResult] = []
    structural: List[Dict[str, Any]] = []
    skipped: List[str] = []
    for p in sorted(set(files), key=str):
        try:
            res = audit_file(p, root, base_host)
        except (OSError, ET.ParseError) as exc:
            structural.append({"file": str(p), "kind": "structural",
                               "detail": str(exc)})
            continue
        if res.kind == "other":
            skipped.append(p.name)
            continue
        docs.append(res)
    findings = [f for d in docs for f in d.findings]
    advisories = [a for d in docs for a in d.advisories]
    covered = {urllib.parse.urlsplit(u).path.lstrip("/") or "index.html"
               for d in docs for u in d.urls_seen}
    covered = [posixpath.normpath("/" + c).lstrip("/") for c in covered]
    pages = sorted(x.name for x in root.glob("*.html")) if root.is_dir() else []
    uncovered = [p for p in pages if p not in covered]
    if page_census:
        for p in uncovered:
            advisories.append({"file": "(site)", "entry": p,
                               "kind": "A2_page_uncovered",
                               "detail": "no audited document names this page"})
    by_kind: Dict[str, int] = {}
    for f in findings:
        by_kind[f["kind"]] = by_kind.get(f["kind"], 0) + 1
    adv_kind: Dict[str, int] = {}
    for a in advisories:
        adv_kind[a["kind"]] = adv_kind.get(a["kind"], 0) + 1
    payload = {
        "schema": SCHEMA,
        "root": str(root),
        "base_host": base_host,
        "files": [{"file": d.path.name, "kind": d.kind, "entries": d.entries,
                   "findings": len(d.findings), "advisories": len(d.advisories)}
                  for d in docs],
        "skipped_non_feed": skipped,
        "counts": {"findings": len(findings), "by_kind": by_kind,
                   "advisories": len(advisories), "advisories_by_kind": adv_kind,
                   "structural": len(structural),
                   "pages_on_disk": len(pages), "pages_covered": len(pages) - len(uncovered)},
        "findings": findings,
        "advisories": advisories,
        "structural": structural,
    }
    rc = 1 if structural else (2 if findings else 0)
    return payload, rc


def discover(root: Path) -> List[Path]:
    return [p for p in sorted(root.glob("*.xml")) if p.is_file()]


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="Audit feed/sitemap XML: unique GUIDs, date format laws, "
                    "live-site URL resolution (read-only, stdlib, W250).")
    ap.add_argument("files", nargs="*", type=Path)
    ap.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    ap.add_argument("--base-host", default=None)
    ap.add_argument("--page-census", action="store_true")
    ap.add_argument("--no-root-targets", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)
    root = args.root.resolve()
    if not root.is_dir():
        print(f"error: root not a directory: {root}", file=sys.stderr)
        return 1
    files = list(args.files)
    if not args.no_root_targets:
        files.extend(discover(root))
    if not files:
        print("error: no feed documents to audit", file=sys.stderr)
        return 1
    payload, rc = run(files, root, base_host_for(root, args.base_host),
                      args.page_census)
    if args.json:
        print(json.dumps(payload, indent=2, sort_keys=True))
    elif not args.quiet:
        c = payload["counts"]
        print(f"{payload['base_host']}: {len(payload['files'])} documents, "
              f"{sum(f['entries'] for f in payload['files'])} entries; "
              f"findings={c['findings']} {c['by_kind'] or ''} "
              f"structural={c['structural']} "
              f"advisories={c['advisories']} "
              f"coverage={c['pages_covered']}/{c['pages_on_disk']} site pages")
        for f in payload["findings"][:40]:
            print(f"  {f['kind']}  {f['file']} [{f['entry']}]  {f['detail']}")
    return rc


if __name__ == "__main__":
    sys.exit(main())
