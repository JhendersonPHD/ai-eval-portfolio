#!/usr/bin/env python3
"""W357 — canonical-URL & hreflang sitemap checker (XML -> MD).

Pure stdlib; reads a sitemap.xml urlset and reports:

  U1  duplicate_url                 same normalized <loc> more than once
                                    (canonicalization: strip + lowercase);
                                    fires on each repeat occurrence
  U2  non_https_loc                 <loc> not starting with https://
                                    (empty or missing loc fires, detail
                                    says which)
  U3  lastmod_stale_format          <lastmod> not canonical W3C Datetime:
                                    ^YYYY-MM-DD$ or
                                    ^YYYY-MM-DDThh:mm(:ss(.fff)?)?
                                      (Z|+-hh:mm|+-hhmm)$
                                    space-separated, slash dates, or a
                                    time without timezone all fire; an
                                    EMPTY <lastmod></lastmod> fires too
                                    (the element is present but stale)
  A1  entry_without_lastmod         advisory (rc-neutral): <url> entry
                                    has no <lastmod> child at all
  A2  hreflang_alternate_non_https  advisory (rc-neutral): xhtml:link
                                    rel="alternate" whose href is not
                                    https://

Census counters: entries_seen, locs_seen, lastmods_seen,
hreflang_links_seen (xhtml:link elements carrying an hreflang attribute).

Sources (search_hub web + fetch, 2026-12-23):
  queryscope.dev/blog/sitemap-lastmod — "Use W3C Datetime"; the
    sitemaps.org protocol "allows you to omit the time portion, if
    desired, and use YYYY-MM-DD"; "If you add a time, include the
    timezone"; Search Console reports a date it cannot parse.
  audisto.com/hints/hint/176/ — <lastmod> misses time; hint/177 —
    <lastmod> in the future (format hygiene).
  esearchlogix.com/blog/beginner-guide-to-url-canonicalization/ —
    canonicalization collapses URL variants into one canonical URL.
  klientboost.com/seo/duplicate-content/ — duplicate content handled
    via canonicalization.
  flyingcatmarketing.com/international-seo/hreflang-tags/ — an hreflang
    annotation is a rel="alternate" link with an hreflang attribute;
    sitemap form is an xhtml:link child and the xhtml namespace must be
    declared.

Deterministic: XML comments stripped newline-preserving, findings sorted
by (law, line, detail), exact dupes collapsed, no clock, no network.
Exit 0 clean / 1 findings / 2 read error.

  python3 tools/check_sitemap.py sitemap.xml [--json] [--md] [--quiet]

  --md emits reports/sitemap-audit.{md,json} under the portfolio repo root.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/sitemap-audit/v1"
REPO = Path(__file__).resolve().parent.parent

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_DATETIME_RE = re.compile(
    r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?"
    r"(?:Z|[+-]\d{2}:?\d{2})$")

_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
_URL_RE = re.compile(r"<url\b[^>]*>(.*?)</url>", re.DOTALL)
_LOC_RE = re.compile(r"<loc\b[^>]*>(.*?)</loc>", re.DOTALL)
_LASTMOD_RE = re.compile(r"<lastmod\b[^>]*>(.*?)</lastmod>", re.DOTALL)
_XLINK_RE = re.compile(r"<xhtml:link\b[^>]*>", re.DOTALL)
_ATTR_RE = re.compile(r'([\w:.-]+)\s*=\s*"([^"]*)"')


def _line_of(text: str, pos: int) -> int:
    return 1 + text[:pos].count("\n")


def _strip_comments(text: str) -> str:
    return _COMMENT_RE.sub(lambda m: "\n" * m.group(0).count("\n"), text)


def _dedup(items: list[dict]) -> list[dict]:
    out: list[dict] = []
    seen: set[tuple] = set()
    for it in items:
        t = (it["law"], it["line"], it["detail"])
        if t not in seen:
            seen.add(t)
            out.append(it)
    return out


def check(text: str) -> dict:
    text = _strip_comments(text)
    findings: list[dict] = []
    advisories: list[dict] = []
    entries_seen = locs_seen = lastmods_seen = hreflang_links_seen = 0
    first_seen: dict[str, int] = {}

    for m in _URL_RE.finditer(text):
        entries_seen += 1
        block = m.group(1)
        entry_line = _line_of(text, m.start())
        open_end = text.index(">", m.start()) + 1

        loc_m = _LOC_RE.search(block)
        loc = loc_m.group(1).strip() if loc_m else ""
        if loc_m:
            locs_seen += 1
        loc_line = (_line_of(text, open_end + loc_m.start())
                    if loc_m else entry_line)

        key = loc.lower()
        if key in first_seen:
            findings.append({
                "law": "duplicate_url", "line": loc_line,
                "detail": "duplicate <loc> (first seen line %d): %s"
                          % (first_seen[key], loc or "(empty)")})
        else:
            first_seen[key] = loc_line

        if not loc:
            findings.append({"law": "non_https_loc", "line": loc_line,
                             "detail": "empty <loc>"})
        elif not loc.startswith("https://"):
            findings.append({"law": "non_https_loc", "line": loc_line,
                             "detail": "<loc> not https: %s" % loc})

        lm = _LASTMOD_RE.search(block)
        if lm:
            lastmods_seen += 1
            value = lm.group(1).strip()
            if not (_DATE_RE.match(value) or _DATETIME_RE.match(value)):
                findings.append({
                    "law": "lastmod_stale_format",
                    "line": _line_of(text, open_end + lm.start()),
                    "detail": "<lastmod> not W3C Datetime: %r" % value})
        else:
            advisories.append({
                "law": "entry_without_lastmod", "line": entry_line,
                "detail": "<url> entry without <lastmod>"})

        for xm in _XLINK_RE.finditer(block):
            attrs = dict(_ATTR_RE.findall(xm.group(0)))
            if "hreflang" in attrs:
                hreflang_links_seen += 1
            if attrs.get("rel", "").strip().lower() == "alternate":
                href = attrs.get("href", "").strip()
                if not href.startswith("https://"):
                    advisories.append({
                        "law": "hreflang_alternate_non_https",
                        "line": _line_of(text, open_end + xm.start()),
                        "detail": "alternate href not https: %s"
                                  % (href or "(empty)")})

    findings = sorted(_dedup(findings),
                      key=lambda f: (f["law"], f["line"], f["detail"]))
    advisories = sorted(_dedup(advisories),
                        key=lambda a: (a["law"], a["line"], a["detail"]))
    by_law: dict[str, int] = {}
    for f in findings:
        by_law[f["law"]] = by_law.get(f["law"], 0) + 1
    by_code: dict[str, int] = {}
    for a in advisories:
        by_code[a["law"]] = by_code.get(a["law"], 0) + 1
    return {
        "schema": SCHEMA,
        "findings": findings,
        "advisories": advisories,
        "census": {"entries_seen": entries_seen, "locs_seen": locs_seen,
                   "lastmods_seen": lastmods_seen,
                   "hreflang_links_seen": hreflang_links_seen},
        "by_law": by_law,
        "by_code": by_code,
    }


def render_md(result: dict, source: str) -> str:
    c = result["census"]
    lines = [
        "# Sitemap audit",
        "",
        "Source: %s" % source,
        "Schema: %s" % result["schema"],
        "",
        "Entries: %d | Locs: %d | Lastmods: %d | hreflang links: %d"
        % (c["entries_seen"], c["locs_seen"], c["lastmods_seen"],
           c["hreflang_links_seen"]),
        "",
        "## Findings (laws)",
        "",
    ]
    if result["findings"]:
        for f in result["findings"]:
            lines.append("- %s @ L%d: %s" % (f["law"], f["line"], f["detail"]))
    else:
        lines.append("_No findings._")
    lines += ["", "## Advisories (rc-neutral)", ""]
    if result["advisories"]:
        for a in result["advisories"]:
            lines.append("- %s @ L%d: %s"
                         % (a["law"], a["line"], a["detail"]))
    else:
        lines.append("_No advisories._")
    rc = 1 if result["findings"] else 0
    lines += ["", "Verdict: %d finding(s), %d advisory(ies) - rc %d"
              % (len(result["findings"]), len(result["advisories"]), rc), ""]
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="canonical-URL & hreflang sitemap checker (XML->MD)")
    ap.add_argument("xml", help="path to the synthetic sitemap XML file")
    ap.add_argument("--json", action="store_true",
                    help="print the machine report on stdout")
    ap.add_argument("--md", action="store_true",
                    help="emit reports/sitemap-audit.{md,json}")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress the human summary")
    args = ap.parse_args(argv)
    xpath = Path(args.xml)
    if not xpath.is_file():
        print("sitemap: file not found: %s" % xpath, file=sys.stderr)
        return 2
    try:
        text = xpath.read_text(encoding="utf-8")
    except OSError as exc:
        print("sitemap: bad read: %s" % exc, file=sys.stderr)
        return 2
    report = check(text)
    if args.md:
        out = REPO / "reports"
        out.mkdir(parents=True, exist_ok=True)
        (out / "sitemap-audit.md").write_text(
            render_md(report, str(xpath)), encoding="utf-8")
        (out / "sitemap-audit.json").write_text(
            json.dumps(report, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8")
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    elif not args.quiet:
        c = report["census"]
        print("entries=%d locs=%d lastmods=%d hreflang=%d findings=%d "
              "advisories=%d"
              % (c["entries_seen"], c["locs_seen"], c["lastmods_seen"],
                 c["hreflang_links_seen"], len(report["findings"]),
                 len(report["advisories"])))
        for f in report["findings"][:40]:
            print("  [%s] line %d: %s" % (f["law"], f["line"], f["detail"]))
    return 1 if report["findings"] else 0


if __name__ == "__main__":
    sys.exit(main())
