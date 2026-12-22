#!/usr/bin/env python3
"""check_meta_completeness.py — HTML meta/OpenGraph QUALITY checker for
ai-eval-portfolio pages (et6 wave 303).

Sibling of ``scripts/check_open_graph_meta.py`` (w293: presence/emptiness)
and ``scripts/check_seo_meta.py`` (w253: canonical path + title uniqueness).
This checker adds the QUALITY laws the presence checkers do not cover:

  M1 canonical URL   — ``<link rel="canonical" href="...">`` must exist, be
                       absolute (``scheme://``), and its host must equal the
                       site base host (default
                       ``https://jonathonhendersonphd.com``, ``--base``).
  M2 description len — ``<meta name="description">`` must exist, be non-empty,
                       and its entity-decoded, whitespace-collapsed length must
                       sit inside [--min-desc, --max-desc] (defaults 50/165 —
                       the ~155-160 SERP cut plus a readability floor).
  M3 og:title        — ``<meta property="og:title">`` must exist and be
                       non-empty (``og:description`` likewise).
  M4 twitter:card    — ``<meta name="twitter:card">`` must exist, be
                       non-empty, and its value must be one of the four
                       documented card types:
                       summary | summary_large_image | app | player.

Attribute order is agnostic (content-before-property, href-before-rel both
parse) and tag/attribute case is normalized, matching the w293 parser law.
Whitespace-only values count EMPTY, not present.

Violation kinds (each ``{file, line, kind, detail}``, sorted by
``(file, line, kind)``; ``line`` is the 1-based tag line, 0 when missing):
    canonical_missing / canonical_relative / canonical_host_mismatch
    description_missing / description_empty / description_too_short /
    description_too_long
    og_title_missing / og_title_empty
    og_description_missing / og_description_empty
    twitter_card_missing / twitter_card_empty / twitter_card_unknown
    read_error (line 0)

Exit codes: 0 = clean, 2 = violations found, 1 = usage/IO error.

CLI:
    --root PATH      HTML root (default: portfolio ``site/``)
    --base URL       canonical base URL (default site base; host compared)
    --min-desc N     minimum description length (default 50)
    --max-desc N     maximum description length (default 165)
    --json           print JSON payload
                     {root, base, min_desc, max_desc, includes, excludes,
                      files, violations, by_kind}
    --include GLOB   repeatable; scan only root-relative fnmatch globs
    --exclude GLOB   repeatable; drop root-relative fnmatch globs

Importable API: ``extract_facts(html_text)``, ``scan_text(text, fname, ...)``.
Stdlib only, read-only, no network, no git, deterministic output.
"""
from __future__ import annotations

import argparse
import fnmatch
import html as _html
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import urlsplit

REPO = Path(__file__).resolve().parents[1]  # portfolio root
DEFAULT_ROOT = REPO / "site"
DEFAULT_BASE = "https://jonathonhendersonphd.com"
DEFAULT_MIN_DESC = 50
DEFAULT_MAX_DESC = 165

TWITTER_CARD_ALLOWED = ("summary", "summary_large_image", "app", "player")


def _meta_rx(name_or_prop: str, attr: str = "name", value_attr: str = "content") -> List[re.Pattern]:
    """Two regexes for one meta surface: value-first and value-second
    attribute orders (both quoted forms)."""
    pat_a = (
        rf'<meta\b[^>]*\b{attr}=["\']{name_or_prop}["\'][^>]*'
        rf'\b{value_attr}=["\']([^"\']*)["\']'
    )
    pat_b = (
        rf'<meta\b[^>]*\b{value_attr}=["\']([^"\']*)["\'][^>]*'
        rf'\b{attr}=["\']{name_or_prop}["\']'
    )
    return [re.compile(p, re.I) for p in (pat_a, pat_b)]


_CANONICAL: List[re.Pattern] = [
    re.compile(
        r'<link\b[^>]*\brel=["\']canonical["\'][^>]*\bhref=["\']([^"\']*)["\']',
        re.I,
    ),
    re.compile(
        r'<link\b[^>]*\bhref=["\']([^"\']*)["\'][^>]*\brel=["\']canonical["\']',
        re.I,
    ),
]

_SURFACES: Dict[str, List[re.Pattern]] = {
    "description": _meta_rx("description"),
    "og_title": _meta_rx("og:title", attr="property"),
    "og_description": _meta_rx("og:description", attr="property"),
    "twitter_card": _meta_rx("twitter:card"),
}

_KINDS = {
    "canonical": ("canonical_missing", "canonical_empty"),
    "description": ("description_missing", "description_empty"),
    "og_title": ("og_title_missing", "og_title_empty"),
    "og_description": ("og_description_missing", "og_description_empty"),
    "twitter_card": ("twitter_card_missing", "twitter_card_empty"),
}


def _line_of(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def _find(text: str, rxs: List[re.Pattern]) -> Optional[re.Match]:
    for rx in rxs:
        if (m := rx.search(text)):
            return m
    return None


def extract_facts(html_text: str) -> Dict[str, Optional[str]]:
    """Pull the five verified surfaces out of one page (first match wins)."""
    facts: Dict[str, Optional[str]] = {}
    m = _find(html_text, _CANONICAL)
    facts["canonical"] = m.group(1).strip() if m else None
    for name, rxs in _SURFACES.items():
        m = _find(html_text, rxs)
        facts[name] = m.group(1) if m else None
    return facts


def _norm(value: str) -> str:
    """Decode entities and collapse whitespace (w253 law) before measuring."""
    return " ".join(_html.unescape(value).split())


def _violation(file: str, line: int, kind: str, detail: str) -> Dict[str, Any]:
    return {"file": file, "line": line, "kind": kind, "detail": detail}


def scan_text(
    text: str,
    fname: str,
    base: str = DEFAULT_BASE,
    min_desc: int = DEFAULT_MIN_DESC,
    max_desc: int = DEFAULT_MAX_DESC,
) -> List[Dict[str, Any]]:
    """All quality violations in one page's text. Pure; deterministic order."""
    out: List[Dict[str, Any]] = []
    facts = extract_facts(text)

    # M1 canonical URL
    value = facts["canonical"]
    if value is None:
        out.append(_violation(fname, 0, "canonical_missing", "no <link rel=canonical>"))
    elif not _norm(value):
        m = _find(text, _CANONICAL)
        out.append(_violation(
            fname, _line_of(text, m.start()) if m else 0,
            "canonical_empty", "canonical href is whitespace-only"))
    else:
        line = 0
        m = _find(text, _CANONICAL)
        if m:
            line = _line_of(text, m.start())
        if "://" not in value:
            out.append(_violation(
                fname, line, "canonical_relative",
                f"canonical href has no scheme:// {value!r}"))
        else:
            base_host = urlsplit(base).netloc.lower()
            val_host = urlsplit(value).netloc.lower()
            if base_host and val_host != base_host:
                out.append(_violation(
                    fname, line, "canonical_host_mismatch",
                    f"canonical host {val_host!r} != base host {base_host!r}"))

    # M2 description length
    value = facts["description"]
    if value is None:
        out.append(_violation(fname, 0, "description_missing",
                              'no <meta name="description">'))
    elif not _norm(value):
        m = _find(text, _SURFACES["description"])
        out.append(_violation(
            fname, _line_of(text, m.start()) if m else 0,
            "description_empty", "description content is whitespace-only"))
    else:
        m = _find(text, _SURFACES["description"])
        line = _line_of(text, m.start()) if m else 0
        n = len(_norm(value))
        if n < min_desc:
            out.append(_violation(
                fname, line, "description_too_short",
                f"description length {n} < --min-desc {min_desc}"))
        elif n > max_desc:
            out.append(_violation(
                fname, line, "description_too_long",
                f"description length {n} > --max-desc {max_desc}"))

    # M3 og:title / og:description non-empty
    for name in ("og_title", "og_description"):
        miss, empty = _KINDS[name]
        value = facts[name]
        if value is None:
            out.append(_violation(fname, 0, miss, f"no {name.replace('_', ':')} tag"))
        elif not _norm(value):
            m = _find(text, _SURFACES[name])
            out.append(_violation(
                fname, _line_of(text, m.start()) if m else 0,
                empty, f"{name} content is whitespace-only"))

    # M4 twitter:card allowed values
    value = facts["twitter_card"]
    if value is None:
        out.append(_violation(fname, 0, "twitter_card_missing",
                              'no <meta name="twitter:card">'))
    elif not _norm(value):
        m = _find(text, _SURFACES["twitter_card"])
        out.append(_violation(
            fname, _line_of(text, m.start()) if m else 0,
            "twitter_card_empty", "twitter:card content is whitespace-only"))
    elif _norm(value).lower() not in TWITTER_CARD_ALLOWED:
        m = _find(text, _SURFACES["twitter_card"])
        out.append(_violation(
            fname, _line_of(text, m.start()) if m else 0,
            "twitter_card_unknown",
            f"twitter:card {_norm(value).lower()!r} not in "
            f"{list(TWITTER_CARD_ALLOWED)}"))

    out.sort(key=lambda v: (v["file"], v["line"], v["kind"]))
    return out


def iter_html(
    root: Path, includes: List[str], excludes: List[str]
) -> List[Path]:
    """All HTML files under root, honoring hidden-dir skip and scoped
    include/exclude globs."""
    files: List[Path] = []
    for p in sorted(root.rglob("*.html")):
        rel = p.relative_to(root).as_posix()
        if any(part.startswith(".") for part in rel.split("/")[:-1]):
            continue
        if includes and not any(fnmatch.fnmatch(rel, g) for g in includes):
            continue
        if any(fnmatch.fnmatch(rel, g) for g in excludes):
            continue
        files.append(p)
    return files


def scan(
    root: Path,
    includes: Optional[List[str]] = None,
    excludes: Optional[List[str]] = None,
    base: str = DEFAULT_BASE,
    min_desc: int = DEFAULT_MIN_DESC,
    max_desc: int = DEFAULT_MAX_DESC,
) -> Dict[str, Any]:
    """Full-corpus scan. Returns the JSON payload dict."""
    includes = includes or []
    excludes = excludes or []
    files = iter_html(root, includes, excludes)
    violations: List[Dict[str, Any]] = []
    for p in files:
        rel = p.relative_to(root).as_posix()
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            violations.append(_violation(rel, 0, "read_error", str(exc)))
            continue
        violations.extend(scan_text(text, rel, base, min_desc, max_desc))
    violations.sort(key=lambda v: (v["file"], v["line"], v["kind"]))
    by_kind: Dict[str, int] = {}
    for v in violations:
        by_kind[v["kind"]] = by_kind.get(v["kind"], 0) + 1
    return {
        "root": str(root),
        "base": base,
        "min_desc": min_desc,
        "max_desc": max_desc,
        "includes": includes,
        "excludes": excludes,
        "files": len(files),
        "violations": violations,
        "by_kind": by_kind,
    }


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="HTML meta/OpenGraph completeness + quality checker "
                    "(canonical URL, description length, og:title, twitter:card)")
    ap.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    ap.add_argument("--base", default=DEFAULT_BASE,
                    help="canonical base URL (host must match)")
    ap.add_argument("--min-desc", type=int, default=DEFAULT_MIN_DESC,
                    help="minimum description length (default 50)")
    ap.add_argument("--max-desc", type=int, default=DEFAULT_MAX_DESC,
                    help="maximum description length (default 165)")
    ap.add_argument("--json", action="store_true", help="print JSON payload")
    ap.add_argument("--include", action="append", default=[], metavar="GLOB")
    ap.add_argument("--exclude", action="append", default=[], metavar="GLOB")
    args = ap.parse_args(argv)

    if not args.root.is_dir():
        print(f"error: --root is not a directory: {args.root}", file=sys.stderr)
        return 1
    if args.min_desc > args.max_desc:
        print(f"error: --min-desc {args.min_desc} > --max-desc {args.max_desc}",
              file=sys.stderr)
        return 1

    payload = scan(args.root, args.include, args.exclude,
                   args.base, args.min_desc, args.max_desc)
    if args.json:
        print(json.dumps(payload, indent=1))
    else:
        for v in payload["violations"]:
            print(f"{v['file']}:{v['line']}: {v['kind']}: {v['detail']}")
        print(f"\n{payload['files']} files scanned, "
              f"{len(payload['violations'])} violations "
              f"({json.dumps(payload['by_kind'], sort_keys=True)})")
    return 2 if payload["violations"] else 0


if __name__ == "__main__":
    sys.exit(main())
