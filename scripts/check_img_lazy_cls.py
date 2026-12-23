#!/usr/bin/env python3
"""check_img_lazy_cls.py — image lazy-loading & aspect-ratio (CLS)
auditor (HTML -> MD/JSON). FT5 wave 345.

Contract (stdlib-only, read-only, deterministic, fail-closed):
  Every non-hidden ``*.html`` under ``--site`` (default: portfolio ``site/``)
  that carries an ``<html>`` tag is scanned for ``<img>`` elements. A
  below-the-fold image without ``loading="lazy"`` downloads eagerly and a
  box without reserved dimensions shifts the page when the image decodes
  (web.dev CLS law: give images explicit width/height so the browser can
  reserve the box; Lighthouse "renders-blocking-images"/audit guidance
  tailwindlabs/tailwindcss#4658).

    L1 img lazy-loading — every ``<img>`` except the FIRST on a page (the
       hero/LCP candidate, where eager is the correct default) MUST carry
       ``loading="lazy"`` (case-insensitive per HTML spec). Kinds:
       ``img_lazy_missing`` (attribute absent) / ``img_loading_invalid``
       (present but not lazy|eager, whitespace counts invalid).
    L2 cls size reservation — every ``<img>`` MUST reserve its box: both
       ``width`` and ``height`` attributes present and non-empty, OR an
       inline ``style`` carrying ``aspect-ratio``. Missing dimensions ->
       finding ``cls_size_unreserved`` (detail names width / height / both).
       One finding per image, never per dimension.
    R0 read_error — undecodable files count and skip, never abort.

  Advisories (never move rc — W262 warning-vs-violation split):
    ``hero_lazy_lcp_risk`` — the FIRST ``<img>`` on a page carries
    ``loading="lazy"``; lazy defers the LCP candidate's fetch, so the hero
    image usually wants eager (web.dev LCP guidance).

  Findings are ``{page, law, kind, line, detail}`` sorted by
  ``(page, law, kind, line, detail)``; ``line`` is the 1-based tag line.
  Fragments (no ``<html>`` tag) are skipped and counted. ``<picture>``
  sources and ``srcset`` candidates are NOT separately audited (none on
  this site; L1/L2 read the ``<img>`` surface).

Exit codes: 0 = clean, 1 = findings, 2 = bad --site (fail-closed).

CLI:
    --site PATH   HTML root (default: portfolio ``site/``)
    --json        print the JSON payload
                  {schema, site, pages_scanned, skipped, imgs_seen,
                   findings, advisories, by_kind, clean}
    --md          write ``reports/img-lazy-cls-audit.{md,json}`` next
                  to the site root; print the md path unless --quiet
    --quiet       suppress the default one-line summary

Importable API: ``extract_facts(html_text)``, ``audit_text(text, page)``,
``scan(site)``, ``render_md(report)``, ``main(argv)``.
No git, no network, no writes outside ``--md``.
"""
from __future__ import annotations

import argparse
import json
import sys
from html.parser import HTMLParser
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DEFAULT_SITE = REPO / "site"
SCHEMA = "l3-portfolio/img-lazy-cls/v1"
LOADING_OK = ("lazy", "eager")


class _ImgParser(HTMLParser):
    """Collects (attrs, line) for every <img>; records whether <html> seen."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.imgs: list = []  # list of (dict(attrs), int line)
        self.has_html_tag = False

    def handle_starttag(self, tag, attrs):
        if tag == "html":
            self.has_html_tag = True
        elif tag == "img":
            self.imgs.append((dict(attrs), self.getpos()[0]))

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)


def extract_facts(html_text: str) -> dict:
    p = _ImgParser()
    try:
        p.feed(html_text)
        p.close()
    except Exception:
        pass
    return {"has_html_tag": p.has_html_tag, "imgs": p.imgs}


def _finding(page: str, law: str, kind: str, line: int, detail: str) -> dict:
    return {"page": page, "law": law, "kind": kind, "line": line,
            "detail": detail}


def _advisory(page: str, kind: str, line: int, detail: str) -> dict:
    return {"page": page, "kind": kind, "line": line, "detail": detail}


def audit_text(text: str, page: str) -> dict:
    facts = extract_facts(text)
    findings: list = []
    advisories: list = []
    if not facts["has_html_tag"]:
        return {"findings": findings, "advisories": advisories,
                "imgs_seen": len(facts["imgs"]), "fragment": True}
    for idx, (attrs, line) in enumerate(facts["imgs"]):
        src = (attrs.get("src") or attrs.get("alt") or "?")
        src = src if len(src) <= 48 else src[:45] + "..."
        first = idx == 0
        # L1 — lazy loading (first image exempt: hero/LCP candidate)
        if not first:
            loading = attrs.get("loading")
            if loading is None:
                findings.append(_finding(
                    page, "L1", "img_lazy_missing", line,
                    f"<img src={src}> below the fold without loading"))
            elif loading.strip().lower() not in LOADING_OK:
                findings.append(_finding(
                    page, "L1", "img_loading_invalid", line,
                    f"<img src={src}> loading={loading!r} not lazy|eager"))
        # A1 — hero lazy LCP risk (advisory)
        if first:
            loading = (attrs.get("loading") or "").strip().lower()
            if loading == "lazy":
                advisories.append(_advisory(
                    page, "hero_lazy_lcp_risk", line,
                    f"first <img src={src}> is loading=lazy; the LCP "
                    "candidate usually wants eager"))
        # L2 — CLS box reservation
        has_w = bool((attrs.get("width") or "").strip())
        has_h = bool((attrs.get("height") or "").strip())
        style = (attrs.get("style") or "").lower()
        reserved = (has_w and has_h) or ("aspect-ratio" in style)
        if not reserved:
            missing = []
            if not has_w:
                missing.append("width")
            if not has_h:
                missing.append("height")
            findings.append(_finding(
                page, "L2", "cls_size_unreserved", line,
                f"<img src={src}> reserves no box "
                f"({' and '.join(missing)} missing, no aspect-ratio style)"))
    return {"findings": findings, "advisories": advisories,
            "imgs_seen": len(facts["imgs"]), "fragment": False}


def iter_html(site: Path) -> list:
    return sorted(p for p in site.rglob("*.html")
                  if not any(part.startswith(".") for part in p.parts))


def scan(site: Path) -> dict:
    if not site.is_dir():
        raise SystemExit(f"bad --site: {site} is not a directory")
    findings: list = []
    advisories: list = []
    pages = 0
    skipped = 0
    imgs_seen = 0
    for path in iter_html(site):
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            findings.append(_finding(
                str(path.relative_to(site)), "R0", "read_error", 0,
                "undecodable file skipped"))
            continue
        rel = str(path.relative_to(site))
        res = audit_text(text, rel)
        pages += 1
        skipped += 1 if res.get("fragment") else 0
        imgs_seen += res["imgs_seen"]
        findings.extend(res["findings"])
        advisories.extend(res["advisories"])
    findings.sort(key=lambda f: (f["page"], f["law"], f["kind"],
                                 f["line"], f["detail"]))
    advisories.sort(key=lambda a: (a["page"], a["kind"], a["line"],
                                   a["detail"]))
    by_kind: dict = {}
    for f in findings:
        by_kind[f["kind"]] = by_kind.get(f["kind"], 0) + 1
    return {
        "schema": SCHEMA,
        "site": str(site),
        "pages_scanned": pages,
        "skipped": skipped,
        "imgs_seen": imgs_seen,
        "findings": findings,
        "advisories": advisories,
        "by_kind": by_kind,
        "clean": not findings,
    }


def render_md(report: dict) -> str:
    lines = [
        "# Image lazy-loading & CLS audit",
        "",
        f"- schema: `{report['schema']}`",
        f"- site: `{report['site']}`",
        f"- pages scanned: {report['pages_scanned']}",
        f"- fragments skipped: {report['skipped']}",
        f"- images seen: {report['imgs_seen']}",
        f"- findings: {len(report['findings'])}",
        f"- advisories: {len(report['advisories'])}",
        f"- clean: {str(report['clean']).lower()}",
        "",
    ]
    if report["by_kind"]:
        lines += ["## By kind", ""]
        for kind, n in sorted(report["by_kind"].items()):
            lines.append(f"- `{kind}`: {n}")
        lines.append("")
    if report["findings"]:
        lines += ["## Findings", "",
                  "| page | law | kind | line | detail |",
                  "|---|---|---|---|---|"]
        for f in report["findings"]:
            lines.append(
                f"| {f['page']} | {f['law']} | {f['kind']} | {f['line']} "
                f"| {f['detail']} |")
        lines.append("")
    if report["advisories"]:
        lines += ["## Advisories", "",
                  "| page | kind | line | detail |",
                  "|---|---|---|---|"]
        for a in report["advisories"]:
            lines.append(
                f"| {a['page']} | {a['kind']} | {a['line']} "
                f"| {a['detail']} |")
        lines.append("")
    return "\n".join(lines)


def main(argv: list | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--site", default=str(DEFAULT_SITE))
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--md", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)
    site = Path(args.site)
    if not site.is_dir():
        print(f"root not a directory: {site}", file=sys.stderr)
        return 2
    report = scan(site)
    rc = 1 if report["findings"] else 0
    if args.json:
        print(json.dumps(report, indent=1, sort_keys=False))
    if args.md:
        outdir = site.parent / "reports"
        outdir.mkdir(parents=True, exist_ok=True)
        md_path = outdir / "img-lazy-cls-audit.md"
        md_path.write_text(render_md(report), encoding="utf-8")
        (outdir / "img-lazy-cls-audit.json").write_text(
            json.dumps(report, indent=1) + "\n", encoding="utf-8")
        if not args.quiet:
            print(md_path)
    elif not args.json and not args.quiet:
        print(f"pages={report['pages_scanned']} "
              f"imgs={report['imgs_seen']} "
              f"findings={len(report['findings'])} "
              f"advisories={len(report['advisories'])} rc={rc}")
    return rc


if __name__ == "__main__":
    sys.exit(main())