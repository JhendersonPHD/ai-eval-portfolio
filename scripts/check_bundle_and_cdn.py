#!/usr/bin/env python3
"""check_bundle_and_cdn.py — deterministic bundle-size & zero-CDN verifier (W234).

Pure-stdlib (``re`` + ``pathlib``), read-only, offline. Inputs: the HTML
pages under ``site/`` and the local ``.css``/``.js`` files they reference.
No network, no browser, no third-party parser. Strict L3 SFW air-gap.

The site's delivery invariant (PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22 and
every prior weight wave) is that the portfolio is **self-hosted and
CDN-free**: every byte a browser needs comes from jonathonhendersonphd.com.
That invariant plus the "bundles stay small and stay versioned" maintenance
rule had no automated pin: ``scripts/check_page_weight.py`` (W257) measures
image/video bytes and *skips every external reference* (its docstring:
"External (http(s):, data:) references are skipped"), and
``scripts/check_asset_refs.py`` (W265) audits local ``?v=`` cache-busting
consistency but never measures a byte size and never looks at a URL's host.
This module owns exactly that gap — the bundle-size and zero-CDN laws —
and deliberately does NOT re-implement their laws.

Laws (all deterministic, sorted output, no timestamps):

  B1 ``external_subresource``   zero-CDN law. A subresource attribute
      (``<script src>``/``<link href>``/``<img src>``/``<video src>``/
      ``<source src>``/``<iframe src>``) whose URL is absolute http(s) on a
      host OUTSIDE ``--allowed-host`` (default: the site's own host). The
      canonical references (web.dev, developers.google.com) treat any
      third-party script/stylesheet/img as an origin you don't control:
      latency, privacy surface, and availability all move off-site. A
      portfolio that promises "everything self-hosted" must fail the build
      the day someone pastes a CDN tag. Anchors/links (plain ``<a href>``)
      to the outside world are editorial content, not subresources, and are
      exempt — only tags that make the browser FETCH bytes count.
  B2 ``bundle_over_budget``     one local ``.css``/``.js`` file exceeds
      ``--max-asset-kb`` (default 320 KB). Same family as webpack's
      ``performance.maxAssetSize`` (244 KiB default warning) and
      check_page_weight's 256 KB image budget; the data islands are the
      legitimate large files, so the default sits above today's largest
      island and below the next cliff — measured, not assumed.
  B3 ``page_bundle_over_budget`` total bytes of local ``.css``/``.js`` a
      single page pulls (HTML excluded; it is counted by W257) exceeds
      ``--max-page-kb`` (default 640 KB). Webpack's entrypoint analogue
      (``maxEntrypointSize`` 244 KiB, 250 KB in the size-limit preset);
      set above today's heaviest explorer so the pin catches the next
      300 KB copy-paste, not the current design.
  B4 ``missing_local_bundle``   a local ``.css``/``.js`` reference does not
      resolve on disk. Determinacy corollary: an unresolved bundle is a
      page that renders with zero interactivity, silently. (W265 law 1
      covers the same failure with ``?v`` semantics; re-checking here is
      deliberate — a file-missing page must fail the bundle gate on its own
      so CI never green-lights a broken page because the cache-busting run
      was skipped.)
  B5 ``duplicate_bundle_bytes``  sum of the top-level bundle files under
      ``site/`` exceeds ``--max-total-kb`` (default 1792 KB). The site-wide
      ratchet: individual budgets pass while the fleet drifts up; a
      10 % growth step is visible here first.

Exit codes (rc law of the sibling tools): 0 clean / 1 violations / 2 usage-IO.

Usage::

    python3 scripts/check_bundle_and_cdn.py                 # human summary
    python3 scripts/check_bundle_and_cdn.py --json          # machine report
    python3 scripts/check_bundle_and_cdn.py --site /tmp/x   # fixture tree
    python3 scripts/check_bundle_and_cdn.py --files a.html  # explicit pages
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit

SCHEMA = "l3-portfolio/bundle-cdn-audit/v1"

DEFAULT_SITE_BASE = "https://jonathonhendersonphd.com"
DEFAULT_MAX_ASSET_KB = 320          # B2 (live max today: 296 KB island)
DEFAULT_MAX_PAGE_KB = 640           # B3
DEFAULT_MAX_TOTAL_KB = 1792         # B5

# Tags whose src/href make the browser FETCH bytes (subresources).
# <a>, <area>, <link rel=canonical|alternate|preload-of-text> stay editorial.
_SUBRESOURCE_TAGS = r"script|link|img|video|source|iframe"
_REF_ATTR = r"(?:src|href)"
_REF_RE = re.compile(
    r"<(" + _SUBRESOURCE_TAGS + r")\b[^>]*?\b" + _REF_ATTR +
    r"\s*=\s*[\"']([^\"']+)[\"']", re.I)
# Second-tier fetch sources a plain src/href regex misses (the classic
# zero-CDN bypasses): srcset candidates, video poster, and CSS url()/
# @import inside <style> blocks or .css files on disk.
_SRCSET_RE = re.compile(r"\bsrcset\s*=\s*[\"']([^\"']+)[\"']", re.I)
_POSTER_RE = re.compile(r"\bposter\s*=\s*[\"']([^\"']+)[\"']", re.I)
_CSS_URL_RE = re.compile(
    r"(?:url\(\s*[\"']?|@import\s+(?:url\()?\s*[\"'])(https?://[^)\"']+)",
    re.I)
_STYLE_BLOCK_RE = re.compile(r"<style\b[^>]*>(.*?)</style>", re.I | re.S)
_ABS_RE = re.compile(r"^https?://", re.I)
_BUNDLE_SUFFIXES = (".css", ".js")
_STRIP_QUERY_RE = re.compile(r"[?#].*$")


def _bundle_key(url: str) -> str | None:
    """Path key of a local-bundle ref, or None if not a .css/.js target."""
    clean = _STRIP_QUERY_RE.sub("", url).lower()
    return clean if clean.endswith(_BUNDLE_SUFFIXES) else None


def _ref_site(rel: str, page: Path, site: Path,
              site_base: str) -> tuple[str, str] | None:
    """Return (kind, key) for a ref: ('local', site-rel-path) or
    ('external', url). None when not a bundle-relevant fetchable ref."""
    if rel.startswith("//"):
        return ("external", "https:" + rel) if _bundle_key(rel[2:]) else None
    if _ABS_RE.match(rel):
        parts = urlsplit(rel)
        host = (parts.hostname or "").lower()
        base_host = urlsplit(site_base).hostname.lower()
        key = _bundle_key(parts.path)
        if key is None:
            return None
        if host == base_host:
            return ("local", unquote(parts.path).lstrip("/"))
        return ("external", rel)
    if rel.startswith("/"):
        # root-relative: resolves against the site root
        key = _bundle_key(rel)
        if key is None:
            return None
        return ("local", unquote(key).lstrip("/"))
    if rel.startswith(("data:", "mailto:", "tel:", "#", "blob:")):
        return None
    key = _bundle_key(rel)
    if key is None:
        return None
    target = (page.parent / unquote(key)).resolve()
    try:
        return ("local", str(target.relative_to(site.resolve())))
    except ValueError:
        return None


def _host_violation(url: str, rel_file: str, allowed_hosts: set[str]
                    ) -> dict | None:
    """B1 verdict for one candidate fetch URL, or None if compliant."""
    if not url or url.startswith("data:"):
        return None
    probe = url if _ABS_RE.match(url) else (
        "https:" + url if url.startswith("//") else None)
    if probe is None:
        return None
    host = (urlsplit(probe).hostname or "").lower()
    if not host or host in allowed_hosts:
        return None
    return {"rule": "external_subresource", "file": rel_file, "ref": url,
            "detail": f"host={host} (zero-CDN: fetches off-origin at page "
            f"load)"}


def _candidate_urls(text: str) -> list[str]:
    """Every URL a browser may fetch from an HTML page text: tag attrs,
    srcset candidates (descriptors stripped), poster, and absolute URLs
    inside <style> blocks / inline url()/@import."""
    urls = [m.group(2) for m in _REF_RE.finditer(text)]
    urls += [m.group(1) for m in _POSTER_RE.finditer(text)]
    for m in _SRCSET_RE.finditer(text):
        for cand in m.group(1).split(","):
            urls.append(cand.strip().split()[0] if cand.strip() else "")
    for block in _STYLE_BLOCK_RE.findall(text):
        urls += _CSS_URL_RE.findall(block)
    return urls


def scan_page(text: str, page: Path, site: Path, site_base: str,
              allowed_hosts: set[str]) -> list[dict]:
    """Violations found inside one page's text (B1 only; size laws in audit)."""
    out, seen = [], set()
    for url in _candidate_urls(text):
        v = _host_violation(url, str(page), allowed_hosts)
        if v and (v["file"], v["ref"]) not in seen:
            seen.add((v["file"], v["ref"]))
            out.append(v)
    return out


def collect_refs(site: Path, pages: list[Path], site_base: str
                 ) -> dict[Path, list[tuple[str, str]]]:
    refs: dict[Path, list[tuple[str, str]]] = {}
    for page in pages:
        text = page.read_text(errors="replace")
        pairs = []
        for m in _REF_RE.finditer(text):
            got = _ref_site(m.group(2), page, site, site_base)
            if got is not None:
                pairs.append(got)
        refs[page] = pairs
    return refs


def audit(site: Path, pages: list[Path] | None = None, *,
          site_base: str = DEFAULT_SITE_BASE,
          allowed_hosts: set[str] | None = None,
          max_asset_kb: int = DEFAULT_MAX_ASSET_KB,
          max_page_kb: int = DEFAULT_MAX_PAGE_KB,
          max_total_kb: int = DEFAULT_MAX_TOTAL_KB) -> dict:
    """Pure function over the tree; deterministic sorted violations."""
    site = site.resolve()
    allowed = {h.lower() for h in (allowed_hosts or set())}
    base_host = urlsplit(site_base).hostname.lower()
    allowed.add(base_host)
    if pages is None:
        pages = sorted(site.rglob("*.html"))
    files = {}
    for suffix in _BUNDLE_SUFFIXES:
        for f in site.rglob(f"*{suffix}"):
            files[str(f.relative_to(site))] = f
    violations: list[dict] = []

    # B2 per-file budget + registry
    for key in sorted(files):
        size = files[key].stat().st_size
        if size > max_asset_kb * 1024:
            violations.append({"rule": "bundle_over_budget", "file": key,
                               "ref": "", "detail": f"{size} bytes > "
                               f"{max_asset_kb} KB"})

    # B1 (css layer): url()/@import inside local .css files on disk
    for key in sorted(files):
        if not key.endswith(".css"):
            continue
        css_text = files[key].read_text(errors="replace")
        for url in _CSS_URL_RE.findall(css_text):
            v = _host_violation(url, key, allowed)
            if v:
                violations.append(v)

    refs = collect_refs(site, pages, site_base)
    referenced: set[str] = set()
    # B1 external + B4 missing + B3 page budget
    for page in sorted(refs):
        rel_page = str(page.relative_to(site))
        violations.extend(scan_page(page.read_text(errors="replace"),
                                    Path(rel_page), site, site_base, allowed))
        page_total = 0
        for kind, key in refs[page]:
            if kind == "external":
                continue  # B1 already emitted by scan_page
            referenced.add(key)
            f = files.get(key)
            if f is None or not f.is_file():
                violations.append({"rule": "missing_local_bundle",
                                   "file": rel_page, "ref": key,
                                   "detail": "local bundle referenced but "
                                   "absent on disk"})
            else:
                page_total += f.stat().st_size
        if page_total > max_page_kb * 1024:
            violations.append({"rule": "page_bundle_over_budget",
                               "file": rel_page, "ref": "",
                               "detail": f"{page_total} bytes of local "
                               f"css+js > {max_page_kb} KB"})

    # B5 site-wide ratchet over the whole local bundle set
    total = sum(f.stat().st_size for f in files.values() if f.is_file())
    if total > max_total_kb * 1024:
        violations.append({"rule": "duplicate_bundle_bytes", "file": str(site),
                           "ref": "", "detail": f"site css+js total {total} "
                           f"bytes > {max_total_kb} KB"})

    violations.sort(key=lambda v: (v["rule"], v["file"], v["ref"]))
    counts: dict[str, int] = {}
    for v in violations:
        counts[v["rule"]] = counts.get(v["rule"], 0) + 1
    return {"schema": SCHEMA, "site": str(site), "pages_scanned": len(pages),
            "bundles_on_disk": len(files), "bundles_total_bytes": total,
            "referenced_bundles": len(referenced),
            "allowed_hosts": sorted(allowed),
            "budgets": {"max_asset_kb": max_asset_kb,
                        "max_page_kb": max_page_kb,
                        "max_total_kb": max_total_kb},
            "violation_counts": counts, "violations": violations}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Deterministic bundle-size & zero-CDN verifier (W234).")
    parser.add_argument("--site", default="site")
    parser.add_argument("--files", nargs="*", default=None,
                        help="explicit page list (default: every site html)")
    parser.add_argument("--site-base", default=DEFAULT_SITE_BASE)
    parser.add_argument("--allow-host", action="append", default=[],
                        help="extra allowed subresource host (repeatable)")
    parser.add_argument("--max-asset-kb", type=int,
                        default=DEFAULT_MAX_ASSET_KB)
    parser.add_argument("--max-page-kb", type=int, default=DEFAULT_MAX_PAGE_KB)
    parser.add_argument("--max-total-kb", type=int,
                        default=DEFAULT_MAX_TOTAL_KB)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    site = Path(args.site)
    if not site.is_dir():
        print(f"error: site root not a directory: {site}", file=sys.stderr)
        return 2
    pages = [Path(f) for f in args.files] if args.files else None
    report = audit(site, pages, site_base=args.site_base,
                   allowed_hosts=set(args.allow_host),
                   max_asset_kb=args.max_asset_kb,
                   max_page_kb=args.max_page_kb,
                   max_total_kb=args.max_total_kb)
    rc = 1 if report["violations"] else 0
    if args.json:
        print(json.dumps(report, indent=1))
    else:
        print(f"schema={SCHEMA} pages={report['pages_scanned']} "
              f"bundles={report['bundles_on_disk']} "
              f"total={report['bundles_total_bytes']}B "
              f"violations={len(report['violations'])} "
              f"{report['violation_counts']}")
        for v in report["violations"]:
            print(f"  {v['rule']}: {v['file']} {v['ref']} {v['detail']}")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
