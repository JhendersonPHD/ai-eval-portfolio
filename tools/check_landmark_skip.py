#!/usr/bin/env python3
"""FT5 W361 — portfolio semantic landmark & skip-link checker CLI (HTML -> MD).

Laws (schema l3-portfolio/landmark-skip/v1):
  M1 main_missing               — the document has no <main> landmark;
                                  screen-reader users get no direct jump to
                                  the primary content.
  M2 main_multiple              — more than one <main> element; each page
                                  should expose exactly one main landmark.
  N1 nav_missing                — the document has no <nav> landmark;
                                  block navigation is not bypassable.
  N2 nav_unlabeled              — a <nav> has neither aria-label nor
                                  aria-labelledby; multiple navs become
                                  indistinguishable to assistive tech.
  S1 skip_link_missing          — no <a href="#..."> skip link exists
                                  (WCAG 2.4.1 bypass blocks).
  S2 skip_dead_target           — a skip link's fragment target (#x) matches
                                  no id in the document; the jump lands nowhere.
Advisories (rc-neutral):
  A1 skip_link_not_first        — a skip link is not the FIRST <a> in
                                  document order; keyboard users tab through
                                  other links before reaching it.
Census: main_elements / nav_elements / labelled_navs / skip_links.
Exit codes: 0 clean (advisories allowed), 1 findings, 2 unreadable source.
Flags: --json (full result on stdout), --md (write
        reports/landmark-skip-audit.{md,json}), --quiet (suppress summary).
NO CLOCK — no timestamps in the output.
"""
from __future__ import annotations

import argparse
import json
import sys
from html.parser import HTMLParser
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
REPO_ROOT = TOOLS_DIR.parent
REPORTS_DIR = REPO_ROOT / "reports"

SCHEMA = "l3-portfolio/landmark-skip/v1"


class _LandmarkParser(HTMLParser):
    """Collect <main>/<nav>/<a> start tags + every id attribute, in order."""

    def __init__(self) -> None:
        super().__init__()
        self.mains = []
        self.navs = []
        self.anchors = []
        self.ids = set()

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        ident = d.get("id")
        if ident:
            self.ids.add(ident)
        line = self.getpos()[0]
        if tag == "main":
            self.mains.append((line, d))
        elif tag == "nav":
            self.navs.append((line, d))
        elif tag == "a":
            self.anchors.append((line, d))


def _dedup_sorted(items):
    seen = set()
    out = []
    for it in items:
        k = (it["law"], it["line"], it["detail"])
        if k not in seen:
            seen.add(k)
            out.append(it)
    out.sort(key=lambda it: (it["law"], it["line"], it["detail"]))
    return out


def check(html: str) -> dict:
    parser = _LandmarkParser()
    parser.feed(html)
    parser.close()

    findings = []
    advisories = []

    # --- M1 / M2: main landmark -------------------------------------------
    if not parser.mains:
        findings.append({
            "law": "main_missing",
            "line": 0,
            "detail": ("document has no <main> landmark; screen-reader users "
                       "have no direct jump to the primary content"),
        })
    for idx, (line, attrs) in enumerate(parser.mains):
        if idx > 0:
            ident = attrs.get("id")
            findings.append({
                "law": "main_multiple",
                "line": line,
                "detail": ('second-or-later <main>%s; each page should expose '
                           "exactly one main landmark"
                           % (' id="%s"' % ident if ident else "")),
            })

    # --- N1 / N2: nav landmark --------------------------------------------
    if not parser.navs:
        findings.append({
            "law": "nav_missing",
            "line": 0,
            "detail": ("document has no <nav> landmark; block navigation is "
                       "not bypassable"),
        })
    labelled_navs = 0
    for line, attrs in parser.navs:
        has_label = bool((attrs.get("aria-label") or "").strip()) or \
            bool((attrs.get("aria-labelledby") or "").strip())
        if has_label:
            labelled_navs += 1
        else:
            findings.append({
                "law": "nav_unlabeled",
                "line": line,
                "detail": ('<nav> at line %d has neither aria-label nor '
                           "aria-labelledby; multiple navs become "
                           "indistinguishable to assistive tech" % line),
            })

    # --- S1 / S2: skip links ----------------------------------------------
    skip_links = [(line, d, idx) for idx, (line, d)
                  in enumerate(parser.anchors)
                  if (d.get("href") or "").startswith("#")]
    if not skip_links:
        findings.append({
            "law": "skip_link_missing",
            "line": 0,
            "detail": ('no <a href="#..."> skip link exists; WCAG 2.4.1 '
                       "bypass blocks unmet"),
        })
    for line, d, idx in skip_links:
        href = d.get("href") or ""
        target = href[1:]
        if target and target not in parser.ids:
            findings.append({
                "law": "skip_dead_target",
                "line": line,
                "detail": ('skip link href="%s" matches no id in the '
                           "document; the jump lands nowhere" % href),
            })
        if idx > 0:
            advisories.append({
                "law": "skip_link_not_first",
                "line": line,
                "detail": ('skip link href="%s" is not the first <a> in '
                           "document order; keyboard users tab through other "
                           "links before reaching it" % href),
            })

    findings = _dedup_sorted(findings)
    advisories = _dedup_sorted(advisories)

    by_law = {}
    for f in findings:
        by_law[f["law"]] = by_law.get(f["law"], 0) + 1
    by_code = {}
    for a in advisories:
        by_code[a["law"]] = by_code.get(a["law"], 0) + 1

    return {
        "schema": SCHEMA,
        "census": {
            "main_elements": len(parser.mains),
            "nav_elements": len(parser.navs),
            "labelled_navs": labelled_navs,
            "skip_links": len(skip_links),
        },
        "findings": findings,
        "advisories": advisories,
        "by_law": by_law,
        "by_code": by_code,
        "rc": 1 if findings else 0,
    }


def render_md(result: dict, source: str) -> str:
    c = result["census"]
    out = [
        "# Landmark & skip-link audit",
        "",
        "- Source: %s" % source,
        "- Schema: %s" % result["schema"],
        "- Census: main_elements=%d, nav_elements=%d, labelled_navs=%d, "
        "skip_links=%d"
        % (c["main_elements"], c["nav_elements"],
           c["labelled_navs"], c["skip_links"]),
        "",
        "## Findings (laws)",
        "",
    ]
    if result["findings"]:
        out.extend("- %s @ L%d: %s" % (f["law"], f["line"], f["detail"])
                   for f in result["findings"])
    else:
        out.append("- none")
    out.extend(["", "## Advisories (rc-neutral)", ""])
    if result["advisories"]:
        out.extend("- %s @ L%d: %s" % (a["law"], a["line"], a["detail"])
                   for a in result["advisories"])
    else:
        out.append("- none")
    out.append("")
    out.append("Verdict: %d finding(s), %d advisory(ies) - rc %d"
               % (len(result["findings"]), len(result["advisories"]),
                  result["rc"]))
    out.append("")
    return "\n".join(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        prog="check_landmark_skip.py",
        description="Audit single-main landmarks, labeled nav regions and "
                    "working skip links (HTML -> MD).")
    ap.add_argument("html", help="HTML document to audit")
    ap.add_argument("--json", action="store_true",
                    help="print the full result as JSON on stdout")
    ap.add_argument("--md", action="store_true",
                    help="write reports/landmark-skip-audit.{md,json}")
    ap.add_argument("--quiet", action="store_true",
                    help="suppress the human summary on stdout")
    args = ap.parse_args(argv)

    try:
        html = Path(args.html).read_text(encoding="utf-8")
    except OSError as exc:
        print("check_landmark_skip: %s" % exc, file=sys.stderr)
        return 2

    result = check(html)

    if args.md:
        REPORTS_DIR.mkdir(parents=True, exist_ok=True)
        (REPORTS_DIR / "landmark-skip-audit.md").write_text(
            render_md(result, args.html), encoding="utf-8")
        (REPORTS_DIR / "landmark-skip-audit.json").write_text(
            json.dumps(result, indent=2) + "\n", encoding="utf-8")

    if args.json:
        print(json.dumps(result, indent=2))
    elif not args.quiet:
        c = result["census"]
        print("main=%d nav=%d labelled_nav=%d skip_links=%d findings=%d "
              "advisories=%d"
              % (c["main_elements"], c["nav_elements"], c["labelled_navs"],
                 c["skip_links"], len(result["findings"]),
                 len(result["advisories"])))
        for f in result["findings"][:40]:
            print("  %s @ L%d: %s" % (f["law"], f["line"], f["detail"]))
        for a in result["advisories"][:40]:
            print("  (advisory) %s @ L%d: %s" % (a["law"], a["line"],
                                                 a["detail"]))

    return result["rc"]


if __name__ == "__main__":
    raise SystemExit(main())
