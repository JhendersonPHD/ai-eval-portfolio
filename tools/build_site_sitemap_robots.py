#!/usr/bin/env python3
"""build_site_sitemap_robots.py — route manifest JSON -> valid sitemap.xml + robots.txt.

Wave 324, lane et6_l7_repo_hygiene_and_tests (l3-portfolio/ai-eval-portfolio).
Pure stdlib: argparse / json / re / sys / datetime (calendar validity of
lastmod only). ZERO deps. DETERMINISTIC: no wall clock anywhere; lastmod is
always taken from the manifest, input order is never sorted.

Schema in:   l3-portfolio/site-sitemap-robots/v1
Payload out: l3-portfolio/site-sitemap-robots/payload/v1

Spec sources (live research 2026-12-21T22:34Z, search_hub tier1):
  - sitemaps.org protocol 0.9: <urlset> root, <loc> REQUIRED per <url>,
    <lastmod>/<changefreq>/<priority> optional; priority is a decimal
    0.0..1.0 with up to 3 decimals; changefreq is one of always|daily|
    weekly|monthly|yearly|never. Google treats lastmod as the signal that
    matters and largely ignores priority/changefreq (advisory -> WARN law).
  - robots.txt protocol: User-agent / Allow / Disallow lines; the
    "Sitemap:" line points crawlers at the sitemap URL.

FOURTEEN LAWS
 1. SCHEMA      spec["schema"] must equal l3-portfolio/site-sitemap-robots/v1
                exactly; missing / unknown / unreadable / empty -> rc 2
                (fail closed, the wave-320 precedent).
 2. BASE_URL    site_base_url must match ^https?://host[:port][/path]$ with NO
                trailing slash, NO query, NO fragment, NO whitespace; otherwise
                violation bad_base_url.
 3. ROUTES      routes must be a list of 1..2000 dicts each with a "path"
                string; missing / not-a-list / empty -> rc 2; a non-dict entry
                or a missing path key -> violation bad_route.
 4. PATH        path must start with "/" and match ^/[A-Za-z0-9./~_%-]*$
                (percent-encoding allowed); ".." segments, spaces, "?" and
                "#" fail closed -> violation bad_path.
 5. PRIORITY    optional; int/float (bool REJECTED) in [0.0, 1.0]; emitted
                with exactly 3 decimals ("%.3f", the sitemaps.org form) ->
                violation bad_priority.
 6. CHANGEFREQ  optional; exact lowercase member of the six-value set ->
                violation bad_changefreq.
 7. LASTMOD     optional; strict YYYY-MM-DD AND calendar-valid
                (datetime.date.fromisoformat; 2026-02-30 fails). Datetime
                strings are rejected: the tool has no clock, so date-only is
                the honest maximum precision -> violation bad_lastmod.
 8. DUP_PATH    duplicate paths: FIRST wins in the sitemap; later ones are
                RECORDED with emitted=false so the report SHOWS the drop
                (the wave-323 CSP precedent) -> violation dup_path.
 9. XML_ESCAPE  & < > " ' -> &amp; &lt; &gt; &quot; &apos;, ampersand FIRST.
10. SITEMAP_XML <?xml version="1.0" encoding="UTF-8"?> + urlset in the
                sitemaps.org 0.9 namespace; per <url>: <loc> (base+path,
                join-normalised so "//" never appears), then optional
                <lastmod>, <changefreq>, <priority> in THAT order (spec
                order); 2001 routes -> violation too_many_routes.
11. ROBOTS_TXT  User-agent line (default "*", custom must be non-empty with
                no ":" and no whitespace), then Allow: lines then Disallow:
                lines in manifest order (empty entry prints bare "Allow:" /
                "Disallow:"), blank line, then "Sitemap: <base>/sitemap.xml"
                unless robots.sitemap is false -> violations bad_robots /
                bad_user_agent / bad_robots_path / bad_sitemap_flag.
12. WARN        advisory_tags: any route carrying changefreq or priority
                raises ONE warning (never moves rc) — Google treats them as
                hints; lastmod is the tag that earns crawl budget.
13. RC          0 clean / 1 one-or-more violations / 2 empty-or-unreadable
                spec, routes missing/empty, or wrong schema.
14. OUT         --sitemap-out / --robots-out write the exact rendered artefacts
                (byte-parity with the --format xml / txt stdout sections),
                parent directories created; --format json emits the payload
                schema above (counts + findings + records + both artefact
                strings, no markup).
Usage:
    build_site_sitemap_robots.py SPEC.json [--format xml|txt|json|both]
                                [--sitemap-out F] [--robots-out F]
    SPEC.json = "-" reads stdin. Default --format both prints the sitemap,
    a blank line, then the robots.txt.
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import sys

SCHEMA = "l3-portfolio/site-sitemap-robots/v1"
PAYLOAD_SCHEMA = "l3-portfolio/site-sitemap-robots/payload/v1"
SITEMAP_NS = "http://www.sitemaps.org/schemas/sitemap/0.9"

CHANGEFREQS = ("always", "daily", "weekly", "monthly", "yearly", "never")
PATH_RE = re.compile(r"^/[A-Za-z0-9./~_%-]*$")
BASE_URL_RE = re.compile(r"^https?://[^/\s:?#]+(?::\d+)?(?:/[^\s?#]+)?$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
MAX_ROUTES = 2000

RC_CLEAN = 0
RC_VIOLATION = 1
RC_UNUSABLE = 2


def xml_escape(text: str) -> str:
    """Law 9: ampersand first, then < > " '."""
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&apos;")
    )


def join_loc(base_url: str, path: str) -> str:
    """Law 10: base+path with the join normalised so '//' never appears."""
    return base_url.rstrip("/") + path


def valid_path(entry: object) -> bool:
    """Law 4 charset, reused for robots entries (law 11)."""
    return isinstance(entry, str) and bool(PATH_RE.match(entry))


def valid_lastmod(entry: object) -> bool:
    """Law 7: strict YYYY-MM-DD AND calendar-valid."""
    if not isinstance(entry, str) or not DATE_RE.match(entry):
        return False
    try:
        datetime.date.fromisoformat(entry)
    except ValueError:
        return False
    return True


def valid_priority(entry: object) -> bool:
    """Law 5: int/float (bool rejected) in [0.0, 1.0]."""
    if isinstance(entry, bool):
        return False
    if isinstance(entry, int):
        return 0.0 <= float(entry) <= 1.0
    if isinstance(entry, float):
        return entry == entry and 0.0 <= entry <= 1.0  # NaN self-comparison
    return False


def validate_base_url(spec: dict, findings: list) -> str | None:
    """Law 2. Returns the base URL or None (finding appended)."""
    base = spec.get("site_base_url")
    if not isinstance(base, str) or not BASE_URL_RE.match(base):
        findings.append(
            {"code": "bad_base_url", "value": base,
             "detail": "site_base_url must be an absolute http(s) URL with no "
                       "trailing slash, query, fragment or whitespace"})
        return None
    return base


def validate_route(route: object, seen: set, findings: list) -> dict | None:
    """Laws 3-8 for one route entry. Returns the record or None."""
    if not isinstance(route, dict) or not isinstance(route.get("path"), str):
        findings.append({"code": "bad_route", "value": route,
                         "detail": "route must be an object with a string 'path'"})
        return None
    path = route["path"]
    if not PATH_RE.match(path) or "/.." in path or path.endswith("/.."):
        findings.append({"code": "bad_path", "value": path,
                         "detail": "path must start with '/' and match "
                                   "^/[A-Za-z0-9./~_%-]*$ with no '..' segment"})
        return None
    record: dict = {"path": path, "emitted": True}
    if path in seen:
        record["emitted"] = False
        findings.append({"code": "dup_path", "value": path,
                         "detail": "duplicate path; first occurrence wins, "
                                   "this one is recorded with emitted=false"})
        return record  # recorded, but carries no loc: not emitted
    seen.add(path)

    if "priority" in route:
        if not valid_priority(route["priority"]):
            findings.append({"code": "bad_priority", "value": route["priority"],
                             "detail": "priority must be a number in [0.0, 1.0] "
                                       "(bool rejected)"})
        else:
            record["priority"] = "%.3f" % float(route["priority"])
    if "changefreq" in route:
        if route["changefreq"] not in CHANGEFREQS:
            findings.append({"code": "bad_changefreq", "value": route["changefreq"],
                             "detail": "changefreq must be one of "
                                       + ", ".join(CHANGEFREQS)})
        else:
            record["changefreq"] = route["changefreq"]
    if "lastmod" in route:
        if not valid_lastmod(route["lastmod"]):
            findings.append({"code": "bad_lastmod", "value": route["lastmod"],
                             "detail": "lastmod must be a calendar-valid "
                                       "YYYY-MM-DD date (no datetime, no clock)"})
        else:
            record["lastmod"] = route["lastmod"]
    return record


def validate_robots(spec: dict, findings: list) -> dict:
    """Law 11. Returns the normalised robots block (never None)."""
    robots = spec.get("robots", {})
    if not isinstance(robots, dict):
        findings.append({"code": "bad_robots", "value": robots,
                         "detail": "robots must be an object"})
        robots = {}
    user_agent = robots.get("user_agent", "*")
    if not isinstance(user_agent, str) or not user_agent or ":" in user_agent \
            or any(c.isspace() for c in user_agent):
        findings.append({"code": "bad_user_agent", "value": user_agent,
                         "detail": "user_agent must be a non-empty token "
                                   "without ':' or whitespace"})
        user_agent = "*"
    allow, disallow = [], []
    for key, sink in (("allow", allow), ("disallow", disallow)):
        entries = robots.get(key, [])
        if not isinstance(entries, list):
            findings.append({"code": "bad_robots_path", "value": entries,
                             "detail": "robots.%s must be a list of path strings"
                                       % key})
            entries = []
        for entry in entries:
            if not (entry == "" or valid_path(entry)):
                findings.append({"code": "bad_robots_path", "value": entry,
                                 "detail": "robots.%s entry must be '' or a path "
                                           "starting with '/'" % key})
                continue
            sink.append(entry)
    sitemap_flag = robots.get("sitemap", True)
    if not isinstance(sitemap_flag, bool):
        findings.append({"code": "bad_sitemap_flag", "value": sitemap_flag,
                         "detail": "robots.sitemap must be a boolean"})
        sitemap_flag = True
    return {"user_agent": user_agent, "allow": allow, "disallow": disallow,
            "sitemap": sitemap_flag}


def build_sitemap_xml(base_url: str, records: list) -> str:
    """Law 10. Emitted records only, manifest order, spec tag order."""
    out = ['<?xml version="1.0" encoding="UTF-8"?>\n',
           '<urlset xmlns="%s">\n' % SITEMAP_NS]
    for record in records:
        if not record.get("emitted"):
            continue
        out.append("  <url>\n")
        out.append("    <loc>%s</loc>\n"
                   % xml_escape(join_loc(base_url, record["path"])))
        if "lastmod" in record:
            out.append("    <lastmod>%s</lastmod>\n" % record["lastmod"])
        if "changefreq" in record:
            out.append("    <changefreq>%s</changefreq>\n" % record["changefreq"])
        if "priority" in record:
            out.append("    <priority>%s</priority>\n" % record["priority"])
        out.append("  </url>\n")
    out.append("</urlset>\n")
    return "".join(out)


def build_robots_txt(base_url: str, robots: dict) -> str:
    """Law 11. User-agent, Allow lines, Disallow lines, blank, Sitemap."""
    lines = ["User-agent: %s" % robots["user_agent"]]
    for entry in robots["allow"]:
        lines.append("Allow:" if entry == "" else "Allow: %s" % entry)
    for entry in robots["disallow"]:
        lines.append("Disallow:" if entry == "" else "Disallow: %s" % entry)
    lines.append("")
    if robots["sitemap"]:
        lines.append("Sitemap: %s/sitemap.xml" % base_url.rstrip("/"))
    return "\n".join(lines) + "\n"


def render(spec: dict) -> dict:
    """Full deterministic render. Returns the JSON payload (law 14)."""
    findings: list = []
    warnings: list = []
    if spec.get("schema") != SCHEMA:
        return {"schema": PAYLOAD_SCHEMA, "counts": {
                    "routes": 0, "emitted": 0, "duplicates": 0,
                    "violations": 0, "warnings": 0},
                "findings": [{"code": "bad_schema", "value": spec.get("schema"),
                              "detail": "expected %s" % SCHEMA}],
                "warnings": warnings, "records": [],
                "sitemap_xml": "", "robots_txt": ""}
    base_url = validate_base_url(spec, findings)
    routes = spec.get("routes")
    if not isinstance(routes, list) or not routes:
        findings.append({"code": "bad_routes", "value": routes,
                         "detail": "routes must be a non-empty list"})
        routes = []
    if len(routes) > MAX_ROUTES:
        findings.append({"code": "too_many_routes", "value": len(routes),
                         "detail": "at most %d routes per sitemap" % MAX_ROUTES})
        routes = routes[:MAX_ROUTES]
    seen: set = set()
    records: list = []
    for route in routes:
        record = validate_route(route, seen, findings)
        if record is not None:
            records.append(record)
    if base_url is not None:
        for record in records:
            if record.get("emitted"):
                record["loc"] = join_loc(base_url, record["path"])
        robots = validate_robots(spec, findings)
        if any(("changefreq" in r or "priority" in r) for r in records):
            warnings.append({"code": "advisory_tags",
                             "detail": "changefreq/priority are advisory: Google "
                                       "reads them as hints and mostly ignores "
                                       "them; lastmod is the tag that earns "
                                       "crawl budget (sitemaps.org protocol)"})
        sitemap_xml = build_sitemap_xml(base_url, records)
        robots_txt = build_robots_txt(base_url, robots)
    else:
        robots = {"user_agent": "*", "allow": [], "disallow": [], "sitemap": True}
        sitemap_xml = ""
        robots_txt = ""
    violations = [f for f in findings
                  if f["code"] not in ("bad_schema", "bad_routes")]
    emitted = sum(1 for r in records if r.get("emitted"))
    duplicates = sum(1 for r in records if not r.get("emitted"))
    return {"schema": PAYLOAD_SCHEMA,
            "counts": {"routes": len(routes), "emitted": emitted,
                       "duplicates": duplicates, "violations": len(violations),
                       "warnings": len(warnings)},
            "findings": findings, "warnings": warnings, "records": records,
            "sitemap_xml": sitemap_xml, "robots_txt": robots_txt}


def load_spec(source: str) -> dict | None:
    """Laws 1/13: None when the spec is unusable (rc 2 territory)."""
    try:
        text = sys.stdin.read() if source == "-" else open(source, encoding="utf-8").read()
    except OSError:
        return None
    if not text.strip():
        return None
    try:
        spec = json.loads(text)
    except json.JSONDecodeError:
        return None
    return spec if isinstance(spec, dict) else None


def main(argv: list | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="build_site_sitemap_robots.py",
        description="Route manifest JSON -> valid sitemap.xml + robots.txt "
                    "(pure stdlib, deterministic).")
    parser.add_argument("spec", help="route manifest JSON path, or - for stdin")
    parser.add_argument("--format", choices=("xml", "txt", "json", "both"),
                        default="both",
                        help="stdout artefact (default: both = sitemap, blank "
                             "line, robots)")
    parser.add_argument("--sitemap-out", default=None,
                        help="write sitemap.xml here (byte-parity with --format xml)")
    parser.add_argument("--robots-out", default=None,
                        help="write robots.txt here (byte-parity with --format txt)")
    args = parser.parse_args(argv)

    spec = load_spec(args.spec)
    if spec is None:
        print("rc 2: empty, unreadable, or non-object spec", file=sys.stderr)
        return RC_UNUSABLE
    payload = render(spec)
    if payload["findings"] and payload["findings"][0]["code"] == "bad_schema":
        print("rc 2: %s" % payload["findings"][0]["detail"], file=sys.stderr)
        return RC_UNUSABLE
    if any(f["code"] == "bad_routes" for f in payload["findings"]):
        print("rc 2: routes missing or empty", file=sys.stderr)
        return RC_UNUSABLE

    xml = payload["sitemap_xml"]
    txt = payload["robots_txt"]
    if args.sitemap_out:
        write_out(args.sitemap_out, xml)
    if args.robots_out:
        write_out(args.robots_out, txt)
    if args.format == "xml":
        sys.stdout.write(xml)
    elif args.format == "txt":
        sys.stdout.write(txt)
    elif args.format == "json":
        sys.stdout.write(json.dumps(payload, indent=2, sort_keys=False) + "\n")
    else:
        sys.stdout.write(xml + "\n" + txt)

    for finding in payload["findings"]:
        print("%s: %r — %s" % (finding["code"], finding["value"],
                               finding["detail"]), file=sys.stderr)
    for warning in payload["warnings"]:
        print("warning %s: %s" % (warning["code"], warning["detail"]),
              file=sys.stderr)
    counts = payload["counts"]
    print("rc: routes=%d emitted=%d duplicates=%d violations=%d warnings=%d"
          % (counts["routes"], counts["emitted"], counts["duplicates"],
             counts["violations"], counts["warnings"]), file=sys.stderr)
    return RC_VIOLATION if counts["violations"] else RC_CLEAN


def write_out(path: str, content: str) -> None:
    """Law 14: byte-exact write, parents created."""
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(content)


if __name__ == "__main__":
    sys.exit(main())
