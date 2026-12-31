#!/usr/bin/env python3
"""portfolio_sitemap_fresh_cli.py — W385 (2026-12-26) manifest <-> sitemap
FIDELITY auditor: does the published sitemap.xml actually carry what the route
manifest declared, on the two axes Google acts on (loc coverage + lastmod)?

Pure stdlib (`json`, `xml.etree`, `re`, `argparse`, `pathlib`). Offline,
read-only, deterministic (no clock anywhere; output sorted). Schema:
``l3-portfolio/sitemap-manifest-fidelity/v1``.

WHY THIS LAYER EXISTS — the ownership map (measured 2026-12-26, every claim
grep-verified in-repo):
  * scripts/check_sitemap_sync.py (W175) owns sitemap <-> FILES coverage
    (stale_sitemap_url / orphan_page). It never reads a manifest, never reads
    <lastmod>. A route declared in the manifest of intent but silently dropped
    from the sitemap (builder dedupe-skip) while its FILE still exists is
    invisible to it. A stale loc whose file exists but nobody declared is
    invisible to it too.
  * scripts/check_sitemap_lastmod_parity.py owns lastmod SYNTAX + working-tree
    mtime plausibility (S-laws). scripts/check_sitemap_lastmod_sources.py
    (W252 rule) owns lastmod vs git AUTHOR dates. tools/
    check_sitemap_lastmod_freshness.py (W360) owns truthfulness vs stat +
    canonical URL hygiene. All three ask "is the declared date believable for
    the FILE". NONE asks "does the sitemap carry the date the MANIFEST
    declared" — the builder tools/build_sitemap_xml.py drops a manifest
    lastmod that fails its regex (row emitted dateless) and dedupe-skips
    colliding paths, and no verifier exists that the published artifact still
    matches the declared intent.
  * tools/check_sitemap.py (W357) + tools/check_sitemap_lastmod_priority.py
    own sitemap-INTERNAL format laws (dup loc U1, scheme U2, W3C format U3,
    priority P1/P2, future-vs-as-of M2). Internal-only: a sitemap perfectly
    consistent with itself but contradicting its manifest passes all of them.
  * tools/robots_sitemap_count_cli.py / check_robots_sitemap_alignment.py own
    robots.txt <-> sitemap. tools/route_weight_budget.py reads a route
    manifest for BYTES only, never a sitemap.
So: this CLI compares the manifest (declared intent) against the committed
sitemap (published artifact) and fires ONLY the five fidelity laws. Duplicated
concerns (loc scheme legality, dup loc, W3C date syntax, priority range,
file-on-disk existence) are counted in the census, never re-fired.

Laws (FINDINGS; exit code 1):
  N1 route_unpublished   a usable manifest route whose normalised URL has no
                         <loc> in the sitemap (declared, never published).
  N2 loc_undeclared      a sitemap <loc> no usable manifest route maps to
                         (published, never declared — the sitemap is being
                         hand-edited or a route was removed from intent).
  N3 lastmod_dropped     the manifest declares a syntactically VALID lastmod
                         (the builder's own regex) but the sitemap entry
                         carries no date (or an empty element). lastmod is the
                         ONE field Google uses (ignores changefreq/priority);
                         a silently dateless entry is the fidelity break the
                         builder's violation list does not catch when its
                         output is not re-checked.
  N4 lastmod_divergent   both sides carry a date but they fall on different
                         calendar days (date-only vs datetime compare on the
                         date part IN THE DECLARED OFFSET — no UTC shift: the
                         claim "last changed on day X" is made in the page's
                         own zone). Same-day = consistent, per protocol
                         guidance that date granularity suffices.
  N5 base_url_drift      the manifest base_url (scheme, host, port) differs
                         from the sitemap locs' origin — the committed
                         sitemap was generated from a different base than the
                         manifest of record declares.
Counted, never fired (owners in parentheses): duplicate loc (W357 U1,
W361 D1), loc without <loc> element (priority L1), non-W3C sitemap date
(U3/M1), future date vs --as-of (M2), manifest-invalid lastmod (builder
lastmod_invalid), priority/changefreq values — Google documents ignoring both
(search_hub 2026-12-26: crawlspider.io, seomastic.com, jsonengine.io,
dynamiclabs.ai all "Google ignores sitemap changefreq and priority; lastmod
counts only when accurate") — recorded under ignored_by_google, never fired
(W361 P1/P2 own range legality). Route path collisions (builder
duplicate_path), robots/counts (W226/W439).

Exit codes: 0 clean, 1 findings, 2 InputLaw (file missing/unreadable, bad
JSON, XML that does not parse, sitemapindex root (no <url> entries to audit),
no usable routes, no <url> entries).

CLI:
    portfolio_sitemap_fresh_cli.py MANIFEST.json SITEMAP.xml
        [--format md|json] [--json-out FILE]
Manifest shape tolerance: {"base_url"|"site_base_url": str,
"routes": [{"path": str, "lastmod"?: str, ...}, ...]} OR a bare list of
route dicts (base then None -> N5 not evaluable, counted).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

SCHEMA = "l3-portfolio/sitemap-manifest-fidelity/v1"

# The builder's own lastmod law (tools/build_sitemap_xml.py _LASTMOD_RE).
# Duplicated deliberately so fidelity is judged by the SAME yardstick the
# generator uses; if the builder's law changes, N3's "was valid" changes with
# it by editing one line here.
LASTMOD_RE = re.compile(
    r"^\d{4}-\d{2}-\d{2}$"
    r"|^\d{4}-\d{2}-\d{2}[Tt]\d{2}:\d{2}(:\d{2}(\.\d+)?)?([Zz]|[+-]\d{2}:?\d{2})$"
)

LAWS = ("N1", "N2", "N3", "N4", "N5")
LAW_NAMES = {
    "N1": "route_unpublished",
    "N2": "loc_undeclared",
    "N3": "lastmod_dropped",
    "N4": "lastmod_divergent",
    "N5": "base_url_drift",
}


class InputLaw(Exception):
    """Bad input -> exit 2."""


def strip_ns(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def origin(url: str) -> tuple[str, str, str]:
    """(scheme, host-lower, port) of an absolute URL, ('', '', '') if not."""
    m = re.match(r"^([A-Za-z][A-Za-z0-9+.-]*)://([^/?#]*)(.*)$", url or "")
    if not m:
        return ("", "", "")
    netloc = m.group(2)
    if "@" in netloc:
        netloc = netloc.rsplit("@", 1)[-1]
    host, _, port = netloc.partition(":")
    return (m.group(1).lower(), host.lower(), port)


def norm_decl(base: str | None, path: str) -> str | None:
    """Manifest route -> expected sitemap loc, byte-for-byte the builder's
    rule: base.rstrip('/') + '/' + path.strip('/'); root path -> base + '/'.
    An absolute http(s) path is taken as already-resolved. None if the base is
    missing and the path is relative (unresolvable -> counted skipped)."""
    p = (path or "").strip()
    if not p:
        return None
    if re.match(r"^[A-Za-z][A-Za-z0-9+.-]*://", p):
        return p
    if base is None:
        return None
    return base.rstrip("/") + "/" + p.strip("/")


def lastmod_ok(value) -> bool:
    return isinstance(value, str) and bool(LASTMOD_RE.match(value.strip()))


def date_part(value: str) -> str:
    """Calendar day the date CLAIMS in its own offset (no UTC shift)."""
    return value.strip()[:10]


def load_manifest(path: Path):
    """-> (base|None, [(decl_url, lastmod|None, valid_bool, raw_path)], counts).
    InputLaw on unreadable/bad JSON, no list found, or zero usable routes."""
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise InputLaw(f"manifest unreadable: {exc}") from exc
    try:
        doc = json.loads(raw)
    except ValueError as exc:
        raise InputLaw(f"manifest JSON invalid: {exc}") from exc
    if isinstance(doc, dict):
        routes = doc.get("routes")
        base = doc.get("base_url") or doc.get("site_base_url")
        base = base.strip() if isinstance(base, str) and base.strip() else None
    elif isinstance(doc, list):
        routes, base = doc, None
    else:
        raise InputLaw(f"manifest root is {type(doc).__name__}, not object/list")
    if not isinstance(routes, list):
        raise InputLaw("manifest has no 'routes' list")
    counts = {"routes_total": len(routes), "routes_skipped": 0,
              "routes_lastmod_invalid": 0, "routes_colliding": 0}
    seen: set[str] = set()
    decls = []
    for idx, r in enumerate(routes):
        if not isinstance(r, dict):
            counts["routes_skipped"] += 1
            continue
        p = r.get("path")
        if not isinstance(p, str) or not p.strip():
            counts["routes_skipped"] += 1
            continue
        decl = norm_decl(base, p)
        if decl is None:
            counts["routes_skipped"] += 1
            continue
        if decl in seen:  # builder duplicate_path: first wins, counted here
            counts["routes_colliding"] += 1
            continue
        seen.add(decl)
        lm = r.get("lastmod")
        valid = lastmod_ok(lm)
        if lm is not None and str(lm).strip() and not valid:
            counts["routes_lastmod_invalid"] += 1
        decls.append((decl, (str(lm).strip() if valid else None), valid,
                      "{}:{}".format(idx, p.strip())))
    if not decls:
        raise InputLaw("manifest yields no usable routes")
    return base, decls, counts


def parse_sitemap(path: Path):
    """-> (entries [(loc|None, lastmod|None, empty_flag, order)], counts).
    InputLaw on unreadable, unparseable XML, sitemapindex, or zero <url>."""
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise InputLaw(f"sitemap unreadable: {exc}") from exc
    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        raise InputLaw(f"sitemap XML invalid: {exc}") from exc
    if strip_ns(root.tag) == "sitemapindex":
        raise InputLaw("sitemapindex root: no <url> entries to audit "
                       "(W175/W361 own index forms)")
    if strip_ns(root.tag) != "urlset":
        raise InputLaw(f"root element is <{root.tag}>, expected <urlset>")
    entries, counts = [], {"entries_total": 0, "entries_loc_missing": 0,
                           "entries_empty_lastmod": 0, "entries_dup_loc": 0,
                           "changefreq_seen": 0, "priority_seen": 0}
    seen: set[str] = set()
    for url_el in [c for c in root.iter() if strip_ns(c.tag) == "url"]:
        counts["entries_total"] += 1
        loc = lm = None
        empty_lm = False
        for ch in url_el:
            t = strip_ns(ch.tag)
            txt = (ch.text or "").strip()
            if t == "loc" and loc is None:
                loc = txt or None
            elif t == "lastmod":
                if txt:
                    lm = txt
                else:
                    empty_lm = True
            elif t == "changefreq":
                counts["changefreq_seen"] += 1
            elif t == "priority":
                counts["priority_seen"] += 1
        if loc is None:
            counts["entries_loc_missing"] += 1
            continue  # priority L1's law
        if loc in seen:
            counts["entries_dup_loc"] += 1  # W357 U1's law
            continue  # first occurrence wins for fidelity
        seen.add(loc)
        if empty_lm:
            counts["entries_empty_lastmod"] += 1
        entries.append((loc, lm, empty_lm, len(entries)))
    if not entries:
        raise InputLaw("urlset carries no auditable <url> entries")
    return entries, counts


def audit(base, decls, decl_counts, entries, entry_counts):
    """-> payload dict with findings sorted by (law, key)."""
    findings = []

    def add(law, key, detail):
        findings.append({"law": law, "name": LAW_NAMES[law], "key": key,
                         "detail": detail})

    decl_map = {}
    for decl_url, lm, valid, src in decls:
        decl_map.setdefault(decl_url, (lm, valid, src))
    sm_map = {}
    for loc, lm, empty_lm, _ in entries:
        sm_map.setdefault(loc, lm if lm is not None else ("" if empty_lm else None))

    # N1 / N3 / N4 over declared routes
    for url, (lm, valid, src) in sorted(decl_map.items()):
        if url not in sm_map:
            add("N1", url, f"declared by {src}; no matching <loc>")
            continue
        sm_lm = sm_map[url]
        if valid and lm is not None:
            if sm_lm in (None, ""):
                add("N3", url,
                    f"manifest lastmod {lm!r} valid; sitemap entry "
                    + ("carries EMPTY <lastmod/>" if sm_lm == "" else
                       "has no <lastmod>"))
            elif date_part(lm) != date_part(sm_lm):
                add("N4", url, f"manifest {lm!r} vs sitemap {sm_lm!r} fall on "
                               f"days {date_part(lm)} vs {date_part(sm_lm)}")

    # N2 over published locs
    for url in sorted(sm_map):
        if url not in decl_map:
            add("N2", url, "sitemap loc matches no manifest route")

    # N5 origin drift, one finding per distinct offending origin
    if base is not None:
        b_org = origin(base)
        if b_org == ("", "", ""):
            add("N5", base, "manifest base_url has no parsable scheme://host")
        else:
            bad = sorted({origin(u) for u in sm_map} - {b_org})
            for org in bad:
                locs = [u for u in sm_map if origin(u) == org]
                add("N5", "{}://{}/".format(*org) if org[0] else org[1],
                    f"sitemap origin {org[0]}://{org[1]}"
                    + (f":{org[2]}" if org[2] else "")
                    + f" != manifest base {base} ({len(locs)} loc(s), "
                      f"first {sorted(locs)[0]})")

    by_law = {law: 0 for law in LAWS}
    for f in findings:
        by_law[f["law"]] += 1
    findings.sort(key=lambda f: (f["law"], f["key"]))

    cens = dict(decl_counts)
    cens.update(entry_counts)
    cens.update({
        "routes_usable": len(decls),
        "entries_audited": len(sm_map),
        "entries_with_lastmod": sum(1 for v in sm_map.values()
                                    if v not in (None, "")),
        "routes_undeclared_dates": sum(1 for u, v in sm_map.items()
                                        if v not in (None, "")
                                        and u in decl_map
                                        and decl_map[u][0] is None
                                        and not decl_map[u][1]),
        "ignored_by_google": {"changefreq": cens["changefreq_seen"],
                              "priority": cens["priority_seen"]},
        "base_origin": list(origin(base)) if base else None,
    })
    return {
        "schema": SCHEMA,
        "findings": findings,
        "finding_count": len(findings),
        "by_law": by_law,
        "census": cens,
        "rc": 1 if findings else 0,
    }


def render_md(payload) -> str:
    out = ["# sitemap/manifest fidelity audit", ""]
    c = payload["census"]
    out.append(f"- manifest: {c['routes_total']} routes -> {c['routes_usable']} "
               f"usable (skipped {c['routes_skipped']}, colliding "
               f"{c['routes_colliding']}, invalid-date decls "
               f"{c['routes_lastmod_invalid']})")
    out.append(f"- sitemap: {c['entries_total']} <url> -> {c['entries_audited']} "
               f"unique locs ({c['entries_with_lastmod']} dated; dup "
               f"{c['entries_dup_loc']}, loc-less {c['entries_loc_missing']}, "
               f"empty lastmod {c['entries_empty_lastmod']})")
    out.append(f"- ignored_by_google: changefreq={c['ignored_by_google']['changefreq']} "
               f"priority={c['ignored_by_google']['priority']}")
    out.append(f"- findings: **{payload['finding_count']}** "
               f"(by law {payload['by_law']})")
    if payload["findings"]:
        out += ["", "| law | url | detail |", "|---|---|---|"]
        for f in payload["findings"]:
            out.append(f"| {f['law']} `{f['name']}` | `{f['key']}` | "
                       f"{f['detail']} |")
    out.append("")
    return "\n".join(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="manifest <-> sitemap fidelity auditor (W385, stdlib)")
    ap.add_argument("manifest")
    ap.add_argument("sitemap")
    ap.add_argument("--format", choices=("md", "json"), default="md")
    ap.add_argument("--json-out", default=None)
    args = ap.parse_args(argv)
    try:
        base, decls, dc = load_manifest(Path(args.manifest))
        entries, ec = parse_sitemap(Path(args.sitemap))
    except InputLaw as exc:
        print(f"input-law: {exc}", file=sys.stderr)
        return 2
    payload = audit(base, decls, dc, entries, ec)
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(payload, indent=2,
                                                  ensure_ascii=False) + "\n",
                                       encoding="utf-8")
    print(json.dumps(payload, indent=2, ensure_ascii=False)
          if args.format == "json" else render_md(payload))
    return payload["rc"]


if __name__ == "__main__":
    raise SystemExit(main())
