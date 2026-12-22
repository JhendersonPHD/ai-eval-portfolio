#!/usr/bin/env python3
"""check_asset_refs.py — asset-cache-busting version-query audit CLI (W265).

Schema: l3-portfolio/asset-ref-auditors/v1

Pure-stdlib, read-only auditor for the local CSS/JS asset references inside
the portfolio site HTML. Two laws:

  1. Resolution: every local ``<link href="...css">`` / ``<script src="...js">``
     reference resolves to a file that exists on disk (relative to the
     referencing page's directory). External refs (http:, //, data:, mailto:,
     bare ``#``) are skipped — they are not cache-busting candidates.
  2. Version consistency: when a local asset reference carries a version
     query marker (``?v=...`` or ``?version=...``), every reference to the
     same resolved asset must carry the SAME value. Mixed values across
     pages mean some clients cache a stale bundle (the classic cache-busting
     failure mode: bumping the version on some pages but not all).

With ``--require-version``, a third rule activates:

  3. ``version_missing`` — every local asset reference must carry a version
     marker at all (the "bust everything" law; today's site is pre-marker,
     so this is the W266 injection backlog, measured not assumed).

rc law: 0 clean / 1 violations / 2 usage-IO. ``--json`` emits a deterministic
report (violations sorted by file, rule, ref). ``--files`` audits a subset;
``--site`` overrides the site root.

Sources: dchost.com cache-busting strategies (query-version vs path-hash);
geo-dashboard.com content-hash URL versioning; dioxus#3307 (query-string
cache-busting edge cases).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

SCHEMA = "l3-portfolio/asset-ref-auditors/v1"
VERSION_KEYS = ("v", "version")

LINK_RE = re.compile(r"<link\b[^>]*\bhref=[\"']([^\"']+)[\"']", re.IGNORECASE)
SCRIPT_RE = re.compile(r"<script\b[^>]*\bsrc=[\"']([^\"']+)[\"']", re.IGNORECASE)


def _is_local(ref: str) -> bool:
    """True when the ref names a file we must resolve (not external/fragment)."""
    if not ref or ref.startswith("#"):
        return False
    low = ref.lower()
    return not (
        low.startswith(("http://", "https://", "//", "data:", "mailto:", "tel:"))
    )


def _version_of(ref: str) -> str | None:
    """Value of the v/version query parameter, else None."""
    query = urlsplit(ref).query
    if not query:
        return None
    for key, value in parse_qsl(query, keep_blank_values=True):
        if key in VERSION_KEYS:
            return value
    return None


def _asset_suffix(ref: str) -> str:
    return Path(urlsplit(ref).path).suffix.lower()


def audit(site: Path, files: list[Path] | None = None,
          require_version: bool = False) -> dict:
    """Scan HTML files for local CSS/JS refs; return the audit report dict."""
    if files is None:
        pages = sorted(site.rglob("*.html"))
    else:
        pages = sorted(files)
    violations: list[dict] = []
    refs_scanned = 0
    versioned_refs = 0
    seen_versions: dict[str, set[str]] = {}  # resolved asset -> version values

    for page in pages:
        try:
            text = page.read_text(encoding="utf-8")
        except OSError as exc:  # unreadable page -> usage IO violation
            violations.append(
                {"file": str(page), "rule": "page_unreadable",
                 "ref": "", "detail": str(exc)}
            )
            continue
        rel_page = page.relative_to(site) if page.is_relative_to(site) else page
        refs: list[tuple[str, str]] = []
        for match in LINK_RE.finditer(text):
            if _asset_suffix(match.group(1)) == ".css":
                refs.append(("link", match.group(1)))
        for match in SCRIPT_RE.finditer(text):
            if _asset_suffix(match.group(1)) == ".js":
                refs.append(("script", match.group(1)))
        for kind, ref in refs:
            if not _is_local(ref):
                continue
            refs_scanned += 1
            path_part = urlsplit(ref).path
            resolved = (page.parent / path_part).resolve()
            record = {"file": str(rel_page), "rule": None, "ref": ref}
            if not resolved.is_file():
                violations.append(
                    {**record, "rule": "asset_missing",
                     "detail": f"{kind} target not found: {path_part}"}
                )
                continue
            asset = str(resolved)
            version = _version_of(ref)
            if version is not None:
                versioned_refs += 1
                seen_versions.setdefault(asset, set()).add(version)
            if version is None and require_version:
                violations.append(
                    {**record, "rule": "version_missing",
                     "detail": f"{kind} ref carries no v/version marker"}
                )

    # Consistency law: same asset path referenced under >1 version value.
    pages_by_asset: dict[str, list[str]] = {}
    for page in pages:
        try:
            text = page.read_text(encoding="utf-8")
        except OSError:
            continue
        rel_page = page.relative_to(site) if page.is_relative_to(site) else page
        for match in list(LINK_RE.finditer(text)) + list(SCRIPT_RE.finditer(text)):
            ref = match.group(1)
            if not _is_local(ref) or _asset_suffix(ref) not in (".css", ".js"):
                continue
            resolved = (page.parent / urlsplit(ref).path).resolve()
            version = _version_of(ref)
            if version is None:
                continue
            pages_by_asset.setdefault(str(resolved), []).append(str(rel_page))
    for asset, pages_using in pages_by_asset.items():
        values = seen_versions[asset]
        if len(values) > 1:
            asset_path = Path(asset)
            violations.append(
                {"file": ",".join(sorted(set(pages_using))),
                 "rule": "version_inconsistent",
                 "ref": str(asset_path.relative_to(site))
                        if asset_path.is_relative_to(site) else asset,
                 "detail": "same asset referenced with versions: "
                           + ", ".join(sorted(values))}
            )

    counts: dict[str, int] = {}
    for violation in violations:
        counts[violation["rule"]] = counts.get(violation["rule"], 0) + 1
    violations.sort(key=lambda v: (v["file"], v["rule"], v["ref"]))
    return {
        "schema": SCHEMA,
        "site": str(site),
        "require_version": bool(require_version),
        "files_scanned": len(pages),
        "refs_scanned": refs_scanned,
        "versioned_refs": versioned_refs,
        "violation_counts": dict(sorted(counts.items())),
        "violations": violations,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--site", default="site", help="site root (default: site)")
    parser.add_argument("--files", nargs="*", default=None,
                        help="explicit HTML files to audit (default: all under site)")
    parser.add_argument("--require-version", action="store_true",
                        help="flag local asset refs lacking a v/version marker")
    parser.add_argument("--json", action="store_true", help="emit JSON report")
    args = parser.parse_args(argv)

    site = Path(args.site)
    if not site.is_dir():
        print(f"error: site root not a directory: {site}", file=sys.stderr)
        return 2
    files = [Path(f) for f in args.files] if args.files is not None else None
    report = audit(site, files, require_version=args.require_version)
    rc = 1 if report["violations"] else 0
    if args.json:
        print(json.dumps(report, indent=1, sort_keys=False))
    else:
        print(f"schema={SCHEMA} files={report['files_scanned']} "
              f"refs={report['refs_scanned']} versioned={report['versioned_refs']} "
              f"violations={len(report['violations'])} {report['violation_counts']}")
        for violation in report["violations"]:
            print(f"  {violation['rule']}: {violation['file']} {violation['ref']} "
                  f"{violation['detail']}")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
