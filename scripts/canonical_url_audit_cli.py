#!/usr/bin/env python3
"""canonical_url_audit_cli.py — rel=canonical INTEGRITY audit (HTML -> Markdown).

Wave 264 (mm4_ci_portfolio; PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22.md: the
Deep Dive / explainer pages are being re-authored one by one, and each rewrite
is a chance to drop or fork a canonical. A forked canonical splits the ranking
signal of the page the video links to, so the re-author pass needs a per-page
canonical table, not just a violation list).

SCOPE / DIVERGENCE (overlap is real and partial, stated so no law is
double-owned):
  * ``scripts/check_seo_meta.py`` (W253) R1 owns canonical PRESENCE, the
    ``https://jonathonhendersonphd.com`` host prefix, and own-path equality —
    for ``site/`` only, as one line of a 4-rule metadata verifier. It has NO
    cross-page view, so it cannot see two pages claiming one canonical, and it
    never checks that the canonical TARGET exists.
  * ``tools/check_canonical_hreflang.py`` (W368) C1-C3 own presence / https /
    multiple-tags over an explicit file list, plus trailing-slash consistency
    and hreflang symmetry. C1-C3 are per-page; it has no collision law and no
    target-resolution law.
  * ``tools/canonical_host_lint.py`` (W194) lints a JSONL crawl trace, not HTML.
  * ``scripts/check_og_canonical_parity.py`` (W327) owns og:url <-> canonical
    agreement, not canonical integrity.
  THIS CLI owns: K4 cross-page canonical COLLISION (the one law no existing
  tool has — two pages declaring the same canonical silently de-index one of
  them), K6 canonical target resolution against the audited corpus, K7
  query/fragment contamination, and a normalised canonical CENSUS with a
  per-page table. It re-states K1/K2/K3/K5 only because K4/K6 are meaningless
  without them; it applies NO og/hreflang/title/description analysis.

GUIDANCE (cited, not invented): Google Search Central — "Specify a canonical
with rel=canonical": use absolute URLs (not relative), one canonical per page,
and the canonical should point at the page you want indexed; canonicalisation
is Google's process of picking "the most representative URL of a piece of
content" (developers.google.com/search/docs/crawling-indexing/consolidate-duplicate-urls
and .../canonicalization). Relative hrefs are legal HTML but Google recommends
absolute, so K2 treats relative/protocol-relative hrefs as a finding.

LAWS
----
K1 canonical_missing        no ``<link rel=canonical>`` tag at all.
K2 canonical_not_https      href is not an ``https://`` absolute URL
                            (http://, protocol-relative ``//host``, or a
                            relative path).
K3 canonical_multiple       >=2 canonical tags in one page (Google honours
                            the first, the rest are noise).
K4 canonical_collision      >=2 DIFFERENT pages declare the SAME normalised
                            canonical — the killer: one of them is
                            effectively de-indexed. rc-affecting.
K5 canonical_path_mismatch  canonical path != the page's own path relative to
                            its root (``index.html`` -> ``/``). Advisory: a
                            deliberate cross-page canonical is legitimate, so
                            this is reported, never auto-fixed.
K6 canonical_target_missing the canonical's path resolves to no file inside
                            the audited corpus. Advisory.
K7 canonical_query_or_fragment  href carries ``?query`` or ``#fragment``
                            (both are stripped by canonicalisation, so the tag
                            is at best redundant and at worst points nowhere).
                            Advisory.
Exit: 0 clean · 1 findings · 2 InputLaw (--repo/--root not a dir, explicit
--page not a file, zero pages selected, --base not https).
Comments are stripped before tag matching; ``rel`` matching is
case-insensitive and token-based (rel="canonical alternate" still counts, per
the HTML spec's space-separated rel list). No network, no browser, no
third-party parser; read-only except --md-out/--json-out. Normalisation is
scheme+host lowercased, default port dropped, path percent-encoding left as
authored (canonical URLs are compared as authored, not re-encoded); output is
sorted with zero clock, so two runs are byte-identical.

Usage::

    python3 scripts/canonical_url_audit_cli.py
    python3 scripts/canonical_url_audit_cli.py --root site --root ops/qa
    python3 scripts/canonical_url_audit_cli.py --page site/index.html
    python3 scripts/canonical_url_audit_cli.py --base https://example.com/ --md-out r.md
"""
from __future__ import annotations

import argparse
import html as html_mod
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlsplit

REPO = Path(__file__).resolve().parent.parent

OUT_SCHEMA = "l3-portfolio/canonical-url-audit/v1"
DEFAULT_ROOT = "site"
DEFAULT_BASE = "https://jonathonhendersonphd.com/"

_COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
_LINK_RE = re.compile(r"<link\b[^>]*>", re.I)
_ATTR_RE = re.compile(
    r"""([A-Za-z_:][-A-Za-z0-9_:.]*)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))""")
_WS_RE = re.compile(r"\s+")


def _rel(p: Path, base: Path) -> str:
    try:
        return p.resolve().relative_to(base.resolve()).as_posix()
    except ValueError:
        return p.as_posix()


def _attrs(tag: str) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for m in _ATTR_RE.finditer(tag):
        key = m.group(1).lower()
        val = m.group(2) if m.group(2) is not None else (
            m.group(3) if m.group(3) is not None else (m.group(4) or ""))
        out.setdefault(key, val)
    return out


def extract_canonicals(text: str) -> List[Optional[str]]:
    """href of every ``<link rel=... canonical ...>`` (comments stripped).

    ``None`` = tag present with no href. ``rel`` is a space-separated token
    list per the HTML spec, so ``rel="canonical alternate"`` matches."""
    out: List[Optional[str]] = []
    for tag in _LINK_RE.findall(_COMMENT_RE.sub("", text)):
        attrs = _attrs(tag)
        rel = _WS_RE.sub(" ", attrs.get("rel", "")).strip().lower()
        if "canonical" in rel.split():
            href = attrs.get("href")
            out.append(_WS_RE.sub(" ", html_mod.unescape(href)).strip()
                       if href is not None else None)
    return out


def normalise_url(raw: str) -> str:
    """scheme+host lowercased, default port dropped, path/query/fragment as
    authored. Empty string stays empty."""
    if not raw:
        return ""
    parts = urlsplit(raw)
    if not parts.scheme and not parts.netloc:
        return raw
    scheme = parts.scheme.lower()
    host = parts.netloc.lower()
    if (scheme == "https" and host.endswith(":443")) or \
       (scheme == "http" and host.endswith(":80")):
        host = host.rsplit(":", 1)[0]
    return "%s://%s%s%s" % (scheme, host, parts.path,
                            ("?" + parts.query) if parts.query else "")


def expected_canonical(page: Path, root: Path, base: str) -> Optional[str]:
    """``base`` + the page's relpath under its root.

    Every ``index.html`` maps to its DIRECTORY URL — ``site/index.html`` ->
    ``base`` and ``site/dir/index.html`` -> ``base + "dir/"`` — which is the
    URL a static host serves that file at."""
    try:
        rel = page.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return None
    if rel == "index.html":
        return base
    if rel.endswith("/index.html"):
        return base + rel[: -len("index.html")]
    return base + rel


def canonical_path(raw: str) -> Optional[str]:
    """Path component of an absolute URL, or None when not absolute."""
    parts = urlsplit(raw)
    if not parts.scheme or not parts.netloc:
        return None
    return parts.path or "/"


def audit_page(path: Path, repo: Path, root: Optional[Path], base: str
               ) -> Dict[str, Any]:
    tags = extract_canonicals(path.read_text(encoding="utf-8", errors="replace"))
    rel = _rel(path, repo)
    findings: List[Dict[str, str]] = []
    if not tags:
        findings.append({"rule": "K1", "kind": "canonical_missing", "page": rel,
                         "detail": "no <link rel=canonical> tag"})
        return {"page": rel, "canonical": None, "normalised": None,
                "tags": 0, "findings": findings}
    raw = tags[0] or ""
    norm = normalise_url(raw)
    if len(tags) > 1:
        findings.append({"rule": "K3", "kind": "canonical_multiple",
                         "page": rel,
                         "detail": "%d canonical tags in one page" % len(tags)})
    if not raw:
        findings.append({"rule": "K2", "kind": "canonical_not_https",
                         "page": rel, "detail": "canonical href is empty"})
    elif not raw.lower().startswith("https://"):
        findings.append({"rule": "K2", "kind": "canonical_not_https",
                         "page": rel,
                         "detail": "not an absolute https:// URL: %r" % raw[:80]})
    else:
        parts = urlsplit(raw)
        if parts.query or parts.fragment:
            findings.append({"rule": "K7",
                             "kind": "canonical_query_or_fragment",
                             "page": rel,
                             "detail": "href carries query/fragment: %r"
                                       % raw[:80]})
    if root is not None and raw:
        exp = expected_canonical(path, root, base)
        if exp is not None and norm != normalise_url(exp):
            findings.append({"rule": "K5", "kind": "canonical_path_mismatch",
                             "page": rel,
                             "detail": "canonical %r != own path %r"
                                       % (norm[:90], exp[-70:])})
    return {"page": rel, "canonical": raw, "normalised": norm,
            "tags": len(tags), "findings": findings}


def select_pages(roots: List[str], pages: List[str], repo: Path
                 ) -> Tuple[List[Path], Dict[str, Path], List[str]]:
    """(sorted pages, page->root map, root labels). Raises ValueError."""
    picked: List[Path] = []
    seen: set = set()
    owner: Dict[str, Path] = {}
    labels: List[str] = []
    for s in pages:
        p = Path(s)
        p = p if p.is_absolute() else (repo / p)
        if not p.is_file():
            raise ValueError("explicit --page is not a file: %s" % _rel(p, repo))
        key = p.resolve().as_posix()
        if key not in seen:
            seen.add(key)
            picked.append(p)
    for s in roots:
        root = Path(s)
        root = root if root.is_absolute() else (repo / root)
        if not root.is_dir():
            raise ValueError("--root is not a directory: %s" % _rel(root, repo))
        labels.append(_rel(root, repo))
        for f in sorted(root.rglob("*.html")):
            if not f.is_file():
                continue
            key = f.resolve().as_posix()
            if key not in seen:
                seen.add(key)
                picked.append(f)
            owner.setdefault(key, root)
    picked.sort(key=lambda p: _rel(p, repo))
    return picked, owner, labels


def collision_findings(rows: List[Dict[str, Any]]) -> List[Dict[str, str]]:
    """K4 — one canonical claimed by >=2 distinct pages."""
    by: Dict[str, List[str]] = {}
    for r in rows:
        if r["normalised"]:
            by.setdefault(r["normalised"], []).append(r["page"])
    out: List[Dict[str, str]] = []
    for canon in sorted(by):
        pages = sorted(by[canon])
        if len(pages) > 1:
            for pg in pages:
                out.append({"rule": "K4", "kind": "canonical_collision",
                            "page": pg,
                            "detail": "%d pages claim %s: %s"
                                      % (len(pages), canon[:90],
                                         ", ".join(pages[:4]))})
    return out


def target_findings(rows: List[Dict[str, Any]], roots: List[Path],
                    repo: Path) -> List[Dict[str, str]]:
    """K6 — canonical path resolves to no audited file (roots only)."""
    known: set = set()
    for r in rows:
        known.add(r["page"])
    out: List[Dict[str, str]] = []
    for row in rows:
        raw = row["canonical"]
        if not raw or not raw.lower().startswith("https://"):
            continue
        path = canonical_path(raw)
        if path is None:
            continue
        if path == "/" or path.endswith("/"):
            cand = ["index.html"]
        else:
            cand = [path.lstrip("/"), path.lstrip("/") + "/index.html"]
        hit = False
        for root in roots:
            for c in cand:
                if _rel(root / c, repo) in known:
                    hit = True
                    break
            if hit:
                break
        if not hit:
            out.append({"rule": "K6", "kind": "canonical_target_missing",
                        "page": row["page"],
                        "detail": "no audited file at %s" % path[:90]})
    return out


def render_md(payload: Dict[str, Any]) -> str:
    c = payload["census"]
    out = ["# Canonical URL audit", ""]
    out.append("- roots: %s | pages: %d | findings: %d"
               % (", ".join(payload["roots"]) or "(explicit pages)",
                  c["pages"], c["findings"]))
    out.append("- base: `%s` | distinct canonicals: %d | collisions: %d"
               % (payload["base"], c["distinct_canonicals"], c["collisions"]))
    out.append("")
    out.append("## Pages")
    out.append("")
    out.append("| page | canonical | tags | findings |")
    out.append("| --- | --- | ---: | --- |")
    for p in payload["pages"]:
        canon = p["canonical"] or "—"
        out.append("| %s | %s | %d | %s |" % (
            p["page"].replace("|", "\\|"),
            canon.replace("|", "\\|")[:110], p["tags"],
            ", ".join(sorted({f["kind"] for f in p["findings"]})) or "—"))
    out.append("")
    if payload["findings"]:
        out.append("## Findings")
        out.append("")
        for f in payload["findings"]:
            out.append("- `%s` [%s] %s — %s"
                       % (f["rule"], f["kind"], f["page"], f["detail"]))
        out.append("")
    return "\n".join(out) + "\n"


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", default=str(REPO))
    ap.add_argument("--root", action="append", dest="roots", default=[],
                    help="directory to sweep for *.html (repeatable; "
                         "default: site)")
    ap.add_argument("--page", action="append", dest="pages", default=[],
                    help="explicit HTML file (repeatable)")
    ap.add_argument("--base", default=DEFAULT_BASE,
                    help="site base URL used for the K5 own-path law")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--md-out")
    ap.add_argument("--json-out")
    args = ap.parse_args(argv)
    repo = Path(args.repo)
    if not repo.is_dir():
        print("INPUT-LAW: repo root is not a directory: %s" % repo,
              file=sys.stderr)
        return 2
    base = args.base if args.base.endswith("/") else args.base + "/"
    if not base.lower().startswith("https://"):
        print("INPUT-LAW: --base must be an https:// URL: %s" % args.base,
              file=sys.stderr)
        return 2
    roots = args.roots or ([] if args.pages else [DEFAULT_ROOT])
    try:
        files, owner, labels = select_pages(roots, args.pages, repo)
    except ValueError as exc:
        print("INPUT-LAW: %s" % exc, file=sys.stderr)
        return 2
    if not files:
        print("INPUT-LAW: zero HTML pages selected (roots=%s pages=%s)"
              % (roots, args.pages), file=sys.stderr)
        return 2
    root_paths = [(repo / s) if not Path(s).is_absolute() else Path(s)
                  for s in roots]
    rows = [audit_page(p, repo, owner.get(p.resolve().as_posix()), base)
            for p in files]
    rows.sort(key=lambda r: r["page"])
    findings: List[Dict[str, str]] = []
    for r in rows:
        findings.extend(r["findings"])
    coll = collision_findings(rows)
    targ = target_findings(rows, root_paths, repo)
    findings.extend(coll)
    findings.extend(targ)
    by_page: Dict[str, List[Dict[str, str]]] = {}
    for f in coll + targ:
        by_page.setdefault(f["page"], []).append(f)
    for r in rows:
        r["findings"].extend(by_page.get(r["page"], []))
    findings.sort(key=lambda f: (f["rule"], f["page"], f["detail"]))
    distinct = {r["normalised"] for r in rows if r["normalised"]}
    payload = {
        "schema": OUT_SCHEMA,
        "base": base,
        "roots": labels,
        "census": {
            "pages": len(rows),
            "with_canonical": sum(1 for r in rows if r["canonical"] is not None),
            "distinct_canonicals": len(distinct),
            "collisions": len({f["detail"].split(" claim ")[0]
                               for f in coll}),
            "findings": len(findings),
        },
        "pages": rows,
        "findings": findings,
    }
    md = render_md(payload)
    if args.md_out:
        Path(args.md_out).write_text(md, encoding="utf-8")
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(payload, indent=1, sort_keys=True) + "\n",
            encoding="utf-8")
    if args.json:
        print(json.dumps(payload, indent=1, sort_keys=True))
    else:
        sys.stdout.write(md)
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
