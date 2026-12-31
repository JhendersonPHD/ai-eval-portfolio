#!/usr/bin/env python3
"""W369 — heading-hierarchy skip-level auditor (MD->MD).

Scans a CORPUS of Markdown docs and flags outline-structure defects:

  M1 multiple_h1      doc declares more than one ATX H1 heading
  S1 skipped_level    heading level jumps more than +1 vs the previous
                      heading; a doc starts implicitly at level 1 (first
                      H2 is a clean +1; first H3+ skips) [MD001 family]
  E1 empty_slug       GitHub-style anchor slug of a heading is empty
                      (e.g. "# !!!" or "#### " anchors to nothing)
  A1 duplicate_slug   ADVISORY (rc-neutral): same slug twice in one doc
                      -> anchor collision risk

Heading syntax: ATX only (#..######, optional closing #'s, <=3 leading
spaces; 4+ spaces = indented code, not a heading). Fenced blocks (``` /
~~~, >=3 marker chars) are skipped. Setext headings are out of scope.
Slug: drop non-\\w except space/-/_, lowercase, spaces -> dashes
(GitHub anchor style, unicode-aware).

Usage:
  check_heading_hierarchy.py DOC.md [DOC.md ...] [--json] [--md]
                              [--quiet] [--out PATH]

Output: Markdown audit (default/--md) or JSON (--json) on stdout unless
--quiet; always writes reports/heading-hierarchy-audit.{md,json} next to
the repo root (or --out prefix). Schema l3-portfolio/heading-hierarchy/v1.
Census (9 keys): docs_total headings_total h1_total multiple_h1_docs
skipped_levels empty_slugs duplicate_slugs findings advisories.
Exit: 0 clean, 1 findings, 2 read fail-closed.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

SCHEMA = "l3-portfolio/heading-hierarchy/v1"

_ATX = re.compile(r"^ {0,3}(#{1,6})(?:[ \t]+(.*?))?[ \t]*#*[ \t]*$")
_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
_NON_SLUG = re.compile(r"[^\w\s-]", re.UNICODE)
_WS = re.compile(r"\s+")


def _slug(text: str) -> str:
    """GitHub-style anchor slug: drop punctuation, lowercase, dashes."""
    s = _NON_SLUG.sub("", text or "")
    s = s.strip().lower()
    return _WS.sub("-", s)


def _headings(text: str):
    """[(line_no, level, title, slug)] for ATX headings outside fences."""
    out = []
    fence = None
    fence_len = 0
    for i, line in enumerate(text.splitlines(), start=1):
        m = _FENCE.match(line)
        if m:
            marker = m.group(1)
            if fence is None:
                fence, fence_len = marker[0], len(marker)
                continue
            if marker[0] == fence and len(marker) >= fence_len:
                fence = None
                continue
        if fence is not None:
            continue
        m = _ATX.match(line)
        if m:
            level = len(m.group(1))
            title = (m.group(2) or "").strip()
            out.append((i, level, title, _slug(title)))
    return out


def _f(law, line, page, stat, detail):
    return {"law": law, "line": line, "page": page, "stat": stat,
            "detail": detail}


def _dedup_sorted(items):
    seen = set()
    out = []
    for it in items:
        key = (it["law"], it["page"], it["line"], it["stat"], it["detail"])
        if key in seen:
            continue
        seen.add(key)
        out.append(it)
    out.sort(key=lambda f: (f["page"], f["line"], f["law"], f["stat"]))
    return out


def check(pages):
    """pages: iterable of (name, text). Returns the v1 result dict."""
    pages = list(pages)
    findings = []
    advisories = []
    docs_total = headings_total = h1_total = 0
    multiple_h1_docs = skipped_levels = empty_slugs = duplicate_slugs = 0
    docs = []
    for name, text in pages:
        hs = _headings(text)
        doc_findings = []
        docs_total += 1
        headings_total += len(hs)
        h1 = [h for h in hs if h[1] == 1]
        h1_total += len(h1)
        if len(h1) >= 2:
            multiple_h1_docs += 1
            for n, (line, _lv, title, _sl) in enumerate(h1[1:], start=2):
                doc_findings.append(_f(
                    "M1", line, name, title,
                    'document declares more than one H1 ("%s" is H1 #%d)'
                    % (title, n)))
        prev = 1  # implicit document start level
        for line, level, title, slug in hs:
            if level > prev + 1:
                doc_findings.append(_f(
                    "S1", line, name, "H%d->H%d" % (prev, level),
                    'heading level skips H%d -> H%d ("%s")'
                    % (prev, level, title)))
                skipped_levels += 1
            prev = level
            if slug == "":
                doc_findings.append(_f(
                    "E1", line, name, title,
                    'heading slug is empty (text "%s" anchors to nothing)'
                    % title))
                empty_slugs += 1
        seen = Counter(sl for _l, _lv, _t, sl in hs if sl)
        emitted = set()
        for line, _lv, _t, slug in hs:
            if slug and seen[slug] >= 2 and slug not in emitted:
                emitted.add(slug)
                advisories.append(_f(
                    "A1", line, name, slug,
                    'slug "%s" occurs %d times (anchor collision risk)'
                    % (slug, seen[slug])))
                duplicate_slugs += 1
        findings.extend(doc_findings)
        docs.append({"name": name, "headings_total": len(hs),
                     "h1_total": len(h1), "findings": len(doc_findings)})
    findings = _dedup_sorted(findings)
    advisories = _dedup_sorted(advisories)
    by_law = Counter(f["law"] for f in findings)
    by_code = Counter(f["stat"] for f in findings if f["stat"])
    return {
        "schema": SCHEMA,
        "sources": [name for name, _ in pages],
        "census": {
            "docs_total": docs_total,
            "headings_total": headings_total,
            "h1_total": h1_total,
            "multiple_h1_docs": multiple_h1_docs,
            "skipped_levels": skipped_levels,
            "empty_slugs": empty_slugs,
            "duplicate_slugs": duplicate_slugs,
            "findings": len(findings),
            "advisories": len(advisories),
        },
        "docs": docs,
        "findings": findings,
        "advisories": advisories,
        "by_law": dict(sorted(by_law.items())),
        "by_code": dict(sorted(by_code.items())),
    }


def render_md(res):
    c = res["census"]
    lines = ["# Heading Hierarchy Audit", ""]
    lines.append("- Sources: " + ", ".join(res.get("sources") or []))
    lines.append("- Schema: %s" % res["schema"])
    lines.append("- Census: " + ", ".join("%s=%s" % kv for kv in c.items()))
    lines.append("")
    lines.append("## Documents")
    lines.append("")
    for d in res["docs"]:
        lines.append("- **%s** — %d heading(s), %d H1(s), %d finding(s)"
                     % (d["name"], d["headings_total"], d["h1_total"],
                        d["findings"]))
    lines.append("")
    lines.append("## Findings (laws)")
    lines.append("")
    if res["findings"]:
        for f in res["findings"]:
            lines.append("- %s @ L%d (%s) stat %s: %s"
                         % (f["law"], f["line"], f["page"], f["stat"],
                            f["detail"]))
    else:
        lines.append("- none")
    lines.append("")
    lines.append("## Advisories")
    lines.append("")
    if res["advisories"]:
        for f in res["advisories"]:
            lines.append("- %s @ L%d (%s) stat %s: %s"
                         % (f["law"], f["line"], f["page"], f["stat"],
                            f["detail"]))
    else:
        lines.append("- none")
    lines.append("")
    lines.append("Verdict: %d finding(s), %d advisory(ies) - rc %d"
                 % (c["findings"], c["advisories"],
                    1 if c["findings"] else 0))
    return "\n".join(lines) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Heading-hierarchy skip-level auditor (MD->MD)")
    ap.add_argument("sources", nargs="*", help="Markdown docs to audit")
    ap.add_argument("--json", action="store_true", help="print JSON result")
    ap.add_argument("--md", action="store_true", help="print Markdown audit")
    ap.add_argument("--quiet", action="store_true", help="suppress stdout")
    ap.add_argument("--out", default=None,
                    help="report path prefix (default: <repo>/reports/"
                         "heading-hierarchy-audit)")
    args = ap.parse_args(argv)
    if not args.sources:
        print("heading-hierarchy: no sources", file=sys.stderr)
        return 2
    pages = []
    for s in args.sources:
        p = Path(s)
        try:
            pages.append((str(p), p.read_text(encoding="utf-8")))
        except OSError as e:
            print("heading-hierarchy: read fail %s: %s" % (s, e),
                  file=sys.stderr)
            return 2
    res = check(pages)
    out = (Path(args.out) if args.out else
           Path(__file__).resolve().parent.parent / "reports"
           / "heading-hierarchy-audit")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.with_suffix(".json").write_text(
        json.dumps(res, indent=2) + "\n", encoding="utf-8")
    out.with_suffix(".md").write_text(render_md(res), encoding="utf-8")
    rc = 1 if res["census"]["findings"] else 0
    if not args.quiet:
        print(json.dumps(res, indent=2) if args.json else render_md(res))
    return rc


if __name__ == "__main__":
    sys.exit(main())
