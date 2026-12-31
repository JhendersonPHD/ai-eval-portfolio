#!/usr/bin/env python3
"""Markdown link rel=noopener & scheme audit (stdlib-only, air-gap).

Wave 338 (2026-12-22) — scans every ``*.md`` file under the repo root and
audits the outbound-link contract of the portfolio's markdown corpus
(README, docs/, notes/, runs/, reports/). Two link surfaces are collected
per file, fenced code blocks (``` / ~~~) excluded:

  * markdown links / images  ``[text](url "title")`` and ``![alt](url)``
    (angle-bracket ``(<url>)`` and bare-url forms);
  * raw HTML anchors         ``<a ... target="_blank" rel="...">`` —
    the only surface where ``target``/``rel`` can appear inside markdown.

Laws (each finding carries its kind):
  M1 blank_missing_noopener  — an HTML anchor with ``target="_blank"``
                              (quoted, single-quoted, or unquoted, any
                              case) whose ``rel`` is missing or whose rel
                              tokens contain neither ``noopener`` nor
                              ``noreferrer`` (noreferrer implies noopener
                              in every modern engine, so it satisfies the
                              law). Grounding: MDN ``a``-element reference
                              + the react-markdown / streamlit rel="noopener
                              noreferrer" issues (wave-338 search_hub).
  M2 unsafe_javascript_scheme
                          — a link URL whose scheme is ``javascript:``
                            (case-insensitive, leading whitespace
                            tolerated). Markdown cannot express rel, so a
                            javascript: href is an inline-script leak.
  M3 unsafe_http_scheme  — a link URL whose scheme is plain ``http:``
                            (non-TLS). ``https:``, ``mailto:``, ``tel:``,
                            ``data:``, protocol-relative ``//``, and
                            relative/fragment URLs are all safe.

Markdown cards + JSON audit are written to ``reports/`` next to the CLI.
Exit codes: 0 = clean corpus, 2 = findings, 1 = usage/IO error.
Deterministic + offline: findings sorted by (file, line, kind, detail);
stdlib only, no network, no browser.

Pure functions (``classify_scheme``, ``rel_has_noopener``, ``iter_links``,
``audit``, ``render_md``) are importable for pytest pins
(see ``test_md_link_rel_audit.py``).
"""
from __future__ import annotations

import argparse
import bisect
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Tuple

SCHEMA_ID = "l3-portfolio/md-link-rel/v1"
REPO = Path(__file__).resolve().parent.parent
LAW_KINDS = ("M1", "M2", "M3")

# Fenced code block toggle: ``` or ~~~ run of >=3 at line start.
_FENCE_RE = re.compile(r"^\s*(?P<fence>`{3,}|~{3,})")

# Raw HTML <a ...> tags (multi-line tolerant; (?<![\w-]) style boundaries
# are unnecessary because '<a' already cannot be a suffix of an identifier
# that matters here, but word-boundary on tag name keeps <abbr>/<aside> out).
_HTML_A_RE = re.compile(r"<a(?=[\s>/])[a-z0-9:_-]*(?![\w-])[^>]*>", re.I | re.S)

# Attribute value: double-quoted | single-quoted | bare token.
# (?<![\w-]) boundary so data-target / xrel do NOT register.
_ATTR_RE = re.compile(
    r"(?<![\w-])(href|target|rel)\s*=\s*(?:\"([^\"]*)\"|'([^']*)'|([^\s>]*))",
    re.I,
)

# Markdown link/image: [text](url) with optional title; images carry a
# leading '!'. Angle-bracket target form <url> is preferred over bare.
_MD_LINK_RE = re.compile(r"!?\[(?:[^\[\]]*)\]\(\s*(?:<([^>]*)>|([^()\s]+))")


def _attr_value(tag: str, name: str) -> Optional[str]:
    """Value of the FIRST occurrence of attribute ``name`` in a tag, or None."""
    for m in _ATTR_RE.finditer(tag):
        if m.group(1).lower() == name:
            # group(2)=double-quoted, (3)=single-quoted, (4)=bare token
            for g in (2, 3, 4):
                if m.group(g) is not None:
                    return m.group(g)
    return None


def classify_scheme(url: str) -> Optional[str]:
    """'javascript' | 'http' | None for a link URL. None = safe surface."""
    u = (url or "").strip().lower()
    if u.startswith("javascript:"):
        return "javascript"
    if u.startswith("http:"):
        return "http"
    return None


def rel_has_noopener(rel: Optional[str]) -> bool:
    """True iff rel tokens contain noopener or noreferrer (case-insensitive)."""
    if not rel:
        return False
    toks = {t for t in rel.lower().split()}
    return "noopener" in toks or "noreferrer" in toks


def _line_of(text: str, line_starts: List[int], pos: int) -> int:
    """1-based line number of character offset ``pos``."""
    return bisect.bisect_right(line_starts, pos)


def iter_links(text: str) -> Iterator[Tuple[int, str, str, Optional[str], Optional[str]]]:
    """Yield (char_pos, surface, url, target, rel) for every audited link.

    surface: 'md' (markdown link/image) or 'html' (raw <a> tag).
    target/rel are None for markdown links (they carry no rel surface).
    Fenced code block content is skipped entirely.
    """
    lines = text.split("\n")
    # Fenced-code exclusion: collect char spans covered by fences.
    in_fence = False
    fence_char = ""
    fence_start = 0
    fenced_spans: List[Tuple[int, int]] = []
    pos = 0
    for ln in lines:
        m = _FENCE_RE.match(ln)
        if m:
            f = m.group("fence")
            if not in_fence:
                in_fence = True
                fence_char = f[0]
                fence_start = pos
            elif f[0] == fence_char:
                in_fence = False
                fenced_spans.append((fence_start, pos + len(ln) + 1))
        pos += len(ln) + 1
    if in_fence:  # unterminated fence: rest of file is fenced
        fenced_spans.append((fence_start, pos))

    def _in_fence(p: int) -> bool:
        return any(a <= p < b for a, b in fenced_spans)

    for m in _HTML_A_RE.finditer(text):
        if _in_fence(m.start()):
            continue
        href = _attr_value(m.group(0), "href")
        target = _attr_value(m.group(0), "target")
        rel = _attr_value(m.group(0), "rel")
        yield (m.start(), "html", href or "", target, rel)
    for m in _MD_LINK_RE.finditer(text):
        if _in_fence(m.start()):
            continue
        url = m.group(1) if m.group(1) is not None else (m.group(2) or "")
        yield (m.start(), "md", url.strip(), None, None)


def _iter_md_files(root: Path) -> List[Path]:
    return sorted(
        p for p in root.rglob("*.md")
        if not any(part.startswith(".") for part in p.relative_to(root).parts)
    )


def audit(root: Path) -> dict:
    findings: List[Dict[str, Any]] = []
    files_scanned = 0
    md_links = 0
    html_anchors = 0
    for path in _iter_md_files(root):
        files_scanned += 1
        text = path.read_text(encoding="utf-8")
        rel = str(path.relative_to(root))
        line_starts = [0]
        for ln in text.split("\n"):
            line_starts.append(line_starts[-1] + len(ln) + 1)
        for pos, surface, url, target, rel_attr in iter_links(text):
            line = _line_of(text, line_starts, pos)
            if surface == "html":
                html_anchors += 1
                tgt = (target or "").strip().lower()
                if tgt in ("_blank", "blank") and not rel_has_noopener(rel_attr):
                    findings.append({
                        "file": rel, "line": line, "kind": "M1",
                        "detail": (
                            'target="_blank" without rel noopener/noreferrer '
                            f"(href={url!r}, rel={rel_attr!r})"
                        ),
                    })
            else:
                md_links += 1
            scheme = classify_scheme(url)
            if scheme == "javascript":
                findings.append({
                    "file": rel, "line": line, "kind": "M2",
                    "detail": f"javascript: scheme link ({url!r})",
                })
            elif scheme == "http":
                findings.append({
                    "file": rel, "line": line, "kind": "M3",
                    "detail": f"non-TLS http: scheme link ({url!r})",
                })
    findings.sort(key=lambda f: (f["file"], f["line"], f["kind"], f["detail"]))
    counts = {k: sum(1 for f in findings if f["kind"] == k) for k in LAW_KINDS}
    return {
        "schema": SCHEMA_ID,
        "root": str(root),
        "files_scanned": files_scanned,
        "markdown_links": md_links,
        "html_anchors": html_anchors,
        "findings": findings,
        "counts_by_kind": counts,
    }


def render_md(result: dict) -> str:
    c = result["counts_by_kind"]
    lines = [
        "# Markdown link rel & scheme audit",
        "",
        f"- schema: `{result['schema']}`",
        f"- root: `{result['root']}`",
        f"- files_scanned: {result['files_scanned']}",
        f"- markdown_links: {result['markdown_links']}",
        f"- html_anchors: {result['html_anchors']}",
        f"- findings: {len(result['findings'])} "
        f"(M1 blank_missing_noopener x{c['M1']}, "
        f"M2 unsafe_javascript_scheme x{c['M2']}, "
        f"M3 unsafe_http_scheme x{c['M3']})",
        "",
        "## Findings",
        "",
    ]
    if result["findings"]:
        lines += ["|file|line|kind|detail|", "|---|---|---|---|"]
        for f in result["findings"]:
            lines.append(
                "|{f}|{l}|{k}|{d}|".format(f=f["file"], l=f["line"],
                                           k=f["kind"], d=f["detail"])
            )
    else:
        lines.append("- none")
    lines += [
        "",
        "HEADLINE: " + ("CLEAN" if not result["findings"] else "NOT-CLEAN"),
        "",
    ]
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default=str(REPO),
                    help="repo root to scan for *.md (default: this repo)")
    ap.add_argument("--md", default=str(REPO / "reports" / "md-link-rel-audit.md"))
    ap.add_argument("--json", dest="json_path",
                    default=str(REPO / "reports" / "md-link-rel-audit.json"))
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)
    try:
        result = audit(Path(args.root))
    except OSError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    md_path = Path(args.md)
    json_path = Path(args.json_path)
    md_path.parent.mkdir(parents=True, exist_ok=True)
    md_path.write_text(render_md(result), encoding="utf-8")
    json_path.write_text(
        json.dumps(result, indent=1, sort_keys=True) + "\n", encoding="utf-8"
    )
    if not args.quiet:
        c = result["counts_by_kind"]
        print(
            f"md-link-rel audit: files={result['files_scanned']} "
            f"links={result['markdown_links'] + result['html_anchors']} "
            f"findings={len(result['findings'])} "
            f"(M1 x{c['M1']}, M2 x{c['M2']}, M3 x{c['M3']}) -> "
            f"{'CLEAN' if not result['findings'] else 'NOT-CLEAN'}"
        )
        print(f"wrote {md_path}")
        print(f"wrote {json_path}")
    return 0 if not result["findings"] else 2


if __name__ == "__main__":
    raise SystemExit(main())