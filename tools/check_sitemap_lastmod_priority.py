#!/usr/bin/env python3
"""check_sitemap_lastmod_priority.py — sitemap XML drift auditor.

Audits ``<urlset>`` / ``<sitemapindex>`` documents for the laws the sitemaps.org
protocol states outright plus the drift a hand-edited sitemap accumulates:

  L1 loc_missing            — ``<url>`` without a ``<loc>`` (required).
  L2 loc_not_absolute       — ``<loc>`` without a scheme (must begin with the
                              protocol, e.g. ``https://``).
  L3 loc_too_long           — ``<loc>`` >= 2048 characters.
  D1 duplicate_url          — the same ``<loc>`` emitted more than once
                              (within a file or across every scanned file).
  H1 host_mismatch          — a ``<loc>`` whose host differs from the first
                              entry's host; a sitemap must cover one host.
  M1 lastmod_invalid        — ``<lastmod>`` that is not a valid W3C Datetime
                              (``YYYY-MM-DD`` or ``YYYY-MM-DDThh:mm[:ss[.s+]]``
                              with optional ``Z`` / ``±hh:mm``), or whose
                              calendar date does not exist.
  M2 lastmod_future         — ``<lastmod>`` date later than ``--as-of``
                              (default: today, UTC). A lastmod in the future is
                              drift, not a crawl hint.
  P1 priority_out_of_range  — ``<priority>`` outside the protocol's 0.0–1.0.
  P2 priority_not_numeric   — ``<priority>`` that is not a decimal number.

Advisories (never change the exit code):
  A1 uniform_priority       — every entry carries the same priority; priority is
                              relative, so a flat value carries no signal.
  A2 priority_precision     — more than 3 decimal places (search engines do not
                              use sub-0.001 granularity).
  A3 changefreq_invalid     — ``<changefreq>`` outside the seven legal values.
  A4 lastmod_stale          — ``<lastmod>`` older than ``--max-age-days``.
  A5 lastmod_missing        — entry with no ``<lastmod>`` at all.

Exit codes: 0 = clean, 2 = findings, 1 = usage/IO error.

CLI:
    --root PATH          directory scanned for ``*.xml`` sitemap documents
    --file PATH          audit a single document (repeatable)
    --as-of YYYY-MM-DD   reference date for M2 (default: today, UTC)
    --max-age-days N     A4 threshold in days (default 0 = disabled)
    --json               print JSON payload
    --md                 print Markdown report
    --quiet              suppress stdout payload (exit code only)

Importable API: ``parse_sitemap(text, fname)`` -> entry list;
``audit(paths, as_of, max_age_days)`` -> full payload. Stdlib only, read-only,
no network, no writes, no git.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import re
import sys
from decimal import Decimal, InvalidOperation
from xml.parsers import expat

SCHEMA = "l3-portfolio/sitemap-lastmod-priority/v1"

NS_SITEMAP = "http://www.sitemaps.org/schemas/sitemap/0.9"
CHANGEFREQ = {"always", "hourly", "daily", "weekly", "monthly", "yearly",
              "never"}

# W3C Datetime (NOTE-datetime) profile accepted by the protocol: date only, or
# date + time with optional seconds/fraction and optional zone.
_W3C = re.compile(
    r"^(?P<y>\d{4})-(?P<m>\d{2})-(?P<d>\d{2})"
    r"(?:T(?P<H>\d{2}):(?P<M>\d{2})(?::(?P<S>\d{2})(?P<F>\.\d+)?)?"
    r"(?P<Z>Z|[+-]\d{2}:\d{2})?)?$"
)
_LOC_MAX = 2048


def _local(name: str) -> str:
    return name.rsplit(":", 1)[-1]


def parse_sitemap(text: str, fname: str) -> dict:
    """Return {file, kind, root_ns, entries, errors} for one document.

    ``entries`` rows are ``{line, loc, lastmod, lastmod_line, priority,
    priority_line, changefreq}``. ``kind`` is ``urlset`` / ``sitemapindex`` /
    ``unknown``. Parse failures land in ``errors`` (kind ``parse_error``) and
    are reported as findings by ``audit``.
    """
    entries: list[dict] = []
    errors: list[dict] = []
    kind = "unknown"
    root_ns = ""
    depth = 0
    entry: dict | None = None      # open <url>/<sitemap> frame
    entry_line = 0
    entry_depth = -1
    leaf: tuple[str, int] | None = None   # open direct child of an entry
    leaf_buf: list[str] = []

    def start(name, attrs):
        nonlocal depth, kind, root_ns, entry, entry_line, entry_depth, leaf
        tag = _local(name)
        line = parser.CurrentLineNumber
        if depth == 0:
            kind = tag if tag in ("urlset", "sitemapindex") else "unknown"
            root_ns = attrs.get("xmlns", "")
        depth += 1
        if entry is None and tag in ("url", "sitemap"):
            entry = {}
            entry_line = line
            entry_depth = depth
        elif entry is not None and depth == entry_depth + 1:
            leaf = (tag, line)
            leaf_buf.clear()

    def char_data(data):
        if leaf is not None:
            leaf_buf.append(data)

    def end(name):
        nonlocal depth, entry, leaf
        tag = _local(name)
        depth -= 1
        if leaf is not None and depth == entry_depth:
            entry[leaf[0]] = ("".join(leaf_buf).strip(), leaf[1])
            leaf = None
            leaf_buf.clear()
        if entry is not None and depth == entry_depth - 1:
            def get(t):
                hit = entry.get(t)
                return (hit[0], hit[1]) if hit else (None, 0)
            loc, loc_line = get("loc")
            lastmod, lastmod_line = get("lastmod")
            prio, prio_line = get("priority")
            freq, _ = get("changefreq")
            entries.append({
                "line": entry_line,
                "loc": loc, "loc_line": loc_line,
                "lastmod": lastmod, "lastmod_line": lastmod_line,
                "priority": prio, "priority_line": prio_line,
                "changefreq": freq,
            })
            entry = None

    parser = expat.ParserCreate()
    parser.StartElementHandler = start
    parser.EndElementHandler = end
    parser.CharacterDataHandler = char_data
    try:
        parser.Parse(text, True)
    except expat.ExpatError as exc:
        errors.append({"file": fname, "line": exc.lineno, "kind": "parse_error",
                       "detail": f"expat: {expat.ErrorString(exc.code)}"})
    return {"file": fname, "kind": kind, "root_ns": root_ns,
            "entries": entries, "errors": errors}


def _valid_lastmod(value: str) -> _dt.date | None:
    """W3C Datetime -> date, or None when invalid.

    Calendar validity is checked (``2026-02-30`` is rejected) and the time
    fields are range-checked; second ``60`` is tolerated for leap seconds.
    """
    m = _W3C.match(value)
    if not m:
        return None
    try:
        date = _dt.date(int(m["y"]), int(m["m"]), int(m["d"]))
    except ValueError:
        return None
    if m["H"] is not None:
        if int(m["H"]) > 23 or int(m["M"]) > 59:
            return None
        if m["S"] is not None and int(m["S"]) > 60:
            return None
        zone = m["Z"]
        if zone and zone != "Z":
            oh, om = int(zone[1:3]), int(zone[4:6])
            if oh > 23 or om > 59:
                return None
    return date


def _host(loc: str) -> str:
    """Host of an absolute loc, lowercased; '' when there is no authority."""
    m = re.match(r"^[A-Za-z][A-Za-z0-9+.-]*://([^/?#]*)", loc)
    if not m:
        return ""
    authority = m.group(1)
    if "@" in authority:
        authority = authority.rsplit("@", 1)[1]
    if authority.startswith("["):
        return authority.split("]", 1)[0].lower() + "]"
    return authority.rsplit(":", 1)[0].lower() if ":" in authority \
        else authority.lower()


def audit(paths: list[str], as_of: _dt.date | None = None,
          max_age_days: int = 0) -> dict:
    if as_of is None:
        as_of = _dt.datetime.now(_dt.timezone.utc).date()
    docs = []
    findings: list[dict] = []
    advisories: list[dict] = []
    seen: dict[str, tuple[str, int]] = {}
    priorities: set[Decimal] = set()

    def add(bucket, fname, line, kind, detail):
        bucket.append({"file": fname, "line": line, "kind": kind,
                       "detail": detail})

    for path in paths:
        fname = path
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as fh:
                text = fh.read()
        except OSError as exc:
            add(findings, fname, 0, "read_error", str(exc))
            continue
        doc = parse_sitemap(text, fname)
        docs.append(doc)
        for err in doc["errors"]:
            findings.append(err)
        base_host = _host(doc["entries"][0]["loc"] or "") \
            if doc["entries"] else ""

        for e in doc["entries"]:
            line = e["line"]
            loc = e["loc"]
            if not loc:
                add(findings, fname, line, "loc_missing",
                    "<url> entry has no <loc>")
            else:
                if not re.match(r"^[A-Za-z][A-Za-z0-9+.-]*://", loc):
                    add(findings, fname, e["loc_line"], "loc_not_absolute",
                        f"<loc> {loc[:80]!r} has no scheme")
                if len(loc) >= _LOC_MAX:
                    add(findings, fname, e["loc_line"], "loc_too_long",
                        f"<loc> is {len(loc)} chars (limit {_LOC_MAX - 1})")
                host = _host(loc)
                if base_host and host and host != base_host:
                    add(findings, fname, e["loc_line"], "host_mismatch",
                        f"host {host} differs from {base_host}")
                if loc in seen:
                    prev_file, prev_line = seen[loc]
                    add(findings, fname, e["loc_line"], "duplicate_url",
                        f"{loc[:80]} already at {prev_file}:{prev_line}")
                else:
                    seen[loc] = (fname, e["loc_line"])

            lastmod = e["lastmod"]
            if lastmod is None:
                add(advisories, fname, line, "lastmod_missing",
                    "entry has no <lastmod>")
            else:
                date = _valid_lastmod(lastmod)
                if date is None:
                    add(findings, fname, e["lastmod_line"], "lastmod_invalid",
                        f"{lastmod!r} is not a valid W3C Datetime")
                else:
                    if date > as_of:
                        add(findings, fname, e["lastmod_line"],
                            "lastmod_future",
                            f"{lastmod} is after as-of {as_of.isoformat()}")
                    if max_age_days > 0:
                        age = (as_of - date).days
                        if age > max_age_days:
                            add(advisories, fname, e["lastmod_line"],
                                "lastmod_stale",
                                f"{lastmod} is {age} days old "
                                f"(> {max_age_days})")

            prio = e["priority"]
            if prio is not None:
                try:
                    value = Decimal(prio)
                except InvalidOperation:
                    add(findings, fname, e["priority_line"],
                        "priority_not_numeric", f"{prio!r} is not a decimal")
                else:
                    if not (Decimal("0") <= value <= Decimal("1")):
                        add(findings, fname, e["priority_line"],
                            "priority_out_of_range",
                            f"{prio} outside the protocol's 0.0-1.0")
                    else:
                        priorities.add(value)
                        places = len(prio.split(".", 1)[1]) if "." in prio \
                            else 0
                        if places > 3:
                            add(advisories, fname, e["priority_line"],
                                "priority_precision",
                                f"{prio} has {places} decimal places")

            freq = e["changefreq"]
            if freq is not None and freq.lower() not in CHANGEFREQ:
                add(advisories, fname, line, "changefreq_invalid",
                    f"{freq!r} is not one of {sorted(CHANGEFREQ)}")

    if len(priorities) == 1 and len(seen) > 1:
        only = next(iter(priorities))
        add(advisories, "-", 0, "uniform_priority",
            f"all {len(seen)} URLs share priority {only}; a relative hint "
            "that is flat carries no signal")

    key = lambda v: (v["file"], v["line"], v["kind"], v["detail"])
    findings.sort(key=key)
    advisories.sort(key=key)
    by_kind: dict[str, int] = {}
    for item in findings + advisories:
        by_kind[item["kind"]] = by_kind.get(item["kind"], 0) + 1
    return {
        "schema": SCHEMA,
        "as_of": as_of.isoformat(),
        "max_age_days": max_age_days,
        "files": [{"file": d["file"], "kind": d["kind"],
                   "root_ns": d["root_ns"], "entries": len(d["entries"])}
                  for d in docs],
        "findings": findings,
        "advisories": advisories,
        "by_kind": dict(sorted(by_kind.items())),
        "counts": {
            "files": len(docs),
            "entries": sum(len(d["entries"]) for d in docs),
            "unique_urls": len(seen),
            "findings": len(findings),
            "advisories": len(advisories),
        },
    }


def render_md(payload: dict) -> str:
    c = payload["counts"]
    out = [
        "# Sitemap lastmod & priority drift audit",
        "",
        f"- as-of: `{payload['as_of']}` · max-age-days: "
        f"{payload['max_age_days'] or 'off'}",
        f"- files: {c['files']} · entries: {c['entries']} · unique URLs: "
        f"{c['unique_urls']}",
        f"- findings: {c['findings']} · advisories: {c['advisories']}",
        "",
        "## Findings",
        "",
    ]
    for title, rows in (("Findings", payload["findings"]),
                        ("Advisories", payload["advisories"])):
        if title == "Advisories":
            out += ["", "## Advisories", ""]
        if rows:
            out += ["| file | line | kind | detail |", "|---|---|---|---|"]
            out += [f"| `{r['file']}` | {r['line']} | {r['kind']} | "
                    f"{r['detail']} |" for r in rows]
        else:
            out.append("_none_")
    out += ["", "## Files", "", "| file | kind | entries |", "|---|---|---|"]
    out += [f"| `{f['file']}` | {f['kind']} | {f['entries']} |"
            for f in payload["files"]]
    return "\n".join(out) + "\n"


def _collect(root: str) -> list[str]:
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        for name in sorted(filenames):
            if name.lower().endswith(".xml"):
                found.append(os.path.join(dirpath, name))
    return found


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root")
    ap.add_argument("--file", action="append", default=[])
    ap.add_argument("--as-of")
    ap.add_argument("--max-age-days", type=int, default=0)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--md", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    paths = list(args.file)
    if args.root:
        if not os.path.isdir(args.root):
            print(f"error: root not a directory: {args.root}", file=sys.stderr)
            return 1
        paths += _collect(args.root)
    if not paths:
        print("error: pass --root and/or --file", file=sys.stderr)
        return 1
    as_of = None
    if args.as_of:
        try:
            as_of = _dt.date.fromisoformat(args.as_of)
        except ValueError:
            print(f"error: bad --as-of: {args.as_of}", file=sys.stderr)
            return 1
    for path in paths:
        if not os.path.isfile(path):
            print(f"error: not a file: {path}", file=sys.stderr)
            return 1
    payload = audit(paths, as_of, args.max_age_days)
    if not args.quiet:
        if args.json:
            print(json.dumps(payload, indent=2, sort_keys=True))
        if args.md or not args.json:
            print(render_md(payload), end="")
    return 2 if payload["findings"] else 0


if __name__ == "__main__":
    sys.exit(main())
