#!/usr/bin/env python3
"""check_sitemap_lastmod_sources.py — sitemap lastmod vs SOURCE freshness audit.

Read-only CLI. For every <url> in sitemap.xml it derives the page's source
files, asks git for the latest AUTHOR commit date of those files, and checks
the declared <lastmod> against that derived date. This machine-audits the
W252 fleet rule ("sitemap lastmod dates are derived from git last-commit
dates"): a page whose sources moved but whose lastmod did not is stale to
Google; a lastmod no source can justify is a date a crawler cannot trust.

DIVERGENCE from the three existing sitemap checkers (the overlap is real):
* scripts/check_sitemap_sync.py        owns the coverage diff; never reads dates.
* scripts/check_sitemap_lastmod_parity.py owns date SYNTAX + working-tree
  mtime (L3/L4/L5). mtime is checkout time in a fresh clone; THIS module uses
  git AUTHOR dates instead, so it is clone-stable, and adds the SOURCE set
  (a rebuild of X.html from artifacts X.json must bump lastmod via the .json).
* scripts/check_video_sitemap.py       owns the <video:video> extension.

Pure stdlib. Read-only: the only subprocess is `git log` (no writes, no
fetch, no network). Findings laws:

  F1 lastmod_stale          <lastmod> earlier than max(author_date) over the
                            page's source set — sources changed, sitemap lied.
  F2 lastmod_unsupported    <lastmod> later than every source date AND later
                            than max(author_date) over ALL tracked files
                            (nothing in the repo was committed that late).
  F3 source_untracked       the page file itself is not tracked by git — the
                            derived date is unavailable (recorded, not fatal).
  F4 entry_unresolved       <loc> does not map under the site root or fails to
                            parse as a date (parity CLI owns syntax detail;
                            this is the bail-out path for THIS audit).

Exit codes (repo convention): 0 clean, 1 findings, 2 usage error.

Usage:
  /usr/bin/python3 scripts/check_sitemap_lastmod_sources.py [--site DIR]
      [--sitemap FILE] [--json] [--out MD] [--exts csv] [--exclude glob,..]
      [--stem-grouping/--no-stem-grouping] [--grace N] [--today YYYY-MM-DD]
"""
from __future__ import annotations

import argparse
import fnmatch
import json
import re
import subprocess
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET

SCHEMA = "w2027.sitemap-lastmod-sources.v1"
SM_NS = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
DEFAULT_EXTS = "html,htm,json,md,csv,tsv,yaml,yml,txt"
DEFAULT_EXCLUDES = ("*/tests/*", "*/test_*", "*/vendor/*", "*/.git/*",
                    "*/node_modules/*", "**/README*", "**/LICENSE*")


def parse_w3c_date(raw: str) -> Optional[date]:
    """YYYY-MM-DD or full W3C datetime; None when unparseable."""
    raw = (raw or "").strip()
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})(?:[T ]\d{2}:\d{2}(?::\d{2})?"
                 r"(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?)?$", raw)
    if not m:
        return None
    try:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


def loc_to_rel(loc: str, base: Optional[str]) -> Optional[str]:
    """Map an absolute <loc> to a site-relative posix path."""
    parts = urlsplit(loc)
    path = parts.path or "/"
    if base and parts.netloc and not path.startswith(base):
        return None
    if base:
        path = path[len(base):] or "/"
    path = path.lstrip("/")
    if path in ("", "/"):
        return "index.html"
    if path.endswith("/"):
        return path + "index.html"
    return path


def _git(repo: Path, args: List[str]) -> Optional[str]:
    try:
        proc = subprocess.run(["git", "-C", str(repo)] + args,
                              capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    return proc.stdout


def tracked_files(repo: Path) -> Optional[List[str]]:
    out = _git(repo, ["ls-files"])
    return None if out is None else [x for x in out.splitlines() if x]


def author_dates(repo: Path, paths: List[str]) -> Optional[Dict[str, date]]:
    """Latest author date per path via ONE `git log` (clone-stable).

    Returns None when git is unavailable. Uncommitted/untracked paths simply
    get no entry (their newest recorded change may predate the commit or be
    absent entirely).
    """
    if not paths:
        return {}
    out = _git(repo, ["log", "--no-renames", "--date=short",
                      "--pretty=format:%ad%x09%H", "--name-only", "--",
                      *paths])
    if out is None:
        return None
    latest: Dict[str, date] = {}
    cur: Optional[date] = None
    for line in out.splitlines():
        if not line.strip():
            continue
        if "\t" in line and line.split("\t", 1)[0].count("-") == 2:
            ds, _sha = line.split("\t", 1)
            try:
                cur = datetime.strptime(ds, "%Y-%m-%d").date()
            except ValueError:
                cur = None
            continue
        if cur is not None and line not in latest:
            # git log walks newest-first: first sighting is the latest date.
            latest[line] = cur
    return latest


def sources_for(rel: str, files: List[str], exts: List[str],
                excludes: List[str], stem_grouping: bool) -> Tuple[List[str], bool]:
    """Source set for a page: the page itself + same-stem content siblings.

    Returns (sources, page_tracked). Page file missing from `files` -> the
    F3 path. Excludes drop non-content sources (tests, vendor, READMEs).
    """
    page_tracked = rel in files
    sources = [rel] if page_tracked else []
    if stem_grouping:
        stem = re.sub(r"\.html?$", "", rel)
        stem_dir = stem.rsplit("/", 1)[0] if "/" in stem else ""
        stem_base = stem.rsplit("/", 1)[-1]
        for f in files:
            if f == rel:
                continue
            ext = f.rsplit(".", 1)[-1].lower() if "." in f else ""
            if ext not in exts:
                continue
            fdir = f.rsplit("/", 1)[0] if "/" in f else ""
            fbase = re.sub(r"\.[^.]+$", "", f.rsplit("/", 1)[-1])
            if fdir == stem_dir and fbase == stem_base:
                sources.append(f)
    sources = [s for s in sources
               if not any(fnmatch.fnmatch(s, pat) for pat in excludes)]
    return sources, page_tracked


def audit(site: Path, sitemap: Optional[Path] = None, *,
          exts: Optional[List[str]] = None,
          excludes: Optional[List[str]] = None,
          stem_grouping: bool = True, grace: int = 0,
          today: Optional[str] = None) -> Dict:
    """Run the audit; returns the JSON payload. Never writes anything."""
    site = site.resolve()
    sm = sitemap or (site / "sitemap.xml")
    exts = exts or DEFAULT_EXTS.split(",")
    excludes = list(excludes) if excludes is not None else list(DEFAULT_EXCLUDES)
    findings: List[Dict[str, str]] = []
    rows: List[Dict] = []

    def add(law: str, key: str, detail: str) -> None:
        findings.append({"law": law, "loc": key, "detail": detail})

    if not sm.is_file():
        add("F4", str(sm), "sitemap file not found")
        return _payload(site, sm, [], findings, 0, today)
    if not (site / ".git").exists() and _git(site, ["rev-parse", "--git-dir"]) is None:
        add("F4", str(site), "site root is not inside a git repository")
        return _payload(site, sm, [], findings, 0, today)
    try:
        root = ET.parse(sm).getroot()
    except ET.ParseError as exc:
        add("F4", str(sm), f"XML does not parse: {exc}")
        return _payload(site, sm, [], findings, 0, today)

    files = tracked_files(site)
    if (_git(site, ["rev-parse", "--is-shallow-repository"]) or "").strip() == "true":
        add("F4", str(site), "shallow clone: author dates collapse to the tip "
            "commit; refusing to audit (fetch full history first)")
        return _payload(site, sm, [], findings, 0, today)
    if files is None:
        add("F4", str(site), "git ls-files failed; cannot derive source dates")
        return _payload(site, sm, [], findings, 0, today)
    repo = site
    dates = author_dates(repo, files)
    if dates is None:
        add("F4", str(site), "git log failed; cannot derive source dates")
        return _payload(site, sm, [], findings, 0, today)
    repo_max = max(dates.values()) if dates else None
    ref = parse_w3c_date(today) if today else date.fromtimestamp(
        sm.stat().st_mtime)

    entries = [e for e in root if e.tag.split("}")[-1] == "url"]
    for entry in entries:
        def _txt(name):
            el = entry.find(SM_NS + name)
            if el is None:
                el = entry.find(name)
            return (el.text or "").strip() if el is not None and el.text else None
        loc = _txt("loc") or ""
        lm_raw = _txt("lastmod")
        if not loc or not loc.startswith(("http://", "https://")):
            add("F4", loc or "(no loc)", "<loc> missing/not absolute")
            continue
        rel = loc_to_rel(loc, None)
        page = site / rel
        if lm_raw is None:
            add("F4", loc, "no <lastmod>; parity CLI owns the missing-date law")
            continue
        lm = parse_w3c_date(lm_raw)
        if lm is None:
            add("F4", loc, f"<lastmod> {lm_raw!r} unparseable")
            continue
        if not page.is_file():
            add("F4", loc, f"no file under site root for path {rel}")
            continue
        sources, tracked = sources_for(rel, files, exts, excludes,
                                       stem_grouping)
        if not tracked:
            add("F3", loc, f"page {rel} is not tracked by git")
            rows.append({"loc": loc, "rel": rel, "lastmod": lm.isoformat(),
                         "sources": [], "source_max": None, "status": "untracked"})
            continue
        src_dates = [dates[s] for s in sources if s in dates]
        src_max = max(src_dates) if src_dates else None
        row = {"loc": loc, "rel": rel, "lastmod": lm.isoformat(),
               "sources": sorted(sources),
               "source_max": src_max.isoformat() if src_max else None,
               "status": "ok"}
        if src_max and lm + timedelta(days=grace) < src_max:
            add("F1", loc,
                f"latest source commit {src_max.isoformat()} is newer than "
                f"<lastmod> {lm.isoformat()} — {rel} depends on "
                f"{[s for s in sources if dates.get(s) == src_max]}")
            row["status"] = "stale"
        elif repo_max and lm > repo_max:
            add("F2", loc,
                f"<lastmod> {lm.isoformat()} is after the newest commit in "
                f"the repo ({repo_max.isoformat()}) — nothing to support it")
            row["status"] = "unsupported"
        elif lm > ref:
            add("F2", loc, f"<lastmod> {lm.isoformat()} is in the future")
            row["status"] = "unsupported"
        rows.append(row)

    findings.sort(key=lambda f: (f["law"], f["loc"], f["detail"]))
    return _payload(site, sm, rows, findings, len(entries), today,
                    repo_max=repo_max)


def _payload(site, sm, rows, findings, urls, today, repo_max=None):
    by_law: Dict[str, int] = {}
    for f in findings:
        by_law[f["law"]] = by_law.get(f["law"], 0) + 1
    return {"schema": SCHEMA, "site": str(site), "sitemap": str(sm),
            "urls": urls, "repo_latest_commit": repo_max.isoformat() if repo_max else None,
            "today": today, "entries": rows, "findings": findings,
            "finding_count": len(findings), "by_law": dict(sorted(by_law.items())),
            "clean": not findings}


def render_md(payload: Dict) -> str:
    lines = ["# Sitemap lastmod vs source-freshness audit", "",
             f"- sitemap: `{payload['sitemap']}`",
             f"- site root: `{payload['site']}`",
             f"- urls audited: {payload['urls']} · newest repo commit: "
             f"{payload['repo_latest_commit']}",
             f"- findings: {payload['finding_count']}", "",
             "| law | count |", "|---|---|"]
    for law, count in payload["by_law"].items():
        lines.append(f"| `{law}` | {count} |")
    lines += ["", "## Findings", ""]
    if not payload["findings"]:
        lines.append("- none")
    for f in payload["findings"]:
        lines.append(f"- `{f['law']}` — **{f['loc']}**: {f['detail']}")
    stale = [e for e in payload["entries"] if e["status"] != "ok"]
    if stale:
        lines += ["", "## Non-ok entries", "",
                  "| rel | lastmod | source_max | status |", "|---|---|---|---|"]
        for e in stale:
            lines.append(f"| `{e['rel']}` | {e['lastmod']} | "
                         f"{e['source_max']} | {e['status']} |")
    lines.append("")
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--site", default=None, help="site dir (default: ../site)")
    ap.add_argument("--sitemap", default=None, help="sitemap path override")
    ap.add_argument("--exts", default=DEFAULT_EXTS,
                    help="comma list of content source extensions")
    ap.add_argument("--exclude", action="append", default=None,
                    help="fnmatch patterns replacing DEFAULT_EXCLUDES")
    ap.add_argument("--no-stem-grouping", action="store_true",
                    help="page file only; skip same-stem source pairing")
    ap.add_argument("--grace", type=int, default=0,
                    help="days of slack before F1 fires")
    ap.add_argument("--today", default=None, help="reference date YYYY-MM-DD "
                    "(default: sitemap mtime date — deterministic runs)")
    ap.add_argument("--json", action="store_true", help="payload to stdout")
    ap.add_argument("--out", default=None, help="write Markdown report here")
    args = ap.parse_args(argv)
    site = Path(args.site) if args.site else Path(__file__).resolve().parent.parent / "site"
    payload = audit(site, Path(args.sitemap) if args.sitemap else None,
                    exts=args.exts.split(","),
                    excludes=args.exclude, stem_grouping=not args.no_stem_grouping,
                    grace=args.grace, today=args.today)
    if args.json:
        print(json.dumps(payload, indent=1, sort_keys=True))
    else:
        print(render_md(payload))
    if args.out:
        Path(args.out).write_text(render_md(payload), encoding="utf-8")
    return 0 if payload["clean"] else 1


if __name__ == "__main__":
    sys.exit(main())
