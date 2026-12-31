#!/usr/bin/env python3
"""check_resume_print_budget.py - page-budget & orphan checker for the
print-resume artefacts (Wave 339, 2026-12-22).

Scope: every ``runs/resume-print/*.html`` under ``--root`` (the generated
single-file print CVs from tools/build_resume_print_html.py - zero-CDN,
one inline <style>, @page A4). Read-only, pure stdlib, deterministic.

THREE rules (P1/P2 move the exit code; P3 is advisory, disclosed, never
moves rc - the same warning-vs-violation split as the W262 builder):

 P1 ``break_inside_missing`` - the print scope (every inline <style>
    body; the resume artefacts are single-file so there are no linked
    sheets) declares NO ``break-inside: avoid`` (nor the legacy
    ``page-break-inside: avoid``) covering an ATOMIC block the page
    actually emits (``article``, ``.skill-group``). ``<section>`` is a
    flow container by design (it spans pages; P2 governs it) and is
    NOT checked here. A block without the rule splits across the page
    break and orphans its tail. Source: stackoverflow.com/questions/
    34534231 (break-inside:avoid keeps a card on one page) + the W339
    search-hub sweep (w3docs.com/learn-css/page-break, w3school.com.cn/
    cssref/pr_page-break-inside.asp).
 P2 ``oversized_section`` - a section's MEASURED print-height estimate
    exceeds the one-page budget. Estimator constants (documented, no
    wall clock, byte-identical reruns):
      * usable height  = 297mm (A4) - 2 x 18mm (@page margin) = 261mm
      * LINE_MM        = 4.2   (11pt x ~1.4 leading ~ 15.4px ~ 4.07mm;
                                4.2 is the conservative rounded value)
      * PAGE_LINES     = floor(261 / 4.2) = 62 lines per printed page
      * CHARS_PER_LINE = 95    (178mm usable width at 11pt ~ 1.9mm/char)
    Section height estimates: summary = 1 header + ceil(chars/95);
    experience/education = 1 header + per entry (2 lines for role/org +
    dates, + ceil(bullet_chars/95) per bullet, + 1 spacer line);
    skills = 1 header + per group (1 + ceil((name+items chars)/95)).
    A section whose estimate > PAGE_LINES is oversized: it MUST split,
    so either the builder adds a break hint or the profile shrinks.
 P3 ``widows_orphans_missing`` (ADVISORY) - the print scope never
    declares ``orphans:``/``widows:`` (the line-level anti-orphan pair;
    source: dawwerni.com print-CSS cheat sheet, w3docs page-break).
    Disclosed in ``advisories``; NEVER moves rc.

Exit-code law (fail-closed, W262 builder convention):
  0 clean | 1 violations found | 2 usage or IO error (scope dir missing,
  unreadable page).

CLI:
  check_resume_print_budget.py [--root ROOT] [--json] [--md] [--quiet]
    --json   machine report on stdout (schema
             l3-portfolio/resume-print-budget/v1)
    --md     write reports/resume-print-budget-audit.{md,json} under
             the root, print the md path
    --quiet  suppress the human stdout line
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/resume-print-budget/v1"

LINE_MM = 4.2
PAGE_LINES = 62  # floor(261 / 4.2)
CHARS_PER_LINE = 95

BLOCK_TAGS = ("article",)  # atomic cards only; <section> is a flow
                           # container governed by P2 (oversized_section)
BLOCK_CLASSES = ("skill-group",)

STYLE_RE = re.compile(r"<style[^>]*>(.*?)</style>", re.S | re.I)
BREAK_RE = re.compile(r"break-inside\s*:\s*avoid|page-break-inside\s*:\s*avoid", re.I)
ORPHAN_RE = re.compile(r"\bornphans\s*:|\bwidows\s*:", re.I)
COMMENT_RE = re.compile(r"/\*.*?\*/", re.S)

SECTION_HEAD_RE = re.compile(r"<h2[^>]*>(.*?)</h2>", re.S | re.I)
ARTICLE_RE = re.compile(r"<article[^>]*>(.*?)</article>", re.S | re.I)
BULLET_RE = re.compile(r"<li[^>]*>(.*?)</li>", re.S | re.I)
TAG_STRIP_RE = re.compile(r"<[^>]+>")


def _text(frag: str) -> str:
    return TAG_STRIP_RE.sub(" ", frag).strip()


def style_bodies(html_text: str) -> list[str]:
    return STYLE_RE.findall(html_text)


def has_break_rule(css: str) -> bool:
    return bool(BREAK_RE.search(COMMENT_RE.sub("", css)))


def has_orphan_rule(css: str) -> bool:
    return bool(ORPHAN_RE.search(COMMENT_RE.sub("", css)))


def selectors_covering(css: str, tag: str, cls: str) -> bool:
    """True if any declaration block in the CSS covers the element.

    Covers: the exact tag selector, ``*`` wildcard, the ``.cls`` class
    selector (when cls given), or a comma-list containing any of those.
    Deliberately conservative: only break-inside declarations count.
    """
    for block in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
        sel, body = block[0], block[1]
        if not BREAK_RE.search(body):
            continue
        for part in sel.split(","):
            part = part.strip().lower()
            if part == "*" or part == tag or (cls and part == f".{cls}"):
                return True
    return False


def emit_blocks(html_text: str) -> list[tuple[str, str]]:
    """(tag, cls) pairs of emitted atomic block elements, deduped."""
    out: list[tuple[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for tag in BLOCK_TAGS:
        for m in re.finditer(rf"<{tag}\b([^>]*)>", html_text, re.I):
            attrs = m.group(1)
            cm = re.search(r'class\s*=\s*"([^"]*)"', attrs, re.I)
            cls = ""
            if cm:
                for c in cm.group(1).lower().split():
                    if c in BLOCK_CLASSES:
                        cls = c
                        break
            if (tag, cls) not in seen:
                seen.add((tag, cls))
                out.append((tag, cls))
    low = html_text.lower()
    covered = {c for (_, c) in seen if c}
    for cls in BLOCK_CLASSES:
        if cls not in covered and (f'class="{cls}"' in low or f'class="{cls} ' in low):
            seen.add(("", cls))
            out.append(("", cls))
    return out


def estimate_section_lines(title: str, frag: str) -> int:
    """MEASURED print-height estimate for one section fragment (lines)."""
    t = _text(title)
    lines = 1  # the h2 header
    tl = t.lower()
    if "summary" in tl:
        lines += max(1, math.ceil(len(_text(frag)) / CHARS_PER_LINE))
        return lines
    if "experience" in tl or "employment" in tl:
        for art in ARTICLE_RE.findall(frag):
            lines += 2  # role/org + dates
            for b in BULLET_RE.findall(art):
                lines += max(1, math.ceil(len(_text(b)) / CHARS_PER_LINE))
            lines += 1  # spacer
        return lines
    if "education" in tl:
        for art in ARTICLE_RE.findall(frag):
            lines += 3  # 2 content + 1 spacer
        return lines
    if "skill" in tl:
        chars = len(t)
        for art in ARTICLE_RE.findall(frag) or re.findall(r"<li[^>]*>(.*?)</li>", frag, re.S | re.I):
            chars += len(_text(art))
        lines += 1 + math.ceil(chars / CHARS_PER_LINE)
        return lines
    # generic fallback: treat the whole fragment as prose
    lines += max(1, math.ceil(len(_text(frag)) / CHARS_PER_LINE))
    return lines


def split_sections(html_text: str) -> list[tuple[str, str]]:
    """(title, fragment) per <section>…</section>; title = first <h2>."""
    out: list[tuple[str, str]] = []
    for m in re.finditer(r"<section\b[^>]*>(.*?)</section>", html_text, re.S | re.I):
        frag = m.group(1)
        hm = SECTION_HEAD_RE.search(frag)
        out.append((_text(hm.group(1)) if hm else "(untitled)", frag))
    return out


def audit_page(path: Path, root: Path) -> dict:
    try:
        html_text = path.read_text(encoding="utf-8")
    except OSError as exc:  # fail-closed
        return {"page": str(path.relative_to(root)), "error": str(exc)}
    findings: list[dict] = []
    advisories: list[dict] = []
    css_all = "\n".join(style_bodies(html_text))
    page = str(path.relative_to(root))

    for tag, cls in emit_blocks(html_text):
        if not has_break_rule(css_all) or not selectors_covering(css_all, tag, cls):
            findings.append({
                "page": page, "rule": "break_inside_missing",
                "line": None,
                "detail": f"<{tag or cls}> emitted but the print scope has no "
                          f"break-inside:avoid covering it",
            })
    sections = split_sections(html_text)
    est_lines = {}
    for title, frag in sections:
        est = estimate_section_lines(title, frag)
        est_lines[title] = est
        if est > PAGE_LINES:
            findings.append({
                "page": page, "rule": "oversized_section", "line": None,
                "detail": f"section '{title}' est {est} lines > budget "
                          f"{PAGE_LINES} (one A4 page) - must split or shrink",
            })
    if css_all and not has_orphan_rule(css_all):
        advisories.append({
            "page": page, "rule": "widows_orphans_missing", "line": None,
            "detail": "print scope declares no orphans:/widows: line control",
        })
    findings.sort(key=lambda f: (f["page"], f["rule"], str(f["detail"])))
    advisories.sort(key=lambda a: (a["page"], a["rule"], str(a["detail"])))
    return {"page": page, "findings": findings, "advisories": advisories,
            "sections": len(sections), "est_lines": est_lines}


def build_report(root: Path) -> dict:
    scope = root / "runs" / "resume-print"
    if not scope.is_dir():
        raise SystemExit(f"rc2: scope dir missing: {scope}")
    pages = sorted(scope.glob("*.html"))
    if not pages:
        raise SystemExit(f"rc2: no *.html pages under {scope}")
    results = [audit_page(p, root) for p in pages]
    errors = [r for r in results if "error" in r]
    if errors:
        raise SystemExit(f"rc2: unreadable page: {errors[0]['error']}")
    findings = [f for r in results for f in r["findings"]]
    advisories = [a for r in results for a in r["advisories"]]
    return {
        "schema": SCHEMA,
        "root": str(root),
        "pages_scanned": len(pages),
        "pages": [r["page"] for r in results],
        "findings": findings,
        "advisories": advisories,
        "counts": {
            "break_inside_missing": sum(1 for f in findings if f["rule"] == "break_inside_missing"),
            "oversized_section": sum(1 for f in findings if f["rule"] == "oversized_section"),
            "widows_orphans_missing": len(advisories),
        },
        "budget": {"page_lines": PAGE_LINES, "line_mm": LINE_MM,
                   "chars_per_line": CHARS_PER_LINE, "usable_mm": 261},
        "section_estimates": {r["page"]: r["est_lines"] for r in results},
    }


def render_md(report: dict) -> str:
    lines = [
        "# Resume print page-budget & orphan audit",
        "",
        f"- schema: `{report['schema']}`",
        f"- pages scanned: {report['pages_scanned']}",
        f"- findings: {len(report['findings'])} "
        f"(break_inside_missing={report['counts']['break_inside_missing']}, "
        f"oversized_section={report['counts']['oversized_section']})",
        f"- advisories: {len(report['advisories'])} "
        f"(widows_orphans_missing={report['counts']['widows_orphans_missing']})",
        f"- page budget: {report['budget']['page_lines']} lines "
        f"({report['budget']['usable_mm']}mm / {report['budget']['line_mm']}mm)",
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
    lines += ["## Section estimates (lines)", ""]
    for page, ests in sorted(report["section_estimates"].items()):
        for t, n in sorted(ests.items(), key=lambda kv: (-kv[1], kv[0])):
            lines.append(f"- `{page}` '{t}': {n}")
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    default_root = Path(__file__).resolve().parent.parent
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default=str(default_root))
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--md", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)
    root = Path(args.root)
    try:
        report = build_report(root)
    except SystemExit as exc:
        print(str(exc), file=sys.stderr)
        return 2
    rc = 1 if report["findings"] else 0
    if args.json:
        print(json.dumps(report, indent=1, sort_keys=False))
    if args.md:
        outdir = root / "reports"
        outdir.mkdir(parents=True, exist_ok=True)
        md_path = outdir / "resume-print-budget-audit.md"
        md_path.write_text(render_md(report), encoding="utf-8")
        (outdir / "resume-print-budget-audit.json").write_text(
            json.dumps(report, indent=1) + "\n", encoding="utf-8")
        if not args.quiet:
            print(md_path)
    elif not args.json and not args.quiet:
        print(f"pages={report['pages_scanned']} findings={len(report['findings'])} "
              f"advisories={len(report['advisories'])} rc={rc}")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
