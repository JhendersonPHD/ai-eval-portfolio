#!/usr/bin/env python3
"""check_fragment_targets.py - internal anchor & fragment target audit
(Wave 340, 2026-12-22).

Scope: every ``*.html`` directly under ``--site`` (default ``<repo>/site``;
the same site-root convention as check_anchor_jsonld.py). Read-only, pure
stdlib, deterministic (findings sorted by page, rule, fragment).

 LAWS (R1/R2/R3 move the exit code; advisories never move rc - the W262
 warning-vs-violation split):

 R1 ``fragment_target_missing`` - an in-page ``href="#x"`` link whose
    fragment ``x`` has no matching target in the SAME page. Targets are
    ``id="x"`` OR legacy ``<a name="x">`` (browsers resolve both). Exact,
    case-sensitive match; percent-encoded fragments are matched decoded
    too (``#se%C3%A7%C3%A3o`` resolves ``id="seção"``) - W178.
    ``href="#"`` (empty fragment, top-of-page self-link) is skipped.
    Sources: notes.lorens.in/note/html-fragment-links-in-page-navigation,
    redirect.supply/glossary/url-hash (search_hub sweep 2026-12-22).
 R2 ``duplicate_id`` - the same ``id`` emitted 2+ times in one page:
    fragment resolution becomes ambiguous (first-wins in practice, but
    the duplication is a defect worth surfacing). Source: webkit bug
    8522 (fragment navigation with duplicate ids).
 R3 ``cross_page_fragment_unresolved`` - ``href="file.html#x"`` where
    file.html EXISTS next to the source page but carries no ``id="x"``.
    W178: targets resolve PAGE-RELATIVE (subtree-safe) and may be legacy
    name anchors too. When file.html is missing the row is disclosed as
    the advisory ``cross_page_target_missing`` and NEVER moves rc.
 Advisory ``legacy_name_anchor`` - page carries ``<a name=>`` anchors
    (W178, rc-independent): HTML5 prefers id=; surfaced for cleanup.
 Scope ``--subtree SUB`` (W178, repeatable) - also audit site/SUB/*.html
    as sources; the report gains ``scopes`` + ``counts_by_scope``.
 Both quote styles (``"`` / ``'``) are parsed.

Exit-code law (fail-closed, W262 builder convention):
  0 clean | 1 violations found | 2 usage or IO error (site dir missing,
  unreadable page).

CLI:
  check_fragment_targets.py [--site SITE] [--json] [--md] [--quiet]
    --json   machine report on stdout (schema
             l3-portfolio/fragment-targets/v1)
    --md     write reports/fragment-targets-audit.{md,json} under the
             repo root, print the md path
    --quiet  suppress the human stdout line
"""
from __future__ import annotations

import argparse
import json
import re
import sys
REMOTE_RE = re.compile(r"^(https?:|//|data:|mailto:|tel:)", re.I)
from pathlib import Path
from urllib.parse import unquote

SCHEMA = "l3-portfolio/fragment-targets/v2"

ID_RE = re.compile(r"""\bid\s*=\s*("([^"]*)"|'([^']*)')""", re.I)
HREF_RE = re.compile(r"""\bhref\s*=\s*("([^"]*)"|'([^']*)')""", re.I)
ANCHOR_NAME_RE = re.compile(
    r"""<a\b[^>]*?\bname\s*=\s*("([^"]*)"|'([^']*)')""", re.I)


def _attr(m: re.Match) -> str:
    return m.group(2) if m.group(2) is not None else m.group(3)


def extract_ids(html_text: str) -> list[str]:
    return [_attr(m) for m in ID_RE.finditer(html_text)]


def extract_hrefs(html_text: str) -> list[str]:
    return [_attr(m) for m in HREF_RE.finditer(html_text)]


def extract_anchor_names(html_text: str) -> list[str]:
    """W178: legacy <a name="x"> anchors are valid fragment targets."""
    return [_attr(m) for m in ANCHOR_NAME_RE.finditer(html_text)]


def split_fragment(href: str) -> tuple[str, str]:
    """(page_part, fragment) - fragment WITHOUT the leading '#'.

    ``#x`` -> ("", "x"); ``f.html#x`` -> ("f.html", "x"); ``#`` -> ("", "").
    """
    if "#" not in href:
        return href, ""
    page_part, frag = href.split("#", 1)
    return page_part, frag


def _scope_of(path: Path, site: Path) -> str:
    """W178: 'site_root' for direct children, else the first subdir name."""
    rel = path.relative_to(site)
    return "site_root" if len(rel.parts) == 1 else rel.parts[0]


def audit_page(path: Path, site: Path) -> dict:
    scope = _scope_of(path, site)
    try:
        html_text = path.read_text(encoding="utf-8")
    except OSError as exc:  # fail-closed
        return {"page": str(path.relative_to(site.parent)), "error": str(exc),
                "scope": scope}
    page = str(path.relative_to(site.parent))
    ids = extract_ids(html_text)
    names = extract_anchor_names(html_text)
    counts: dict[str, int] = {}
    for i in ids:
        counts[i] = counts.get(i, 0) + 1
    target_set = set(counts) | set(names)  # W178: id= OR legacy <a name=>

    findings: list[dict] = []
    advisories: list[dict] = []
    if names:
        advisories.append({
            "page": page, "rule": "legacy_name_anchor",
            "detail": f"page carries {len(names)} <a name=> anchor(s); "
                      "HTML5 prefers id= (W178 advisory, rc-independent)",
        })

    for href in extract_hrefs(html_text):
        page_part, frag = split_fragment(href)
        if not frag:
            continue  # href="#" or bare page link: nothing to resolve
        frag_c = unquote(frag)  # W178: percent-encoded fragments resolve too
        if not page_part:
            if frag not in target_set and frag_c not in target_set:
                findings.append({
                    "page": page, "rule": "fragment_target_missing",
                    "detail": f'href="#{frag}" has no id="{frag}" in the page',
                })
            continue
        if REMOTE_RE.match(page_part):
            continue  # remote/data/mailto targets: air-gap, never checked
        file_part = page_part.partition("?")[0]  # strip query: index.html?x#y -> index.html
        target = path.parent / file_part  # W178: PAGE-relative (subtree-safe)
        if not target.is_file():
            advisories.append({
                "page": page, "rule": "cross_page_target_missing",
                "detail": f'href="{href}" - target file not found from the page dir',
            })
            continue
        try:
            ttext = target.read_text(encoding="utf-8")
        except OSError:
            advisories.append({
                "page": page, "rule": "cross_page_target_missing",
                "detail": f'href="{href}" - target file unreadable',
            })
            continue
        tset = set(extract_ids(ttext)) | set(extract_anchor_names(ttext))
        if frag not in tset and frag_c not in tset:
            findings.append({
                "page": page, "rule": "cross_page_fragment_unresolved",
                "detail": f'href="{href}" - {page_part} has no id="{frag}"',
            })

    for i, n in sorted(counts.items()):
        if n > 1:
            findings.append({
                "page": page, "rule": "duplicate_id",
                "detail": f'id="{i}" emitted {n}x in the page',
            })

    findings.sort(key=lambda f: (f["page"], f["rule"], f["detail"]))
    advisories.sort(key=lambda a: (a["page"], a["rule"], a["detail"]))
    return {"page": page, "findings": findings, "advisories": advisories,
            "ids": len(ids), "scope": scope}


def build_report(site: Path, subtrees=()) -> dict:
    if not site.is_dir():
        raise SystemExit(f"rc2: site dir missing: {site}")
    pages = sorted(site.glob("*.html"))
    for sub in subtrees:
        pages += sorted(site.glob(f"{sub}/*.html"))
    pages = sorted(set(pages))
    if not pages:
        raise SystemExit(f"rc2: no *.html pages under {site}")
    results = [audit_page(p, site) for p in pages]
    errors = [r for r in results if "error" in r]
    if errors:
        raise SystemExit(f"rc2: unreadable page: {errors[0]['error']}")
    findings = [f for r in results for f in r["findings"]]
    advisories = [a for r in results for a in r["advisories"]]
    scopes: dict[str, int] = {}
    counts_by_scope: dict[str, dict[str, int]] = {}
    for r in results:
        s = r["scope"]
        scopes[s] = scopes.get(s, 0) + 1
        c = counts_by_scope.setdefault(s, {n: 0 for n in (
            "fragment_target_missing", "duplicate_id",
            "cross_page_fragment_unresolved", "cross_page_target_missing",
            "legacy_name_anchor")})
        for f in r["findings"]:
            c[f["rule"]] = c.get(f["rule"], 0) + 1
        for a in r["advisories"]:
            c[a["rule"]] = c.get(a["rule"], 0) + 1
    return {
        "schema": SCHEMA,
        "site": str(site),
        "pages_scanned": len(pages),
        "scopes": scopes,
        "pages": [r["page"] for r in results],
        "findings": findings,
        "advisories": advisories,
        "counts": {
            "fragment_target_missing": sum(1 for f in findings if f["rule"] == "fragment_target_missing"),
            "duplicate_id": sum(1 for f in findings if f["rule"] == "duplicate_id"),
            "cross_page_fragment_unresolved": sum(1 for f in findings if f["rule"] == "cross_page_fragment_unresolved"),
            "cross_page_target_missing": sum(1 for a in advisories if a["rule"] == "cross_page_target_missing"),
            "legacy_name_anchor": sum(1 for a in advisories if a["rule"] == "legacy_name_anchor"),
        },
        "counts_by_scope": counts_by_scope,
        "id_counts": {r["page"]: r["ids"] for r in results},
    }


def render_md(report: dict) -> str:
    counts = report.get("counts", {})
    lines = [
        "# Internal anchor & fragment target audit",
        "",
        f"- schema: `{report['schema']}`",
        f"- pages scanned: {report['pages_scanned']}",
    ]
    scopes = report.get("scopes")
    if scopes:
        lines.append("- scopes: "
                     + ", ".join(f"{k}={v}" for k, v in sorted(scopes.items())))
    lines += [
        f"- findings: {len(report['findings'])} "
        f"(fragment_target_missing={counts.get('fragment_target_missing', 0)}, "
        f"duplicate_id={counts.get('duplicate_id', 0)}, "
        f"cross_page_fragment_unresolved={counts.get('cross_page_fragment_unresolved', 0)})",
        f"- advisories: {len(report['advisories'])} "
        f"(cross_page_target_missing={counts.get('cross_page_target_missing', 0)}, "
        f"legacy_name_anchor={counts.get('legacy_name_anchor', 0)})",
        "",
    ]
    if report["findings"]:
        lines += ["## Findings", ""]
        for f in report["findings"]:
            lines.append(f"- `{f['page']}` **{f['rule']}** - {f['detail']}")
        lines.append("")
    if report["advisories"]:
        lines += ["## Advisories (never move rc)", ""]
        for a in report["advisories"]:
            lines.append(f"- `{a['page']}` {a['rule']} - {a['detail']}")
        lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    default_site = Path(__file__).resolve().parent.parent / "site"
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--site", default=str(default_site))
    ap.add_argument("--subtree", action="append", default=[],
                    help="also audit site/<sub>/*.html as sources (repeatable)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--md", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)
    site = Path(args.site)
    try:
        report = build_report(site, args.subtree)
    except SystemExit as exc:
        print(str(exc), file=sys.stderr)
        return 2
    rc = 1 if report["findings"] else 0
    if args.json:
        print(json.dumps(report, indent=1, sort_keys=False))
    if args.md:
        outdir = site.parent / "reports"
        outdir.mkdir(parents=True, exist_ok=True)
        md_path = outdir / "fragment-targets-audit.md"
        md_path.write_text(render_md(report), encoding="utf-8")
        (outdir / "fragment-targets-audit.json").write_text(
            json.dumps(report, indent=1) + "\n", encoding="utf-8")
        if not args.quiet:
            print(md_path)
    elif not args.json and not args.quiet:
        print(f"pages={report['pages_scanned']} findings={len(report['findings'])} "
              f"advisories={len(report['advisories'])} rc={rc}")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
