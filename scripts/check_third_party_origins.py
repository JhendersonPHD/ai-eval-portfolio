#!/usr/bin/env python3
"""check_third_party_origins.py — W172 third-party script/font/stylesheet
origin auditor (HTML -> MD/JSON).

Pure-stdlib CLI (html.parser/argparse/json/re/urllib.parse/pathlib; read-only,
offline, deterministic). The portfolio's hygiene claim is that every page is
SELF-HOSTED and ZERO-TRACKING: no CDN script, no Google Fonts, no external
stylesheet, no preconnect to anybody else's origin. This CLI is the enforcement
face of that claim — it lists every off-origin RESOURCE LOAD and fails the
build when one appears.

Scope split (no duplicated ownership):
  * tools/build_csp_policy.py owns AUTHORING a Content-Security-Policy header
    value from a spec; it never reads the site.
  * scripts/check_asset_refs.py (W265) owns LOCAL asset resolution + version
    consistency and explicitly SKIPS external refs.
  * this CLI owns the external axis those two leave open: which origins the
    pages actually load code, fonts or styles from.

Boundary (stated, not implied): only RESOURCE LOADS are judged — ``<script
src>``, ``<link rel=stylesheet|preload|modulepreload|preconnect|dns-prefetch>``,
inline ``@import``/``url()`` inside ``<style>`` and ``style=`` attributes, and
``<script src>`` inside the document. Outbound ``<a href>`` links, ``<img
src>``, ``<iframe>``, ``<video>`` and JSON-LD ``url``/``sameAs`` values are NOT
loads and are never flagged — a page may cite github.com freely.

Self-origin law: a reference is self-hosted when its URL is relative
(no scheme, no leading ``//``) or its host is in ``--allow`` (default
``jonathonhendersonphd.com`` and its ``www.`` form). Everything else is a
third-party origin. Host comparison is lowercased and port-stripped; the
reported origin keeps the port when one is present.

Laws (findings; exit 0 clean / 2 findings / 1 bad --root):
  X1 external_script_src      — <script src> off-origin.
  X2 external_stylesheet_href — <link rel=stylesheet> off-origin, or
                                rel=preload with as=style.
  X3 external_font_href       — <link rel=preload as=font> off-origin.
  X4 external_css_url         — @import / url() inside <style> or a style=
                                attribute pointing off-origin.
  X5 external_preconnect      — <link rel=preconnect|dns-prefetch|
                                modulepreload> off-origin.
  C1 csp_meta_missing         — ADVISORY, never affects rc: no <meta
                                http-equiv="Content-Security-Policy">. A
                                self-hosted site with no policy is one
                                injected tag away from loading anything, but
                                adding one is a header/markup decision, so the
                                CLI reports it per page under `advisories`
                                instead of failing the build (house precedent:
                                D1 decorative_undeclared in W169).

Schema: l3-portfolio/third-party-origins/v1
CLI:    --root DIR (default: repo root of this file's parents[1] / "site")
        --allow HOST   repeatable; add a self-origin host
        --md PATH      write the MD report
        --json PATH    write the JSON audit
        --quiet        suppress stdout summary
Importable: audit_html, audit_page, audit, render_md, main.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

SCHEMA = "l3-portfolio/third-party-origins/v1"
DEFAULT_ALLOW = ("jonathonhendersonphd.com", "www.jonathonhendersonphd.com")

LAWS = (
    "X1 external_script_src",
    "X2 external_stylesheet_href",
    "X3 external_font_href",
    "X4 external_css_url",
    "X5 external_preconnect",
)
ADVISORIES = ("C1 csp_meta_missing",)

CSS_URL_RE = re.compile(r"""url\(\s*(?P<q>["']?)(?P<u>[^)"']+)(?P=q)\s*\)""", re.I)
CSS_IMPORT_RE = re.compile(r"""@import\s+(?:url\()?\s*["']?(?P<u>[^"')\s;]+)""", re.I)
HTML_TAG_RE = re.compile(r"<html\b", re.I)


class _Parser(HTMLParser):
    """Collect resource-load candidates + the CSP meta flag."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.loads: list[dict] = []
        self.css_chunks: list[str] = []
        self.csp_meta = False
        self._in_style = False

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        a = {k.lower(): (v or "") for k, v in attrs}
        line, _ = self.getpos()
        if tag == "style":
            self._in_style = True
        if tag == "meta" and a.get("http-equiv", "").strip().lower() == \
                "content-security-policy":
            self.csp_meta = True
        if tag == "script" and a.get("src"):
            self.loads.append({"law": "X1", "url": a["src"], "line": line,
                               "via": "<script src>"})
        elif tag == "link":
            rel = a.get("rel", "").lower().split()
            href = a.get("href", "")
            as_ = a.get("as", "").strip().lower()
            if not href:
                pass
            elif "stylesheet" in rel or ("preload" in rel and as_ == "style"):
                self.loads.append({"law": "X2", "url": href, "line": line,
                                   "via": f"<link rel={' '.join(rel)}>"})
            elif "preload" in rel and as_ == "font":
                self.loads.append({"law": "X3", "url": href, "line": line,
                                   "via": "<link rel=preload as=font>"})
            elif {"preconnect", "dns-prefetch", "modulepreload"} & set(rel):
                self.loads.append({"law": "X5", "url": href, "line": line,
                                   "via": f"<link rel={' '.join(rel)}>"})
        if a.get("style"):
            self.css_chunks.append(a["style"])

    def handle_data(self, data):
        if self._in_style:
            self.css_chunks.append(data)

    def handle_endtag(self, tag):
        if tag.lower() == "style":
            self._in_style = False


def _origin(url: str, allow: set[str]) -> str | None:
    """Third-party origin for ``url``, or None when relative/self-origin."""
    u = url.strip()
    if not u or u.startswith(("#", "data:", "mailto:", "tel:", "javascript:")):
        return None
    if u.startswith("//"):
        parts = urlsplit("https:" + u)
    elif re.match(r"[a-z][a-z0-9+.\-]*:", u, re.I):
        parts = urlsplit(u)
    else:
        return None  # relative -> self-hosted
    host = (parts.hostname or "").lower()
    if not host or host in allow:
        return None
    return f"{host}:{parts.port}" if parts.port else host


def audit_html(src: str, page: str, allow: set[str] | None = None) -> dict:
    """Findings for one page source. ``skipped`` True for non-documents."""
    allow = set(DEFAULT_ALLOW) if allow is None else set(allow)
    if not HTML_TAG_RE.search(src):
        return {"page": page, "skipped": True, "findings": [], "origins": [],
                "advisories": [], "csp_meta": False}
    p = _Parser()
    p.feed(src)
    p.close()

    findings: list[str] = []
    origins: list[str] = []
    for load in p.loads:
        origin = _origin(load["url"], allow)
        if origin is None:
            continue
        law = next(l for l in LAWS if l.startswith(load["law"]))
        origins.append(origin)
        findings.append(f"{law}: origin={origin} via {load['via']} "
                        f"line {load['line']} url={load['url']}")
    for chunk in p.css_chunks:
        for m in list(CSS_IMPORT_RE.finditer(chunk)) + list(CSS_URL_RE.finditer(chunk)):
            url = m.group("u")
            origin = _origin(url, allow)
            if origin is None:
                continue
            origins.append(origin)
            findings.append(f"X4 external_css_url: origin={origin} "
                            f"via css url={url}")
    advisories = [] if p.csp_meta else ["C1 csp_meta_missing"]
    return {
        "page": page,
        "skipped": False,
        "findings": sorted(findings),
        "origins": sorted(set(origins)),
        "advisories": advisories,
        "csp_meta": p.csp_meta,
    }


def audit_page(path: Path, allow: set[str] | None = None) -> dict:
    return audit_html(path.read_text(encoding="utf-8"), path.name, allow)


def audit(root: Path, allow: set[str] | None = None) -> dict:
    pages = [audit_page(p, allow) for p in sorted(root.glob("*.html"))]
    findings = [{"page": p["page"], "finding": f}
                for p in pages if not p["skipped"] for f in p["findings"]]
    findings.sort(key=lambda r: (r["page"], r["finding"]))
    by_law: dict[str, int] = {}
    for row in findings:
        law = row["finding"].split()[0]
        by_law[law] = by_law.get(law, 0) + 1
    advisories = [{"page": p["page"], "advisory": a}
                  for p in pages if not p["skipped"] for a in p["advisories"]]
    advisories.sort(key=lambda r: (r["page"], r["advisory"]))
    origins: dict[str, list[str]] = {}
    for p in pages:
        for o in p["origins"]:
            origins.setdefault(o, []).append(p["page"])
    return {
        "schema": SCHEMA,
        "root": str(root),
        "allowed": sorted(DEFAULT_ALLOW if allow is None else allow),
        "pages": pages,
        "scanned": sum(1 for p in pages if not p["skipped"]),
        "skipped": [p["page"] for p in pages if p["skipped"]],
        "findings": findings,
        "by_law": by_law,
        "advisories": advisories,
        "origins": {o: sorted(v) for o, v in sorted(origins.items())},
    }


def render_md(result: dict) -> str:
    lines = [
        "# Third-party script / font / stylesheet origin audit",
        "",
        f"Schema: `{result['schema']}`",
        f"Root: `{result['root']}`",
        f"Self-origin allowlist: {', '.join('`' + h + '`' for h in result['allowed'])}",
        f"Pages scanned: {result['scanned']} | skipped fragments: "
        f"{len(result['skipped'])} | findings: {len(result['findings'])}",
        "",
        "Boundary: resource loads only (script src, link stylesheet/preload/"
        "preconnect, inline CSS url()/@import). Outbound `<a href>`, `<img>`, "
        "`<iframe>`, `<video>` and JSON-LD URLs are not loads and are never "
        "flagged.",
        "",
        "## Laws",
        "",
    ]
    lines += [f"- {law}" for law in LAWS]
    lines += ["", "## Third-party origins", ""]
    if result["origins"]:
        lines += ["| origin | pages |", "|---|---|"]
        lines += [f"| {o} | {len(v)} |" for o, v in result["origins"].items()]
    else:
        lines.append("None: every resource load is relative or self-origin.")
    lines += ["", "## Findings by law", ""]
    lines += ([f"- {k}: {v}" for k, v in sorted(result["by_law"].items())]
              or ["- none"])
    lines += ["", "## Advisories (do not affect rc)", ""]
    lines += [f"- {a} (advisory): {len(result['advisories'])} pages"
              for a in ADVISORIES]
    lines += ["", "## Findings", ""]
    if result["findings"]:
        lines += ["| page | finding |", "|---|---|"]
        lines += [f"| {r['page']} | {r['finding']} |" for r in result["findings"]]
    else:
        lines.append("Clean: no off-origin script, font or stylesheet load.")
    if result["skipped"]:
        lines += ["", "## Skipped (no `<html>` tag)", ""]
        lines += [f"- {p}" for p in result["skipped"]]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=Path,
                    default=Path(__file__).resolve().parents[1] / "site")
    ap.add_argument("--allow", action="append", default=[],
                    help="additional self-origin host (repeatable)")
    ap.add_argument("--md", type=Path)
    ap.add_argument("--json", dest="json_path", type=Path)
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    if not args.root.is_dir():
        print(f"error: root not a directory: {args.root}", file=sys.stderr)
        return 1
    allow = set(DEFAULT_ALLOW) | {h.lower() for h in args.allow}
    result = audit(args.root, allow)
    if args.md:
        args.md.write_text(render_md(result), encoding="utf-8")
    if args.json_path:
        args.json_path.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n",
                                  encoding="utf-8")
    if not args.quiet:
        print(f"pages={result['scanned']} skipped={len(result['skipped'])} "
              f"origins={len(result['origins'])} findings={len(result['findings'])} "
              f"advisories={len(result['advisories'])}")
        for row in result["findings"]:
            print(f"{row['page']}: {row['finding']}")
    return 2 if result["findings"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
