#!/usr/bin/env python3
"""check_print_css_coverage.py — page x sheet print-coverage ledger.

Offline, stdlib-only, no clock: byte-deterministic Markdown + JSON for the
same input. Builds the site-wide stylesheet graph (every <link rel=stylesheet>
and local @import chain, cycle-safe BFS in document order — the W340 resolver
convention) and answers the question NO sibling answers: WHICH sheet provides
each page's @media print rules, to WHOM each print-carrying sheet is spoken,
and which print rules are UNREACHABLE because of media routing. Schema
l3-portfolio/print-css-coverage/v1.

DEDUP (read before writing; every sibling stays in force):
  * check_print_css.py (W262, extended W336/W340) is the per-page print
    QUALITY audit: print_media_missing, break-inside coverage of
    break-critical classes, chrome suppression (display:none), @page margin.
    It resolves link+import chains ONLY to concatenate bodies and never
    records WHOSE body contributed, never looks at a sheet the pages do not
    link, and treats every media attribute that is not all/print as simply
    skipped — a sheet carrying @media print rules behind media="screen"
    (dead print code) vanishes silently. Its default scope is
    case-studies/*.html with a non-recursive --scope all.
  * check_style_dark_contrast.py (W164 lineage) reads @media print :root
    overrides for theme resolution only; portfolio_css_second_tier_weight
    (W327) and the css-var ledger (W338) skip print blocks on purpose.
  NO tool keeps the coverage ledger itself: sheet->pages provenance,
  orphan print sheets, screen-routed dead print rules, or pages covered
  only via a shared sheet (whose change silently reprints 100+ pages).
  That ledger is shipped here.

Laws (finding = exit-code-affecting):
  P1 page_print_uncovered  the page's reachable print scope — inline
     <style> blocks + linked sheets whose media list applies to print +
     their local @import closures — contains zero @media print rules.
  P2 print_source_dead     the page HAS @media print rules, but every
     source providing them is unreachable in print (media list excludes
     print, e.g. media="screen"): the rules exist in the editor, not on
     paper. The print-eligible parse follows CSS: a bare media feature,
     "all", "print", "not screen" all apply to print; "not print" does
     not (MDN CSS printing guide / @media rule reference).
Advisories (rc-neutral census; --strict-advisories promotes):
  A1 orphan_print_sheet    a *.css under the root carrying @media print
     rules that NO page in scope links AND no reachable import chain
     imports — dead print code shipped to nobody.
  A2 dead_media_sheet      per page x source: a print-carrying sheet (or
     inline body's sheet sibling) routed away from print; feeds P2,
     recorded even when the page is covered elsewhere.
  A3 missing_sheet_link    a local <link>/@import target absent on disk
     (coverage may depend on a phantom asset; disclosed, never fatal —
     same doctrine as check_print_css.py external_sheets_missing).
  A4 shared_sheet_only     the page has NO inline print rules and is
     covered only through linked/imported sheets: its print rendering
     changes whenever a shared sheet is edited.

Remote/data URLs are skipped at every level (air-gap: no fetch). site/page
.html is NEVER scanned (mission lock) and never counted. Deterministic:
files sorted, findings/advisories sorted, JSON keys sorted, no clock, no
network. Exit code: 0 clean, 1 findings (or promoted advisories), 2 usage/IO.

Usage::

    python3 scripts/check_print_css_coverage.py
    python3 scripts/check_print_css_coverage.py --root site \\
        --md-out /tmp/pcc.md --json-out /tmp/pcc.json
    python3 scripts/check_print_css_coverage.py --strict-advisories
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

REPO = Path(__file__).resolve().parent.parent
DEFAULT_ROOT = REPO / "site"
SCHEMA = "l3-portfolio/print-css-coverage/v1"
EXCLUDE_NAMES = {"page.html"}

REMOTE_SCHEMES = ("http://", "https://", "//", "data:")
HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
CSS_COMMENT_RE = re.compile(r"/\*.*?\*/", re.S)
STYLE_BLOCK_RE = re.compile(r"<style\b[^>]*>(.*?)</style>", re.I | re.S)
LINK_SHEET_RE = re.compile(r"<link\b[^>]*>", re.I)
HREF_ATTR_RE = re.compile(r"\bhref\s*=\s*[\"']([^\"']+)[\"']", re.I)
MEDIA_ATTR_RE = re.compile(r"\bmedia\s*=\s*[\"']([^\"']+)[\"']", re.I)
REL_ATTR_RE = re.compile(r"\brel\s*=\s*[\"']([^\"']*)[\"']", re.I)
MEDIA_BLOCK_RE = re.compile(r"@media\b([^{}]*)\{", re.I)
IMPORT_STMT_RE = re.compile(
    r"@import\s+(?:url\(\s*(?P<urlq>['\"][^'\"]+['\"]|[^'\")]+?)\s*\)"
    r"|(?P<bareq>[\"'][^\"']+[\"']))[^;]*;",
    re.I,
)


def _media_applies_to_print(prelude: str) -> bool:
    """CSS media-list law: a comma-separated list applies to print when ANY
    query does. A query with no explicit type (bare feature, e.g.
    '(min-width: 700px)') or type all/print (with optional 'only') applies;
    'not <type>' inverts, so 'not screen' APPLIES to print and 'not print'
    does not; a plain 'screen' (or any other non-print type) does not."""
    for query in prelude.split(","):
        toks = [t.lower() for t in query.strip().split() if t.lower() != "only"]
        if not toks:
            continue
        if toks[0] == "not":
            if len(toks) > 1 and toks[1] in ("print", "all"):
                continue  # 'not print' / 'not all' never apply
            return True   # 'not screen' etc. DO apply to print
        if toks[0].startswith("("):
            return True   # media feature only -> applies to every media type
        if toks[0] in ("all", "print"):
            return True
    return False


def _block_end(text: str, brace_at: int) -> int:
    """Index just past the '}' closing the '{' at ``brace_at`` (or len)."""
    depth = 0
    i = brace_at
    n = len(text)
    while i < n:
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    return n


def print_blocks(css: str) -> List[int]:
    """1-based line numbers (in ``css``) of every print-eligible @media
    block. Comments blanked first; nested @media/@page ignored — presence
    at any depth inside a print-eligible prelude is what counts."""
    clean = CSS_COMMENT_RE.sub("", css)
    lines: List[int] = []
    for m in MEDIA_BLOCK_RE.finditer(clean):
        end = _block_end(clean, m.end() - 1)
        inner = clean[m.end():max(m.end(), end - 1)]
        if not _media_applies_to_print(m.group(1)):
            continue
        if not inner.strip():
            continue  # empty @media print {} declares no rules
        lines.append(clean[:m.start()].count("\n") + 1)
    return lines


def _resolve_href(href: str, base_dir: Path, root: Path) -> Path:
    """Same convention as check_print_css.py W340: strip ?/# suffixes,
    root-relative against the site root, else against the importer's dir."""
    rel = re.split(r"[?#]", href, 1)[0]
    if rel.startswith("/"):
        return (root / rel.lstrip("/")).resolve()
    return (base_dir / rel).resolve()


class SheetCache:
    """Parse each sheet at most once per run; text, print lines, imports."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self._info: Dict[Path, dict] = {}

    def info(self, path: Path) -> dict:
        if path in self._info:
            return self._info[path]
        info = {"text": "", "lines": [], "imports": [], "missing": False}
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            info["missing"] = True
            self._info[path] = info
            return info
        info["lines"] = print_blocks(text)
        clean = CSS_COMMENT_RE.sub("", text)
        for im in IMPORT_STMT_RE.finditer(clean):
            imp = (im.group("urlq") or im.group("bareq")).strip().strip("\"'")
            if not imp or imp.startswith(REMOTE_SCHEMES):
                continue
            info["imports"].append((imp, _resolve_href(imp, path.parent,
                                                       self.root)))
        self._info[path] = info
        return info

    def closure_print_lines(self, path: Path) -> List[Tuple[Path, int]]:
        """(sheet, line) for every print block at or under ``path`` via the
        local import closure (cycle-safe, document order)."""
        out: List[Tuple[Path, int]] = []
        seen: set = set()
        work = [path]
        while work:
            cur = work.pop(0)
            if cur in seen:
                continue
            seen.add(cur)
            i = self.info(cur)
            if i["missing"]:
                continue
            for ln in i["lines"]:
                out.append((cur, ln))
            work.extend(dst for _, dst in i["imports"])
        return out


def _page_assets(stripped_html: str) -> List[Tuple[str, str, bool]]:
    """[(href, media_attr_or_empty, media_applies_to_print)] for every
    <link rel~=stylesheet> with a local href, in document order."""
    out: List[Tuple[str, str, bool]] = []
    for m in LINK_SHEET_RE.finditer(stripped_html):
        tag = m.group(0)
        rel = REL_ATTR_RE.search(tag)
        if not rel or "stylesheet" not in rel.group(1).lower().split():
            continue
        href_m = HREF_ATTR_RE.search(tag)
        if not href_m:
            continue
        href = href_m.group(1).strip()
        if not href or href.startswith(REMOTE_SCHEMES):
            continue
        media_m = MEDIA_ATTR_RE.search(tag)
        media = media_m.group(1) if media_m else ""
        applies = _media_applies_to_print(media) if media else True
        out.append((href, media, applies))
    return out


def audit_page(page: Path, root: Path, cache: SheetCache) -> dict:
    rel = page.relative_to(root).as_posix()
    html = page.read_text(encoding="utf-8")
    stripped = HTML_COMMENT_RE.sub("", html)
    findings: List[dict] = []
    advisories: List[dict] = []

    inline_lines: List[int] = []
    for m in STYLE_BLOCK_RE.finditer(stripped):
        offset = stripped[:m.start(1)].count("\n")
        for ln in print_blocks(m.group(1)):
            inline_lines.append(offset + ln)

    reachable: List[Tuple[Path, int]] = []   # (sheet, line) usable in print
    dead: List[Tuple[str, str]] = []         # (href, media) print rules lost
    missing: List[str] = []                  # hrefs absent on disk
    for href, media, applies in _page_assets(stripped):
        target = _resolve_href(href, page.parent, root)
        if cache.info(target)["missing"]:
            missing.append(href)
            continue
        blocks = cache.closure_print_lines(target)
        if not blocks:
            continue
        if applies:
            reachable.extend(blocks)
        else:
            dead.append((href, media))

    has_print = bool(inline_lines or reachable)
    if not has_print and dead:
        findings.append({"page": rel, "law": "P2_print_source_dead",
                         "line": 0,
                         "detail": "only print-carrying sources routed away "
                                   "from print: "
                                   + ", ".join(f"{h} (media={md})"
                                               for h, md in dead)})
    elif not has_print and not dead:
        findings.append({"page": rel, "law": "P1_page_print_uncovered",
                         "line": 0,
                         "detail": "no @media print rules in inline <style> "
                                   "or any reachable linked/imported sheet"})
    if not inline_lines and reachable:
        providers = sorted({p.relative_to(root).as_posix()
                            for p, _ in reachable})
        advisories.append({"page": rel, "law": "A4_shared_sheet_only",
                           "line": 0,
                           "detail": "covered only via sheets: "
                                     + ", ".join(providers)})
    for href, md in dead:
        advisories.append({"page": rel, "law": "A2_dead_media_sheet",
                           "line": 0,
                           "detail": f"{href} carries @media print rules but "
                                     f"media=\"{md}\" never applies in print"})
    for href in missing:
        advisories.append({"page": rel, "law": "A3_missing_sheet_link",
                           "line": 0,
                           "detail": f"stylesheet href absent on disk: {href}"})

    if inline_lines and reachable:
        status = "covered_inline_and_sheet"
    elif inline_lines:
        status = "covered_inline"
    elif reachable:
        status = "covered_sheet"
    elif dead:
        status = "dead_routes_only"
    else:
        status = "uncovered"
    return {"rel": rel, "status": status,
            "inline": inline_lines,
            "sheets": sorted({p.relative_to(root).as_posix()
                              for p, _ in reachable}),
            "first_print_line": min(inline_lines, default=0),
            "findings": findings, "advisories": advisories}


def summarize(root: Path) -> dict:
    root = Path(root).resolve()  # sheet paths resolve(); keep one coordinate system
    pages = sorted(p for p in root.rglob("*.html")
                   if p.name not in EXCLUDE_NAMES)
    cache = SheetCache(root)
    findings: List[dict] = []
    advisories: List[dict] = []
    pages_out: List[dict] = []
    reached: set = set()
    linked_direct: Dict[Path, int] = {}
    imported_by: Dict[Path, int] = {}

    for page in pages:
        rec = audit_page(page, root, cache)
        findings.extend(rec["findings"])
        advisories.extend(rec["advisories"])
        stripped = HTML_COMMENT_RE.sub(
            "", page.read_text(encoding="utf-8"))
        for href, _media, applies in _page_assets(stripped):
            target = _resolve_href(href, page.parent, root)
            reached.add(target)
            if applies:
                linked_direct[target] = linked_direct.get(target, 0) + 1
                for imp_href, dst in cache.info(target)["imports"]:
                    reached.add(dst)
                    imported_by[dst] = imported_by.get(dst, 0) + 1
        pages_out.append({"page": rec["rel"], "status": rec["status"],
                          "inline_print_blocks": len(rec["inline"]),
                          "print_sheets": rec["sheets"]})

    sheets_out: List[dict] = []
    for css in sorted(root.rglob("*.css")):
        info = cache.info(css)
        if info["missing"]:
            continue
        rel = css.relative_to(root).as_posix()
        n_links = linked_direct.get(css, 0)
        n_imports = imported_by.get(css, 0)
        sheets_out.append({"sheet": rel, "print_blocks": len(info["lines"]),
                           "first_print_line": min(info["lines"], default=0),
                           "linked_by_pages": n_links,
                           "imported_by_sheets": n_imports})
        if info["lines"] and css not in reached:
            advisories.append({"page": rel, "law": "A1_orphan_print_sheet",
                               "line": min(info["lines"]),
                               "detail": f"{len(info['lines'])} @media print "
                                         "block(s) in a sheet no page links "
                                         "or imports"})

    findings.sort(key=lambda d: (d["page"], d["law"], d["line"], d["detail"]))
    advisories.sort(key=lambda d: (d["page"], d["law"], d["line"], d["detail"]))
    by_law: Dict[str, int] = {}
    for d in findings:
        by_law[d["law"]] = by_law.get(d["law"], 0) + 1
    by_adv: Dict[str, int] = {}
    for d in advisories:
        by_adv[d["law"]] = by_adv.get(d["law"], 0) + 1
    statuses: Dict[str, int] = {}
    for p in pages_out:
        statuses[p["status"]] = statuses.get(p["status"], 0) + 1
    summary = {
        "html_pages": len(pages),
        "css_files": len(sheets_out),
        "css_with_print_rules": sum(1 for s in sheets_out
                                    if s["print_blocks"]),
        "pages_covered": sum(1 for p in pages_out if p["status"].startswith(
            "covered")),
        "pages_uncovered": statuses.get("uncovered", 0),
        "pages_dead_routes": statuses.get("dead_routes_only", 0),
        "findings": len(findings), "advisories": len(advisories),
        "by_law": by_law, "by_advisory": by_adv, "by_status": statuses,
        "clean": not findings,
    }
    return {"schema": SCHEMA, "root": root.as_posix(), "summary": summary,
            "findings": findings, "advisories": advisories,
            "pages": pages_out, "sheets": sheets_out}


def render_md(payload: dict) -> str:
    s = payload["summary"]
    total = s["html_pages"]
    pct = 100.0 * s["pages_covered"] / total if total else 0.0
    out = [f"# Print-CSS coverage ledger — {payload['root']}", "",
           f"Pages: {total} ({s['pages_covered']} covered, "
           f"{pct:.1f}%) · css: {s['css_files']} "
           f"({s['css_with_print_rules']} carry @media print) · "
           f"findings: {s['findings']} · advisories: {s['advisories']}", ""]
    if payload["findings"]:
        out += ["## Findings", "", "|page|law|detail|", "|---|---|---|"]
        out += [f"|{d['page']}|{d['law']}|{d['detail']}|"
                for d in payload["findings"]]
        out.append("")
    else:
        out += ["No findings: every page's reachable print scope carries "
                "at least one @media print rule and no print-carrying "
                "source is routed away from print.", ""]
    if payload["advisories"]:
        out += ["## Advisories", "", "|page|line|law|detail|",
                "|---|---|---|---|"]
        out += [f"|{d['page']}|{d['line']}|{d['law']}|{d['detail']}|"
                for d in payload["advisories"]]
        out.append("")
    out += ["## Page ledger", "", "|page|status|inline blocks|sheets|",
            "|---|---|---|---|"]
    out += [f"|{p['page']}|{p['status']}|{p['inline_print_blocks']}|"
            + ", ".join(p["print_sheets"]) + "|" for p in payload["pages"]]
    out += ["", "## Sheet ledger (print-carrying only)", "",
            "|sheet|print blocks|first line|linked by|imported by|",
            "|---|---|---|---|---|"]
    out += [f"|{x['sheet']}|{x['print_blocks']}|{x['first_print_line']}|"
            f"{x['linked_by_pages']}|{x['imported_by_sheets']}|"
            for x in payload["sheets"] if x["print_blocks"]]
    out += ["", "## Law reference", "",
            "P1 page_print_uncovered (finding; no reachable @media print)",
            "P2 print_source_dead (finding; only media-routed-away print "
            "sources)",
            "A1 orphan_print_sheet · A2 dead_media_sheet · A3 "
            "missing_sheet_link · A4 shared_sheet_only (advisories)", ""]
    return "\n".join(out)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(
        description="print-CSS page x sheet coverage ledger (P1-P2/A1-A4)")
    ap.add_argument("--root", default=str(DEFAULT_ROOT))
    ap.add_argument("--md-out", default=None)
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--strict-advisories", action="store_true")
    args = ap.parse_args(argv)
    root = Path(args.root)
    if not root.is_dir():
        print(f"print-cov InputLaw: root missing: {root}", file=sys.stderr)
        return 2
    scanned = [p for p in root.rglob("*.html")
               if p.name not in EXCLUDE_NAMES]
    if not scanned:
        print(f"print-cov InputLaw: no scannable *.html under {root}",
              file=sys.stderr)
        return 2
    payload = summarize(root)
    if args.strict_advisories and payload["advisories"]:
        payload["summary"]["findings"] = len(payload["findings"]) + \
            len(payload["advisories"])
        payload["summary"]["clean"] = False
    md = render_md(payload)
    if args.md_out:
        Path(args.md_out).write_text(md, encoding="utf-8")
    else:
        print(md)
    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(payload, indent=2, sort_keys=True) + "\n",
            encoding="utf-8")
    s = payload["summary"]
    gate = s["findings"] > 0
    print(f"print-cov: pages={s['html_pages']} covered={s['pages_covered']} "
          f"css={s['css_files']} css_print={s['css_with_print_rules']} "
          f"findings={s['findings']} advisories={s['advisories']} "
          f"rc={1 if gate else 0}")
    return 1 if gate else 0


if __name__ == "__main__":
    sys.exit(main())
