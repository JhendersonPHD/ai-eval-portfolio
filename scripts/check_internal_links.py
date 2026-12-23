#!/usr/bin/env python3
"""Wave 282 (2026-12-21) — internal link verifier for ai-eval-portfolio/site.

Validates every ``href``, ``src`` and ``poster`` path across every HTML
page under the site root (default: ``<repo>/site``, ``site/**/*.html``):

  * relative paths resolve against the page's own directory;
  * paths starting with ``/`` resolve against the SITE root (the
    directory ``server.py`` serves), so ``/media/x.png`` is checked as
    ``<site>/media/x.png``;
  * ``#fragment`` / ``?query`` suffixes are stripped before resolution;
  * non-file URIs are skipped by class: empty, bare ``#fragment``,
    ``data:``, ``mailto:``, ``tel:``, ``javascript:``, ``http(s)://``,
    protocol-relative ``//``.

Attribute matching uses a ``(?<![\\w-])`` boundary so ``data-intro-src``
and ``xhref`` do NOT register as ``src``/``href`` (wave-100's adversary
lesson: a narrow regex silently under-collects). ``data-intro-src`` media
refs stay pinned by the wave-100 root link-integrity file — this
verifier owns href/src/poster only.

Exit codes: ``0`` = clean, ``2`` = broken refs found, ``1`` = usage/IO
error. Identical contract to ``scripts/check_seo_meta.py`` (wave 253).

Offline and deterministic: stdlib only, no network, no browser.
Findings are sorted by (relpath, attr, value) so repeated runs produce
byte-identical output. Pure functions (``classify``, ``extract_refs``,
``resolve``, ``check_site``) are importable for pytest pins (see
``test_wave282_check_internal_links_pins.py``).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO = Path(__file__).resolve().parent.parent
DEFAULT_SITE = REPO / "site"

# (?<![\w-]) boundary: "data-intro-src" / "xhref" must NOT match.
_REF_RE = re.compile(
    r"""(?<![\w-])(href|src|poster)\s*=\s*(?:"([^"]*)"|'([^']*)')""",
    re.I,
)

# value -> skip class label; order matters (scheme checks first).
_SKIP_PREFIXES: Tuple[Tuple[str, str], ...] = (
    ("data:", "data"),
    ("mailto:", "mailto"),
    ("tel:", "tel"),
    ("javascript:", "javascript"),
    ("http:", "http"),
    ("https:", "https"),
    ("//", "protocol-relative"),
)


def classify(value: str) -> str:
    """Return the skip-class label for a raw attribute value, or ``"file"``
    when the value names a local path that must exist on disk."""
    v = value.strip()
    if not v:
        return "empty"
    low = v.lower()
    if low.startswith("#"):
        return "fragment"
    for prefix, label in _SKIP_PREFIXES:
        if low.startswith(prefix):
            return "skip:" + label
    # W222: inline-script string concatenations ("' + tool.study + '") are JS
    # expressions, not markup — they cannot be resolved statically and were
    # reported as broken links on oss-tools-hub.html. Browser DOM is ground
    # truth for those (tools/…playwright audits).
    if "'" in v and "+" in v:
        return "skip:js-expression"
    return "file"


def extract_refs(page: Path, text: str) -> List[Tuple[str, str, str, str]]:
    """All (page_relpath_hint, attr, value, class) refs in ``text``.

    The page argument is carried through for reporting; callers pass
    ``page.relative_to(REPO).as_posix()`` when they want repo-relative
    keys — this function stays IO-free.
    """
    page_key = page if isinstance(page, str) else str(page)
    out: List[Tuple[str, str, str, str]] = []
    for m in _REF_RE.finditer(text):
        attr = m.group(1).lower()
        value = m.group(2) if m.group(2) is not None else (m.group(3) or "")
        out.append((page_key, attr, value, classify(value)))
    return out


def resolve(page: Path, site: Path, value: str) -> Path:
    """Resolve a file-class ref value against the page dir or the site
    root (leading ``/``), stripping ``#fragment`` and ``?query``."""
    v = value.strip()
    for sep in ("#", "?"):
        v = v.split(sep, 1)[0]
    if v.startswith("/"):
        return (site / v.lstrip("/")).resolve()
    return (page.parent / v).resolve()


def check_site(site: Path) -> Dict[str, Any]:
    """Walk ``site/**/*.html`` and return the measurement dict:
    pages, refs_total, refs_checked, skips (class -> count), and the
    sorted broken list ``(relpath, attr, value, target)``."""
    pages = sorted(site.rglob("*.html"))
    refs_total = 0
    checked = 0
    skips: Dict[str, int] = {}
    broken: List[Tuple[str, str, str, str]] = []
    for page in pages:
        # Site-relative key so tmp_path fixtures (outside REPO) work.
        rel = page.relative_to(site).as_posix()
        refs = extract_refs(rel, page.read_text(encoding="utf-8",
                                                 errors="replace"))
        refs_total += len(refs)
        for _rel, attr, value, klass in refs:
            if klass != "file":
                skips[klass] = skips.get(klass, 0) + 1
                continue
            checked += 1
            target = resolve(page, site, value)
            if not target.exists():
                try:
                    tkey = target.relative_to(REPO).as_posix()
                except ValueError:
                    tkey = str(target)
                broken.append((rel, attr, value, tkey))
    broken.sort()
    return {
        "pages": len(pages),
        "refs_total": refs_total,
        "refs_checked": checked,
        "skips": dict(sorted(skips.items())),
        "broken": broken,
    }


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--site", default=str(DEFAULT_SITE),
                    help="site root to verify (default: <repo>/site)")
    ap.add_argument("--json", action="store_true",
                    help="emit machine-readable JSON")
    args = ap.parse_args(argv)

    site = Path(args.site)
    if not site.is_dir():
        print(f"site root not found: {site}", file=sys.stderr)
        return 1

    result = check_site(site)
    broken = result["broken"]

    if args.json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print(f"pages scanned        : {result['pages']}")
        print(f"refs total           : {result['refs_total']}")
        print(f"refs checked (files) : {result['refs_checked']}")
        print(f"skipped by class     : "
              + ", ".join(f"{k}={v}" for k, v in result["skips"].items()))
        if broken:
            print(f"BROKEN ({len(broken)}):")
            for rel, attr, value, target in broken:
                print(f"  {rel}: {attr}=\"{value}\" -> missing {target}")
        else:
            print("BROKEN (0): all href/src/poster file refs resolve")
    return 2 if broken else 0


if __name__ == "__main__":
    sys.exit(main())
