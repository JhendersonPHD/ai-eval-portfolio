#!/usr/bin/env python3
"""sitemap_route_diff_cli.py — sitemap.xml <-> local HTML ROUTE-COVERAGE DIFF
with route-identity normalization and classified attribution.

Read-only, stdlib-only, offline, no clock, no RNG, byte-deterministic.
Schema: ``l3-portfolio/sitemap-route-diff/v1``.

Why this tool and not another law on a sibling (measured overlap, 2026-12-29):
  scripts/check_sitemap_sync.py (W175) — two-direction coverage diff
    (stale_sitemap_url / orphan_page) on RAW string paths. It has no route
    identity: ``/a.html`` and ``/a/`` are two unrelated URLs, a renamed page
    is reported as two unrelated findings, and every orphan prints flat with
    no class — CI cannot tell a missing flagship from a print sheet. (It
    also exits 2 for violations, inverted vs the fleet 0/1/2 law —
    documented, not fixed here.)
  scripts/robots_sitemap_count_cli.py — R1 missing-on-disk / R2 page-not-in-
    sitemap / R3 duplicate <loc> / A1 host mismatch; same raw-path join, no
    form equivalence, no rename pairing, no classification.
  tools/check_sitemap.py (W357) — U1-U3 + hreflang: intra-sitemap hygiene
    (dup, https, lastmod format). Never opens the file tree.
  tools/portfolio_sitemap_fresh_cli.py (W385) / scripts/port_sitemap_lastmod_
    parity_cli.py (W459) — manifest<->sitemap declared fidelity and lastmod
    dates. They diff DECLARATION vs DECLARATION; neither reads the HTML tree.
  This CLI is the only one that diffs DECLARATION (sitemap fixture) vs
  REALITY (local files) on a NORMALIZED ROUTE KEY and then attributes each
  diff side: phantom-with-rename (one finding, not two), dual-spelling
  collisions, and orphan CLASS (canonical/deep-dive SEVERE vs demo/utility/
  print ADVISORY) — the exact question the video-overhaul mission asks: are
  all 6 case studies and every flagship Deep Dive actually announced?

Grounding (verified 2026-12-29, sitemaps.org protocol + Google docs via
search_hub): <loc> MUST be an absolute URL under the sitemap's host; one
entry per canonical URL (Google treats trailing-slash / extension variants
as DIFFERENT documents); a listed URL that 404s wastes crawl budget and can
suppress trust in the whole sitemap. This deploy is a raw Pages artifact
server with Jekyll OFF (pages.yml, W475 finding): a directory loc WITHOUT an
index.html is a hard 404 — law C3 encodes exactly that.

Laws (rc1 = SEVERE present; --advisory-as-error extends rc1 to ADVISORY):
  C1 phantom_loc            SEVERE   a <loc> route with no matching local
                                     file and no rename sibling — the sitemap
                                     announces a 404 to Google. Malformed
                                     <loc> (relative URL, non-https scheme)
                                     also lands here with its reason.
  C2 move_pair            SEVERE   a phantom loc whose STEM matches an
                                     UNREGISTERED file in another directory:
                                     ONE finding naming both sides, where
                                     raw-string incumbents emit two rows.
  C3 literal_form_404       SEVERE   a loc whose ROUTE is covered on disk but
                                     whose LITERAL path 404s on the raw Pages
                                     wire: dir-form '/x/' announced while only
                                     x.html exists (no dir/x/index.html), or an
                                     extensionless form with no exact file.
  C4 dual_spelling          SEVERE   the same normalized route announced
                                     under 2+ literal <loc> paths
                                     (/a.html + /a/ + /a): duplicate
                                     canonical signals split crawl equity.
  C5 orphan_unregistered    CLASS    a local HTML page no <loc> covers.
                                     SEVERE when class is canonical or
                                     deep-dive; ADVISORY when demo, utility,
                                     print or scratch (classify() below).
  C6 coverage_census        INFO     per-bucket html counts + totals;
                                     report-only, never a finding.

Route normalization: strip scheme/host/port, strip ?query/#fragment,
unquote, drop leading '/', lowercase; route id = path with trailing '/'
removed and one trailing '.html' removed; '' -> 'index'. Files join on the
same id (x.html, x/, x -> 'x'; dir/x/index.html -> 'dir/x').

Exit codes: 0 clean, 1 findings, 2 usage/IO/input-law error.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from urllib.parse import unquote, urlparse

SCHEMA_ID = "l3-portfolio/sitemap-route-diff/v1"
REPO = Path(__file__).resolve().parent.parent

SEVERE_KINDS = ("C1", "C2", "C3", "C4")
CLASS_KINDS = ("C5",)
LAW_KINDS = SEVERE_KINDS + CLASS_KINDS + ("C6",)
LAW_LABELS = {
    "C1": "phantom_loc",
    "C2": "move_pair",
    "C3": "literal_form_404",
    "C4": "dual_spelling",
    "C5": "orphan_unregistered",
    "C6": "coverage_census",
}

LOC_RE = re.compile(r"<loc>\s*(.*?)\s*</loc>", re.DOTALL)
UTILITY_NAMES = {"status.html", "404.html", "offline.html", "thanks.html"}
SEVERE_CLASSES = {"canonical", "deep-dive"}


def route_id(path: str) -> str:
    """Normalized route key: unquoted, lowercased, leading '/' gone,
    trailing '/' and one trailing '.html' removed; '' -> 'index'."""
    p = unquote(path or "").strip().lower().lstrip("/")
    p = re.sub(r"/+$", "", p)
    if p.endswith(".html"):
        p = p[: -len(".html")]
    if p.endswith("/index"):
        p = p[: -len("/index")]
    return p or "index"


def loc_parts(loc: str) -> Tuple[str, str, str]:
    """(literal_path, route_id, error_or_empty) for one raw <loc> text."""
    raw = (loc or "").strip()
    if not raw:
        return ("", "", "empty <loc>")
    u = urlparse(raw)
    path = u.path if u.path else "/"
    err = ""
    if u.scheme and u.scheme.lower() != "https":
        err = f"scheme {u.scheme!r} (protocol requires https)"
    elif not u.scheme:
        err = "relative <loc> (protocol requires absolute URL)"
    return (path, route_id(path), err)


def classify(rel: str) -> str:
    name = rel.rsplit("/", 1)[-1].lower()
    if name.startswith("print-") or "printable" in name:
        return "print"
    if name == "page.html" or name.startswith("test-") or "-test." in name:
        return "scratch"
    if (name.endswith("-demo.html") or name.endswith("-playground.html")
            or name.endswith("-simulator.html") or "fixture" in rel.lower()):
        return "demo"
    if name in UTILITY_NAMES or name == "status.html":
        return "utility"
    parts = rel.split("/")
    if len(parts) >= 3 and parts[0] == "oss-tools":
        return "deep-dive"
    return "canonical"


class Entry:
    __slots__ = ("raw", "path", "rid", "err")

    def __init__(self, raw: str):
        self.raw = (raw or "").strip()
        self.path, self.rid, self.err = loc_parts(raw)


def parse_locs(text: str) -> List[Entry]:
    return [Entry(m.group(1)) for m in LOC_RE.finditer(text)]


def scan(site_root: Path, sitemap_text: str) -> Tuple[List[Dict], Dict]:
    """The full diff. Returns (findings sorted by (kind,loc/page,detail), stats)."""
    findings: List[Dict] = []
    entries = parse_locs(text_guard(sitemap_text))

    def mk(kind: str, sev: str, detail: str, **extra) -> None:
        f = {"kind": kind, "law": LAW_LABELS[kind], "severity": sev, "detail": detail}
        f.update(extra)
        findings.append(f)

    # local inventory keyed by route id
    files: Dict[str, List[str]] = {}
    for p in sorted(site_root.rglob("*.html")):
        rel = str(p.relative_to(site_root)).replace("\\", "/")
        if any(part.startswith(".") for part in rel.split("/")):
            continue
        files.setdefault(route_id(rel), []).append(rel)

    rid_to_loc: Dict[str, List[Entry]] = {}
    for e in entries:
        rid_to_loc.setdefault(e.rid, []).append(e)
        if e.err:
            mk("C1", "SEVERE", f"malformed loc: {e.err}: {e.raw!r}", loc=e.raw)

    # C4 dual spelling: same rid announced under >1 distinct literal path
    for rid, group in sorted(rid_to_loc.items()):
        lits = sorted({g.path for g in group if g.path})
        if len(lits) > 1:
            mk("C4", "SEVERE",
               f"route {rid!r} announced under {len(lits)} literal forms: {lits}",
               route=rid, forms=lits)

    covered: set = set()
    paired_files: set = set()
    for e in sorted(entries, key=lambda x: (x.rid, x.raw)):
        if e.err:
            continue
        rid = e.rid
        # C3 wire layer: the LITERAL path must be fetchable on the raw Pages
        # artifact server (no rewrites, Jekyll OFF — pages.yml, W475).
        lit = e.path.lstrip("/")
        if e.path.endswith("/"):
            wire = (site_root / lit / "index.html") if lit else (site_root / "index.html")
        else:
            wire = site_root / lit
        if rid in files:
            covered.add(rid)
            if not wire.is_file():
                mk("C3", "SEVERE",
                   f"loc {e.raw!r} route {rid!r} is on disk but the literal "
                   f"path 404s on the raw Pages wire (expected "
                   f"{str(wire.relative_to(site_root)).replace(chr(92), '/')!r})",
                   loc=e.raw, route=rid)
            continue
        if e.path.endswith("/"):
            mk("C3", "SEVERE",
               f"dir-form loc {e.raw!r} resolves to route {rid!r} with no "
               f"index.html and no same-route .html file (raw Pages server 404s it)",
               loc=e.raw, route=rid)
            continue
        # C2 move pairing: phantom rid vs an UNREGISTERED file elsewhere in
        # the tree sharing the same stem — one page move, one finding.
        _, _, base = rid.rpartition("/")
        cands = sorted({rel for rels in files.values() for rel in rels
                        if route_id(rel) != rid
                        and route_id(rel) not in rid_to_loc
                        and rel.rsplit("/", 1)[-1].lower().removesuffix(".html") == base})
        if cands:
            paired_files.add(cands[0])
            mk("C2", "SEVERE",
               f"move pair: loc {e.raw!r} (route {rid!r}) has no file, while "
               f"unregistered {cands[0]!r} shares its stem — the page moved; "
               f"raw-string incumbents (W175) emit two unrelated rows for it",
               loc=e.raw, route=rid, file=cands[0])
        else:
            mk("C1", "SEVERE", f"loc {e.raw!r} covers no local file (phantom)",
               loc=e.raw, route=rid)

    # C5 orphans: file routes never covered by any loc
    orphan_pages: List[Tuple[str, str]] = []
    for rid, rels in sorted(files.items()):
        if rid in covered or rid in rid_to_loc:
            continue
        for rel in rels:
            if rel in paired_files:
                continue
            cls = classify(rel)
            sev = "SEVERE" if cls in SEVERE_CLASSES else "ADVISORY"
            orphan_pages.append((rel, cls))
            mk("C5", sev, f"{cls} page not announced by any <loc>", page=rel, cls=cls)

    counts = {k: sum(1 for f in findings if f["kind"] == k) for k in LAW_KINDS}
    buckets: Dict[str, int] = {}
    for rels in files.values():
        for rel in rels:
            top = rel.split("/")[0] if "/" in rel else "(top-level)"
            buckets[top] = buckets.get(top, 0) + 1
    stats = {
        "schema": SCHEMA_ID,
        "locs": len(entries),
        "pages": sum(len(v) for v in files.values()),
        "routes_announced": len({e.rid for e in entries}),
        "routes_on_disk": len(files),
        "orphans": len(orphan_pages),
        "phantoms": counts["C1"] + counts["C2"] + counts["C3"],
        "findings": len(findings),
        "severe": sum(1 for f in findings if f["severity"] == "SEVERE"),
        "advisory": sum(1 for f in findings if f["severity"] == "ADVISORY"),
        "counts": counts,
        "buckets": dict(sorted(buckets.items())),
        "orphan_classes": {c: sum(1 for _, cc in orphan_pages if cc == c)
                           for c in sorted({cc for _, cc in orphan_pages})},
    }
    findings.sort(key=lambda f: (f["kind"],
                                 f.get("loc", "") or f.get("page", "") or "",
                                 f["detail"]))
    return findings, stats


def text_guard(sitemap_text: str) -> str:
    if sitemap_text is None:
        raise ValueError("sitemap text missing")
    return sitemap_text


def render_md(stats: Dict, findings: List[Dict]) -> str:
    L = [
        "# Sitemap route-coverage diff",
        "",
        f"Schema: `{stats['schema']}`",
        "",
        f"- locs: {stats['locs']} | pages: {stats['pages']} "
        f"| routes announced: {stats['routes_announced']} "
        f"| routes on disk: {stats['routes_on_disk']}",
        f"- orphans: {stats['orphans']} "
        f"(classes: {json.dumps(stats['orphan_classes'])}) "
        f"| phantoms: {stats['phantoms']}",
        f"- findings: {stats['findings']} (SEVERE {stats['severe']}, "
        f"ADVISORY {stats['advisory']})",
        "",
        "|kind|law|count|",
        "|---|---|---|",
    ]
    for k in LAW_KINDS:
        if k == "C6":
            continue
        L.append(f"|{k}|{LAW_LABELS[k]}|{stats['counts'][k]}|")
    L += ["", "## Coverage census (C6)", "", "|bucket|html files|", "|---|---|"]
    for b, n in stats["buckets"].items():
        L.append(f"|{b}|{n}|")
    L.append("")
    if findings:
        L += ["|kind|severity|loc/page|detail|", "|---|---|---|---|"]
        for f in findings:
            d = f["detail"].replace("|", "\\|")
            who = f.get("loc") or f.get("page") or ""
            L.append(f"|{f['kind']}|{f['severity']}|{who}|{d}|")
    else:
        L.append("No findings.")
    L.append("")
    return "\n".join(L)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--site-root", default=str(REPO / "site"), help="local HTML root")
    ap.add_argument("--sitemap", default=None,
                    help="sitemap fixture (default <site-root>/sitemap.xml)")
    ap.add_argument("--md", default=str(REPO / "reports" / "sitemap-route-diff.md"))
    ap.add_argument("--json", dest="json_path",
                    default=str(REPO / "reports" / "sitemap-route-diff.json"))
    ap.add_argument("--advisory-as-error", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    site = Path(args.site_root)
    sm = Path(args.sitemap) if args.sitemap else site / "sitemap.xml"
    if not site.is_dir():
        print(f"error: site root missing: {site}", file=sys.stderr)
        return 2
    if not sm.is_file():
        print(f"error: sitemap missing: {sm}", file=sys.stderr)
        return 2
    try:
        text = sm.read_text(encoding="utf-8", errors="replace")
    except OSError as e:
        print(f"error: cannot read sitemap: {e}", file=sys.stderr)
        return 2
    if not parse_locs(text):
        print(f"error: zero <loc> entries in {sm}", file=sys.stderr)
        return 2
    findings, stats = scan(site, text)
    try:
        Path(args.md).write_text(render_md(stats, findings), encoding="utf-8")
        Path(args.json_path).write_text(
            json.dumps({"stats": stats, "findings": findings},
                       indent=1, sort_keys=True) + "\n", encoding="utf-8")
    except OSError as e:
        print(f"error: cannot write report: {e}", file=sys.stderr)
        return 2
    if not args.quiet:
        c = stats["counts"]
        tail = ", ".join(f"{k} x{c[k]}" for k in LAW_KINDS if c[k])
        print(f"sitemap-route-diff: locs {stats['locs']}, pages {stats['pages']}, "
              f"{stats['severe']} SEVERE / {stats['advisory']} ADVISORY "
              f"({tail or 'clean'}) -> {args.md}")
    if stats["severe"]:
        return 1
    if args.advisory_as_error and stats["advisory"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
