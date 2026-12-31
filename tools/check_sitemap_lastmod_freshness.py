#!/usr/bin/env python3
"""check_sitemap_lastmod_freshness.py — W360 sitemap lastmod FRESHNESS auditor.

Schema: ``l3-portfolio/sitemap-lastmod-freshness/v1``. Stdlib only, offline,
read-only (it never writes; the only "evidence" it reads is ``stat`` on the
mapped files under ``--root``).

Positioning vs the sibling: ``check_sitemap_lastmod_priority.py`` (same dir)
already owns the PROTOCOL-FORMAT laws — loc scheme presence/length, W3C
parsability, duplicate locs, one-host, priority range, future-date-vs-as-of as
a format drift check. This tool owns the two things that tool cannot see:

  * **Truthfulness** — a lastmod is a crawl-scheduling claim. Google ignores
    lastmod entirely once the dates prove inaccurate (developers.google.com
    build-sitemap guidance; sitemaps.org protocol: lastmod = date of last
    MATERIAL modification, W3C Datetime, time portion REQUIRES a zone offset).
    Here the claim is cross-checked against the actual file the URL maps to:
    stale (page changed after its claimed date), unsupported (date beyond
    ``--as-of``), and the bulk pattern that marks a generated, never-updated
    sitemap (every entry the same day).
  * **Canonical URL hygiene** — https-only locs, canonical-host agreement,
    no fragments/queries (a fragment is not a distinct URL and invalidates
    the entry per the protocol's URL-identity rule), host-case, invalid /
    double-encoded percent escapes, and the protocol's 50,000-entry /
    50 MiB caps plus the sitemapindex ``.xml``/``.xml.gz`` loc rule.

Laws (SEVERE — findings; exit code 1):
  U1 loc_not_https              non-https scheme.
  U2 host_not_canonical         host != --canonical-host, or an uppercase
                                character in the host (URLs are case-sensitive
                                below the host; mixed-case hosts are sloppy).
  U3 loc_fragment_or_query      '#' or '?' inside <loc>.
  U4 loc_invalid_encoding       invalid % escape, double-encoded separator
                                (%252e/%252f), backslash, or raw non-ASCII.
  F1 mapped_file_missing        --root given, mapped file does not exist:
                                the sitemap advertises a 404.
  F2 lastmod_stale_vs_file      mapped file's mtime DATE is later than the
                                entry's lastmod date — content changed after
                                the claim (gate: freshness, not format).
  F3 lastmod_beyond_as_of       lastmod date > --as-of + --allow-future-days.
  B1 url_count_over_limit       >50,000 <url> entries (sitemaps.org cap).
  B2 file_bytes_over_limit      uncompressed document > 50 MiB (cap).
  B3 index_loc_not_xml          <sitemapindex> entry not *.xml[.gz].
  J1 document_unparseable       XML parse error (the doc cannot be audited).
  J2 document_not_sitemap       root element is neither urlset nor
                                sitemapindex.

Advisories (never change the exit code):
  N1 bulk_uniform_lastmod       >=80% of dated entries share ONE calendar
                                date — a stamp, not a signal.
  N2 changefreq_contradicts_age daily/hourly changefreq with lastmod older
                                than --max-age-days (default 60).
  N3 entry_missing_loc          <url> without <loc> (sibling's L1 owns the
                                hard form check; this is context noise only).

Exit codes: 0 = clean, 1 = findings, 2 = unreadable path / bad arguments.
(NOTE: the priority sibling uses 0/2/1; this file follows the W358/W359 tool
family convention — documented deliberately, not an accident.)

CLI:
    paths                     sitemap XML documents (positional, repeatable)
    --root DIR                web root for loc -> file evidence mapping
    --base-path-strip PREFIX  path prefix removed before mapping (default '/')
    --canonical-host HOST     expected host for every loc (U2)
    --as-of YYYY-MM-DD        reference date (default today UTC)
    --allow-future-days N     grace for F3 (default 0)
    --max-age-days N          N2 staleness threshold (default 60)
    --json / --md / --quiet   payload on stdout / Markdown / exit-code only

Importable API: ``audit(paths, root=..., base_prefix=..., canonical_host=...,
as_of=..., allow_future_days=..., max_age_days=...)`` -> payload dict.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import re
import sys
import urllib.parse
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_sitemap_lastmod_priority import parse_sitemap, _valid_lastmod  # noqa: E402

SCHEMA = "l3-portfolio/sitemap-lastmod-freshness/v1"

SEVERE = ("U1", "U2", "U3", "U4", "F1", "F2", "F3", "B1", "B2", "B3",
          "J1", "J2")
ADVISORY = ("N1", "N2", "N3")
_KINDS = {
    "U1": "loc_not_https",
    "U2": "host_not_canonical",
    "U3": "loc_fragment_or_query",
    "U4": "loc_invalid_encoding",
    "F1": "mapped_file_missing",
    "F2": "lastmod_stale_vs_file",
    "F3": "lastmod_beyond_as_of",
    "B1": "url_count_over_limit",
    "B2": "file_bytes_over_limit",
    "B3": "index_loc_not_xml",
    "J1": "document_unparseable",
    "J2": "document_not_sitemap",
    "N1": "bulk_uniform_lastmod",
    "N2": "changefreq_contradicts_age",
    "N3": "entry_missing_loc",
}
_URL_CAP = 50000
_BYTES_CAP = 50 * 1024 * 1024
_PCT_OK = re.compile(r"^(?:[^%]|%[0-9A-Fa-f]{2})*$")
_DAILY = ("hourly", "daily")
_EVIDENCE_ROOT_NOTE = ("git checkout rewrites file mtimes; on a fresh clone "
                       "mtime == checkout time, so F2 on such a tree is a "
                       "signal to inspect, not proof of a stale sitemap")


def _host(loc: str) -> str:
    m = re.match(r"^[A-Za-z][A-Za-z0-9+.-]*://([^/?#]*)", loc)
    if not m:
        return ""
    authority = m.group(1)
    if "@" in authority:
        authority = authority.rsplit("@", 1)[1]
    if authority.startswith("["):
        return authority.split("]", 1)[0]
    return authority.rsplit(":", 1)[0] if ":" in authority else authority


def _scheme(loc: str) -> str:
    m = re.match(r"^([A-Za-z][A-Za-z0-9+.-]*)://", loc)
    return m.group(1).lower() if m else ""


def _path_and_query(loc: str) -> tuple[str, str]:
    """(path, query-or-marker) after the authority."""
    m = re.match(r"^[A-Za-z][A-Za-z0-9+.-]*://[^/?#]*(/[^?#]*)", loc)
    if not m:
        return "", ""
    return m.group(1), ("?" if "?" in loc else "")


def map_loc(loc, root, base_prefix):
    """loc -> (relative file path under root, escape_flag) or None."""
    m = re.match(r"^[A-Za-z][A-Za-z0-9+.-]*://[^/?#]*(/[^?#]*)", loc)
    if not m:
        return None
    path = urllib.parse.unquote(m.group(1))
    base = base_prefix if base_prefix.endswith("/") else base_prefix + "/"
    if not path.startswith(base):
        return None
    rel = path[len(base):]
    parts = [p for p in rel.split("/") if p not in ("", ".")]
    if ".." in parts:
        return (rel, True)
    rel2 = "/".join(parts)
    if rel.endswith("/") or rel2 == "":
        rel2 = (rel2 + "/" if rel2 else "") + "index.html"
    return (rel2, False)


def _entry_url_laws(entry, canonical_host, findings):
    loc = entry["loc"]
    f = entry["_file"]
    line = entry["line"]

    def fire(law, detail):
        findings.append({"file": f, "line": line, "law": law,
                         "kind": _KINDS[law], "detail": detail,
                         "loc": loc})

    if loc is None:
        return
    sch = _scheme(loc)
    if sch and sch != "https":
        fire("U1", "loc scheme %r is not https: %s" % (sch, loc))
    host = _host(loc)
    if canonical_host and host and host.lower() != canonical_host.lower():
        fire("U2", "host %r is not the canonical host %r"
             % (host, canonical_host))
    elif host and re.search(r"[A-Z]", host):
        fire("U2", "host %r contains uppercase characters" % host)
    if "#" in loc or "?" in loc:
        fire("U3", "loc carries a %s; a fragment/query is not a distinct "
                   "document and the entry loses its identity in the index: %s"
             % ("fragment" if "#" in loc else "query", loc))
    raw_path = _path_and_query(loc)[0]
    if not _PCT_OK.match(raw_path):
        fire("U4", "path contains an invalid %% escape: %s" % raw_path)
    elif re.search(r"%25(?:2e|2f|5c|5C)", raw_path):
        fire("U4", "path contains a double-encoded separator (%%252e/%%252f "
                   "trick): %s" % raw_path)
    elif "\\" in raw_path:
        fire("U4", "path contains a backslash: %s" % raw_path)
    elif any(ord(ch) > 127 for ch in loc):
        fire("U4", "loc contains raw non-ASCII characters (percent-encode "
                   "them): %s" % loc)


def audit_doc(doc, root, base_prefix, canonical_host, as_of,
              allow_future_days, max_age_days, findings, advisories,
              counters):
    fname = doc["file"]
    if doc["errors"]:
        detail = "; ".join(e["detail"] for e in doc["errors"])
        findings.append({"file": fname, "line": doc["errors"][0]["line"],
                         "law": "J1", "kind": _KINDS["J1"],
                         "detail": detail, "loc": None})
        return
    if doc["kind"] == "unknown":
        findings.append({"file": fname, "line": 1, "law": "J2",
                         "kind": _KINDS["J2"],
                         "detail": "root element is neither <urlset> nor "
                                   "<sitemapindex>", "loc": None})
        return
    entries = doc["entries"]
    counters["urls"] += len(entries)
    if doc["kind"] == "urlset" and len(entries) > _URL_CAP:
        findings.append({"file": fname, "line": 1, "law": "B1",
                         "kind": _KINDS["B1"],
                         "detail": "%d <url> entries exceeds the protocol cap "
                                   "of %d" % (len(entries), _URL_CAP),
                         "loc": None})
    if len(entries) > _URL_CAP and doc["kind"] == "sitemapindex":
        findings.append({"file": fname, "line": 1, "law": "B1",
                         "kind": _KINDS["B1"],
                         "detail": "%d <sitemap> entries exceeds the cap of "
                                   "%d" % (len(entries), _URL_CAP),
                         "loc": None})

    dated = []
    for entry in entries:
        entry["_file"] = fname
        loc = entry["loc"]
        if loc is None:
            advisories.append({"file": fname, "line": entry["line"],
                               "law": "N3", "kind": _KINDS["N3"],
                               "detail": "<url> entry without <loc>",
                               "loc": None})
            continue
        _entry_url_laws(entry, canonical_host, findings)
        if doc["kind"] == "sitemapindex":
            low = loc.lower().split("#", 1)[0].split("?", 1)[0]
            if not (low.endswith(".xml") or low.endswith(".xml.gz")):
                findings.append({"file": fname, "line": entry["line"],
                                 "law": "B3", "kind": _KINDS["B3"],
                                 "detail": "sitemap index <loc> must reference "
                                           "an .xml or .xml.gz document: %s"
                                           % loc, "loc": loc})
            continue
        lm_raw = entry["lastmod"]
        lm_date = _valid_lastmod(lm_raw) if lm_raw else None
        if lm_date is not None:
            dated.append(lm_date)
            if lm_date > as_of + _dt.timedelta(days=allow_future_days):
                findings.append({"file": fname, "line":
                                 entry["lastmod_line"], "law": "F3",
                                 "kind": _KINDS["F3"],
                                 "detail": "lastmod %s is beyond --as-of %s "
                                           "(+%d days allowed); a future date "
                                           "is not a modification record"
                                           % (lm_raw, as_of,
                                              allow_future_days),
                                 "loc": loc})
        elif lm_raw is not None:
            # format validity belongs to the priority sibling; here it just
            # means there is no date to evidence-check
            pass
        if (entry.get("changefreq") in _DAILY and lm_date is not None
                and (as_of - lm_date).days > max_age_days):
            advisories.append({"file": fname, "line": entry["line"],
                               "law": "N2", "kind": _KINDS["N2"],
                               "detail": "changefreq=%s but lastmod %s is %d "
                                         "days old (> %d)"
                                         % (entry["changefreq"], lm_date,
                                            (as_of - lm_date).days,
                                            max_age_days), "loc": loc})
        if root is None:
            continue
        mapped = map_loc(loc, root, base_prefix)
        if mapped is None:
            continue
        rel, escaped = mapped
        if escaped:
            findings.append({"file": fname, "line": entry["line"],
                             "law": "U4", "kind": _KINDS["U4"],
                             "detail": "path escapes the web root via '..': "
                                       "%s" % loc, "loc": loc})
            continue
        target = os.path.join(root, rel)
        try:
            st = os.stat(target)
        except OSError:
            findings.append({"file": fname, "line": entry["line"],
                             "law": "F1", "kind": _KINDS["F1"],
                             "detail": "loc maps to %s which does not exist "
                                       "under --root: the sitemap advertises "
                                       "a 404" % rel, "loc": loc})
            continue
        mtime_date = _dt.datetime.fromtimestamp(st.st_mtime, tz=_dt.timezone.utc).date()
        if lm_date is not None and mtime_date > lm_date:
            findings.append({"file": fname, "line":
                             entry["lastmod_line"], "law": "F2",
                             "kind": _KINDS["F2"],
                             "detail": "mapped file %s was modified %s, after "
                                       "lastmod %s — the freshness claim is "
                                       "stale (evidence caveat: %s)"
                                       % (rel, mtime_date, lm_date,
                                          _EVIDENCE_ROOT_NOTE), "loc": loc})

    if doc["kind"] == "urlset" and len(dated) >= 5:
        top = max(set(dated), key=dated.count)
        if dated.count(top) >= 0.8 * len(dated):
            advisories.append({"file": fname, "line": 1, "law": "N1",
                               "kind": _KINDS["N1"],
                               "detail": "%d of %d dated entries share lastmod "
                                         "%s — a generated stamp, not a "
                                         "per-page modification record"
                                         % (dated.count(top), len(dated), top),
                               "loc": None})


def audit(paths, root=None, base_prefix="/", canonical_host=None,
          as_of=None, allow_future_days=0, max_age_days=60):
    if as_of is None:
        as_of = _dt.datetime.now(_dt.timezone.utc).date()
    findings: list[dict] = []
    advisories: list[dict] = []
    counters = {"urls": 0}
    files = []
    for pth in paths:
        p = Path(pth)
        rec = {"file": str(pth)}
        try:
            raw = p.read_bytes()
            text = raw.decode("utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            rec["read_error"] = str(exc)
            files.append(rec)
            continue
        if len(raw) > _BYTES_CAP:
            findings.append({"file": str(pth), "line": 1, "law": "B2",
                             "kind": _KINDS["B2"],
                             "detail": "document is %d bytes, over the 50 MiB "
                                       "uncompressed cap" % len(raw),
                             "loc": None})
        doc = parse_sitemap(text, str(pth))
        audit_doc(doc, root, base_prefix, canonical_host, as_of,
                  allow_future_days, max_age_days, findings, advisories,
                  counters)
        rec["kind"] = doc["kind"]
        rec["entries"] = len(doc["entries"])
        files.append(rec)
    order = {str(pp): i for i, pp in enumerate(paths)}
    key = lambda x: (order.get(x["file"], 0), x["line"], x["law"])
    findings.sort(key=key)
    advisories.sort(key=key)
    by_law = {k: sum(1 for f in findings if f["law"] == k) for k in SEVERE}
    adv_by_law = {k: sum(1 for a in advisories if a["law"] == k)
                  for k in ADVISORY}
    return {"schema": SCHEMA, "as_of": as_of.isoformat(),
            "root": root, "base_path_strip": base_prefix,
            "canonical_host": canonical_host,
            "files_scanned": len(files), "urls_total": counters["urls"],
            "read_errors": sum(1 for f in files if "read_error" in f),
            "by_law": by_law, "advisories_by_law": adv_by_law,
            "findings": findings, "advisories": advisories, "files": files}


def render_md(res):
    L = ["# sitemap lastmod freshness audit", "",
         "schema: %s" % SCHEMA,
         "as_of: %s | files: %d | urls: %d | read_errors: %d"
         % (res["as_of"], res["files_scanned"], res["urls_total"],
            res["read_errors"]),
         "root: %s | base_path_strip: %s | canonical_host: %s"
         % (res["root"], res["base_path_strip"], res["canonical_host"]), ""]
    for k in SEVERE:
        L.append("%s %s: %d" % (k, _KINDS[k], res["by_law"][k]))
    for k in ADVISORY:
        L.append("%s %s (advisory): %d" % (k, _KINDS[k],
                                           res["advisories_by_law"][k]))
    L.append("")
    for f in res["files"]:
        L.append("## %s" % f["file"])
        if "read_error" in f:
            L.append("read error: %s" % f["read_error"])
            L.append("")
            continue
        L.append("kind: %s | entries: %d" % (f["kind"], f["entries"]))
        rows = [x for x in res["findings"] if x["file"] == f["file"]]
        advs = [x for x in res["advisories"] if x["file"] == f["file"]]
        if rows:
            L.append("")
            L.append("### Findings")
            for x in rows:
                L.append("- line %d: [%s] %s" % (x["line"], x["law"],
                                                 x["detail"]))
        if advs:
            L.append("")
            L.append("### Advisories")
            for x in advs:
                L.append("- line %d: [%s] %s" % (x["line"], x["law"],
                                                 x["detail"]))
        L.append("")
    return "\n".join(L)


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Audit sitemap lastmod freshness + canonical URL hygiene")
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--root", default=None)
    ap.add_argument("--base-path-strip", default="/")
    ap.add_argument("--canonical-host", default=None)
    ap.add_argument("--as-of", default=None)
    ap.add_argument("--allow-future-days", type=int, default=0)
    ap.add_argument("--max-age-days", type=int, default=60)
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--json", action="store_true")
    g.add_argument("--md", action="store_true")
    g.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)
    as_of = None
    if args.as_of:
        as_of = _valid_lastmod(args.as_of)
        if as_of is None:
            sys.stderr.write("error: --as-of is not YYYY-MM-DD: %s\n"
                             % args.as_of)
            return 2
    if args.root is not None and not os.path.isdir(args.root):
        sys.stderr.write("error: --root is not a directory: %s\n" % args.root)
        return 2
    unreadable = 0
    for pth in args.paths:
        if not os.path.isfile(pth):
            unreadable += 1
    if unreadable == len(args.paths):
        sys.stderr.write("error: no readable input path\n")
        return 2
    res = audit(args.paths, root=args.root,
                base_prefix=args.base_path_strip,
                canonical_host=args.canonical_host, as_of=as_of,
                allow_future_days=args.allow_future_days,
                max_age_days=args.max_age_days)
    if not args.quiet:
        if args.json:
            print(json.dumps(res, indent=2, sort_keys=True))
        elif args.md:
            print(render_md(res))
        else:
            for x in res["findings"]:
                print("%s:%d: [%s] %s" % (x["file"], x["line"], x["law"],
                                          x["detail"]))
            for x in res["advisories"]:
                print("%s:%d: (advisory) [%s] %s" % (x["file"], x["line"],
                                                     x["law"], x["detail"]))
    return 1 if res["findings"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
