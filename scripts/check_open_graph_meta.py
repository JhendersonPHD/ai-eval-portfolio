#!/usr/bin/env python3
"""check_open_graph_meta.py — social open-graph + canonical meta completeness
checker for ai-eval-portfolio site HTML (et6 wave 293).

Contract (stdlib-only, read-only, deterministic):
  Every non-hidden ``*.html`` under ``--root`` (default: ``site/``) MUST carry
  all four share surfaces, each non-empty:
    * ``og:title``       — ``<meta property="og:title" content="...">``
    * ``og:description`` — ``<meta property="og:description" content="...">``
    * ``twitter:card``   — ``<meta name="twitter:card" content="...">``
    * canonical          — ``<link rel="canonical" href="...">`` with an
                           absolute URL (``scheme://`` present) so crawlers
                           never resolve a page-relative canonical.
  Attribute order is agnostic (content/property and href/rel swapped forms
  both parse — the site generator may emit either). A tag whose value is
  present but whitespace-only counts EMPTY (not missing).

Violation kinds (each ``{file, line, kind, detail}``, sorted by
``(file, line, kind)``; ``line`` is the 1-based tag line, 0 when missing):
    og_title_missing / og_title_empty
    og_description_missing / og_description_empty
    twitter_card_missing / twitter_card_empty
    canonical_missing / canonical_empty / canonical_relative
    read_error (line 0)

Exit codes: 0 = clean, 2 = violations, 1 = bad --root.

CLI:
    --root PATH     HTML root (default: portfolio ``site/``)
    --json          print the JSON payload
                    {root, includes, excludes, files, present, violations,
                     by_kind}
    --include GLOB  repeatable; scan only root-relative paths matching this
                    fnmatch glob (``*`` crosses ``/``)
    --exclude GLOB  repeatable; drop root-relative paths matching this glob

Importable API: ``extract_facts(html_text)``, ``scan_text(text, fname)``,
``scan(root, includes, excludes)``. No git, no network, no writes.
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO = Path(__file__).resolve().parents[1]  # portfolio root
DEFAULT_ROOT = REPO / "site"

# Each surface: (attr, value) pairs; regexes for both attribute orders.
_SURFACES: Dict[str, List[re.Pattern]] = {
    "og_title": [
        re.compile(
            r'<meta\b[^>]*\bproperty=["\']og:title["\'][^>]*'
            r'\bcontent=["\']([^"\']*)["\']', re.I),
        re.compile(
            r'<meta\b[^>]*\bcontent=["\']([^"\']*)["\'][^>]*'
            r'\bproperty=["\']og:title["\']', re.I),
    ],
    "og_description": [
        re.compile(
            r'<meta\b[^>]*\bproperty=["\']og:description["\'][^>]*'
            r'\bcontent=["\']([^"\']*)["\']', re.I),
        re.compile(
            r'<meta\b[^>]*\bcontent=["\']([^"\']*)["\'][^>]*'
            r'\bproperty=["\']og:description["\']', re.I),
    ],
    "twitter_card": [
        re.compile(
            r'<meta\b[^>]*\bname=["\']twitter:card["\'][^>]*'
            r'\bcontent=["\']([^"\']*)["\']', re.I),
        re.compile(
            r'<meta\b[^>]*\bcontent=["\']([^"\']*)["\'][^>]*'
            r'\bname=["\']twitter:card["\']', re.I),
    ],
}
_CANONICAL: List[re.Pattern] = [
    re.compile(
        r'<link\b[^>]*\brel=["\']canonical["\'][^>]*'
        r'\bhref=["\']([^"\']*)["\']', re.I),
    re.compile(
        r'<link\b[^>]*\bhref=["\']([^"\']*)["\'][^>]*'
        r'\brel=["\']canonical["\']', re.I),
]
# surface name -> (kind_missing, kind_empty); canonical adds kind_relative.
_KINDS = {
    "og_title": ("og_title_missing", "og_title_empty"),
    "og_description": ("og_description_missing", "og_description_empty"),
    "twitter_card": ("twitter_card_missing", "twitter_card_empty"),
    "canonical": ("canonical_missing", "canonical_empty"),
}


def _line_of(text: str, pos: int) -> int:
    """1-based line number of ``text[pos]``."""
    return text.count("\n", 0, pos) + 1


def extract_facts(html_text: str) -> Dict[str, Optional[str]]:
    """First match wins per surface; ``None`` = tag absent.

    Values are raw (un-stripped, entities not decoded) so callers can
    distinguish empty (``""``/whitespace) from missing (``None``).
    """
    facts: Dict[str, Optional[str]] = {}
    for name, rxs in _SURFACES.items():
        m = next((mm for r in rxs if (mm := r.search(html_text))), None)
        facts[name] = m.group(1) if m else None
    m = next((mm for r in _CANONICAL if (mm := r.search(html_text))), None)
    facts["canonical"] = m.group(1) if m else None
    return facts


def scan_text(
    text: str, fname: str
) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    """Return (violations, present) for one HTML text.

    ``present`` maps each surface name to 1 when the tag exists AND its
    value is non-blank, else 0. Violations are sorted by
    ``(file, line, kind)``.
    """
    violations: List[Dict[str, Any]] = []
    present: Dict[str, int] = {}
    facts = extract_facts(text)
    for name, (k_missing, k_empty) in _KINDS.items():
        value = facts[name]
        if value is None:
            present[name] = 0
            violations.append({
                "file": fname, "line": 0, "kind": k_missing,
                "detail": f"no {name} tag found",
            })
            continue
        if not value.strip():
            present[name] = 0
            line = _surface_line(text, name)
            violations.append({
                "file": fname, "line": line, "kind": k_empty,
                "detail": f"{name} value is empty or whitespace-only",
            })
            continue
        present[name] = 1
        if name == "canonical" and "://" not in value:
            violations.append({
                "file": fname, "line": _surface_line(text, name),
                "kind": "canonical_relative",
                "detail": f"canonical href has no scheme:// {value!r}",
            })
    violations.sort(key=lambda v: (v["file"], v["line"], v["kind"]))
    return violations, present


def _surface_line(text: str, name: str) -> int:
    """Line of the (first) tag carrying surface ``name``; 0 if absent."""
    rxs = _CANONICAL if name == "canonical" else _SURFACES[name]
    m = next((mm for r in rxs if (mm := r.search(text))), None)
    return _line_of(text, m.start()) if m else 0


def iter_html(
    root: Path,
    includes: Optional[List[str]] = None,
    excludes: Optional[List[str]] = None,
) -> List[Path]:
    """All non-hidden ``*.html`` under ``root`` (recursive), sorted.

    ``includes``/``excludes``: fnmatch globs over root-relative POSIX paths
    (``*`` crosses ``/``); a file survives iff it matches >=1 include (or no
    include given) and no exclude.
    """
    inc = includes or []
    exc = excludes or []
    out: List[Path] = []
    if not root.is_dir():
        return out
    for p in root.rglob("*.html"):
        if any(
            part.startswith(".") or part == "node_modules"
            for part in p.relative_to(root).parts
        ):
            continue
        rel = p.relative_to(root).as_posix()
        if inc and not any(fnmatch.fnmatchcase(rel, g) for g in inc):
            continue
        if any(fnmatch.fnmatchcase(rel, g) for g in exc):
            continue
        if p.is_file():
            out.append(p)
    out.sort()
    return out


def scan(
    root: Path,
    includes: Optional[List[str]] = None,
    excludes: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Scan ``root/**/*.html`` read-only; return the measurement dict."""
    files = iter_html(root, includes, excludes)
    violations: List[Dict[str, Any]] = []
    present: Dict[str, int] = {name: 0 for name in _KINDS}
    for fp in files:
        rel = fp.relative_to(root).as_posix()
        try:
            text = fp.read_text(encoding="utf-8", errors="replace")
        except OSError:
            violations.append({"file": rel, "line": 0, "kind": "read_error",
                               "detail": "unreadable"})
            continue
        vs, ps = scan_text(text, rel)
        violations.extend(vs)
        for name, n in ps.items():
            present[name] += n
    violations.sort(key=lambda v: (v["file"], v["line"], v["kind"]))
    vkind: Dict[str, int] = {}
    for v in violations:
        vkind[v["kind"]] = vkind.get(v["kind"], 0) + 1
    return {
        "root": str(root),
        "includes": list(includes or []),
        "excludes": list(excludes or []),
        "files": len(files),
        "present": {name: present[name] for name in sorted(_KINDS)},
        "violations": violations,
        "by_kind": dict(sorted(vkind.items())),
    }


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument(
        "--root", type=Path, default=DEFAULT_ROOT,
        help="HTML root (default: portfolio site/)",
    )
    ap.add_argument("--json", action="store_true", help="print the JSON payload")
    ap.add_argument(
        "--include", action="append", default=[], metavar="GLOB",
        help="repeatable; scan only root-relative paths matching this "
        "fnmatch glob (* crosses /)",
    )
    ap.add_argument(
        "--exclude", action="append", default=[], metavar="GLOB",
        help="repeatable; drop root-relative paths matching this fnmatch glob",
    )
    args = ap.parse_args(argv)
    if not args.root.is_dir():
        print(f"not a directory: {args.root}", file=sys.stderr)
        return 1
    result = scan(args.root, args.include, args.exclude)
    if args.json:
        print(json.dumps(result, indent=1))
    else:
        for v in result["violations"]:
            print(f"{v['file']}:{v['line']}: {v['kind']}: {v['detail']}")
        print(
            f"files={result['files']} "
            f"present={result['present']} "
            f"violations={len(result['violations'])} "
            f"by_kind={result['by_kind']}"
        )
    return 2 if result["violations"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
