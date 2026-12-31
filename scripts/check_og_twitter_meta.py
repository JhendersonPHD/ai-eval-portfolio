#!/usr/bin/env python3
"""check_og_twitter_meta.py — Open Graph & Twitter card meta completeness
auditor (HTML -> MD/JSON). FT5 wave 343.

Contract (stdlib-only, read-only, deterministic, fail-closed):
  Every non-hidden ``*.html`` under ``--site`` (default: portfolio ``site/``)
  that carries an ``<html>`` tag MUST declare complete share surfaces:

    M1 og completeness — ``og:title``, ``og:description``, ``og:image`` each
       present and non-empty (kinds ``og_<surface>_missing`` /
       ``og_<surface>_empty``; a whitespace-only value counts EMPTY, not
       missing — W293 law).
    M2 twitter card — ``twitter:card`` present, non-empty, and a valid value
       (``summary`` / ``summary_large_image`` / ``app`` / ``player``;
       case-insensitive).
    M3 card image — X pulls the card image from ``twitter:image`` with an
       ``og:image`` fallback (moda.app 2026 X-card guide: card image comes
       from twitter:image or og:image; recommended 1200x675, min 300x157,
       max 4096x4096, <5MB). A page with NEITHER surface carrying a value
       cannot render a card image at all -> finding
       ``twitter_image_unresolvable``.
    M4 canonical — ``<link rel=canonical href>`` present, non-empty, and
       absolute (``scheme://`` present) so crawlers never resolve a
       page-relative canonical (W293 law). Either attribute order parses.

  Advisories (never move rc — W262 warning-vs-violation split):
    ``twitter_title_fallback`` / ``twitter_description_fallback`` /
    ``twitter_image_fallback`` — a ``twitter:*`` surface is absent while
    its ``og:*`` counterpart carries a value (X falls back to the OG tag,
    so the card still renders).
    ``og_image_relative`` — ``og:image`` lacks a scheme (spec-legal, but
    crawlers prefer absolute URLs).

  Findings are ``{page, law, kind, line, detail}`` sorted by
  ``(page, law, kind, line, detail)``; ``line`` is the 1-based tag line,
  0 when the surface is absent. Fragments (no ``<html>`` tag) are skipped
  and counted. ``read_error`` findings (law ``R0``) never abort the scan.

Exit codes: 0 = clean, 1 = findings, 2 = bad --site (fail-closed).

CLI:
    --site PATH   HTML root (default: portfolio ``site/``)
    --json        print the JSON payload
                  {schema, site, pages_scanned, skipped, findings,
                   advisories, by_kind, clean}
    --md          write ``reports/og-twitter-meta-audit.{md,json}`` next
                  to the site root; print the md path unless --quiet
    --quiet       suppress the default one-line summary

Importable API: ``extract_facts(html_text)``, ``audit_text(text, page)``,
``scan(site)``, ``render_md(report)``, ``main(argv)``.
No git, no network, no writes outside ``--md``.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

SCHEMA = "l3-portfolio/og-twitter-meta/v1"
DEFAULT_SITE = Path(__file__).resolve().parent.parent / "site"

VALID_TWITTER_CARDS = frozenset(
    {"summary", "summary_large_image", "app", "player"})

# surface name -> og property / twitter name (M1/M2/M3 + fallback advisories)
_META_SURFACES = {
    "og:title": "property",
    "og:description": "property",
    "og:image": "property",
    "twitter:card": "name",
    "twitter:title": "name",
    "twitter:description": "name",
    "twitter:image": "name",
}
# twitter surface -> og fallback surface (M3 + advisory pairs)
_FALLBACKS = {
    "twitter:title": "og:title",
    "twitter:description": "og:description",
    "twitter:image": "og:image",
}


def _meta_patterns(attr: str, name: str) -> list:
    """Both attribute orders for ``<meta attr=name content=value>``."""
    q = r"""["']"""
    return [
        re.compile(
            rf'<meta\b[^>]*\b{attr}={q}{name}{q}[^>]*'
            rf'\bcontent={q}([^"\']*){q}', re.I),
        re.compile(
            rf'<meta\b[^>]*\bcontent={q}([^"\']*){q}[^>]*'
            rf'\b{attr}={q}{name}{q}', re.I),
    ]


_META_PATTERNS = {
    name: _meta_patterns(attr, name)
    for name, attr in _META_SURFACES.items()
}
_CANONICAL_PATTERNS = [
    re.compile(
        r'<link\b[^>]*\brel=["\']canonical["\'][^>]*'
        r'\bhref=["\']([^"\']*)["\']', re.I),
    re.compile(
        r'<link\b[^>]*\bhref=["\']([^"\']*)["\'][^>]*'
        r'\brel=["\']canonical["\']', re.I),
]


def _line_of(text: str, pos: int) -> int:
    """1-based line number of ``text[pos]``."""
    return text.count("\n", 0, pos) + 1


def _first_match(text: str, patterns: list):
    """Earliest match across attribute orders (None when absent)."""
    best = None
    for pat in patterns:
        m = pat.search(text)
        if m and (best is None or m.start() < best.start()):
            best = m
    return best


def _surface_line(text: str, patterns: list) -> int:
    """Line of the first tag carrying the surface; 0 when absent."""
    m = _first_match(text, patterns)
    return _line_of(text, m.start()) if m else 0


def extract_facts(html_text: str) -> dict:
    """First (earliest) match wins per surface.

    Returns ``{surface: value_or_None}`` for every meta surface plus
    ``canonical`` (None = tag absent; "" = present but empty).
    """
    facts = {}
    for name, patterns in _META_PATTERNS.items():
        m = _first_match(html_text, patterns)
        facts[name] = m.group(1) if m else None
    m = _first_match(html_text, _CANONICAL_PATTERNS)
    facts["canonical"] = m.group(1) if m else None
    return facts


def _finding(page: str, law: str, kind: str, line: int, detail: str) -> dict:
    return {"page": page, "law": law, "kind": kind, "line": line,
            "detail": detail}


def _advisory(page: str, kind: str, line: int, detail: str) -> dict:
    return {"page": page, "kind": kind, "line": line, "detail": detail}


def audit_text(text: str, page: str) -> dict:
    """Pure audit of one page's text. No disk reads."""
    if not re.search(r"<html\b", text, re.I):
        return {"skipped": True, "findings": [], "advisories": []}
    facts = extract_facts(text)
    findings: list = []
    advisories: list = []

    def value(surface: str):
        v = facts[surface]
        return v.strip() if v and v.strip() else None

    # ---- M1: og completeness (missing / empty)
    for surface, prop in (("og_title", "og:title"),
                          ("og_description", "og:description"),
                          ("og_image", "og:image")):
        raw = facts[prop]
        if raw is None:
            findings.append(_finding(
                page, "M1", f"{surface}_missing", 0,
                f"{prop} tag absent"))
        elif not raw.strip():
            findings.append(_finding(
                page, "M1", f"{surface}_empty",
                _surface_line(text, _META_PATTERNS[prop]),
                f"{prop} value whitespace-only"))

    # ---- M1 advisory: relative og:image (spec-legal, crawlers prefer abs)
    og_image = value("og:image")
    if og_image and not urlsplit(og_image).scheme:
        advisories.append(_advisory(
            page, "og_image_relative",
            _surface_line(text, _META_PATTERNS["og:image"]),
            f"og:image {og_image!r} has no scheme; absolute URL preferred"))

    # ---- M2: twitter card presence + validity
    card = facts["twitter:card"]
    if card is None:
        findings.append(_finding(
            page, "M2", "twitter_card_missing", 0,
            "twitter:card tag absent"))
    elif not card.strip():
        findings.append(_finding(
            page, "M2", "twitter_card_empty",
            _surface_line(text, _META_PATTERNS["twitter:card"]),
            "twitter:card value whitespace-only"))
    elif card.strip().lower() not in VALID_TWITTER_CARDS:
        findings.append(_finding(
            page, "M2", "twitter_card_invalid",
            _surface_line(text, _META_PATTERNS["twitter:card"]),
            f"twitter:card {card.strip()!r} not in "
            f"{sorted(VALID_TWITTER_CARDS)}"))

    # ---- M3: card image resolvable (twitter:image with og:image fallback)
    tw_image = value("twitter:image")
    if tw_image is None and og_image is None:
        findings.append(_finding(
            page, "M3", "twitter_image_unresolvable", 0,
            "neither twitter:image nor og:image carries a value; "
            "X card renders no image"))

    # ---- advisories: twitter:* fallback to og:* (card still renders)
    for tw, og in _FALLBACKS.items():
        if value(tw) is None and value(og) is not None:
            advisories.append(_advisory(
                page, f"{tw.replace(':', '_')}_fallback",
                _surface_line(text, _META_PATTERNS[og]),
                f"{tw} absent; X falls back to {og}"))

    # ---- M4: canonical present, non-empty, absolute
    canon = facts["canonical"]
    if canon is None:
        findings.append(_finding(
            page, "M4", "canonical_missing", 0,
            "no <link rel=canonical> tag"))
    elif not canon.strip():
        findings.append(_finding(
            page, "M4", "canonical_empty",
            _surface_line(text, _CANONICAL_PATTERNS),
            "canonical href whitespace-only"))
    elif not urlsplit(canon.strip()).scheme:
        findings.append(_finding(
            page, "M4", "canonical_relative",
            _surface_line(text, _CANONICAL_PATTERNS),
            f"canonical {canon.strip()!r} is not absolute (no scheme)"))

    findings.sort(key=lambda f: (f["page"], f["law"], f["kind"],
                                 f["line"], f["detail"]))
    advisories.sort(key=lambda a: (a["page"], a["kind"],
                                   a["line"], a["detail"]))
    return {"skipped": False, "findings": findings,
            "advisories": advisories}


def iter_html(site: Path) -> list:
    """All non-hidden ``*.html`` under ``site`` (recursive), sorted."""
    out = []
    for p in sorted(site.rglob("*.html")):
        rel_parts = p.relative_to(site).parts
        if any(part.startswith(".") for part in rel_parts):
            continue
        out.append(p)
    return out


def scan(site: Path) -> dict:
    """Read-only scan of ``site/**/*.html``; return the measurement dict."""
    files = iter_html(site)
    findings: list = []
    advisories: list = []
    skipped = 0
    for p in files:
        rel = p.relative_to(site).as_posix()
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            findings.append(_finding(rel, "R0", "read_error", 0, str(exc)))
            continue
        res = audit_text(text, rel)
        if res["skipped"]:
            skipped += 1
            continue
        findings += res["findings"]
        advisories += res["advisories"]
    by_kind: dict = {}
    for f in findings + advisories:
        by_kind[f["kind"]] = by_kind.get(f["kind"], 0) + 1
    return {
        "schema": SCHEMA,
        "site": str(site),
        "pages_scanned": len(files),
        "skipped": skipped,
        "findings": findings,
        "advisories": advisories,
        "by_kind": dict(sorted(by_kind.items())),
        "clean": not findings,
    }


def render_md(report: dict) -> str:
    lines = [
        "# Open Graph & Twitter card meta audit",
        "",
        f"- schema: `{report['schema']}`",
        f"- site root: `{report['site']}`",
        f"- pages scanned: {report['pages_scanned']} "
        f"(skipped fragments: {report['skipped']})",
        f"- findings: {len(report['findings'])} | advisories: "
        f"{len(report['advisories'])} (fallback/relative-image, never rc)",
        "",
    ]
    if report["findings"]:
        lines += ["## Findings", ""]
        for f in report["findings"]:
            line = f" (line {f['line']})" if f["line"] else ""
            lines.append(
                f"- `{f['page']}` **{f['law']}/{f['kind']}** - "
                f"{f['detail']}{line}")
        lines.append("")
    if report["advisories"]:
        lines += ["## Advisories (never move rc)", ""]
        for a in report["advisories"]:
            line = f" (line {a['line']})" if a["line"] else ""
            lines.append(f"- `{a['page']}` {a['kind']} - "
                         f"{a['detail']}{line}")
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
        md_path = outdir / "og-twitter-meta-audit.md"
        md_path.write_text(render_md(report), encoding="utf-8")
        (outdir / "og-twitter-meta-audit.json").write_text(
            json.dumps(report, indent=1) + "\n", encoding="utf-8")
        if not args.quiet:
            print(md_path)
    elif not args.json and not args.quiet:
        print(f"pages={report['pages_scanned']} "
              f"findings={len(report['findings'])} "
              f"advisories={len(report['advisories'])} rc={rc}")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
