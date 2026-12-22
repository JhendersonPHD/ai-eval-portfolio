#!/usr/bin/env python3
r"""check_html_heading_order.py — HTML heading-order debt linter + dry-run patcher (HTML -> MD).

The HTML sibling of ``check_md_anchors.py`` (w348). For every HTML file it finds
two heading-order DEBT classes and emits ONE Markdown remediation report with a
dry-run unified diff of the proposed patch:

  * SKIPPED-LEVEL — a heading whose level jumps more than one BELOW the previous
    heading's (already-remediated) level, e.g. ``h1`` then ``h3`` skips ``h2``.
  * DUPLICATE-H1 — more than one ``<h1>`` in a document; the first H1 is the page
    title, every later H1 is demoted to ``<h2>``.

Heading-order law (WCAG 2.x SC 1.3.1 / WAI-ARIA; accessknight.com/wcag/
heading-order + webaim.org/techniques/headings + a11yproject.com/posts/
how-to-accessible-heading-structure, cited 2026-12-21 via web_search):
  * "Don't skip levels. Go H1 -> H2 -> H3. Never jump H1 -> H3 or H2 -> H5."
    Each heading level must be at most ``previous + 1``.
  * "Use the h1 for the page title" — exactly ONE h1 per document.

Remediation (DRY-RUN; the patched HTML is shown as a diff, NOT written unless
``--out``): a single coherent pass walks headings in document order and demotes
each offender to the shallowest valid level — a skip to ``previous + 1``, a
duplicate H1 to ``h2``. The report embeds ``unified_diff(original, patched)``.

Prior art + delta: w346 ``ops/qa/check_heading_order.py`` (same lane) already
LINTS HTML heading order (skipped-level + duplicate-h1) over an 874-file corpus.
This tool is its PATCHER sibling: it keeps the full-element regex
(open+attrs+inner+close) so it can RECONSTRUCT patched HTML and emit a dry-run
diff, adopts w346's comment-blanking law, and CASCADES demotion
(h1,h3,h4 -> h1,h2,h3, a fully valid hierarchy) where w346 reports the original
skips without cascading. Both tools and both fixtures coexist by design.

Laws pinned by ops/qa/test_check_html_heading_order_w349.py:
  * the pass is COHERENT: a skip is measured against the previous heading's
    PATCHED level, and ``prev`` advances to the patched level, so chained skips
    (h1, h3, h4) remediate to h1, h2, h3 — each detail cites the patched level.
  * the FIRST heading is the baseline: never flagged, never patched (even if it
    is an h3 with no preceding h1 — that is a separate "first-heading" concern,
    out of scope).
  * an ``<h1>`` is NEVER a skip target (a skip demotes to ``>= 2``), so the
    skip and duplicate-H1 patches are DISJOINT: a heading gets at most one kind.
  * the first ``<h1>`` is the page title (never a duplicate); the 2nd..Nth are.
    A lone h1 that appears AFTER a deeper heading (h2 then h1) is still the
    title, not a duplicate.
  * tags are CASE-INSENSITIVE (``<H3>`` == ``<h3>``); open-tag attributes are
    preserved verbatim in the patch; well-formed ``<hN>...</hN>`` required
    (flat headings — no nesting of the same/deeper level inside another).
  * findings are PER occurrence with exact 1-based line numbers, sorted
    ``(line, kind, detail)``.
  * HTML comments are BLANKED before scanning (w346 check_heading_order.py
    convention): a commented-out ``<hN>`` is not a real heading, is counted in
    ``headings_in_comments``, and survives untouched in the dry-run patch.
Exit codes: 0 clean / 2 findings / 1 CLI misuse or IO error.
NO CLOCK -> byte-deterministic output; --out parity with stdout; --check drift.
Schema (in --json): l3-portfolio/check-html-heading-order/v1
"""
from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import re
import sys
from pathlib import Path

SCHEMA = "l3-portfolio/check-html-heading-order/v1"

# <h1>..<h6> open tag, optional attrs, inner text, matching close tag.
# group(1)=tag (orig case), group(2)=attrs incl. leading space (or ""), group(3)=inner.
HEADING_RE = re.compile(r"<(h[1-6])\b([^>]*)>(.*?)</\1\s*>",
                        re.IGNORECASE | re.DOTALL)
# <!-- ... --> comments are blanked before scanning (w346 check_heading_order.py
# convention): non-newline chars -> spaces, length + newlines preserved, so every
# heading span stays aligned to the ORIGINAL text for the dry-run patch.
COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)

EXCLUDE_DIRS = {"venv", ".venv", "site-packages", "node_modules", ".git",
                "__pycache__", ".pytest_cache", ".t3", "dist", "build"}


def _strip_comments(text: str) -> tuple[str, int]:
    """Blank HTML comments, preserving length + line numbers.

    Returns (stripped_text, headings_hidden_in_comments). Mirrors w346
    check_heading_order.py: a commented-out <hN> is NOT a real heading.
    """
    hidden = 0

    def repl(m: re.Match) -> str:
        nonlocal hidden
        hidden += len(HEADING_RE.findall(m.group(0)))
        return re.sub(r"[^\n]", " ", m.group(0))

    return COMMENT_RE.sub(repl, text), hidden


def _analyze(text: str):
    """Find headings, run the coherent remediation pass, rebuild patched HTML.

    Comments are blanked first (w346 convention); headings are matched on the
    stripped text (offsets align to the original) and the patch is reconstructed
    from the ORIGINAL text so comments survive untouched.

    Returns (headings, findings, stats, patched_html).
    headings: [{"level","line","attrs","inner","start","end","patched_level"}].
    findings: [{"line","kind","detail"}] sorted (line, kind, detail).
    stats:    {"headings","skipped_levels","duplicate_h1s","headings_in_comments"}.
    """
    stripped, hidden = _strip_comments(text)
    headings: list[dict] = []
    for m in HEADING_RE.finditer(stripped):
        tag = m.group(1).lower()
        headings.append({
            "level": int(tag[1]),
            "line": stripped.count("\n", 0, m.start()) + 1,
            "attrs": m.group(2),
            "inner": m.group(3),
            "start": m.start(),
            "end": m.end(),
        })

    findings: list[dict] = []
    seen_h1 = False
    h1_n = 0
    prev_patched: int | None = None
    for i, h in enumerate(headings):
        lvl = h["level"]
        if lvl == 1:
            h1_n += 1
        if i == 0:
            patched = lvl                      # baseline: first heading, never flagged
        else:
            if lvl > prev_patched + 1:         # skipped level -> demote to prev+1
                patched = prev_patched + 1
                findings.append({
                    "line": h["line"], "kind": "skipped-level",
                    "detail": "h%d follows h%d (skip); demote to h%d"
                              % (lvl, prev_patched, patched),
                })
            else:
                patched = lvl
            if patched == 1 and seen_h1:       # duplicate H1 -> demote to h2
                patched = 2
                findings.append({
                    "line": h["line"], "kind": "duplicate-h1",
                    "detail": "duplicate <h1> (#%d in document); the first H1 is "
                              "the page title; demote to <h2>" % h1_n,
                })
        if patched == 1:
            seen_h1 = True
        h["patched_level"] = patched
        prev_patched = patched

    findings.sort(key=lambda f: (f["line"], f["kind"], f["detail"]))
    stats = {
        "headings": len(headings),
        "skipped_levels": sum(1 for f in findings if f["kind"] == "skipped-level"),
        "duplicate_h1s": sum(1 for f in findings if f["kind"] == "duplicate-h1"),
        "headings_in_comments": hidden,
    }

    out: list[str] = []
    pos = 0
    for h in headings:
        out.append(text[pos:h["start"]])       # ORIGINAL text: comments preserved
        pl = h["patched_level"]
        out.append("<h%d%s>%s</h%d>" % (pl, h["attrs"], h["inner"], pl))
        pos = h["end"]
    out.append(text[pos:])
    return headings, findings, stats, "".join(out)


def scan_text(text: str) -> tuple[list[dict], dict]:
    """Audit one file's text. Returns (findings, file_stats)."""
    _headings, findings, stats, _patched = _analyze(text)
    return findings, stats


def _walk(paths: list[Path]) -> list[Path]:
    files: list[Path] = []
    for p in paths:
        if p.is_dir():
            for f in sorted(p.rglob("*.html")):
                if not (set(f.parts) & EXCLUDE_DIRS):
                    files.append(f)
        elif p.is_file():
            files.append(p)
    return files


def audit(paths: list[Path]) -> dict:
    files = _walk(paths)
    file_reports = []
    totals = {"files_scanned": len(files), "headings_total": 0,
              "skipped_levels": 0, "duplicate_h1s": 0,
              "headings_in_comments": 0}
    for f in files:
        text = f.read_text(encoding="utf-8", errors="replace")
        _headings, findings, stats, patched = _analyze(text)
        diff = list(difflib.unified_diff(
            text.splitlines(keepends=True),
            patched.splitlines(keepends=True),
            fromfile="%s (original)" % f,
            tofile="%s (patched)" % f,
        ))
        file_reports.append({"file": str(f), "findings": findings,
                             "diff": diff, **stats})
        totals["headings_total"] += stats["headings"]
        totals["skipped_levels"] += stats["skipped_levels"]
        totals["duplicate_h1s"] += stats["duplicate_h1s"]
        totals["headings_in_comments"] += stats["headings_in_comments"]
    return {"schema": SCHEMA, **totals, "files": file_reports}


def render_md(result: dict) -> str:
    lines = [
        "# check-html-heading-order.md",
        "",
        "schema: %s" % result["schema"],
        "",
        "files_scanned: %d" % result["files_scanned"],
        "headings_total: %d" % result["headings_total"],
        "skipped_levels: %d" % result["skipped_levels"],
        "duplicate_h1s: %d" % result["duplicate_h1s"],
        "headings_in_comments: %d" % result["headings_in_comments"],
        "",
        "## Findings",
        "",
    ]
    total = result["skipped_levels"] + result["duplicate_h1s"]
    if total == 0:
        lines.append("_(none — heading order is sequential and there is a "
                     "single H1)_")
    for fr in result["files"]:
        for f in fr["findings"]:
            lines.append("- `%s:%d` **%s**: %s"
                         % (fr["file"], f["line"], f["kind"], f["detail"]))

    lines.append("")
    lines.append("## Remediation (dry-run diff)")
    lines.append("")
    diff_files = [fr for fr in result["files"] if fr["findings"]]
    if not diff_files:
        lines.append("_(no patch needed — every document is already in order)_")
    for fr in diff_files:
        lines.append("`%s`:" % fr["file"])
        lines.append("")
        lines.append("```diff")
        lines.extend(d.rstrip("\n") for d in fr["diff"])
        lines.append("```")
        lines.append("")

    lines.append("## Per-file totals")
    lines.append("")
    for fr in result["files"]:
        if fr["headings"] or fr["findings"]:
            lines.append("- `%s`: headings=%d skipped=%d dup_h1=%d"
                         % (fr["file"], fr["headings"], fr["skipped_levels"],
                            fr["duplicate_h1s"]))

    lines.append("")
    lines.append("## Verdict")
    lines.append("")
    if total == 0:
        lines.append("CLEAN — heading order is sequential (no skipped levels) "
                     "and every document has a single H1.")
    else:
        lines.append("BROKEN — %d finding(s): %d skipped level(s), %d duplicate "
                     "H1(s)." % (total, result["skipped_levels"],
                                 result["duplicate_h1s"]))
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="HTML heading-order debt linter + dry-run patcher "
                    "(HTML -> MD): skipped-level headings and duplicate H1 tags, "
                    "with a proposed remediation diff, as Markdown.")
    ap.add_argument("paths", nargs="+", type=Path)
    ap.add_argument("--format", choices=("md", "json"), default="md")
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--check", type=Path, default=None,
                    help="drift mode: re-render and sha256-compare against this "
                         "committed report; rc 0 identical, rc 1 drift + diff")
    args = ap.parse_args(argv)

    missing = [str(p) for p in args.paths if not p.exists()]
    if missing:
        print("check-html-heading-order: no such path: %s" % ", ".join(missing),
              file=sys.stderr)
        return 1

    result = audit(args.paths)
    rendered = (render_md(result) if args.format == "md"
                else json.dumps(result, indent=2, sort_keys=True) + "\n")
    if args.check is not None:
        if not args.check.exists():
            print("check-html-heading-order: --check target missing: %s"
                  % args.check, file=sys.stderr)
            return 1
        old = args.check.read_text(encoding="utf-8")
        old_sha = hashlib.sha256(old.encode("utf-8")).hexdigest()
        new_sha = hashlib.sha256(rendered.encode("utf-8")).hexdigest()
        if old == rendered:
            print("IDENTICAL sha256=%s" % new_sha)
            return 0
        sys.stdout.write("".join(difflib.unified_diff(
            old.splitlines(keepends=True),
            rendered.splitlines(keepends=True),
            fromfile="%s (committed)" % args.check,
            tofile="re-render")))
        print("DRIFT sha_committed=%s sha_rerender=%s" % (old_sha, new_sha))
        return 1
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(rendered, encoding="utf-8")
    else:
        sys.stdout.write(rendered)

    findings = result["skipped_levels"] + result["duplicate_h1s"]
    return 2 if findings else 0


if __name__ == "__main__":
    sys.exit(main())