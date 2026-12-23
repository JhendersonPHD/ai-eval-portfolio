#!/usr/bin/env python3
"""W349 (ft5, 2026-12-23) — portfolio external-link rel-attribute &
target linter CLI (HTML -> MD).

Pure-stdlib CLI (html.parser/argparse/json/sys/pathlib; read-only, offline,
deterministic) checking SYNTHETIC HTML pages for outbound-link safety
(``target="_blank"`` + ``rel="noopener noreferrer"``) and HTTPS scheme
hygiene, emitting a Markdown link census + findings report. NO dogfood
path: input pages are synthetic files given on the command line
(``tools/external_link_lint_example.html`` ships as the reference fixture),
never a live site scan.

Sibling delta: the carried W349-NOOPENER-BACKFILL / HTTP-SCHEME-BACKFILL
items target the LIVE l1-life launchpad rows; THIS tool is the synthetic
converter-parity piece over CLI-given pages.

Link laws (each finding names file + line + law + kind + detail; per-file
sorted ``(line, law, kind)``, cross-file sorted ``(file, line, law, kind)``
— deterministic):

  X1 blank-noopener   every ``target="_blank"`` anchor MUST carry
                      ``rel=noopener`` (window.opener tab-nabbing law;
                      tompka.io/posts/secure-target-blank-with-noopener-
                      noreferrer; linkindex.us/instruments/rel-noopener-
                      noreferrer; same defect class as
                      github.com/internetarchive/openlibrary#12329 — all
                      cited 2026-12-23 via search_hub). Kind
                      ``blank_without_noopener``.
  X2 blank-noreferrer an EXTERNAL ``target="_blank"`` anchor MUST also
                      carry ``rel=noreferrer``. Internal ``_blank`` is
                      EXEMPT: a same-origin referrer is useful, not a leak.
                      Kind ``blank_without_noreferrer``.
  X3 http-scheme      an external ``http://`` href MUST be upgraded to
                      ``https://`` (HTTPS hygiene; internetsecure.org/help/
                      mixed-content; synexiscore.com fix-mixed-content —
                      cited 2026-12-23 via search_hub). Scheme matching is
                      CASE-INSENSITIVE. Kind ``http_scheme``.
  A1 protocol-relative (ADVISORY, rc-neutral) ``//host/...`` hrefs inherit
                      the page scheme — prefer an explicit ``https://``.
                      Kind ``protocol_relative``.

Link classification: EXTERNAL = href (stripped, lowercased) starting with
``http://``, ``https://`` or ``//``. ``mailto:``/``tel:``/relative/fragment
hrefs are internal. Anchors with no ``href`` (``<a name=...>``) or an empty
``href`` are not links for these laws and are skipped.

Parsing laws: tags/attrs/values are CASE-INSENSITIVE (HTMLParser lowercases
tag + attr names; target/rel values lowercased here); HTML comments are not
markup; link text is whitespace-normalized; FLAT-anchor law — a new ``<a>``
start tag while another is open implicitly closes it (document order
preserved; an anchor still open at EOF is flushed).

``rel`` is a whitespace-separated TOKEN list, each token compared
lowercased: ``rel="noopener noreferrer"`` satisfies X1+X2; the single glued
word ``rel="noopenernoreferrer"`` satisfies NEITHER.

Exit-code law (fail-closed, W259/W262 convention): ``0`` clean (advisories
included) · ``1`` violations found · ``2`` usage or IO error (unreadable
page = rc 2, never silently skipped). NO CLOCK -> ``--json`` and ``--md``
are byte-deterministic.

Usage::

    python3 tools/external_link_lint.py tools/external_link_lint_example.html
    python3 tools/external_link_lint.py page.html --json
    python3 tools/external_link_lint.py page.html --md
"""
from __future__ import annotations

import argparse
import json
import sys
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Dict, List, Optional

SCHEMA = "l3-portfolio/external-link-lint/v1"

EXT_PREFIXES = ("http://", "https://", "//")


def _is_external(href: str) -> bool:
    """EXTERNAL = scheme http(s):// or protocol-relative // (case-insensitive)."""
    return href.strip().lower().startswith(EXT_PREFIXES)


class _LinkParser(HTMLParser):
    """Collects ``<a>`` anchors in document order with 1-based line numbers.

    Flat-anchor law: a new ``<a>`` start tag while another is open implicitly
    closes it; ``convert_charrefs`` decodes entities inside link text.
    """

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.links: List[Dict[str, Any]] = []
        self._cur: Optional[Dict[str, Any]] = None

    def handle_starttag(self, tag: str, attrs: Any) -> None:
        if tag == "a":
            if self._cur is not None:
                self._flush()
            attr_map = dict(attrs)
            self._cur = {
                "line": self.getpos()[0],
                "href": attr_map.get("href"),
                "target": attr_map.get("target"),
                "rel": attr_map.get("rel"),
                "parts": [],
            }

    def handle_data(self, data: str) -> None:
        if self._cur is not None:
            self._cur["parts"].append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "a" and self._cur is not None:
            self._flush()

    def _flush(self) -> None:
        cur = self._cur
        self._cur = None
        text = " ".join("".join(cur["parts"]).split())
        self.links.append({"line": cur["line"], "href": cur["href"],
                           "target": cur["target"], "rel": cur["rel"],
                           "text": text})


def extract_links(text: str) -> List[Dict[str, Any]]:
    """Parse HTML text -> [{"line","href","target","rel","text"}] in order."""
    parser = _LinkParser()
    parser.feed(text)
    parser.close()
    if parser._cur is not None:  # flat-anchor law: flush anchor open at EOF
        parser._flush()
    return parser.links


def audit_text(name: str, text: str) -> Dict[str, Any]:
    """Audit ONE page: link census + X1/X2/X3 findings + A1 advisories."""
    links = extract_links(text)
    findings: List[Dict[str, Any]] = []
    advisories: List[Dict[str, Any]] = []
    records: List[Dict[str, Any]] = []
    counts = {"links_total": 0, "external_total": 0, "blank_total": 0,
              "X1": 0, "X2": 0, "X3": 0, "A1": 0}
    for a in links:
        href = (a["href"] or "").strip()
        if not href:
            continue  # <a name=...> / href="" are not links for these laws
        counts["links_total"] += 1
        external = _is_external(href)
        if external:
            counts["external_total"] += 1
        blank = (a["target"] or "").strip().lower() == "_blank"
        if blank:
            counts["blank_total"] += 1
        rel_tokens = [t.lower() for t in (a["rel"] or "").split()]
        records.append({"line": a["line"], "href": href, "text": a["text"],
                        "external": external, "blank": blank,
                        "rel": rel_tokens})
        if blank and "noopener" not in rel_tokens:
            findings.append({
                "file": name, "line": a["line"], "law": "X1",
                "kind": "blank_without_noopener",
                "detail": 'target="_blank" without rel=noopener '
                          "(window.opener tab-nabbing leak)"})
            counts["X1"] += 1
        if blank and external and "noreferrer" not in rel_tokens:
            findings.append({
                "file": name, "line": a["line"], "law": "X2",
                "kind": "blank_without_noreferrer",
                "detail": 'external target="_blank" without rel=noreferrer'})
            counts["X2"] += 1
        if href.lower().startswith("http://"):
            findings.append({
                "file": name, "line": a["line"], "law": "X3",
                "kind": "http_scheme",
                "detail": "external http:// link: upgrade to https:// (%s)"
                          % href})
            counts["X3"] += 1
        if href.startswith("//"):
            advisories.append({
                "file": name, "line": a["line"], "law": "A1",
                "kind": "protocol_relative",
                "detail": "protocol-relative //href inherits the page scheme; "
                          "prefer explicit https:// (%s)" % href})
            counts["A1"] += 1
    findings.sort(key=lambda f: (f["line"], f["law"], f["kind"]))
    advisories.sort(key=lambda f: (f["line"], f["law"], f["kind"]))
    return {"file": name, "links": records, "counts": counts,
            "findings": findings, "advisories": advisories}


def audit_paths(paths: List[str]) -> Dict[str, Any]:
    """Audit every given HTML page; aggregate totals + sorted findings."""
    files: List[Dict[str, Any]] = []
    read_errors: List[Dict[str, str]] = []
    for p in paths:
        try:
            text = Path(p).read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            read_errors.append({"file": p, "error": str(exc)})
            continue
        files.append(audit_text(p, text))
    all_findings = sorted(
        (f for fr in files for f in fr["findings"]),
        key=lambda f: (f["file"], f["line"], f["law"], f["kind"]))
    by_law = {"X1": 0, "X2": 0, "X3": 0}
    advisories = {"A1": 0}
    for fr in files:
        for law in by_law:
            by_law[law] += fr["counts"][law]
        advisories["A1"] += fr["counts"]["A1"]
    return {"schema": SCHEMA,
            "files_scanned": len(files),
            "links_total": sum(fr["counts"]["links_total"] for fr in files),
            "external_total": sum(fr["counts"]["external_total"]
                                  for fr in files),
            "by_law": by_law,
            "advisories": advisories,
            "read_errors": read_errors,
            "findings": all_findings,
            "files": files}


def render_md(result: Dict[str, Any]) -> str:
    """Byte-deterministic Markdown report (NO CLOCK)."""
    lines = ["# external-link-lint audit", "",
             "schema: %s" % result["schema"], "",
             "files_scanned: %d" % result["files_scanned"],
             "links_total: %d" % result["links_total"],
             "external_total: %d" % result["external_total"],
             "X1 blank_without_noopener: %d" % result["by_law"]["X1"],
             "X2 blank_without_noreferrer: %d" % result["by_law"]["X2"],
             "X3 http_scheme: %d" % result["by_law"]["X3"],
             "A1 protocol_relative (advisory): %d"
             % result["advisories"]["A1"],
             ""]
    for fr in result["files"]:
        c = fr["counts"]
        lines.append("## %s" % fr["file"])
        lines.append("")
        lines.append("links: %d (external %d) | findings: %d"
                     % (c["links_total"], c["external_total"],
                        len(fr["findings"])))
        lines.append("")
        lines.append("### Links")
        lines.append("")
        if fr["links"]:
            for l in fr["links"]:
                kind = "external" if l["external"] else "internal"
                if l["blank"]:
                    kind += ", target=_blank"
                rel_s = " ".join(l["rel"]) if l["rel"] else "-"
                lines.append("- line %d: %s — %s, rel=%s"
                             % (l["line"], l["href"], kind, rel_s))
        else:
            lines.append("(no links)")
        lines.append("")
        lines.append("### Findings")
        lines.append("")
        if fr["findings"]:
            for f in fr["findings"]:
                lines.append("- line %d: %s %s — %s"
                             % (f["line"], f["law"], f["kind"], f["detail"]))
        else:
            lines.append("(none)")
        lines.append("")
        lines.append("### Advisories")
        lines.append("")
        if fr["advisories"]:
            for a in fr["advisories"]:
                lines.append("- line %d: %s %s — %s"
                             % (a["line"], a["law"], a["kind"], a["detail"]))
        else:
            lines.append("(none)")
        lines.append("")
    for e in result["read_errors"]:
        lines.append("- READ ERROR %s: %s" % (e["file"], e["error"]))
    return "\n".join(lines) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        prog="external_link_lint.py",
        description="External-link rel/target + HTTPS-scheme linter "
                    "(HTML -> MD) for synthetic pages.")
    ap.add_argument("files", nargs="+", help="HTML page(s) to lint")
    ap.add_argument("--json", action="store_true",
                    help="print the JSON audit to stdout")
    ap.add_argument("--md", action="store_true",
                    help="print the Markdown report to stdout")
    ap.add_argument("--quiet", action="store_true",
                    help="print nothing on stdout (rc only)")
    args = ap.parse_args(argv)
    result = audit_paths(args.files)
    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    elif args.md:
        sys.stdout.write(render_md(result))
    elif not args.quiet:
        for fr in result["files"]:
            for l in fr["links"]:
                kind = "external" if l["external"] else "internal"
                if l["blank"]:
                    kind += ", target=_blank"
                print("- line %d: %s (%s)" % (l["line"], l["href"], kind))
    if result["read_errors"]:
        for e in result["read_errors"]:
            print("error: cannot read %s: %s" % (e["file"], e["error"]),
                  file=sys.stderr)
        return 2
    return 1 if result["findings"] else 0


if __name__ == "__main__":
    sys.exit(main())
