#!/usr/bin/env python3
"""Wave 253 (2026-12-21) — site-wide SEO metadata verifier for ai-eval-portfolio.

Verifies, across every HTML page under the site root (default: `<repo>/site`):

  R1 canonical    — `<link rel="canonical">` exists, is under
                    `https://jonathonhendersonphd.com`, and its path equals the
                    page's own path relative to the site root
                    (`index.html` maps to the site root `/`).
  R2 title        — `<title>` exists, is non-empty, and is UNIQUE across the
                    whole corpus (entities decoded + whitespace collapsed
                    before comparison).
  R3 description  — `<meta name="description">` exists and is non-empty.
  R4 json-ld      — every `application/ld+json` block parses as strict JSON
                    and its top-level `@context` is a schema.org string.

Exit codes: `0` = clean, `2` = violations found, `1` = usage/IO error.

Offline and deterministic: stdlib only, no network, no browser. Violations are
sorted by (relpath, rule, detail) so repeated runs produce identical output.
Pure functions (`extract_facts`, `check_site`) are importable for pytest pins
(see `test_wave253_check_seo_meta_pins.py`).
"""

from __future__ import annotations

import argparse
import html as _html
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO = Path(__file__).resolve().parent.parent
DEFAULT_SITE = REPO / "site"
SITE_BASE = "https://jonathonhendersonphd.com"

_TITLE_RE = re.compile(r"<title>(.*?)</title>", re.S | re.I)
_CANONICAL_RE = re.compile(r'<link\b[^>]*\brel=["\']canonical["\'][^>]*\bhref=["\']([^"\']+)["\']', re.I)
_CANONICAL_RE_ALT = re.compile(r'<link\b[^>]*\bhref=["\']([^"\']+)["\'][^>]*\brel=["\']canonical["\']', re.I)
_DESC_RE = re.compile(r'<meta\b[^>]*\bname=["\']description["\'][^>]*\bcontent=["\']([^"\']*)["\']', re.I)
_DESC_RE_ALT = re.compile(r'<meta\b[^>]*\bcontent=["\']([^"\']*)["\'][^>]*\bname=["\']description["\']', re.I)
_LD_RE = re.compile(r'<script\b[^>]*\btype=["\']application/ld\+json["\'][^>]*>(.*?)</script>', re.S | re.I)


def norm(value: str) -> str:
    """Decode entities and collapse whitespace so `&mdash;` == `—` and
    `a  b` == `a b` for uniqueness comparisons."""
    return " ".join(_html.unescape(value).split())


def extract_facts(html_text: str) -> Dict[str, Any]:
    """Pull the four verified surfaces out of one page (first match wins for
    canonical/title/description; ALL ld+json blocks are collected)."""
    title_m = _TITLE_RE.search(html_text)
    canonical_m = _CANONICAL_RE.search(html_text) or _CANONICAL_RE_ALT.search(html_text)
    desc_m = _DESC_RE.search(html_text) or _DESC_RE_ALT.search(html_text)
    return {
        "title": title_m.group(1) if title_m else None,
        "canonical": canonical_m.group(1).strip() if canonical_m else None,
        "description": desc_m.group(1) if desc_m else None,
        "ld_blocks": _LD_RE.findall(html_text),
    }


def _expected_canonical(rel_path: str) -> str:
    rel = rel_path.replace("\\", "/")
    if rel in ("index.html", ""):
        return SITE_BASE + "/"
    return SITE_BASE + "/" + rel


class Violation(dict):
    """One failed check: {file, rule, detail}. dict subclass so JSON dumps
    and assertions stay trivial."""

    def __init__(self, file: str, rule: str, detail: str) -> None:
        super().__init__(file=file, rule=rule, detail=detail)


def check_site(site_dir: Path) -> Tuple[List[Violation], Dict[str, Any]]:
    """Run all four rules over every `*.html` under `site_dir`.

    Returns (violations, stats). Violations are deterministically sorted.
    """
    violations: List[Violation] = []
    pages = sorted(site_dir.rglob("*.html"))
    if not pages:
        return [Violation("-", "corpus_empty", f"no *.html under {site_dir}")], {
            "pages": 0, "canonical_ok": 0, "titles_unique": 0, "title_duplicates": 0,
            "descriptions_ok": 0, "jsonld_blocks": 0, "jsonld_ok_blocks": 0,
        }

    # R2 first pass: collect normalized titles for the uniqueness law.
    titles: List[Tuple[str, Optional[str]]] = []  # (relpath, normalized title)
    for p in pages:
        facts = extract_facts(p.read_text(encoding="utf-8"))
        rel = p.relative_to(site_dir).as_posix()
        titles.append((rel, norm(facts["title"]) if facts["title"] else None))
    dup_counts = Counter(t for _, t in titles if t)
    dup_titles = {t for t, n in dup_counts.items() if n > 1}

    canonical_ok = titles_unique = descriptions_ok = 0
    jsonld_blocks = jsonld_ok = 0
    for p in pages:
        text = p.read_text(encoding="utf-8")
        rel = p.relative_to(site_dir).as_posix()
        facts = extract_facts(text)

        # R1 canonical
        canon = facts["canonical"]
        if canon is None:
            violations.append(Violation(rel, "canonical_missing", "no <link rel=canonical>"))
        elif not canon.startswith(SITE_BASE):
            violations.append(Violation(rel, "canonical_host", f"{canon!r} not under {SITE_BASE}"))
        elif canon.rstrip("/") != _expected_canonical(rel).rstrip("/"):
            violations.append(
                Violation(rel, "canonical_path", f"{canon!r} != expected {_expected_canonical(rel)!r}")
            )
        else:
            canonical_ok += 1

        # R2 title (presence + uniqueness)
        raw_title = facts["title"]
        if raw_title is None:
            violations.append(Violation(rel, "title_missing", "no <title>"))
        elif not norm(raw_title):
            violations.append(Violation(rel, "title_empty", "<title> is empty after entity decode"))
        elif norm(raw_title) in dup_titles:
            violations.append(
                Violation(rel, "title_duplicate", f"title {norm(raw_title)!r} used by >1 page")
            )
        else:
            titles_unique += 1

        # R3 description
        desc = facts["description"]
        if desc is None:
            violations.append(Violation(rel, "description_missing", "no <meta name=description>"))
        elif not norm(desc):
            violations.append(Violation(rel, "description_empty", "description empty after decode"))
        else:
            descriptions_ok += 1

        # R4 JSON-LD
        for i, raw in enumerate(facts["ld_blocks"]):
            jsonld_blocks += 1
            try:
                payload = json.loads(raw)
            except json.JSONDecodeError as exc:
                violations.append(
                    Violation(rel, "jsonld_parse_error", f"block #{i}: {exc}")
                )
                continue
            ctx = payload.get("@context") if isinstance(payload, dict) else None
            if not isinstance(ctx, str) or "schema.org" not in ctx:
                violations.append(
                    Violation(rel, "jsonld_context_error", f"block #{i}: @context {ctx!r} not schema.org")
                )
                continue
            jsonld_ok += 1

    violations.sort(key=lambda v: (v["file"], v["rule"], v["detail"]))
    stats = {
        "pages": len(pages),
        "canonical_ok": canonical_ok,
        "titles_unique": titles_unique,
        "title_duplicates": len(dup_titles),
        "descriptions_ok": descriptions_ok,
        "jsonld_blocks": jsonld_blocks,
        "jsonld_ok_blocks": jsonld_ok,
    }
    return violations, stats


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--site", type=Path, default=DEFAULT_SITE,
                    help=f"site root to verify (default: {DEFAULT_SITE})")
    ap.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    args = ap.parse_args(argv)

    site_dir: Path = args.site
    if not site_dir.is_dir():
        print(f"check_seo_meta: site root not a directory: {site_dir}", file=sys.stderr)
        return 1

    violations, stats = check_site(site_dir)
    if args.json:
        print(json.dumps({"site": str(site_dir), "base": SITE_BASE,
                          "stats": stats, "violations": [dict(v) for v in violations]},
                         indent=1, sort_keys=True))
    else:
        print(f"check_seo_meta: {site_dir} — {stats['pages']} pages")
        print(f"  canonical ok   : {stats['canonical_ok']}/{stats['pages']}")
        print(f"  titles unique  : {stats['titles_unique']}/{stats['pages']}"
              f" ({stats['title_duplicates']} duplicate titles)")
        print(f"  descriptions ok: {stats['descriptions_ok']}/{stats['pages']}")
        print(f"  json-ld ok     : {stats['jsonld_ok_blocks']}/{stats['jsonld_blocks']} blocks")
        if violations:
            by_rule: Dict[str, int] = Counter(v["rule"] for v in violations)
            print(f"  VIOLATIONS     : {len(violations)} {dict(sorted(by_rule.items()))}")
            for v in violations[:20]:
                print(f"    [{v['rule']}] {v['file']}: {v['detail']}")
            if len(violations) > 20:
                print(f"    ... {len(violations) - 20} more")
        else:
            print("  VIOLATIONS     : 0 — all four rules pass")
    return 2 if violations else 0


if __name__ == "__main__":
    sys.exit(main())