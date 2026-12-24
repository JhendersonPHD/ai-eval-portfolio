#!/usr/bin/env python3
"""portfolio_asset_orphan_cli.py — unreferenced local media asset detector.

Wave 260 (mm4_ci_portfolio lane; PORTFOLIO-VIDEO-OVERHAUL-SPEC-2026-12-22.md:
the intro-showcase refactor + 30s explainer fleet rewrites the media layer, so
every render/rename pass leaves stale clips behind. Prior art (assetdrain,
WordPress media-cleanup plugins) is CMS-database-bound, none fits a static
repo: https://www.jsdelivr.com/package/npm/assetdrain ,
https://minoworks.net/en/automated-detection-of-unused-orphan-media-and-disk-garbage-collection-pipeline-via-wordpress-rest-api/ ).

Read-only, stdlib-only, zero clock, deterministic.

ASSETS: every file under the asset roots (defaults: media, site/media,
assets/img) whose extension is a media extension (mp4 webm mov mkv avi jpg
jpeg png webp avif gif ico svg).

REFERENCES: filename tokens extracted from the page corpus — repo-wide
``*.html`` / ``*.md`` (surface ``page``) plus ``*.json`` / ``*.js`` (surface
``data``: video manifests, hooks.json, *-data.js islands embed media paths
that no anchor tag shows). Skip dirs: .git node_modules __pycache__ build
dist .venv venv reports notes fixtures runs state proxy ops.
A token is ``[A-Za-z0-9._-]+.<ext>`` — path separators, ``?``, ``#``,
whitespace and commas break tokens, so ``media/hero-poster.jpg`` yields
``hero-poster.jpg`` (never a spurious ``poster.jpg`` substring hit) and
``x.mp4?v=2`` yields ``x.mp4``. Match is exact-token, by BASENAME: any
reference to a basename counts, regardless of the referencing path form
(conservative by design — under-reports orphans, never deletes wrongly;
this CLI reports, it NEVER removes).

Laws (pinned by tests/test_wave260_asset_orphan_cli.py):
  O1 orphan_unreferenced  — basename in NO page and NO data file  -> finding.
  O2 manifest_only        — basename in data (json/js) only, never in
                            html/md -> ADVISORY (asset is staged in a
                            manifest but no page renders it). Advisory
                            severity: does not flip the exit code.

Exit codes (W343/W259 fail-closed convention): 0 = clean, 1 = O1 findings,
2 = InputLaw (repo root missing, zero asset roots exist, zero assets found,
explicit --asset-dir missing/not-a-dir).

Usage::

    python3 scripts/portfolio_asset_orphan_cli.py
    python3 scripts/portfolio_asset_orphan_cli.py --json
    python3 scripts/portfolio_asset_orphan_cli.py --asset-dir media --asset-dir site/media
    python3 scripts/portfolio_asset_orphan_cli.py --md-out r.md --json-out r.json
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

REPO = Path(__file__).resolve().parent.parent

OUT_SCHEMA = "l3-portfolio/asset-orphan/v1"

DEFAULT_ASSET_DIRS = ("media", "site/media", "assets/img")

MEDIA_EXTS = ("mp4", "webm", "mov", "mkv", "avi", "jpg", "jpeg", "png",
              "webp", "avif", "gif", "ico", "svg")

PAGE_GLOBS = (".html", ".md")
DATA_SUFFIXES = (".json", ".js")

SKIP_DIRS = frozenset((".git", "node_modules", "__pycache__", "build",
                       "dist", ".venv", "venv", "reports", "notes",
                       "fixtures", "runs", "state", "proxy", "ops"))

MAX_REF_BYTES = 5 * 1024 * 1024  # corpus guard; live corpus is far below

_TOKEN_RE = re.compile(
    r"[A-Za-z0-9._-]+\.(?:%s)" % "|".join(MEDIA_EXTS), re.I)


def _rel(p: Path, repo: Path) -> str:
    try:
        return str(p.relative_to(repo))
    except ValueError:
        return str(p)


def collect_assets(repo: Path, asset_dirs: List[str]) -> Tuple[List[Path], List[str]]:
    """Sorted asset files under existing roots; (files, missing_or_skipped_roots)."""
    found: List[Path] = []
    absent: List[str] = []
    seen_roots: Set[Path] = set()
    for d in asset_dirs:
        root = (repo / d).resolve()
        if root in seen_roots:
            continue
        seen_roots.add(root)
        if not root.is_dir():
            absent.append(d)
            continue
        for f in root.rglob("*"):
            if f.is_file() and f.suffix.lower().lstrip(".") in MEDIA_EXTS:
                found.append(f)
    return sorted(found, key=lambda p: _rel(p, repo)), absent


def build_reference_index(repo: Path) -> Tuple[Set[str], Set[str], Dict[str, int]]:
    """(page_tokens, data_tokens, stats) from the html/md + json/js corpus."""
    page_tokens: Set[str] = set()
    data_tokens: Set[str] = set()
    stats = {"page_files": 0, "data_files": 0, "skipped_large": 0}
    for f in sorted(repo.rglob("*")):
        if not f.is_file():
            continue
        parts = f.relative_to(repo).parts
        if any(part in SKIP_DIRS for part in parts[:-1]):
            continue
        suffix = f.suffix.lower()
        if suffix in PAGE_GLOBS:
            surface = "page"
        elif suffix in DATA_SUFFIXES:
            surface = "data"
        else:
            continue
        try:
            if f.stat().st_size > MAX_REF_BYTES:
                stats["skipped_large"] += 1
                continue
            text = f.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if surface == "page":
            stats["page_files"] += 1
            bucket = page_tokens
        else:
            stats["data_files"] += 1
            bucket = data_tokens
        for m in _TOKEN_RE.finditer(text):
            bucket.add(m.group(0).lower())
    return page_tokens, data_tokens, stats


def analyze(repo: Path, asset_dirs: List[str]
            ) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], Dict[str, Any]]:
    """(O1 findings, O2 advisories, census). InputLaw raises ValueError."""
    root = repo.resolve()
    if not root.is_dir():
        raise ValueError("repo root is not a directory: %s" % repo)
    assets, absent_roots = collect_assets(root, asset_dirs)
    if absent_roots and len(absent_roots) == len(asset_dirs):
        raise ValueError("no asset root exists: %s" % ", ".join(absent_roots))
    if not assets:
        raise ValueError("zero media assets under: %s"
                         % ", ".join(d for d in asset_dirs if d not in absent_roots))
    page_tokens, data_tokens, stats = build_reference_index(root)
    findings: List[Dict[str, Any]] = []
    advisories: List[Dict[str, Any]] = []
    referenced = 0
    for f in assets:
        base = f.name.lower()
        rel = _rel(f, root)
        if base in page_tokens:
            referenced += 1
            continue
        if base in data_tokens:
            advisories.append({
                "law": "O2", "kind": "manifest_only", "asset": rel,
                "bytes": f.stat().st_size,
                "detail": "basename in json/js only — staged in a manifest/"
                          "island, no html/md page references it"})
            continue
        findings.append({
            "law": "O1", "kind": "orphan_unreferenced", "asset": rel,
            "bytes": f.stat().st_size,
            "detail": "basename found in no html/md page and no json/js data file"})
    findings.sort(key=lambda x: x["asset"])
    advisories.sort(key=lambda x: x["asset"])
    census = {
        "assets": len(assets), "referenced": referenced,
        "orphan_count": len(findings), "manifest_only_count": len(advisories),
        "orphan_bytes": sum(x["bytes"] for x in findings),
        "absent_asset_roots": absent_roots,
        "page_files": stats["page_files"], "data_files": stats["data_files"],
        "skipped_large": stats["skipped_large"],
        "page_tokens": len(page_tokens), "data_tokens": len(data_tokens),
    }
    return findings, advisories, census


def render_md(payload: Dict[str, Any]) -> str:
    c = payload["census"]
    lines = [
        "# Portfolio asset orphan report",
        "",
        "|census|value|",
        "|---|---|",
        "|assets scanned|%d|" % c["assets"],
        "|referenced (html/md)|%d|" % c["referenced"],
        "|O1 orphan_unreferenced|%d (%.1f MiB)|"
        % (c["orphan_count"], c["orphan_bytes"] / 1048576.0),
        "|O2 manifest_only advisories|%d|" % c["manifest_only_count"],
        "|corpus| %d html/md + %d json/js files |"
        % (c["page_files"], c["data_files"]),
        "",
        "## O1 orphans (findings)",
        "",
    ]
    if not payload["findings"]:
        lines.append("None.")
    for x in payload["findings"]:
        lines.append("- `%s` (%d B) — %s" % (x["asset"], x["bytes"], x["detail"]))
    lines += ["", "## O2 manifest-only (advisories)", ""]
    if not payload["advisories"]:
        lines.append("None.")
    for x in payload["advisories"]:
        lines.append("- `%s` (%d B) — %s" % (x["asset"], x["bytes"], x["detail"]))
    lines.append("")
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", default=str(REPO))
    ap.add_argument("--asset-dir", action="append", dest="asset_dirs",
                    help="repeatable; defaults to %s" % list(DEFAULT_ASSET_DIRS))
    ap.add_argument("--json", action="store_true", help="print JSON payload")
    ap.add_argument("--md-out", help="write Markdown report to path")
    ap.add_argument("--json-out", help="write JSON payload to path")
    args = ap.parse_args(argv)
    repo = Path(args.repo)
    asset_dirs = args.asset_dirs or list(DEFAULT_ASSET_DIRS)
    try:
        findings, advisories, census = analyze(repo, asset_dirs)
    except ValueError as exc:
        print("INPUT-LAW: %s" % exc, file=sys.stderr)
        return 2
    payload = {"schema": OUT_SCHEMA, "repo": repo.resolve().name,
               "asset_dirs": sorted(asset_dirs), "census": census,
               "findings": findings, "advisories": advisories}
    md = render_md(payload)
    if args.md_out:
        Path(args.md_out).write_text(md, encoding="utf-8")
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(payload, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    if args.json:
        print(json.dumps(payload, indent=1, sort_keys=True))
    else:
        print(md, end="" if md.endswith("\n") else "\n")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
