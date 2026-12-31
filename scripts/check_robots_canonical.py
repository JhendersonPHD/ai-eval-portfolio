#!/usr/bin/env python3
"""check_robots_canonical.py - robots.txt & canonical-domain consistency
audit (Wave 342, 2026-12-23).

Scope: ``--robots`` (default ``<site>/robots.txt``) plus every ``*.html``
directly under ``--site`` (default ``<repo>/site``; the same site-root
convention as check_anchor_jsonld.py / check_fragment_targets.py /
check_table_a11y.py). Read-only, pure stdlib, deterministic (findings
sorted by source, rule, detail).

Canonical host constant: ``jonathonhendersonphd.com`` (override with
``--host``). Sources: polprog.pl robots-txt-and-sitemap-xml guide +
wiki/Robot (search_hub 2026-12-23); the W27-336 robots policy comment
("be CITED, not scraped") is preserved untouched - this audit reads it.

FOUR rules (all move the exit code) + ONE advisory (never moves rc,
W262 warning-vs-violation split):

 R1 ``robots_sitemap_host_mismatch`` - every ``Sitemap:`` line in robots.txt
    whose URL host != canonical host.
 R2 ``robots_sitemap_scheme`` - every ``Sitemap:`` line whose scheme !=
    ``https`` (air-gap: the fleet serves https only).
 R3 ``canonical_host_mismatch`` - a ``<link rel="canonical" href="...">``
    (either attribute order) whose host != canonical host.
 R4 ``canonical_duplicate`` - a page carrying more than one canonical link
    (ambiguous self-reference).
 ADV ``canonical_missing`` - a page with no canonical link at all
    (disclosed, never moves rc; live: the 80-byte page.html CSS fixture).

Exit-code law (fail-closed, W262 builder convention):
  0 clean | 1 violations found | 2 usage or IO error (robots/site missing).

CLI:
  check_robots_canonical.py [--site SITE] [--robots PATH] [--host H]
                            [--json] [--md] [--quiet]
    --json   machine report on stdout (schema l3-portfolio/robots-canonical/v1)
    --md     write reports/robots-canonical-audit.{md,json} under the repo
             root, print the md path
    --quiet  suppress the human stdout line
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

SCHEMA = "l3-portfolio/robots-canonical/v1"
DEFAULT_HOST = "jonathonhendersonphd.com"

SITEMAP_RE = re.compile(r"^\s*Sitemap\s*:\s*(\S+)\s*$", re.I | re.M)
LINK_TAG_RE = re.compile(r"<link\b[^>]*>", re.I)
REL_CANONICAL_RE = re.compile(r"""\brel\s*=\s*("canonical"|'canonical')""", re.I)
HREF_RE = re.compile(r"""\bhref\s*=\s*("([^"]*)"|'([^']*)')""", re.I)


def _attr(m: re.Match) -> str:
    return m.group(2) if m.group(2) is not None else m.group(3)


def sitemap_urls(robots_text: str) -> list[str]:
    return SITEMAP_RE.findall(robots_text)


def canonical_hrefs(html_text: str) -> list[str]:
    """href of every <link rel=canonical> tag (either attribute order)."""
    out = []
    for m in LINK_TAG_RE.finditer(html_text):
        tag = m.group(0)
        if not REL_CANONICAL_RE.search(tag):
            continue
        hm = HREF_RE.search(tag)
        if hm:
            out.append(_attr(hm))
    return out


def audit(site: Path, robots: Path, host: str) -> dict:
    if not site.is_dir():
        raise SystemExit(f"rc2: site dir missing: {site}")
    if not robots.is_file():
        raise SystemExit(f"rc2: robots.txt missing: {robots}")
    pages = sorted(site.glob("*.html"))
    if not pages:
        raise SystemExit(f"rc2: no *.html pages under {site}")

    findings: list[dict] = []
    advisories: list[dict] = []
    robots_src = str(robots.relative_to(site.parent))

    for url in sitemap_urls(robots.read_text(encoding="utf-8")):
        parts = urlsplit(url)
        if parts.netloc != host:
            findings.append({
                "source": robots_src, "rule": "robots_sitemap_host_mismatch",
                "detail": f"Sitemap host {parts.netloc!r} != {host!r} ({url})",
            })
        if parts.scheme != "https":
            findings.append({
                "source": robots_src, "rule": "robots_sitemap_scheme",
                "detail": f"Sitemap scheme {parts.scheme!r} != 'https' ({url})",
            })

    n_canonical = 0
    for p in pages:
        page = str(p.relative_to(site.parent))
        hrefs = canonical_hrefs(p.read_text(encoding="utf-8"))
        n_canonical += len(hrefs)
        if not hrefs:
            advisories.append({
                "source": page, "rule": "canonical_missing",
                "detail": "page carries no <link rel=canonical>",
            })
        if len(hrefs) > 1:
            findings.append({
                "source": page, "rule": "canonical_duplicate",
                "detail": f"page carries {len(hrefs)} canonical links",
            })
        for h in hrefs:
            hhost = urlsplit(h).netloc
            if hhost != host:
                findings.append({
                    "source": page, "rule": "canonical_host_mismatch",
                    "detail": f"canonical host {hhost!r} != {host!r} ({h})",
                })

    findings.sort(key=lambda f: (f["source"], f["rule"], f["detail"]))
    advisories.sort(key=lambda a: (a["source"], a["rule"], a["detail"]))
    return {
        "schema": SCHEMA,
        "site": str(site),
        "robots": robots_src,
        "host": host,
        "pages_scanned": len(pages),
        "sitemaps": sitemap_urls(robots.read_text(encoding="utf-8")),
        "canonical_count": n_canonical,
        "findings": findings,
        "advisories": advisories,
        "counts": {
            "robots_sitemap_host_mismatch": sum(1 for f in findings if f["rule"] == "robots_sitemap_host_mismatch"),
            "robots_sitemap_scheme": sum(1 for f in findings if f["rule"] == "robots_sitemap_scheme"),
            "canonical_host_mismatch": sum(1 for f in findings if f["rule"] == "canonical_host_mismatch"),
            "canonical_duplicate": sum(1 for f in findings if f["rule"] == "canonical_duplicate"),
            "canonical_missing": len(advisories),
        },
    }


def render_md(report: dict) -> str:
    lines = [
        "# Robots.txt & canonical-domain consistency audit",
        "",
        f"- schema: `{report['schema']}`",
        f"- canonical host: `{report['host']}`",
        f"- pages scanned: {report['pages_scanned']} "
        f"(canonical links: {report['canonical_count']})",
        f"- sitemaps: {report['sitemaps']}",
        f"- findings: {len(report['findings'])} | advisories: "
        f"{len(report['advisories'])} (canonical_missing)",
        "",
    ]
    if report["findings"]:
        lines += ["## Findings", ""]
        for f in report["findings"]:
            lines.append(f"- `{f['source']}` **{f['rule']}** - {f['detail']}")
        lines.append("")
    if report["advisories"]:
        lines += ["## Advisories (never move rc)", ""]
        for a in report["advisories"]:
            lines.append(f"- `{a['source']}` {a['rule']} - {a['detail']}")
        lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    default_site = Path(__file__).resolve().parent.parent / "site"
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--site", default=str(default_site))
    ap.add_argument("--robots", default=None,
                    help="robots.txt path (default: <site>/robots.txt)")
    ap.add_argument("--host", default=DEFAULT_HOST)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--md", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)
    site = Path(args.site)
    robots = Path(args.robots) if args.robots else site / "robots.txt"
    try:
        report = audit(site, robots, args.host)
    except SystemExit as exc:
        print(str(exc), file=sys.stderr)
        return 2
    rc = 1 if report["findings"] else 0
    if args.json:
        print(json.dumps(report, indent=1, sort_keys=False))
    if args.md:
        outdir = site.parent / "reports"
        outdir.mkdir(parents=True, exist_ok=True)
        md_path = outdir / "robots-canonical-audit.md"
        md_path.write_text(render_md(report), encoding="utf-8")
        (outdir / "robots-canonical-audit.json").write_text(
            json.dumps(report, indent=1) + "\n", encoding="utf-8")
        if not args.quiet:
            print(md_path)
    elif not args.json and not args.quiet:
        print(f"pages={report['pages_scanned']} canonical={report['canonical_count']} "
              f"findings={len(report['findings'])} advisories={len(report['advisories'])} rc={rc}")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
