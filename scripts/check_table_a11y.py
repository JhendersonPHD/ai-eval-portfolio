#!/usr/bin/env python3
"""check_table_a11y.py - table caption/scope accessibility audit
(Wave 341, 2026-12-22).

Scope: every ``*.html`` directly under ``--site`` (default ``<repo>/site``;
the same site-root convention as check_anchor_jsonld.py and
check_fragment_targets.py). Read-only, pure stdlib, deterministic (findings
sorted by page, rule, detail).

THREE rules (all move the exit code; tables are located as
``<table ...> ... </table>`` spans, first-close-wins - the corpus has no
nested tables):

 T1 ``table_missing_label`` - a ``<table>`` with NO ``<caption>`` child AND
    no ``aria-label`` / ``aria-labelledby`` on the table open tag. Screen
    readers announce an unlabelled table as "table" with nothing to say.
    Sources: wsu.edu tables-and-accessibility, dequeuniversity
    checklists/web/tables, getwcag.com fake-caption (search_hub 2026-12-22).
 T2 ``th_missing_scope`` - every ``<th>`` must carry ``scope=`` (row / col /
    rowgroup / colgroup); an unscoped header cell leaves the reader to guess
    the axis. Same sources.
 T3 ``labelledby_target_missing`` - a table ``aria-labelledby="a b"`` whose
    referenced id(s) do not exist in the page (resolution law, mirrors the
    W340 fragment audit).

Exit-code law (fail-closed, W262 builder convention):
  0 clean | 1 violations found | 2 usage or IO error.

CLI:
  check_table_a11y.py [--site SITE] [--json] [--md] [--quiet]
    --json   machine report on stdout (schema l3-portfolio/table-a11y/v1)
    --md     write reports/table-a11y-audit.{md,json} under the repo root,
             print the md path
    --quiet  suppress the human stdout line
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/table-a11y/v1"

TABLE_OPEN_RE = re.compile(r"<table\b([^>]*)>", re.I)
TABLE_CLOSE_RE = re.compile(r"</table\s*>", re.I)
CAPTION_RE = re.compile(r"<caption\b", re.I)
TH_RE = re.compile(r"<th\b([^>]*)>", re.I)
SCOPE_RE = re.compile(r"\bscope\s*=", re.I)
ARIA_LABEL_RE = re.compile(r"\baria-label\s*=\s*(\"[^\"]*\"|'[^']*')", re.I)
ARIA_LABELLEDBY_RE = re.compile(r"\baria-labelledby\s*=\s*(\"[^\"]*\"|'[^']*')", re.I)
ID_RE = re.compile(r"""\bid\s*=\s*("([^"]*)"|'([^']*)')""", re.I)


def _attr(m: re.Match) -> str:
    return m.group(2) if m.group(2) is not None else m.group(3)


def extract_ids(html_text: str) -> list[str]:
    return [_attr(m) for m in ID_RE.finditer(html_text)]


def table_spans(html_text: str) -> list[tuple[int, int, str]]:
    """(open_start, close_end, open_attrs) for every <table> span."""
    spans = []
    for m in TABLE_OPEN_RE.finditer(html_text):
        close = TABLE_CLOSE_RE.search(html_text, m.end())
        end = close.end() if close else len(html_text)
        spans.append((m.start(), end, m.group(1)))
    return spans


def audit_page(path: Path, site: Path) -> dict:
    try:
        html_text = path.read_text(encoding="utf-8")
    except OSError as exc:  # fail-closed
        return {"page": str(path.relative_to(site.parent)), "error": str(exc)}
    page = str(path.relative_to(site.parent))
    id_set = set(extract_ids(html_text))
    findings: list[dict] = []

    for k, (start, end, attrs) in enumerate(table_spans(html_text), start=1):
        block = html_text[start:end]
        has_label = bool(ARIA_LABEL_RE.search(attrs)) or bool(
            ARIA_LABELLEDBY_RE.search(attrs))
        if not has_label and not CAPTION_RE.search(block):
            snippet = re.sub(r"\s+", " ", attrs.strip())[:60]
            findings.append({
                "page": page, "rule": "table_missing_label",
                "detail": f"table #{k} has no caption/aria-label (attrs: {snippet or 'none'})",
            })
        for j, th in enumerate(TH_RE.finditer(block), start=1):
            if not SCOPE_RE.search(th.group(1)):
                findings.append({
                    "page": page, "rule": "th_missing_scope",
                    "detail": f"table #{k} th #{j} has no scope attribute",
                })
        lm = ARIA_LABELLEDBY_RE.search(attrs)
        if lm:
            for ref in lm.group(1).strip("'\"").split():
                if ref not in id_set:
                    findings.append({
                        "page": page, "rule": "labelledby_target_missing",
                        "detail": f'table #{k} aria-labelledby references missing id="{ref}"',
                    })

    findings.sort(key=lambda f: (f["page"], f["rule"], f["detail"]))
    return {"page": page, "findings": findings,
            "tables": len(table_spans(html_text)),
            "th_tags": len(TH_RE.findall(html_text))}


def build_report(site: Path) -> dict:
    if not site.is_dir():
        raise SystemExit(f"rc2: site dir missing: {site}")
    pages = sorted(site.glob("*.html"))
    if not pages:
        raise SystemExit(f"rc2: no *.html pages under {site}")
    results = [audit_page(p, site) for p in pages]
    errors = [r for r in results if "error" in r]
    if errors:
        raise SystemExit(f"rc2: unreadable page: {errors[0]['error']}")
    findings = [f for r in results for f in r["findings"]]
    return {
        "schema": SCHEMA,
        "site": str(site),
        "pages_scanned": len(pages),
        "pages": [r["page"] for r in results],
        "tables_total": sum(r["tables"] for r in results),
        "th_tags_total": sum(r["th_tags"] for r in results),
        "findings": findings,
        "counts": {
            "table_missing_label": sum(1 for f in findings if f["rule"] == "table_missing_label"),
            "th_missing_scope": sum(1 for f in findings if f["rule"] == "th_missing_scope"),
            "labelledby_target_missing": sum(1 for f in findings if f["rule"] == "labelledby_target_missing"),
        },
    }


def render_md(report: dict) -> str:
    lines = [
        "# Table caption/scope a11y audit",
        "",
        f"- schema: `{report['schema']}`",
        f"- pages scanned: {report['pages_scanned']} "
        f"(tables={report['tables_total']}, th={report['th_tags_total']})",
        f"- findings: {len(report['findings'])} "
        f"(table_missing_label={report['counts']['table_missing_label']}, "
        f"th_missing_scope={report['counts']['th_missing_scope']}, "
        f"labelledby_target_missing={report['counts']['labelledby_target_missing']})",
        "",
    ]
    if report["findings"]:
        lines += ["## Findings", ""]
        for f in report["findings"]:
            lines.append(f"- `{f['page']}` **{f['rule']}** - {f['detail']}")
        lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    default_site = Path(__file__).resolve().parent.parent / "site"
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--site", default=str(default_site))
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--md", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)
    site = Path(args.site)
    try:
        report = build_report(site)
    except SystemExit as exc:
        print(str(exc), file=sys.stderr)
        return 2
    rc = 1 if report["findings"] else 0
    if args.json:
        print(json.dumps(report, indent=1, sort_keys=False))
    if args.md:
        outdir = site.parent / "reports"
        outdir.mkdir(parents=True, exist_ok=True)
        md_path = outdir / "table-a11y-audit.md"
        md_path.write_text(render_md(report), encoding="utf-8")
        (outdir / "table-a11y-audit.json").write_text(
            json.dumps(report, indent=1) + "\n", encoding="utf-8")
        if not args.quiet:
            print(md_path)
    elif not args.json and not args.quiet:
        print(f"pages={report['pages_scanned']} tables={report['tables_total']} "
              f"th={report['th_tags_total']} findings={len(report['findings'])} rc={rc}")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
