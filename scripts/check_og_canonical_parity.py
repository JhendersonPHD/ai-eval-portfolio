#!/usr/bin/env python3
"""W327 — OpenGraph meta & canonical URL parity auditor (HTML -> MD/JSON).

SCHEMA l3-portfolio/og-canonical-parity/v1. Pure stdlib, no deps.

PARITY, not completeness: W293 check_open_graph_meta.py owns tag presence
and W253 check_seo_meta.py owns title/description/JSON-LD completeness;
this CLI owns CROSS-SURFACE AGREEMENT across every site/*.html page:

  P1 og:title       — og:title equals <title> after entity decode +
                      whitespace collapse (og_title_missing when absent).
  P2 og:description — og:description equals meta[name=description]
                      (og_description_missing when absent).
  P3 canonical      — canonical is absolute and equals SITE_BASE + "/" +
  + og:url            page relpath (index.html -> SITE_BASE + "/");
                      og:url equals canonical (og_url_missing /
                      og_url_canonical_mismatch).
  P4 sitemap        — every page canonical appears among the sitemap
                      <loc> entries (canonical_not_in_sitemap); every
                      sitemap *.html <loc> and the site-root loc resolve
                      to a page on disk under the site root
                      (sitemap_loc_no_page).
  P5 og:image       — absolute URL under SITE_BASE whose path exists on
                      disk under the site root (og_image_relative /
                      og_image_file_missing).

Comparison law: values are html.unescape()d and whitespace-collapsed
before equality, so `&amp;` == `&` and `a  b` == `a b` (same norm as
check_seo_meta.py). Parity mismatches fire only when BOTH sides are
present; one-sided absence is the missing-kind's job.

Fail-closed (rc 2, no silent pass): site_root_missing / no_pages /
sitemap_missing / sitemap_malformed / page_unreadable. Exit 0 clean /
2 findings. Markdown report is deterministic (no timestamps ->
byte-identical re-runs); findings sorted by
(file, law, kind, line, detail).
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

SCHEMA = "l3-portfolio/og-canonical-parity/v1"
SITE_BASE = "https://jonathonhendersonphd.com"

REPO_ROOT = Path(__file__).resolve().parents[1]


def _meta_pat(property_name: str) -> list[re.Pattern]:
    """Both attribute orders for <meta property=X content=Y>."""
    return [
        re.compile(
            r'<meta\b[^>]*\bproperty=["\']' + property_name
            + r'["\'][^>]*\bcontent=["\']([^"\']*)["\']', re.I),
        re.compile(
            r'<meta\b[^>]*\bcontent=["\']([^"\']*)["\'][^>]*\bproperty=["\']'
            + property_name + r'["\']', re.I),
    ]


_OG_PATTERNS: dict[str, list[re.Pattern]] = {
    "og_title": _meta_pat("og:title"),
    "og_description": _meta_pat("og:description"),
    "og_url": _meta_pat("og:url"),
    "og_image": _meta_pat("og:image"),
    "meta_description": [
        re.compile(
            r'<meta\b[^>]*\bname=["\']description["\'][^>]*'
            r'\bcontent=["\']([^"\']*)["\']', re.I),
        re.compile(
            r'<meta\b[^>]*\bcontent=["\']([^"\']*)["\'][^>]*'
            r'\bname=["\']description["\']', re.I),
    ],
}
_CANONICAL_PATTERNS = [
    re.compile(
        r'<link\b[^>]*\brel=["\']canonical["\'][^>]*\bhref=["\']([^"\']+)["\']',
        re.I),
    re.compile(
        r'<link\b[^>]*\bhref=["\']([^"\']+)["\'][^>]*\brel=["\']canonical["\']',
        re.I),
]
_TITLE_RE = re.compile(r"<title[^>]*>(.*?)</title>", re.S | re.I)

SURFACES = tuple(_OG_PATTERNS) + ("canonical", "title")

# kind -> law id; the single source of truth for KNOWN_KINDS.
KIND_LAW = {
    "og_title_missing": "P1",
    "og_title_parity_mismatch": "P1",
    "og_description_missing": "P2",
    "og_description_parity_mismatch": "P2",
    "canonical_missing": "P3",
    "canonical_relative": "P3",
    "canonical_path_mismatch": "P3",
    "og_url_missing": "P3",
    "og_url_canonical_mismatch": "P3",
    "canonical_not_in_sitemap": "P4",
    "sitemap_loc_no_page": "P4",
    "og_image_missing": "P5",
    "og_image_relative": "P5",
    "og_image_file_missing": "P5",
    "site_root_missing": "F",
    "no_pages": "F",
    "sitemap_missing": "F",
    "sitemap_malformed": "F",
    "page_unreadable": "F",
}
KNOWN_KINDS = frozenset(KIND_LAW)


def _line_of(text: str, pos: int) -> int:
    """1-based line number of ``text[pos]``."""
    return text.count("\n", 0, pos) + 1


def norm(value: str) -> str:
    """Decode entities and collapse whitespace so `&amp;` == `&` and
    `a  b` == `a b` for parity comparisons (check_seo_meta.norm law)."""
    return " ".join(html.unescape(value).split())


def extract(html_text: str) -> tuple[dict, dict]:
    """First match wins per surface. Returns (facts, lines): facts maps
    surface -> str|None (None = tag absent); lines maps surface ->
    1-based line of the first matching tag (0 when absent)."""
    facts: dict = {}
    lines: dict = {}
    for name, pats in _OG_PATTERNS.items():
        hit = None
        for pat in pats:
            m = pat.search(html_text)
            if m:
                hit = m
                break
        facts[name] = hit.group(1) if hit else None
        lines[name] = _line_of(html_text, hit.start()) if hit else 0
    m = None
    for pat in _CANONICAL_PATTERNS:
        m = pat.search(html_text)
        if m:
            break
    facts["canonical"] = m.group(1) if m else None
    lines["canonical"] = _line_of(html_text, m.start()) if m else 0
    m = _TITLE_RE.search(html_text)
    facts["title"] = m.group(1) if m else None
    lines["title"] = _line_of(html_text, m.start()) if m else 0
    return facts, lines


def expected_canonical(rel: str) -> str:
    """The canonical URL a page at site-relative ``rel`` must declare:
    SITE_BASE + "/" + rel, with index.html collapsing to SITE_BASE + "/"
    (the site-root loc shape used by the sitemap)."""
    rel = rel.replace("\\", "/")
    if rel == "index.html":
        return SITE_BASE + "/"
    return SITE_BASE + "/" + rel


def _finding(file: str, law: str, kind: str, line: int, detail: str) -> dict:
    return {"file": file, "law": law, "kind": kind, "line": line,
            "detail": detail}


def audit_text(text: str, rel: str, site_root: Path,
               sitemap_locs: set) -> list[dict]:
    """Pure P1-P5 parity audit of one page's text (no disk reads except
    the P5 og:image existence check under ``site_root``)."""
    facts, lines = extract(text)
    out: list[dict] = []

    # P1 og:title <-> <title>
    if facts["og_title"] is None:
        out.append(_finding(rel, "P1", "og_title_missing", 0,
                            "no og:title meta tag"))
    elif facts["title"] is not None and norm(facts["og_title"]) != norm(facts["title"]):
        out.append(_finding(
            rel, "P1", "og_title_parity_mismatch", lines["og_title"],
            f"og:title {facts['og_title']!r} != <title> {facts['title']!r}"))

    # P2 og:description <-> meta description
    if facts["og_description"] is None:
        out.append(_finding(rel, "P2", "og_description_missing", 0,
                            "no og:description meta tag"))
    elif (facts["meta_description"] is not None
          and norm(facts["og_description"]) != norm(facts["meta_description"])):
        out.append(_finding(
            rel, "P2", "og_description_parity_mismatch",
            lines["og_description"],
            f"og:description {facts['og_description']!r} != "
            f"meta description {facts['meta_description']!r}"))

    # P3 canonical + og:url
    canonical = facts["canonical"]
    if canonical is None:
        out.append(_finding(rel, "P3", "canonical_missing", 0,
                            "no link rel=canonical tag"))
    else:
        expected = expected_canonical(rel)
        if not canonical.startswith("http"):
            out.append(_finding(
                rel, "P3", "canonical_relative", lines["canonical"],
                f"canonical {canonical!r} is not an absolute URL"))
        if canonical != expected:
            out.append(_finding(
                rel, "P3", "canonical_path_mismatch", lines["canonical"],
                f"canonical {canonical!r} != expected {expected!r}"))
        if facts["og_url"] is None:
            out.append(_finding(rel, "P3", "og_url_missing", 0,
                                "no og:url meta tag"))
        elif norm(facts["og_url"]) != norm(canonical):
            out.append(_finding(
                rel, "P3", "og_url_canonical_mismatch", lines["og_url"],
                f"og:url {facts['og_url']!r} != canonical {canonical!r}"))
        # P4 forward: canonical must be a sitemap loc
        if canonical not in sitemap_locs:
            out.append(_finding(
                rel, "P4", "canonical_not_in_sitemap", lines["canonical"],
                f"canonical {canonical!r} absent from the sitemap loc set"))

    # P5 og:image on disk
    og_image = facts["og_image"]
    if og_image is None:
        out.append(_finding(rel, "P5", "og_image_missing", 0,
                            "no og:image meta tag"))
    elif not og_image.startswith(SITE_BASE + "/"):
        out.append(_finding(
            rel, "P5", "og_image_relative", lines["og_image"],
            f"og:image {og_image!r} is not an absolute URL under {SITE_BASE}/"))
    else:
        path_part = og_image[len(SITE_BASE):].lstrip("/")
        path_part = path_part.split("?", 1)[0].split("#", 1)[0]
        if not (site_root / path_part).is_file():
            out.append(_finding(
                rel, "P5", "og_image_file_missing", lines["og_image"],
                f"og:image file missing on disk under the site root: "
                f"{path_part}"))
    return out


def audit_sitemap_locs(sitemap_locs: set, site_root: Path) -> list[dict]:
    """P4 reverse law: every sitemap loc that denotes a page (the site
    root loc or any *.html loc under SITE_BASE) must have that page on
    disk under ``site_root``."""
    out: list[dict] = []
    for loc in sorted(sitemap_locs):
        if loc == SITE_BASE + "/":
            rel = "index.html"
        elif loc.startswith(SITE_BASE + "/") and loc.endswith(".html"):
            rel = loc[len(SITE_BASE) + 1:]
        else:
            continue
        if not (site_root / rel).is_file():
            out.append(_finding(
                loc, "P4", "sitemap_loc_no_page", 0,
                f"sitemap loc {loc} has no page at {rel} under the site root"))
    return out


def load_sitemap_locs(path: Path) -> tuple[set, str | None]:
    """Parse the sitemap; return (loc set, fail-closed kind | None)."""
    if not path.is_file():
        return set(), "sitemap_missing"
    try:
        tree = ET.parse(path)
    except ET.ParseError:
        return set(), "sitemap_malformed"
    ns_loc = "{http://www.sitemaps.org/schemas/sitemap/0.9}loc"
    locs = {e.text.strip() for e in tree.getroot().iter(ns_loc) if e.text}
    if not locs:
        locs = {e.text.strip() for e in tree.getroot().iter("loc") if e.text}
    return locs, None


def _fail_result(site_root: Path, sitemap_path: Path, kind: str,
                 file: str, detail: str) -> dict:
    finding = _finding(file, "F", kind, 0, detail)
    return {"schema": SCHEMA, "site_root": str(site_root),
            "sitemap": str(sitemap_path), "pages_audited": 0,
            "sitemap_locs": 0, "pages": [], "findings": [finding],
            "counts_by_kind": {kind: 1}, "total_findings": 1,
            "clean": False}


def scan(site_root: Path, sitemap_path: Path) -> dict:
    """Read-only parity scan of ``site_root/**/*.html`` against the
    sitemap at ``sitemap_path``; returns the measurement dict."""
    site_root = Path(site_root)
    sitemap_path = Path(sitemap_path)
    if not site_root.is_dir():
        return _fail_result(site_root, sitemap_path, "site_root_missing",
                            str(site_root),
                            f"site root {site_root} does not exist")
    pages = sorted(site_root.rglob("*.html"))
    rels = [p.relative_to(site_root).as_posix() for p in pages]
    if not pages:
        return _fail_result(site_root, sitemap_path, "no_pages",
                            str(site_root),
                            "no *.html pages under site root")
    locs, err = load_sitemap_locs(sitemap_path)
    if err:
        detail = (f"sitemap {sitemap_path} does not exist" if err == "sitemap_missing"
                  else f"sitemap {sitemap_path} is not parseable XML")
        return _fail_result(site_root, sitemap_path, err, str(sitemap_path),
                            detail)
    findings: list[dict] = []
    for path, rel in zip(pages, rels):
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            findings.append(_finding(rel, "F", "page_unreadable", 0,
                                     f"cannot read page: {exc}"))
            continue
        findings.extend(audit_text(text, rel, site_root, locs))
    findings.extend(audit_sitemap_locs(locs, site_root))
    findings.sort(key=lambda f: (f["file"], f["law"], f["kind"], f["line"],
                                 f["detail"]))
    counts: dict[str, int] = {}
    for f in findings:
        counts[f["kind"]] = counts.get(f["kind"], 0) + 1
    return {"schema": SCHEMA, "site_root": str(site_root),
            "sitemap": str(sitemap_path), "pages_audited": len(pages),
            "sitemap_locs": len(locs), "pages": rels,
            "findings": findings, "counts_by_kind": counts,
            "total_findings": len(findings), "clean": not findings}


def render_md(result: dict) -> str:
    lines = [
        "# OG & Canonical Parity Audit (HTML -> MD)",
        "",
        f"schema: {result['schema']}",
        f"site_root: {result['site_root']}",
        f"sitemap: {result['sitemap']}",
        f"pages_audited: {result['pages_audited']}",
        f"sitemap_locs: {result['sitemap_locs']}",
        f"findings: {result['total_findings']} (clean: {str(result['clean']).lower()})",
        "",
        "## Findings by kind",
        "",
        "| kind | law | count |",
        "|---|---|---|",
    ]
    for kind in sorted(result["counts_by_kind"]):
        law = KIND_LAW.get(kind, "?")
        lines.append(f"| {kind} | {law} | {result['counts_by_kind'][kind]} |")
    lines += ["", "## Findings", ""]
    if result["findings"]:
        lines += ["| file | law | kind | line | detail |",
                  "|---|---|---|---|---|"]
        for f in result["findings"]:
            detail = f["detail"].replace("|", "\\|")
            lines.append(f"| {f['file']} | {f['law']} | {f['kind']} "
                         f"| {f['line']} | {detail} |")
    else:
        lines.append("(no findings)")
    lines += [
        "",
        "## Laws",
        "",
        "- P1 og:title — og:title equals <title> after entity decode + "
        "whitespace collapse (og_title_missing when absent).",
        "- P2 og:description — og:description equals "
        "meta[name=description] (og_description_missing when absent).",
        "- P3 canonical + og:url — canonical is absolute and equals "
        "SITE_BASE + \"/\" + page relpath (index.html -> SITE_BASE + \"/\"); "
        "og:url equals canonical.",
        "- P4 sitemap — every canonical appears among the sitemap <loc> "
        "entries; every sitemap *.html loc and the site-root loc resolve "
        "to a page on disk.",
        "- P5 og:image — absolute URL under SITE_BASE whose path exists on "
        "disk under the site root.",
        "",
        "Parity, not completeness: presence laws live in "
        "check_open_graph_meta.py (W293) and check_seo_meta.py (W253). "
        "Fail-closed: site_root_missing / no_pages / sitemap_missing / "
        "sitemap_malformed / page_unreadable. Exit 0 clean / 2 findings.",
        "",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--site-root", type=Path, default=REPO_ROOT / "site",
                    help="site directory to audit recursively "
                         "(default: <repo>/site)")
    ap.add_argument("--sitemap", type=Path, default=None,
                    help="sitemap XML path (default: <site-root>/sitemap.xml)")
    ap.add_argument("--out", type=Path,
                    default=REPO_ROOT / "reports" / "og-canonical-parity-audit.md",
                    help="Markdown report path")
    ap.add_argument("--json", type=Path, dest="json_out",
                    default=REPO_ROOT / "reports" / "og-canonical-parity-audit.json",
                    help="JSON artifact path")
    args = ap.parse_args(argv)

    site_root: Path = args.site_root
    sitemap_path: Path = (args.sitemap if args.sitemap is not None
                          else site_root / "sitemap.xml")

    result = scan(site_root, sitemap_path)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.json_out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(render_md(result), encoding="utf-8")
    args.json_out.write_text(json.dumps(result, indent=2) + "\n",
                             encoding="utf-8")
    print(f"{SCHEMA}: pages={result['pages_audited']} "
          f"locs={result['sitemap_locs']} "
          f"findings={result['total_findings']} "
          f"clean={str(result['clean']).lower()}")
    return 0 if result["clean"] else 2


if __name__ == "__main__":
    sys.exit(main())