#!/usr/bin/env python3
"""check_sitemap_lastmod_parity.py — sitemap.xml LASTMOD validity and
page-coverage parity verifier (XML -> Markdown + JSON).

Pure stdlib (``xml.etree.ElementTree`` + ``re`` + ``pathlib`` + ``json`` +
``datetime``), read-only, offline: no network, no browser, no third-party
parser. Strict L2/L3 air-gap — the only inputs are ``sitemap.xml`` and the
HTML pages under the site root.

Scope and DIVERGENCE from the four existing sitemap/metadata checkers
(stated because the overlap is real and partial):

* ``scripts/check_sitemap_sync.py`` (W175) owns the two-way COVERAGE diff
  (``stale_sitemap_url`` / ``orphan_page``). It never reads ``<lastmod>``,
  never checks dates, never looks at ``<changefreq>``/``<priority>``.
* ``scripts/check_xml_feeds.py`` (W294) owns XML WELL-FORMEDNESS and the
  https/unique ``<loc>`` law. No dates, no disk coverage.
* ``scripts/check_video_sitemap.py`` (W325) owns the ``<video:video>``
  extension against the video manifest.
* ``scripts/check_og_canonical_parity.py`` (W327) checks that each page
  CANONICAL appears among the sitemap locs. It never validates a date.

The NEW surface this module owns is the DATE axis and the ENTRY-VALUE axis:
``<lastmod>`` syntax, plausibility against the page's own file mtime, and
the optional ``<changefreq>``/``<priority>`` enumerations.

Laws
----
S1 ``sitemap_missing``        no sitemap at the configured path.
S2 ``sitemap_malformed``      XML does not parse.
S3 ``sitemap_root_wrong``     root element is not ``<urlset>`` (a
                              ``<sitemapindex>`` is reported distinctly).
S4 ``sitemap_empty``          zero ``<url>`` entries.
U1 ``loc_missing``            a ``<url>`` with no ``<loc>`` child.
U2 ``loc_not_absolute``       ``<loc>`` that is not an absolute http(s) URL.
U3 ``loc_duplicate``          the same ``<loc>`` listed twice.
U4 ``loc_no_page``            a ``<loc>`` whose path has no file under the
                              site root (broken entry).
U5 ``page_not_in_sitemap``    an HTML page on disk that no ``<loc>`` covers.
                              Suppressed for a page carrying
                              ``<meta name="robots" content="...noindex...">``
                              (a deliberately unlisted page), which is
                              instead recorded as ``page_excluded``.
L1 ``lastmod_missing``        a ``<url>`` with no ``<lastmod>``. Google only
                              trusts a lastmod that is consistently present,
                              so a missing date on a listed URL is a finding.
L2 ``lastmod_malformed``      ``<lastmod>`` that is not a W3C datetime
                              (``YYYY-MM-DD``, optionally ``Thh:mm:ss`` and
                              ``±hh:mm``/``Z``).
L3 ``lastmod_future``         ``<lastmod>`` later than the reference date
                              (``--today``, default: the sitemap's own file
                              mtime date) — a date the crawler cannot trust.
L4 ``lastmod_older_than_page`` ``<lastmod>`` earlier than the page file's
                              mtime date. The date claims the page has not
                              changed since it demonstrably has. ADVISORY:
                              the mtime is the working-tree checkout time,
                              so a fresh clone inflates it; treat a sweep of
                              L4 across most of the corpus as "lastmod is
                              hand-maintained and stale", not as 55
                              independent regressions.
L5 ``lastmod_implausible``    ``<lastmod>`` before ``--epoch-floor``
                              (default ``2000-01-01``).
C1 ``changefreq_invalid``     ``<changefreq>`` outside the sitemaps.org
                              enumeration.
C2 ``priority_invalid``       ``<priority>`` that is not a decimal in
                              ``[0.0, 1.0]``.
P1 ``page_excluded``          recorded for every noindex page found on disk
                              (never silent).

Determinism: the reference date defaults to the sitemap file's mtime date,
never ``date.today()``, so two runs on the same tree produce byte-identical
output. Findings are sorted by (law, loc, detail).

Payload schema: l3-portfolio/sitemap-lastmod-parity/v1
Exit codes: 0 clean · 1 findings · 2 usage / IO error.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import unquote, urlsplit

SCHEMA = "l3-portfolio/sitemap-lastmod-parity/v1"
SM_NS = "{http://www.sitemaps.org/schemas/sitemap/0.9}"

DEFAULT_EPOCH_FLOOR = "2000-01-01"
CHANGEFREQ_VALUES = {"always", "hourly", "daily", "weekly", "monthly",
                     "yearly", "never"}

# W3C datetime: date, or date + T + time, optional fractional seconds and
# a Z / ±hh:mm offset. Date-only is the sitemaps.org recommended form.
_W3C_RE = re.compile(
    r"^(\d{4})-(\d{2})-(\d{2})"
    r"(?:T(\d{2}):(\d{2})(?::(\d{2})(?:\.\d+)?)?"
    r"(Z|[+-]\d{2}:\d{2})?)?$")
_NOINDEX_RE = re.compile(
    r"""<meta\b[^>]*\bname\s*=\s*["']robots["'][^>]*"""
    r"""\bcontent\s*=\s*["'][^"']*\bnoindex\b[^"']*["']""", re.I)


def _text(node: Optional[ET.Element]) -> Optional[str]:
    if node is None or node.text is None:
        return None
    return node.text.strip()


def parse_w3c_date(value: str) -> Optional[_dt.date]:
    """Parse a W3C datetime (or bare date) to a ``date``; None if invalid."""
    m = _W3C_RE.match(value)
    if not m:
        return None
    try:
        return _dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


def loc_to_rel(loc: str) -> Optional[str]:
    """Map a ``<loc>`` to a site-root-relative path, or None when it is not
    under an http(s) scheme (and therefore not a page this site owns)."""
    parts = urlsplit(loc)
    if parts.scheme not in ("http", "https"):
        return None
    path = unquote(parts.path or "")
    if not path or path == "/":
        return "index.html"
    return path.lstrip("/")


def _is_noindex(page: Path) -> bool:
    try:
        head = page.read_text(encoding="utf-8", errors="ignore")[:8192]
    except OSError:
        return False
    return bool(_NOINDEX_RE.search(head))


def audit(site: Path, sitemap: Path, *,
          today: Optional[str] = None,
          epoch_floor: str = DEFAULT_EPOCH_FLOOR) -> Dict[str, Any]:
    """Verify ``sitemap`` against the HTML pages under ``site``."""
    findings: List[Dict[str, str]] = []

    def add(law: str, loc: str, detail: str) -> None:
        findings.append({"law": law, "loc": loc, "detail": detail})

    if not sitemap.is_file():
        add("S1", str(sitemap), "sitemap file not found")
        return _payload(site, sitemap, None, [], [], findings, today,
                        epoch_floor)
    try:
        root = ET.parse(sitemap).getroot()
    except ET.ParseError as exc:
        add("S2", str(sitemap), f"XML does not parse: {exc}")
        return _payload(site, sitemap, None, [], [], findings, today,
                        epoch_floor)

    tag = root.tag.split("}")[-1]
    if tag == "sitemapindex":
        add("S3", str(sitemap),
            "root is <sitemapindex>; this verifier audits a <urlset>")
        return _payload(site, sitemap, tag, [], [], findings, today,
                        epoch_floor)
    if tag != "urlset":
        add("S3", str(sitemap), f"root element is <{tag}>, expected <urlset>")
        return _payload(site, sitemap, tag, [], [], findings, today,
                        epoch_floor)

    entries = [e for e in root if e.tag.split("}")[-1] == "url"]
    if not entries:
        add("S4", str(sitemap), "zero <url> entries")

    ref_date = (parse_w3c_date(today) if today
                else _dt.date.fromtimestamp(sitemap.stat().st_mtime))
    floor = parse_w3c_date(epoch_floor)

    pages = sorted(p.relative_to(site).as_posix()
                   for p in site.rglob("*.html")
                   if not any(part.startswith(".")
                              for part in p.relative_to(site).parts))
    noindex = {rel for rel in pages if _is_noindex(site / rel)}

    rows: List[Dict[str, Any]] = []
    covered: set = set()
    seen: set = set()
    for entry in entries:
        loc = _text(entry.find(SM_NS + "loc")) or _text(entry.find("loc"))
        lastmod_raw = (_text(entry.find(SM_NS + "lastmod"))
                       or _text(entry.find("lastmod")))
        changefreq = (_text(entry.find(SM_NS + "changefreq"))
                      or _text(entry.find("changefreq")))
        priority = (_text(entry.find(SM_NS + "priority"))
                    or _text(entry.find("priority")))
        key = loc or "(no loc)"
        row: Dict[str, Any] = {"loc": loc, "rel": None,
                              "lastmod": lastmod_raw,
                              "changefreq": changefreq,
                              "priority": priority}
        if not loc:
            add("U1", key, "<url> has no <loc>")
            rows.append(row)
            continue
        if urlsplit(loc).scheme not in ("http", "https"):
            add("U2", key, f"<loc> is not an absolute http(s) URL: {loc!r}")
            rows.append(row)
            continue
        if loc in seen:
            add("U3", key, f"<loc> listed more than once: {loc!r}")
        seen.add(loc)
        rel = loc_to_rel(loc)
        row["rel"] = rel
        if rel is None:
            rows.append(row)
            continue
        page = site / rel
        if not page.is_file():
            add("U4", key, f"<loc> path has no file under the site root: {rel}")
        else:
            covered.add(rel)

        if lastmod_raw is None:
            add("L1", key, "<url> has no <lastmod>")
        else:
            parsed = parse_w3c_date(lastmod_raw)
            if parsed is None:
                add("L2", key,
                    f"<lastmod> {lastmod_raw!r} is not a W3C datetime")
            else:
                if ref_date is not None and parsed > ref_date:
                    add("L3", key,
                        f"<lastmod> {lastmod_raw} is later than the "
                        f"reference date {ref_date.isoformat()}")
                if floor is not None and parsed < floor:
                    add("L5", key,
                        f"<lastmod> {lastmod_raw} is before the epoch floor "
                        f"{floor.isoformat()}")
                if page.is_file():
                    mtime = _dt.date.fromtimestamp(page.stat().st_mtime)
                    if parsed < mtime:
                        add("L4", key,
                            f"<lastmod> {lastmod_raw} is older than the page "
                            f"file mtime {mtime.isoformat()}")
        if changefreq is not None and changefreq.lower() not in CHANGEFREQ_VALUES:
            add("C1", key,
                f"<changefreq> {changefreq!r} not in "
                f"{sorted(CHANGEFREQ_VALUES)}")
        if priority is not None:
            try:
                value = float(priority)
            except ValueError:
                value = None
            if value is None or not (0.0 <= value <= 1.0):
                add("C2", key,
                    f"<priority> {priority!r} is not a decimal in [0.0, 1.0]")
        rows.append(row)

    for rel in pages:
        if rel in covered:
            continue
        if rel in noindex:
            add("P1", rel,
                "page carries a robots noindex meta and is absent from the "
                "sitemap — recorded, not a violation")
        else:
            add("U5", rel, f"page on disk is not covered by any <loc>: {rel}")

    findings.sort(key=lambda f: (f["law"], f["loc"], f["detail"]))
    return _payload(site, sitemap, tag, rows, sorted(pages), findings,
                    today, epoch_floor, ref_date=ref_date,
                    covered=sorted(covered), noindex=sorted(noindex))


def _payload(site: Path, sitemap: Path, root_tag: Optional[str],
             rows: List[Dict[str, Any]], pages: List[str],
             findings: List[Dict[str, str]], today: Optional[str],
             epoch_floor: str, *, ref_date: Optional[_dt.date] = None,
             covered: Optional[List[str]] = None,
             noindex: Optional[List[str]] = None) -> Dict[str, Any]:
    by_law: Dict[str, int] = {}
    for f in findings:
        by_law[f["law"]] = by_law.get(f["law"], 0) + 1
    return {
        "schema": SCHEMA,
        "site": str(site),
        "sitemap": str(sitemap),
        "root_tag": root_tag,
        "reference_date": ref_date.isoformat() if ref_date else None,
        "epoch_floor": epoch_floor,
        "urls": len(rows),
        "pages_on_disk": len(pages),
        "pages_covered": len(covered or []),
        "pages_noindex": noindex or [],
        "entries": rows,
        "findings": findings,
        "finding_count": len(findings),
        "by_law": dict(sorted(by_law.items())),
        "clean": not findings,
    }


def render_md(payload: Dict[str, Any]) -> str:
    lines = [
        "# Sitemap lastmod & URL parity audit",
        "",
        f"- sitemap: `{payload['sitemap']}`",
        f"- site root: `{payload['site']}`",
        f"- root element: `{payload['root_tag']}`",
        f"- reference date: {payload['reference_date']} "
        f"(epoch floor {payload['epoch_floor']})",
        f"- urls: {payload['urls']} · pages on disk: "
        f"{payload['pages_on_disk']} · pages covered: "
        f"{payload['pages_covered']} · noindex pages: "
        f"{len(payload['pages_noindex'])}",
        f"- findings: {payload['finding_count']}",
        "",
        "| law | count |",
        "|---|---|",
    ]
    for law, count in payload["by_law"].items():
        lines.append(f"| `{law}` | {count} |")
    lines += ["", "## Findings", ""]
    if not payload["findings"]:
        lines.append("- none")
    for f in payload["findings"]:
        lines.append(f"- `{f['law']}` — **{f['loc']}**: {f['detail']}")
    lines.append("")
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="sitemap.xml lastmod validity & page-coverage parity "
                    "verifier (XML -> MD)")
    ap.add_argument("--site", default=None, help="site dir (default: ../site)")
    ap.add_argument("--sitemap", default=None,
                    help="sitemap path (default: <site>/sitemap.xml)")
    ap.add_argument("--today", default=None,
                    help="reference date YYYY-MM-DD (default: sitemap mtime "
                         "date — keeps runs deterministic)")
    ap.add_argument("--epoch-floor", default=DEFAULT_EPOCH_FLOOR)
    ap.add_argument("--json", action="store_true", help="JSON payload on stdout")
    ap.add_argument("--md-out", default=None, help="write the Markdown report here")
    ap.add_argument("--json-out", default=None, help="write the JSON payload here")
    args = ap.parse_args(argv)

    repo = Path(__file__).resolve().parent.parent
    site = Path(args.site) if args.site else repo / "site"
    sitemap = Path(args.sitemap) if args.sitemap else site / "sitemap.xml"
    try:
        if not site.is_dir():
            raise OSError(f"site dir not found: {site}")
        payload = audit(site, sitemap, today=args.today,
                        epoch_floor=args.epoch_floor)
    except OSError as exc:
        print(f"IO error: {exc}", file=sys.stderr)
        return 2
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(payload, indent=1) + "\n", encoding="utf-8")
    if args.md_out:
        Path(args.md_out).write_text(render_md(payload), encoding="utf-8")
    print(json.dumps(payload, indent=1) if args.json else render_md(payload))
    return 0 if payload["clean"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
