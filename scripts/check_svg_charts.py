#!/usr/bin/env python3
"""check_svg_charts.py — SVG chart accessibility checker (et6 wave 289).

Scans every non-hidden ``*.svg`` under the portfolio root and reports the
three attributes every site chart must carry (mission: searchable flagship
programs — charts are read by screen readers and by downstream renderers):

  title    a ``<title>`` element with non-empty text (after strip)
  desc     a ``<desc>`` element with non-empty text
  viewBox  a ``viewBox`` attribute with exactly four finite numbers
           (whitespace/comma separated) and positive width/height

Violation kinds: ``missing_title`` / ``empty_title`` / ``missing_desc`` /
``empty_desc`` / ``missing_viewbox`` / ``invalid_viewbox`` (+ ``read_error``
for an unreadable file). Violation shape ``{file, kind}`` with ``file`` the
root-relative POSIX path; sorted ``(file, kind)``.

Scope note: standalone ``.svg`` files only — inline ``<svg>`` blocks inside
``site/**/*.html`` belong to the sibling HTML checkers (check_internal_links
/ check_seo_meta / check_page_weight / check_css_contrast) and stay out of
this CLI's contract.

Contract mirrors the siblings (wave 282 check_internal_links, wave 283
validate_eval_runs, ops/fleet wave 285 check_dup_json_keys / wave 288
scoped mode):

  rc 0  clean (no violations)      rc 2  >=1 violation (list printed)
  rc 1  usage / IO error

  --json   machine-readable payload
           {root, includes, excludes, files, violations, by_kind}
  --root   directory to scan (default: portfolio root, CWD-independent)
  --include GLOB / --exclude GLOB  repeatable fnmatch globs over
           root-relative POSIX paths (``*`` crosses ``/``; wave-288
           scoped-mode lesson) — applied after the hidden/node_modules skip.

Stdlib only, read-only, deterministic.
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

DEFAULT_ROOT = Path(__file__).resolve().parents[1]  # portfolio root

_TITLE_RE = re.compile(r"<title(?:\s[^>]*)?>(.*?)</title>", re.DOTALL)
_DESC_RE = re.compile(r"<desc(?:\s[^>]*)?>(.*?)</desc>", re.DOTALL)
_VIEWBOX_RE = re.compile("""viewBox\\s*=\\s*(?:"([^"]*)"|'([^']*)')""")
_NUM_RE = re.compile(r"-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?")


def _element_violation(
    kind_missing: str, kind_empty: str, regex: "re.Pattern[str]", text: str
) -> Optional[str]:
    m = regex.search(text)
    if m is None:
        return kind_missing
    if not m.group(1).strip():
        return kind_empty
    return None


def _viewbox_violation(text: str) -> Optional[str]:
    m = _VIEWBOX_RE.search(text)
    if m is None:
        return "missing_viewbox"
    raw = m.group(1) if m.group(1) is not None else m.group(2)
    parts = [p for p in re.split(r"[\s,]+", raw.strip()) if p]
    if len(parts) != 4 or not all(_NUM_RE.fullmatch(p) for p in parts):
        return "invalid_viewbox"
    if float(parts[2]) <= 0 or float(parts[3]) <= 0:
        return "invalid_viewbox"
    return None


def scan_text(text: str, fname: str) -> List[Dict[str, str]]:
    """Return the violation list for one SVG text (``file`` = ``fname``)."""
    out: List[Dict[str, str]] = []
    for kind_missing, kind_empty, rx in (
        ("missing_title", "empty_title", _TITLE_RE),
        ("missing_desc", "empty_desc", _DESC_RE),
    ):
        v = _element_violation(kind_missing, kind_empty, rx, text)
        if v:
            out.append({"file": fname, "kind": v})
    v = _viewbox_violation(text)
    if v:
        out.append({"file": fname, "kind": v})
    out.sort(key=lambda d: (d["file"], d["kind"]))
    return out


def iter_svg(
    root: Path,
    includes: Optional[List[str]] = None,
    excludes: Optional[List[str]] = None,
) -> List[Path]:
    """All non-hidden ``*.svg`` under ``root`` (recursive), sorted.

    ``includes``/``excludes`` are fnmatch globs over root-relative POSIX
    paths (``*`` crosses ``/``): a file survives iff it matches at least one
    include (or none given) and no exclude.
    """
    inc = includes or []
    exc = excludes or []
    out: List[Path] = []
    if not root.is_dir():
        return out
    for p in root.rglob("*.svg"):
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
    """Scan ``root/**/*.svg`` read-only; return the measurement dict."""
    files = iter_svg(root, includes, excludes)
    violations: List[Dict[str, str]] = []
    for fp in files:
        rel = fp.relative_to(root).as_posix()
        try:
            text = fp.read_text(encoding="utf-8", errors="replace")
        except OSError:
            violations.append({"file": rel, "kind": "read_error"})
            continue
        violations.extend(scan_text(text, rel))
    violations.sort(key=lambda v: (v["file"], v["kind"]))
    by_kind: Dict[str, int] = {}
    for v in violations:
        by_kind[v["kind"]] = by_kind.get(v["kind"], 0) + 1
    return {
        "root": str(root),
        "includes": list(includes or []),
        "excludes": list(excludes or []),
        "files": len(files),
        "violations": violations,
        "by_kind": dict(sorted(by_kind.items())),
    }


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument(
        "--root", type=Path, default=DEFAULT_ROOT,
        help="svg root (default: portfolio root)",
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
            print(f"{v['file']}: {v['kind']}")
        print(
            f"files={result['files']} violations={len(result['violations'])} "
            f"by_kind={result['by_kind']}"
        )
    return 2 if result["violations"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
