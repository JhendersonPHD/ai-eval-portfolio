#!/usr/bin/env python3
"""port_sitemap_lastmod_parity_cli.py — sitemap <-> static route inventory
parity + lastmod validity gate (W459).

Read-only, stdlib, offline, deterministic. Joins every ``<url>`` entry of a
local sitemap against a static HTML route inventory and judges the dates on
BOTH sides of that join.

Schema: l3-portfolio/sitemap-lastmod-route-parity/v1

WHY THIS AXIS — measured against the incumbents in this repo, by execution:

  scripts/check_sitemap_lastmod_parity.py (W313) — loc/lastmod presence,
    lastmod syntax vs the FIRST ``<lastmod>`` child, mtime plausibility.
    Reads with ``entry.find(...)``: a SECOND ``<lastmod>`` child is invisible.
  scripts/check_sitemap_sync.py (W175) — two-way coverage diff. Regex
    ``<loc>``/``<lastmod>`` first-match; a traversal path is reported as an
    ordinary stale file, never as an escape.
  tools/check_sitemap.py (W357) — duplicate ``<loc>`` by RAW string, so
    ``/a.html`` and ``/%61.html`` are two different URLs to it and one file
    to the filesystem.
  tools/check_sitemap_lastmod_priority.py (M1/M2),
  tools/check_sitemap_lastmod_freshness.py (W360),
  tools/portfolio_sitemap_fresh_cli.py (W361),
  scripts/check_sitemap_lastmod_sources.py (W252) — all read the first
    ``<lastmod>`` and judge ONE date per entry.

  Executed probe (2026-12-28, scratch fixture, one ``<url>`` carrying
  ``<lastmod>2026-12-01</lastmod><lastmod>2026-13-45</lastmod>`` and one
  ``<loc>https://ex.example/../secret.html</loc>``): W313 reports only
  ``L4``+``U4``, W175 only ``stale_sitemap_url``, W357 **zero findings** —
  the impossible date ``2026-13-45`` is read by nobody, because every
  incumbent resolves one child per tag name.

This CLI therefore owns the CHILD-MULTIPLICITY and ROUTE-IDENTITY axes:
every ``<lastmod>`` child is validated (not just the first), repeated
children are a finding, a loc whose normalised path escapes the inventory
root is a finding, and two locs that normalise to ONE inventory route are a
collision — with a date conflict law when those aliases disagree.

It does NOT re-judge: missing routes on disk (W175 ``stale_sitemap_url`` /
W313 ``U4``), unlisted pages (W175 ``orphan_page`` / W313 ``U5``), lastmod vs
file mtime or git dates (W313 ``L4`` / W252 / W360), future dates, priority
and changefreq legality (W357 / W361).

Laws (errors):
  X1 malformed_document       unparsable XML, root that is not ``<urlset>``,
                              zero ``<url>`` entries, or a ``<url>`` whose
                              child is not an element. Fail-closed: a document
                              that cannot be read is a finding, never a pass.
  R1 duplicate_child_element  a ``<url>`` carrying two or more children with
                              the same tag name (loc/lastmod/changefreq/
                              priority). Every consumer above reads one; the
                              extra child is unvalidated, unindexed markup.
  R2 route_escapes_root       a loc whose normalised path climbs out of the
                              inventory root (``..`` segments, encoded or
                              not). Not a missing file — an escape.
  R3 route_alias_collision    two or more DIFFERENT locs normalising to the
                              same inventory route (percent-encoding, dot
                              segments, duplicate slashes, trailing-slash
                              directory form). Crawlers see two URLs; the
                              filesystem has one page.
  R4 alias_lastmod_conflict   aliased entries of one route declare lastmods
                              on different calendar days.
  L1 lastmod_invalid          a ``<lastmod>`` child that is not a valid W3C
                              datetime: ``YYYY-MM-DD`` or
                              ``YYYY-MM-DDThh:mm[:ss[.fff]](Z|±hh:mm)`` with a
                              real calendar date and in-range time/offset.
                              Judged on EVERY child.

Advisories (rc-neutral unless --strict):
  A1 route_case_variant       a loc that matches an inventory route only when
                              the path is case-folded: correct on a
                              case-insensitive host, a 404 on a case-sensitive
                              one.
  A2 lastmod_precision_mixed  the document mixes date-only and date-time
                              lastmods, so no crawler can order the entries on
                              a single precision.

rc 0 clean / 1 findings / 2 input law. No clock, no network, no writes.
Findings sort by (law, loc, detail).

Route resolution: the loc path is unquoted, query/fragment dropped, ``.`` and
``..`` segments resolved, duplicate slashes collapsed; a path ending in ``/``
(or empty) resolves to ``index.html`` under that directory. A route matches
the inventory when the normalised path is an inventory route, or when it is a
directory form of one (``dir/`` -> ``dir/index.html``).
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from urllib.parse import unquote, urlsplit

SCHEMA = "l3-portfolio/sitemap-lastmod-route-parity/v1"
JUDGED_CHILDREN = ("loc", "lastmod", "changefreq", "priority")

_W3C_RE = re.compile(
    r"^(\d{4})-(\d{2})-(\d{2})"
    r"(?:T(\d{2}):(\d{2})(?::(\d{2})(?:\.(\d{1,6}))?)?"
    r"(Z|[+-]\d{2}:\d{2}))?$")


def _local(tag):
    return tag.rsplit("}", 1)[-1]


def parse_lastmod(value):
    """W3C datetime -> ``datetime.date`` or None when invalid.

    Calendar validity is enforced (``2026-13-45`` and ``2026-02-30`` fail), as
    are hour/minute/second and offset ranges. A time portion REQUIRES a time
    zone designator: W3C NOTE-datetime defines every date-plus-time level as
    ``YYYY-MM-DDThh:mm[:ss[.s]]TZD`` with ``TZD = Z | +hh:mm | -hh:mm``, and
    sitemaps.org/protocol.html requires ``<lastmod>`` to be in W3C Datetime
    format — a naive datetime is not one, so it fails. The seconds fraction is
    unbounded in the NOTE ("one or more digits"); this parser accepts up to
    six digits, matching what ``datetime`` can represent.
    """
    if not isinstance(value, str):
        return None
    match = _W3C_RE.match(value.strip())
    if not match:
        return None
    year, month, day = (int(match.group(i)) for i in (1, 2, 3))
    try:
        date = _dt.date(year, month, day)
    except ValueError:
        return None
    if match.group(4) is not None:
        hour, minute = int(match.group(4)), int(match.group(5))
        second = int(match.group(6)) if match.group(6) is not None else 0
        if hour > 23 or minute > 59 or second > 59:
            return None
        zone = match.group(8)
        if zone != "Z":
            offset_h, offset_m = int(zone[1:3]), int(zone[4:6])
            if offset_h > 23 or offset_m > 59:
                return None
    return date


def normalise_route(loc):
    """loc -> (normalised_root_relative_path, escaped_flag, trailing_slash).

    ``escaped`` is True when ``..`` segments climb above the root;
    ``trailing_slash`` marks a directory-form path (resolve to index.html).
    """
    parts = urlsplit(loc or "")
    path = unquote(parts.path or "")
    trailing = path.endswith("/") or not path
    segments = []
    escaped = False
    for segment in path.split("/"):
        if segment in ("", "."):
            continue
        if segment == "..":
            if segments:
                segments.pop()
            else:
                escaped = True
            continue
        segments.append(segment)
    return "/".join(segments), escaped, trailing


def load_inventory(root):
    """Static route inventory: *.html / *.htm under root, dot-dirs skipped."""
    routes = set()
    for base, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if not d.startswith("."))
        for name in sorted(files):
            if name.endswith((".html", ".htm")):
                rel = os.path.relpath(os.path.join(base, name), root)
                routes.add(rel.replace(os.sep, "/"))
    return routes


def _finding(level, law, loc, detail, **extra):
    row = {"level": level, "law": law, "loc": loc, "detail": detail}
    row.update(extra)
    return row


def audit(text, inventory):
    """Return (findings, stats) for one sitemap document."""
    findings = []
    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        return [_finding("error", "X1", "", "XML does not parse: %s" % exc)], {}
    if _local(root.tag) != "urlset":
        return [_finding("error", "X1", "",
                         "root element is <%s>, expected <urlset>"
                         % _local(root.tag))], {}
    entries = [e for e in root if _local(e.tag) == "url"]
    if not entries:
        return [_finding("error", "X1", "", "zero <url> entries")], {}

    folded = {route.lower(): route for route in inventory}
    by_route = {}
    precisions = set()
    lastmods_judged = 0

    for index, entry in enumerate(entries):
        counts = {}
        children = {}
        for child in entry:
            name = _local(child.tag)
            if name not in JUDGED_CHILDREN:
                continue
            counts[name] = counts.get(name, 0) + 1
            children.setdefault(name, []).append((child.text or "").strip())
        if not children.get("loc"):
            findings.append(_finding("error", "X1", "",
                                     "entry %d has no <loc> child" % index))
            continue

        locs = children["loc"]
        loc = locs[0]
        for name, count in sorted(counts.items()):
            if count > 1:
                findings.append(_finding(
                    "error", "R1", loc,
                    "entry %d carries %d <%s> children; consumers read one"
                    % (index, count, name), tag=name, count=count))

        route, escaped, trailing = normalise_route(loc)
        if escaped:
            findings.append(_finding(
                "error", "R2", loc,
                "normalised path %r climbs out of the inventory root" % route))
        resolved = None
        if not escaped:
            if route in inventory:
                resolved = route
            elif trailing:
                directory_form = (route + "/" if route else "") + "index.html"
                if directory_form in inventory:
                    resolved = directory_form

        days = []
        for raw in children.get("lastmod", []):
            lastmods_judged += 1
            date = parse_lastmod(raw)
            if date is None:
                findings.append(_finding(
                    "error", "L1", loc,
                    "<lastmod> %r is not a valid W3C datetime" % raw))
                continue
            days.append(date)
            precisions.add("datetime" if "T" in raw else "date")

        if resolved is not None:
            by_route.setdefault(resolved, []).append((loc, days))
        elif not escaped and route and route.lower() in folded:
            findings.append(_finding(
                "advisory", "A1", loc,
                "path %r matches inventory route %r only case-folded"
                % (route, folded[route.lower()])))

    for route in sorted(by_route):
        aliases = by_route[route]
        distinct_locs = sorted({loc for loc, _ in aliases})
        if len(distinct_locs) > 1:
            findings.append(_finding(
                "error", "R3", distinct_locs[0],
                "%d locs normalise to inventory route %r: %s"
                % (len(distinct_locs), route, ", ".join(distinct_locs)),
                route=route))
            days = {day for _, entry_days in aliases for day in entry_days}
            if len(days) > 1:
                findings.append(_finding(
                    "error", "R4", distinct_locs[0],
                    "aliases of %r declare %d different lastmod days: %s"
                    % (route, len(days),
                       ", ".join(sorted(d.isoformat() for d in days))),
                    route=route))

    if len(precisions) > 1:
        findings.append(_finding(
            "advisory", "A2", "",
            "lastmods mix date-only and date-time precision"))

    findings.sort(key=lambda f: (f["law"], f["loc"], f["detail"]))
    stats = {"entries": len(entries), "inventory_routes": len(inventory),
             "lastmods_judged": lastmods_judged,
             "routes_matched": len(by_route)}
    return findings, stats


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--sitemap", required=True, help="sitemap XML document")
    ap.add_argument("--root", required=True,
                    help="directory holding the static HTML route inventory")
    ap.add_argument("--md", action="store_true", help="Markdown report to stdout")
    ap.add_argument("--strict", action="store_true",
                    help="advisories also fail the run (rc 1)")
    ap.add_argument("--json", dest="json_out", default=None,
                    help="also write the full finding set as JSON to this path")
    args = ap.parse_args(argv)

    if not os.path.isfile(args.sitemap):
        print("input law: --sitemap %r is not a file" % args.sitemap,
              file=sys.stderr)
        return 2
    if not os.path.isdir(args.root):
        print("input law: --root %r is not a directory" % args.root,
              file=sys.stderr)
        return 2
    try:
        with open(args.sitemap, encoding="utf-8") as fh:
            text = fh.read()
    except OSError as exc:
        print("input law: cannot read %s: %s" % (args.sitemap, exc),
              file=sys.stderr)
        return 2

    inventory = load_inventory(args.root)
    if not inventory:
        print("input law: no *.html routes under %r" % args.root, file=sys.stderr)
        return 2

    findings, stats = audit(text, inventory)
    errors = [f for f in findings if f["level"] == "error"]
    advisories = [f for f in findings if f["level"] == "advisory"]
    rc = 1 if errors or (args.strict and advisories) else 0

    if args.md:
        print("# Sitemap lastmod / route-inventory parity (`%s`)" % SCHEMA)
        print()
        print("entries=%d inventory_routes=%d lastmods_judged=%d "
              "routes_matched=%d errors=%d advisories=%d rc=%d"
              % (stats.get("entries", 0), stats.get("inventory_routes", 0),
                 stats.get("lastmods_judged", 0), stats.get("routes_matched", 0),
                 len(errors), len(advisories), rc))
        print()
        if findings:
            print("| law | level | loc | detail |")
            print("|---|---|---|---|")
            for f in findings:
                detail = f["detail"].replace("|", "\\|")
                print("| %s | %s | %s | %s |"
                      % (f["law"], f["level"], f["loc"], detail))
        else:
            print("No findings.")
    else:
        for f in findings:
            print("%s %s [%s] %s"
                  % (f["level"].upper(), f["law"], f["loc"] or "-", f["detail"]))
        print("entries=%d inventory_routes=%d lastmods_judged=%d "
              "routes_matched=%d errors=%d advisories=%d rc=%d"
              % (stats.get("entries", 0), stats.get("inventory_routes", 0),
                 stats.get("lastmods_judged", 0), stats.get("routes_matched", 0),
                 len(errors), len(advisories), rc))

    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as fh:
            json.dump({"schema": SCHEMA, "sitemap": args.sitemap,
                       "root": args.root, "stats": stats,
                       "errors": len(errors), "advisories": len(advisories),
                       "findings": findings}, fh, indent=1, sort_keys=True)
    return rc


if __name__ == "__main__":
    sys.exit(main())
