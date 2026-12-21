#!/usr/bin/env python3
"""Wave 177 (2026-12-21) — static HTML accessibility heading-order & landmark
auditor CLI.

The portfolio ships ~50 hand-written site/*.html pages. Screen-reader users
navigate by heading outline and landmark regions, so every page must hold
ALL of the following, checked offline without a browser:

  H1 single <h1>   — exactly one <h1> per page: `h1_missing` when zero,
                     `h1_multiple` when >1. Native HTML first ("no ARIA is
                     better than bad ARIA", aria-patterns rule of thumb).
  H2 non-skipping  — in document order each heading must be at the same or
  hierarchy          one deeper level than its immediate predecessor
                     (`heading_skip` on a 2+ level jump, e.g. h1->h3).
                     Rises (h3->h2) are always legal. When the page has NO
                     <h1> at all, the outline root is unresolvable and the
                     skip law defers to `h1_missing` (no double flag).
  H3 landmarks     — `<main>` (or role="main") exactly once
                     (`main_missing` / `main_multiple`); `<nav>` (or
                     role="navigation") at least once (`nav_missing`).
                     Multiple navs are legal (site nav + footer nav).

Laws follow the axe-core / Deque heading-order rule and the a11y-llm-eval
report ("Don't skip heading levels", unique landmark names):
<https://microsoft.github.io/a11y-llm-eval-report/index.html> and
<https://craigabbott.co.uk/blog/deque-axe-assistant-first-impressions/>;
this CLI is the offline static face of those rules (stdlib html.parser,
CDATA-safe: headings/landmarks inside <script>/<style>/comments never count).

Deterministic: findings sorted by (file, kind, detail, line).
Exit codes: `0` = no violations, `2` = violations found, `1` = usage / IO
error (a missing site dir is an ERROR, never a silent pass).
Offline: stdlib only, no network, no browser, no writes (read-only law).
Importable pure functions for pytest pins: `audit_html`, `check_file`,
`collect_targets`, `run_audit`, `main`
(see test_check_a11y_headings_pins.py).
"""

from __future__ import annotations

import argparse
import json
import sys
from html.parser import HTMLParser
from pathlib import Path

SCHEMA = "l3-portfolio/a11y-headings/v1"

_HEADING_LEVELS = {"h1": 1, "h2": 2, "h3": 3, "h4": 4, "h5": 5, "h6": 6}


class _A11yParser(HTMLParser):
    """Collect the heading outline (level, line) + landmark counts."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.headings: list[tuple[int, int]] = []
        self.main = 0
        self.nav = 0

    def handle_starttag(self, tag, attrs) -> None:
        a = dict(attrs)
        line = self.getpos()[0]
        level = _HEADING_LEVELS.get(tag)
        if level is not None:
            self.headings.append((level, line))
        elif tag == "main" or a.get("role") == "main":
            self.main += 1
        elif tag == "nav" or a.get("role") == "navigation":
            self.nav += 1


def audit_html(text: str) -> list[dict]:
    """Audit one HTML document -> sorted findings [{kind, detail, line}]."""
    p = _A11yParser()
    p.feed(text)
    p.close()
    findings: list[dict] = []
    levels = [level for level, _ in p.headings]
    n_h1 = levels.count(1)
    if n_h1 == 0:
        findings.append({"kind": "h1_missing",
                         "detail": "no <h1> in document", "line": None})
    elif n_h1 > 1:
        first_line = next(ln for lv, ln in p.headings if lv == 1)
        findings.append({"kind": "h1_multiple",
                         "detail": f"{n_h1} <h1> elements", "line": first_line})
    if n_h1 > 0:
        prev = levels[0]  # outline root = first heading; rises always legal
        for level, line in p.headings[1:]:
            if level > prev + 1:
                findings.append({"kind": "heading_skip",
                                 "detail": f"h{prev}->h{level}", "line": line})
            prev = level
    if p.main == 0:
        findings.append({"kind": "main_missing",
                         "detail": "no <main> / role=main landmark",
                         "line": None})
    elif p.main > 1:
        findings.append({"kind": "main_multiple",
                         "detail": f"{p.main} <main> landmarks", "line": None})
    if p.nav == 0:
        findings.append({"kind": "nav_missing",
                         "detail": "no <nav> / role=navigation landmark",
                         "line": None})
    findings.sort(key=lambda v: (v["kind"], v["detail"], v["line"] or 0))
    return findings


def collect_targets(site: Path,
                    files: list[Path] | None = None) -> list[Path]:
    """Explicit --files win; otherwise rglob site/*.html, hidden dirs skipped."""
    if files:
        return sorted(p for p in files if p.is_file())
    if not site.is_dir():
        raise NotADirectoryError(f"site dir not found: {site}")
    return sorted(
        p for p in site.rglob("*.html")
        if not any(part.startswith(".") for part in p.relative_to(site).parts)
    )


def check_file(path: Path, site: Path | None = None) -> tuple[str, list[dict]]:
    """Audit one file -> (display label, findings). IO errors propagate (rc 1)."""
    text = path.read_text(encoding="utf-8", errors="replace")
    label = str(path)
    if site is not None:
        try:
            label = str(path.relative_to(site))
        except ValueError:
            label = str(path)
    return label, audit_html(text)


def run_audit(site: Path, files: list[Path] | None = None):
    """Audit every target -> (files_scanned, findings sorted by file first)."""
    n_files = 0
    findings: list[dict] = []
    for p in collect_targets(site, files):
        n_files += 1
        label, fs = check_file(p, None if files else site)
        for v in fs:
            findings.append({"file": label, **v})
    findings.sort(
        key=lambda v: (v["file"], v["kind"], v["detail"], v["line"] or 0))
    return n_files, findings


def _report(n_files: int, findings: list[dict], as_json: bool) -> None:
    summary: dict[str, int] = {}
    for v in findings:
        summary[v["kind"]] = summary.get(v["kind"], 0) + 1
    if as_json:
        print(json.dumps({
            "schema": SCHEMA,
            "files_scanned": n_files,
            "violation_count": len(findings),
            "summary": dict(sorted(summary.items())),
            "violations": findings,
        }, indent=2, ensure_ascii=True))
        return
    for v in findings:
        at = f"@{v['line']}" if v["line"] else ""
        print(f"{v['file']}: {v['kind']} {v['detail']}{at}")
    tail = "" if summary else " / clean"
    print(f"{n_files} files scanned / {len(findings)} violations{tail}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Static HTML accessibility heading-order & landmark "
                    "auditor (single h1, non-skipping hierarchy, main/nav "
                    "landmarks; rc 0 clean / 2 violations / 1 error).")
    ap.add_argument("--site", type=Path, default=Path("site"),
                    help="site root to walk (default: site)")
    ap.add_argument("--files", type=Path, nargs="*", default=None,
                    help="explicit HTML files (overrides the --site walk)")
    ap.add_argument("--json", action="store_true", dest="as_json",
                    help="machine-readable reporter on stdout")
    args = ap.parse_args(argv)
    try:
        n_files, findings = run_audit(args.site, args.files)
    except OSError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    _report(n_files, findings, args.as_json)
    return 2 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
